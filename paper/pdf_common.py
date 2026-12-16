"""生成论文导读 PDF（中文版 / 英文版）。
中文用 msyh，英文用 Times 风格；代码块 LTR 换行，表格三线样式。
"""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer,
                                Image, Table, TableStyle, KeepTogether, PageBreak)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "paper", "figs")
OUTDIR = os.path.dirname(ROOT)

pdfmetrics.registerFont(TTFont("msyh", r"C:\Windows\Fonts\msyh.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("msyhbd", r"C:\Windows\Fonts\msyhbd.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("times", r"C:\Windows\Fonts\times.ttf"))
pdfmetrics.registerFont(TTFont("timesbd", r"C:\Windows\Fonts\timesbd.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("times", normal="times", bold="timesbd", italic="times", boldItalic="timesbd")
registerFontFamily("msyh", normal="msyh", bold="msyhbd", italic="msyh", boldItalic="msyhbd")

ACCENT = colors.HexColor("#1f4e79")
GREY = colors.HexColor("#555555")


def styles(lang):
    cn = lang == "cn"
    body_font = "msyh" if cn else "times"
    return {
        "title": ParagraphStyle("title", fontName="msyhbd" if cn else "timesbd", fontSize=21,
                                leading=29, textColor=ACCENT, spaceAfter=6),
        "subtitle": ParagraphStyle("subtitle", fontName=body_font, fontSize=11, leading=18,
                                   textColor=GREY, spaceAfter=16),
        "h1": ParagraphStyle("h1", fontName="msyhbd" if cn else "timesbd", fontSize=14.5,
                             leading=21, textColor=ACCENT, spaceBefore=14, spaceAfter=7),
        "h2": ParagraphStyle("h2", fontName="msyhbd" if cn else "timesbd", fontSize=11.5,
                             leading=17, textColor=colors.HexColor("#222222"),
                             spaceBefore=9, spaceAfter=4),
        "p": ParagraphStyle("p", fontName=body_font, fontSize=10.2 if cn else 10.3,
                            leading=17.5 if cn else 16.0, alignment=TA_JUSTIFY,
                            firstLineIndent=20 if cn else 14, spaceAfter=7,
                            wordWrap="CJK" if cn else "LTR"),
        "p0": ParagraphStyle("p0", fontName=body_font, fontSize=10.2 if cn else 10.3,
                             leading=17.5 if cn else 16.0, alignment=TA_JUSTIFY,
                             spaceAfter=7, wordWrap="CJK" if cn else "LTR"),
        "bullet": ParagraphStyle("bullet", fontName=body_font, fontSize=10.2 if cn else 10.3,
                                 leading=17, leftIndent=16, bulletIndent=4, spaceAfter=4,
                                 alignment=TA_JUSTIFY, wordWrap="CJK" if cn else "LTR"),
        "cap": ParagraphStyle("cap", fontName=body_font, fontSize=8.6, leading=13,
                              textColor=GREY, alignment=TA_CENTER, spaceBefore=4, spaceAfter=12,
                              wordWrap="CJK" if cn else "LTR"),
        "tcap": ParagraphStyle("tcap", fontName=body_font, fontSize=8.8, leading=13,
                              textColor=colors.HexColor("#333333"), spaceBefore=2,
                              spaceAfter=8, wordWrap="CJK" if cn else "LTR"),
        "quote": ParagraphStyle("quote", fontName=body_font, fontSize=9.8, leading=16,
                                leftIndent=12, rightIndent=12, textColor=colors.HexColor("#1a1a1a"),
                                backColor=colors.HexColor("#f3f6fa"), borderPadding=(7, 7, 7, 7),
                                spaceBefore=6, spaceAfter=10, wordWrap="CJK" if cn else "LTR"),
    }


def build(lang, filename, header_text, title, subtitle, story_fn):
    S = styles(lang)

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("msyh" if lang == "cn" else "times", 8.2)
        canvas.setFillColor(GREY)
        canvas.drawString(2.2 * cm, A4[1] - 1.35 * cm, header_text)
        canvas.setStrokeColor(colors.HexColor("#c9d4e2"))
        canvas.setLineWidth(0.5)
        canvas.line(2.2 * cm, A4[1] - 1.55 * cm, A4[0] - 2.2 * cm, A4[1] - 1.55 * cm)
        canvas.drawCentredString(A4[0] / 2, 1.35 * cm, str(doc.page))
        canvas.restoreState()

    doc = BaseDocTemplate(filename, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                          topMargin=2.1 * cm, bottomMargin=2.0 * cm,
                          title=title, author="Xiaoquan Yi")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=on_page)])

    story = [Paragraph(title, S["title"]), Paragraph(subtitle, S["subtitle"])]
    story_fn(story, S)
    # 收尾：把"图片块 + 紧随其后的 cap 段落"合并成一个 KeepTogether，
    # 防止图片落在页底、题注被挤到下一页。
    merged, i = [], 0
    while i < len(story):
        item = story[i]
        if isinstance(item, KeepTogether) and i + 1 < len(story):
            nxt = story[i + 1]
            if isinstance(nxt, Paragraph) and getattr(nxt.style, "name", "") == "cap":
                merged.append(KeepTogether(list(item._content) + [nxt]))
                i += 2
                continue
        merged.append(item)
        i += 1
    doc.build(merged)
    print("saved", filename)


def img(path, width_cm):
    from PIL import Image as PILImage
    w, h = PILImage.open(path).size
    return Image(path, width=width_cm * cm, height=width_cm * cm * h / w)


def fig_block(path, width_cm, cap_text, S):
    """图与题注绑定，避免图片在页底、题注跑到下一页。"""
    return KeepTogether([img(path, width_cm), Paragraph(cap_text, S["cap"])])


def table(data, widths_cm, S, fs=8.6, header_rows=1):
    import re
    def font_for(txt):
        return "msyh" if re.search(r"[\u4e00-\u9fff]", str(txt)) else "times"
    data = [[Paragraph(str(c), ParagraphStyle("tc", fontName=font_for(c),
                                              fontSize=fs, leading=fs * 1.45,
                                              alignment=TA_CENTER)) for c in row] for row in data]
    t = Table(data, colWidths=[w * cm for w in widths_cm], hAlign="CENTER")
    t.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 1.0, colors.black),
        ("LINEBELOW", (0, header_rows - 1), (-1, header_rows - 1), 0.6, colors.black),
        ("LINEBELOW", (0, -1), (-1, -1), 1.0, colors.black),
        ("BACKGROUND", (0, 0), (-1, header_rows - 1), colors.HexColor("#eef2f7")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t
