"""Giao diện Web Demo tương tác cho đồ án Nhận diện mạch lỗi PCB.

Hỗ trợ trực tiếp 2 chế độ:
1. Hybrid (OpenCV ORB+ECC + SSIM+AbsDiff + YOLO11n-cls)
2. Direct YOLO (YOLO11n Object Detection không cần ảnh gốc)

Chạy bằng:
    python app.py
Mặc định lắng nghe tại http://127.0.0.1:8501
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import torch
import tornado.ioloop
import tornado.web

from src.align import align_image_orb
from src.detect import detect_defects

ROOT_DIR = Path(__file__).resolve().parent
WEB_DIR = ROOT_DIR / "web"
MODELS_DIR = ROOT_DIR / "models"
REF_DIR = ROOT_DIR / "data" / "reference"
TEST_DIR = ROOT_DIR / "data" / "test"

# Cache mô hình YOLO theo (đường dẫn, loại) để tránh nạp lại mỗi lần suy luận
_MODEL_CACHE: dict[str, Any] = {}

CLASS_COLORS_BGR: dict[str, tuple[int, int, int]] = {
    "missing_hole": (60, 76, 231),
    "mouse_bite": (15, 196, 241),
    "open_circuit": (182, 89, 155),
    "short": (34, 126, 230),
    "spur": (113, 204, 46),
    "spurious_copper": (219, 152, 52),
    "normal": (180, 180, 180),
}


def _get_yolo_model(model_path: Path) -> Any:
    """Nạp và cache mô hình Ultralytics YOLO."""
    key = str(model_path.resolve())
    if key not in _MODEL_CACHE:
        os.environ.setdefault("YOLO_CONFIG_DIR", str((ROOT_DIR / "runs" / ".ultralytics").resolve()))
        from ultralytics import YOLO

        _MODEL_CACHE[key] = YOLO(key)
    return _MODEL_CACHE[key]


def _decode_image_bytes(raw: bytes) -> np.ndarray:
    """Giải mã byte ảnh tải lên thành mảng BGR của OpenCV."""
    arr = np.frombuffer(raw, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Không thể giải mã tệp ảnh. Hãy chọn định dạng JPG/PNG hợp lệ.")
    return img


def _read_image_path(path: Path) -> np.ndarray:
    """Đọc ảnh hỗ trợ đường dẫn Unicode trên Windows."""
    raw = np.fromfile(str(path), dtype=np.uint8)
    img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Không thể đọc ảnh từ: {path}")
    return img


def _encode_png_data_url(img_bgr: np.ndarray) -> str:
    """Mã hóa ảnh OpenCV BGR sang chuỗi Data URL PNG base64."""
    ok, buf = cv2.imencode(".png", img_bgr)
    if not ok:
        raise RuntimeError("Lỗi mã hóa ảnh PNG.")
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _list_models() -> dict[str, list[str]]:
    """Liệt kê các tệp trọng số .pt đã huấn luyện trong thư mục models/."""
    base_weights = {"yolo11n.pt", "yolo11n-cls.pt"}
    detect_models: list[str] = []
    cls_models: list[str] = []
    if MODELS_DIR.exists():
        for pt in sorted(MODELS_DIR.glob("*.pt")):
            name = pt.name
            if name.lower() in base_weights:
                continue
            if "cls" in name.lower():
                cls_models.append(name)
            else:
                detect_models.append(name)
    # Ưu tiên đặt trọng số đã fine-tune mới nhất lên đầu danh sách
    detect_models.sort(key=lambda n: (0 if n == "pcb_detect_best.pt" else 1 if "pcb_detect" in n else 2, n))
    cls_models.sort(key=lambda n: (0 if n == "pcb_cls_best.pt" else 1, n))
    return {"detect": detect_models, "cls": cls_models}


def _list_samples() -> list[dict[str, str]]:
    """Liệt kê các cặp ảnh mẫu công nghiệp có sẵn trong data/reference và data/test."""
    samples: list[dict[str, str]] = []
    if not REF_DIR.exists() or not TEST_DIR.exists():
        return samples
    label_map = [
        ("missing_hole", "Missing Hole (Thiếu lỗ)"),
        ("spurious_copper", "Spurious Copper (Đồng thừa)"),
        ("open_circuit", "Open Circuit (Đứt mạch)"),
        ("mouse_bite", "Mouse Bite (Khuyết mép)"),
        ("short", "Short (Chập mạch)"),
        ("spur", "Spur (Gai đồng)"),
    ]
    for idx, ref_file in enumerate(sorted(REF_DIR.glob("*_ref.*")), start=1):
        prefix = ref_file.name.rsplit("_ref.", 1)[0]
        ext = ref_file.suffix
        test_file = TEST_DIR / f"{prefix}_test{ext}"
        if test_file.exists():
            label = prefix
            for key, desc in label_map:
                if key in prefix:
                    label = f"Mẫu {idx:02d} — {desc}"
                    break
            samples.append(
                {
                    "id": prefix,
                    "label": label,
                    "ref_name": ref_file.name,
                    "test_name": test_file.name,
                }
            )
    return samples


def _draw_labeled_box(
    img: np.ndarray,
    x: int,
    y: int,
    w: int,
    h: int,
    text: str,
    label_key: str,
) -> None:
    """Vẽ khung bao và nhãn có nền dễ đọc lên ảnh kết quả."""
    color = CLASS_COLORS_BGR.get(label_key, (0, 0, 255))
    cv2.rectangle(img, (x, y), (x + w, y + h), color, 2)
    (tw, th), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
    ty = max(th + 6, y - 4)
    cv2.rectangle(img, (x, ty - th - 4), (x + tw + 6, ty + baseline), color, -1)
    cv2.putText(
        img,
        text,
        (x + 3, ty - 2),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )


def _run_hybrid(
    ref_img: np.ndarray,
    test_img: np.ndarray,
    cls_model_name: str | None,
    min_area: int,
    min_diff: int,
    open_kernel: int,
    refine_ecc: bool,
    device: str | int,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Chạy chế độ Hybrid trên ảnh trong bộ nhớ."""
    aligned_img, valid_mask = align_image_orb(
        ref_img, test_img, return_mask=True, refine_ecc=refine_ecc
    )
    boxes, _ = detect_defects(
        ref_img,
        aligned_img,
        min_area=min_area,
        min_diff_thresh=min_diff,
        valid_mask=valid_mask,
        open_kernel_size=open_kernel,
    )

    result_img = aligned_img.copy()
    cls_model = None
    if cls_model_name:
        cls_path = MODELS_DIR / cls_model_name
        if cls_path.exists():
            cls_model = _get_yolo_model(cls_path)

    h_img, w_img = aligned_img.shape[:2]
    detections: list[dict[str, Any]] = []
    for idx, (x, y, w, h) in enumerate(boxes, start=1):
        pad = 12
        x1, y1 = max(0, x - pad), max(0, y - pad)
        x2, y2 = min(w_img, x + w + pad), min(h_img, y + h + pad)
        crop = aligned_img[y1:y2, x1:x2]

        label, conf = "nghi_loi", 0.0
        if cls_model is not None and crop.size > 0:
            res = cls_model.predict(crop, device=device, verbose=False)
            if res and res[0].probs is not None:
                probs = res[0].probs
                label = str(res[0].names[int(probs.top1)])
                conf = float(probs.top1conf)

        text = f"#{idx} {label}" if conf == 0.0 else f"#{idx} {label} ({conf * 100:.1f}%)"
        _draw_labeled_box(result_img, x, y, w, h, text, label)
        detections.append(
            {
                "index": idx,
                "label": label,
                "confidence": round(conf, 4),
                "x": int(x),
                "y": int(y),
                "w": int(w),
                "h": int(h),
            }
        )

    return result_img, detections


def _run_direct(
    test_img: np.ndarray,
    detect_model_name: str,
    conf_thresh: float,
    device: str | int,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Chạy chế độ Direct YOLO trên ảnh trong bộ nhớ."""
    model_path = MODELS_DIR / detect_model_name
    if not model_path.exists():
        raise FileNotFoundError(f"Không tìm thấy trọng số: {detect_model_name}")

    model = _get_yolo_model(model_path)
    results = model.predict(test_img, conf=conf_thresh, device=device, verbose=False)

    result_img = test_img.copy()
    detections: list[dict[str, Any]] = []
    if results and results[0].boxes is not None:
        names = results[0].names
        for idx, box in enumerate(results[0].boxes, start=1):
            x1, y1, x2, y2 = [int(round(v)) for v in box.xyxy[0].tolist()]
            conf = float(box.conf[0])
            label = str(names[int(box.cls[0])])
            w, h = max(1, x2 - x1), max(1, y2 - y1)

            text = f"#{idx} {label} ({conf * 100:.1f}%)"
            _draw_labeled_box(result_img, x1, y1, w, h, text, label)
            detections.append(
                {
                    "index": idx,
                    "label": label,
                    "confidence": round(conf, 4),
                    "x": x1,
                    "y": y1,
                    "w": w,
                    "h": h,
                }
            )

    return result_img, detections


class IndexHandler(tornado.web.RequestHandler):
    """Phục vụ trang giao diện chính web/index.html."""

    def get(self) -> None:
        index_path = WEB_DIR / "index.html"
        if not index_path.exists():
            self.set_status(404)
            self.write("Thiếu tệp web/index.html")
            return
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.write(index_path.read_text(encoding="utf-8"))


class MetaHandler(tornado.web.RequestHandler):
    """Trả về danh sách model, ảnh mẫu và thông tin phần cứng."""

    def get(self) -> None:
        cuda_ok = torch.cuda.is_available()
        gpu_name = torch.cuda.get_device_name(0) if cuda_ok else "CPU only"
        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.write(
            json.dumps(
                {
                    "models": _list_models(),
                    "samples": _list_samples(),
                    "cuda_available": cuda_ok,
                    "device_name": gpu_name,
                },
                ensure_ascii=False,
            )
        )


class SampleImageHandler(tornado.web.RequestHandler):
    """Phục vụ ảnh mẫu công nghiệp để hiển thị xem trước."""

    def get(self) -> None:
        kind = self.get_argument("kind", "test")
        name = Path(self.get_argument("name", "")).name
        base_dir = REF_DIR if kind == "ref" else TEST_DIR
        target = (base_dir / name).resolve()
        if not target.exists() or target.parent != base_dir.resolve():
            self.set_status(404)
            self.write("Không tìm thấy ảnh mẫu")
            return
        ctype = "image/png" if target.suffix.lower() == ".png" else "image/jpeg"
        self.set_header("Content-Type", ctype)
        self.write(target.read_bytes())


class DetectHandler(tornado.web.RequestHandler):
    """API chạy suy luận Hybrid hoặc Direct YOLO và trả ảnh + bảng kết quả."""

    def post(self) -> None:
        self.set_header("Content-Type", "application/json; charset=utf-8")
        try:
            mode = self.get_body_argument("mode", "hybrid").strip().lower()
            sample_id = self.get_body_argument("sample_id", "").strip()
            force_cpu = self.get_body_argument("force_cpu", "false").lower() == "true"

            device: str | int = "cpu" if (force_cpu or not torch.cuda.is_available()) else 0
            device_label = "CPU" if device == "cpu" else f"CUDA:0 ({torch.cuda.get_device_name(0)})"

            # Nạp ảnh kiểm tra (ưu tiên file upload, nếu không lấy từ mẫu có sẵn)
            if "test_file" in self.request.files and self.request.files["test_file"]:
                test_img = _decode_image_bytes(self.request.files["test_file"][0]["body"])
            elif sample_id:
                matches = list(TEST_DIR.glob(f"{Path(sample_id).name}_test.*"))
                if not matches:
                    raise FileNotFoundError(f"Không tìm thấy ảnh kiểm tra của mẫu: {sample_id}")
                test_img = _read_image_path(matches[0])
            else:
                raise ValueError("Vui lòng chọn ảnh mạch kiểm tra hoặc chọn một mẫu có sẵn.")

            t0 = time.perf_counter()

            if mode == "direct":
                detect_model = Path(self.get_body_argument("detect_model", "pcb_detect_best.pt")).name
                conf_thresh = float(self.get_body_argument("conf", "0.25"))
                result_img, detections = _run_direct(test_img, detect_model, conf_thresh, device)
            elif mode == "hybrid":
                if "ref_file" in self.request.files and self.request.files["ref_file"]:
                    ref_img = _decode_image_bytes(self.request.files["ref_file"][0]["body"])
                elif sample_id:
                    matches = list(REF_DIR.glob(f"{Path(sample_id).name}_ref.*"))
                    if not matches:
                        raise FileNotFoundError(f"Không tìm thấy ảnh mạch gốc của mẫu: {sample_id}")
                    ref_img = _read_image_path(matches[0])
                else:
                    raise ValueError("Chế độ Hybrid yêu cầu cả ảnh mạch gốc (--ref) và ảnh kiểm tra.")

                cls_model_raw = self.get_body_argument("cls_model", "").strip()
                cls_model_name = Path(cls_model_raw).name if cls_model_raw else None
                min_area = int(self.get_body_argument("min_area", "30"))
                min_diff = int(self.get_body_argument("min_diff", "40"))
                open_kernel = int(self.get_body_argument("open_kernel", "3"))
                refine_ecc = self.get_body_argument("refine_ecc", "true").lower() == "true"

                result_img, detections = _run_hybrid(
                    ref_img,
                    test_img,
                    cls_model_name,
                    min_area,
                    min_diff,
                    open_kernel,
                    refine_ecc,
                    device,
                )
            else:
                raise ValueError(f"Chế độ không hợp lệ: {mode}")

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            self.write(
                json.dumps(
                    {
                        "ok": True,
                        "mode": mode,
                        "elapsed_ms": elapsed_ms,
                        "device": device_label,
                        "count": len(detections),
                        "detections": detections,
                        "test_image": _encode_png_data_url(test_img),
                        "result_image": _encode_png_data_url(result_img),
                    },
                    ensure_ascii=False,
                )
            )
        except Exception as exc:
            self.set_status(400)
            self.write(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))


def make_app() -> tornado.web.Application:
    return tornado.web.Application(
        [
            (r"/", IndexHandler),
            (r"/api/meta", MetaHandler),
            (r"/api/sample-image", SampleImageHandler),
            (r"/api/detect", DetectHandler),
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy Web Demo Nhận diện lỗi PCB")
    parser.add_argument("--host", default="127.0.0.1", help="Địa chỉ lắng nghe (mặc định: 127.0.0.1)")
    parser.add_argument("--port", default=8501, type=int, help="Cổng web server (mặc định: 8501)")
    args = parser.parse_args()

    app = make_app()
    app.listen(args.port, address=args.host)
    print(f"PCB Defect Detection Demo đang chạy tại: http://{args.host}:{args.port}")
    tornado.ioloop.IOLoop.current().start()


if __name__ == "__main__":
    main()
