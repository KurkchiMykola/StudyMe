from __future__ import annotations

import re
import sys
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Cm, Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "StudyMe_Project_Report.md"
OUTPUT = ROOT / "StudyMe_Project_Report.docx"
FONT = "Times New Roman"
NAVY = "17345C"
PALE = "EAF0F8"
MUTED = "65748A"


def set_cell_shading(cell, color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), color)
    tc_pr.append(shd)


def set_cell_margins(cell, top=90, start=95, bottom=90, end=95) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for m, v in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def add_page_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "2"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, separate, placeholder, end):
        run._r.append(node)


def add_toc_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-2" \\h \\z \\u '
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    preview = OxmlElement("w:t")
    preview.text = "Зміст автоматично формується Word після оновлення поля."
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, separate, preview, end):
        run._r.append(node)


def add_figure_list_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\f F \\h \\z '
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    preview = OxmlElement("w:t")
    preview.text = "Перелік рисунків автоматично формується Word після оновлення поля."
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, separate, preview, end):
        run._r.append(node)


def add_tc_entry(paragraph, caption: str) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f' TC "{caption}" \\f F \\l 1 '
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    preview = OxmlElement("w:t")
    preview.text = " "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instr, separate, preview, end):
        run._r.append(node)


def latex_plain(text: str) -> str:
    text = text.replace("\\[", "").replace("\\]", "")
    text = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1/\2", text)
    text = text.replace("\\alpha", "α").replace("\\beta", "β")
    text = text.replace("\\qquad", "    ").replace("\\quad", "  ")
    text = text.replace("\\in", "∈").replace("\\{", "{").replace("\\}", "}")
    text = text.replace("\\sum", "Σ").replace("\\max", "max").replace("\\lfloor", "⌊").replace("\\rfloor", "⌋")
    text = text.replace("\\frac", "")
    text = text.replace("\\begin{cases}", "").replace("\\end{cases}", "")
    text = text.replace("\\text{", "").replace("}", "")
    text = text.replace("\\,", " ").replace("\\", "")
    text = text.replace("\\le", "≤").replace("\\ge", "≥")
    return text


def add_hyperlink(paragraph, text: str, url: str) -> None:
    part = paragraph.part
    rel_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), rel_id)
    run = OxmlElement("w:r")
    props = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "3659A2")
    props.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    props.append(underline)
    run.append(props)
    node = OxmlElement("w:t")
    node.text = text
    run.append(node)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


INLINE_TOKEN = re.compile(r"(\*\*.+?\*\*|`.+?`|\[[^\]]+\]\(https?://[^)]+\))")


def add_inline(paragraph, text: str, base_size=14) -> None:
    position = 0
    for match in INLINE_TOKEN.finditer(text):
        if match.start() > position:
            run = paragraph.add_run(text[position:match.start()])
            run.font.name = FONT
            run.font.size = Pt(base_size)
        token = match.group(0)
        if token.startswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
            run.font.name = FONT
            run.font.size = Pt(base_size)
        elif token.startswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(max(9, base_size - 1))
        else:
            label, url = re.match(r"\[([^\]]+)\]\((https?://[^)]+)\)", token).groups()
            add_hyperlink(paragraph, label, url)
        position = match.end()
    if position < len(text):
        run = paragraph.add_run(text[position:])
        run.font.name = FONT
        run.font.size = Pt(base_size)


def set_paragraph_body(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True) -> None:
    p.alignment = align
    fmt = p.paragraph_format
    fmt.line_spacing = 1.5
    fmt.space_after = Pt(0)
    fmt.space_before = Pt(0)
    fmt.first_line_indent = Cm(1.25) if indent else Cm(0)
    fmt.widow_control = True


def markdown_cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def add_table(doc, rows: list[list[str]]) -> None:
    if not rows:
        return
    col_count = max(len(row) for row in rows)
    table = doc.add_table(rows=len(rows), cols=col_count)
    table.style = "Table Grid"
    table.autofit = True
    for ri, row in enumerate(rows):
        for ci in range(col_count):
            cell = table.cell(ri, ci)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_after = Pt(0)
            add_inline(p, row[ci] if ci < len(row) else "", base_size=10)
            for run in p.runs:
                run.font.name = FONT
                if ri == 0:
                    run.bold = True
                    run.font.color.rgb = RGBColor.from_string(NAVY)
            if ri == 0:
                set_cell_shading(cell, PALE)
            prevent_row_split(table.rows[ri])
    set_repeat_table_header(table.rows[0])
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = 0.6


def add_code_block(doc, code: str) -> None:
    for line in code.splitlines() or [""]:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.35)
        p.paragraph_format.right_indent = Cm(0.2)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(0)
        pPr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "F4F6F9")
        pPr.append(shd)
        run = p.add_run(line or " ")
        run.font.name = "Consolas"
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor.from_string("253044")


def build() -> None:
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin, sec.right_margin = Cm(3.0), Cm(1.5)
    sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
    sec.header_distance, sec.footer_distance = Cm(1.0), Cm(1.0)
    sec.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(14)
    normal.font.color.rgb = RGBColor(31, 41, 55)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(0)
    for name, size, color, before, after in (
        ("Title", 18, NAVY, 8, 8),
        ("Heading 1", 16, NAVY, 12, 8),
        ("Heading 2", 14, NAVY, 8, 4),
        ("Heading 3", 14, NAVY, 6, 3),
    ):
        st = doc.styles[name]
        st.font.name = FONT
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = RGBColor.from_string(color)
        st._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.first_line_indent = Cm(0)
        st.paragraph_format.line_spacing = 1.15

    header = sec.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    header.paragraph_format.first_line_indent = Cm(0)
    r = header.add_run("StudyMe  •  Проєктна робота")
    r.font.name = FONT; r.font.size = Pt(9); r.font.color.rgb = RGBColor.from_string(MUTED)
    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.paragraph_format.first_line_indent = Cm(0)
    rr = footer.add_run("— ")
    rr.font.name = FONT; rr.font.size = Pt(10)
    add_page_field(footer)
    rr = footer.add_run(" —")
    rr.font.name = FONT; rr.font.size = Pt(10)

    styles = doc.styles
    for style_name in ("List Bullet", "List Number"):
        st = styles[style_name]
        st.font.name = FONT
        st.font.size = Pt(14)
        st._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        st.paragraph_format.line_spacing = 1.35
        st.paragraph_format.space_after = Pt(1)

    current_align = WD_ALIGN_PARAGRAPH.CENTER
    cover = True
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("<div align=\"center\">"):
            current_align = WD_ALIGN_PARAGRAPH.CENTER; i += 1; continue
        if stripped.startswith("<div align=\"right\">"):
            current_align = WD_ALIGN_PARAGRAPH.RIGHT; i += 1; continue
        if stripped == "</div>":
            current_align = WD_ALIGN_PARAGRAPH.CENTER; i += 1; continue
        if stripped == "---":
            i += 1; continue
        if stripped.startswith("```"):
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i]); i += 1
            add_code_block(doc, "\n".join(code))
            i += 1
            continue
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            table_rows = [markdown_cells(stripped)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_rows.append(markdown_cells(lines[i])); i += 1
            add_table(doc, table_rows)
            continue
        if stripped.startswith("!["):
            match = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
            if match:
                alt, relpath = match.groups()
                image_path = (ROOT / relpath).resolve()
                if image_path.exists():
                    p = doc.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.first_line_indent = Cm(0)
                    p.paragraph_format.space_before = Pt(6)
                    p.paragraph_format.space_after = Pt(4)
                    p.add_run().add_picture(str(image_path), width=Inches(6.15))
                    p._p.get_or_add_pPr().append(OxmlElement("w:keepNext"))
                else:
                    p = doc.add_paragraph(f"[Ілюстрацію не знайдено: {alt}]")
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            i += 1
            continue
        if stripped == "\\[" or stripped.startswith("\\["):
            equation = []
            if stripped != "\\[":
                equation.append(stripped)
            i += 1
            while i < len(lines) and lines[i].strip() != "\\]":
                equation.append(lines[i].strip()); i += 1
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.25
            p.paragraph_format.space_before = Pt(5)
            p.paragraph_format.space_after = Pt(5)
            run = p.add_run(latex_plain(" ".join(equation)))
            run.font.name = FONT; run.font.size = Pt(12); run.italic = True
            i += 1
            continue
        heading = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if heading:
            level, text = len(heading.group(1)), heading.group(2).strip()
            if text.casefold() == "зміст":
                cover = False
                p = doc.add_paragraph(style="Title")
                p.paragraph_format.page_break_before = True
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                add_inline(p, text, base_size=16)
                toc = doc.add_paragraph()
                toc.paragraph_format.first_line_indent = Cm(0)
                toc.paragraph_format.line_spacing = 1.15
                add_toc_field(toc)
                figures_heading = doc.add_paragraph(style="Heading 2")
                figures_heading.paragraph_format.page_break_before = True
                add_inline(figures_heading, "Перелік рисунків", base_size=14)
                figures_toc = doc.add_paragraph()
                figures_toc.paragraph_format.first_line_indent = Cm(0)
                figures_toc.paragraph_format.line_spacing = 1.15
                add_figure_list_field(figures_toc)
                i += 1
                continue
            if cover:
                p = doc.add_paragraph()
                p.alignment = current_align
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.line_spacing = 1.2
                p.paragraph_format.space_after = Pt(4)
                add_inline(p, text, base_size=14)
                for run in p.runs:
                    run.bold = True
                    run.font.name = FONT
                    run.font.size = Pt(14)
                i += 1
                continue
            if level == 1:
                p = doc.add_paragraph(style="Heading 1")
                p.paragraph_format.page_break_before = True
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p = doc.add_paragraph(style=f"Heading {level}")
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            add_inline(p, text, base_size=16 if level == 1 else 14)
            if text.casefold() == "зміст":
                toc = doc.add_paragraph()
                toc.paragraph_format.first_line_indent = Cm(0)
                toc.paragraph_format.line_spacing = 1.15
                add_toc_field(toc)
            if level == 1:
                cover = False
            i += 1
            continue
        if stripped.startswith("<div") or stripped.startswith("</"):
            i += 1; continue
        if stripped.startswith("**Рисунок"):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(8)
            add_inline(p, stripped, base_size=11)
            for run in p.runs:
                run.font.name = FONT; run.font.size = Pt(11); run.bold = True
            add_tc_entry(p, stripped.replace("**", ""))
            i += 1
            continue
        if stripped.startswith("- ") or re.match(r"^\d+\.\s+", stripped):
            ordered = bool(re.match(r"^\d+\.\s+", stripped))
            text = re.sub(r"^(-|\d+\.)\s+", "", stripped)
            p = doc.add_paragraph(style="List Number" if ordered else "List Bullet")
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.3
            add_inline(p, text, base_size=14)
            i += 1
            continue

        p = doc.add_paragraph()
        is_front = cover
        is_caption = stripped.startswith("**Ключові слова:")
        if is_front:
            p.alignment = current_align
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.2
            p.paragraph_format.space_after = Pt(3)
        elif is_caption:
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.35
        else:
            set_paragraph_body(p)
        add_inline(p, stripped, base_size=14)
        i += 1

    # Ask Word to calculate the automatic table of contents when opened.
    settings = doc.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")

    doc.core_properties.title = "Розробка вебсистеми персонального планування навчального процесу на основі методів математичної оптимізації"
    doc.core_properties.subject = "Проєктна робота — StudyMe"
    doc.core_properties.author = "Куркчі Микола Федорович"
    doc.core_properties.keywords = "StudyMe; математична оптимізація; навчальне планування"
    doc.save(OUTPUT)

    # Structural self-checks: do not claim visual pagination without a renderer.
    check = Document(OUTPUT)
    xml_text = ""
    with ZipFile(OUTPUT) as zf:
        document_xml = zf.read("word/document.xml").decode("utf-8")
        settings_xml = zf.read("word/settings.xml").decode("utf-8")
        media = [n for n in zf.namelist() if n.startswith("word/media/")]
        xml_text = "".join(zf.read(n).decode("utf-8") for n in zf.namelist() if n.endswith(".xml"))
    assert len(media) == 9, f"Expected 9 embedded images, found {len(media)}"
    assert 'TOC \\o "1-2"' in xml_text
    assert 'TOC \\f F' in xml_text and xml_text.count(" TC ") == 9
    assert "PAGE" in xml_text and "updateFields" in xml_text
    assert abs(check.sections[0].page_width - Cm(21)) <= Cm(0.1)
    assert abs(check.sections[0].page_height - Cm(29.7)) <= Cm(0.1)
    assert check.styles["Normal"].font.size == Pt(14)
    print(f"DOCX created: {OUTPUT.name}; paragraphs={len(check.paragraphs)}, tables={len(check.tables)}, images={len(media)}")
    print(f"DOCX bytes: {OUTPUT.stat().st_size}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build()
