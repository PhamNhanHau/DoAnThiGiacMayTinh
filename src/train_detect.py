"""Huấn luyện mô hình YOLO phát hiện lỗi PCB trực tiếp (Reference-free)."""

import argparse
import os
import shutil
from pathlib import Path
import torch


CLASS_NAMES = [
    "mouse_bite",
    "spur",
    "missing_hole",
    "short",
    "open_circuit",
    "spurious_copper",
]


def prepare_dataset_yaml(dataset_dir: Path, yaml_out: Path) -> Path:
    """Tạo tệp data.yaml với đường dẫn tuyệt đối chuẩn cho Ultralytics."""
    dataset_abs = dataset_dir.resolve()
    lines = [
        f"path: {dataset_abs.as_posix()}",
        "train: train/images",
        "val: val/images",
        "test: test/images",
        "names:",
    ]
    for idx, name in enumerate(CLASS_NAMES):
        lines.append(f"  {idx}: {name}")
    yaml_out.parent.mkdir(parents=True, exist_ok=True)
    yaml_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return yaml_out


def train_detector(
    dataset_dir: Path,
    base_weights: Path,
    output_weights: Path,
    epochs: int = 12,
    imgsz: int = 640,
    batch: int = 16,
    workers: int = 0,
    fraction: float = 1.0,
    mosaic: float = 0.0,
    cache: bool | str = False,
) -> None:
    """Huấn luyện mô hình YOLO Object Detection và lưu trọng số tốt nhất."""
    # Đặt thư mục cấu hình cục bộ để tránh lỗi quyền ghi AppData
    os.environ.setdefault("YOLO_CONFIG_DIR", str(Path("runs/.ultralytics").resolve()))
    from ultralytics import YOLO

    if not base_weights.exists():
        raise FileNotFoundError(f"Không tìm thấy trọng số nền: {base_weights}")

    yaml_path = prepare_dataset_yaml(dataset_dir, Path("runs/pcb_detect.yaml"))
    device = 0 if torch.cuda.is_available() else "cpu"
    print(
        f"Bắt đầu huấn luyện YOLO Detect trên thiết bị: {device} | "
        f"epochs={epochs} | batch={batch} | fraction={fraction} | workers={workers} | cache={cache}"
    )

    model = YOLO(str(base_weights))
    # Tắt plots=False để tránh lỗi access violation ở thread plot_images trên Python 3.15 + Windows
    results = model.train(
        data=str(yaml_path),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        device=device,
        workers=workers,
        fraction=fraction,
        mosaic=mosaic,
        cache=cache,
        project=str(Path("runs/detect").resolve()),
        name="pcb_defect",
        exist_ok=True,
        amp=True,
        plots=False,
        verbose=True,
    )

    best_pt = Path(results.save_dir) / "weights" / "best.pt"
    if best_pt.exists():
        output_weights.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(best_pt, output_weights)
        print(f"Đã lưu trọng số phát hiện lỗi tốt nhất tại: {output_weights}")
    else:
        raise FileNotFoundError(f"Không tìm thấy tệp best.pt sau huấn luyện: {best_pt}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Huấn luyện YOLO phát hiện lỗi PCB trực tiếp")
    parser.add_argument(
        "--dataset",
        default=Path("data/pcb_dataset/pcb-defect-dataset"),
        type=Path,
        help="Thư mục gốc chứa train/val/test",
    )
    parser.add_argument(
        "--weights",
        default=Path("models/yolo11n.pt"),
        type=Path,
        help="Đường dẫn trọng số khởi tạo YOLO",
    )
    parser.add_argument(
        "--out",
        default=Path("models/pcb_detect_best.pt"),
        type=Path,
        help="Đường dẫn lưu trọng số tốt nhất sau huấn luyện",
    )
    parser.add_argument("--epochs", default=12, type=int, help="Số epoch huấn luyện")
    parser.add_argument("--imgsz", default=640, type=int, help="Kích thước ảnh đầu vào")
    parser.add_argument("--batch", default=16, type=int, help="Kích thước batch")
    parser.add_argument("--workers", default=0, type=int, help="Số worker nạp dữ liệu")
    parser.add_argument(
        "--fraction",
        default=1.0,
        type=float,
        help="Tỷ lệ dữ liệu train sử dụng (0.0-1.0, giảm xuống 0.25 để thử nghiệm nhanh)",
    )
    parser.add_argument("--mosaic", default=0.0, type=float, help="Xác suất augment mosaic (0.0-1.0)")
    parser.add_argument(
        "--cache",
        default="false",
        choices=["false", "ram", "disk"],
        help="Chế độ cache ảnh (false/ram/disk)",
    )
    args = parser.parse_args()

    cache_val: bool | str = False if args.cache == "false" else args.cache
    train_detector(
        dataset_dir=args.dataset,
        base_weights=args.weights,
        output_weights=args.out,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        workers=args.workers,
        fraction=args.fraction,
        mosaic=args.mosaic,
        cache=cache_val,
    )


if __name__ == "__main__":
    main()
