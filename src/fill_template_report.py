"""Điền đầy đủ nội dung thực tế từ đồ án PCB Defect Detection vào file `Documents/Mẫu báo cáo.docx`.

Giữ nguyên 100% phong cách thiết kế gốc của mẫu (bảng navy #1B365D, đề mục teal #008080,
font Calibri, đường kẻ chân tiêu đề chương, màu hàng xen kẽ #FFFFFF / #F4F6F8),
xóa toàn bộ dòng [Hướng dẫn: ...] màu xám nghiêng, sinh sơ đồ kiến trúc hệ thống
và chèn đầy đủ số liệu định lượng, mẫu CSV, 6 lỗi điển hình, so sánh Trước–Sau và minh chứng Git.
"""

from __future__ import annotations

import copy
import io
from pathlib import Path

import docx
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_BAK = ROOT / "Documents" / "Mẫu báo cáo.docx.bak"
OUTPUT_DOCX = ROOT / "Documents" / "Mẫu báo cáo.docx"
FIG_DIR = ROOT / "data" / "output" / "report_figures"
CSV_PATH = ROOT / "data" / "output" / "batch_direct" / "batch_report.csv"

NAVY = RGBColor(0x1B, 0x36, 0x5D)
TEAL = RGBColor(0x00, 0x80, 0x80)
DARK_TEXT = RGBColor(0x1F, 0x29, 0x37)
MUTED_GRAY = RGBColor(0x64, 0x74, 0x8B)


def generate_architecture_diagram(out_path: Path) -> Path:
    """Sinh sơ đồ khối kiến trúc hệ thống 2 chế độ (Hybrid & Direct YOLO11n) sắc nét 300 DPI."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(11.5, 5.4), dpi=300)
    ax.set_xlim(0, 11.5)
    ax.set_ylim(0, 5.4)
    ax.axis("off")

    def draw_box(x, y, w, h, title, subtitle="", fc="#F8FAFC", ec="#1B365D", title_color="#1B365D", lw=1.6, fs=9.5):
        box = FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.06,rounding_size=0.14",
            facecolor=fc, edgecolor=ec, linewidth=lw,
        )
        ax.add_patch(box)
        if subtitle:
            ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center",
                    fontsize=fs, fontweight="bold", color=title_color, family="DejaVu Sans")
            ax.text(x + w / 2, y + h * 0.28, subtitle, ha="center", va="center",
                    fontsize=7.6, color="#334155", family="DejaVu Sans")
        else:
            ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                    fontsize=fs, fontweight="bold", color=title_color, family="DejaVu Sans")

    def arrow(x1, y1, x2, y2, color="#1B365D"):
        ax.annotate(
            "", xy=(x2, y2), xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>,head_length=0.55,head_width=0.32", color=color, lw=1.5),
        )

    # Title banner
    ax.text(5.75, 5.12, "KIẾN TRÚC HỆ THỐNG NHẬN DIỆN & PHÂN LOẠI LỖI PCB (DUAL-MODE PIPELINE)",
            ha="center", va="center", fontsize=11.5, fontweight="bold", color="#1B365D")

    # Input block
    draw_box(0.25, 1.85, 1.75, 1.75, "Đầu vào\n(Input)",
             "Ảnh PCB kiểm tra\n(+ Ảnh mạch chuẩn\nnếu dùng Hybrid)",
             fc="#1B365D", ec="#1B365D", title_color="#FFFFFF", fs=9.5)
    # Re-draw white subtitle for dark box
    for t in ax.texts[-1:]:
        t.set_color("#E2E8F0")

    # Branch 1 container (Hybrid)
    hybrid_bg = FancyBboxPatch((2.35, 2.85), 6.55, 1.95, boxstyle="round,pad=0.05,rounding_size=0.16",
                               facecolor="#F0FDFA", edgecolor="#008080", linewidth=1.2, linestyle="--")
    ax.add_patch(hybrid_bg)
    ax.text(2.55, 4.62, "NHÁNH 1: CHẾ ĐỘ HYBRID (CÓ ẢNH MẠCH CHUẨN — GOLDEN BOARD)",
            ha="left", va="center", fontsize=8.4, fontweight="bold", color="#008080")

    draw_box(2.55, 3.10, 1.90, 1.25, "1. Căn chỉnh ảnh",
             "ORB + RANSAC\n+ ECC sub-pixel\n+ valid_mask", fc="#FFFFFF", ec="#008080", title_color="#008080", fs=8.8)
    draw_box(4.70, 3.10, 1.95, 1.25, "2. Trừ ảnh & ROI",
             "Chuẩn hóa sáng\nSSIM ∩ AbsDiff\nOtsu + MORPH_OPEN", fc="#FFFFFF", ec="#008080", title_color="#008080", fs=8.8)
    draw_box(6.90, 3.10, 1.80, 1.25, "3. Phân loại ROI",
             "YOLO11n-cls\n7 lớp (6 lỗi+normal)\n92.0% Top-1 Acc", fc="#FFFFFF", ec="#008080", title_color="#008080", fs=8.8)

    # Branch 2 container (Direct YOLO)
    direct_bg = FancyBboxPatch((2.35, 0.55), 6.55, 1.95, boxstyle="round,pad=0.05,rounding_size=0.16",
                               facecolor="#EFF6FF", edgecolor="#1B365D", linewidth=1.2, linestyle="--")
    ax.add_patch(direct_bg)
    ax.text(2.55, 2.32, "NHÁNH 2: CHẾ ĐỘ DIRECT YOLO (KHÔNG CẦN ẢNH MẠCH CHUẨN)",
            ha="left", va="center", fontsize=8.4, fontweight="bold", color="#1B365D")

    draw_box(2.55, 0.80, 1.90, 1.25, "1. Tiền xử lý",
             "Đọc ảnh Unicode\nLetterbox 512×512\nChuẩn hóa [0, 1]", fc="#FFFFFF", ec="#1B365D", title_color="#1B365D", fs=8.8)
    draw_box(4.70, 0.80, 1.95, 1.25, "2. Suy luận YOLO11n",
             "YOLO11n-detect\n(20 ep, mosaic=0)\nmAP50 = 96.67%", fc="#FFFFFF", ec="#1B365D", title_color="#1B365D", fs=8.8)
    draw_box(6.90, 0.80, 1.80, 1.25, "3. Hậu xử lý NMS",
             "Lọc conf ≥ 0.25\nIoU NMS = 0.50\n6 lớp lỗi PCB", fc="#FFFFFF", ec="#1B365D", title_color="#1B365D", fs=8.8)

    # Output block
    draw_box(9.30, 1.45, 1.95, 2.55, "Đầu ra & Ứng dụng",
             "• Ảnh vẽ BBox + nhãn\n• Báo cáo CSV & JSON\n• Trạng thái OK/DEFECT\n• Web Demo (port 8501)\n• Batch CLI (main.py)",
             fc="#1B365D", ec="#1B365D", title_color="#FFFFFF", fs=9.2)
    for t in ax.texts[-1:]:
        t.set_color("#E2E8F0")

    # Arrows
    arrow(2.00, 3.15, 2.55, 3.72, "#008080")
    arrow(2.00, 2.30, 2.55, 1.42, "#1B365D")
    arrow(4.45, 3.72, 4.70, 3.72, "#008080")
    arrow(6.65, 3.72, 6.90, 3.72, "#008080")
    arrow(8.70, 3.72, 9.30, 3.10, "#008080")

    arrow(4.45, 1.42, 4.70, 1.42, "#1B365D")
    arrow(6.65, 1.42, 6.90, 1.42, "#1B365D")
    arrow(8.70, 1.42, 9.30, 2.30, "#1B365D")

    plt.tight_layout(pad=0.2)
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def set_cell_text(cell, text: str, bold: bool = False, color: RGBColor = DARK_TEXT,
                  size_pt: float = 9.5, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.12
    run = p.add_run(text)
    run.font.name = "Calibri"
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.font.color.rgb = color
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    for shd in tcPr.xpath("./w:shd"):
        tcPr.remove(shd)
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def clone_row_style(table, template_row_idx: int):
    """Clone a row (preserving cell widths & borders) and append to table."""
    tr = copy.deepcopy(table.rows[template_row_idx]._tr)
    table._tbl.append(tr)
    return table.rows[-1]


def remove_row(table, row_idx: int):
    tr = table.rows[row_idx]._tr
    table._tbl.remove(tr)


def delete_paragraph(p):
    el = p._element
    el.getparent().remove(el)


def insert_paragraph_after(p, text: str = "", style=None, bold: bool = False,
                           italic: bool = False, size_pt: float = 10.5,
                           color: RGBColor = DARK_TEXT, align=None,
                           space_before: float = 2, space_after: float = 4,
                           font_name: str = "Calibri"):
    new_p = OxmlElement("w:p")
    p._p.addnext(new_p)
    para = docx.text.paragraph.Paragraph(new_p, p._parent)
    if style:
        para.style = style
    if align is not None:
        para.alignment = align
    para.paragraph_format.space_before = Pt(space_before)
    para.paragraph_format.space_after = Pt(space_after)
    para.paragraph_format.line_spacing = 1.15
    if text:
        r = para.add_run(text)
        r.font.name = font_name
        r.font.size = Pt(size_pt)
        r.bold = bold
        r.italic = italic
        r.font.color.rgb = color
    return para


def insert_bullet_after(p, lead: str, body: str):
    para = insert_paragraph_after(p, "", style="List Bullet", space_before=1.5, space_after=2.5)
    r1 = para.add_run(lead)
    r1.font.name = "Calibri"
    r1.font.size = Pt(10.0)
    r1.bold = True
    r1.font.color.rgb = DARK_TEXT
    r2 = para.add_run(body)
    r2.font.name = "Calibri"
    r2.font.size = Pt(10.0)
    r2.font.color.rgb = DARK_TEXT
    return para


def insert_image_after(p, img_source, width_cm: float, caption: str):
    img_p = insert_paragraph_after(p, "", align=WD_ALIGN_PARAGRAPH.CENTER, space_before=4, space_after=2)
    run = img_p.add_run()
    run.add_picture(img_source, width=Cm(width_cm))
    cap_p = insert_paragraph_after(
        img_p, caption, italic=True, size_pt=9.0, color=MUTED_GRAY,
        align=WD_ALIGN_PARAGRAPH.CENTER, space_before=1, space_after=6,
    )
    return cap_p


def add_page_number_field(paragraph):
    r1 = paragraph.add_run("  |  Trang ")
    r1.font.name = "Calibri"
    r1.font.size = Pt(8.5)
    r1.font.color.rgb = MUTED_GRAY

    for field_name, sep in [("PAGE", " / "), ("NUMPAGES", "")]:
        fld = OxmlElement("w:fldSimple")
        fld.set(qn("w:instr"), field_name)
        r = OxmlElement("w:r")
        rPr = OxmlElement("w:rPr")
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), "17")
        col = OxmlElement("w:color")
        col.set(qn("w:val"), "64748B")
        rPr.append(sz)
        rPr.append(col)
        r.append(rPr)
        t = OxmlElement("w:t")
        t.text = "1"
        r.append(t)
        fld.append(r)
        paragraph._p.append(fld)
        if sep:
            rs = paragraph.add_run(sep)
            rs.font.name = "Calibri"
            rs.font.size = Pt(8.5)
            rs.font.color.rgb = MUTED_GRAY


def find_para(doc, substr: str):
    for p in doc.paragraphs:
        if substr in p.text:
            return p
    raise ValueError(f"Không tìm thấy đoạn chứa: {substr!r}")


def set_para_text_keep_style(p, new_text: str, bold=None, color=None, size_pt=None, font_name="Calibri"):
    # Preserve first run formatting if overrides not given
    r0 = p.runs[0] if p.runs else None
    orig_bold = r0.bold if r0 else None
    orig_size = r0.font.size if r0 else None
    orig_color = r0.font.color.rgb if (r0 and r0.font.color and r0.font.color.rgb) else None
    p.text = ""
    r = p.add_run(new_text)
    r.font.name = font_name
    r.bold = orig_bold if bold is None else bold
    if size_pt is not None:
        r.font.size = Pt(size_pt)
    elif orig_size is not None:
        r.font.size = orig_size
    if color is not None:
        r.font.color.rgb = color
    elif orig_color is not None:
        r.font.color.rgb = orig_color


def build_report():
    arch_png = generate_architecture_diagram(FIG_DIR / "00_system_architecture.png")
    doc = docx.Document(str(TEMPLATE_BAK))

    # ------------------------------------------------------------------
    # 0. HEADER & FOOTER
    # ------------------------------------------------------------------
    sec = doc.sections[0]
    hp = sec.header.paragraphs[0]
    set_para_text_keep_style(
        hp,
        "BÁO CÁO BÀI TẬP LỚN  |  NHẬN DIỆN VÀ PHÂN LOẠI LỖI BO MẠCH IN (PCB)",
        size_pt=8.5, color=MUTED_GRAY,
    )
    fp = sec.footer.paragraphs[0]
    fp.text = ""
    fr = fp.add_run("Thị Giác Máy Tính (DT23) — Phạm Nhân Hậu & Cao Duy Anh")
    fr.font.name = "Calibri"
    fr.font.size = Pt(8.5)
    fr.font.color.rgb = MUTED_GRAY
    add_page_number_field(fp)

    # ------------------------------------------------------------------
    # 1. COVER PAGE (TRANG BÌA)
    # ------------------------------------------------------------------
    set_para_text_keep_style(
        find_para(doc, "HỆ THỐNG PHÂN TÍCH GIAO THÔNG"),
        "HỆ THỐNG NHẬN DIỆN VÀ PHÂN LOẠI LỖI BO MẠCH IN (PCB)",
        bold=True, color=TEAL, size_pt=14.0,
    )
    set_para_text_keep_style(
        find_para(doc, "CHỦ ĐỀ:"),
        "ĐỀ TÀI: PCB DEFECT DETECTION — KẾT HỢP XỬ LÝ ẢNH TRUYỀN THỐNG (OPENCV) VÀ HỌC SÂU YOLO11",
        bold=True, color=DARK_TEXT, size_pt=11.5,
    )

    # Table 0: Thông tin chung
    t0 = doc.tables[0]
    info_rows = [
        ("Giảng viên hướng dẫn", "Huỳnh Quốc Thịnh"),
        ("Lớp / Nhóm", "Thị Giác Máy Tính – DT23 (Nhóm 2 sinh viên)"),
        ("Link mã nguồn (GitHub/Drive)", "https://github.com/PhamNhanHau/DoAnThiGiacMayTinh"),
        ("Link video demo kết quả", "Chạy trực tiếp Web Demo (python app.py → http://127.0.0.1:8501) & Notebook"),
        ("Ngày nộp báo cáo", "30 / 12 / 2026"),
    ]
    for idx, (k, v) in enumerate(info_rows, start=1):
        set_cell_text(t0.rows[idx].cells[0], k, bold=True, color=DARK_TEXT, size_pt=9.5)
        set_cell_text(t0.rows[idx].cells[1], v, bold=False, color=DARK_TEXT, size_pt=9.5)

    # Table 1: Danh sách thành viên nhóm (giữ 2 hàng cho 2 SV, xóa 4 hàng trống)
    t1 = doc.tables[1]
    while len(t1.rows) > 3:
        remove_row(t1, len(t1.rows) - 1)
    members = [
        ("1", "Phạm Nhân Hậu", "23200010", "Kiến trúc Hybrid (ORB+ECC+SSIM), huấn luyện YOLO11n-detect/cls, Web Demo, báo cáo", "50%"),
        ("2", "Cao Duy Anh", "23200058", "Chuẩn bị dữ liệu & Ground Truth, Batch CLI, đánh giá tập Test, kiểm thử & phân tích lỗi", "50%"),
    ]
    for ri, row_vals in enumerate(members, start=1):
        fill = "FFFFFF" if ri % 2 == 1 else "F4F6F8"
        for ci, val in enumerate(row_vals):
            align = WD_ALIGN_PARAGRAPH.CENTER if ci in (0, 2, 4) else WD_ALIGN_PARAGRAPH.LEFT
            set_cell_text(t1.rows[ri].cells[ci], val, bold=(ci == 1), size_pt=9.5, align=align)
            set_cell_shading(t1.rows[ri].cells[ci], fill)

    # ------------------------------------------------------------------
    # 2. CHƯƠNG 1. GIỚI THIỆU VÀ XÁC ĐỊNH BÀI TOÁN
    # ------------------------------------------------------------------
    p_11_dots = find_para(doc, "................................................................................................................................")
    p_11_dots.text = ""
    set_para_text_keep_style(
        p_11_dots,
        "Trong dây chuyền sản xuất điện tử hiện đại, việc kiểm tra ngoại quan bo mạch in trần (Bare PCB) bằng mắt thường "
        "tốn nhiều nhân lực, dễ sai sót do mệt mỏi thị giác và khó đáp ứng tốc độ sản xuất hàng loạt. Đề tài xây dựng hệ thống "
        "Kiểm tra Quang học Tự động (AOI — Automated Optical Inspection) phát hiện và phân loại tự động 6 dạng lỗi PCB tiêu chuẩn "
        "(mouse_bite, spur, missing_hole, short, open_circuit, spurious_copper) theo kiến trúc song song 2 chế độ: "
        "(1) Chế độ Hybrid (có ảnh mạch chuẩn — Golden Board, kết hợp căn chỉnh OpenCV ORB+ECC, trừ ảnh SSIM ∩ AbsDiff và "
        "phân loại ROI bằng YOLO11n-cls); và (2) Chế độ Direct YOLO (không cần ảnh mạch chuẩn, phát hiện trực tiếp bằng YOLO11n-detect).",
        size_pt=10.0, color=DARK_TEXT,
    )
    insert_paragraph_after(
        p_11_dots,
        "Đầu vào của hệ thống là ảnh PCB kiểm tra (định dạng JPG/PNG độ phân giải 600×600 hoặc tương đương, đơn lẻ hoặc hàng loạt "
        "theo thư mục; kèm ảnh mạch chuẩn khi chạy chế độ Hybrid). Đầu ra gồm: ảnh trực quan đã vẽ khung bao (bounding box), nhãn lớp "
        "và độ tin cậy; trạng thái đạt/lỗi (OK/DEFECT); tệp báo cáo thống kê CSV và JSON; cùng giao diện Web Demo trực quan tại cổng 8501.",
        size_pt=10.0, color=DARK_TEXT, space_before=2, space_after=4,
    )

    p_12_b1 = find_para(doc, "Đối tượng phương tiện:")
    p_12_b1.text = ""
    r = p_12_b1.add_run("Đối tượng lỗi PCB xét đến (6 lớp chuẩn): ")
    r.font.name = "Calibri"; r.font.size = Pt(10.0); r.bold = True; r.font.color.rgb = DARK_TEXT
    r2 = p_12_b1.add_run(
        "missing_hole (thiếu lỗ khoan), mouse_bite (mẻ mép đường đồng), open_circuit (đứt mạch), "
        "short (chập mạch), spur (gai đồng thừa), spurious_copper (mảng đồng lạc). Riêng nhánh phân loại ROI (YOLO11n-cls) "
        "có thêm lớp thứ 7 là normal nhằm lọc nhiễu giả từ khâu trừ ảnh."
    )
    r2.font.name = "Calibri"; r2.font.size = Pt(10.0); r2.font.color.rgb = DARK_TEXT

    p_12_b2 = find_para(doc, "Quy tắc/điều kiện giả định:")
    p_12_b2.text = ""
    r = p_12_b2.add_run("Phạm vi & điều kiện giả định: ")
    r.font.name = "Calibri"; r.font.size = Pt(10.0); r.bold = True; r.font.color.rgb = DARK_TEXT
    r2 = p_12_b2.add_run(
        "Hệ thống tập trung kiểm tra bo mạch PCB trần 2D chụp thẳng góc (top-down), cho phép sai lệch tịnh tiến/xoay nhẹ "
        "và biến thiên độ sáng đồng đều giữa ảnh kiểm tra và ảnh chuẩn (được xử lý bằng ORB+ECC và chuẩn hóa sáng); "
        "chưa mở rộng sang kiểm tra mối hàn linh kiện sau công đoạn lắp ráp SMT (PCBA)."
    )
    r2.font.name = "Calibri"; r2.font.size = Pt(10.0); r2.font.color.rgb = DARK_TEXT

    # ------------------------------------------------------------------
    # 3. CHƯƠNG 2. DỮ LIỆU KIỂM THỬ VÀ GROUND TRUTH
    # ------------------------------------------------------------------
    t2 = doc.tables[2]
    # Header adaptation for PCB dataset
    headers_t2 = ["Tập dữ liệu / Mẫu", "Vai trò", "Độ phân giải", "Số lượng ảnh", "Số nhãn / lớp", "Ghi chú đặc điểm"]
    for ci, h in enumerate(headers_t2):
        set_cell_text(t2.rows[0].cells[ci], h, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size_pt=9.0, align=WD_ALIGN_PARAGRAPH.CENTER)

    # Ensure 4 data rows (5 total including header)
    while len(t2.rows) < 5:
        clone_row_style(t2, 2)
    data_t2 = [
        ("Kaggle PCB (Train)", "Huấn luyện YOLO11n-detect", "600 × 600 px", "8.534 ảnh", "6 lớp lỗi", "Ảnh màu PCB công nghiệp, phân bố cân bằng 6 lớp"),
        ("Kaggle PCB (Val)", "Tinh chỉnh siêu tham số", "600 × 600 px", "1.066 ảnh", "6 lớp lỗi", "Đánh giá hội tụ mỗi epoch, chọn best.pt"),
        ("Kaggle PCB (Test)", "Kiểm thử định lượng độc lập", "600 × 600 px", "1.068 ảnh", "1.662 lỗi (6 lớp)", "Gồm 829 ảnh có lỗi & 239 ảnh nền (background)"),
        ("ROI Crops + 6 mẫu Hybrid", "Huấn luyện Cls & Demo", "128×128 / 600×600", "2.100 ROI + 6 cặp", "7 lớp (6 lỗi+normal)", "6 cặp ảnh ref/test có xoay lệch 2,5° & đổi sáng"),
    ]
    for ri, row_vals in enumerate(data_t2, start=1):
        fill = "FFFFFF" if ri % 2 == 1 else "F4F6F8"
        for ci, val in enumerate(row_vals):
            align = WD_ALIGN_PARAGRAPH.CENTER if ci in (2, 3, 4) else WD_ALIGN_PARAGRAPH.LEFT
            set_cell_text(t2.rows[ri].cells[ci], val, bold=(ci == 0), size_pt=9.0, align=align)
            set_cell_shading(t2.rows[ri].cells[ci], fill)

    p_2_gn = find_para(doc, "Phương pháp gán nhãn:")
    p_2_gn.text = ""
    r = p_2_gn.add_run("Phương pháp gán nhãn & xây dựng Ground Truth: ")
    r.font.name = "Calibri"; r.font.size = Pt(10.0); r.bold = True; r.font.color.rgb = DARK_TEXT
    r2 = p_2_gn.add_run(
        "Bộ dữ liệu gốc từ Kaggle Printed Circuit Board (PCB) Defects (10.668 ảnh, 6 lớp lỗi, định dạng nhãn chuẩn YOLO "
        "[class_id, x_center, y_center, width, height] chuẩn hóa [0,1]). Tập huấn luyện bộ phân loại ROI (data/roi_dataset) "
        "được trích xuất tự động bằng script src/prepare_roi_dataset.py (cắt vùng lỗi kèm padding ngữ cảnh 12 px cho 6 lớp lỗi "
        "và cắt ngẫu nhiên vùng không chồng lấn Ground Truth làm lớp normal). 6 cặp ảnh mẫu Hybrid (data/reference & data/test) "
        "được tạo bằng src/create_hybrid_samples.py phủ đủ 6/6 lớp lỗi với biến đổi xoay nhẹ và sai khác ánh sáng thực tế."
    )
    r2.font.name = "Calibri"; r2.font.size = Pt(10.0); r2.font.color.rgb = DARK_TEXT

    p_2_fig = find_para(doc, "Hình minh họa dữ liệu:")
    p_2_fig.text = ""
    r = p_2_fig.add_run("Hình minh họa dữ liệu & quá trình căn chỉnh ảnh mẫu:")
    r.font.name = "Calibri"; r.font.size = Pt(10.0); r.bold = True; r.font.color.rgb = DARK_TEXT
    insert_image_after(
        p_2_fig, str(FIG_DIR / "01_alignment_steps.png"), width_cm=15.8,
        caption="Hình 2.1: Minh họa cặp ảnh PCB chuẩn (Reference), ảnh kiểm tra bị xoay/dịch chuyển (Test) và kết quả căn chỉnh ORB + ECC."
    )

    # ------------------------------------------------------------------
    # 4. CHƯƠNG 3. PHƯƠNG PHÁP VÀ KIẾN TRÚC HỆ THỐNG
    # ------------------------------------------------------------------
    p_31_ph = find_para(doc, "[Chèn hình Sơ đồ kiến trúc hệ thống tại đây]")
    p_31_ph.text = ""
    p_31_ph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_31_ph.add_run().add_picture(str(arch_png), width=Cm(16.2))
    insert_paragraph_after(
        p_31_ph,
        "Hình 3.1: Sơ đồ khối kiến trúc hệ thống nhận diện lỗi PCB song song 2 chế độ (Hybrid & Direct YOLO11n).",
        italic=True, size_pt=9.0, color=MUTED_GRAY, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=1, space_after=6,
    )

    # Table 3: Mô hình pretrained và thuật toán đặc thù
    t3 = doc.tables[3]
    data_t3 = [
        ("Phát hiện trực tiếp (Direct)", "YOLO11n-detect (Pretrained COCO → Fine-tune PCB)", "imgsz=512, epochs=20, batch=16, mosaic=0.0, conf=0.25, iou=0.50"),
        ("Căn chỉnh hình học (Hybrid)", "OpenCV ORB + RANSAC Homography + ECC Affine", "nfeatures=3000, ratio_test=0.75, ECC_ITER=100, tạo valid_mask loại viền đen"),
        ("Trừ ảnh & Khoanh vùng ROI", "Chuẩn hóa sáng + (SSIM ∩ AbsDiff) + Otsu chặn dưới", "min_area=30–80, min_diff_thresh=40, MORPH_OPEN kernel=3–5"),
        ("Phân loại ROI (Hybrid Cls)", "YOLO11n-cls (7 lớp: 6 lỗi PCB + normal)", "imgsz=128, ROI padding=12 px, Top-1 Acc = 92.0%, tốc độ 0.5 ms/ROI"),
        ("Giao diện & Xuất kết quả", "Tornado Web Demo, OpenCV, Matplotlib, CSV/JSON", "Web cổng 8501 (app.py), Batch CLI xuất batch_report.csv & .json"),
    ]
    while len(t3.rows) < len(data_t3) + 1:
        clone_row_style(t3, 2)
    for ri, row_vals in enumerate(data_t3, start=1):
        fill = "FFFFFF" if ri % 2 == 1 else "F4F6F8"
        for ci, val in enumerate(row_vals):
            set_cell_text(t3.rows[ri].cells[ci], val, bold=(ci == 0), size_pt=9.0)
            set_cell_shading(t3.rows[ri].cells[ci], fill)

    # 3.3 Cây thư mục và cách chạy
    p_33_tree = find_para(doc, "project_root/")
    tree_text = (
        "pcb_defect_detection/\n"
        "├── app.py & web/index.html        # Web Demo trực quan (Tornado, cổng 8501)\n"
        "├── main.py                        # CLI chính (Hybrid, Direct YOLO & Batch CSV/JSON)\n"
        "├── src/\n"
        "│   ├── align.py                   # Căn chỉnh ORB + RANSAC + ECC Affine + valid_mask\n"
        "│   ├── detect.py                  # Trừ ảnh SSIM ∩ AbsDiff + chuẩn hóa sáng + Otsu\n"
        "│   ├── classifier.py              # Phân loại ROI 7 lớp bằng YOLO11n-cls\n"
        "│   ├── train_detect.py / evaluate.py  # Huấn luyện & đánh giá định lượng trên val/test\n"
        "│   └── export_report_figures.py   # Xuất 7 hình phân tích độ phân giải cao\n"
        "├── models/                        # pcb_detect_best.pt (5.5 MB), pcb_cls_best.pt (3.2 MB)\n"
        "├── data/                          # reference/, test/ (6 mẫu 6 lớp), pcb_dataset/\n"
        "├── tests/test_core_pipeline.py    # Bộ 8 unit tests tự động (8/8 PASS)\n"
        "└── requirements.txt & README.md\n\n"
        "Các lệnh chạy nhanh (PowerShell):\n"
        "• Web Demo trực quan :  python app.py   (truy cập http://127.0.0.1:8501)\n"
        "• Batch Direct + CSV :  python main.py --test-dir data/test --detect-model models/pcb_detect_best.pt --out data/output/batch_direct\n"
        "• Đánh giá tập Test  :  python -m src.evaluate --weights models/pcb_detect_best.pt --split test\n"
        "• Chạy Unit Tests    :  python -m unittest discover -s tests -v"
    )
    set_para_text_keep_style(p_33_tree, tree_text, size_pt=8.8, color=DARK_TEXT, font_name="Consolas")

    # ------------------------------------------------------------------
    # 5. CHƯƠNG 4. KẾT QUẢ THỰC NGHIỆM VÀ ĐÁNH GIÁ ĐỊNH LƯỢNG
    # ------------------------------------------------------------------
    # Table 4: Môi trường phần cứng
    t4 = doc.tables[4]
    hw_vals = [
        "11th Gen Intel Core i5-11400H @ 2.70GHz",
        "NVIDIA GeForce RTX 3050 Laptop (4.0 GB VRAM)",
        "8 GB (7.7 GB khả dụng)",
        "Windows 11 / Python 3.15.2 / PyTorch 2.14.1+cu130",
        "Đo trung bình trên 1.068 ảnh Test: infer 5.10 ms (196 FPS thuần), tổng pipeline 10.18 ms (98.2 FPS)",
    ]
    for ci, val in enumerate(hw_vals):
        set_cell_text(t4.rows[1].cells[ci], val, size_pt=8.8)
        set_cell_shading(t4.rows[1].cells[ci], "FFFFFF")

    # Table 5: Bảng kết quả định lượng theo từng lớp trên tập Test (1.068 ảnh, 1.662 lỗi)
    t5 = doc.tables[5]
    headers_t5 = ["Lớp lỗi (Tập Test: 1.068 ảnh)", "Precision", "Recall", "F1-Score", "mAP50", "mAP50-95 & Nhận xét"]
    for ci, h in enumerate(headers_t5):
        set_cell_text(t5.rows[0].cells[ci], h, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size_pt=9.0, align=WD_ALIGN_PARAGRAPH.CENTER)

    eval_rows = [
        ("missing_hole (283 lỗi)", "0.9837", "0.9929", "0.9883", "0.9933", "0.5780 — Cao nhất, hình tròn rõ nét"),
        ("short (275 lỗi)", "0.9817", "0.9745", "0.9781", "0.9826", "0.5183 — Rất ổn định, ít nhầm lẫn"),
        ("open_circuit (265 lỗi)", "0.9988", "0.9623", "0.9802", "0.9749", "0.5115 — Precision gần tuyệt đối"),
        ("mouse_bite (262 lỗi)", "0.9609", "0.9618", "0.9614", "0.9564", "0.4913 — Tốt dù kích thước vết mẻ nhỏ"),
        ("spurious_copper (298 lỗi)", "0.9595", "0.9545", "0.9570", "0.9521", "0.5051 — Khá ổn định trên nhiều nền"),
        ("spur (279 lỗi)", "0.9859", "0.9319", "0.9582", "0.9409", "0.4925 — Recall thấp nhất do gai rất mảnh"),
        ("Trung bình / Tổng hợp (All)", "0.9784", "0.9630", "0.9706", "0.9667", "0.5161 — Đạt xuất sắc (98.2 FPS tổng)"),
    ]
    while len(t5.rows) < len(eval_rows) + 1:
        clone_row_style(t5, 2)
    for ri, row_vals in enumerate(eval_rows, start=1):
        is_total = ri == len(eval_rows)
        fill = "E6F2F2" if is_total else ("FFFFFF" if ri % 2 == 1 else "F4F6F8")
        for ci, val in enumerate(row_vals):
            align = WD_ALIGN_PARAGRAPH.CENTER if ci in (1, 2, 3, 4) else WD_ALIGN_PARAGRAPH.LEFT
            set_cell_text(
                t5.rows[ri].cells[ci], val,
                bold=(is_total or ci == 0),
                color=(NAVY if is_total else DARK_TEXT),
                size_pt=9.0, align=align,
            )
            set_cell_shading(t5.rows[ri].cells[ci], fill)

    # 4.3 Kết quả trực quan và mẫu 5 dòng đầu file CSV
    p_43_ph = find_para(doc, "[Chèn ảnh minh họa kết quả chạy trên video tại đây]")
    p_43_ph.text = ""
    p_43_ph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_43_ph.add_run().add_picture(str(FIG_DIR / "07_test_benchmark_per_class.png"), width=Cm(14.5))
    cap41 = insert_paragraph_after(
        p_43_ph,
        "Hình 4.1: Biểu đồ so sánh mAP50, Precision, Recall và F1 trên 6 lớp lỗi (Tập Test độc lập 1.068 ảnh).",
        italic=True, size_pt=9.0, color=MUTED_GRAY, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=1, space_after=6,
    )

    # Split 05_hybrid_vs_direct_6samples.png into 2 crisp halves (Samples 01-03 & 04-06)
    im6 = Image.open(FIG_DIR / "05_hybrid_vs_direct_6samples.png")
    w6, h6 = im6.size
    mid_y = h6 // 2
    buf1, buf2 = io.BytesIO(), io.BytesIO()
    im6.crop((0, 0, w6, mid_y)).save(buf1, format="PNG")
    im6.crop((0, mid_y, w6, h6)).save(buf2, format="PNG")
    buf1.seek(0); buf2.seek(0)

    cap42a = insert_image_after(
        cap41, buf1, width_cm=15.0,
        caption="Hình 4.2a: Trực quan hóa so sánh chế độ Hybrid vs Direct YOLO trên Mẫu 01–03 (missing_hole, spurious_copper, short).",
    )
    insert_image_after(
        cap42a, buf2, width_cm=15.0,
        caption="Hình 4.2b: Trực quan hóa so sánh chế độ Hybrid vs Direct YOLO trên Mẫu 04–06 (mouse_bite, spur, open_circuit).",
    )

    p_43_csv = find_para(doc, "Mẫu trích xuất 5 dòng đầu file CSV:")
    csv_lines = CSV_PATH.read_text(encoding="utf-8").strip().splitlines()[:6]
    p_43_csv.text = ""
    r_hdr = p_43_csv.add_run("Mẫu trích xuất 5 dòng đầu tệp kết quả CSV (data/output/batch_direct/batch_report.csv):\n")
    r_hdr.font.name = "Calibri"; r_hdr.font.size = Pt(10.0); r_hdr.bold = True; r_hdr.font.color.rgb = DARK_TEXT
    r_csv = p_43_csv.add_run("\n".join(csv_lines))
    r_csv.font.name = "Consolas"; r_csv.font.size = Pt(8.0); r_csv.font.color.rgb = DARK_TEXT

    # ------------------------------------------------------------------
    # 6. CHƯƠNG 5. PHÂN TÍCH LỖI VÀ THỬ NGHIỆM CẢI TIẾN
    # ------------------------------------------------------------------
    t6 = doc.tables[6]
    set_cell_text(t6.rows[0].cells[1], "Ảnh Test / Kịch bản", bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size_pt=9.0, align=WD_ALIGN_PARAGRAPH.CENTER)
    error_cases = [
        ("1", "l_light_06_open_circuit_08_2_600.jpg",
         "Nhầm lớp (Misclassification): lỗi thật open_circuit (372 px²) bị dự đoán nhầm thành mouse_bite (conf=0.44, IoU=0.79)",
         "Vết đứt mạch hẹp nằm sát mép đường đồng tạo hình thái tương đồng vết cắn chuột",
         "Tăng độ phân giải đầu vào (640×640) và bổ sung Hard Negative Mining giữa 2 lớp này"),
        ("2", "l_light_06_short_10_3_600.jpg",
         "Nhầm lớp (Misclassification): lỗi thật short (566 px²) bị dự đoán nhầm thành spur (conf=0.32, IoU=0.63)",
         "Cầu đồng chập rất mảnh chưa nối đậm sang đường mạch kế cận nên trông giống gai đồng",
         "Áp dụng cân bằng tương phản cục bộ (CLAHE) và tinh chỉnh ngưỡng phân lớp theo từng lớp"),
        ("3", "l_light_01_mouse_bite_07_2_600.jpg",
         "Bỏ sót lỗi (False Negative): bỏ sót lỗi mouse_bite kích thước rất nhỏ 20×17 px (339 px², <0.1% diện tích ảnh)",
         "Đặc trưng vật thể siêu nhỏ suy giảm mạnh qua các tầng stride khi resize về 512×512",
         "Áp dụng suy luận cắt lát chồng lấn (SAHI) hoặc bổ sung tầng đặc trưng P2 cho lỗi nhỏ"),
        ("4", "rotation_270_light_08_spurious_copper_04_3_600.jpg",
         "Bỏ sót lỗi (False Negative): bỏ sót lỗi spurious_copper nằm sát mép trái ảnh (x1=1..15 px)",
         "Vùng lỗi bị cắt cụt ở biên khung hình nên thiếu ngữ cảnh đường mạch xung quanh",
         "Bổ sung vùng chồng lấn biên (overlap tiling) khi cắt ảnh từ bo mạch kích thước lớn"),
        ("5", "rotation_90_light_06_missing_hole_03_2_600.jpg",
         "Báo lỗi giả (False Positive): dự đoán nhầm missing_hole (conf=0.80, 501 px²) tại vị trí pad đồng bình thường",
         "Chế độ Direct không có ảnh mạch chuẩn (Golden Board) để đối chiếu thiết kế gốc",
         "Kết hợp chế độ Hybrid khi dây chuyền có Golden Board để loại bỏ báo động giả"),
    ]
    for ri, row_vals in enumerate(error_cases, start=1):
        fill = "FFFFFF" if ri % 2 == 1 else "F4F6F8"
        for ci, val in enumerate(row_vals):
            align = WD_ALIGN_PARAGRAPH.CENTER if ci == 0 else WD_ALIGN_PARAGRAPH.LEFT
            set_cell_text(t6.rows[ri].cells[ci], val, bold=(ci == 0), size_pt=8.5, align=align)
            set_cell_shading(t6.rows[ri].cells[ci], fill)

    # Table 7: Thử nghiệm cải tiến và so sánh Trước – Sau
    t7 = doc.tables[7]
    headers_t7 = ["Phiên bản", "Mô tả thay đổi / cải tiến", "mAP50 (Test)", "F1-Score (Test)", "Tốc độ (FPS)", "Nhận xét"]
    for ci, h in enumerate(headers_t7):
        set_cell_text(t7.rows[0].cells[ci], h, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF), size_pt=9.0, align=WD_ALIGN_PARAGRAPH.CENTER)

    ablation_rows = [
        ("Trước cải tiến\n(Baseline)",
         "pcb_detect_ep8_f025.pt: huấn luyện 25% tập Train (~2.133 ảnh), 8 epochs, bật Mosaic mặc định",
         "0.6285", "0.7497\n(P=0.685, R=0.828)", "154.8 FPS tổng\n(4.4 ms infer)",
         "Bỏ sót nhiều lỗi nhỏ (spur mAP50=0.566) và nhiều báo động giả"),
        ("Sau cải tiến\n(Improved)",
         "pcb_detect_best.pt: huấn luyện 100% tập Train (8.534 ảnh), 20 epochs, tắt mosaic=0.0 giữ nguyên kích thước lỗi nhỏ",
         "0.9667\n(+33.82%)", "0.9706\n(+22.09%)", "98.2 FPS tổng\n(5.1 ms infer)",
         "Cải thiện vượt bậc trên cả 6 lớp; vẫn đạt tốc độ thời gian thực >98 FPS"),
    ]
    for ri, row_vals in enumerate(ablation_rows, start=1):
        fill = "FFFFFF" if ri == 1 else "E6F2F2"
        for ci, val in enumerate(row_vals):
            align = WD_ALIGN_PARAGRAPH.CENTER if ci in (2, 3, 4) else WD_ALIGN_PARAGRAPH.LEFT
            set_cell_text(
                t7.rows[ri].cells[ci], val,
                bold=(ci == 0 or (ri == 2 and ci in (2, 3))),
                color=(NAVY if ri == 2 and ci in (0, 2, 3) else DARK_TEXT),
                size_pt=8.8, align=align,
            )
            set_cell_shading(t7.rows[ri].cells[ci], fill)

    # ------------------------------------------------------------------
    # 7. CHƯƠNG 6. PHÂN CÔNG VÀ MINH CHỨNG ĐÓNG GÓP CÁ NHÂN
    # ------------------------------------------------------------------
    t8 = doc.tables[8]
    while len(t8.rows) > 3:
        remove_row(t8, len(t8.rows) - 1)
    contrib_rows = [
        ("Phạm Nhân Hậu\n(23200010)",
         "Thiết kế pipeline Hybrid (ORB+ECC+valid_mask+SSIM∩AbsDiff); huấn luyện mô hình YOLO11n-detect (20 epochs) & YOLO11n-cls; phát triển giao diện Web Demo (Tornado); tổng hợp báo cáo.",
         "src/align.py, src/detect.py, src/train_detect.py, src/train_classifier.py, app.py, web/index.html; commits: f5a5214, e95858a, 5ddc432, 77f0222"),
        ("Cao Duy Anh\n(23200058)",
         "Chuẩn bị tập dữ liệu Kaggle PCB & ROI 7 lớp; xây dựng 6 cặp ảnh mẫu Hybrid; phát triển Batch CLI xuất CSV/JSON; đánh giá định lượng Baseline vs Improved trên 1.068 ảnh Test; viết bộ 8 Unit Tests và phân tích lỗi điển hình.",
         "src/prepare_roi_dataset.py, src/create_hybrid_samples.py, src/evaluate.py, src/export_report_figures.py, main.py, tests/test_core_pipeline.py; commits: 5ddc432, f575b6a"),
    ]
    for ri, row_vals in enumerate(contrib_rows, start=1):
        fill = "FFFFFF" if ri == 1 else "F4F6F8"
        for ci, val in enumerate(row_vals):
            set_cell_text(t8.rows[ri].cells[ci], val, bold=(ci == 0), size_pt=9.0)
            set_cell_shading(t8.rows[ri].cells[ci], fill)

    # ------------------------------------------------------------------
    # 8. CHƯƠNG 7. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN
    # ------------------------------------------------------------------
    p_7_kq = find_para(doc, "Kết quả đạt được:")
    p_7_kq.text = ""
    r = p_7_kq.add_run("Kết quả đạt được: ")
    r.font.name = "Calibri"; r.font.size = Pt(10.0); r.bold = True; r.font.color.rgb = DARK_TEXT
    r2 = p_7_kq.add_run(
        "Xây dựng thành công hệ thống nhận diện và phân loại 6 dạng lỗi PCB song song 2 chế độ (Hybrid & Direct YOLO11n). "
        "Trên tập Test độc lập 1.068 ảnh (1.662 lỗi), mô hình YOLO11n-detect đạt Precision 97,84%, Recall 96,30%, F1 97,06%, "
        "mAP50 96,67% với tốc độ 98,2 FPS tổng pipeline (5,10 ms suy luận/ảnh trên RTX 3050); bộ phân loại ROI YOLO11n-cls đạt "
        "92,0% Top-1 Accuracy. Sản phẩm tích hợp đầy đủ Web Demo, Batch CLI xuất CSV/JSON, notebook phân tích và 8/8 Unit Tests đạt 100%."
    )
    r2.font.name = "Calibri"; r2.font.size = Pt(10.0); r2.font.color.rgb = DARK_TEXT

    p_7_hc = find_para(doc, "Hạn chế:")
    p_7_hc.text = ""
    r = p_7_hc.add_run("Hạn chế: ")
    r.font.name = "Calibri"; r.font.size = Pt(10.0); r.bold = True; r.font.color.rgb = DARK_TEXT
    r2 = p_7_hc.add_run(
        "Chỉ số mAP50-95 (51,61%) cho thấy độ bám sát mép hộp bao với lỗi siêu nhỏ (spur, mouse_bite < 400 px²) và lỗi sát biên "
        "vẫn còn dư địa cải thiện; chế độ Hybrid còn nhạy khi có lóa đèn cục bộ mạnh; hệ thống hiện mới kiểm thử trên ảnh bo mạch trần 2D."
    )
    r2.font.name = "Calibri"; r2.font.size = Pt(10.0); r2.font.color.rgb = DARK_TEXT

    p_7_hp = find_para(doc, "Hướng phát triển:")
    p_7_hp.text = ""
    r = p_7_hp.add_run("Hướng phát triển: ")
    r.font.name = "Calibri"; r.font.size = Pt(10.0); r.bold = True; r.font.color.rgb = DARK_TEXT
    r2 = p_7_hp.add_run(
        "Áp dụng suy luận cắt lát chồng lấn (SAHI) và mô hình phân đoạn (YOLO11-seg) cho lỗi vi mô; xuất mô hình sang "
        "ONNX Runtime / TensorRT FP16 để triển khai thời gian thực trên thiết bị biên (NVIDIA Jetson) kết nối camera AOI; "
        "mở rộng sang kiểm tra bo mạch gắn linh kiện (PCBA) và học chủ động (Active Learning)."
    )
    r2.font.name = "Calibri"; r2.font.size = Pt(10.0); r2.font.color.rgb = DARK_TEXT

    # ------------------------------------------------------------------
    # 9. TÀI LIỆU THAM KHẢO
    # ------------------------------------------------------------------
    refs = [
        "1. Z. Wang, A. C. Bovik, H. R. Sheikh, and E. P. Simoncelli, \"Image quality assessment: From error visibility to structural similarity,\" IEEE Trans. Image Processing, vol. 13, no. 4, pp. 600–612, 2004.",
        "2. E. Rublee, V. Rabaud, K. Konolige, and G. Bradski, \"ORB: An efficient alternative to SIFT or SURF,\" Proc. IEEE ICCV, pp. 2564–2571, 2011.",
        "3. G. D. Evangelidis and E. Z. Psarakis, \"Parametric image alignment using enhanced correlation coefficient maximization,\" IEEE TPAMI, vol. 30, no. 10, pp. 1858–1865, 2008.",
        "4. G. Jocher, J. Qiu, and A. Chaurasia, \"Ultralytics YOLO11,\" Ultralytics Open-Source Documentation, 2024. https://docs.ultralytics.com/models/yolo11/",
        "5. W. Huang and P. Wei, \"A PCB dataset for defects detection and classification,\" Peking University Open Lab on Human Robot Interaction, arXiv:1901.08204, 2019.",
        "6. Kaggle Dataset, \"Printed Circuit Board (PCB) Defects — YOLO Format (10,668 images, 6 classes),\" https://www.kaggle.com/",
        "7. G. Bradski, \"The OpenCV Library,\" Dr. Dobb's Journal of Software Tools, 2000. https://opencv.org/ & PyTorch (NeurIPS 2019).",
        "8. Mã nguồn dự án nhóm: https://github.com/PhamNhanHau/DoAnThiGiacMayTinh",
    ]
    p_ref1 = find_para(doc, "1. .........")
    p_ref2 = find_para(doc, "2. .........")
    set_para_text_keep_style(p_ref1, refs[0], size_pt=9.0, color=DARK_TEXT)
    p_ref1.paragraph_format.space_before = Pt(1)
    p_ref1.paragraph_format.space_after = Pt(1.5)
    p_ref1.paragraph_format.line_spacing = 1.08
    set_para_text_keep_style(p_ref2, refs[1], size_pt=9.0, color=DARK_TEXT)
    p_ref2.paragraph_format.space_before = Pt(1)
    p_ref2.paragraph_format.space_after = Pt(1.5)
    p_ref2.paragraph_format.line_spacing = 1.08
    anchor = p_ref2
    for ref_line in refs[2:]:
        anchor = insert_paragraph_after(anchor, ref_line, size_pt=9.0, color=DARK_TEXT, space_before=1, space_after=1.5)
        anchor.paragraph_format.line_spacing = 1.08

    # ------------------------------------------------------------------
    # 10. CHỐNG CẮT NGANG HÀNG BẢNG (cantSplit) & LẶP TIÊU ĐỀ BẢNG (tblHeader)
    # ------------------------------------------------------------------
    for tbl in doc.tables:
        for ri, row in enumerate(tbl.rows):
            trPr = row._tr.get_or_add_trPr()
            if not trPr.xpath("./w:cantSplit"):
                trPr.append(OxmlElement("w:cantSplit"))
            if ri == 0 and not trPr.xpath("./w:tblHeader"):
                trPr.append(OxmlElement("w:tblHeader"))

    # ------------------------------------------------------------------
    # 11. XÓA TOÀN BỘ DÒNG HƯỚNG DẪN IN NGHIÊNG MÀU XÁM [Hướng dẫn: ...]
    # ------------------------------------------------------------------
    to_delete = [p for p in doc.paragraphs if p.text.strip().startswith("[Hướng dẫn:")]
    for p in to_delete:
        delete_paragraph(p)

    doc.save(str(OUTPUT_DOCX))
    print(f"Đã tạo thành công: {OUTPUT_DOCX} (xóa {len(to_delete)} dòng hướng dẫn)")


if __name__ == "__main__":
    build_report()
