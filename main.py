"""Điểm chạy chính cho đồ án nhận diện mạch lỗi so với mạch gốc."""

import argparse
from pathlib import Path
import cv2

from src.align import align_image_orb
from src.classifier import DefectClassifier
from src.detect import detect_defects
from src.utils import read_image, save_image


def run_pipeline(
    ref_path: Path,
    test_path: Path,
    output_path: Path,
    model_path: Path | None = None,
    min_area: int = 80,
) -> None:
    """Chạy toàn bộ quy trình: Đọc ảnh -> Căn chỉnh -> So sánh lỗi -> Phân loại -> Lưu kết quả."""
    ref_img = read_image(ref_path)
    test_img = read_image(test_path)

    # Bước 1: Căn chỉnh ảnh kiểm tra khớp với ảnh mạch gốc
    aligned_img = align_image_orb(ref_img, test_img)

    # Bước 2: So sánh bằng OpenCV + SSIM để tìm các vùng nghi lỗi
    boxes, result_img = detect_defects(ref_img, aligned_img, min_area=min_area)

    # Bước 3: Phân loại từng vùng nghi lỗi bằng Deep Learning (nếu có truyền model)
    classifier = DefectClassifier(model_path=model_path)
    for idx, (x, y, w, h) in enumerate(boxes, start=1):
        crop = aligned_img[y : y + h, x : x + w]
        label, conf = classifier.classify_crop(crop)
        text = f"#{idx} {label}" if conf == 0.0 else f"#{idx} {label} ({conf:.2f})"
        cv2.putText(
            result_img,
            text,
            (x, max(20, y - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 0, 255),
            1,
            cv2.LINE_AA,
        )

    save_image(result_img, output_path)
    print(f"Hoàn tất! Phát hiện {len(boxes)} vùng nghi lỗi. Đã lưu tại: {output_path}")


def main() -> None:
    """Đọc tham số dòng lệnh và thực thi quy trình kiểm tra mạch."""
    parser = argparse.ArgumentParser(description="Nhận diện mạch lỗi so với mạch gốc")
    parser.add_argument("--ref", required=True, type=Path, help="Đường dẫn ảnh mạch gốc")
    parser.add_argument("--test", required=True, type=Path, help="Đường dẫn ảnh mạch kiểm tra")
    parser.add_argument(
        "--out",
        default=Path("data/output/result.png"),
        type=Path,
        help="Đường dẫn lưu ảnh kết quả",
    )
    parser.add_argument(
        "--model",
        default=None,
        type=Path,
        help="Đường dẫn mô hình Deep Learning (.pt) để phân loại lỗi (tùy chọn)",
    )
    parser.add_argument("--min-area", default=80, type=int, help="Diện tích tối thiểu của vùng lỗi")
    args = parser.parse_args()

    try:
        run_pipeline(args.ref, args.test, args.out, args.model, args.min_area)
    except Exception as exc:
        print(f"Lỗi khi xử lý: {exc}")


if __name__ == "__main__":
    main()
