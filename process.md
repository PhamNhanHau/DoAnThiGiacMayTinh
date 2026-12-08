# Tiến độ & Lộ trình Đồ án: Nhận diện Mạch lỗi (PCB Defect Detection)

> **Cập nhật lần cuối:** 2026-12-08  
> **Kiến trúc:** Song song 2 chế độ — **Hybrid** (`OpenCV ORB+ECC + SSIM+AbsDiff + YOLO11n-cls`) và **Direct YOLO** (`YOLO11n Object Detection`).

---

## 1. Tổng quan hiện trạng

| Thành phần | Tệp / Thư mục | Trạng thái | Ghi chú |
| :--- | :--- | :---: | :--- |
| Khởi tạo cấu trúc dự án | `README.md`, `requirements.txt`, `.venv/` | Hoàn thành | PyTorch `2.14.1+cu130` (CUDA RTX 3050); hỗ trợ cộng sự chạy CPU |
| Tiện ích đọc/lưu ảnh | `src/utils.py` | Hoàn thành | Hỗ trợ đường dẫn Unicode trên Windows |
| Căn chỉnh ảnh (Alignment) | `src/align.py` | Hoàn thành (v2) | `ORB + RANSAC Homography` + tinh chỉnh `ECC Affine` + `valid_mask` |
| Phát hiện sai khác (Detection) | `src/detect.py` | Hoàn thành (v2) | Kết hợp `SSIM + AbsDiff` + chuẩn hóa sáng + `MORPH_OPEN` |
| Bộ phân loại lỗi (AI) | `src/classifier.py`, `src/train_classifier.py` | Hoàn thành (v1) | `models/pcb_cls_best.pt` (`top1_acc = 92.0%`, 7 lớp, `0.5 ms/ảnh`) |
| Phát hiện lỗi trực tiếp (AI) | `src/train_detect.py` | Hoàn thành (v2) | Chốt 20ep / 100% data (`models/pcb_detect_best.pt`): tập `test` **P=97.8%, R=96.3%, F1=97.1%, mAP50=96.7%** (`val mAP50=98.8%`) |
| Đánh giá định lượng | `src/evaluate.py` | Hoàn thành | Chấm điểm tập `val`/`test`, xuất báo cáo JSON & Markdown (`runs/eval/`) |
| Chuẩn bị dữ liệu ROI & Mẫu | `src/prepare_roi_dataset.py`, `src/create_hybrid_samples.py` | Hoàn thành | 2.660 ảnh ROI (7 lớp) + 6 cặp ảnh màu công nghiệp đủ 6/6 lớp lỗi |
| Pipeline CLI chính | `main.py` | Hoàn thành (v2) | Hỗ trợ đơn ảnh & hàng loạt (`--test-dir`/`--ref-dir`) cho cả **Hybrid** và **Direct YOLO** |
| Giao diện Web Demo | `app.py`, `web/index.html` | Hoàn thành | Web UI trực quan (Tornado), 1-click chọn 6 mẫu lỗi, tải ảnh/JSON, tùy chọn CPU/GPU |
| Kiểm thử tự động | `tests/test_core_pipeline.py`, `check_env.py` | Hoàn thành | 8/8 unit tests (`unittest`) đạt chuẩn; xác nhận GPU RTX 3050 CUDA |
| Báo cáo đồ án & Hình minh họa | `Documents/BaoCao_DoAn_PCB_Defect_Detection.docx`, `src/export_report_figures.py`, `src/generate_report_docx.py` | Hoàn thành | 7 hình báo cáo độ phân giải cao + báo cáo Word hoàn chỉnh chuẩn mục lục tự động |
| Dữ liệu ảnh màu công nghiệp | `data/pcb_dataset/`, `data/roi_dataset/` | Hoàn thành (local) | 10.668 ảnh màu Kaggle 600×600 (đã ignore trên Git) |
| Thử nghiệm & phân tích | `notebooks/01_pipeline_exploration.ipynb` | Hoàn thành | Trực quan hóa ORB+ECC, bản đồ `1-SSIM` & `AbsDiff`, ROI, so sánh Hybrid vs Direct và biểu đồ training |

---

## 2. Lộ trình chi tiết các bước

### Giai đoạn 1: Kiểm tra môi trường & Chuẩn bị dữ liệu
- [x] Chạy `python check_env.py` xác nhận `.venv`, OpenCV `5.1.0`, PyTorch `2.14.1+cu130` và GPU CUDA (`NVIDIA GeForce RTX 3050 Laptop GPU`).
- [x] Thu thập bộ dữ liệu ảnh màu công nghiệp **Printed Circuit Board (PCB) Defects** từ Kaggle (`data/pcb_dataset/pcb-defect-dataset/`): **10.668 ảnh màu 600×600** định dạng YOLO (`train`: 8.534, `val`: 1.066, `test`: 1.068), 6 lớp lỗi (`mouse_bite`, `spur`, `missing_hole`, `short`, `open_circuit`, `spurious_copper`).
- [x] Tạo 6 cặp ảnh mẫu công nghiệp đủ 6/6 lớp lỗi (`data/reference/` & `data/test/`) phục vụ kiểm thử và demo chế độ Hybrid.

### Giai đoạn 2: Trực quan hóa & Cải tiến thuật toán Xử lý ảnh (OpenCV + SSIM)
- [x] Tạo notebook trong `notebooks/` (`01_pipeline_exploration.ipynb`) minh họa từng bước trung gian: điểm khớp ORB, ảnh sau warp, bản đồ `1 - SSIM`, ngưỡng Otsu, contour, ROI, so sánh Hybrid vs Direct và biểu đồ training.
- [x] Chuẩn hóa độ sáng/độ tương phản trung bình (`_normalize_brightness_contrast`) trong `src/detect.py`.
- [x] Tinh chỉnh căn chỉnh mức sub-pixel bằng **ECC Affine** (`_refine_alignment_ecc`) trong `src/align.py` (kèm fallback an toàn về ORB).
- [x] Loại bỏ vùng viền đen sau `warpPerspective` bằng `valid_mask` + chặn dưới ngưỡng Otsu bằng `min_diff_thresh` + kết hợp `SSIM & AbsDiff` + lọc hình thái `MORPH_OPEN`.
- [ ] *(Tùy chọn)* Gộp các bounding box ở gần nhau (NMS / box merging) khi cần.

### Giai đoạn 3: Xây dựng & Huấn luyện mô hình Deep Learning
- [x] Cắt tập ảnh ROI 7 lớp (`src/prepare_roi_dataset.py` -> `data/roi_dataset/`: 2.100 train, 560 val).
- [x] Huấn luyện bộ phân loại ROI **YOLO11n-cls** (`models/pcb_cls_best.pt`, 5 epochs, `128×128`) đạt **`top1_acc = 92.0%`**, `0.5 ms/ảnh`.
- [x] Hoàn tất mốc huấn luyện nhanh **YOLO11n-detect** (8 epochs, 25% dữ liệu, lưu dự phòng tại `models/pcb_detect_ep8_f025.pt`, tập `val` `mAP50 = 0.660`, tập `test` `mAP50 = 0.628`).
- [x] Tích hợp song song 2 chế độ vào `main.py` và xác minh đầu-cuối trên cả 3 mẫu ảnh công nghiệp: **Hybrid** và **Direct YOLO** đều đạt **4/4 lỗi (0 lỗi giả)**.
- [x] Hoàn tất fine-tune sâu **20 epochs trên 100% dữ liệu** (`runs/detect/pcb_defect_full` -> `models/pcb_detect_best.pt`): tập `val` đạt **Precision `97.8%`, Recall `96.7%`, mAP50 `98.8%`, mAP50-95 `54.1%`**.

### Giai đoạn 4: Đánh giá định lượng & Kiểm thử tự động
- [x] Xây dựng script đánh giá định lượng [src/evaluate.py](src/evaluate.py) đo Precision, Recall, F1, mAP50, mAP50-95 theo từng lớp và tốc độ suy luận (ms/ảnh), xuất báo cáo JSON/Markdown.
- [x] Chạy đánh giá mốc 8 epoch trên 1.068 ảnh tập `test` (`3.7 ms/ảnh`, `P = 0.685`, `R = 0.828`, `mAP50 = 0.628`).
- [x] Chạy đánh giá bản chốt cuối 20 epoch trên 1.068 ảnh tập `test`: **Precision `97.84%`, Recall `96.30%`, F1 `97.06%`, mAP50 `96.67%`, mAP50-95 `51.61%`** (báo cáo lưu tại `runs/eval/eval_pcb_detect_best_test.md`).
- [x] Bổ sung bộ unit test (`tests/test_core_pipeline.py`, 8 test cases cho `utils`, `align`, `detect`, `classifier` — `unittest` pass 8/8).
- [x] Hỗ trợ xử lý hàng loạt (batch mode `--test-dir` / `--ref-dir`) cho thư mục ảnh qua `main.py`, xuất ảnh kết quả kèm báo cáo tổng hợp `batch_report.json` và `batch_report.csv`.

### Giai đoạn 5: Giao diện Demo & Hoàn thiện Đồ án
- [x] Xây dựng giao diện **Web Demo trực quan** (`app.py` + `web/index.html`, chạy tại `http://127.0.0.1:8501`) hỗ trợ cả Hybrid & Direct YOLO, chỉnh tham số trực tiếp, phóng to ảnh và tải kết quả PNG/JSON.
- [x] Cập nhật `README.md` với hướng dẫn cài đặt GPU/CPU cho cộng sự, cách chạy Web Demo/CLI và bảng kết quả benchmark.
- [x] Tổng hợp 7 hình minh họa độ phân giải cao (`src/export_report_figures.py` -> `data/output/report_figures/`), bảng so sánh sau mốc 20 epoch và hoàn thiện báo cáo Word chuẩn học thuật (`Documents/BaoCao_DoAn_PCB_Defect_Detection.docx`).

---

## 3. Nhật ký tiến độ (Progress Log)

- **2026-11-25:** Khởi tạo cấu trúc dự án, cài đặt `.venv`, viết các module nền tảng (`src/utils.py`, `src/align.py`, `src/detect.py`, `src/classifier.py`, `check_env.py`, `README.md`).
- **2026-12-07:**
  - Nâng cấp PyTorch CUDA `2.14.1+cu130` (RTX 3050), cải tiến `src/align.py` (ECC + `valid_mask`) và `src/detect.py` (`SSIM + AbsDiff` + chuẩn hóa sáng + `MORPH_OPEN`).
  - Tải bộ ảnh màu PCB công nghiệp từ Kaggle (10.668 ảnh), nâng cấp `main.py` hỗ trợ 2 chế độ, huấn luyện `models/pcb_cls_best.pt` (`top1_acc = 92.0%`) và checkpoint đầu của `models/pcb_detect_best.pt`.
- **2026-12-08:**
  - Bổ sung cờ `--resume` và `--name` cho `src/train_detect.py`; hoàn tất mốc 8 epochs (`fraction=0.25`, `val mAP50 = 0.660`).
  - Khắc phục lỗi cảnh báo `AppData` trong `src/classifier.py`; xác minh end-to-end cả 2 chế độ **Hybrid** (`--min-area 30 --min-diff 40 --open-kernel 3`) và **Direct YOLO** trên 3 mẫu công nghiệp đạt **4/4 lỗi (100%)**.
  - Tạo `src/evaluate.py` và chạy đánh giá mốc 8 epoch trên 1.068 ảnh tập `test` (`mAP50 = 0.628`, `Recall = 0.828`, `3.7 ms/ảnh`).
  - Xây dựng và xác minh giao diện **Web Demo** (`app.py` + `web/index.html`) chạy tại `http://127.0.0.1:8501`.
  - Hoàn tất fine-tune sâu 20 epochs trên 100% dữ liệu (`runs/detect/pcb_defect_full` -> `models/pcb_detect_best.pt`): tập `val` đạt **`mAP50 = 98.8%`**, tập `test` (1.068 ảnh) đạt **Precision `97.84%`, Recall `96.30%`, F1 `97.06%`, mAP50 `96.67%`, mAP50-95 `51.61%`** (`7.01 ms/ảnh`); cập nhật `README.md`, `process.md` và notebook `01_pipeline_exploration.ipynb`.
