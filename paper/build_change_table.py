"""生成《语言润色对照表》：逐条列出本轮英文稿的句子级修改（old → new）。"""
import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "语言润色对照表.docx")

ROWS = [
    ("2.1 相关工作",
     "These methods share a common recipe — enlarge the receptive field, enrich multi-scale "
     "fusion, refine the regression loss — and a common evaluation protocol.",
     "These methods share a common recipe (a larger receptive field, richer multi-scale fusion, "
     "a refined regression loss) and a common evaluation protocol."),
    ("3.1 概述",
     "keeps the YOLOv8s topology — CSPDarknet backbone, PAN neck, decoupled anchor-free head — "
     "and changes only the input path",
     "keeps the YOLOv8s topology (CSPDarknet backbone, PAN neck, decoupled anchor-free head) and "
     "changes only the input path"),
    ("3.2 式(2)",
     "so no input information is discarded — it is only routed.",
     "so no input information is discarded; it is only routed."),
    ("3.2 HSIC 项",
     "the ε inside the root is not cosmetic — without it the derivative at HSIC = 0 is unbounded",
     "the ε inside the root is not cosmetic: without it the derivative at HSIC = 0 is unbounded"),
    ("3.3 原型对比项",
     "Its role is not to classify — the detection head already does that — but to keep the "
     "embedding geometry stable",
     "Its role is not to classify, which the detection head already does, but to keep the "
     "embedding geometry stable"),
    ("4.5 逐类结果",
     "stay within a point or two of their baseline value in every configuration — the expected "
     "invariance of a module",
     "stay within a point or two of their baseline value in every configuration, the expected "
     "invariance of a module"),
    ("4.5 工作点召回",
     "in every configuration — its long, fragmented boxes rarely reach IoU 0.5, so its AP is "
     "carried by low-confidence detections",
     "in every configuration, because its long, fragmented boxes rarely reach IoU 0.5 and its "
     "AP is carried by low-confidence detections"),
    ("4.6 失败模式一",
     "reproduce the baseline bit for bit — an outcome that looks like a clean ablation",
     "reproduce the baseline bit for bit, an outcome that looks like a clean ablation"),
    ("4.10 协议",
     "The protocol is the one of Section 4.1 — 200 epochs, cosine schedule to 1×10^-4, … the "
     "same seed — with two deviations that the data force:",
     "The protocol follows Section 4.1: 200 epochs, cosine schedule to 1×10⁻⁴, … and the same "
     "seed. Two deviations are forced by the data:"),
    ("4.10 稀有类",
     "its direction is dominated by whichever particular defect lands in that fold — exactly the "
     "regime in which",
     "its direction is dominated by whichever particular defect lands in that fold, exactly the "
     "regime in which"),
    ("4.10 适用边界",
     "a few hundred boxes — every NEU-DET class has between 432 and 1011 — and below that",
     "a few hundred boxes (every NEU-DET class has between 432 and 1011), and below that"),
    ("5 局限",
     "balanced at 300 images each — a regime that is favourable to a class-prototype term",
     "balanced at 300 images each, a regime favourable to a class-prototype term"),
    ("5 局限",
     "the per-class movement — six points on rolled-in scale — is where the evidence is "
     "concentrated",
     "the per-class movement (six points on rolled-in scale) is where the evidence is "
     "concentrated"),
    ("5 局限",
     "the frequency branch does not pay off on its own and the reason — that the prototype "
     "margin already absorbs the separability it would provide — is an interpretation",
     "the frequency branch does not pay off on its own. The reason we give for that (the "
     "prototype margin already absorbs the separability it would provide) is an interpretation"),
    ("6 结论（60 词长句拆为三句）",
     "What remains is a mechanism that works where the physics says it should, a per-class "
     "account of what it does and does not move, a protocol (…) that is strong enough to expose "
     "a null effect instead of hiding it, and a reproducible recipe that avoids two numerical "
     "traps which silently invalidate dual-stream ablations.",
     "What the paper leaves behind, then, is a mechanism that fires where the defect physics "
     "predicts it should, and a per-class account of what it moves and what it leaves alone. "
     "The protocol behind that account (…) is strong enough to expose a null effect instead of "
     "hiding it, and the recipe is reproducible down to the two numerical traps that silently "
     "invalidate dual-stream ablations."),
    ("4.8、4.10 排版",
     "1×10^-4（两处，caret 为纯文本）",
     "1×10⁻⁴（真上标字符，与 Table 2 的 5×10⁻⁴ 一致）"),
]

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
for attr in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
    setattr(sec, attr, Cm(2.5))

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.first_line_indent = Cm(0.74)
normal.paragraph_format.space_before = Pt(0)
normal.paragraph_format.space_after = Pt(0)


def set_title(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_after = Pt(18)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(18)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0, 0, 0)
    r.element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    return p


def body(text, indent=True):
    p = doc.add_paragraph(text)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if not indent:
        p.paragraph_format.first_line_indent = Cm(0)
    for r in p.runs:
        r.font.name = "Times New Roman"
        r.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
        r.font.size = Pt(12)
    return p


def caption(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(10.5)
    r.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


def cell_borders(cell, top=None, bottom=None):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge, size in (("top", top), ("bottom", bottom)):
        if size is None:
            continue
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(size))
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tcPr.append(borders)


set_title("英文稿语言润色对照表")
body("说明：本轮只做句子级修整，共 16 条。改动集中在三处——把破折号插入语改为括号或从句（正文破折号由 22 处降至 3 处）、"
     "两处纯文本指数改为真上标、结论一处 60 词长句拆开。章节结构、全部数字、术语、公式与图表编号一律未动。"
     "英文稿 docx 与 PDF 已按本表重新生成；中文译稿本轮未逐句跟改，需要对齐时可再同步。")
caption("表 1  逐条修改对照")

table = doc.add_table(rows=1, cols=4)
table.alignment = WD_TABLE_ALIGNMENT.CENTER
table.autofit = False
widths = [Cm(1.2), Cm(2.9), Cm(6.0), Cm(6.0)]
headers = ["序号", "位置", "原句", "改后"]
hdr = table.rows[0]
trPr = hdr._tr.get_or_add_trPr()
trPr.append(OxmlElement("w:tblHeader"))
trPr.append(OxmlElement("w:cantSplit"))
for i, text in enumerate(headers):
    c = hdr.cells[i]
    c.width = widths[i]
    c.vertical_alignment = 1
    p = c.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(10.5)
    r.font.bold = True
    r.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    cell_borders(c, top=8, bottom=4)

for idx, (pos, old, new) in enumerate(ROWS, start=1):
    row = table.add_row()
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    for i, text in enumerate([str(idx), pos, old, new]):
        c = row.cells[i]
        c.width = widths[i]
        c.vertical_alignment = 1
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i < 2 else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
        if idx == len(ROWS):
            cell_borders(c, bottom=8)

doc.save(OUT)
print("saved", OUT, os.path.getsize(OUT))
