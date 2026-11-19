#!/usr/bin/env python3
"""把项目报告 Markdown 转成可编辑的 Word（.docx）。

支持本项目用到的 Markdown 子集：标题、段落、无序/有序列表、表格、引用、
图片、分隔线、行内 **粗体** 与 `代码`。生成 A4 文档，正文宋体、标题黑体，
页脚带页码，图片居中。

用法：
    python scripts/md_to_docx.py 输入.md 输出.docx
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY_FONT = "宋体"
HEAD_FONT = "黑体"
CODE_FONT = "Consolas"
BODY_SIZE = 11
GRAY = RGBColor(0x59, 0x59, 0x59)
LIGHT_BLUE = "EAF1FB"


def set_run_font(run, name: str, size: float, bold: bool = False,
                 color: RGBColor | None = None):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if color is not None:
        run.font.color.rgb = color


def add_runs(paragraph, text: str, size: float = BODY_SIZE, bold: bool = False):
    """处理 **粗体** 与 `代码` 两种行内格式。"""
    pattern = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")
    pos = 0
    for match in pattern.finditer(text):
        if match.start() > pos:
            run = paragraph.add_run(text[pos:match.start()])
            set_run_font(run, BODY_FONT, size, bold)
        token = match.group(0)
        if token.startswith("**"):
            run = paragraph.add_run(token[2:-2])
            set_run_font(run, BODY_FONT, size, True)
        else:
            run = paragraph.add_run(token[1:-1])
            set_run_font(run, CODE_FONT, size - 1)
        pos = match.end()
    if pos < len(text):
        run = paragraph.add_run(text[pos:])
        set_run_font(run, BODY_FONT, size, bold)


def shade_cell(cell, color: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tc_pr.append(shd)


def set_cell_text(cell, text: str, bold: bool = False, size: float = 10):
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_before = Pt(1)
    paragraph.paragraph_format.space_after = Pt(1)
    add_runs(paragraph, text, size=size, bold=bold)


def add_page_number(paragraph):
    run = paragraph.add_run()
    fld_char_begin = OxmlElement("w:fldChar")
    fld_char_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_char_end = OxmlElement("w:fldChar")
    fld_char_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char_begin)
    run._r.append(instr)
    run._r.append(fld_char_end)
    set_run_font(run, BODY_FONT, 9)


def add_horizontal_rule(paragraph):
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "BFBFBF")
    borders.append(bottom)
    p_pr.append(borders)


def configure_document(doc: Document):
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.4)
    section.bottom_margin = Cm(2.4)
    section.left_margin = Cm(2.8)
    section.right_margin = Cm(2.6)

    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(BODY_SIZE)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    normal.paragraph_format.space_after = Pt(4)

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = header.add_run("CodeMentor（码上学）项目报告")
    set_run_font(run, BODY_FONT, 9, color=GRAY)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer)


def add_heading(doc: Document, text: str, level: int):
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(14 if level == 2 else 10)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.keep_with_next = True
    size = {1: 20, 2: 15, 3: 12.5}.get(level, 12)
    run = paragraph.add_run(text)
    set_run_font(run, HEAD_FONT, size, bold=True)


def add_paragraph(doc: Document, text: str, kind: str = "body"):
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.first_line_indent = Cm(0.74) if kind == "body" else Cm(0)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if kind == "bullet":
        paragraph.paragraph_format.left_indent = Cm(0.74)
        paragraph.paragraph_format.first_line_indent = Cm(-0.37)
        add_runs(paragraph, "• " + text)
    elif kind == "number":
        paragraph.paragraph_format.left_indent = Cm(0.74)
        paragraph.paragraph_format.first_line_indent = Cm(-0.37)
        add_runs(paragraph, text)
    elif kind == "quote":
        paragraph.paragraph_format.left_indent = Cm(0.74)
        paragraph.paragraph_format.right_indent = Cm(0.4)
        for run in paragraph.runs:
            run.font.color.rgb = GRAY
        add_runs(paragraph, text, size=BODY_SIZE - 0.5)
        for run in paragraph.runs:
            run.font.color.rgb = GRAY
    else:
        add_runs(paragraph, text)
    return paragraph


def add_table(doc: Document, rows: list):
    if not rows:
        return
    header, body = rows[0], rows[1:]
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    for index, text in enumerate(header):
        cell = table.rows[0].cells[index]
        set_cell_text(cell, text, bold=True)
        shade_cell(cell, LIGHT_BLUE)
    for row in body:
        cells = table.add_row().cells
        for index, text in enumerate(row[:len(cells)]):
            set_cell_text(cells[index], text)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def parse_table(lines: list, start: int) -> tuple[list, int]:
    rows = []
    index = start
    while index < len(lines) and lines[index].strip().startswith("|"):
        raw = lines[index].strip().strip("|")
        cells = [cell.strip() for cell in raw.split("|")]
        if not all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells if cell):
            rows.append(cells)
        index += 1
    return rows, index


def convert(md_path: Path, out_path: Path):
    lines = md_path.read_text(encoding="utf-8").splitlines()
    doc = Document()
    configure_document(doc)

    base = md_path.parent
    in_header = True
    paragraph_buffer = []

    def flush():
        nonlocal paragraph_buffer
        if not paragraph_buffer:
            return
        text = "".join(paragraph_buffer).strip()
        if text:
            add_paragraph(doc, text)
        paragraph_buffer = []

    index = 0
    while index < len(lines):
        line = lines[index].rstrip()
        stripped = line.strip()

        if not stripped:
            flush()
            index += 1
            continue

        if stripped.startswith("# "):
            flush()
            in_header = True
            paragraph = doc.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(60)
            paragraph.paragraph_format.space_after = Pt(10)
            run = paragraph.add_run(stripped[2:])
            set_run_font(run, HEAD_FONT, 22, bold=True)
            index += 1
            continue

        if stripped.startswith("## "):
            flush()
            in_header = False
            add_heading(doc, stripped[3:], 2)
            index += 1
            continue

        if stripped.startswith("### "):
            flush()
            in_header = False
            add_heading(doc, stripped[4:], 3)
            index += 1
            continue

        if stripped == "---":
            flush()
            if in_header:
                doc.add_page_break()
            else:
                rule = doc.add_paragraph()
                add_horizontal_rule(rule)
            index += 1
            continue

        if stripped.startswith("!["):
            flush()
            match = re.match(r"!\[(.*?)\]\((.*?)\)", stripped)
            if match:
                image_path = (base / match.group(2)).resolve()
                if image_path.exists():
                    paragraph = doc.add_paragraph()
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    run = paragraph.add_run()
                    run.add_picture(str(image_path), width=Cm(16))
                else:
                    add_paragraph(doc, f"[缺图：{match.group(2)}]")
            index += 1
            continue

        if stripped.startswith("|"):
            flush()
            rows, index = parse_table(lines, index)
            add_table(doc, rows)
            continue

        match = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if match:
            flush()
            add_paragraph(doc, f"{match.group(1)}. {match.group(2)}", kind="number")
            index += 1
            continue

        if stripped.startswith("- "):
            flush()
            add_paragraph(doc, stripped[2:], kind="bullet")
            index += 1
            continue

        if stripped.startswith(">"):
            flush()
            add_paragraph(doc, stripped.lstrip("> ").strip(), kind="quote")
            index += 1
            continue

        if in_header and stripped.startswith("**") and "**：" in stripped:
            # 标题页的「**参赛赛事**：…」这类元信息，居中、小一号
            flush()
            paragraph = doc.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(2)
            add_runs(paragraph, stripped, size=11.5)
            index += 1
            continue

        paragraph_buffer.append(stripped)
        index += 1

    flush()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    print(f"已生成 {out_path}")


def main():
    if len(sys.argv) != 3:
        raise SystemExit("用法：python scripts/md_to_docx.py 输入.md 输出.docx")
    convert(Path(sys.argv[1]), Path(sys.argv[2]))


if __name__ == "__main__":
    main()
