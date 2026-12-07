"""Huấn luyện mô hình YOLO phân loại vùng lỗi PCB (ROI Classifier) cho chế độ Hybrid."""

import argparse
import os
import shutil
from pathlib import Path
import torch


def train_classifier(
    roi_dataset_dir: Path,
    base_weights: Path,
    output_weights: Path,
    epochs: int = 12,
    imgsz: int = 128,
    batch: int = 64,
    workers: int = 0,
) -> None:
    """Huấn luyện YOLO-cls trên tập ảnh cắt ROI và lưu trọng số tốt nhất."""
    os.environ.setdefault("YOLO_CONFIG_DIR", str(Path("runs/.ultralytics").resolve()))
    from ultralytics import YOLO

    if not roi_dataset_dir.exists():
        raise FileNotFoundError(f"Không tìm thấy thư mục tập ROI: {roi_dataset_dir}")
    if not base_weights.exists():
        raise FileNotFoundError(f"Không tìm thấy trọng số nền: {base_weights}")

    device = 0 if torch.cuda.is_available() else "cpu"
    print(f"Bắt đầu huấn luyện YOLO-cls trên thiết bị: {device} | epochs={epochs} | batch={batch}")

    model = YOLO(str(base_weights))
    results = model.train(
        data=str(roi_dataset_dir.resolve()),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        device=device,
        workers=workers,
        project=str(Path("runs/classify").resolve()),
        name="pcb_roi_cls",
        exist_ok=True,
        amp=True,
        plots=False,
        verbose=True,
    )

    best_pt = Path(results.save_dir) / "weights" / "best.pt"
    if best_pt.exists():
        output_weights.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(best_pt, output_weights)
        print(f"Đã lưu trọng số phân loại ROI tốt nhất tại: {output_weights}")
    else:
        raise FileNotFoundError(f"Không tìm thấy tệp best.pt sau huấn luyện: {best_pt}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Huấn luyện YOLO phân loại vùng lỗi PCB (ROI)")
    parser.add_argument(
        "--dataset",
        default=Path("data/roi_dataset"),
        type=Path,
        help="Thư mục tập ROI chứa train/ và val/",
    )
    parser.add_argument(
        "--weights",
        default=Path("models/yolo11n-cls.pt"),
        type=Path,
        help="Đường dẫn trọng số khởi tạo YOLO-cls",
    )
    parser.add_argument(
        "--out",
        default=Path("models/pcb_cls_best.pt"),
        type=Path,
        help="Đường dẫn lưu trọng số phân loại tốt nhất",
    )
    parser.add_argument("--epochs", default=12, type=int, help="Số epoch huấn luyện")
    parser.add_argument("--imgsz", default=128, type=int, help="Kích thước ảnh ROI đầu vào")
    parser.add_argument("--batch", default=64, type=int, help="Kích thước batch")
    parser.add_argument("--workers", default=0, type=int, help="Số worker nạp dữ liệu")
    args = parser.parse_args()

    train_classifier(
        roi_dataset_dir=args.dataset,
        base_weights=args.weights,
        output_weights=args.out,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        workers=args.workers,
    )


if __name__ == "__main__":
    main()
