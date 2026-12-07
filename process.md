# Tiến độ & Lộ trình Đồ án: Nhận diện Mạch lỗi (PCB Defect Detection)

> **Cập nhật lần cuối:** 2026-12-07  
> **Kiến trúc:** Hybrid — Xử lý ảnh truyền thống (`OpenCV + ORB + SSIM`) kết hợp Deep Learning (`PyTorch / Ultralytics YOLO`).

---

## 1. Tổng quan hiện trạng

| Thành phần | Tệp / Thư mục | Trạng thái | Ghi chú |
| :--- | :--- | :---: | :--- |
| Khởi tạo cấu trúc dự án | `README.md`, `requirements.txt`, `.venv/` | Hoàn thành | Đã cài PyTorch `2.14.1+cu130` (CUDA RTX 3050) |
| Tiện ích đọc/lưu ảnh | `src/utils.py` | Hoàn thành | Hỗ trợ đường dẫn Unicode trên Windows |
| Căn chỉnh ảnh (Alignment) | `src/align.py` | Hoàn thành (v2) | `ORB + RANSAC Homography` + tinh chỉnh `ECC Affine` + `valid_mask` |
| Phát hiện sai khác (Detection) | `src/detect.py` | Hoàn thành (v2) | Kết hợp `SSIM + AbsDiff` + chuẩn hóa sáng + `MORPH_OPEN 5×5` |
| Bộ phân loại lỗi (AI) | `src/classifier.py`, `src/train_classifier.py` | Hoàn thành (v1) | Đã train `models/pcb_cls_best.pt` (`top1_acc = 92.0%`, 7 lớp) |
| Phát hiện lỗi trực tiếp (AI) | `src/train_detect.py` | Hoàn thành (v1) | Đã train `models/pcb_detect_best.pt` (`mAP50 = 0.589`, 4 epochs / 25% data) |
| Chuẩn bị dữ liệu ROI & Mẫu | `src/prepare_roi_dataset.py`, `src/create_hybrid_samples.py` | Hoàn thành | Đã cắt 2.660 ảnh ROI (7 lớp) và tạo 3 cặp ảnh màu mẫu |
| Pipeline CLI chính | `main.py` | Hoàn thành (v2) | Hỗ trợ 2 chế độ: **Hybrid** (`--ref`) và **Direct YOLO** (`--detect-model`) |
| Kiểm thử môi trường | `check_env.py` | Hoàn thành | Xác nhận GPU RTX 3050 CUDA & smoke test |
| Dữ liệu ảnh màu công nghiệp | `data/pcb_dataset/`, `data/roi_dataset/` | Hoàn thành (local) | 10.668 ảnh màu Kaggle 600×600 (đã ignore trên Git) |
| Thử nghiệm & phân tích | `notebooks/` | Chưa có | Chưa có notebook trực quan hóa từng bước |

---

## 2. Lộ trình chi tiết các bước tiếp theo

### Giai đoạn 1: Kiểm tra môi trường & Chuẩn bị dữ liệu (Ưu tiên cao)
- [x] Chạy `python check_env.py` để xác nhận môi trường `.venv`, phiên bản OpenCV/PyTorch (`2.14.1+cu130`) và GPU CUDA (`NVIDIA GeForce RTX 3050 Laptop GPU`) hoạt động ổn định.
- [x] Thu thập bộ dữ liệu ảnh màu công nghiệp **Printed Circuit Board (PCB) Defects** từ Kaggle (`data/pcb_dataset/pcb-defect-dataset/`, đã thêm vào `.gitignore`): tổng **10.668 ảnh màu 600×600** định dạng YOLO (`train`: 8.534, `val`: 1.066, `test`: 1.068) gồm 6 lớp lỗi: `mouse_bite`, `spur`, `missing_hole`, `short`, `open_circuit`, `spurious_copper`.
- [ ] Chuẩn bị cặp ảnh mạch gốc/mạch kiểm tra (nếu test pipeline so sánh OpenCV + SSIM) hoặc huấn luyện trực tiếp mô hình YOLO-detect trên `data/pcb_dataset/pcb-defect-dataset/data.yaml`.

### Giai đoạn 2: Trực quan hóa & Cải tiến thuật toán Xử lý ảnh (OpenCV + SSIM)
- [ ] Tạo notebook trong `notebooks/` (ví dụ `01_pipeline_exploration.ipynb`) để hiển thị từng bước trung gian: điểm khớp ORB, ảnh sau khi warp, bản đồ sai khác `1 - SSIM`, ảnh sau phân ngưỡng Otsu và contour cuối cùng.
- [x] **Xử lý chênh lệch ánh sáng:** Đã bổ sung chuẩn hóa độ sáng/độ tương phản trung bình (`_normalize_brightness_contrast`) trong `src/detect.py` trước khi tính SSIM để giảm báo lỗi giả khi ánh sáng chụp không đồng đều.
- [x] **Cải thiện bước căn chỉnh (`src/align.py`):**
  - [x] Bổ sung tinh chỉnh căn chỉnh mức sub-pixel bằng **ECC Affine** (`_refine_alignment_ecc`) sau bước ORB + Homography (có fallback an toàn về ORB nếu không hội tụ).
  - [ ] *(Tùy chọn)* Thử nghiệm so sánh `ORB` với `SIFT` hoặc `AKAZE` cho các mạch chụp thực tế ít đặc trưng góc cạnh.
- [ ] **Cải thiện phát hiện vùng lỗi (`src/detect.py`):**
  - [x] Loại bỏ vùng viền đen sinh ra sau `warpPerspective` bằng mặt nạ hợp lệ (`valid_mask` từ `align_image_orb(..., return_mask=True)`).
  - [x] Chặn dưới ngưỡng Otsu bằng `min_diff_thresh` (mặc định `40`, tùy chỉnh qua `--min-diff` ở `main.py`) để không báo lỗi giả khi mạch hoàn toàn bình thường.
  - [x] Kết hợp **SSIM + AbsDiff** và lọc hình thái học `MORPH_OPEN` kernel elip `5×5` (`--open-kernel`) để triệt tiêu dải nhiễu cạnh mảnh 1–2 px dọc mép đường mạch (giảm báo lỗi giả trên DeepPCB từ 47–89 vùng xuống khớp đúng 7–9 lỗi thật; 10 ảnh đầu `test.txt` đạt **Precision 92.7%, Recall 98.7%, F1 0.956**).
  - [ ] Hỗ trợ gộp các bounding box ở gần nhau (NMS / box merging) khi cần.

### Giai đoạn 3: Xây dựng & Huấn luyện mô hình Deep Learning (Phân loại & Phát hiện lỗi)
- [x] Viết script cắt tập ảnh ROI (`src/prepare_roi_dataset.py`) cho 6 lớp lỗi + lớp `normal` (lọc false positive) từ bộ Kaggle (`data/roi_dataset/`: 2.100 ảnh train, 560 ảnh val).
- [x] Huấn luyện mô hình phân loại ROI **YOLO11n-cls** (`src/train_classifier.py`, 5 epochs, `128×128`) trên RTX 3050 -> lưu `models/pcb_cls_best.pt` đạt **`top1_acc = 92.0%`**, `0.5ms/ảnh`.
- [x] Huấn luyện mô hình phát hiện trực tiếp **YOLO11n-detect** (`src/train_detect.py`, dừng sau 4 epochs trên 25% dữ liệu) -> lưu `models/pcb_detect_best.pt` đạt `mAP50 = 0.589` (`Precision = 0.605`, `Recall = 0.693`).
- [x] Tích hợp song song 2 chế độ vào `main.py`: **Hybrid** (`--ref` + `--test` + `--model`) và **Direct YOLO** (`--test` + `--detect-model`), kèm 3 cặp ảnh màu công nghiệp mẫu (`src/create_hybrid_samples.py`).
- [ ] Huấn luyện sâu hơn bản `pcb_detect_best.pt` khi có thời gian (ví dụ `--epochs 30 --fraction 1.0`) và chạy kiểm chứng đầu-cuối cả 2 chế độ trên ảnh màu mẫu.

### Giai đoạn 4: Đánh giá định lượng & Kiểm thử tự động
- [ ] Xây dựng bộ đánh giá trên tập test có nhãn ground-truth: đo **Precision, Recall, F1-score, IoU, Confusion Matrix** và **thời gian xử lý trung bình (ms/ảnh)**.
- [ ] Hỗ trợ xử lý hàng loạt (batch mode) cho cả thư mục ảnh và xuất báo cáo tổng hợp (`JSON` / `CSV`) gồm danh sách lỗi, tọa độ và độ tin cậy.
- [ ] Viết unit test (`tests/`) cho các module lõi (`align`, `detect`, `utils`).

### Giai đoạn 5: Giao diện Demo & Hoàn thiện Đồ án
- [ ] Xây dựng giao diện trực quan bằng **Streamlit** hoặc **Gradio** cho phép tải ảnh mạch gốc + mạch kiểm tra, kéo thanh trượt chỉnh ngưỡng (`min_area`, `ssim_threshold`), xem ảnh so sánh trực tiếp và tải kết quả.
- [ ] Cập nhật `README.md` với ảnh minh họa kết quả, bảng chỉ số đánh giá và hướng dẫn tái lập thí nghiệm.
- [ ] Tổng hợp biểu đồ, bảng kết quả và kịch bản demo phục vụ báo cáo đồ án.

---

## 3. Nhật ký tiến độ (Progress Log)

- **2026-11-25:** Khởi tạo cấu trúc thư mục dự án, cài đặt `.venv`, viết các module nền tảng (`src/utils.py`, `src/align.py`, `src/detect.py`, `src/classifier.py`, `check_env.py`, `README.md`).
- **2026-12-07:**
  - Cập nhật PyTorch CUDA `2.14.1+cu130` cho GPU RTX 3050; nâng cấp `src/align.py` (ECC sub-pixel + `valid_mask`) và `src/detect.py` (`SSIM + AbsDiff` + chuẩn hóa sáng + `MORPH_OPEN 5×5`).
  - Tải bộ ảnh màu PCB công nghiệp từ Kaggle (10.668 ảnh, 6 lớp lỗi), nâng cấp `main.py` hỗ trợ 2 chế độ (Hybrid & Direct YOLO), tạo tập ROI 7 lớp và huấn luyện thành công `models/pcb_cls_best.pt` (`top1_acc = 92.0%`) cùng checkpoint `models/pcb_detect_best.pt` (`mAP50 = 0.589`).
  - Tạo 3 cặp ảnh màu mẫu cho chế độ Hybrid, cập nhật `process.md` và đẩy tiến độ lên GitHub.
