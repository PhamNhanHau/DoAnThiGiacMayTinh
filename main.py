"""Điểm chạy chính cho đồ án nhận diện mạch lỗi PCB.

Hỗ trợ 2 chế độ:
1. Chế độ Hybrid (truyền cả `--ref` và `--test`):
   Đọc ảnh -> Căn chỉnh (ORB + ECC) -> So sánh lỗi (SSIM + AbsDiff) -> Phân loại ROI (YOLO-cls).
2. Chế độ Phát hiện trực tiếp (chỉ truyền `--test` và `--detect-model`):
   Dùng mô hình YOLO Object Detection để phát hiện và phân loại trực tiếp lỗi mà không cần ảnh gốc.
"""

import argparse
import os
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
    min_diff_thresh: int = 40,
    open_kernel_size: int = 5,
    refine_ecc: bool = True,
) -> list[tuple[int, int, int, int, str, float]]:
    """Chạy quy trình Hybrid: Căn chỉnh -> So sánh lỗi -> Phân loại ROI -> Lưu kết quả."""
    ref_img = read_image(ref_path)
    test_img = read_image(test_path)

    # Bước 1: Căn chỉnh ảnh kiểm tra khớp với ảnh mạch gốc và lấy mặt nạ vùng hợp lệ
    aligned_img, valid_mask = align_image_orb(
        ref_img, test_img, return_mask=True, refine_ecc=refine_ecc
    )

    # Bước 2: So sánh bằng OpenCV (SSIM + AbsDiff) để tìm các vùng nghi lỗi
    boxes, result_img = detect_defects(
        ref_img,
        aligned_img,
        min_area=min_area,
        min_diff_thresh=min_diff_thresh,
        valid_mask=valid_mask,
        open_kernel_size=open_kernel_size,
    )

    # Bước 3: Phân loại từng vùng nghi lỗi bằng Deep Learning (nếu có truyền model)
    classifier = DefectClassifier(model_path=model_path)
    detections: list[tuple[int, int, int, int, str, float]] = []
    h_img, w_img = aligned_img.shape[:2]

    for idx, (x, y, w, h) in enumerate(boxes, start=1):
        # Mở rộng nhẹ khung cắt ROI để mô hình phân loại nhìn thấy đủ ngữ cảnh quanh lỗi
        pad = 12
        x1, y1 = max(0, x - pad), max(0, y - pad)
        x2, y2 = min(w_img, x + w + pad), min(h_img, y + h + pad)
        crop = aligned_img[y1:y2, x1:x2]

        label, conf = classifier.classify_crop(crop)
        detections.append((x, y, w, h, label, conf))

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
    print(f"[Hybrid] Hoàn tất! Phát hiện {len(detections)} vùng nghi lỗi. Đã lưu tại: {output_path}")
    return detections


def run_direct_detection(
    test_path: Path,
    detect_model_path: Path,
    output_path: Path,
    conf_thresh: float = 0.25,
) -> list[tuple[int, int, int, int, str, float]]:
    """Chạy phát hiện và phân loại lỗi PCB trực tiếp bằng YOLO (không cần ảnh mạch gốc)."""
    if not detect_model_path.exists():
        raise FileNotFoundError(f"Không tìm thấy mô hình YOLO detect: {detect_model_path}")

    os.environ.setdefault("YOLO_CONFIG_DIR", str(Path("runs/.ultralytics").resolve()))
    from ultralytics import YOLO

    test_img = read_image(test_path)
    model = YOLO(str(detect_model_path))
    results = model.predict(test_img, conf=conf_thresh, verbose=False)

    result_img = test_img.copy()
    detections: list[tuple[int, int, int, int, str, float]] = []

    if results and results[0].boxes is not None:
        boxes_obj = results[0].boxes
        names = results[0].names
        for idx, box in enumerate(boxes_obj, start=1):
            x1, y1, x2, y2 = [int(round(v)) for v in box.xyxy[0].tolist()]
            conf = float(box.conf[0])
            cls_id = int(box.cls[0])
            label = str(names[cls_id])

            detections.append((x1, y1, x2 - x1, y2 - y1, label, conf))
            cv2.rectangle(result_img, (x1, y1), (x2, y2), (0, 0, 255), 2)
            cv2.putText(
                result_img,
                f"#{idx} {label} ({conf:.2f})",
                (x1, max(20, y1 - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 0, 255),
                1,
                cv2.LINE_AA,
            )

    save_image(result_img, output_path)
    print(f"[Direct YOLO] Hoàn tất! Phát hiện {len(detections)} lỗi. Đã lưu tại: {output_path}")
    return detections


def main() -> None:
    """Đọc tham số dòng lệnh và thực thi quy trình kiểm tra mạch."""
    parser = argparse.ArgumentParser(description="Nhận diện mạch lỗi PCB (Hybrid hoặc Direct YOLO)")
    parser.add_argument(
        "--ref",
        default=None,
        type=Path,
        help="Đường dẫn ảnh mạch gốc (bắt buộc ở chế độ Hybrid; bỏ qua khi dùng --detect-model)",
    )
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
        help="Đường dẫn mô hình YOLO phân loại ROI (.pt) cho chế độ Hybrid",
    )
    parser.add_argument(
        "--detect-model",
        default=None,
        type=Path,
        help="Đường dẫn mô hình YOLO phát hiện lỗi trực tiếp (.pt, không cần --ref)",
    )
    parser.add_argument(
        "--conf",
        default=0.25,
        type=float,
        help="Ngưỡng độ tin cậy cho chế độ phát hiện trực tiếp --detect-model",
    )
    parser.add_argument("--min-area", default=80, type=int, help="Diện tích tối thiểu của vùng lỗi")
    parser.add_argument(
        "--min-diff",
        default=40,
        type=int,
        help="Ngưỡng sai khác SSIM tối thiểu (0-255) để tránh báo lỗi giả khi mạch bình thường",
    )
    parser.add_argument(
        "--open-kernel",
        default=5,
        type=int,
        help="Kích thước kernel MORPH_OPEN để loại nhiễu cạnh mảnh (mặc định: 5)",
    )
    parser.add_argument(
        "--no-ecc",
        action="store_true",
        help="Tắt bước tinh chỉnh căn chỉnh sub-pixel ECC",
    )
    args = parser.parse_args()

    try:
        if args.detect_model is not None and args.ref is None:
            run_direct_detection(args.test, args.detect_model, args.out, conf_thresh=args.conf)
        elif args.ref is not None:
            run_pipeline(
                args.ref,
                args.test,
                args.out,
                args.model,
                args.min_area,
                args.min_diff,
                args.open_kernel,
                not args.no_ecc,
            )
        else:
            parser.error("Cần truyền --ref (chế độ Hybrid) hoặc --detect-model (chế độ Direct YOLO).")
    except Exception as exc:
        print(f"Lỗi khi xử lý: {exc}")


if __name__ == "__main__":
    main()
