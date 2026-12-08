"""Mô-đun phân loại lỗi bằng Deep Learning (PyTorch / Ultralytics YOLO).

Giai đoạn 2 của quy trình kết hợp (Hybrid):
Nhận các vùng ảnh cắt (ROI) nghi lỗi từ bước OpenCV để phân loại loại lỗi cụ thể
(ví dụ: thiếu linh kiện, đứt mạch, chập mạch, lệch chân linh kiện...).
"""

import os
from pathlib import Path
import numpy as np


class DefectClassifier:
    """Bộ phân loại vùng lỗi PCB sử dụng mô hình Deep Learning."""

    def __init__(self, model_path: str | Path | None = None) -> None:
        """Khởi tạo bộ phân loại; truyền đường dẫn trọng số (.pt) khi đã train xong."""
        self.model_path = Path(model_path) if model_path else None
        self.model = None

        if self.model_path is not None:
            self._load_model()

    def _load_model(self) -> None:
        """Tải mô hình từ tệp trọng số."""
        if not self.model_path or not self.model_path.exists():
            raise FileNotFoundError(f"Không tìm thấy tệp trọng số mô hình: {self.model_path}")

        try:
            os.environ.setdefault("YOLO_CONFIG_DIR", str(Path("runs/.ultralytics").resolve()))
            from ultralytics import YOLO  # Import trễ để không bắt buộc khi chỉ chạy OpenCV
        except ImportError as exc:
            raise ImportError(
                "Chưa cài thư viện 'ultralytics'. Hãy cài đặt trước khi dùng bộ phân loại AI."
            ) from exc

        self.model = YOLO(str(self.model_path))

    def classify_crop(self, crop_img: np.ndarray) -> tuple[str, float]:
        """Phân loại một vùng ảnh cắt nghi lỗi, trả về (nhãn_lỗi, độ_tin_cậy)."""
        if self.model is None:
            # Trả về nhãn mặc định khi chưa nạp mô hình AI
            return "nghi_loi", 0.0

        results = self.model.predict(crop_img, verbose=False)
        if not results or results[0].probs is None:
            return "khong_xac_dinh", 0.0

        probs = results[0].probs
        top_idx = int(probs.top1)
        confidence = float(probs.top1conf)
        label = str(results[0].names[top_idx])
        return label, confidence
