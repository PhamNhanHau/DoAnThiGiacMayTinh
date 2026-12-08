"""Xuất bộ 7 hình minh họa độ phân giải cao (PNG) cho báo cáo đồ án PCB Defect Detection."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("YOLO_CONFIG_DIR", str(Path("runs/.ultralytics").resolve()))

import cv2
import matplotlib.pyplot as plt
import numpy as np

import app as demo_app
from src.align import align_image_orb
from src.classifier import DefectClassifier
from src.detect import _normalize_brightness_contrast, compute_ssim_map, detect_defects
from src.utils import read_image


def export_all_figures(out_dir: Path = Path("data/output/report_figures")) -> list[Path]:
    """Tạo đầy đủ 7 hình minh họa quy trình, so sánh 6 loại lỗi, đường cong training và benchmark."""
    out_dir.mkdir(parents=True, exist_ok=True)
    exported: list[Path] = []

    samples = demo_app._list_samples()
    if not samples:
        raise RuntimeError("Không tìm thấy ảnh mẫu trong data/reference và data/test.")

    s0 = samples[0]
    ref_img = read_image(demo_app.REF_DIR / s0["ref_name"])
    test_img = read_image(demo_app.TEST_DIR / s0["test_name"])
    ref_gray = cv2.cvtColor(ref_img, cv2.COLOR_BGR2GRAY)
    test_gray = cv2.cvtColor(test_img, cv2.COLOR_BGR2GRAY)

    # 1. Các bước căn chỉnh ảnh (ORB + ECC)
    aligned_img, valid_mask = align_image_orb(ref_img, test_img, return_mask=True, refine_ecc=True)
    fig, axes = plt.subplots(1, 3, figsize=(15, 5), dpi=180)
    axes[0].imshow(cv2.cvtColor(ref_img, cv2.COLOR_BGR2RGB))
    axes[0].set_title("1a. Ảnh mạch gốc (Reference)")
    axes[1].imshow(cv2.cvtColor(test_img, cv2.COLOR_BGR2RGB))
    axes[1].set_title("1b. Ảnh kiểm tra (Test)")
    axes[2].imshow(cv2.cvtColor(aligned_img, cv2.COLOR_BGR2RGB))
    axes[2].set_title("1c. Ảnh sau căn chỉnh (ORB + ECC)")
    for ax in axes:
        ax.axis("off")
    plt.tight_layout()
    p1 = out_dir / "01_alignment_steps.png"
    fig.savefig(p1)
    plt.close(fig)
    exported.append(p1)

    # 2. Điểm khớp đặc trưng ORB
    orb = cv2.ORB_create(nfeatures=1000)
    kp1, des1 = orb.detectAndCompute(ref_gray, None)
    kp2, des2 = orb.detectAndCompute(test_gray, None)
    matches = sorted(
        cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(des1, des2),
        key=lambda m: m.distance,
    )[:40]
    match_vis = cv2.drawMatches(
        ref_img,
        kp1,
        test_img,
        kp2,
        matches,
        None,
        flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS,
    )
    fig = plt.figure(figsize=(13, 5), dpi=180)
    plt.imshow(cv2.cvtColor(match_vis, cv2.COLOR_BGR2RGB))
    plt.title("Top 40 điểm khớp đặc trưng ORB (Mẫu 01 — Missing Hole)")
    plt.axis("off")
    plt.tight_layout()
    p2 = out_dir / "02_orb_matches.png"
    fig.savefig(p2)
    plt.close(fig)
    exported.append(p2)

    # 3. Lưới 2x2 bản đồ sai khác (SSIM + AbsDiff + MORPH_OPEN)
    aligned_gray = cv2.cvtColor(aligned_img, cv2.COLOR_BGR2GRAY)
    ref_blur = cv2.GaussianBlur(ref_gray, (5, 5), 0)
    aligned_blur = cv2.GaussianBlur(aligned_gray, (5, 5), 0)
    aligned_norm = _normalize_brightness_contrast(ref_blur, aligned_blur, valid_mask)
    ssim_map = compute_ssim_map(ref_blur, aligned_norm)
    diff_ssim = np.clip((1.0 - ssim_map) * 255.0, 0, 255).astype(np.uint8)
    diff_abs = cv2.absdiff(ref_blur, aligned_norm)
    otsu_s, _ = cv2.threshold(diff_ssim, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    _, mask_s = cv2.threshold(diff_ssim, max(float(otsu_s), 40.0), 255, cv2.THRESH_BINARY)
    otsu_a, _ = cv2.threshold(diff_abs, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    _, mask_a = cv2.threshold(diff_abs, max(float(otsu_a), 26.0), 255, cv2.THRESH_BINARY)
    combined_raw = cv2.bitwise_and(mask_s, mask_a)
    combined_clean = cv2.morphologyEx(
        combined_raw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    )

    fig, axes = plt.subplots(2, 2, figsize=(11, 10), dpi=180)
    axes[0, 0].imshow(diff_ssim, cmap="inferno")
    axes[0, 0].set_title("2a. Bản đồ sai khác (1 - SSIM)")
    axes[0, 1].imshow(diff_abs, cmap="inferno")
    axes[0, 1].set_title("2b. Bản đồ hiệu tuyệt đối (AbsDiff)")
    axes[1, 0].imshow(combined_raw, cmap="gray")
    axes[1, 0].set_title("2c. Mặt nạ kết hợp (SSIM ∩ AbsDiff)")
    axes[1, 1].imshow(combined_clean, cmap="gray")
    axes[1, 1].set_title("2d. Sau lọc nhiễu cạnh (MORPH_OPEN 3×3)")
    for ax in axes.ravel():
        ax.axis("off")
    plt.tight_layout()
    p3 = out_dir / "03_diff_maps_2x2.png"
    fig.savefig(p3)
    plt.close(fig)
    exported.append(p3)

    # 4. Ảnh kết quả Hybrid và từng ảnh cắt ROI
    boxes, vis_img = detect_defects(
        ref_img, aligned_img, min_area=30, min_diff_thresh=40, valid_mask=valid_mask, open_kernel_size=3
    )
    classifier = DefectClassifier(model_path=Path("models/pcb_cls_best.pt"))
    h_img, w_img = aligned_img.shape[:2]
    crops = []
    for idx, (x, y, w, h) in enumerate(boxes, start=1):
        x1, y1 = max(0, x - 12), max(0, y - 12)
        x2, y2 = min(w_img, x + w + 12), min(h_img, y + h + 12)
        crop = aligned_img[y1:y2, x1:x2]
        label, conf = classifier.classify_crop(crop)
        crops.append((idx, crop, label, conf))
        cv2.putText(
            vis_img,
            f"#{idx} {label} ({conf * 100:.1f}%)",
            (x, max(20, y - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 0, 255),
            1,
            cv2.LINE_AA,
        )

    fig, axes = plt.subplots(1, 1 + len(crops), figsize=(5 + 3.5 * len(crops), 5), dpi=180)
    axes[0].imshow(cv2.cvtColor(vis_img, cv2.COLOR_BGR2RGB))
    axes[0].set_title(f"Kết quả Hybrid ({len(crops)} lỗi)")
    axes[0].axis("off")
    for ax, (idx, crop, label, conf) in zip(axes[1:], crops):
        ax.imshow(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
        ax.set_title(f"ROI #{idx}: {label} ({conf * 100:.1f}%)")
        ax.axis("off")
    plt.tight_layout()
    p4 = out_dir / "04_hybrid_roi_crops.png"
    fig.savefig(p4)
    plt.close(fig)
    exported.append(p4)

    # 5. So sánh song song Hybrid vs Direct YOLO trên trọn bộ 6 loại lỗi
    fig, axes = plt.subplots(len(samples), 2, figsize=(11, 4.6 * len(samples)), dpi=150)
    for row, s in enumerate(samples):
        r_i = read_image(demo_app.REF_DIR / s["ref_name"])
        t_i = read_image(demo_app.TEST_DIR / s["test_name"])
        hyb_i, hyb_d = demo_app._run_hybrid(r_i, t_i, "pcb_cls_best.pt", 30, 40, 3, True, 0)
        dir_i, dir_d = demo_app._run_direct(t_i, "pcb_detect_best.pt", 0.25, 0)
        axes[row, 0].imshow(cv2.cvtColor(hyb_i, cv2.COLOR_BGR2RGB))
        axes[row, 0].set_title(f"Hybrid ({len(hyb_d)} lỗi) — {s['label']}")
        axes[row, 0].axis("off")
        axes[row, 1].imshow(cv2.cvtColor(dir_i, cv2.COLOR_BGR2RGB))
        axes[row, 1].set_title(f"Direct YOLO ({len(dir_d)} lỗi) — {s['label']}")
        axes[row, 1].axis("off")
    plt.tight_layout()
    p5 = out_dir / "05_hybrid_vs_direct_6samples.png"
    fig.savefig(p5)
    plt.close(fig)
    exported.append(p5)

    # 6. Biểu đồ đường cong huấn luyện 20 epochs
    csv_path = Path("runs/detect/pcb_defect_full/results.csv")
    if csv_path.exists():
        rows = list(csv.DictReader(csv_path.open("r", encoding="utf-8")))
        ep = [int(float(r["epoch"])) for r in rows]
        p_v = [float(r["metrics/precision(B)"]) for r in rows]
        r_v = [float(r["metrics/recall(B)"]) for r in rows]
        m50 = [float(r["metrics/mAP50(B)"]) for r in rows]
        m95 = [float(r["metrics/mAP50-95(B)"]) for r in rows]
        bl = [float(r["train/box_loss"]) for r in rows]
        cl = [float(r["train/cls_loss"]) for r in rows]

        fig, axes = plt.subplots(1, 2, figsize=(13, 5), dpi=180)
        axes[0].plot(ep, m50, "o-", label=f"mAP50 (max {max(m50):.3f})")
        axes[0].plot(ep, p_v, "s-", label=f"Precision (max {max(p_v):.3f})")
        axes[0].plot(ep, r_v, "^-", label=f"Recall (max {max(r_v):.3f})")
        axes[0].plot(ep, m95, "d-", label=f"mAP50-95 (max {max(m95):.3f})")
        axes[0].set_title("Chỉ số đánh giá trên tập Val (20 Epochs, 100% Data)")
        axes[0].set_xlabel("Epoch")
        axes[0].set_ylabel("Giá trị (0 - 1)")
        axes[0].set_ylim(0, 1.05)
        axes[0].grid(alpha=0.3)
        axes[0].legend()

        axes[1].plot(ep, bl, "o-", label="train/box_loss")
        axes[1].plot(ep, cl, "s-", label="train/cls_loss")
        axes[1].set_title("Hàm mất mát huấn luyện (Training Loss)")
        axes[1].set_xlabel("Epoch")
        axes[1].set_ylabel("Loss")
        axes[1].grid(alpha=0.3)
        axes[1].legend()

        plt.tight_layout()
        p6 = out_dir / "06_training_curves_20ep.png"
        fig.savefig(p6)
        plt.close(fig)
        exported.append(p6)

    # 7. Biểu đồ cột benchmark từng lớp trên tập test (1.068 ảnh)
    eval_json = Path("runs/eval/eval_pcb_detect_best_test.json")
    if eval_json.exists():
        ev = json.loads(eval_json.read_text(encoding="utf-8"))
        cls_names = [c["class"] for c in ev["per_class"]]
        x = np.arange(len(cls_names))
        w = 0.25
        fig, ax = plt.subplots(figsize=(11, 5), dpi=180)
        ax.bar(x - w, [c["precision"] for c in ev["per_class"]], w, label="Precision")
        ax.bar(x, [c["recall"] for c in ev["per_class"]], w, label="Recall")
        ax.bar(x + w, [c["map50"] for c in ev["per_class"]], w, label="mAP50")
        ax.set_xticks(x)
        ax.set_xticklabels(cls_names, rotation=15)
        ax.set_ylim(0.85, 1.02)
        ax.set_ylabel("Giá trị")
        ax.set_title(
            f"Đánh giá từng lớp trên tập Test (1.068 ảnh) — All mAP50 = {ev['overall']['map50']:.4f}"
        )
        ax.grid(axis="y", alpha=0.3)
        ax.legend()
        plt.tight_layout()
        p7 = out_dir / "07_test_benchmark_per_class.png"
        fig.savefig(p7)
        plt.close(fig)
        exported.append(p7)

    return exported


if __name__ == "__main__":
    files = export_all_figures()
    print(f"Đã xuất thành công {len(files)} hình báo cáo vào data/output/report_figures/:")
    for f in files:
        print(f"  - {f.name}")
