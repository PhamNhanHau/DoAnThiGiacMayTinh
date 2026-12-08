# Đồ án Thị giác Máy tính: Nhận diện Mạch lỗi PCB (PCB Defect Detection)

Hệ thống phát hiện và phân loại lỗi bo mạch in (PCB) hỗ trợ **2 chế độ song song**:
1. **Chế độ Hybrid (Có ảnh mạch gốc):** Kết hợp xử lý ảnh truyền thống (**OpenCV ORB + ECC sub-pixel + SSIM + AbsDiff**) để khoanh vùng sai khác và **YOLO11n-cls** để phân loại 6 loại lỗi (`mouse_bite`, `spur`, `missing_hole`, `short`, `open_circuit`, `spurious_copper`) + `normal`.
2. **Chế độ Direct YOLO (Không cần ảnh mạch gốc):** Sử dụng mô hình **YOLO11n Object Detection** phát hiện và phân loại trực tiếp lỗi trên ảnh mạch màu công nghiệp.

---

## Cấu trúc thư mục

```text
pcb_defect_detection/
├── app.py                        # Web Demo Server (Tornado) phục vụ giao diện trực quan
├── web/
│   └── index.html                # Giao diện Web Demo (Hybrid & Direct YOLO, tải ảnh/JSON)
├── main.py                       # CLI chính hỗ trợ cả chế độ Hybrid & Direct YOLO
├── check_env.py                  # Kiểm tra môi trường OpenCV, PyTorch, GPU CUDA
├── src/
│   ├── align.py                  # Căn chỉnh ảnh (ORB + RANSAC Homography + ECC Affine + valid_mask)
│   ├── detect.py                 # So sánh sai khác (SSIM + AbsDiff + chuẩn hóa sáng + MORPH_OPEN)
│   ├── classifier.py             # Bộ phân loại ROI dùng YOLO11n-cls
│   ├── train_classifier.py       # Huấn luyện mô hình phân loại ROI 7 lớp
│   ├── train_detect.py           # Huấn luyện / resume mô hình YOLO11n phát hiện trực tiếp
│   ├── evaluate.py               # Đánh giá định lượng trên tập val/test (xuất JSON & Markdown)
│   ├── prepare_roi_dataset.py    # Cắt ảnh ROI từ tập Kaggle để huấn luyện bộ phân loại
│   ├── create_hybrid_samples.py  # Tạo 6 cặp ảnh mẫu công nghiệp đủ 6 lớp lỗi cho chế độ Hybrid
│   ├── export_report_figures.py  # Xuất 7 hình minh họa độ phân giải cao cho báo cáo
│   ├── generate_report_docx.py   # Sinh tệp báo cáo Word chuẩn học thuật (.docx)
│   └── utils.py                  # Đọc/lưu ảnh hỗ trợ đường dẫn Unicode trên Windows
├── notebooks/
│   └── 01_pipeline_exploration.ipynb # Notebook trực quan hóa từng bước thuật toán & benchmark
├── tests/
│   └── test_core_pipeline.py     # Bộ 8 kiểm thử đơn vị (unittest) cho utils, align, detect, classifier
├── Documents/
│   └── BaoCao_DoAn_PCB_Defect_Detection.docx # Báo cáo đồ án hoàn chỉnh (Word)
├── data/
│   ├── reference/                # Ảnh mạch gốc mẫu (6 mẫu màu công nghiệp đủ 6 lớp lỗi)
│   ├── test/                     # Ảnh mạch kiểm tra mẫu (6 mẫu đủ 6 lớp lỗi)
│   └── output/                   # Ảnh kết quả đầu ra & hình báo cáo (git-ignored)
├── models/                       # Trọng số chốt cuối (pcb_detect_best.pt, pcb_cls_best.pt)
├── process.md                    # Theo dõi tiến độ & lộ trình đồ án
└── requirements.txt              # Danh sách thư viện
```

---

## Cài đặt môi trường (GPU & CPU cho cộng sự)

Tạo và kích hoạt môi trường ảo:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

- **Máy có GPU NVIDIA (khuyến nghị khi huấn luyện):**
  ```powershell
  pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130
  pip install -r requirements.txt
  ```
- **Máy cộng sự không có GPU NVIDIA (chạy hoàn toàn bình thường trên CPU):**
  ```powershell
  pip install -r requirements.txt
  ```
  > Các module OpenCV/SSIM chạy trên CPU và Ultralytics YOLO tự động fallback sang CPU khi suy luận từ tệp trọng số `.pt`.

Kiểm tra nhanh môi trường:
```powershell
python check_env.py
```

---

## Cách chạy nhanh

### 1. Chạy giao diện Web Demo trực quan (Khuyến nghị khi thuyết trình)
```powershell
python app.py
```
Mở trình duyệt tại **http://127.0.0.1:8501**:
- Chuyển đổi giữa **Hybrid** và **Direct YOLO**.
- Chọn nhanh 6 mẫu ảnh màu công nghiệp có sẵn (đủ 6/6 lớp lỗi) hoặc tải ảnh bất kỳ từ máy.
- Tinh chỉnh trực tiếp `min_area`, `min_diff`, `open_kernel`, `refine_ecc`, `conf`, phóng to ảnh kết quả và tải ảnh `.png` / báo cáo `.json`.

### 2. Chạy qua dòng lệnh (CLI)

**Chế độ Hybrid (có ảnh mạch gốc + phân loại ROI):**
```powershell
python main.py `
  --ref data/reference/sample_01_l_light_01_missing_hole_04_2_600_ref.jpg `
  --test data/test/sample_01_l_light_01_missing_hole_04_2_600_test.jpg `
  --model models/pcb_cls_best.pt `
  --min-area 30 --min-diff 40 --open-kernel 3 `
  --out data/output/hybrid_01.png
```

**Chế độ Direct YOLO (không cần ảnh mạch gốc):**
```powershell
python main.py `
  --test data/test/sample_01_l_light_01_missing_hole_04_2_600_test.jpg `
  --detect-model models/pcb_detect_best.pt `
  --conf 0.25 `
  --out data/output/direct_01.png
```

**Chế độ xử lý hàng loạt (Batch CLI — quét cả thư mục ảnh, xuất `batch_report.json` & `batch_report.csv`):**
```powershell
# Batch Direct YOLO
python main.py --test-dir data/test --detect-model models/pcb_detect_best.pt --conf 0.25 --out data/output/batch_direct

# Batch Hybrid (tự ghép cặp ảnh ref/test tương ứng)
python main.py --test-dir data/test --ref-dir data/reference --model models/pcb_cls_best.pt --min-area 30 --min-diff 40 --open-kernel 3 --out data/output/batch_hybrid
```

### 3. Chạy kiểm thử tự động (Unit Tests) & Xuất hình báo cáo
```powershell
python -m unittest discover -s tests -v
python src/export_report_figures.py
```

---

## Huấn luyện & Đánh giá mô hình

- **Huấn luyện phân loại ROI (7 lớp):**
  ```powershell
  python src/prepare_roi_dataset.py --max-train-per-class 300 --max-val-per-class 80
  python src/train_classifier.py --epochs 5 --imgsz 128 --batch 64 --workers 0
  ```
- **Huấn luyện phát hiện trực tiếp (YOLO11n):**
  ```powershell
  python src/train_detect.py --epochs 20 --imgsz 512 --batch 16 --workers 0 --fraction 1.0 --mosaic 0.0 --name pcb_defect_full
  ```
  Để tiếp tục từ checkpoint gần nhất sau khi tạm dừng:
  ```powershell
  python src/train_detect.py --resume --name pcb_defect_full
  ```
- **Đánh giá định lượng trên tập `test` (1.068 ảnh):**
  ```powershell
  python -m src.evaluate --weights models/pcb_detect_best.pt --split test --imgsz 512 --batch 16 --conf 0.25 --workers 0
  ```

---

## Kết quả thử nghiệm & Benchmark

### 1. Bộ phân loại ROI (`models/pcb_cls_best.pt`, 7 lớp)
- Tập validation ROI (560 ảnh): **Top-1 Accuracy = `92.0%`**, **Top-5 Accuracy = `100%`**, tốc độ **`0.5 ms/ảnh`**.
- Kiểm thử Hybrid end-to-end trên 3 cặp ảnh mẫu công nghiệp: phát hiện và phân loại đúng **4/4 lỗi (100% Precision, 100% Recall, 0 lỗi giả)** với độ tin cậy `97.8%–99.8%`.

### 2. Bộ phát hiện trực tiếp YOLO11n (`data/pcb_dataset/`, 6 lớp lỗi)

**So sánh mốc thử nghiệm nhanh (8 ep / 25% data) vs bản chốt cuối (20 ep / 100% data) trên tập `test` (1.068 ảnh, 1.662 lỗi):**

| Phiên bản mô hình | Precision | Recall | F1 | mAP50 | mAP50-95 | Tốc độ (RTX 3050) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Baseline nhanh (8 ep, 25% data) | 0.685 | 0.828 | 0.750 | 0.628 | 0.287 | 3.7 ms/ảnh |
| **Chốt cuối (20 ep, 100% data)** | **0.978** | **0.963** | **0.971** | **0.967** | **0.516** | **7.0 ms/ảnh** |

**Chi tiết từng lớp lỗi của bản chốt cuối (`models/pcb_detect_best.pt`) trên tập `test` (1.068 ảnh):**

| Lớp lỗi | Precision | Recall | F1 | mAP50 | mAP50-95 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Tất cả (All)** | **0.9784** | **0.9630** | **0.9706** | **0.9667** | **0.5161** |
| `missing_hole` | 0.9837 | 0.9929 | 0.9883 | 0.9933 | 0.5780 |
| `short` | 0.9817 | 0.9745 | 0.9781 | 0.9826 | 0.5183 |
| `open_circuit` | 0.9988 | 0.9623 | 0.9802 | 0.9749 | 0.5115 |
| `mouse_bite` | 0.9609 | 0.9618 | 0.9614 | 0.9564 | 0.4913 |
| `spurious_copper` | 0.9595 | 0.9545 | 0.9570 | 0.9521 | 0.5051 |
| `spur` | 0.9859 | 0.9319 | 0.9582 | 0.9409 | 0.4925 |
