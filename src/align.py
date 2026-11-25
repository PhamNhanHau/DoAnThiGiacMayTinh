"""Căn chỉnh ảnh mạch kiểm tra khớp góc xoay và vị trí với ảnh mạch gốc."""

import cv2
import numpy as np


def align_image_orb(
    reference_img: np.ndarray,
    test_img: np.ndarray,
    max_features: int = 2000,
    good_match_ratio: float = 0.2,
) -> np.ndarray:
    """Căn chỉnh ảnh kiểm tra theo ảnh gốc bằng đặc trưng ORB và ma trận Homography."""
    ref_gray = cv2.cvtColor(reference_img, cv2.COLOR_BGR2GRAY)
    test_gray = cv2.cvtColor(test_img, cv2.COLOR_BGR2GRAY)

    # Trích xuất điểm đặc trưng bằng ORB
    orb = cv2.ORB_create(max_features)
    kp_ref, des_ref = orb.detectAndCompute(ref_gray, None)
    kp_test, des_test = orb.detectAndCompute(test_gray, None)

    if des_ref is None or des_test is None:
        raise ValueError("Không trích xuất được đặc trưng ảnh để căn chỉnh.")

    # Khớp điểm đặc trưng bằng khoảng cách Hamming
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = sorted(matcher.match(des_test, des_ref), key=lambda m: m.distance)

    num_good = max(10, int(len(matches) * good_match_ratio))
    good_matches = matches[:num_good]
    if len(good_matches) < 4:
        raise ValueError("Số điểm khớp quá ít (< 4), không thể tính ma trận căn chỉnh.")

    pts_test = np.float32([kp_test[m.queryIdx].pt for m in good_matches]).reshape(-1, 1, 2)
    pts_ref = np.float32([kp_ref[m.trainIdx].pt for m in good_matches]).reshape(-1, 1, 2)

    # Tính ma trận biến đổi phối cảnh (Homography) và biến đổi ảnh kiểm tra
    homography, _ = cv2.findHomography(pts_test, pts_ref, cv2.RANSAC, 5.0)
    if homography is None:
        raise RuntimeError("Không tìm được ma trận Homography hợp lệ.")

    height, width = reference_img.shape[:2]
    aligned = cv2.warpPerspective(test_img, homography, (width, height))
    return aligned
