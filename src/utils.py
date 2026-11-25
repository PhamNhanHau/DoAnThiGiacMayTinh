"""Các hàm tiện ích đọc, lưu và kiểm tra ảnh mạch in (PCB)."""

from pathlib import Path
import cv2
import numpy as np


def read_image(image_path: str | Path) -> np.ndarray:
    """Đọc ảnh màu (BGR) từ đường dẫn, hỗ trợ đường dẫn có dấu tiếng Việt."""
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp ảnh: {path}")

    # Dùng numpy.fromfile + cv2.imdecode để tránh lỗi đường dẫn Unicode trên Windows
    raw_bytes = np.fromfile(str(path), dtype=np.uint8)
    image = cv2.imdecode(raw_bytes, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Không thể giải mã tệp ảnh (có thể bị hỏng): {path}")
    return image


def save_image(image: np.ndarray, output_path: str | Path) -> None:
    """Lưu ảnh ra đĩa, tự động tạo thư mục cha nếu chưa tồn tại."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    ext = path.suffix or ".png"
    success, encoded = cv2.imencode(ext, image)
    if not success:
        raise RuntimeError(f"Không thể mã hóa ảnh để lưu tới: {path}")
    encoded.tofile(str(path))
