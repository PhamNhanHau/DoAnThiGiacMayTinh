"""Phát hiện các vùng khác biệt (nghi lỗi) giữa ảnh mạch gốc và ảnh mạch kiểm tra."""

import cv2
import numpy as np


def compute_ssim_map(img1: np.ndarray, img2: np.ndarray) -> np.ndarray:
    """Tính bản đồ tương đồng cấu trúc (SSIM) thuần OpenCV + NumPy trong khoảng [0, 1]."""
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2

    f1 = img1.astype(np.float64)
    f2 = img2.astype(np.float64)

    mu1 = cv2.GaussianBlur(f1, (11, 11), 1.5)
    mu2 = cv2.GaussianBlur(f2, (11, 11), 1.5)

    mu1_sq = mu1 * mu1
    mu2_sq = mu2 * mu2
    mu1_mu2 = mu1 * mu2

    sigma1_sq = cv2.GaussianBlur(f1 * f1, (11, 11), 1.5) - mu1_sq
    sigma2_sq = cv2.GaussianBlur(f2 * f2, (11, 11), 1.5) - mu2_sq
    sigma12 = cv2.GaussianBlur(f1 * f2, (11, 11), 1.5) - mu1_mu2

    numerator = (2 * mu1_mu2 + c1) * (2 * sigma12 + c2)
    denominator = (mu1_sq + mu2_sq + c1) * (sigma1_sq + sigma2_sq + c2)
    ssim_map = numerator / denominator
    return np.clip(ssim_map, 0.0, 1.0)


def detect_defects(
    reference_img: np.ndarray,
    aligned_test_img: np.ndarray,
    min_area: int = 80,
) -> tuple[list[tuple[int, int, int, int]], np.ndarray]:
    """So sánh ảnh kiểm tra (đã căn chỉnh) với ảnh gốc bằng SSIM.

    Trả về:
        - Danh sách tọa độ khung bao (x, y, w, h) của các vùng nghi lỗi.
        - Ảnh kết quả đã vẽ khung đỏ quanh vùng nghi lỗi.
    """
    if reference_img.shape != aligned_test_img.shape:
        raise ValueError("Kích thước ảnh gốc và ảnh kiểm tra không khớp nhau.")

    # Chuyển sang ảnh xám và làm mờ nhẹ để giảm nhiễu ánh sáng
    ref_gray = cv2.GaussianBlur(cv2.cvtColor(reference_img, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    test_gray = cv2.GaussianBlur(cv2.cvtColor(aligned_test_img, cv2.COLOR_BGR2GRAY), (5, 5), 0)

    # Tính bản đồ sai khác cấu trúc SSIM (giá trị càng cao nghĩa là càng khác biệt)
    ssim_map = compute_ssim_map(ref_gray, test_gray)
    diff_uint8 = ((1.0 - ssim_map) * 255).astype(np.uint8)

    # Phân ngưỡng Otsu và lọc hình thái học để loại bỏ nhiễu nhỏ
    _, thresh = cv2.threshold(diff_uint8, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    cleaned = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)
    cleaned = cv2.dilate(cleaned, kernel, iterations=2)

    # Tìm đường viền (contour) các vùng lỗi đủ lớn
    contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes: list[tuple[int, int, int, int]] = []
    result_img = aligned_test_img.copy()

    for cnt in contours:
        if cv2.contourArea(cnt) >= min_area:
            x, y, w, h = cv2.boundingRect(cnt)
            boxes.append((x, y, w, h))
            cv2.rectangle(result_img, (x, y), (x + w, y + h), (0, 0, 255), 2)

    return boxes, result_img
