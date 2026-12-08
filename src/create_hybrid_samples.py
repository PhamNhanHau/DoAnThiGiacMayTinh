"""Tạo cặp ảnh màu PCB công nghiệp mẫu (reference + test) để demo chế độ Hybrid.

Lấy một số ảnh mạch lỗi công nghiệp từ tập `test/` của bộ Kaggle, phục hồi vùng lỗi
bằng `cv2.inpaint` tại tọa độ ground-truth để tạo bản mạch gốc tương ứng phục vụ trình diễn
quy trình so sánh (OpenCV + SSIM + YOLO-cls). Khi triển khai thực tế, thay thế bằng cặp ảnh
mạch chuẩn và mạch kiểm tra chụp trực tiếp từ camera.
"""

import argparse
from pathlib import Path
import cv2
import numpy as np

from src.utils import read_image, save_image


def create_samples(
    dataset_test_dir: Path,
    ref_out_dir: Path,
    test_out_dir: Path,
    num_samples: int = 3,
) -> list[tuple[Path, Path]]:
    """Tạo `num_samples` cặp ảnh màu công nghiệp vào `data/reference/` và `data/test/`."""
    images_dir = dataset_test_dir / "images"
    labels_dir = dataset_test_dir / "labels"

    # Chọn mỗi loại lỗi tiêu biểu 1 ảnh có nhãn thật (tránh ảnh background rỗng)
    preferred_keywords = [
        "missing_hole",
        "spurious_copper",
        "short",
        "mouse_bite",
        "spur",
        "open_circuit",
    ]
    selected: list[Path] = []
    all_images = sorted(images_dir.glob("*.jpg"))

    for kw in preferred_keywords:
        for p in all_images:
            if p in selected:
                continue
            lbl_candidate = labels_dir / f"{p.stem}.txt"
            if kw in p.name and lbl_candidate.exists() and lbl_candidate.read_text(encoding="utf-8").strip():
                selected.append(p)
                break
        if len(selected) >= num_samples:
            break

    created_pairs: list[tuple[Path, Path]] = []
    for idx, img_path in enumerate(selected, start=1):
        img = read_image(img_path)
        h_img, w_img = img.shape[:2]
        lbl_path = labels_dir / f"{img_path.stem}.txt"
        lines = [ln.strip() for ln in lbl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]

        # Tạo mặt nạ che đúng vị trí lỗi để inpaint ra bản mạch chuẩn
        mask = np.zeros((h_img, w_img), dtype=np.uint8)
        for line in lines:
            _, cx, cy, bw, bh = map(float, line.split()[:5])
            x1 = max(0, int(round((cx - bw / 2.0) * w_img)))
            y1 = max(0, int(round((cy - bh / 2.0) * h_img)))
            x2 = min(w_img, int(round((cx + bw / 2.0) * w_img)))
            y2 = min(h_img, int(round((cy + bh / 2.0) * h_img)))
            cv2.rectangle(mask, (x1, y1), (x2, y2), 255, -1)

        ref_img = cv2.inpaint(img, mask, inpaintRadius=5, flags=cv2.INPAINT_TELEA)

        ref_file = ref_out_dir / f"sample_{idx:02d}_{img_path.stem}_ref.jpg"
        test_file = test_out_dir / f"sample_{idx:02d}_{img_path.stem}_test.jpg"
        save_image(ref_img, ref_file)
        save_image(img, test_file)
        created_pairs.append((ref_file, test_file))
        print(f"Đã tạo cặp mẫu #{idx}: ref={ref_file.name} | test={test_file.name} ({len(lines)} lỗi)")

    return created_pairs


def main() -> None:
    parser = argparse.ArgumentParser(description="Tạo cặp ảnh màu PCB công nghiệp mẫu cho chế độ Hybrid")
    parser.add_argument(
        "--dataset-test",
        default=Path("data/pcb_dataset/pcb-defect-dataset/test"),
        type=Path,
    )
    parser.add_argument("--ref-dir", default=Path("data/reference"), type=Path)
    parser.add_argument("--test-dir", default=Path("data/test"), type=Path)
    parser.add_argument("--num", default=6, type=int)
    args = parser.parse_args()

    create_samples(args.dataset_test, args.ref_dir, args.test_dir, args.num)


if __name__ == "__main__":
    main()
