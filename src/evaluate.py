"""Đánh giá định lượng mô hình YOLO phát hiện lỗi PCB trên tập test (hoặc val)."""

import argparse
import json
import os
from pathlib import Path
import torch

from src.train_detect import CLASS_NAMES, prepare_dataset_yaml


def evaluate_detector(
    weights_path: Path,
    dataset_dir: Path,
    split: str = "test",
    imgsz: int = 512,
    batch: int = 16,
    conf: float = 0.25,
    iou: float = 0.5,
    workers: int = 0,
    out_dir: Path = Path("runs/eval"),
) -> dict:
    """Chạy Ultralytics val trên tập split chỉ định và xuất bảng báo cáo JSON + Markdown."""
    if not weights_path.exists():
        raise FileNotFoundError(f"Không tìm thấy trọng số: {weights_path}")

    os.environ.setdefault("YOLO_CONFIG_DIR", str(Path("runs/.ultralytics").resolve()))
    from ultralytics import YOLO

    yaml_path = prepare_dataset_yaml(dataset_dir, Path("runs/pcb_detect.yaml"))
    device = 0 if torch.cuda.is_available() else "cpu"
    print(
        f"Đánh giá {weights_path} trên tập '{split}' | device={device} | "
        f"imgsz={imgsz} | batch={batch} | conf={conf}"
    )

    model = YOLO(str(weights_path))
    metrics = model.val(
        data=str(yaml_path),
        split=split,
        imgsz=imgsz,
        batch=batch,
        conf=conf,
        iou=iou,
        device=device,
        workers=workers,
        plots=False,
        verbose=True,
    )

    p = float(metrics.box.mp)
    r = float(metrics.box.mr)
    f1 = (2 * p * r / (p + r)) if (p + r) > 0 else 0.0
    map50 = float(metrics.box.map50)
    map50_95 = float(metrics.box.map)
    speed = {k: round(float(v), 2) for k, v in metrics.speed.items()}

    per_class: list[dict] = []
    for idx, cls_name in enumerate(CLASS_NAMES):
        try:
            cp, cr, cap50, cap = metrics.box.class_result(idx)
            cf1 = (2 * cp * cr / (cp + cr)) if (cp + cr) > 0 else 0.0
            per_class.append(
                {
                    "class": cls_name,
                    "precision": round(float(cp), 4),
                    "recall": round(float(cr), 4),
                    "f1": round(float(cf1), 4),
                    "map50": round(float(cap50), 4),
                    "map50_95": round(float(cap), 4),
                }
            )
        except Exception:
            continue

    summary = {
        "weights": str(weights_path),
        "split": split,
        "imgsz": imgsz,
        "conf": conf,
        "overall": {
            "precision": round(p, 4),
            "recall": round(r, 4),
            "f1": round(f1, 4),
            "map50": round(map50, 4),
            "map50_95": round(map50_95, 4),
        },
        "speed_ms": speed,
        "per_class": per_class,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"eval_{weights_path.stem}_{split}"
    json_path = out_dir / f"{stem}.json"
    md_path = out_dir / f"{stem}.md"

    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    md_lines = [
        f"# Báo cáo đánh giá `{weights_path.name}` trên tập `{split}`",
        "",
        f"- **Kích thước ảnh:** `{imgsz}×{imgsz}` | **Ngưỡng conf:** `{conf}` | **IoU:** `{iou}`",
        f"- **Tốc độ suy luận (ms/ảnh):** preprocess `{speed.get('preprocess', 0)}`, "
        f"inference `{speed.get('inference', 0)}`, postprocess `{speed.get('postprocess', 0)}`",
        "",
        "## Kết quả tổng hợp & theo từng lớp",
        "",
        "| Lớp lỗi | Precision | Recall | F1 | mAP50 | mAP50-95 |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
        f"| **Tất cả (All)** | **{p:.4f}** | **{r:.4f}** | **{f1:.4f}** | **{map50:.4f}** | **{map50_95:.4f}** |",
    ]
    for row in per_class:
        md_lines.append(
            f"| `{row['class']}` | {row['precision']:.4f} | {row['recall']:.4f} | "
            f"{row['f1']:.4f} | {row['map50']:.4f} | {row['map50_95']:.4f} |"
        )

    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"\nĐã lưu báo cáo đánh giá tại:\n  - {json_path}\n  - {md_path}")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Đánh giá mô hình YOLO phát hiện lỗi PCB")
    parser.add_argument(
        "--weights",
        default=Path("models/pcb_detect_best.pt"),
        type=Path,
        help="Đường dẫn trọng số mô hình YOLO (.pt)",
    )
    parser.add_argument(
        "--dataset",
        default=Path("data/pcb_dataset/pcb-defect-dataset"),
        type=Path,
        help="Thư mục gốc chứa train/val/test",
    )
    parser.add_argument("--split", default="test", choices=["val", "test"], help="Tập đánh giá")
    parser.add_argument("--imgsz", default=512, type=int, help="Kích thước ảnh đầu vào")
    parser.add_argument("--batch", default=16, type=int, help="Kích thước batch")
    parser.add_argument("--conf", default=0.25, type=float, help="Ngưỡng độ tin cậy")
    parser.add_argument("--iou", default=0.5, type=float, help="Ngưỡng IoU NMS")
    parser.add_argument("--workers", default=0, type=int, help="Số worker nạp dữ liệu")
    parser.add_argument("--out-dir", default=Path("runs/eval"), type=Path, help="Thư mục lưu báo cáo")
    args = parser.parse_args()

    evaluate_detector(
        weights_path=args.weights,
        dataset_dir=args.dataset,
        split=args.split,
        imgsz=args.imgsz,
        batch=args.batch,
        conf=args.conf,
        iou=args.iou,
        workers=args.workers,
        out_dir=args.out_dir,
    )


if __name__ == "__main__":
    main()
