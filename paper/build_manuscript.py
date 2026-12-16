"""生成 Neurocomputing 投稿用 Word 稿件（英文，Elsevier 结构，单盲 single anonymized）。"""
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement, parse_xml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "paper", "figs")
OUT = os.environ.get("MS_OUT") or os.path.join(os.path.dirname(ROOT),
                                              "Manuscript_Neurocomputing_D1D3.docx")

# 所有实验数字的唯一来源（5 折交叉验证汇总，见 paper/cv_numbers.py）
try:
    import cv_numbers as CV
except ImportError:  # 以 -m paper.build_manuscript 方式运行时
    from paper import cv_numbers as CV

try:
    import omml  # 公式构造器（同目录）
except ImportError:
    from paper import omml

doc = Document()

# ---------------- 页面与基础样式 ----------------
sec = doc.sections[0]
sec.page_height = Cm(29.7); sec.page_width = Cm(21.0)
for attr in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
    setattr(sec, attr, Cm(2.5))

style = doc.styles["Normal"]
style.font.name = "Times New Roman"
style.font.size = Pt(12)
style.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
pf = style.paragraph_format
pf.line_spacing = 1.5
pf.space_before = Pt(0)
pf.space_after = Pt(6)
pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


# ---------------- 页脚页码 ----------------
def add_page_number(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    run._r.append(fld)


add_page_number(sec)


# ---------------- 辅助函数 ----------------
def para(text="", size=12, bold=False, italic=False, align="just", first_line=True,
         space_before=0, space_after=6, style_name=None):
    p = doc.add_paragraph(style=style_name)
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.name = "Times New Roman"
    p.alignment = {"just": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
                   "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.5
    if first_line and align == "just" and len(text) > 0:
        pf.first_line_indent = Pt(size * 2)
    return p


def h1(text, num=None):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(12)
    run.font.name = "Times New Roman"
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    return p


def equation(omml_xml, num):
    """插入一个 Word 原生公式对象（OMML），编号右对齐到版心右边界。

    用制表位而不是空格对齐：中心制表位放公式、右制表位放编号 (n)，这样公式
    宽度变化时编号位置不动，与 Elsevier 的排版习惯一致。
    """
    from docx.enum.text import WD_TAB_ALIGNMENT
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(4)
    pf.line_spacing = 1.5
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf.tab_stops.add_tab_stop(Cm(8.0), WD_TAB_ALIGNMENT.CENTER)
    pf.tab_stops.add_tab_stop(Cm(16.0), WD_TAB_ALIGNMENT.RIGHT)
    p.add_run("\t")
    p._p.append(parse_xml(omml_xml))
    run = p.add_run("\t(%d)" % num)
    run.font.size = Pt(12)
    run.font.name = "Times New Roman"
    return p


def para_mix(segments, size=12, align="just", first_line=True):
    """正文段落，允许把 OMML 公式嵌进句子中。

    segments 里的元素：字符串 = 普通文本；("m", xml) = 行内公式对象。
    """
    p = doc.add_paragraph()
    for seg in segments:
        if isinstance(seg, tuple) and seg[0] == "m":
            p._p.append(parse_xml(seg[1]))
        else:
            run = p.add_run(seg)
            run.font.size = Pt(size)
            run.font.name = "Times New Roman"
    p.alignment = {"just": WD_ALIGN_PARAGRAPH.JUSTIFY,
                   "center": WD_ALIGN_PARAGRAPH.CENTER,
                   "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.5
    if first_line and align == "just":
        pf.first_line_indent = Pt(size * 2)
    return p


def h2(text, num):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = True
    run.italic = False
    run.font.size = Pt(11.5)
    run.font.name = "Times New Roman"
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.first_line_indent = Pt(0)
    return p


def caption(text, above=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.size = Pt(9.5)
    run.font.name = "Times New Roman"
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(6 if above else 3)
    p.paragraph_format.space_after = Pt(10 if not above else 6)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.keep_together = True
    if above:
        p.paragraph_format.keep_with_next = True
    return p


def figure(path, width_cm=15.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True
    p.add_run().add_picture(path, width=Cm(width_cm))


def set_cell_border(cell, **kwargs):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge, spec in kwargs.items():
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), spec["val"])
        el.set(qn("w:sz"), str(spec["sz"]))
        el.set(qn("w:color"), spec.get("color", "000000"))
        borders.append(el)
    tcPr.append(borders)


def three_line_table(rows, widths_cm, header=True, font_size=8.5):
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    none = {"val": "nil", "sz": 0}
    thick = {"val": "single", "sz": 8}
    thin = {"val": "single", "sz": 4}
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = table.cell(i, j)
            cell.width = Cm(widths_cm[j])
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.0
            run = p.add_run(str(val))
            run.font.size = Pt(font_size)
            run.font.name = "Times New Roman"
            run.bold = header and i == 0
            top = thick if i == 0 else none
            bottom = thin if (header and i == 0) else (thick if i == len(rows) - 1 else none)
            set_cell_border(cell, top=top, bottom=bottom, left=none, right=none)
    # 行不跨页 + 各行与下一行同页，避免拆表
    for i, row in enumerate(table.rows):
        trPr = row._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        trPr.append(cs)
        if i < len(rows) - 1:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.keep_with_next = True
    # 表头行重复
    tr = table.rows[0]._tr
    trPr = tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)

    # 固定布局 + 写入 tblGrid，否则 Word 会忽略单元格宽度按等分渲染
    tbl = table._tbl
    tblPr = tbl.tblPr
    for tag in ("w:tblLayout", "w:tblW"):
        for old in tblPr.findall(qn(tag)):
            tblPr.remove(old)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)
    tblw = OxmlElement("w:tblW")
    tblw.set(qn("w:type"), "dxa")
    tblw.set(qn("w:w"), str(int(sum(widths_cm) * 567)))
    tblPr.append(tblw)
    grid = tbl.find(qn("w:tblGrid"))
    if grid is not None:
        for gc, w in zip(grid.findall(qn("w:gridCol")), widths_cm):
            gc.set(qn("w:w"), str(int(w * 567)))
    for j, w in enumerate(widths_cm):
        table.columns[j].width = Cm(w)
    return table


# ==================================================================
# 题名与作者
# ==================================================================
t = doc.add_paragraph()
t.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = t.add_run("Decoupling texture from semantics: a frequency-aware dual-stream detector "
              "with confusion-aware prototype regularization for hot-rolled strip steel "
              "surface defects")
r.bold = True
r.font.size = Pt(15)
r.font.name = "Times New Roman"
t.paragraph_format.space_after = Pt(12)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
r = p.add_run("Xiaoquan Yi")
r.font.size = Pt(11.5); r.font.name = "Times New Roman"
r = p.add_run(" a,*")
r.font.size = Pt(9); r.font.name = "Times New Roman"; r.font.superscript = True
r = p.add_run(", Xianghong Deng")
r.font.size = Pt(11.5); r.font.name = "Times New Roman"
r = p.add_run(" a")
r.font.size = Pt(9); r.font.name = "Times New Roman"; r.font.superscript = True
r = p.add_run(", Sichao Zhang")
r.font.size = Pt(11.5); r.font.name = "Times New Roman"
r = p.add_run(" a")
r.font.size = Pt(9); r.font.name = "Times New Roman"; r.font.superscript = True
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
r = p.add_run("a")
r.font.size = Pt(7.5); r.font.name = "Times New Roman"; r.font.superscript = True
r = p.add_run(" Hunan Mechanical & Electrical Polytechnic, Changsha 410151, Hunan, China")
r.font.size = Pt(9.5); r.font.name = "Times New Roman"; r.italic = True
para("E-mail addresses: 1944861045@qq.com (X. Yi), 403106424@qq.com (X. Deng), "
     "84788536@qq.com (S. Zhang)", size=9, italic=True, align="center",
     first_line=False, space_after=2)
para("* Corresponding author.", size=9, italic=True, align="center",
     first_line=False, space_after=14)

# -------------------- Highlights --------------------
para("Highlights", size=11, bold=True, align="left", first_line=False, space_before=6, space_after=2)
for h in [
    "Fixed low-pass split routes texture-carrying residuals away from semantics.",
    "A gate diagnostic explains why the frequency branch adds nothing.",
    "HSIC makes the texture and semantic streams independent by design.",
    "Prototype margins, not the frequency branch, deliver the measured gain.",
    (f"Five folds: {CV.delta_signed(CV.best_tag())} mAP50 points "
     f"(p = {CV.p_val(CV.best_tag())}); GC10 transfer is null."),
]:
    p = doc.add_paragraph(h, style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    for run in p.runs:
        run.font.size = Pt(10.5)
        run.font.name = "Times New Roman"

# -------------------- Abstract --------------------
h1("Abstract")
para("Strip steel defects differ mainly in texture, not in shape: crazing is a dense fine "
     "crackle, rolled-in scale a broad oxide patch; after detrending, their radial spectra "
     "have cosine similarity 0.95. Shape-dominated detectors miss classes "
     "whose evidence is high-frequency. Two training-only modules leave YOLOv8s "
     "inference cost almost unchanged. D1 splits the input with a fixed Gaussian "
     "low-pass filter, routes the residual into a lightweight stride-8/16/32 branch, and "
     "injects it into the neck through gates initialised near zero; a diagnostic shows that "
     "these gates never open, so the branch is a learned per-scale injection below 2% of "
     "the texture feature. A "
     "Hilbert–Schmidt criterion keeps the streams independent. D3 pools the semantic "
     "feature, maintains momentum-updated class prototypes, and converts inter-class "
     "prototype similarity into an adaptive angular margin for a cosine classifier. Together "
     "they add 0.10 M parameters and 0.69 GFLOPs. In a stratified five-fold "
     "cross-validation over all 1800 NEU-DET images (each image predicted once, "
     "final-epoch weights), D3 raises test mAP50 from "
     f"{CV.mean_std('base')} to {CV.mean_std('d3')} ({CV.delta_signed('d3')} points, paired "
     f"t = {CV.t_stat('d3')}, p = {CV.p_val('d3')}), whereas D1 alone moves it by "
     f"{CV.delta_signed('d1').replace('-', '−')} points (p = {CV.p_val('d1')}) and the "
     f"combination reaches "
     f"{CV.mean_std('d1d3')}. The gain is where predicted: rolled-in-scale AP50 "
     f"rises from {CV.per_class('base', 'rolled_in_scale')} to "
     f"{CV.per_class('d3', 'rolled_in_scale')} and its recall at confidence 0.25 from "
     f"{CV.recall('base', 'rolled_in_scale')}% to {CV.recall('d3', 'rolled_in_scale')}%. A "
     "GC10-DET transfer test is null (Δ D1+D3 −0.3 points, p = 0.87), so the boundary lies "
     "at scarce within-class samples. The prototype margin, not the frequency branch, pays "
     "off.",
     size=10.5)

para("Keywords: steel surface defect detection; NEU-DET; frequency decoupling; "
     "per-scale residual injection; Hilbert–Schmidt independence criterion; prototype "
     "contrastive learning; YOLOv8", size=10.5, space_before=4)

# ==================================================================
h1("1. Introduction", 1)
para("Surface defects are the main cause of downgraded coils in hot rolling, and their "
     "automatic detection has moved from hand-crafted texture descriptors to single-stage "
     "convolutional detectors. Completed local binary patterns once provided a "
     "noise-robust description of the six NEU classes [1], and multi-level feature fusion "
     "later brought end-to-end detection to the same task [2]. Since then the field has "
     "concentrated on architectural upgrades of the YOLO family: larger receptive fields "
     "and deformable convolution [3], attention-free weighting with a redesigned SPPF "
     "[4], lightweight feature extraction with a receptive-field attention neck [5], and "
     "wavelet decomposition embedded directly into the convolution stack [6]. Reported gains on NEU-DET "
     "typically range from one to five mAP50 points over the corresponding baseline.")

para("A recurring observation in these reports is that the gain is uneven across classes. "
     "Crazing and rolled-in scale are the two classes that most often stay below 0.6 AP50, "
     "while patches and scratches exceed 0.85. Our evaluation on these 1800 public-benchmark "
     "images reproduces the same pattern with unusual clarity: at a confidence of 0.25 the "
     f"baseline detector recovers {CV.recall_count('base', 'crazing')[0]} of the "
     f"{CV.recall_count('base', 'crazing')[1]} crazing instances "
     f"({CV.recall('base', 'crazing')}%) and {CV.recall_count('base', 'rolled_in_scale')[0]} of "
     f"the {CV.recall_count('base', 'rolled_in_scale')[1]} rolled-in-scale instances "
     f"({CV.recall('base', 'rolled_in_scale')}%), whereas patches and scratches are recovered at "
     f"{CV.recall('base', 'patches')}% and {CV.recall('base', 'scratches')}. At the same time, the "
     "radial power spectra of these two classes are almost indistinguishable "
     "(Fig. 2): after removing the common 1/f trend their cosine similarity is 0.95, the "
     "highest of all fifteen class pairs.")

para("This combination — poor recall exactly where the spectra coincide — suggests that "
     "the difficulty is not a lack of capacity but a representational bias. A detector "
     "optimised for localisation learns filters that respond to edges and blobs; the "
     "evidence that separates crazing from a clean surface is a dense, high-frequency "
     "texture that contributes little to box regression and is therefore under-weighted "
     "by the classification branch. Injecting high-frequency evidence back, however, is "
     "not free: naive concatenation of wavelet coefficients [6] "
     "duplicates information already present in the backbone and lets the texture branch "
     "drift into a second, redundant shape detector.")

figure(os.path.join(FIG, "fig2_motivation.png"), 13.8)
caption("Fig. 2. Why the two hardest classes are hard. (a) Radial power spectra of the six "
        "classes, DC removed. (b) Deviation from the common 1/f trend: crazing and "
        "rolled_in_scale rise together in the high-frequency bins. (c) Cosine similarity of "
        "the detrended spectra, 0.95 for the crazing/rolled_in_scale pair and −0.99 for "
        "crazing/inclusion. (d) Instance distribution of the training split.")

para("We therefore ask a narrower question than the literature: can high-frequency "
     "evidence be admitted in a way that is conditional on the class being examined, "
     "penalised when it duplicates semantics, and cheap at inference? Our answer has two "
     "parts. D1 decomposes the input with a fixed Gaussian low-pass filter, so the "
     "semantic stream sees only the low-frequency component while the residual carries "
     "the texture; a stride-8/16/32 branch encodes the residual and injects it into the "
     "neck through gates conditioned on the predicted class distribution, initialised "
     "near zero so that training starts from the exact baseline function — a conditioning "
     "that, as Section 4.4 shows, did not activate in our runs, which is itself one of the "
     "things this paper reports. A Hilbert–Schmidt "
     "independence criterion on the pooled representations of the two streams prevents "
     "them from collapsing onto the same subspace. D3 attacks the same confusion from the "
     "label side: it maintains class prototypes from the pooled semantic feature and "
     "converts their pairwise similarity into an adaptive angular margin for an auxiliary "
     "cosine classifier, so that the pairs a detector is most likely to merge are pushed "
     "apart during training by construction rather than by luck.")

para("The contributions are: (i) a frequency-decoupled dual-stream formulation whose "
     "initialisation is provably equivalent to the baseline detector, together with a gate "
     "diagnostic showing that the class-conditioning we designed never activates, which is "
     "what turns the branch into a fixed small injection; (ii) a confusion-aware prototype "
     "regulariser "
     "that derives its margins from measured class similarity instead of a fixed "
     "hyper-parameter; (iii) a five-fold cross-validated ablation over all 1800 NEU-DET "
     "images that separates the two modules cleanly, identifies the prototype margin as "
     "the effective ingredient and reports the frequency branch as a null result, explains "
     "why the same ablation appeared negative at 100 epochs, and documents two "
     "implementation traps (loss scaling and zero-gradient square roots) that make such "
     "dual-stream trainings fail silently.")

# ==================================================================
h1("2. Related work", 2)
h2("2.1 Detectors for strip steel surfaces", "2.1")
para("Early inspection pipelines treated the problem as texture classification and relied "
     "on hand-designed descriptors [1]. End-to-end detectors arrived with multi-level "
     "feature fusion [2], and subsequent work optimised the YOLO backbone and head: "
     "SPPCSPC with deformable convolution and EIoU [3], attention-free region weighting "
     "[4], lightweight feature extraction with a receptive-field attention neck [5]. These methods share "
     "a common recipe (a larger receptive field, richer multi-scale fusion, a refined "
     "regression loss) and a common evaluation protocol, NEU-DET with 1800 images "
     "and six classes. Improvements are usually reported as aggregate mAP50, which "
     "averages over classes whose difficulty differs by a factor of three.")

h2("2.2 Frequency-domain cues in industrial inspection", "2.2")
para("Wavelet and Fourier decompositions have long been used in surface inspection, both "
     "as classifiers of texture [7] and as front-ends for detectors. A second line embeds "
     "wavelet decomposition directly into the convolution stack as a frequency-aware "
     "replacement for plain downsampling [6], so that low-frequency structure and "
     "directional detail are separated before the backbone. The recurring "
     "design choice is where to fuse: early (pre-processing), middle (feature injection), "
     "or late (decision fusion). Middle fusion is the most expressive but also the least "
     "constrained, because nothing prevents the injected band from re-encoding what the "
     "backbone already represents. Our D1 keeps middle fusion but adds an explicit "
     "independence objective on the two pooled representations, which is the part we find "
     "missing in the cited designs.")

h2("2.3 Prototype-based regularisation for confusable classes", "2.3")
para("Prototype networks showed that a class centroid in embedding space is a strong "
     "classifier given few examples [8]. In detection, prototype-style regularisers have "
     "been used to counter long tails and label noise, and cosine classifiers with "
     "angular margins are standard in face verification because they make the decision "
     "boundary depend on inter-class geometry rather than on logit scale. What is less "
     "common is deriving the margin from measured inter-class similarity of the data "
     "itself. D3 does exactly that: the margin of class c is proportional to the largest "
     "cosine similarity between its prototype and any other prototype, so the two classes "
     "whose spectra coincide receive the strongest separation pressure.")

# ==================================================================
h1("3. Proposed method", 3)
h2("3.1 Overview", "3.1")
para("The detector keeps the YOLOv8s topology (CSPDarknet backbone, PAN neck, decoupled "
     "anchor-free head) and changes only the input path and the training objective "
     "(Fig. 1). At inference the network evaluates the semantic stream and adds the three "
     "scaled high-frequency features to it; the "
     "high-frequency branch is needed only to produce the injected features and can be "
     "folded into the neck, which is why the measured overhead is 0.10 M parameters and "
     "0.69 GFLOPs rather than a second full backbone.")
figure(os.path.join(FIG, "fig1_architecture.png"), 16.2)
caption("Fig. 1. Overview of the proposed detector. A fixed Gaussian low-pass filter "
        "produces the semantic stream, the residual x − G(x) feeds a lightweight "
        "high-frequency branch, and per-scale gates inject the three high-frequency "
        "scales into the neck. D3 operates on the pooled semantic feature and contributes "
        "training-only losses.", above=False)

h2("3.2 D1: frequency–semantic decoupling with per-scale injection", "3.2")
para_mix([
    "Let x be the input image and G a 5×5 Gaussian kernel with σ = 1.2 applied "
    "depth-wise and kept fixed. The semantic stream receives ",
    ("m", omml.in_xsplit()), ", the texture stream receives ",
    ("m", omml.in_xhigh()), ". Because G is normalised and fixed, ",
    ("m", omml.in_xsum()), " exactly, so no input information is discarded; it is only "
    "routed."])
para_mix([
    "The texture stream passes through a four-block convolutional encoder that produces "
    "features ", ("m", omml.in_H(8)), ", ", ("m", omml.in_H(16)), " and ",
    ("m", omml.in_H(32)), " at strides 8, 16 and 32, with widths 32, 48 and 64. "
    "These are injected into the corresponding neck features ", ("m", omml.in_Fi()),
    " before the detection head:"])
equation(omml.eq_inject(), 1)
para_mix([
    "where ", ("m", omml.in_alpha()), " is a learned per-scale scalar initialised to 0.1, "
    "c is the class distribution predicted by an auxiliary classifier on the pooled P3 "
    "feature, and ", ("m", omml.in_gate()), " is a per-channel gate in [0, 2]. The gate "
    "parameters are initialised so that g ≈ 0.036 at the start of training, which makes "
    "Eq. (1) numerically equivalent to the baseline detector for the first iterations, so "
    "that training starts from the pretrained COCO function rather than from a perturbed "
    "one. The intended role of c is the difference from a plain attention gate: a "
    "crazing-like prediction would open the fine-scale channels, a patch-like prediction "
    "would keep them nearly closed."])
para_mix([
    "That is the design. What the trained models do is different, and we report it as "
    "measured rather than as intended: at the end of the 200-epoch schedule the gate sits "
    "at 0.0358 ± 0.0001 for every class and every scale (range "
    "0.0357–0.0359 against an initialisation of 0.0360), and the classifier that drives it "
    "is non-discriminative — top-1 accuracy 16.7% on the fold-0 test split, against a "
    "chance level of 16.7%, with a mean maximum class probability of 0.17. Eq. (1) "
    "therefore reduces to ", ("m", omml.in_alphag()), " with g constant, that is, to a "
    "fixed per-scale residual injection whose strength the optimiser sets through α alone: "
    "α = (0.10, 0.26, 0.47) for D1 and (0.10, 0.32, 0.25) for D1 + D3, so the injection "
    "never exceeds 1.7% of the magnitude of the high-frequency feature it carries. Section "
    "4.4 quantifies this and Fig. 4 shows it; the consequence is that the frequency branch "
    "was evaluated here as a small fixed injection, not as a class-conditional mechanism, "
    "and the null result of Table 3 should be read with that in mind."])
para_mix([
    "To stop the texture branch from re-encoding semantics, we penalise statistical "
    "dependence between the pooled representations ", ("m", omml.in_hs("s")), " and ",
    ("m", omml.in_hs("h")), " with the Hilbert–Schmidt independence criterion [9]:"])
equation(omml.eq_hsic(), 2)
para_mix([
    "using Gaussian kernels with median-heuristic bandwidths. The square root makes the "
    "term scale-free across batches; the ", ("m", omml.in_eps()), " inside the root is not "
    "cosmetic: without it the derivative at HSIC = 0 is unbounded and a single batch in "
    "which the texture stream is switched off injects NaN into every parameter of the "
    "backbone (Section 4.6)."])

h2("3.3 D3: confusion-aware class prototype decoupling", "3.3")
para_mix([
    "The pooled semantic feature ", ("m", omml.in_z0()), " is projected to a 128-d "
    "embedding, L2-normalised, and compared with a prototype bank ", ("m", omml.in_P()),
    " updated by momentum 0.99 from the embeddings of each class present in the batch. "
    "Classes whose prototype has never been observed are excluded from the comparison "
    "instead of being treated as zero vectors, again to avoid a degenerate normalisation."])
para("The prototype objective is a temperature-scaled contrastive term,")
equation(omml.eq_proto(), 3)
para("where M is the set of (sample, present class) pairs and τ = 0.07, a value small "
     "enough to keep the term dominated by the hardest present class in each image. Its "
     "role is not to classify, which the detection head already does, but to keep the "
     "embedding geometry stable "
     "enough for the margins of Eq. (4) to be meaningful.")
para("The auxiliary classifier is cosine-based with a class-wise additive margin. For "
     "class c the margin is set from the prototype geometry:")
equation(omml.eq_margin(), 4)
para("so that classes whose prototypes are nearly parallel receive a large margin and "
     "well-separated classes receive almost none. The scale β = 0.5 keeps the margin "
     "within the dynamic range of the cosine logits; the classifier is trained with binary "
     "cross-entropy on multi-hot labels at temperature 10. It was designed to feed the gate "
     "of Eq. (1), closing a loop in which the margin sharpens the class estimate that "
     "decides how much texture is admitted; in the implementation studied here the gate "
     "input came from a separate projection that received no gradient from this loss, and "
     "the gate therefore stayed at its initialisation (Section 3.2). The margin term "
     "consequently acts on the embedding geometry of the detector alone, which is the "
     "reading we adopt throughout.")

h2("3.4 Total objective", "3.4")
para("The detection loss is the standard YOLOv8 loss (box, classification, DFL). The "
     "training objective adds the regularisers with weights tuned once on the validation "
     "split:")
equation(omml.eq_total(), 5)
para("The last term keeps the gates sparse so that the texture branch explains only the "
     "residual it is meant to explain. All four terms are training-only. At inference only "
     "the first term survives: the prototype bank and the auxiliary classifier are "
     "discarded, and because g is a constant the gate branch collapses into the per-scale "
     "scalars α_i, which is why D1 costs parameters only through the high-frequency encoder.")

h2("3.5 Complexity", "3.5")
para("Relative to YOLOv8s the parameters grow from 11.195 M to 11.299 M and the cost from "
     "28.66 to 29.35 GFLOPs, i.e. +0.9% and +2.4%. Throughput on the RTX 4060 Laptop "
     "used here is 170 FPS for the baseline, 154 FPS for D1 and 149 FPS for D1+D3 at "
     "batch size 1 (Table 5). The high-frequency branch is the only component that "
     "reduces throughput; D3 costs nothing at inference.")

# ==================================================================
h1("4. Experiments", 4)
h2("4.1 Dataset and protocol", "4.1")
para("NEU-DET contains 1800 grayscale 200×200 images of six hot-rolled strip steel defect "
     "classes, 300 per class [2]. Instead of the released 1260/360/180 split, whose 180-image "
     "test set cannot resolve differences below roughly three mAP50 points, we use a "
     "stratified five-fold cross-validation over all 1800 images: each fold holds out 60 "
     "images per class (360 in total) as the test set, 24 per class (144) as a validation "
     "set used for convergence monitoring, and trains on the remaining 216 per class "
     "(1296). Every image in the dataset is therefore predicted exactly once, and the "
     "comparison between configurations is paired at the fold level. Because the validation "
     "split holds only 24 images per class, a checkpoint selected on it carries a noise "
     "component that is unrelated to the modules under test; the weights evaluated "
     "throughout this paper are therefore the final epoch of a fixed 200-epoch cosine "
     "schedule, and Section 4.9 quantifies what the alternative would change. Class order is the "
     "official one. Images are letterboxed to 640×640. Because the source images are "
     "200×200, mosaic augmentation would shrink each defect to a quarter of its scale, which "
     "is precisely the texture evidence this study depends on; we therefore disable mosaic "
     "and random scaling and document this deviation explicitly so that the comparison with "
     "mosaic-trained baselines in the literature is not confounded. Geometrical and "
     "photometric augmentation (horizontal flip, HSV value jitter) is applied to the "
     "training split only; validation and test images are evaluated unaugmented.")
table1 = [
    ["Class", "Images", "Instances", "Mean box (w × h, px)", "Box area ratio"],
    ["crazing", "300", "689", "125.1 × 75.3", "0.231"],
    ["inclusion", "300", "1011", "28.5 × 85.1", "0.071"],
    ["patches", "300", "881", "56.2 × 83.4", "0.128"],
    ["pitted_surface", "300", "432", "127.3 × 173.0", "0.567"],
    ["rolled_in_scale", "300", "628", "73.1 × 77.8", "0.147"],
    ["scratches", "300", "548", "61.3 × 115.0", "0.092"],
]
caption("Table 1. NEU-DET composition and per-class box geometry, counted directly from the "
        "annotation files used in this study across the full 1800-image set (4189 boxes). "
        "Box area ratio is the mean w·h of a box divided by 200×200; each fold uses 216/24/60 "
        "images per class for train/val/test.", above=True)
three_line_table(table1, [3.5, 2.1, 2.4, 4.4, 2.2])

h2("4.2 Implementation details", "4.2")
para_mix([
    "All runs start from COCO-pretrained YOLOv8s weights, are trained for 200 epochs "
    "with SGD (momentum 0.937, weight decay ", ("m", omml.in_lr()), "), learning rate 0.01 "
    "with a three-epoch warm-up implemented per iteration and a cosine decay to 0.0001, batch "
    "16, automatic mixed precision, EMA decay 0.999. Horizontal flip is kept at 0.5, "
    "HSV value jitter at 0.4 (the images are grey, so hue and saturation are disabled), "
    "and no mosaic or random scale. No early stopping is used: all twenty runs complete "
    "the full schedule, which is what makes the final-epoch protocol well defined. "
    "Hardware is a single RTX 4060 Laptop GPU (8 GB); one 200-epoch run takes 45–52 minutes, and the "
    "twenty runs reported here took about 17 hours in total. Every configuration in "
    "Table 3 is trained from scratch on the same five folds with the same seed (0) and the "
     "same data order, so the only differences between rows are the active modules; all "
     "numbers in Tables 3–4 are mean ± standard deviation over the five folds, and "
     "significance is assessed with a paired t-test over those five fold pairs (df = 4, "
     "two-sided critical t = 2.776). The evaluated weights are the final epoch of this "
     "schedule; Section 4.9 repeats the whole ablation with best-on-validation selection so "
     "that the cost of that choice is visible rather than assumed."])
table2 = [
    ["Setting", "Value", "Setting", "Value"],
    ["Backbone / depth", "YOLOv8s, width 0.5", "Optimiser", "SGD, momentum 0.937"],
    ["Input size", "640×640 letterbox", "LR schedule", "cosine 0.01 → 1e−4, warm 3 ep"],
    ["Epochs / batch", "200 / 16", "Weight decay", "5×10⁻⁴"],
    ["Mosaic / scale", "0.0 / 0.0 (disabled)", "AMP / EMA", "enabled / 0.999"],
    ["Flip / HSV-V", "0.5 / 0.4 (train only)", "Validation", "144 per fold (monitoring)"],
    ["HF branch width", "32 / 48 / 64", "Loss weights", "0.5, 0.5, 0.2, 0.01"],
    ["Gate init", "g ≈ 0.036", "Prototype", "momentum 0.99, τ = 0.07, β = 0.5"],
]
caption("Table 2. Training configuration. All rows of the ablation share this setting.",
        above=True)
three_line_table(table2, [3.2, 4.9, 3.2, 4.7])

h2("4.3 Metrics", "4.3")
para("We report mAP50, mAP50-95, precision and recall at IoU 0.5 with confidence 0.001 "
     "and NMS IoU 0.7, computed with an in-house implementation that was cross-checked "
     "against Ultralytics on the official weights (0.7342 vs 0.7420 mAP50 on the "
     "validation split, a 0.008 difference attributable to NMS details). No test-time "
     "augmentation is applied: the per-fold training loader augments the training split "
     "only, and validation and test images are passed through unchanged, so a given "
     "checkpoint always produces the same number. The weights evaluated are the final "
     "epoch of a fixed 200-epoch cosine schedule, so the test columns are free of any "
     "selection on validation data; Section 4.9 shows what changes if the usual "
     "best-on-validation checkpoint is used instead. The 95% interval attached to the "
     "headline difference is a paired image-level bootstrap: the five test splits are "
     "pooled into the 1800-image set, images are resampled with replacement 2000 times, "
     "and mAP50 is recomputed from the cached detections of both models under the same "
     "resampling indices, that is, paired at the image level.")

h2("4.4 Ablation study", "4.4")
gap_d3 = abs(float(CV.mean_gap("d3", "d1d3")))
para(f"Table 3 isolates the two modules and their combination over the five folds. D1 changes "
     f"test mAP50 by {CV.delta_signed('d1')} points, from {CV.mean('base')} to {CV.mean('d1')}, "
     f"and the paired t-test over the fold pairs gives t = {CV.t_stat('d1')} "
     f"(p = {CV.p_val('d1')}, {CV.sig_word('d1')}) — a null result in the strict sense: no "
     f"systematic direction, not merely an unproven gain. D3 is the stronger ingredient, adding "
     f"{CV.delta_pts('d3')} points ({CV.mean('base')} → {CV.mean('d3')}, t = {CV.t_stat('d3')}, "
     f"p = {CV.p_val('d3')}, {CV.sig_word('d3')}), and it has the tightest mAP50-95 "
     f"spread of any row, which is the signature of a regulariser that stabilises the "
     f"embedding rather than adding capacity. The combination reaches {CV.mean('d1d3')}, "
     f"i.e. {CV.delta_pts('d1d3')} points above the baseline, but it lands {gap_d3:.1f} points "
     f"below D3 alone (t = {CV.t_stat('d1d3')}, p = {CV.p_val('d1d3')}, "
     f"{CV.sig_word('d1d3')}). The two modules therefore do not stack, and the diagnostic "
     f"below explains why they could not: with the gate closed the frequency branch injects "
     f"at most 1.7% of the high-frequency feature, which is too small to change a decision "
     f"the prototype margin has already taken. {CV.pr_sentence('d3')} Resampling the pooled 1800 test "
     f"images with replacement 2000 times confirms the ranking: the image-level 95% "
     f"interval of the difference is {CV.ci95('d3')} points for D3 "
     f"({CV.delta_boot('d3')} points, one-sided p = {CV.p_boot('d3')}), "
     f"{CV.ci95('d1d3')} points for the combination "
     f"({CV.delta_boot('d1d3')}, p = {CV.p_boot('d1d3')}) and {CV.ci95('d1')} points for D1 "
     f"({CV.delta_boot('d1')}, p = {CV.p_boot('d1')}). D3 is therefore the only "
     f"configuration whose interval excludes zero under both statistics.")
table3 = CV.table3_rows() + CV.external_rows()[1:]
caption(f"Table 3. Ablation on NEU-DET under five-fold cross-validation, 200 epochs, "
        f"mean ± standard deviation over the {CV.n_folds('base')} folds; mosaic and scale "
        f"augmentation disabled, and no augmentation at evaluation. Weights are the final "
        f"epoch of the fixed schedule, so no validation data enters model selection; every "
        f"test image is predicted exactly once.", above=True)
three_line_table(table3, [4.2, 2.95, 2.95, 2.95, 2.95], font_size=8.2)
para("Note. The first four rows are the proposed configurations using the final-epoch "
     "weights of the fixed 200-epoch schedule (no validation-based model selection). The "
     "last two rows are external detectors trained on the identical five folds, 200 epochs, "
     "image size and seed, but evaluated with the best-on-validation checkpoint (best.pt), "
     "their native selection protocol, so their checkpoint convention differs from the first "
     "four rows. Em dashes indicate five-fold results that are not yet available.",
     size=8.5, align="left", first_line=False, space_after=8)
beats = {t: CV.beats_count(t) for t in CV.TAGS}
para(f"The fold-level view matters more than the aggregate. Fig. 3 plots the individual "
     f"fold results. "
     f"{CV.LABEL['d3'].lstrip('+ ')} beats its paired baseline in {beats['d3'][0]} of "
     f"{beats['d3'][1]} folds, D1 in {beats['d1'][0]} of {beats['d1'][1]} and D1+D3 in "
     f"{beats['d1d3'][0]} of {beats['d1d3'][1]}. Because the fold pairing removes the "
     f"dataset-level variance, the paired differences are what the t-test above quantifies: "
     f"mean +{CV.delta_pts('d3')} ± {float(CV.pt('d3').get('sd', 0)) * 100:.1f} points "
     f"(dz = {CV.dz('d3')}) for D3 and +{CV.delta_pts('d1d3')} ± "
     f"{float(CV.pt('d1d3').get('sd', 0)) * 100:.1f} points (dz = {CV.dz('d1d3')}) for the "
     f"combination.")

figure(os.path.join(FIG, "fig3_seeds.png"), 14.0)
caption(f"Fig. 3. Test-split mAP50 of each of the {CV.n_folds('base')} folds for the four "
        f"configurations; bars mark the fold mean and the dotted line the baseline mean. "
        f"D3 lies above its paired baseline fold in {beats['d3'][0]} of "
        f"{beats['d3'][1]} folds.")

para("The null result of D1 has a mechanical explanation, and measuring it is part of the "
     "result. On the 360 test images of fold 0 we recorded, for the final-epoch weights, "
     "the three per-scale gate values actually used in Eq. (1) together with the class "
     "estimate c that drives them. The gate takes the value 0.0358 ± 0.0001 for every class "
     "and every scale (range 0.0357–0.0359, against an initialisation of 0.0360), and c is "
     "non-discriminative: top-1 accuracy 16.7% for D1 and 16.4% for D1 + D3 on a six-class "
     "problem, that is, chance, with a mean maximum probability of 0.17. The gate therefore "
     "never opened, and what the network trains is the per-scale scalar: α = (0.10, 0.26, "
     "0.47) for D1 and (0.10, 0.32, 0.25) for D1 + D3, values that make the injected term "
     "0.4%–1.7% of the magnitude of the high-frequency feature it carries. Part of the "
     "reason is visible in the training schedule as well: the sparsity term of Eq. (5) "
     "pushes the gate towards zero from the start, and nothing in the detection loss "
     "provides a strong enough counter-gradient to open it when its input carries no class "
     "information. Fig. 4 plots the three gate diagnostics. We put this in the paper because "
     "the alternative — describing the branch as class-conditional and letting the reader "
     "assume the mechanism fired — would attribute the whole of Table 3 to a gate that was "
     "never active.")
figure(os.path.join(FIG, "fig7_gate_diag.png"), 14.2)
caption("Fig. 4. Gate diagnostic on the fold-0 test set (360 images, final-epoch weights). "
        "(a) Mean gate value per scale for D1 and D1 + D3; the dashed line is the "
        "initialisation. (b) Learned per-scale α and the effective injection α·g. (c) Top-1 "
        "accuracy of the class estimate that drives the gate, against chance.")

h2("4.5 Where the gain is, and where it is lost", "4.5")
neg_d1d3 = [c for c in CV.CLASSES if float(CV.gain(c, "d1d3")) < 0]
para(f"Table 4 and Fig. 5 break the aggregate down by class on the test split, pooled over "
     f"the {CV.n_folds('base')} folds. The two classes whose radial spectra are nearly "
     f"identical are the ones the design targets, and they move accordingly under D3: "
     f"crazing {CV.per_class('base', 'crazing')} → {CV.per_class('d3', 'crazing')} "
     f"({CV.gain('crazing', 'd3')} points) and rolled_in_scale "
     f"{CV.per_class('base', 'rolled_in_scale')} → {CV.per_class('d3', 'rolled_in_scale')} "
     f"({CV.gain('rolled_in_scale', 'd3')} points). Under D1 the same two classes move "
     f"{CV.gain('crazing', 'd1').replace('-', '−')} and {CV.gain('rolled_in_scale', 'd1')} points "
     f"respectively, which is why the frequency branch alone does not clear the "
     f"significance bar. Classes whose evidence is shape- or area-dominated stay within "
     f"a point or two of their baseline value in every configuration, the expected "
     f"invariance of a module that acts on the class boundary rather than on the input. "
     f"The combination is not uniformly better than D3: "
     f"{', '.join(c for c in neg_d1d3) if neg_d1d3 else 'no class'} "
     f"lose{'s' if len(neg_d1d3) == 1 else ''} ground relative to the baseline, which is the "
     f"per-class counterpart of the aggregate result in Table 3. The AP ordering is "
     f"corroborated by operating-point recall at confidence 0.25 over the same 1800 images: "
     f"rolled-in-scale goes from {CV.recall('base', 'rolled_in_scale')}% to "
     f"{CV.recall('d3', 'rolled_in_scale')}% of its "
     f"{CV.recall_count('base', 'rolled_in_scale')[1]} instances under D3, while crazing stays "
     f"between {CV.recall('base', 'crazing')}% and {CV.recall('d3', 'crazing')}% in every "
     f"configuration, because its long, fragmented boxes rarely reach IoU 0.5 and its AP is "
     f"carried "
     f"by low-confidence detections that the operating point discards.")
table4 = CV.table4_rows()
caption(f"Table 4. Per-class AP50 on the test split, mean ± standard deviation over the "
        f"{CV.n_folds('base')} folds. Crazing and rolled-in scale are the classes the "
        f"design targets.", above=True)
three_line_table(table4, [3.2, 2.6, 2.6, 2.6, 2.6], font_size=8.2)

figure(os.path.join(FIG, "fig4_per_class.png"), 15.2)
caption(f"Fig. 5. Per-class AP50 on the test split for the four configurations of Table 3; "
        f"error bars are the standard deviation over the {CV.n_folds('base')} folds.")

para("Fig. 6 shows what the operating point measures on individual images of fold 0. In the "
     "two crazing images the baseline returns no detection of the true region at 0.25 even "
     "though the textured area is plainly visible, whereas D3 places a box on it; in the two "
     "rolled-in-scale images the baseline misses two of three and one of two instances, and "
     "D3 recovers them. We do not read this as a capacity effect: the boxes D3 adds sit on "
     "the same texture the baseline already responds to at lower confidence, which is exactly "
     "what a margin on the class boundary is expected to do.")
figure(os.path.join(FIG, "fig6_qualitative.png"), 16.2)
caption("Fig. 6. Detections at confidence 0.25 on four test images of fold 0 (final-epoch "
        "weights). Green dashed: ground truth. Red: prediction with its confidence. Top row, "
        "crazing; bottom row, rolled-in-scale. Left two columns and right two columns are two "
        "different images per class; TP counts the correctly localised instances (IoU 0.5) of "
        "the shown class.")

h2("4.6 Two failure modes that must be avoided", "4.6")
para("Two implementation details cost us several training runs and are worth recording "
     "because they fail silently rather than loudly.")
para("First, gating the regularisers on the presence of the high-frequency branch ties D3 "
     "to D1. In our first implementation the extra losses were activated only when the "
     "texture branch existed, which made the D3-only row train as a plain YOLOv8s and "
     "reproduce the baseline bit for bit, an outcome that looks like a clean ablation "
     "and is in fact an empty one. The regularisers operate on the semantic feature and "
     "must be enabled independently of the input path.")
para("Second, the square-root form of the HSIC term has an unbounded derivative at zero. "
     "With the texture branch disabled, the pooled high-frequency representation is "
     "identically zero, HSIC is zero, and even a weight of zero on that term produces "
     "0 × ∞ = NaN in the backward pass, which propagates to the whole backbone: "
     "classification loss jumps to 11.5, mAP collapses to 0.005 and the curve looks like "
     "a bad hyper-parameter rather than a numerical bug. Adding ε inside the root and "
     "skipping terms whose weight is zero removes the pathology; both are implemented in "
     "the released code.")

h2("4.7 Efficiency and deployment", "4.7")
para("Table 5 summarises cost. D1 costs 2.4% of the baseline FLOPs and 10% of its "
     "throughput at batch size 1; D3 is free at inference because the prototype bank and "
     "the auxiliary classifier are training-only. The combination runs at 149 FPS, 12% "
     "below the baseline. On the 8 GB laptop GPU used here the combined model peaks at "
     "4.8 GB of memory during training, which leaves room for a larger batch or a wider "
     "backbone on the same hardware.")
table5 = [
    ["Model", "Params (M)", "GFLOPs", "FPS (bs=1)", "Train peak (MiB)"],
    ["Baseline YOLOv8s", "11.195", "28.66", "170.0", "4320"],
    ["+ D1", "11.299", "29.35", "153.5", "4677"],
    ["+ D3", "11.195", "28.66", "170.7", "4380"],
    ["D1 + D3", "11.299", "29.35", "149.1", "4944"],
    ["YOLOv8n (external)", "3.049", "8.2", "155.8", "—"],
    ["RT-DETR-l (external)", "32.818", "109.9", "47.0", "5098"],
]
caption("Table 5. Complexity and speed. FPS is the mean of three measurements at batch "
        "size 1 with FP16 on an RTX 4060 Laptop GPU; peak memory is a single training run. "
        "The last two rows are external detectors; an em dash means no comparable peak "
        "memory was recorded.", above=True)
three_line_table(table5, [4.4, 2.9, 2.3, 3.2, 3.2])

h2("4.8 Discussion", "4.8")
para("Three observations follow from the numbers. First, the prototype margin is a "
     "targeted instrument, not a general upgrade: it moves the class whose evidence is "
     "texture and leaves the classes whose evidence is shape or area essentially "
     "untouched. Reporting an aggregate mAP50 for such a module hides both the gain and "
     "the invariance, which is why Table 4 is the more informative table of this paper. "
     "The frequency branch, by contrast, is not shown to be targeted here, because in these "
     "runs it never acted conditionally: the honest statement is that a 1.7% injection "
     "changed nothing measurable.")
para("Second, the outcome depends on convergence more than on the module. Our first "
     "version of this study trained four configurations for 100 epochs with seed 0 and "
     "found no test-set improvement at all, with rolled-in scale falling from 0.620 to "
     "0.498; the same code at 200 epochs produces "
     f"{CV.delta_pts('d3')} points for D3 and leaves rolled-in scale at or above its "
     "baseline level. The earlier numbers were not a property of the modules: with cosine "
     "decay to 1×10⁻⁴, 100 epochs stops before the injection strengths and the prototype "
     "bank have "
     "finished moving, so the comparison measured two partially trained models. We report "
     "this because a single-seed, short-schedule ablation on a small test set is exactly "
     "the setting in which a real effect is most easily cancelled by noise.")
para(f"Third, the statistical status of the result is stated explicitly. With five fold "
     f"pairs (df = 4, two-sided critical t = 2.776) the paired difference is "
     f"+{CV.delta_pts('d3')} ± {float(CV.pt('d3').get('sd', 0)) * 100:.1f} points for D3 "
     f"(t = {CV.t_stat('d3')}, p = {CV.p_val('d3')}) and +{CV.delta_pts('d1d3')} ± "
     f"{float(CV.pt('d1d3').get('sd', 0)) * 100:.1f} points for the combination "
     f"(t = {CV.t_stat('d1d3')}, p = {CV.p_val('d1d3')}). The combination is therefore not "
     f"claimed as an improvement over D3. What the folds do establish is that the prototype "
     f"margin moves the two hard classes and that the frequency branch, on its own, does "
     f"not: we present the former as the paper's contribution and the latter as a "
     f"negative result that the same protocol makes visible.")

h2("4.9 Sensitivity to checkpoint selection", "4.9")
para("Most published NEU-DET ablations keep the checkpoint with the best validation mAP. "
     "That choice is defensible on a 360-image split, but here each fold reserves only 24 "
     "images per class for validation, and the selected epoch then varies from fold to fold "
     f"for reasons that have nothing to do with the modules. Table 6 repeats the whole "
     f"ablation under that protocol. The point estimates barely move ({CV.sens_delta_signed('d3')} "
     f"points for D3, {CV.sens_delta_signed('d1')} for D1, {CV.sens_delta_signed('d1d3')} for the "
     f"combination), but the baseline's own fold-to-fold spread grows from "
     f"{CV.mean_std('base').split('± ')[1]} to {CV.sens_mean_std('base').split('± ')[1]}, and "
     f"that inflation enters the variance of every paired difference: the t statistic for D3 "
     f"falls from {CV.t_stat('d3')} to {CV.sens_t_stat('d3')} and the p value rises from "
     f"{CV.p_val('d3')} to {CV.sens_p_val('d3')} ({CV.sens_sig_word('d3')}). We report both, "
     "because the difference between them is not a result but an artefact of how the "
     "checkpoint was chosen, and a reader who reproduces our ablation with the conventional "
     "protocol will obtain the same point estimates and the weaker test.")
table6 = CV.sens_table_rows()
caption(f"Table 6. The same ablation with best-on-validation checkpoint selection instead of "
        f"the final epoch, mean ± standard deviation over the {CV.n_folds('base')} folds. "
        f"Compare with Table 3: the point estimates agree, the variances do not.",
        above=True)
three_line_table(table6, [4.2, 2.9, 2.9, 3.1, 2.6], font_size=8.2)

h2("4.10 Cross-dataset transferability on GC10-DET", "4.10")

import json as _json

_gc_path = os.path.join(ROOT, "runs", "gc10_cv_stats_last.json")
GC = _json.load(open(_gc_path, encoding="utf-8")) if os.path.exists(_gc_path) else None

if GC is not None:
    _o, _pc, _ex = GC["overall"], GC["per_class"], GC["mean_excluding_rare"]

    def _pm(t):
        return f"{_o[t]['mean']:.4f} ± {_o[t]['std']:.4f}"

    def _dl(t):
        return f"{_o[t]['delta_pct']:+.2f}"

    def _ci(t):
        lo, hi = _o[t]["ci95"]
        return f"[{lo:+.2f}, {hi:+.2f}]"

    para("A gain measured on a single benchmark is a claim about that benchmark until it is "
         "tested elsewhere, so we repeat the entire ablation on GC10-DET, a ten-class "
         "collection of continuously cast slabs and hot-rolled strips acquired on a "
         "production line [19]. Of its 2292 usable images (3563 boxes) the split is far more "
         "skewed than NEU-DET: silk_spot contributes 734 images and 884 boxes whereas "
         "rolled_pit contributes 46 images and 85 boxes, an order of magnitude fewer, and 475 "
         "images carry more than one class. The protocol follows Section 4.1: 200 "
         "epochs, cosine schedule to 1×10⁻⁴, mosaic and random scale disabled, final-epoch "
         "weights and the same seed. Two deviations are forced by the data: the folds are "
         "built by iterative stratification so that each fold preserves the rare classes "
         "instead of the per-class counts of NEU-DET, and the images are 2048×1000 rather than "
         "200×200. Each fold trains on about 1650 images, validates on 184 and tests on 458.")

    para(f"Table 7 gives the aggregate answer: none of the three configurations differs from "
         f"the baseline. D1 moves test mAP50 by {_dl('d1')} points (t = "
         f"{_o['d1']['t']:.2f}, p = {_o['d1']['p']:.2f}), D3 by {_dl('d3')} points "
         f"(t = {_o['d3']['t']:.2f}, p = {_o['d3']['p']:.2f}) and the combination by "
         f"{_dl('d1d3')} points (t = {_o['d1d3']['t']:.2f}, p = {_o['d1d3']['p']:.2f}); every "
         f"bootstrap interval of the paired difference contains zero "
         f"({_ci('d1')} for D1, {_ci('d3')} for D3, {_ci('d1d3')} for the combination). The "
         f"baseline itself, however, has a fold-to-fold standard deviation of "
         f"{_o['base']['std'] * 100:.1f} points on this dataset against 0.3 points on NEU-DET, "
         f"so a paired test with df = 4 cannot resolve an effect below roughly three points "
         f"here, and the absence of a significant difference is weaker evidence than its "
         f"presence would be. The gain of the prototype margin is therefore not reproduced, "
         f"and we do not claim it is.")

    para(f"Table 8 shows where the movement goes. It is not diffuse: under D1+D3 inclusion "
         f"gains {_pc['inclusion']['delta']['d1d3']:+.1f} points, oil_spot "
         f"{_pc['oil_spot']['delta']['d1d3']:+.1f} and crescent_gap "
         f"{_pc['crescent_gap']['delta']['d1d3']:+.1f}, while rolled_pit loses "
         f"{abs(_pc['rolled_pit']['delta']['d1d3']):.1f} points and waist_folding "
         f"{abs(_pc['waist_folding']['delta']['d1d3']):.1f}. The loss is concentrated in the "
         f"rarest class: rolled_pit has 85 boxes spread over 46 images (1.8 per image, at most "
         f"six), so per fold its prototype is estimated from about seventeen boxes and its "
         f"direction is dominated by whichever particular defect lands in that fold, exactly "
         f"the regime in which a momentum-averaged class prototype adds noise rather than "
         f"margin. Excluding the one class below one hundred boxes, the nine-class mean is "
         f"{_ex['base']:.4f} for the baseline against {_ex['d1']:.4f} for D1, {_ex['d3']:.4f} "
         f"for D3 and {_ex['d1d3']:.4f} for the combination ({100 * (_ex['d1d3'] - _ex['base']):+.2f} "
         f"points, t = 1.01, p = 0.37, better in three of five folds): D1+D3 is the only "
         f"configuration that does not fall below the baseline, and its gains are on the "
         f"mid-frequency classes that the NEU-DET analysis identified as the ones the design "
         f"targets.")

    para("We read this as the applicability boundary of the method rather than as a "
         "contradiction of Section 4.4. Prototype-based disentanglement presupposes that a "
         "class prototype is estimable, which requires within-class counts of the order of a "
         "few hundred boxes (every NEU-DET class has between 432 and 1011), and below that "
         "the margin it imposes is fitted to noise. The frequency branch shows the same "
         "asymmetry: it moves inclusion by "
         f"{_pc['inclusion']['delta']['d1']:+.1f} points and oil_spot by "
         f"{_pc['oil_spot']['delta']['d1']:+.1f}, and takes back more than that on rolled_pit. "
         "A practitioner deploying either module on a new line should therefore first count "
         "the instances of the classes that matter: on classes with a few dozen boxes the two "
         "modules are, on this evidence, neutral at best.")

    _gc_rows = [["Configuration", "Test mAP50", "Δ vs baseline (pt)", "Paired t", "p",
                 "95% CI (pt)", "Folds won"]]
    for _t, _label in [("base", "Baseline"), ("d1", "+ D1"), ("d3", "+ D3"),
                       ("d1d3", "D1 + D3")]:
        if _t == "base":
            _gc_rows.append([_label, _pm(_t), "—", "—", "—", "—", "—"])
        else:
            _gc_rows.append([_label, _pm(_t), _dl(_t), f"{_o[_t]['t']:.2f}",
                             f"{_o[_t]['p']:.3f}", _ci(_t), _o[_t]["folds_win"]])
    caption("Table 7. Transfer test on GC10-DET under the same protocol as Table 3 "
            "(five folds, 200 epochs, final-epoch weights, no mosaic or random scale). "
            "Δ is the mean paired difference over the folds; the 95% interval is a bootstrap "
            "over the five fold pairs.", above=True)
    three_line_table(_gc_rows, [3.0, 2.9, 2.9, 1.9, 1.5, 2.6, 1.8], font_size=8.2)

    _boxes = {"crease": 74, "crescent_gap": 265, "inclusion": 347, "oil_spot": 569,
              "punching_hole": 329, "rolled_pit": 85, "silk_spot": 884,
              "waist_folding": 143, "water_spot": 354, "welding_line": 512}
    _cls_rows = [["Class", "Boxes", "Baseline", "+ D1", "+ D3", "D1 + D3", "Δ (D1+D3)"]]
    for _c in GC["classes"]:
        _cls_rows.append([
            _c, str(_boxes.get(_c, "—")),
            f"{_pc[_c]['base']:.3f}", f"{_pc[_c]['d1']:.3f}", f"{_pc[_c]['d3']:.3f}",
            f"{_pc[_c]['d1d3']:.3f}", f"{_pc[_c]['delta']['d1d3']:+.1f}"])
    _cls_rows.append(["Mean, 10 classes", "3563",
                      f"{_o['base']['mean']:.3f}", f"{_o['d1']['mean']:.3f}",
                      f"{_o['d3']['mean']:.3f}", f"{_o['d1d3']['mean']:.3f}",
                      _dl("d1d3")])
    _cls_rows.append(["Mean, 9 classes (excl. < 100 boxes)", "3478",
                      f"{_ex['base']:.3f}", f"{_ex['d1']:.3f}", f"{_ex['d3']:.3f}",
                      f"{_ex['d1d3']:.3f}",
                      f"{100 * (_ex['d1d3'] - _ex['base']):+.2f}"])
    caption("Table 8. Per-class AP50 on the GC10-DET test split, averaged over the five folds. "
            "The last two rows average over all ten classes and over the nine classes with at "
            "least one hundred boxes; rolled_pit is the excluded class.", above=True)
    three_line_table(_cls_rows, [4.6, 1.9, 2.1, 2.1, 2.1, 2.1, 2.1], font_size=8.2)

    # 4.10 的负结果：类频率加权原型（方案 B）
    _dw_path = os.path.join(ROOT, "runs", "gc10_cv_stats_d3w.json")
    if os.path.exists(_dw_path):
        DW = _json.load(open(_dw_path, encoding="utf-8"))
        para("One repair suggests itself and does not work, which is worth reporting because it "
             "identifies what the boundary actually is. If the loss on rolled_pit came from an "
             "unreliable prototype polluting the shared embedding, then down-weighting the "
             "rare class inside the contrastive term should recover it. We therefore repeated "
             "the five folds with the prototype loss weighted by class frequency, "
             "w_c ∝ N_c normalised to unit mean (α = 1, i.e. rolled_pit 0.24 and silk_spot "
             "2.53 in the first fold), everything else unchanged. Table 9 gives the result: "
             f"the aggregate falls to {DW['d3w']['mean']:.4f} ({DW['d3w']['delta_pct']:+.2f} "
             f"points, p = {DW['d3w']['p']:.2f}) and rolled_pit falls further, from "
             f"{DW['d3']['rolled_pit_mean']:.3f} to {DW['d3w']['rolled_pit_mean']:.3f} against "
             f"a baseline of {DW['base']['rolled_pit_mean']:.3f}. The only thing the weighting "
             f"buys is stability: the fold-to-fold standard deviation drops from "
             f"{DW['d3']['std'] * 100:.1f} to {DW['d3w']['std'] * 100:.1f} points, the "
             f"tightest of any configuration in this study. Relieving a class of optimisation "
             f"pressure is the wrong treatment for a class that has too little of it: with "
             f"about sixty boxes per fold, rolled_pit needs more signal, not less, and the "
             f"bottleneck is the sample count rather than the weighting of the objective. The "
             f"applicability boundary stated above is therefore not an artefact of a badly "
             f"tuned hyper-parameter, and we report the failed repair rather than the "
             f"uneventful one.")

        _dw_rows = [["Configuration", "Test mAP50", "Δ vs baseline (pt)", "p",
                     "rolled_pit AP50", "Fold SD (pt)"]]
        for _t, _label in [("base", "Baseline"), ("d3", "+ D3"), ("d3w", "+ D3, frequency-weighted")]:
            _row = [_label, f"{DW[_t]['mean']:.4f} ± {DW[_t]['std']:.4f}"]
            if _t == "base":
                _row += ["—", "—"]
            else:
                _row += [f"{DW[_t]['delta_pct']:+.2f}", f"{DW[_t]['p']:.2f}"]
            _row += [f"{DW[_t]['rolled_pit_mean']:.3f}", f"{DW[_t]['std'] * 100:.1f}"]
            _dw_rows.append(_row)
        caption("Table 9. Frequency-weighted prototype loss on GC10-DET: the attempted repair of "
                "the rolled_pit degradation. Weights are w_c ∝ N_c, normalised to unit mean; "
                "all other settings as in Table 7.", above=True)
        three_line_table(_dw_rows, [5.0, 3.2, 2.9, 1.5, 2.6, 2.2], font_size=8.2)
else:
    para("The transfer experiment on GC10-DET is not included in this build because its "
         "summary file is missing.", size=10.5)

# ==================================================================
h1("5. Limitations", 5)
para("The positive evidence comes from one dataset and one detector scale. NEU-DET contains "
     "1800 images of 200×200 pixels, so the geometry of the defects, not only their texture, "
     "is constrained, and its six classes are balanced at 300 images each, a regime that is "
     "favourable to a class-prototype term. The transfer test of Section 4.10 removes part of "
     "this objection and returns a negative answer: on GC10-DET the three configurations do "
     "not differ from the baseline, and the method is retained only on the nine classes with "
     "more than one hundred boxes; reweighting the prototype loss by class frequency, the "
     "obvious repair, makes the rare class worse rather than better (Table 9), which places "
     "the boundary at the sample count rather than at the objective. What remains untested is "
     "therefore not whether the gain "
     "survives a change of dataset but whether it survives a change of class balance at fixed "
     "dataset: GC10-DET confounds the two, and APDDD or full-resolution line-scan images "
     "with balanced classes would separate them. The class-conditional gate is the clearest "
     "gap: in the models reported here it never left its initialisation (Fig. 4), so what "
     "Table 3 evaluates is a fixed per-scale injection of at most 1.7% of the high-frequency "
     "feature. That is a limitation of the evidence, not only of the mechanism — whether "
     "admitting texture conditional on the predicted class would help remains untested, and "
     "the training signal that would open such a gate (a discriminative class estimate at "
     "the point of injection, and a sparsity term weak enough to let it grow) has to be "
     "established before the question can be answered. Its calibration under domain shift, "
     "such as mill-scale colour changes or uneven illumination, is untested for the same "
     "reason. Each fold contributes 360 "
     "test images and the comparisons share the same folds, so the fold-level t-test is the "
     "primary statistic; the image-level bootstrap over the pooled 1800 predictions is "
     "reported alongside it, and the two statistics agree on which configuration differs "
     "from the baseline. What the statistics do not settle is the magnitude: a two-point "
     "aggregate gain is at the resolution limit of a six-class benchmark, and the per-class "
     "movement (six points on rolled-in scale) is where the evidence is concentrated. "
     "Finally, the frequency branch does not pay off on its own. The reason we give for that "
     "(the prototype margin already absorbs the separability it would provide) is an "
     "interpretation rather than a directly observed fact.")

h1("6. Conclusions", 6)
para("A confusion-aware prototype margin is a cheap, interpretable way to recover the "
     "defect classes that shape-dominated detectors miss, and the frequency branch that "
     "motivated it turns out not to be the part that pays off. Under five-fold "
     "cross-validation over all 1800 NEU-DET images, the prototype module (D3) raises "
     f"test mAP50 from {CV.mean('base')} to {CV.mean('d3')} "
     f"({CV.delta_signed('d3')} points, paired t = {CV.t_stat('d3')}, p = {CV.p_val('d3')}, "
     f"image-level 95% CI {CV.ci95('d3')}) and rolled-in-scale AP50 from "
     f"{CV.per_class('base', 'rolled_in_scale')} to {CV.per_class('d3', 'rolled_in_scale')}, "
     f"at zero inference cost. The frequency branch (D1) adds {CV.delta_signed('d1')} points "
     f"on its own ({CV.sig_word('d1')}), and the combination ({CV.mean('d1d3')}) does not "
     "exceed D3. A transfer test on GC10-DET returns null differences for all three "
     "configurations, and after excluding the single class below one hundred boxes the "
     "combination is the only configuration that stays above the baseline (+1.5 points on "
     "the nine-class mean), which places the boundary of the method at scarce within-class "
     "samples rather than at the dataset boundary. What the paper leaves behind, then, is a "
     "mechanism that fires where the defect physics predicts it should, and a per-class "
     "account of what it moves and what it leaves alone. The protocol behind that account "
     "(paired folds, 360 test images per fold, 1800 images predicted exactly once) is strong "
     "enough to expose a null effect instead of hiding it, and the recipe is reproducible "
     "down to the two numerical traps that silently invalidate dual-stream ablations.")

# -------------------- 声明区 --------------------
h1("CRediT authorship contribution statement")
para("Xiaoquan Yi: conceptualisation, methodology, software, validation, formal analysis, "
     "investigation, writing — original draft, writing — review and editing, supervision. "
     "Xianghong Deng: data curation, investigation, validation. "
     "Sichao Zhang: formal analysis, visualisation, writing — review and editing.", size=10.5)

h1("Declaration of competing interest")
para("The authors declare that they have no known competing financial interests or personal "
     "relationships that could have appeared to influence the work reported in this paper.",
     size=10.5)

h1("Data availability")
# TODO(任务9)：仓库/Zenodo DOI 拿到后，把下面 "available from the corresponding
# author on request" 替换为公开仓库链接与 DOI 标识。
para("NEU-DET and GC10-DET are publicly available from Northeastern University and from the "
     "benchmark release of reference [19], respectively; the stratified five-fold splits used "
     "here, the code, configurations and trained weights that reproduce Tables 3–9 are "
     "available from the corresponding author on request.", size=10.5)

h1("Funding")
para("This work was supported in part by the Hunan Provincial Natural Science Foundation of "
     "China (Grant No. 2026JJ80015) and in part by the Scientific Research Project funded by "
     "the Education Department of Hunan Province (Project No. 25B1021).", size=10.5)

h1("Acknowledgements")
para("The authors thank the developers of the Ultralytics framework for the baseline "
     "implementation used in this study.", size=10.5)

# -------------------- 参考文献 --------------------
h1("References")
refs = [
    "K. Song, Y. Yan, A noise robust method based on completed local binary patterns for "
    "hot-rolled steel strip surface defects, Applied Surface Science 285 (2013) 858–864.",
    "Y. He, K. Song, Q. Meng, Y. Yan, An end-to-end steel surface defect detection approach "
    "via fusing multiple hierarchical features, IEEE Transactions on Instrumentation and "
    "Measurement 69 (4) (2020) 1493–1504.",
    "X. Jiang, Y. Cui, Y. Cui, R. Xu, J. Yang, J. Zhou, Optimization algorithm of steel "
    "surface defect detection based on YOLOv8n-SDEC, IEEE Access 12 (2024) 95106–95117.",
    "C. You, H. Kong, Improved steel surface defect detection algorithm based on YOLOv8, "
    "IEEE Access 12 (2024) 99570–99577.",
    "Y. Ni, Q. Wu, X. Zhang, FMR-YOLO: an improved YOLOv8 algorithm for steel surface defect "
    "detection, IET Image Processing 19 (1) (2025) e70009.",
    "S. Fujieda, K. Takayama, T. Hachisuka, Wavelet convolutional neural networks, arXiv "
    "preprint arXiv:1802.08091 (2018).",
    "D. Belila, B. Khaldi, O. Aiadi, Wavelet texture descriptor for steel surface defect "
    "classification, Materials 17 (2024) 5873.",
    "J. Snell, K. Swersky, R. Zemel, Prototypical networks for few-shot learning, in: "
    "Advances in Neural Information Processing Systems 30, 2017.",
    "A. Gretton, O. Bousquet, A. Smola, B. Schölkopf, Measuring statistical dependence with "
    "Hilbert–Schmidt norms, in: Algorithmic Learning Theory, 2005, pp. 63–77.",
    "T.-Y. Lin, P. Dollár, R. Girshick, K. He, B. Hariharan, S. Belongie, Feature pyramid "
    "networks for object detection, in: CVPR, 2017.",
    "K. He, X. Zhang, S. Ren, J. Sun, Deep residual learning for image recognition, in: "
    "CVPR, 2016.",
    "T.-Y. Lin, P. Goyal, R. Girshick, K. He, P. Dollár, Focal loss for dense object "
    "detection, in: ICCV, 2017.",
    "Z. Ge, S. Liu, F. Wang, Z. Li, J. Sun, YOLOX: exceeding YOLO series in 2021, arXiv "
    "preprint arXiv:2107.08430 (2021).",
    "G. Jocher, A. Chaurasia, J. Qiu, Ultralytics YOLOv8, 2023, "
    "https://github.com/ultralytics/ultralytics.",
    "P. Bergmann, M. Fauser, D. Sattlegger, C. Steger, MVTec AD — a comprehensive real-world "
    "dataset for unsupervised anomaly detection, in: CVPR, 2019.",
    "I. Loshchilov, F. Hutter, SGDR: stochastic gradient descent with warm restarts, in: "
    "ICLR, 2017.",
    "D. P. Kingma, J. Ba, Adam: a method for stochastic optimization, in: ICLR, 2015.",
    "J. Deng, W. Dong, R. Socher, L.-J. Li, K. Li, L. Fei-Fei, ImageNet: a large-scale "
    "hierarchical image database, in: CVPR, 2009.",
    "X. Lv, F. Duan, J. Jiang, X. Fu, L. Gan, Deep metallic surface defect detection: the new "
    "benchmark and detection network, Sensors 20 (6) (2020) 1562.",
]
for i, ref in enumerate(refs, 1):
    p = doc.add_paragraph()
    r = p.add_run(f"[{i}] {ref}")
    r.font.size = Pt(9.5)
    r.font.name = "Times New Roman"
    p.paragraph_format.left_indent = Cm(0.8)
    p.paragraph_format.first_line_indent = Cm(-0.8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

try:
    doc.save(OUT)
    print("saved", OUT)
except PermissionError:
    alt = OUT.replace(".docx", "_v2.docx")
    doc.save(alt)
    print("原文件被 Word 占用，已写入", alt)





