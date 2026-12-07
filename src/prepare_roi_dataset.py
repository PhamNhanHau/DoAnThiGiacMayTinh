"""Cắt vùng ROI từ bộ dữ liệu YOLO để tạo tập huấn luyện phân loại lỗi (6 lớp lỗi + normal)."""

import argparse
from pathlib import Path
import cv2
import numpy as np


CLASS_NAMES = [
    "mouse_bite",
    "spur",
    "missing_hole",
    "short",
    "open_circuit",
    "spurious_copper",
]


def _boxes_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    """Kiểm tra hai khung (x1, y1, x2, y2) có giao nhau hay không."""
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def extract_split(
    split_dir: Path,
    out_split_dir: Path,
    pad: int = 12,
    normal_per_image: int = 1,
    max_per_class: int | None = None,
    seed: int = 42,
) -> dict[str, int]:
    """Cắt ảnh ROI cho từng split (`train` hoặc `val`) theo cấu trúc thư mục YOLO-cls."""
    rng = np.random.default_rng(seed)
    images_dir = split_dir / "images"
    labels_dir = split_dir / "labels"

    counts: dict[str, int] = {name: 0 for name in CLASS_NAMES}
    counts["normal"] = 0

    for cls_name in counts:
        (out_split_dir / cls_name).mkdir(parents=True, exist_ok=True)

    image_paths = sorted(images_dir.glob("*.jpg"))
    for img_path in image_paths:
        lbl_path = labels_dir / f"{img_path.stem}.txt"
        if not lbl_path.exists():
            continue

        raw_lines = [ln.strip() for ln in lbl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if not raw_lines:
            continue

        img = cv2.imread(str(img_path))
        if img is None:
            continue
        h_img, w_img = img.shape[:2]

        gt_boxes: list[tuple[int, int, int, int]] = []
        for idx, line in enumerate(raw_lines):
            parts = line.split()
            cls_id = int(parts[0])
            cx, cy, bw, bh = map(float, parts[1:5])

            x1 = max(0, int(round((cx - bw / 2.0) * w_img)) - pad)
            y1 = max(0, int(round((cy - bh / 2.0) * h_img)) - pad)
            x2 = min(w_img, int(round((cx + bw / 2.0) * w_img)) + pad)
            y2 = min(h_img, int(round((cy + bh / 2.0) * h_img)) + pad)
            gt_boxes.append((x1, y1, x2, y2))

            cls_name = CLASS_NAMES[cls_id]
            if max_per_class is not None and counts[cls_name] >= max_per_class:
                continue

            crop = img[y1:y2, x1:x2]
            if crop.size == 0 or crop.shape[0] < 8 or crop.shape[1] < 8:
                continue

            out_file = out_split_dir / cls_name / f"{img_path.stem}_{idx}.jpg"
            cv2.imwrite(str(out_file), crop)
            counts[cls_name] += 1

        # Cắt thêm mẫu vùng bình thường (normal) không chồng lấp với bất kỳ lỗi nào
        if max_per_class is None or counts["normal"] < max_per_class:
            saved_normal = 0
            for _ in range(12):
                if saved_normal >= normal_per_image:
                    break
                cw = int(rng.integers(48, 96))
                ch = int(rng.integers(48, 96))
                if w_img <= cw or h_img <= ch:
                    break
                nx1 = int(rng.integers(0, w_img - cw))
                ny1 = int(rng.integers(0, h_img - ch))
                cand = (nx1, ny1, nx1 + cw, ny1 + ch)
                if any(_boxes_overlap(cand, gt) for gt in gt_boxes):
                    continue
                crop = img[ny1 : ny1 + ch, nx1 : nx1 + cw]
                out_file = out_split_dir / "normal" / f"{img_path.stem}_n{saved_normal}.jpg"
                cv2.imwrite(str(out_file), crop)
                counts["normal"] += 1
                saved_normal += 1

    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Tạo tập ROI phân loại lỗi PCB từ dataset YOLO")
    parser.add_argument(
        "--dataset",
        default=Path("data/pcb_dataset/pcb-defect-dataset"),
        type=Path,
        help="Thư mục gốc chứa train/val",
    )
    parser.add_argument(
        "--out",
        default=Path("data/roi_dataset"),
        type=Path,
        help="Thư mục lưu tập ảnh ROI phân loại",
    )
    parser.add_argument("--pad", default=12, type=int, help="Phần lề mở rộng quanh khung lỗi (px)")
    parser.add_argument(
        "--max-train-per-class",
        default=1500,
        type=int,
        help="Số ảnh tối đa mỗi lớp cho tập train (giúp cân bằng lớp và huấn luyện nhanh)",
    )
    parser.add_argument(
        "--max-val-per-class",
        default=300,
        type=int,
        help="Số ảnh tối đa mỗi lớp cho tập val",
    )
    args = parser.parse_args()

    print("Đang cắt tập ROI train...")
    train_counts = extract_split(
        args.dataset / "train",
        args.out / "train",
        pad=args.pad,
        max_per_class=args.max_train_per_class,
        seed=42,
    )
    print("Train counts:", train_counts)

    print("Đang cắt tập ROI val...")
    val_counts = extract_split(
        args.dataset / "val",
        args.out / "val",
        pad=args.pad,
        max_per_class=args.max_val_per_class,
        seed=123,
    )
    print("Val counts:", val_counts)


if __name__ == "__main__":
    main()
