"""Bộ unit test cho các module lõi: utils, align, detect, classifier."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from src.align import align_image_orb
from src.classifier import DefectClassifier
from src.detect import compute_ssim_map, detect_defects
from src.utils import read_image, save_image


def _make_synthetic_pcb(width: int = 320, height: int = 320) -> np.ndarray:
    """Tạo ảnh mạch PCB giả lập giàu đặc trưng góc cạnh để kiểm thử ổn định."""
    img = np.full((height, width, 3), (35, 95, 35), dtype=np.uint8)
    # Vẽ các đường mạch và pad đồng đặc trưng
    for i in range(40, width - 30, 45):
        cv2.line(img, (i, 25), (i, height - 25), (80, 195, 210), 4)
        cv2.line(img, (25, i), (width - 25, i), (80, 195, 210), 3)
    for cx, cy in [(70, 70), (240, 75), (75, 240), (245, 245), (160, 160)]:
        cv2.circle(img, (cx, cy), 14, (120, 220, 235), -1)
        cv2.circle(img, (cx, cy), 5, (20, 40, 20), -1)
    cv2.rectangle(img, (110, 110), (205, 145), (45, 45, 50), -1)
    cv2.rectangle(img, (110, 110), (205, 145), (210, 210, 210), 2)
    return img


class TestUtils(unittest.TestCase):
    def test_save_and_read_unicode_path(self) -> None:
        img = _make_synthetic_pcb(128, 128)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "thư_mục_tiếng_việt" / "ảnh_mạch_pcb.png"
            save_image(img, target)
            self.assertTrue(target.exists())
            loaded = read_image(target)
            self.assertEqual(loaded.shape, img.shape)
            self.assertTrue(np.array_equal(loaded, img))

    def test_read_missing_file_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            read_image(Path("data/khong_ton_tai_12345.png"))


class TestAlignAndDetect(unittest.TestCase):
    def setUp(self) -> None:
        self.ref = _make_synthetic_pcb()

    def test_ssim_identical_images(self) -> None:
        gray = cv2.cvtColor(self.ref, cv2.COLOR_BGR2GRAY)
        ssim_map = compute_ssim_map(gray, gray)
        self.assertGreaterEqual(float(ssim_map.min()), 0.99)
        self.assertLessEqual(float(ssim_map.max()), 1.0)

    def test_align_rotated_shifted_and_no_false_positive(self) -> None:
        h, w = self.ref.shape[:2]
        mat = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), 4.0, 1.0)
        mat[0, 2] += 8.0
        mat[1, 2] -= 6.0
        warped = cv2.warpAffine(self.ref, mat, (w, h))
        bright = np.clip(warped.astype(np.int16) + 20, 0, 255).astype(np.uint8)

        aligned, valid_mask = align_image_orb(self.ref, bright, return_mask=True, refine_ecc=True)
        self.assertEqual(aligned.shape, self.ref.shape)
        self.assertEqual(valid_mask.shape, (h, w))

        boxes, _ = detect_defects(
            self.ref,
            aligned,
            min_area=40,
            min_diff_thresh=40,
            valid_mask=valid_mask,
            open_kernel_size=3,
        )
        self.assertEqual(len(boxes), 0, f"Không được báo lỗi giả trên mạch chuẩn, nhưng tìm thấy: {boxes}")

    def test_align_without_mask_and_without_ecc(self) -> None:
        aligned = align_image_orb(self.ref, self.ref.copy(), return_mask=False, refine_ecc=False)
        self.assertEqual(aligned.shape, self.ref.shape)

    def test_detect_synthetic_defect(self) -> None:
        defective = self.ref.copy()
        # Tạo lỗi chấm đồng thừa rõ rệt tại tâm (160, 210)
        cv2.circle(defective, (160, 210), 12, (255, 255, 255), -1)

        boxes, vis = detect_defects(
            self.ref,
            defective,
            min_area=30,
            min_diff_thresh=40,
            open_kernel_size=3,
        )
        self.assertEqual(vis.shape, self.ref.shape)
        self.assertEqual(len(boxes), 1, f"Kỳ vọng phát hiện đúng 1 lỗi, nhưng tìm thấy: {boxes}")
        x, y, bw, bh = boxes[0]
        cx, cy = x + bw / 2.0, y + bh / 2.0
        self.assertLess(abs(cx - 160), 20)
        self.assertLess(abs(cy - 210), 20)


class TestClassifier(unittest.TestCase):
    def test_fallback_without_model(self) -> None:
        clf = DefectClassifier(model_path=None)
        dummy_crop = np.zeros((64, 64, 3), dtype=np.uint8)
        label, conf = clf.classify_crop(dummy_crop)
        self.assertEqual(label, "nghi_loi")
        self.assertEqual(conf, 0.0)

    def test_missing_model_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            DefectClassifier(model_path=Path("models/khong_ton_tai.pt"))


if __name__ == "__main__":
    unittest.main()
