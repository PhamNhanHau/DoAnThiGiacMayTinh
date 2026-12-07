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


def _normalize_brightness_contrast(
    ref_gray: np.ndarray,
    test_gray: np.ndarray,
    valid_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Căn chỉnh độ sáng/độ tương phản trung bình của ảnh kiểm tra theo ảnh gốc."""
    if valid_mask is not None and np.any(valid_mask > 0):
        mask_bool = valid_mask > 0
        ref_vals = ref_gray[mask_bool].astype(np.float64)
        test_vals = test_gray[mask_bool].astype(np.float64)
    else:
        ref_vals = ref_gray.astype(np.float64)
        test_vals = test_gray.astype(np.float64)

    test_std = float(np.std(test_vals))
    if test_std < 1e-6:
        return test_gray

    ref_mean = float(np.mean(ref_vals))
    ref_std = float(np.std(ref_vals))
    test_mean = float(np.mean(test_vals))

    adjusted = (test_gray.astype(np.float64) - test_mean) * (ref_std / test_std) + ref_mean
    return np.clip(adjusted, 0, 255).astype(np.uint8)


def detect_defects(
    reference_img: np.ndarray,
    aligned_test_img: np.ndarray,
    min_area: int = 80,
    min_diff_thresh: int = 40,
    valid_mask: np.ndarray | None = None,
    normalize_lighting: bool = True,
    open_kernel_size: int = 5,
) -> tuple[list[tuple[int, int, int, int]], np.ndarray]:
    """So sánh ảnh kiểm tra (đã căn chỉnh) với ảnh gốc bằng kết hợp SSIM + AbsDiff.

    Tham số:
        - `min_area`: Diện tích contour tối thiểu để tính là lỗi.
        - `min_diff_thresh`: Ngưỡng sai khác tối thiểu (0..255) giúp ngăn Otsu báo lỗi giả
          khi hai ảnh giống nhau hoặc chỉ lệch nhiễu nhỏ.
        - `valid_mask`: Mặt nạ nhị phân (0/255) vùng ảnh hợp lệ sau `warpPerspective`.
        - `normalize_lighting`: Chuẩn hóa độ sáng/tương phản giữa hai ảnh trước khi so sánh.
        - `open_kernel_size`: Kích thước kernel elip cho phép mở hình thái học (`MORPH_OPEN`)
          để loại bỏ các dải nhiễu cạnh mảnh (1–2 px) dọc mép đường mạch.

    Trả về:
        - Danh sách tọa độ khung bao (x, y, w, h) của các vùng nghi lỗi.
        - Ảnh kết quả đã vẽ khung đỏ quanh vùng nghi lỗi.
    """
    if reference_img.shape != aligned_test_img.shape:
        raise ValueError("Kích thước ảnh gốc và ảnh kiểm tra không khớp nhau.")

    if valid_mask is not None and valid_mask.shape[:2] != reference_img.shape[:2]:
        raise ValueError("Kích thước mặt nạ hợp lệ không khớp với kích thước ảnh.")

    # Chuyển sang ảnh xám, chuẩn hóa ánh sáng (nếu bật) và làm mờ nhẹ để giảm nhiễu
    ref_gray = cv2.cvtColor(reference_img, cv2.COLOR_BGR2GRAY)
    test_gray = cv2.cvtColor(aligned_test_img, cv2.COLOR_BGR2GRAY)

    # Thu hẹp nhẹ mặt nạ hợp lệ để tránh viền đen loang vào cửa sổ Gaussian 11x11 của SSIM
    effective_mask: np.ndarray | None = None
    if valid_mask is not None:
        border_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (13, 13))
        effective_mask = cv2.erode(valid_mask, border_kernel, iterations=1)

    if normalize_lighting:
        test_gray = _normalize_brightness_contrast(ref_gray, test_gray, effective_mask)

    ref_blur = cv2.GaussianBlur(ref_gray, (3, 3), 0)
    test_blur = cv2.GaussianBlur(test_gray, (3, 3), 0)

    # Kết hợp sai khác cấu trúc SSIM và sai khác cường độ điểm ảnh (AbsDiff)
    ssim_map = compute_ssim_map(ref_blur, test_blur)
    ssim_diff = ((1.0 - ssim_map) * 255).astype(np.uint8)
    abs_diff = cv2.absdiff(ref_blur, test_blur)

    if effective_mask is not None:
        ssim_diff = cv2.bitwise_and(ssim_diff, ssim_diff, mask=effective_mask)
        abs_diff = cv2.bitwise_and(abs_diff, abs_diff, mask=effective_mask)

    # Phân ngưỡng Otsu có chặn dưới `min_diff_thresh` để tránh báo lỗi giả khi mạch bình thường
    otsu_ssim, _ = cv2.threshold(ssim_diff, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    _, thresh_ssim = cv2.threshold(
        ssim_diff, max(int(otsu_ssim), int(min_diff_thresh)), 255, cv2.THRESH_BINARY
    )

    otsu_abs, _ = cv2.threshold(abs_diff, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    _, thresh_abs = cv2.threshold(
        abs_diff, max(int(otsu_abs), int(min_diff_thresh)), 255, cv2.THRESH_BINARY
    )

    thresh = cv2.bitwise_and(thresh_ssim, thresh_abs)
    if effective_mask is not None:
        thresh = cv2.bitwise_and(thresh, thresh, mask=effective_mask)

    # Lọc hình thái học để loại bỏ dải nhiễu cạnh mảnh (1-2 px) và nối liền vùng lỗi
    k_open = max(1, int(open_kernel_size))
    open_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_open, k_open))
    cleaned = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, open_kernel, iterations=1)
    dilate_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    cleaned = cv2.dilate(cleaned, dilate_kernel, iterations=2)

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
