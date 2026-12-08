"""Tạo tệp báo cáo Word (.docx) chuẩn học thuật (~15 trang) cho đồ án PCB Defect Detection."""

from __future__ import annotations

import io
from pathlib import Path
from PIL import Image
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

NAVY = RGBColor(0x1B, 0x36, 0x5D)
SLATE = RGBColor(0x2C, 0x3E, 0x50)
MUTED = RGBColor(0x55, 0x55, 0x55)
BLACK = RGBColor(0x00, 0x00, 0x00)
NAVY_HEX = "1B365D"
LIGHT_BG_HEX = "F4F7FA"
CALLOUT_BG_HEX = "EEF4FB"
BORDER_HEX = "BFBFBF"

FIG_DIR = Path("data/output/report_figures")


def _set_cell_shading(cell, color_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top: int = 80, bottom: int = 80, left: int = 120, right: int = 120) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_table_borders(table, color_hex: str = BORDER_HEX) -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="6" w:space="0" w:color="{NAVY_HEX}"/>'
        f'  <w:bottom w:val="single" w:sz="6" w:space="0" w:color="{NAVY_HEX}"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color_hex}"/>'
        f'  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color_hex}"/>'
        f"</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _add_page_number_field(paragraph) -> None:
    run = paragraph.add_run("Trang ")
    run.font.name = "Times New Roman"
    run.font.size = Pt(11)
    run.font.color.rgb = MUTED

    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")

    r = paragraph.add_run()
    r.font.name = "Times New Roman"
    r.font.size = Pt(11)
    r.font.color.rgb = MUTED
    r._r.append(fld_begin)
    r._r.append(instr)
    r._r.append(fld_sep)
    r._r.append(fld_end)


def _add_paragraph_bottom_border(paragraph, color_hex: str = NAVY_HEX, sz: str = "12") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color_hex}"/>'
        f"</w:pBdr>"
    )
    p_pr.append(p_bdr)


def _enable_update_fields_on_open(doc: Document) -> None:
    """Bật cờ updateFields để Word tự động cập nhật mục lục và số trang khi mở tệp."""
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        update_el = OxmlElement("w:updateFields")
        update_el.set(qn("w:val"), "true")
        settings.append(update_el)


def _set_section_page_border(section, enabled: bool) -> None:
    sect_pr = section._sectPr
    existing = sect_pr.find(qn("w:pgBorders"))
    if existing is not None:
        sect_pr.remove(existing)
    if enabled:
        borders = parse_xml(
            f'<w:pgBorders {nsdecls("w")} w:offsetFrom="page">'
            f'  <w:top w:val="double" w:sz="18" w:space="24" w:color="{NAVY_HEX}"/>'
            f'  <w:left w:val="double" w:sz="18" w:space="24" w:color="{NAVY_HEX}"/>'
            f'  <w:bottom w:val="double" w:sz="18" w:space="24" w:color="{NAVY_HEX}"/>'
            f'  <w:right w:val="double" w:sz="18" w:space="24" w:color="{NAVY_HEX}"/>'
            f"</w:pgBorders>"
        )
        sect_pr.append(borders)


def _set_section_page_number_format(section, fmt: str = "decimal", start: int | None = None) -> None:
    sect_pr = section._sectPr
    existing = sect_pr.find(qn("w:pgNumType"))
    if existing is not None:
        sect_pr.remove(existing)
    attrs = f'w:fmt="{fmt}"'
    if start is not None:
        attrs += f' w:start="{start}"'
    sect_pr.append(parse_xml(f'<w:pgNumType {nsdecls("w")} {attrs}/>'))


def _setup_header_footer(section, prefix: str = "Trang ") -> None:
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False

    hp = section.header.paragraphs[0]
    hp.text = ""
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hrun = hp.add_run("Đồ án Thị giác Máy tính — Nhận diện và Phân loại Lỗi Bo mạch in (PCB)")
    hrun.font.name = "Times New Roman"
    hrun.font.size = Pt(10)
    hrun.font.italic = True
    hrun.font.color.rgb = MUTED
    _add_paragraph_bottom_border(hp, color_hex="D0D7DE", sz="4")

    fp = section.footer.paragraphs[0]
    fp.text = ""
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if prefix:
        r_pre = fp.add_run(prefix)
        r_pre.font.name = "Times New Roman"
        r_pre.font.size = Pt(11)
        r_pre.font.color.rgb = MUTED
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r = fp.add_run()
    r.font.name = "Times New Roman"
    r.font.size = Pt(11)
    r.font.color.rgb = MUTED
    r._r.append(fld_begin)
    r._r.append(instr)
    r._r.append(fld_sep)
    r._r.append(fld_end)


def _add_toc_field(doc: Document) -> None:
    """Chèn trường Mục lục tự động chuẩn Word (Heading 1–3) kèm hyperlink và số trang thật."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)

    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    fld_begin.set(qn("w:dirty"), "true")

    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-3" \\h \\z \\u '

    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")

    placeholder = OxmlElement("w:t")
    placeholder.text = "Nhấn chuột phải chọn Update Field (hoặc F9) để cập nhật số trang mục lục."

    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")

    r = p.add_run()
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    r._r.append(fld_begin)
    r._r.append(instr)
    r._r.append(fld_sep)
    r._r.append(placeholder)
    r._r.append(fld_end)


def _configure_document(doc: Document) -> None:
    _enable_update_fields_on_open(doc)

    # Section 1 dành riêng cho Trang bìa (lề cân đối, có khung viền toàn trang, không header/footer)
    s1 = doc.sections[0]
    s1.page_width = Cm(21.0)
    s1.page_height = Cm(29.7)
    s1.top_margin = Cm(2.2)
    s1.bottom_margin = Cm(2.0)
    s1.left_margin = Cm(2.5)
    s1.right_margin = Cm(2.5)
    _set_section_page_border(s1, enabled=True)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12.5)
    normal.font.color.rgb = BLACK
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.paragraph_format.line_spacing = 1.18
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # Cấu hình Heading 1, 2, 3 chuẩn để Mục lục (TOC) và Navigation Pane tự nhận diện
    h1 = doc.styles["Heading 1"]
    h1.font.name = "Times New Roman"
    h1.font.size = Pt(15)
    h1.font.bold = True
    h1.font.color.rgb = NAVY
    h1._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    h1.paragraph_format.space_before = Pt(2)
    h1.paragraph_format.space_after = Pt(8)
    h1.paragraph_format.keep_with_next = True

    h2 = doc.styles["Heading 2"]
    h2.font.name = "Times New Roman"
    h2.font.size = Pt(13)
    h2.font.bold = True
    h2.font.color.rgb = NAVY
    h2._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    h2.paragraph_format.space_before = Pt(8)
    h2.paragraph_format.space_after = Pt(3)
    h2.paragraph_format.keep_with_next = True

    h3 = doc.styles["Heading 3"]
    h3.font.name = "Times New Roman"
    h3.font.size = Pt(12.5)
    h3.font.bold = True
    h3.font.italic = True
    h3.font.color.rgb = SLATE
    h3._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    h3.paragraph_format.space_before = Pt(6)
    h3.paragraph_format.space_after = Pt(2)
    h3.paragraph_format.keep_with_next = True


def _add_body_section(doc: Document, fmt: str = "decimal", start: int | None = None, footer_prefix: str = "Trang ") -> None:
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.4)
    sec.bottom_margin = Cm(2.4)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(2.0)
    _set_section_page_border(sec, enabled=False)
    _set_section_page_number_format(sec, fmt=fmt, start=start)
    _setup_header_footer(sec, prefix=footer_prefix)


def add_front_title(doc: Document, title: str, page_break: bool = False) -> None:
    """Tiêu đề cho phần mở đầu (không đưa vào mục lục nội dung chương)."""
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(title.upper())
    run.font.name = "Times New Roman"
    run.font.size = Pt(15.5)
    run.font.bold = True
    run.font.color.rgb = NAVY
    _add_paragraph_bottom_border(p, color_hex=NAVY_HEX, sz="10")


def add_chapter_heading(doc: Document, title: str, page_break: bool = True) -> None:
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph(style="Heading 1")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(title.upper())
    run.font.name = "Times New Roman"
    run.font.size = Pt(15.5)
    run.font.bold = True
    run.font.color.rgb = NAVY
    _add_paragraph_bottom_border(p, color_hex=NAVY_HEX, sz="10")


def add_h2(doc: Document, title: str) -> None:
    p = doc.add_paragraph(style="Heading 2")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(title)
    run.font.name = "Times New Roman"
    run.font.size = Pt(13.5)
    run.font.bold = True
    run.font.color.rgb = NAVY


def add_h3(doc: Document, title: str) -> None:
    p = doc.add_paragraph(style="Heading 3")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(title)
    run.font.name = "Times New Roman"
    run.font.size = Pt(13)
    run.font.bold = True
    run.font.italic = True
    run.font.color.rgb = SLATE


def add_body(doc: Document, text: str, indent: bool = True, bold_prefix: str | None = None) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.18
    p.paragraph_format.space_after = Pt(4)
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.7)
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(12.5)
        r0.font.bold = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12.5)


def add_bullet(doc: Document, bold_prefix: str, text: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(2.5)
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(12.5)
        r0.font.bold = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12.5)


def add_callout(doc: Document, title: str, lines: list[str]) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    cell.width = Cm(15.8)
    _set_cell_shading(cell, CALLOUT_BG_HEX)
    _set_cell_margins(cell, top=100, bottom=100, left=160, right=140)
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="4" w:space="0" w:color="C9DCF2"/>'
        f'  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="C9DCF2"/>'
        f'  <w:left w:val="single" w:sz="24" w:space="0" w:color="{NAVY_HEX}"/>'
        f'  <w:right w:val="single" w:sz="4" w:space="0" w:color="C9DCF2"/>'
        f"</w:tcBorders>"
    )
    tc_pr.append(borders)

    p0 = cell.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p0.paragraph_format.space_after = Pt(3)
    r0 = p0.add_run(title)
    r0.font.name = "Times New Roman"
    r0.font.size = Pt(12.5)
    r0.font.bold = True
    r0.font.color.rgb = NAVY

    for idx, line in enumerate(lines):
        p = cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing = 1.2
        p.paragraph_format.space_after = Pt(2 if idx < len(lines) - 1 else 0)
        r = p.add_run(line)
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(3)


def add_styled_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    col_widths_cm: list[float],
    caption: str,
    center_cols: set[int] | None = None,
    bold_rows: set[int] | None = None,
) -> None:
    center_cols = center_cols or set()
    bold_rows = bold_rows or set()

    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(6)
    cap.paragraph_format.space_after = Pt(4)
    cap.paragraph_format.keep_with_next = True
    rc = cap.add_run(caption)
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(12)
    rc.font.bold = True
    rc.font.italic = True
    rc.font.color.rgb = SLATE

    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(tbl)

    # Header row
    hdr_row = tbl.rows[0]
    tr_pr = hdr_row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))
    for j, h_text in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.width = Cm(col_widths_cm[j])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _set_cell_shading(cell, NAVY_HEX)
        _set_cell_margins(cell, top=80, bottom=80, left=80, right=80)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.1
        r = p.add_run(h_text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(11.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    # Data rows
    for i, row_data in enumerate(rows):
        row = tbl.rows[i + 1]
        is_bold = i in bold_rows
        bg = LIGHT_BG_HEX if i % 2 == 1 else "FFFFFF"
        if is_bold:
            bg = "E8EFF7"
        for j, val in enumerate(row_data):
            cell = row.cells[j]
            cell.width = Cm(col_widths_cm[j])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_shading(cell, bg)
            _set_cell_margins(cell, top=65, bottom=65, left=80, right=80)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.12
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(11.5)
            r.font.bold = is_bold

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(3)


def add_figure(
    doc: Document,
    filename: str,
    caption: str,
    width_cm: float = 15.0,
    max_height_cm: float = 18.5,
) -> None:
    img_path = FIG_DIR / filename
    if not img_path.exists():
        raise FileNotFoundError(f"Không tìm thấy hình minh họa: {img_path}")

    with Image.open(img_path) as im:
        w_px, h_px = im.size
    est_h = width_cm * (h_px / w_px)
    final_w = width_cm if est_h <= max_height_cm else max_height_cm * (w_px / h_px)

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Cm(final_w))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(7)
    r = p_cap.add_run(caption)
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.5)
    r.font.italic = True
    r.font.color.rgb = SLATE


def add_split_figure(
    doc: Document,
    filename: str,
    caption_top: str,
    caption_bottom: str,
    width_cm: float = 13.6,
    max_height_cm: float = 18.0,
) -> None:
    """Tách hình ghép dọc cao thành 2 nửa trên/dưới để hiển thị rõ nét, không tràn trang A4."""
    img_path = FIG_DIR / filename
    if not img_path.exists():
        raise FileNotFoundError(f"Không tìm thấy hình minh họa: {img_path}")

    with Image.open(img_path) as im:
        w_px, h_px = im.size
        mid_y = h_px // 2
        halves = [
            (im.crop((0, 0, w_px, mid_y)), caption_top),
            (im.crop((0, mid_y, w_px, h_px)), caption_bottom),
        ]
        for half_im, cap_text in halves:
            buf = io.BytesIO()
            half_im.save(buf, format="PNG")
            buf.seek(0)
            hw, hh = half_im.size
            est_h = width_cm * (hh / hw)
            final_w = width_cm if est_h <= max_height_cm else max_height_cm * (hw / hh)

            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_before = Pt(5)
            p_img.paragraph_format.space_after = Pt(3)
            p_img.paragraph_format.keep_with_next = True
            p_img.add_run().add_picture(buf, width=Cm(final_w))

            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_after = Pt(7)
            r = p_cap.add_run(cap_text)
            r.font.name = "Times New Roman"
            r.font.size = Pt(11.5)
            r.font.italic = True
            r.font.color.rgb = SLATE


def build_cover_page(doc: Document) -> None:
    """Trang bìa chuẩn đồ án ĐH: khung viền đôi toàn trang A4, khối tiêu đề nổi bật, bảng thông tin căn thẳng hàng."""
    def _cp(
        text: str,
        size: float,
        bold: bool = False,
        italic: bool = False,
        color=BLACK,
        space_before: float = 0,
        space_after: float = 4,
        line_spacing: float = 1.25,
    ):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = line_spacing
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.italic = italic
        r.font.color.rgb = color
        return p

    # Khối cơ quan chủ quản / Trường / Khoa
    _cp("BỘ GIÁO DỤC VÀ ĐÀO TẠO", 13, bold=True, color=SLATE, space_before=6, space_after=2)
    _cp("[TÊN TRƯỜNG ĐẠI HỌC CỦA BẠN]", 14.5, bold=True, color=NAVY, space_after=2)
    _cp("KHOA CÔNG NGHỆ THÔNG TIN", 13.5, bold=True, color=NAVY, space_after=10)
    _cp("━━━━━━━━━━━━━━  ❖  ━━━━━━━━━━━━━━", 11, color=NAVY, space_after=46)

    # Khối loại báo cáo & môn học
    _cp("BÁO CÁO ĐỒ ÁN MÔN HỌC", 21, bold=True, color=NAVY, space_after=8)
    _cp("THỊ GIÁC MÁY TÍNH (COMPUTER VISION)", 14, bold=True, color=SLATE, space_after=40)

    # Khối tên đề tài trong khung nền xanh nhạt sang trọng
    title_tbl = doc.add_table(rows=1, cols=1)
    title_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tcell = title_tbl.cell(0, 0)
    tcell.width = Cm(15.2)
    _set_cell_shading(tcell, CALLOUT_BG_HEX)
    _set_cell_margins(tcell, top=180, bottom=180, left=200, right=200)
    tcell._tc.get_or_add_tcPr().append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'  <w:top w:val="single" w:sz="16" w:space="0" w:color="{NAVY_HEX}"/>'
            f'  <w:bottom w:val="single" w:sz="16" w:space="0" w:color="{NAVY_HEX}"/>'
            f'  <w:left w:val="none"/>'
            f'  <w:right w:val="none"/>'
            f"</w:tcBorders>"
        )
    )
    tp0 = tcell.paragraphs[0]
    tp0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tp0.paragraph_format.space_after = Pt(8)
    r_lbl = tp0.add_run("ĐỀ TÀI")
    r_lbl.font.name = "Times New Roman"
    r_lbl.font.size = Pt(13)
    r_lbl.font.bold = True
    r_lbl.font.color.rgb = MUTED

    tp1 = tcell.add_paragraph()
    tp1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tp1.paragraph_format.space_after = Pt(0)
    tp1.paragraph_format.line_spacing = 1.35
    r_title = tp1.add_run(
        "XÂY DỰNG HỆ THỐNG NHẬN DIỆN VÀ PHÂN LOẠI\n"
        "LỖI BO MẠCH IN (PCB DEFECT DETECTION)\n"
        "KẾT HỢP XỬ LÝ ẢNH TRUYỀN THỐNG VÀ HỌC SÂU YOLO11"
    )
    r_title.font.name = "Times New Roman"
    r_title.font.size = Pt(15.5)
    r_title.font.bold = True
    r_title.font.color.rgb = NAVY

    _cp("", 12, space_after=48)

    # Bảng 2 cột không viền căn thẳng tuyệt đối dấu hai chấm
    info_rows = [
        ("Giảng viên hướng dẫn", ":  [Họ và tên Giảng viên hướng dẫn]"),
        ("Sinh viên thực hiện", ":  [Họ và tên Sinh viên 1 — MSSV]"),
        ("", "   [Họ và tên Sinh viên 2 — MSSV (nếu có)]"),
        ("Lớp / Khóa", ":  [Tên lớp — Khóa học]"),
        ("Mã nguồn dự án", ":  github.com/PhamNhanHau/DoAnThiGiacMayTinh"),
    ]
    info_tbl = doc.add_table(rows=len(info_rows), cols=2)
    info_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    # Tắt toàn bộ viền bảng thông tin
    info_tbl._tbl.tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'  <w:top w:val="none"/><w:bottom w:val="none"/>'
            f'  <w:left w:val="none"/><w:right w:val="none"/>'
            f'  <w:insideH w:val="none"/><w:insideV w:val="none"/>'
            f"</w:tblBorders>"
        )
    )
    for idx, (label, val) in enumerate(info_rows):
        row = info_tbl.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width = Cm(5.0)
        c1.width = Cm(9.2)
        _set_cell_margins(c0, top=45, bottom=45, left=40, right=40)
        _set_cell_margins(c1, top=45, bottom=45, left=20, right=40)

        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(label)
        r0.font.name = "Times New Roman"
        r0.font.size = Pt(13)
        r0.font.bold = True
        r0.font.color.rgb = SLATE

        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p1.paragraph_format.space_after = Pt(0)
        r1 = p1.add_run(val)
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(13)
        r1.font.color.rgb = BLACK

    _cp("", 12, space_after=64)
    _cp("TP. Hồ Chí Minh, tháng 12 năm 2026", 13, bold=True, italic=True, color=NAVY, space_after=0)


def build_front_matter(doc: Document) -> None:
    # Section 2: Phần mở đầu đánh số trang La Mã (i, ii)
    _add_body_section(doc, fmt="lowerRoman", start=1, footer_prefix="")

    add_front_title(doc, "TÓM TẮT ĐỒ ÁN", page_break=False)
    add_body(
        doc,
        "Trong dây chuyền sản xuất linh kiện điện tử hiện đại, kiểm tra ngoại quan tự động (Automated Optical Inspection — AOI) đóng vai trò then chốt nhằm loại bỏ sớm các bo mạch in (Printed Circuit Board — PCB) bị khuyết tật trước khi hàn linh kiện. Tuy nhiên, các phương pháp xử lý ảnh truyền thống thường nhạy cảm với sai lệch góc chụp và điều kiện chiếu sáng, trong khi các mô hình học sâu thuần túy đôi khi cần bộ dữ liệu huấn luyện lớn và gặp khó khăn khi doanh nghiệp yêu cầu đối chiếu chặt chẽ với bản thiết kế chuẩn (Golden Board).",
    )
    add_body(
        doc,
        "Đồ án này thiết kế và hiện thực hóa một hệ thống nhận diện và phân loại 6 dạng lỗi PCB công nghiệp (missing_hole, short, open_circuit, mouse_bite, spur, spurious_copper) theo kiến trúc song song hai chế độ: (1) Chế độ Hybrid kết hợp căn chỉnh ảnh ORB + RANSAC Homography + tinh chỉnh mức sub-pixel ECC Affine, chuẩn hóa ánh sáng, bản đồ sai khác kết hợp SSIM và AbsDiff, lọc hình thái học MORPH_OPEN cùng mô hình phân loại ROI YOLO11n-cls (7 lớp, đạt 92,0% Top-1 Accuracy, 0,5 ms/ảnh); và (2) Chế độ Direct YOLO sử dụng mô hình phát hiện đối tượng YOLO11n huấn luyện trên 100% tập dữ liệu công nghiệp Kaggle (10.668 ảnh màu 600×600), đạt Precision 97,84%, Recall 96,30%, F1-score 97,06% và mAP50 96,67% trên tập kiểm thử độc lập gồm 1.068 ảnh (1.662 lỗi) với tốc độ suy luận trung bình 7,01 ms/ảnh trên GPU NVIDIA RTX 3050. Hệ thống được đóng gói hoàn chỉnh với giao diện Web Demo trực quan (Tornado), công cụ dòng lệnh xử lý hàng loạt (Batch CLI) xuất báo cáo CSV/JSON và bộ kiểm thử tự động (8/8 unit tests đạt chuẩn).",
    )
    add_body(
        doc,
        "PCB Defect Detection, Automated Optical Inspection (AOI), ORB, ECC Affine, SSIM, AbsDiff, YOLO11, Hybrid Computer Vision.",
        indent=False,
        bold_prefix="Từ khóa: ",
    )

    add_front_title(doc, "DANH MỤC HÌNH ẢNH MINH HỌA", page_break=False)
    fig_list = [
        ("Hình 2.1: ", "Kết quả căn chỉnh ảnh mạch kiểm tra theo ảnh mạch gốc bằng ORB + ECC Affine."),
        ("Hình 2.2: ", "Trực quan hóa 40 cặp điểm khớp đặc trưng ORB tốt nhất giữa ảnh gốc và ảnh kiểm tra."),
        ("Hình 2.3: ", "Lưới 2×2 các bản đồ sai khác: (1 − SSIM), AbsDiff, mặt nạ giao và kết quả sau MORPH_OPEN."),
        ("Hình 2.4: ", "Kết quả khoanh vùng, cắt ROI và phân loại bằng YOLO11n-cls trên mẫu công nghiệp."),
        ("Hình 4.1: ", "Đường cong huấn luyện (Loss, Precision, Recall, mAP50, mAP50-95) qua 20 epochs."),
        ("Hình 4.2: ", "Biểu đồ benchmark Precision, Recall, F1 và mAP50 theo từng lớp lỗi trên tập Test (1.068 ảnh)."),
        ("Hình 4.3a–b: ", "So sánh trực quan kết quả chế độ Hybrid và Direct YOLO trên đầy đủ 6/6 dạng lỗi PCB."),
    ]
    for prefix, desc in fig_list:
        add_bullet(doc, prefix, desc)

    # Trang riêng cho Mục lục tự động chuẩn Word
    add_front_title(doc, "MỤC LỤC", page_break=True)
    _add_toc_field(doc)

    # Section 3: Nội dung chính bắt đầu từ Trang 1 (chữ số Ả Rập)
    _add_body_section(doc, fmt="decimal", start=1, footer_prefix="Trang ")


def build_chapter_1(doc: Document) -> None:
    add_chapter_heading(doc, "CHƯƠNG 1: TỔNG QUAN ĐỀ TÀI", page_break=False)

    add_h2(doc, "1.1. Đặt vấn đề và bối cảnh công nghiệp")
    add_body(
        doc,
        "Bo mạch in (Printed Circuit Board — PCB) là nền tảng cơ khí và kết nối điện không thể thiếu trong hầu hết các thiết bị điện tử từ điện thoại thông minh, máy tính cá nhân đến hệ thống điều khiển công nghiệp và y tế. Trong quá trình sản xuất hàng loạt (phủ đồng, khắc ăn mòn hóa học, khoan lỗ xuyên mạch, phủ sơn hàn), các sai sót vi mô có thể xuất hiện trên đường mạch với kích thước chỉ vài phần mười milimét. Nếu không được phát hiện ở công đoạn kiểm tra bo mạch trần (bare PCB inspection), một lỗi nhỏ như chập mạch hoặc đứt mạch sẽ làm hỏng toàn bộ cụm linh kiện đắt tiền ở các khâu lắp ráp SMT tiếp theo.",
    )
    add_body(
        doc,
        "Trước đây, việc kiểm tra ngoại quan PCB chủ yếu dựa vào mắt thường của kỹ thuật viên dưới kính lúp hoặc kính hiển vi. Cách làm này có chi phí nhân công cao, tốc độ chậm và độ chính xác suy giảm mạnh do yếu tố mệt mỏi thị giác. Công nghệ kiểm tra quang học tự động (Automated Optical Inspection — AOI) ứng dụng Thị giác Máy tính đã trở thành tiêu chuẩn trong các nhà máy điện tử hiện đại. Tuy nhiên, bài toán AOI thực tế vẫn đối mặt với ba thách thức kỹ thuật cốt lõi: (1) ảnh chụp từ camera dây chuyền luôn có độ dịch chuyển, xoay góc nhỏ và biến thiên cường độ chiếu sáng so với ảnh chuẩn; (2) kích thước vùng lỗi rất nhỏ so với toàn bộ bo mạch (small object detection); và (3) cần đạt đồng thời tốc độ xử lý thời gian thực cùng tỷ lệ bỏ sót lỗi (False Negative) cực thấp.",
    )

    add_h2(doc, "1.2. Mục tiêu và phạm vi nghiên cứu")
    add_body(
        doc,
        "Xuất phát từ nhu cầu thực tiễn và đặc thù của môn học Thị giác Máy tính, đồ án đặt ra các mục tiêu cụ thể sau:",
    )
    add_bullet(
        doc,
        "Mục tiêu 1 — Thiết kế kiến trúc song song 2 chế độ: ",
        "Xây dựng đồng thời chế độ Hybrid (có ảnh mạch gốc chuẩn — Golden Board, kết hợp thuật toán xử lý ảnh cổ điển OpenCV + mạng phân loại học sâu YOLO11n-cls) và chế độ Direct YOLO (không cần ảnh mạch gốc, phát hiện trực tiếp bằng YOLO11n Object Detection) để đáp ứng linh hoạt cả hai kịch bản sản xuất thực tế.",
    )
    add_bullet(
        doc,
        "Mục tiêu 2 — Đạt độ chính xác công nghiệp trên tập dữ liệu lớn: ",
        "Huấn luyện và đánh giá định lượng trên bộ dữ liệu ảnh màu PCB công nghiệp gồm 10.668 ảnh (6 lớp lỗi), hướng tới mAP50 > 95% trên tập kiểm thử độc lập và tốc độ suy luận dưới 15 ms/ảnh trên GPU phổ thông.",
    )
    add_bullet(
        doc,
        "Mục tiêu 3 — Hoàn thiện sản phẩm phần mềm ứng dụng: ",
        "Xây dựng giao diện Web Demo trực quan hỗ trợ trình diễn, công cụ dòng lệnh xử lý hàng loạt (Batch CLI) xuất báo cáo CSV/JSON, notebook trực quan hóa từng bước thuật toán và bộ kiểm thử đơn vị tự động (Unit Tests).",
    )
    add_body(
        doc,
        "Về phạm vi, đề tài tập trung vào bài toán nhận diện và phân loại 6 dạng lỗi phổ biến nhất trên bo mạch PCB trần màu công nghiệp (ảnh đầu vào chuẩn 600×600 hoặc độ phân giải tương đương), chưa mở rộng sang kiểm tra mối hàn linh kiện sau công đoạn hàn dán SMT (PCBA).",
    )

    add_h2(doc, "1.3. Phân loại 6 dạng khuyết tật PCB tiêu chuẩn")
    add_body(
        doc,
        "Hệ thống tập trung nhận diện chính xác 6 loại lỗi cấu trúc kinh điển trong sản xuất bo mạch in theo chuẩn bộ dữ liệu PCB Defect Dataset (Đại học Bắc Kinh / Kaggle), được tóm tắt trong Bảng 1.1 dưới đây.",
    )

    defect_rows = [
        ["0", "missing_hole", "Thiếu lỗ khoan", "Vị trí pad hoặc via không được khoan xuyên mạch, gây cản trở lắp chân linh kiện hoặc kết nối giữa các lớp."],
        ["1", "mouse_bite", "Gặm mép mạch", "Phần rìa đường đồng bị khuyết lõm dạng vết cắn do ăn mòn quá mức, làm giảm tiết diện dẫn dòng và độ bền cơ học."],
        ["2", "open_circuit", "Hở / Đứt mạch", "Đường dẫn đồng bị gián đoạn hoàn toàn, làm ngắt tín hiệu hoặc mất nguồn nuôi mạch điện."],
        ["3", "short", "Chập mạch", "Hai đường dẫn độc lập bị nối tắt bởi cầu đồng thừa mảnh, có nguy cơ gây quá dòng hoặc cháy nổ linh kiện."],
        ["4", "spur", "Gai đồng", "Mẩu đồng thừa nhô ra từ cạnh đường mạch nhưng chưa chạm đường kế cận, làm tăng nhiễu cao tần và nguy cơ phóng điện."],
        ["5", "spurious_copper", "Đồng thừa rải rác", "Các mảng đồng độc lập sót lại trên nền cách điện do quá trình ăn mòn hóa học không sạch."],
    ]
    add_styled_table(
        doc,
        ["ID", "Tên lớp (EN)", "Tên tiếng Việt", "Đặc điểm hình học & tác hại kỹ thuật"],
        defect_rows,
        [1.1, 3.2, 3.0, 8.7],
        "Bảng 1.1: Mô tả chi tiết 6 dạng lỗi PCB trong phạm vi nghiên cứu",
        center_cols={0},
    )

    add_h2(doc, "1.4. Tổng quan các phương pháp hiện có và hướng tiếp cận đề xuất")
    add_body(
        doc,
        "Các nghiên cứu về phát hiện lỗi PCB trong tài liệu chuyên ngành chia thành ba nhóm chính: (1) Nhóm so sánh ảnh tham chiếu truyền thống (Reference-based) sử dụng căn chỉnh hình học và phép trừ điểm ảnh (XOR, AbsDiff, SSIM). Nhóm này không cần dữ liệu gán nhãn để phát hiện vùng nghi ngờ, hoạt động rất tốt khi có Golden Board nhưng dễ phát sinh nhiễu giả dọc cạnh mạch khi căn chỉnh lệch dù chỉ 1 pixel và không tự phân loại được tên lỗi; (2) Nhóm không tham chiếu dùng Học sâu (Deep Learning Object Detection) như Faster R-CNN, SSD và họ YOLO (YOLOv5/v8/v11). Nhóm này phát hiện và phân loại trực tiếp chỉ từ một ảnh đầu vào, tốc độ rất cao nhưng đòi hỏi dữ liệu huấn luyện phong phú và có thể giảm độ tin cậy khi gặp mẫu mạch có bố cục hoàn toàn lạ; và (3) Nhóm lai ghép (Hybrid) tận dụng xử lý ảnh cổ điển để định vị chính xác vùng sai khác (ROI) kết hợp mạng CNN/YOLO nhẹ để phân loại ROI đó là lỗi gì hay chỉ là nhiễu nền (normal).",
    )
    add_body(
        doc,
        "Thay vì chỉ cài đặt đơn lẻ một phương pháp, đồ án chọn triển khai song song cả nhánh Hybrid cải tiến (ORB + ECC sub-pixel + SSIM ∩ AbsDiff + YOLO11n-cls) và nhánh Direct YOLO11n-detect trong cùng một hệ thống thống nhất. Thiết kế này vừa giúp làm nổi bật giá trị nền tảng của Thị giác Máy tính cổ điển lẫn sức mạnh của Học sâu hiện đại, vừa cho phép người vận hành đối chứng kết quả chéo để nâng cao độ tin cậy thực tế.",
    )


def build_chapter_2(doc: Document) -> None:
    add_chapter_heading(doc, "CHƯƠNG 2: CƠ SỞ LÝ THUYẾT VÀ PHƯƠNG PHÁP ĐỀ XUẤT", page_break=True)

    add_h2(doc, "2.1. Kiến trúc tổng thể hệ thống song song 2 chế độ")
    add_body(
        doc,
        "Hệ thống được xây dựng theo cấu trúc mô-đun hóa cao, cho phép người dùng lựa chọn một trong hai luồng xử lý độc lập tùy thuộc vào việc có sẵn ảnh bo mạch chuẩn (Reference / Golden Board) hay không:",
    )
    add_bullet(
        doc,
        "Luồng 1 — Chế độ Hybrid (Có ảnh mạch gốc): ",
        "Ảnh mạch gốc (Ref) và ảnh kiểm tra (Test) đi qua mô-đun căn chỉnh (src/align.py: ORB + RANSAC Homography → ECC Affine sub-pixel + valid_mask) → mô-đun phát hiện sai khác (src/detect.py: chuẩn hóa sáng → SSIM ∩ AbsDiff → ngưỡng Otsu chặn dưới → MORPH_OPEN → trích xuất contour & khung bao ROI) → mô-đun phân loại ROI (src/classifier.py: cắt vùng ảnh đệm biên → YOLO11n-cls phân loại 7 lớp, tự động loại bỏ lớp normal).",
    )
    add_bullet(
        doc,
        "Luồng 2 — Chế độ Direct YOLO (Không cần ảnh mạch gốc): ",
        "Ảnh kiểm tra (Test) được đưa trực tiếp vào mô hình phát hiện đối tượng một giai đoạn YOLO11n-detect (models/pcb_detect_best.pt, kích thước đầu vào 512×512), trả về đồng thời tọa độ khung bao (bounding box), nhãn lỗi trong 6 lớp và điểm tin cậy sau bước Non-Maximum Suppression (NMS).",
    )

    add_h2(doc, "2.2. Nhánh 1: Phương pháp Hybrid (OpenCV + SSIM + YOLO11n-cls)")

    add_h3(doc, "2.2.1. Căn chỉnh ảnh hai tầng: ORB + RANSAC Homography và ECC Affine")
    add_body(
        doc,
        "Trong thực tế chụp ảnh dây chuyền, bo mạch kiểm tra thường bị xoay lệch vài độ hoặc tịnh tiến so với bo mạch chuẩn. Nếu so sánh trực tiếp từng điểm ảnh, toàn bộ các cạnh đường mạch sẽ bị báo sai khác giả. Để giải quyết triệt để vấn đề này, mô-đun src/align.py áp dụng quy trình căn chỉnh hai tầng:",
    )
    add_bullet(
        doc,
        "Tầng 1 — Căn chỉnh thô bằng ORB + RANSAC Homography: ",
        "Sử dụng bộ trích xuất đặc trưng ORB (Oriented FAST and Rotated BRIEF, tối đa 2.000 điểm đặc trưng) với ưu điểm bất biến xoay và tốc độ tính toán nhanh gấp nhiều lần SIFT/SURF. Các bộ mô tả nhị phân được khớp bằng Brute-Force Matcher với khoảng cách Hamming (crossCheck=True), giữ lại 20% cặp điểm khớp tốt nhất (tối thiểu 10 điểm). Từ tập điểm này, ma trận biến đổi phối cảnh Homography H (3×3) được ước lượng bằng thuật toán RANSAC (ngưỡng sai số tái chiếu 5,0 pixel) nhằm loại bỏ các điểm khớp ngoại lai (outliers), sau đó biến đổi ảnh kiểm tra bằng hàm cv2.warpPerspective.",
    )
    add_bullet(
        doc,
        "Tầng 2 — Tinh chỉnh sub-pixel bằng ECC Affine và mặt nạ hợp lệ (valid_mask): ",
        "Do ORB làm việc trên tọa độ điểm nguyên, ảnh sau Homography vẫn có thể lệch 0,5–1,5 pixel. Hệ thống tiếp tục áp dụng thuật toán Enhanced Correlation Coefficient (ECC) theo mô hình biến đổi Affine (cv2.MOTION_AFFINE, tối đa 40 vòng lặp, ngưỡng hội tụ ε = 10⁻⁴) để tối đa hóa hệ số tương quan cường độ giữa hai ảnh ở mức dưới 1 pixel (sub-pixel). Đồng thời, một mặt nạ nhị phân valid_mask được biến đổi song song nhằm loại bỏ hoàn toàn các dải viền đen sinh ra ở mép ảnh sau phép warp. Nếu hai ảnh khác biệt quá lớn khiến ECC không hội tụ, hệ thống có cơ chế fallback an toàn giữ nguyên kết quả tầng ORB.",
    )

    add_figure(
        doc,
        "01_alignment_steps.png",
        "Hình 2.1: Quá trình căn chỉnh ảnh mạch kiểm tra (1b) khớp hoàn toàn với ảnh mạch gốc (1a) thành ảnh sau căn chỉnh ORB + ECC (1c).",
        width_cm=15.2,
    )
    add_figure(
        doc,
        "02_orb_matches.png",
        "Hình 2.2: Trực quan hóa 40 cặp điểm khớp đặc trưng ORB tốt nhất giữa ảnh mạch gốc và ảnh kiểm tra (Mẫu 01 — Missing Hole).",
        width_cm=14.8,
    )

    add_h3(doc, "2.2.2. Chuẩn hóa ánh sáng và phát hiện sai khác kết hợp SSIM ∩ AbsDiff")
    add_body(
        doc,
        "Sau khi căn chỉnh hình học, sai khác ánh sáng cục bộ hoặc tổng thể giữa hai lần chụp có thể gây nhiễu cho phép trừ ảnh. Do đó, trước khi so sánh, mô-đun src/detect.py thực hiện thu hẹp nhẹ valid_mask bằng phép co hình thái (erode kernel 13×13) để viền đen không loang vào cửa sổ lọc, sau đó chuẩn hóa trung bình và độ lệch chuẩn độ sáng của ảnh kiểm tra theo ảnh gốc theo công thức:",
    )
    add_callout(
        doc,
        "Công thức chuẩn hóa ánh sáng và chỉ số tương đồng cấu trúc SSIM",
        [
            "1) Chuẩn hóa ánh sáng:  I_norm = (I_test − μ_test) × (σ_ref / σ_test) + μ_ref, giới hạn trong [0, 255].",
            "2) Chỉ số SSIM cục bộ (cửa sổ Gaussian 11×11, σ = 1,5):  SSIM(x, y) = [(2·μ_x·μ_y + C₁)(2·σ_xy + C₂)] / [(μ_x² + μ_y² + C₁)(σ_x² + σ_y² + C₂)], với C₁ = (0,01·255)² và C₂ = (0,03·255)².",
            "3) Bản đồ sai khác kết hợp:  M_final = MORPH_OPEN( Threshold(255·(1 − SSIM), max(T_otsu1, T_min))  ∩  Threshold(|I_ref − I_norm|, max(T_otsu2, 0,65·T_min)) ).",
        ],
    )
    add_body(
        doc,
        "Điểm cải tiến kỹ thuật quan trọng của đồ án nằm ở ba cơ chế phối hợp: (1) Kết hợp giao (bitwise AND) giữa bản đồ sai khác cấu trúc (1 − SSIM) và sai khác cường độ điểm ảnh tuyệt đối (AbsDiff) giúp giữ lại những điểm vừa khác biệt về cấu trúc vừa khác biệt rõ về cường độ sáng; (2) Chặn dưới ngưỡng tự động Otsu bằng tham số min_diff_thresh (mặc định 40) giúp ngăn thuật toán Otsu tự khuếch đại nhiễu nền khi kiểm tra một bo mạch hoàn toàn không có lỗi; và (3) Phép mở hình thái học MORPH_OPEN với kernel hình elip (3×3 cho lỗi mảnh như short hoặc 5×5 cho mạch nhiễu cao) giúp quét sạch các dải nhiễu cạnh mảnh 1–2 pixel dọc theo mép đường mạch đồng.",
    )

    add_figure(
        doc,
        "03_diff_maps_2x2.png",
        "Hình 2.3: Minh họa lưới 2×2 các bản đồ trung gian trong mô-đun phát hiện sai khác: (2a) Bản đồ 1 − SSIM, (2b) Bản đồ AbsDiff, (2c) Mặt nạ giao SSIM ∩ AbsDiff và (2d) Mặt nạ sạch sau lọc hình thái MORPH_OPEN 3×3.",
        width_cm=9.8,
    )

    add_h3(doc, "2.2.3. Bộ phân loại ROI bằng mô hình YOLO11n-cls (7 lớp)")
    add_body(
        doc,
        "Từ mặt nạ nhị phân sạch, hệ thống tìm các đường bao ngoài (cv2.findContours) và lọc theo diện tích tối thiểu min_area. Mỗi khung bao nghi lỗi (x, y, w, h) được mở rộng thêm khoảng đệm ngữ cảnh (padding) tỷ lệ thuận với kích thước vùng lỗi trước khi cắt (crop) từ ảnh màu kiểm tra và đưa vào mô hình phân loại YOLO11n-cls (kích thước đầu vào 128×128). Khác với các hệ thống chỉ huấn luyện 6 lớp lỗi, đồ án bổ sung thêm lớp thứ 7 là normal (vùng mạch bình thường/nhiễu giả). Nhờ lớp normal này, ngay cả khi bước xử lý ảnh cổ điển lọt qua một vùng nhiễu ánh sáng, bộ phân loại học sâu sẽ nhận diện là normal và tự động loại bỏ, giảm mạnh tỷ lệ báo động giả (False Positive).",
    )

    add_figure(
        doc,
        "04_hybrid_roi_crops.png",
        "Hình 2.4: Kết quả phát hiện chế độ Hybrid trên Mẫu 01 (Missing Hole) cùng hai ảnh cắt ROI thực tế được đưa qua mô hình phân loại YOLO11n-cls với độ tin cậy trên 99%.",
        width_cm=14.8,
    )

    add_h2(doc, "2.3. Nhánh 2: Phương pháp Direct YOLO11n Object Detection")
    add_body(
        doc,
        "Trong nhiều dây chuyền sửa chữa hoặc kiểm tra lô nhỏ, ảnh bo mạch chuẩn (Golden Board) không phải lúc nào cũng sẵn có hoặc điều kiện chụp thay đổi quá lớn khiến việc căn chỉnh hình học gặp khó khăn. Nhánh thứ hai giải quyết triệt để kịch bản này bằng kiến trúc phát hiện đối tượng một giai đoạn (one-stage detector) YOLO11n (Ultralytics, phiên bản nano) — dòng mô hình nhẹ nhất nhưng có hiệu năng vượt trội nhờ khối trích xuất đặc trưng C3k2 và cơ chế chú ý không gian C2PSA (Cross Stage Partial with Spatial Attention) giúp tăng cường khả năng nhận diện các vật thể kích thước nhỏ như gai đồng (spur) hoặc cầu chập mảnh (short).",
    )
    add_body(
        doc,
        "Mô hình YOLO11n sử dụng đầu phát hiện tách nhánh không dùng hộp neo (anchor-free decoupled head), tách biệt nhánh hồi quy tọa độ khung bao (sử dụng hàm mất mát CIoU kết hợp Distribution Focal Loss — DFL) và nhánh phân loại (sử dụng Binary Cross-Entropy — BCE). Quá trình huấn luyện trên tập dữ liệu PCB tắt tính năng ghép ảnh Mosaic (mosaic=0.0) nhằm bảo toàn nguyên vẹn kích thước tương đối và bối cảnh đường mạch của các lỗi siêu nhỏ, tránh hiện tượng thu nhỏ làm mất hoàn toàn đặc trưng của lỗi mouse_bite và spur.",
    )

    add_h2(doc, "2.4. Phân tích lý thuyết: Vì sao độ tin cậy Hybrid cao hơn Direct YOLO?")
    add_body(
        doc,
        "Một hiện tượng rất đáng chú ý trong quá trình thử nghiệm là trên cùng một mẫu lỗi PCB, chế độ Hybrid thường trả về độ tin cậy (confidence) khoảng 97%–99,9%, trong khi chế độ Direct YOLO trả về khoảng 74%–88%. Hiểu rõ bản chất toán học của sự khác biệt này giúp tránh hiểu nhầm rằng mô hình này luôn chính xác hơn mô hình kia:",
    )
    add_callout(
        doc,
        "Bản chất toán học: Softmax trên ROI (Hybrid) so với Sigmoid trên toàn ảnh (Direct YOLO)",
        [
            "• Chế độ Hybrid (YOLO11n-cls — Phân loại ảnh đơn nhãn): Vị trí lỗi đã được OpenCV + SSIM khoanh sẵn và phóng to khít vào khung 128×128. Đầu ra sử dụng hàm Softmax ép tổng xác suất 7 lớp bằng 100%. Khi hình ảnh lỗi nằm ngay tâm khung cắt và tách biệt rõ rệt với 6 lớp còn lại, xác suất Softmax dễ dàng đạt 98%–99,9%.",
            "• Chế độ Direct YOLO (YOLO11n-detect — Phát hiện đa đối tượng): Mô hình phải đồng thời tìm kiếm vị trí lỗi nhỏ (chỉ 15–30 pixel) giữa hàng nghìn chi tiết nền trên toàn ảnh 512×512 mà không có ảnh gốc đối chiếu. Điểm tin cậy được tính qua hàm Sigmoid độc lập kết hợp chất lượng định vị (IoU) và phân loại, do đó mức 75%–88% đã thể hiện độ chắc chắn rất cao trên thực tế (ngưỡng chuẩn thường dùng là conf = 0,25).",
        ],
    )


def build_chapter_3(doc: Document) -> None:
    add_chapter_heading(doc, "CHƯƠNG 3: DỮ LIỆU VÀ THIẾT KẾ HỆ THỐNG", page_break=True)

    add_h2(doc, "3.1. Bộ dữ liệu ảnh màu PCB công nghiệp (Kaggle)")
    add_body(
        doc,
        "Để đảm bảo mô hình hoạt động tốt trên điều kiện thực tế thay vì ảnh tổng hợp đơn giản, đồ án sử dụng bộ dữ liệu ảnh màu công nghiệp Printed Circuit Board (PCB) Defects chuẩn hóa theo định dạng YOLO (nguồn Kaggle / Peking University Open Lab on Human Robot Interaction). Bộ dữ liệu gồm tổng cộng 10.668 ảnh màu độ phân giải 600×600 pixel bao phủ đầy đủ 6 dạng lỗi PCB với nhiều điều kiện ánh sáng, hướng xoay và bố cục mạch khác nhau. Phân chia tập dữ liệu chuẩn được trình bày tại Bảng 3.1.",
    )

    ds_rows = [
        ["Tập huấn luyện (Train)", "8.534 ảnh", "80,0%", "Huấn luyện mô hình YOLO11n-detect và trích xuất tập ROI train"],
        ["Tập kiểm định (Val)", "1.066 ảnh", "10,0%", "Tinh chỉnh siêu tham số, chọn checkpoint tốt nhất (best.pt)"],
        ["Tập kiểm thử (Test)", "1.068 ảnh", "10,0%", "Đánh giá định lượng độc lập cuối cùng (chứa 1.662 thực thể lỗi)"],
        ["Tổng cộng", "10.668 ảnh", "100,0%", "6 lớp lỗi công nghiệp, định dạng nhãn chuẩn YOLO (.txt)"],
    ]
    add_styled_table(
        doc,
        ["Phân tập dữ liệu", "Số lượng ảnh", "Tỷ lệ", "Mục đích sử dụng trong đồ án"],
        ds_rows,
        [3.8, 2.6, 1.8, 7.8],
        "Bảng 3.1: Cấu trúc phân chia bộ dữ liệu PCB công nghiệp (10.668 ảnh 600×600)",
        center_cols={1, 2},
        bold_rows={3},
    )

    add_h2(doc, "3.2. Xây dựng tập dữ liệu ROI (7 lớp) và bộ mẫu kiểm thử Hybrid")
    add_body(
        doc,
        "Để huấn luyện bộ phân loại YOLO11n-cls cho nhánh Hybrid, đồ án xây dựng script tự động src/prepare_roi_dataset.py trích xuất các khung cắt ROI trực tiếp từ nhãn ground-truth của tập Kaggle kèm khoảng đệm ngữ cảnh, đồng thời lấy mẫu ngẫu nhiên các vùng không giao cắt với bất kỳ nhãn lỗi nào để tạo lớp thứ 7 là normal (nền mạch bình thường). Tổng cộng tập data/roi_dataset/ gồm 2.660 ảnh ROI cân bằng tuyệt đối giữa 7 lớp: 2.100 ảnh huấn luyện (300 ảnh/lớp) và 560 ảnh kiểm định (80 ảnh/lớp).",
    )
    add_body(
        doc,
        "Bên cạnh đó, để kiểm thử và trình diễn trực quan chế độ Hybrid trên đủ cả 6 dạng lỗi công nghiệp, script src/create_hybrid_samples.py tạo bộ 6 cặp ảnh chuẩn (data/reference/ và data/test/) tương ứng với 6 loại lỗi: sample_01 (missing_hole — 2 lỗi), sample_02 (spurious_copper — 1 lỗi), sample_03 (short — 1 lỗi), sample_04 (mouse_bite — 1 lỗi), sample_05 (spur — 3 lỗi) và sample_06 (open_circuit — 1 lỗi). Mỗi cặp gồm ảnh kiểm tra thực tế có lỗi và ảnh mạch gốc tham chiếu tương ứng.",
    )

    add_h2(doc, "3.3. Thiết kế kiến trúc phần mềm và tổ chức mã nguồn")
    add_body(
        doc,
        "Mã nguồn dự án được tổ chức rõ ràng theo nguyên tắc tách biệt trách nhiệm (Separation of Concerns), dễ bảo trì, dễ mở rộng và tương thích hoàn toàn giữa máy tính có GPU NVIDIA lẫn máy tính chỉ có CPU của các thành viên trong nhóm. Chi tiết vai trò từng thành phần mã nguồn được tổng hợp trong Bảng 3.2.",
    )

    arch_rows = [
        ["src/utils.py", "Đọc và lưu ảnh OpenCV hỗ trợ đầy đủ đường dẫn tiếng Việt Unicode trên Windows."],
        ["src/align.py", "Căn chỉnh ảnh hai tầng: ORB + RANSAC Homography, tinh chỉnh ECC Affine và sinh valid_mask."],
        ["src/detect.py", "Chuẩn hóa sáng/tương phản, tính bản đồ SSIM thuần NumPy/OpenCV, kết hợp AbsDiff và MORPH_OPEN."],
        ["src/classifier.py", "Bọc mô hình YOLO11n-cls phân loại ROI 7 lớp, tự động cấu hình YOLO_CONFIG_DIR nội bộ."],
        ["src/train_classifier.py", "Huấn luyện mô hình phân loại ROI 7 lớp và xuất trọng số models/pcb_cls_best.pt."],
        ["src/train_detect.py", "Huấn luyện và khôi phục (--resume) mô hình phát hiện trực tiếp YOLO11n-detect."],
        ["src/evaluate.py", "Đánh giá định lượng trên tập val/test (Precision, Recall, F1, mAP50, mAP50-95, ms/ảnh) xuất JSON/MD."],
        ["main.py", "Giao diện dòng lệnh (CLI) hỗ trợ cả chế độ đơn lẻ và xử lý hàng loạt (--test-dir / --ref-dir)."],
        ["app.py & web/index.html", "Máy chủ Web Demo dùng Tornado (không cần cài thêm framework web) chạy tại cổng 8501."],
        ["tests/test_core_pipeline.py", "Bộ 8 kiểm thử đơn vị (unittest) xác minh tính đúng đắn của utils, align, detect, classifier."],
    ]
    add_styled_table(
        doc,
        ["Tệp / Mô-đun", "Chức năng và trách nhiệm chính"],
        arch_rows,
        [4.8, 11.2],
        "Bảng 3.2: Danh mục các mô-đun phần mềm cốt lõi trong dự án",
    )

    add_h2(doc, "3.4. Giao diện Web Demo, xử lý hàng loạt (Batch CLI) và kiểm thử tự động")
    add_body(
        doc,
        "Nhằm phục vụ trực tiếp cho buổi thuyết trình bảo vệ đồ án cũng như cho phép người dùng không chuyên thao tác dễ dàng, hệ thống tích hợp giao diện Web Demo hiện đại (app.py + web/index.html) xây dựng trên thư viện Tornado sẵn có trong môi trường Python, loại bỏ hoàn toàn phụ thuộc vào các gói nặng bên ngoài. Giao diện cung cấp các tính năng nổi bật:",
    )
    add_bullet(
        doc,
        "Chuyển đổi tức thì giữa 2 chế độ: ",
        "Hỗ trợ chọn nhanh 1-click toàn bộ 6 mẫu ảnh công nghiệp (đủ 6 loại lỗi) hoặc tải lên cặp ảnh bất kỳ từ máy tính kèm xem trước trực tiếp.",
    )
    add_bullet(
        doc,
        "Tinh chỉnh tham số thời gian thực & quản lý phần cứng: ",
        "Thanh trượt điều chỉnh min_area, min_diff, open_kernel, bật/tắt ECC sub-pixel (chế độ Hybrid), ngưỡng conf (chế độ Direct YOLO), tự động nhận diện CUDA GPU hoặc cho phép ép chạy CPU, ẩn các tệp trọng số nền chưa huấn luyện (yolo11n.pt) để tránh chọn nhầm.",
    )
    add_bullet(
        doc,
        "Trực quan hóa & xuất báo cáo: ",
        "Hiển thị thời gian xử lý (ms), bảng chi tiết từng lỗi (tọa độ x, y, w, h, nhãn, độ tin cậy), hộp thoại phóng to ảnh kết quả và nút tải xuống ảnh đánh dấu (.png) cùng báo cáo cấu trúc (.json).",
    )
    add_body(
        doc,
        "Ngoài Web Demo, công cụ dòng lệnh main.py hỗ trợ chế độ xử lý hàng loạt (--test-dir và tùy chọn --ref-dir), tự động quét toàn bộ thư mục ảnh, lưu ảnh đã khoanh vùng lỗi và tổng hợp báo cáo chuẩn hóa dưới hai định dạng batch_report.json và batch_report.csv. Về mặt đảm bảo chất lượng phần mềm, bộ kiểm thử tự động tests/test_core_pipeline.py gồm 8 ca kiểm thử (kiểm tra đọc/ghi đường dẫn Unicode, căn chỉnh ảnh xoay 3°, xác nhận mạch không lỗi báo 0 lỗi, phát hiện lỗi nhân tạo có/không có lệch sáng, tải và suy luận bộ phân loại) đều đạt kết quả 8/8 PASS trong 2,92 giây.",
    )


def build_chapter_4(doc: Document) -> None:
    add_chapter_heading(doc, "CHƯƠNG 4: THỰC NGHIỆM VÀ ĐÁNH GIÁ KẾT QUẢ", page_break=True)

    add_h2(doc, "4.1. Môi trường thực nghiệm")
    add_body(
        doc,
        "Toàn bộ quá trình huấn luyện, tinh chỉnh tham số và đo đạc hiệu năng được thực hiện trên môi trường đồng nhất nhằm đảm bảo tính khách quan và khả năng tái lập kết quả. Các thông số phần cứng và phần mềm chính được liệt kê tại Bảng 4.1.",
    )

    env_rows = [
        ["Hệ điều hành", "Microsoft Windows (64-bit)"],
        ["GPU huấn luyện & suy luận", "NVIDIA GeForce RTX 3050 Laptop GPU (CUDA 13.0)"],
        ["Ngôn ngữ & Môi trường", "Python 3.15 trong môi trường ảo .venv"],
        ["Thư viện Học sâu", "PyTorch 2.14.1+cu130, Ultralytics YOLO11"],
        ["Thư viện Xử lý ảnh", "OpenCV 5.1.0, NumPy, Pillow, Matplotlib"],
        ["Máy chủ Web Demo", "Tornado 6.6.1 (chạy nội bộ tại http://127.0.0.1:8501)"],
    ]
    add_styled_table(
        doc,
        ["Thành phần", "Cấu hình chi tiết"],
        env_rows,
        [5.2, 10.8],
        "Bảng 4.1: Cấu hình môi trường phần cứng và phần mềm thực nghiệm",
    )

    add_h2(doc, "4.2. Quá trình huấn luyện mô hình")
    add_body(
        doc,
        "Đối với nhánh Hybrid, bộ phân loại ROI YOLO11n-cls được huấn luyện trên 2.100 ảnh ROI (7 lớp, kích thước 128×128, batch size 64, 5 epochs) và đạt Top-1 Accuracy 92,0%, Top-5 Accuracy 100% trên 560 ảnh validation với tốc độ suy luận chỉ 0,5 ms/ảnh (lưu tại models/pcb_cls_best.pt).",
    )
    add_body(
        doc,
        "Đối với nhánh Direct YOLO, quá trình huấn luyện mô hình YOLO11n-detect được tiến hành theo chiến lược 2 giai đoạn có kiểm soát: (1) Giai đoạn Baseline nhanh (8 epochs trên 25% tập dữ liệu, imgsz=512, batch=16, lưu dự phòng tại models/pcb_detect_ep8_f025.pt) nhằm kiểm chứng nhanh đường ống dữ liệu và độ hội tụ; và (2) Giai đoạn Fine-tune đầy đủ (20 epochs trên 100% tập train gồm 8.534 ảnh, imgsz=512, batch=16, mosaic=0.0, lưu tại models/pcb_detect_best.pt). Như minh họa ở Hình 4.1, các hàm mất mát (box_loss, cls_loss, dfl_loss) giảm đều và mượt mà qua cả 20 epochs không có dấu hiệu quá khớp (overfitting), đồng thời mAP50 trên tập validation tăng nhanh và hội tụ vững chắc ở mức 98,8% (Precision 97,8%, Recall 96,7%, mAP50-95 đạt 54,1%).",
    )

    add_figure(
        doc,
        "06_training_curves_20ep.png",
        "Hình 4.1: Diễn biến các hàm mất mát và độ đo đánh giá (Precision, Recall, mAP50, mAP50-95) của mô hình YOLO11n-detect qua 20 epochs trên 100% dữ liệu.",
        width_cm=15.0,
    )

    add_h2(doc, "4.3. Kết quả đánh giá định lượng trên tập Test độc lập (1.068 ảnh)")
    add_body(
        doc,
        "Để đánh giá khả năng tổng quát hóa khách quan trên dữ liệu chưa từng thấy trong quá trình huấn luyện, script src/evaluate.py được chạy trên toàn bộ 1.068 ảnh của tập Test (chứa tổng cộng 1.662 thực thể lỗi, ngưỡng conf=0,25, IoU=0,50). Bảng 4.2 cho thấy bước nhảy vọt ấn tượng khi mở rộng từ mốc Baseline 8 epoch (25% dữ liệu) lên bản chốt cuối 20 epoch (100% dữ liệu): mAP50 tăng thêm +33,9 điểm phần trăm (từ 62,8% lên 96,7%) và F1-score tăng từ 75,0% lên 97,1%.",
    )

    cmp_rows = [
        ["Baseline nhanh (8 ep, 25% data)", "0,685", "0,828", "0,750", "0,628", "0,287", "3,7 ms/ảnh"],
        ["Chốt cuối (20 ep, 100% data)", "0,978", "0,963", "0,971", "0,967", "0,516", "7,0 ms/ảnh"],
    ]
    add_styled_table(
        doc,
        ["Phiên bản mô hình", "Precision", "Recall", "F1-score", "mAP50", "mAP50-95", "Tốc độ (RTX 3050)"],
        cmp_rows,
        [4.8, 1.8, 1.7, 1.8, 1.8, 2.0, 2.1],
        "Bảng 4.2: So sánh hiệu năng giữa mốc Baseline và bản Chốt cuối trên tập Test (1.068 ảnh)",
        center_cols={1, 2, 3, 4, 5, 6},
        bold_rows={1},
    )

    add_body(
        doc,
        "Chi tiết kết quả theo từng lớp lỗi của mô hình chốt cuối (models/pcb_detect_best.pt) được trình bày trong Bảng 4.3 và trực quan hóa tại Hình 4.2. Toàn bộ 6/6 lớp lỗi đều đạt mAP50 trên 94% và F1-score trên 95,7%. Cao nhất là missing_hole (mAP50 = 99,33%, Recall = 99,29%) và short (mAP50 = 98,26%) nhờ đặc trưng hình học tương phản rõ rệt; lớp open_circuit đạt độ chính xác Precision gần như tuyệt đối 99,88%. Hai lớp khó nhất là spur (mAP50 = 94,09%, Recall = 93,19%) và spurious_copper (mAP50 = 95,21%) do các mẩu gai đồng rất nhỏ dễ lẫn với mép đường mạch gốc. Về tốc độ, tổng thời gian xử lý trung bình là 7,01 ms/ảnh (tương đương ~142 FPS trên GPU RTX 3050), hoàn toàn đáp ứng yêu cầu kiểm tra thời gian thực trên dây chuyền công nghiệp.",
    )

    cls_rows = [
        ["Tất cả (All — 1.662 lỗi)", "0,9784", "0,9630", "0,9706", "0,9667", "0,5161"],
        ["missing_hole (Thiếu lỗ)", "0,9837", "0,9929", "0,9883", "0,9933", "0,5780"],
        ["short (Chập mạch)", "0,9817", "0,9745", "0,9781", "0,9826", "0,5183"],
        ["open_circuit (Hở mạch)", "0,9988", "0,9623", "0,9802", "0,9749", "0,5115"],
        ["mouse_bite (Gặm mép)", "0,9609", "0,9618", "0,9614", "0,9564", "0,4913"],
        ["spurious_copper (Đồng thừa)", "0,9595", "0,9545", "0,9570", "0,9521", "0,5051"],
        ["spur (Gai đồng)", "0,9859", "0,9319", "0,9582", "0,9409", "0,4925"],
    ]
    add_styled_table(
        doc,
        ["Lớp lỗi", "Precision", "Recall", "F1-score", "mAP50", "mAP50-95"],
        cls_rows,
        [5.0, 2.2, 2.2, 2.2, 2.2, 2.2],
        "Bảng 4.3: Kết quả đánh giá chi tiết từng lớp lỗi của models/pcb_detect_best.pt trên tập Test (1.068 ảnh)",
        center_cols={1, 2, 3, 4, 5},
        bold_rows={0},
    )

    add_figure(
        doc,
        "07_test_benchmark_per_class.png",
        "Hình 4.2: Biểu đồ so sánh các chỉ số Precision, Recall, F1 và mAP50 theo từng lớp lỗi trên tập kiểm thử độc lập gồm 1.068 ảnh.",
        width_cm=14.8,
    )

    add_h2(doc, "4.4. So sánh thực nghiệm giữa chế độ Hybrid và Direct YOLO")
    add_body(
        doc,
        "Để đối chứng trực tiếp hai nhánh kiến trúc trên cùng điều kiện đầu vào, cả chế độ Hybrid (với cấu hình tối ưu min_area=30, min_diff=40, open_kernel=3, refine_ecc=True) và chế độ Direct YOLO (conf=0,25) được chạy song song trên bộ 6 mẫu công nghiệp đại diện cho đầy đủ 6/6 loại lỗi PCB. Kết quả trực quan được trình bày ở Hình 4.3 và tổng hợp so sánh tiêu chí kỹ thuật trong Bảng 4.4.",
    )

    add_split_figure(
        doc,
        "05_hybrid_vs_direct_6samples.png",
        "Hình 4.3a: So sánh trực quan Hybrid (giữa) và Direct YOLO (phải) trên Mẫu 01–03 (missing_hole, spurious_copper, short).",
        "Hình 4.3b: So sánh trực quan Hybrid (giữa) và Direct YOLO (phải) trên Mẫu 04–06 (mouse_bite, spur, open_circuit).",
        width_cm=11.4,
        max_height_cm=14.8,
    )

    mode_rows = [
        ["Yêu cầu ảnh mạch gốc (Ref)", "Bắt buộc có Golden Board cùng mẫu", "Không cần (chỉ cần 1 ảnh kiểm tra)"],
        ["Nguyên lý định vị lỗi", "Căn chỉnh ORB+ECC + SSIM ∩ AbsDiff", "Mạng nơ-ron tích chập 1 giai đoạn YOLO11n"],
        ["Độ tin cậy đầu ra điển hình", "97,8% – 99,9% (Softmax trên ROI)", "74,0% – 92,0% (Sigmoid toàn ảnh)"],
        ["Tốc độ xử lý trung bình", "~120 – 250 ms/ảnh (chủ yếu do ECC CPU)", "~7,0 ms/ảnh trên GPU (~55 ms trên CPU)"],
        ["Khả năng phát hiện lỗi lạ", "Rất tốt (mọi sai khác so với mạch gốc)", "Phụ thuộc vào 6 lớp đã được huấn luyện"],
        ["Kịch bản ứng dụng tối ưu", "Dây chuyền sản xuất hàng loạt 1 mẫu cố định", "Kiểm tra đa mẫu mạch, không có ảnh chuẩn"],
    ]
    add_styled_table(
        doc,
        ["Tiêu chí so sánh", "Chế độ Hybrid (OpenCV + YOLO11n-cls)", "Chế độ Direct YOLO (YOLO11n-detect)"],
        mode_rows,
        [4.2, 5.9, 5.9],
        "Bảng 4.4: Tổng hợp so sánh đặc tính kỹ thuật giữa hai chế độ của hệ thống",
    )

    add_h2(doc, "4.5. Phân tích tinh chỉnh tham số và trường hợp biên")
    add_body(
        doc,
        "Trong quá trình kiểm thử nhánh Hybrid trên các mẫu màu công nghiệp, một phát hiện thực nghiệm quan trọng là với cấu hình mặc định ban đầu (open_kernel=5, min_area=80), hệ thống phát hiện hoàn hảo các lỗi diện tích lớn như missing_hole và spurious_copper nhưng bỏ sót lỗi chập mạch mảnh (short ở sample_03) do cầu đồng nối tắt chỉ dày vài pixel nên bị phép mở hình thái 5×5 xóa mất. Khi hạ kích thước kernel xuống 3×3 và giảm min_area xuống 30 kết hợp giữ chặt min_diff_thresh=40, chế độ Hybrid đã bắt trọn 100% lỗi trên bộ mẫu kiểm thử (bao gồm cầu chập mảnh sample_03 với độ tin cậy 99,68%) mà vẫn duy trì 0 lỗi giả trên toàn bộ bo mạch.",
    )
    add_body(
        doc,
        "Đối với chế độ Direct YOLO, phân tích lỗi cũng cho thấy việc kéo ngưỡng tin cậy quá cao (ví dụ conf = 0,90) sẽ làm bỏ sót nhiều lỗi hợp lệ có điểm Sigmoid nằm trong vùng 0,75–0,88. Do đó, hệ thống đặt ngưỡng mặc định khuyến nghị là conf = 0,25 (hoặc 0,30–0,50 khi cần siết chặt tỷ lệ báo giả) nhằm đạt điểm cân bằng F1 tối ưu.",
    )


def build_chapter_5(doc: Document) -> None:
    add_chapter_heading(doc, "CHƯƠNG 5: KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN", page_break=True)

    add_h2(doc, "5.1. Các kết quả đạt được")
    add_body(
        doc,
        "Qua quá trình nghiên cứu lý thuyết, xây dựng thuật toán, huấn luyện mô hình và kiểm thử thực tế, đồ án đã hoàn thành toàn bộ các mục tiêu đề ra ban đầu với các kết quả nổi bật sau:",
    )
    add_bullet(
        doc,
        "Kiến trúc song song linh hoạt và hiệu quả: ",
        "Tích hợp thành công cả hai hướng tiếp cận kinh điển và hiện đại (Hybrid OpenCV+SSIM+YOLO11n-cls và Direct YOLO11n-detect) trong một nền tảng thống nhất, giải quyết tốt cả hai bài toán có và không có ảnh bo mạch chuẩn.",
    )
    add_bullet(
        doc,
        "Cải tiến rõ rệt độ ổn định của nhánh xử lý ảnh cổ điển: ",
        "Kết hợp căn chỉnh sub-pixel ECC Affine, mặt nạ valid_mask, chuẩn hóa độ sáng, phép giao SSIM ∩ AbsDiff và chặn dưới ngưỡng Otsu giúp loại bỏ nhiễu viền đen, nhiễu ánh sáng và đạt 0 lỗi giả trên ảnh mạch đạt chuẩn.",
    )
    add_bullet(
        doc,
        "Hiệu năng Học sâu vượt trội trên tập dữ liệu lớn: ",
        "Mô hình YOLO11n-detect chốt cuối đạt Precision 97,84%, Recall 96,30%, F1 97,06% và mAP50 96,67% trên tập Test độc lập 1.068 ảnh (1.662 lỗi) với tốc độ suy luận 7,01 ms/ảnh trên RTX 3050; bộ phân loại ROI YOLO11n-cls đạt 92,0% Top-1 Accuracy trên 7 lớp.",
    )
    add_bullet(
        doc,
        "Sản phẩm phần mềm hoàn chỉnh, sẵn sàng trình diễn: ",
        "Cung cấp đầy đủ giao diện Web Demo trực quan, chế độ Batch CLI xuất báo cáo CSV/JSON, notebook phân tích quy trình, bộ 7 hình vẽ chất lượng cao và bộ 8 unit tests vượt qua 100%.",
    )

    add_h2(doc, "5.2. Hạn chế tồn tại")
    add_bullet(
        doc,
        "Ảnh hưởng của biến dạng ánh sáng cục bộ mạnh ở chế độ Hybrid: ",
        "Phép chuẩn hóa sáng hiện tại áp dụng trên toàn bộ vùng ảnh hợp lệ; nếu bo mạch bị lóa đèn cục bộ tại một góc nhỏ, bản đồ sai khác vẫn có thể sinh ra ứng viên ROI dư thừa (dù phần lớn đã được lớp normal của YOLO11n-cls lọc bỏ).",
    )
    add_bullet(
        doc,
        "Chỉ số mAP50-95 (51,61%) ở mức khá so với mAP50 (96,67%): ",
        "Điều này cho thấy mô hình định vị đúng hầu hết các lỗi (IoU ≥ 0,50) nhưng độ khớp sát mép khung bao ở ngưỡng khắt khe (IoU 0,75–0,95) đối với các lỗi siêu nhỏ như spur và mouse_bite vẫn còn dư địa cải thiện.",
    )
    add_bullet(
        doc,
        "Phạm vi ảnh kiểm tra: ",
        "Hệ thống hiện mới kiểm thử trên ảnh bo mạch trần 2D cố định, chưa kết nối trực tiếp luồng camera công nghiệp thời gian thực và chưa mở rộng sang kiểm tra bo mạch đã gắn linh kiện (PCBA).",
    )

    add_h2(doc, "5.3. Hướng phát triển trong tương lai")
    add_bullet(
        doc,
        "Nâng cao độ chính xác định vị lỗi siêu nhỏ: ",
        "Áp dụng kỹ thuật suy luận cắt lát có chồng lấn (SAHI — Slicing Aided Hyper Inference) hoặc huấn luyện ở độ phân giải cao hơn (640×640 / 1024×1024) kết hợp phân đoạn ngữ nghĩa (YOLO11-seg) để bám sát đường viền lỗi.",
    )
    add_bullet(
        doc,
        "Tối ưu hóa triển khai biên (Edge Deployment): ",
        "Xuất mô hình sang định dạng ONNX Runtime / TensorRT FP16 để chạy thời gian thực trên thiết bị nhúng công nghiệp (NVIDIA Jetson) gắn trực tiếp trên băng chuyền AOI.",
    )
    add_bullet(
        doc,
        "Mở rộng bài toán PCBA và học liên tục: ",
        "Bổ sung các lớp lỗi lắp ráp linh kiện (lệch chân IC, thiếu linh kiện, cầu chì hàn) và tích hợp cơ chế lưu mẫu khó từ giao diện Web Demo để tái huấn luyện định kỳ (Active Learning).",
    )

    add_chapter_heading(doc, "TÀI LIỆU THAM KHẢO", page_break=False)
    refs = [
        "[1] Z. Wang, A. C. Bovik, H. R. Sheikh, and E. P. Simoncelli, \"Image quality assessment: From error visibility to structural similarity,\" IEEE Transactions on Image Processing, vol. 13, no. 4, pp. 600–612, Apr. 2004.",
        "[2] E. Rublee, V. Rabaud, K. Konolige, and G. Bradski, \"ORB: An efficient alternative to SIFT or SURF,\" in Proc. IEEE International Conference on Computer Vision (ICCV), 2011, pp. 2564–2571.",
        "[3] G. D. Evangelidis and E. Z. Psarakis, \"Parametric image alignment using enhanced correlation coefficient maximization,\" IEEE Transactions on Pattern Analysis and Machine Intelligence, vol. 30, no. 10, pp. 1858–1865, Oct. 2008.",
        "[4] G. Jocher, J. Qiu, and A. Chaurasia, \"Ultralytics YOLO11,\" Ultralytics Documentation & Open-Source Repository, 2024. [Online]. Available: https://docs.ultralytics.com/models/yolo11/",
        "[5] W. Huang and P. Wei, \"A PCB dataset for defects detection and classification,\" Journal of Latex Class Files / Peking University Open Lab on Human Robot Interaction, arXiv:1901.08204, 2019.",
        "[6] Kaggle Dataset, \"Printed Circuit Board (PCB) Defects — YOLO Format (10,668 images, 6 classes),\" [Online]. Available: https://www.kaggle.com/",
        "[7] G. Bradski, \"The OpenCV Library,\" Dr. Dobb's Journal of Software Tools, 2000. [Online]. Available: https://opencv.org/",
        "[8] A. Paszke et al., \"PyTorch: An imperative style, high-performance deep learning library,\" in Advances in Neural Information Processing Systems (NeurIPS), vol. 32, 2019.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(0.8)
        p.paragraph_format.first_line_indent = Cm(-0.8)
        p.paragraph_format.line_spacing = 1.18
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(ref)
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)


def generate_report(output_path: Path = Path("BaoCao_DoAn_PCB_Defect_Detection.docx")) -> Path:
    doc = Document()
    _configure_document(doc)
    build_cover_page(doc)
    build_front_matter(doc)
    build_chapter_1(doc)
    build_chapter_2(doc)
    build_chapter_3(doc)
    build_chapter_4(doc)
    build_chapter_5(doc)
    doc.save(str(output_path))
    return output_path


if __name__ == "__main__":
    out = generate_report()
    print(f"Đã tạo thành công báo cáo Word: {out.resolve()}")
