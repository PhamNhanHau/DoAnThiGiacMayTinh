"""Căn chỉnh ảnh mạch kiểm tra khớp góc xoay và vị trí với ảnh mạch gốc."""

import cv2
import numpy as np


def _refine_alignment_ecc(
    reference_img: np.ndarray,
    aligned_img: np.ndarray,
    valid_mask: np.ndarray | None = None,
    max_iters: int = 40,
    eps: float = 1e-4,
) -> tuple[np.ndarray, np.ndarray | None]:
    """Tinh chỉnh căn chỉnh ở mức sub-pixel bằng thuật toán ECC (Affine).

    Nếu ECC không hội tụ (ví dụ hai ảnh sai khác quá lớn), tự động giữ nguyên ảnh ORB.
    """
    ref_gray = cv2.cvtColor(reference_img, cv2.COLOR_BGR2GRAY)
    aligned_gray = cv2.cvtColor(aligned_img, cv2.COLOR_BGR2GRAY)

    warp_matrix = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, max_iters, eps)

    try:
        _, warp_matrix = cv2.findTransformECC(
            ref_gray,
            aligned_gray,
            warp_matrix,
            cv2.MOTION_AFFINE,
            criteria,
            inputMask=valid_mask,
        )
    except cv2.error:
        return aligned_img, valid_mask

    height, width = reference_img.shape[:2]
    refined = cv2.warpAffine(
        aligned_img,
        warp_matrix,
        (width, height),
        flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP,
    )
    refined_mask: np.ndarray | None = None
    if valid_mask is not None:
        refined_mask = cv2.warpAffine(
            valid_mask,
            warp_matrix,
            (width, height),
            flags=cv2.INTER_NEAREST + cv2.WARP_INVERSE_MAP,
        )
    return refined, refined_mask


def align_image_orb(
    reference_img: np.ndarray,
    test_img: np.ndarray,
    max_features: int = 2000,
    good_match_ratio: float = 0.2,
    return_mask: bool = False,
    refine_ecc: bool = True,
) -> np.ndarray | tuple[np.ndarray, np.ndarray]:
    """Căn chỉnh ảnh kiểm tra theo ảnh gốc bằng ORB + Homography (và tinh chỉnh ECC).

    Khi `return_mask=True`, trả về thêm mặt nạ nhị phân (0/255) đánh dấu vùng ảnh hợp lệ
    sau biến đổi phối cảnh (loại bỏ vùng viền đen sinh ra do `warpPerspective`).
    """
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

    # Tạo mặt nạ vùng hợp lệ để loại bỏ viền đen phát sinh sau warpPerspective
    ones_mask = np.full(test_img.shape[:2], 255, dtype=np.uint8)
    valid_mask = cv2.warpPerspective(
        ones_mask,
        homography,
        (width, height),
        flags=cv2.INTER_NEAREST,
    )

    if refine_ecc:
        aligned, refined_mask = _refine_alignment_ecc(reference_img, aligned, valid_mask)
        if refined_mask is not None:
            valid_mask = refined_mask

    if not return_mask:
        return aligned
    return aligned, valid_mask
