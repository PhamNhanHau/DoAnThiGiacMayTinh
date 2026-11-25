"""Kiểm tra môi trường Python, thư viện thị giác máy tính, GPU và chạy thử thuật toán."""

import sys
import cv2
import matplotlib
import numpy as np
import torch
import torchvision
import ultralytics

from src.align import align_image_orb
from src.detect import detect_defects


def create_synthetic_pcb() -> tuple[np.ndarray, np.ndarray]:
    """Tạo cặp ảnh mạch giả lập (mạch gốc và mạch có 1 lỗi thiếu linh kiện) để kiểm thử."""
    ref = np.full((300, 400, 3), (30, 90, 30), dtype=np.uint8)

    # Vẽ các đường mạch và linh kiện mẫu để ORB có đủ điểm đặc trưng
    for x in range(30, 380, 40):
        cv2.line(ref, (x, 20), (x, 280), (180, 220, 180), 2)
    for y in range(40, 270, 50):
        cv2.line(ref, (20, y), (380, y), (180, 220, 180), 2)
        for x in range(50, 360, 60):
            cv2.rectangle(ref, (x - 10, y - 8), (x + 10, y + 8), (40, 40, 40), -1)
            cv2.rectangle(ref, (x - 10, y - 8), (x + 10, y + 8), (210, 210, 210), 1)

    # Tạo mạch lỗi: xóa 1 linh kiện tại vị trí (170, 140)
    test = ref.copy()
    cv2.rectangle(test, (158, 130), (182, 150), (30, 90, 30), -1)
    return ref, test


def main() -> None:
    """In thông tin phiên bản thư viện và chạy kiểm thử nhanh quy trình phát hiện lỗi."""
    print(f"Python      : {sys.version.split()[0]}")
    print(f"OpenCV      : {cv2.__version__}")
    print(f"NumPy       : {np.__version__}")
    print(f"Matplotlib  : {matplotlib.__version__}")
    print(f"PyTorch     : {torch.__version__}")
    print(f"TorchVision : {torchvision.__version__}")
    print(f"Ultralytics : {ultralytics.__version__}")
    print(f"CUDA GPU    : {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"Tên GPU     : {torch.cuda.get_device_name(0)}")

    # Kiểm thử nhanh pipeline căn chỉnh + phát hiện lỗi
    ref_img, test_img = create_synthetic_pcb()
    aligned = align_image_orb(ref_img, test_img)
    boxes, _ = detect_defects(ref_img, aligned, min_area=50)
    print(f"Kiểm thử so sánh mạch giả lập: phát hiện {len(boxes)} vùng lỗi -> {boxes}")


if __name__ == "__main__":
    main()
