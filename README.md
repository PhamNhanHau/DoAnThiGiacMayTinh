# Đồ án Thị giác Máy tính: Nhận diện Mạch lỗi so với Mạch gốc (PCB Defect Detection)

Dự án kết hợp **xử lý ảnh truyền thống (OpenCV + SSIM)** để căn chỉnh và khoanh vùng sai khác giữa mạch kiểm tra với mạch gốc, cùng **Deep Learning (PyTorch / Ultralytics YOLO)** để phân loại chi tiết loại lỗi.

## Cấu trúc thư mục
```text
pcb_defect_detection/
├── data/
│   ├── reference/      # Ảnh mạch gốc (mạch chuẩn)
│   ├── test/           # Ảnh mạch cần kiểm tra
│   └── output/         # Ảnh kết quả sau khi khoanh vùng lỗi
├── models/             # Trọng số mô hình AI đã huấn luyện (.pt)
├── notebooks/          # Jupyter Notebook để thử nghiệm từng bước
├── src/
│   ├── align.py        # Căn chỉnh ảnh kiểm tra khớp với ảnh gốc (ORB + Homography)
│   ├── detect.py       # So sánh & phát hiện vùng nghi lỗi (SSIM + Contour)
│   ├── classifier.py   # Phân loại vùng lỗi bằng Deep Learning
│   └── utils.py        # Đọc/lưu ảnh hỗ trợ đường dẫn Unicode
├── main.py             # Chương trình chạy chính
└── requirements.txt    # Danh sách thư viện cần thiết
```

## Cách chạy nhanh
1. Đặt ảnh mạch gốc vào `data/reference/` và ảnh mạch cần kiểm tra vào `data/test/`.
2. Kích hoạt môi trường ảo:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
3. Chạy kiểm tra:
   ```powershell
   python main.py --ref data/reference/mach_goc.jpg --test data/test/mach_loi.jpg --out data/output/ket_qua.png
   ```
