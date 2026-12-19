"""Build the separate files Editorial Manager requires for a Neurocomputing
submission (single anonymized / single-blind; an anonymous manuscript file is
optional and is not required by NEUCOM).

  TitlePage_Neurocomputing.docx
  Highlights_Neurocomputing.docx
  CoverLetter_Neurocomputing.docx
  DeclarationOfInterest_Neurocomputing.docx
  Acknowledgments_Neurocomputing.docx

Run:  .\\.venv-gpu\\Scripts\\python.exe -m paper.build_submission_files
"""
import os
import sys
from datetime import date

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("SUB_OUT", os.path.join(os.path.dirname(ROOT), ""))
SRC = os.path.join(os.path.dirname(ROOT), "Manuscript_Neurocomputing_D1D3.docx")

try:
    import cv_numbers as CV
except ImportError:  # 以 -m paper.build_submission_files 方式运行时
    from paper import cv_numbers as CV

TITLE = ("Confusion-aware prototype regularization for hot-rolled strip steel "
         "surface defect detection: an inference-free training objective with a "
         "frequency-stream ablation")
AUTHORS = ["Xiaoquan Yi", "Xianghong Deng", "Sichao Zhang"]
AFFIL = "Hunan Mechanical & Electrical Polytechnic, Changsha 410151, Hunan, China"
EMAILS = ("E-mail addresses: 1944861045@qq.com (X. Yi), 403106424@qq.com (X. Deng), "
          "84788536@qq.com (S. Zhang)")
HIGHLIGHTS = [
    "Fixed low-pass split routes texture-carrying residuals away from semantics.",
    "A gate diagnostic explains why the frequency branch adds nothing.",
    "HSIC makes the texture and semantic streams independent by design.",
    "Prototype margins, not the frequency branch, deliver the measured gain.",
    f"Five folds: +{CV.delta_pts('d3')} mAP50 points (p = {CV.p_val('d3')}); GC10 transfer is null.",
]
FUNDING = ("This work was supported in part by the Hunan Provincial Natural Science "
           "Foundation of China (Grant No. 2026JJ80015) and in part by the Scientific "
           "Research Project funded by the Education Department of Hunan Province "
           "(Project No. 25B1021).")
THANKS = ("The authors thank the developers of the Ultralytics framework for the "
          "baseline implementation used in this study.")
CREDIT = ("Xiaoquan Yi: conceptualisation, methodology, software, validation, formal "
          "analysis, investigation, writing - original draft, writing - review and "
          "editing, supervision. Xianghong Deng: data curation, investigation, "
          "validation. Sichao Zhang: formal analysis, visualisation, writing - review "
          "and editing.")
DOI = ("The authors declare that they have no known competing financial interests or "
       "personal relationships that could have appeared to influence the work reported "
       "in this paper.")


def _setup(doc):
    st = doc.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(11)
    st.paragraph_format.line_spacing = 1.5
    st.paragraph_format.space_after = Pt(6)
    for s in doc.sections:
        s.top_margin = s.bottom_margin = __import__("docx").shared.Cm(2.5)
        s.left_margin = s.right_margin = __import__("docx").shared.Cm(2.5)


def _para(doc, text="", size=11, bold=False, italic=False, align="left",
          space_after=6, style=None):
    p = doc.add_paragraph(style=style)
    p.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT,
                   "center": WD_ALIGN_PARAGRAPH.CENTER}[align]
    p.paragraph_format.space_after = Pt(space_after)
    if text:
        r = p.add_run(text)
        r.bold, r.italic = bold, italic
        r.font.size = Pt(size)
        r.font.name = "Times New Roman"
    return p


def build_title_page(path):
    doc = Document()
    _setup(doc)
    _para(doc, "Title Page", size=12, bold=True, align="center", space_after=14)
    _para(doc, TITLE, size=15, bold=True, align="center", space_after=16)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(4)
    for i, name in enumerate(AUTHORS):
        r = p.add_run(name)
        r.font.size = Pt(11.5)
        r.font.name = "Times New Roman"
        r = p.add_run(" a")
        r.font.size = Pt(9)
        r.font.name = "Times New Roman"
        r.font.superscript = True
        if i == 0:
            r = p.add_run("*")
            r.font.size = Pt(9)
            r.font.name = "Times New Roman"
            r.font.superscript = True
        if i < len(AUTHORS) - 1:
            r = p.add_run(", ")
            r.font.size = Pt(11.5)
            r.font.name = "Times New Roman"

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    r = p.add_run("a")
    r.font.size = Pt(7.5)
    r.font.name = "Times New Roman"
    r.font.superscript = True
    r = p.add_run(" " + AFFIL)
    r.font.size = Pt(9.5)
    r.font.name = "Times New Roman"
    r.italic = True

    _para(doc, EMAILS, size=9.5, italic=True, align="center", space_after=4)
    _para(doc, "* Corresponding author: Xiaoquan Yi, 1944861045@qq.com, "
               "Hunan Mechanical & Electrical Polytechnic, Changsha 410151, China.",
          size=9.5, align="center", space_after=18)

    _para(doc, "Author contributions (CRediT)", size=11, bold=True)
    _para(doc, CREDIT, size=10.5)

    _para(doc, "Funding", size=11, bold=True)
    _para(doc, FUNDING, size=10.5)

    _para(doc, "Declaration of competing interest", size=11, bold=True)
    _para(doc, DOI, size=10.5)

    doc.save(path)
    return path


def build_highlights(path):
    doc = Document()
    _setup(doc)
    _para(doc, "Highlights", size=13, bold=True, space_after=12)
    _para(doc, "Manuscript title: " + TITLE, size=10.5, italic=True, space_after=12)
    for h in HIGHLIGHTS:
        _para(doc, h, size=11, style="List Bullet", space_after=4)
    doc.save(path)
    return path


def build_cover_letter(path):
    doc = Document()
    _setup(doc)
    _today = date.today()
    _para(doc, f"{_today.day} {_today.strftime('%B %Y')}", size=11, space_after=14)
    _para(doc, "To the Editors of Neurocomputing,", size=11, space_after=12)
    _para(doc, "Dear Editors,", size=11, space_after=12)
    _para(doc, "We are pleased to submit our manuscript entitled \u201c" + TITLE +
          "\u201d for consideration as a Research Paper in Neurocomputing.",
          size=11, space_after=10)
    _para(doc, "Hot-rolled strip steel defects are separated mainly by texture rather than "
          "by shape: crazing is a dense fine crackle, rolled-in scale a broad oxide patch, "
          "and after detrending their radial spectra reach a cosine similarity of 0.95. "
          "Shape-dominated detectors therefore keep confusing exactly the classes that "
          "matter most for inspection. The manuscript addresses this with a frozen "
          "low-pass split that routes texture-carrying residuals away from the semantic "
          "stream, Hilbert-Schmidt independence enforcement between the two streams, and "
          "confusion-aware prototype margins.", size=11, space_after=10)
    _para(doc, "Beyond the detector, the paper contributes a diagnostic account of what "
          "the additional branch does and does not do: we measure the per-scale gate "
          "output, show that it stays at its initial value in every trained run, quantify "
          "the resulting injection at below 2% of the high-frequency amplitude, and use "
          "that measurement to explain why the frequency branch alone is a null result "
          "while the prototype term carries the measured gain. Reporting this negative "
          "component explicitly, together with a cross-dataset transfer test on GC10-DET "
          "that does not reproduce the gain, is, in our view, what makes the positive "
          "result trustworthy and reproducible.", size=11, space_after=10)
    _para(doc, "All results come from a paired five-fold protocol (four configurations, "
          "twenty training runs, 360 test images per fold) with paired t-tests and "
          "bootstrap confidence intervals reported alongside every comparison. "
          "Code and configurations are publicly available at "
          "https://github.com/XiaoquanYi/confusion-aware-prototype-det, and the trained "
          "weights are archived in Figshare under DOI 10.6084/m9.figshare.35436598.",
          size=11, space_after=10)
    _para(doc, "We confirm that this manuscript is original, has not been published "
          "previously, and is not under consideration by any other journal. All authors "
          "have read and approved the submitted version and declare no competing "
          "interests.",
          size=11, space_after=10)
    _para(doc, "Thank you for your consideration.", size=11, space_after=16)
    _para(doc, "Sincerely,", size=11, space_after=4)
    _para(doc, "Xiaoquan Yi (corresponding author), on behalf of all authors", size=11,
          space_after=2)
    _para(doc, AFFIL, size=10.5, space_after=2)
    _para(doc, "1944861045@qq.com", size=10.5)
    doc.save(path)
    return path


def build_declaration(path):
    doc = Document()
    _setup(doc)
    _para(doc, "Declaration of Interest Statement", size=13, bold=True, space_after=14)
    _para(doc, "Manuscript title: " + TITLE, size=10.5, italic=True, space_after=14)
    _para(doc, DOI, size=11, space_after=12)
    _para(doc, "The authors report no other financial or non-financial interests that "
          "could be perceived as influencing the work described in this manuscript.",
          size=11, space_after=12)
    _para(doc, "This work was supported in part by the Hunan Provincial Natural Science "
          "Foundation of China (Grant No. 2026JJ80015) and in part by the Scientific "
          "Research Project funded by the Education Department of Hunan Province "
          "(Project No. 25B1021). The funders had no role in study design, data "
          "collection, analysis, interpretation, or the decision to submit.",
          size=11)
    doc.save(path)
    return path


def build_acknowledgments(path):
    doc = Document()
    _setup(doc)
    _para(doc, "Acknowledgements", size=13, bold=True, space_after=14)
    _para(doc, THANKS, size=11, space_after=12)
    _para(doc, "Funding", size=11, bold=True, space_after=6)
    _para(doc, FUNDING, size=11)
    doc.save(path)
    return path


KILL_EXACT = [
    "CRediT authorship contribution statement",
    "Funding",
    "Acknowledgements",
]
KILL_CONTAINS = [
    "Xiaoquan Yi", "Xianghong Deng", "Sichao Zhang", "@qq.com",
    "Corresponding author", "Hunan Mechanical & Electrical Polytechnic",
    "conceptualisation, methodology, software",
    "Hunan Provincial Natural Science Foundation",
    "Ultralytics framework for the baseline",
]


def _drop(p):
    el = p._element
    el.getparent().remove(el)


def build_anonymous(src, path):
    doc = Document(src)
    paras = list(doc.paragraphs)
    drop_next_body = False
    for p in paras:
        txt = p.text.strip()
        if txt in KILL_EXACT:
            _drop(p)
            drop_next_body = True
            continue
        if drop_next_body:
            if txt == "":
                continue
            _drop(p)
            drop_next_body = False
            continue
        if any(k in txt for k in KILL_CONTAINS):
            _drop(p)
    doc.save(path)
    return path


def main():
    os.makedirs(OUT, exist_ok=True)
    made = []
    made.append(build_title_page(os.path.join(OUT, "TitlePage_Neurocomputing.docx")))
    made.append(build_highlights(os.path.join(OUT, "Highlights_Neurocomputing.docx")))
    made.append(build_cover_letter(os.path.join(OUT, "CoverLetter_Neurocomputing.docx")))
    made.append(build_declaration(os.path.join(OUT, "DeclarationOfInterest_Neurocomputing.docx")))
    made.append(build_acknowledgments(os.path.join(OUT, "Acknowledgments_Neurocomputing.docx")))
    # NEUCOM 为单盲(single anonymized)，匿名稿非必需；如编辑要求再放开下面这段。
    # if os.path.exists(SRC):
    #     made.append(build_anonymous(
    #         SRC, os.path.join(OUT, "Manuscript_anonymous_Neurocomputing.docx")))
    if os.path.exists(SRC):
        print("NOTE: source manuscript present:", SRC,
              "anonymous copy skipped (single-blind).")
    else:
        print("WARNING: source manuscript not found, skipped anonymous build:", SRC)
    for f in made:
        print("OK", f, os.path.getsize(f))


if __name__ == "__main__":
    sys.exit(main())
