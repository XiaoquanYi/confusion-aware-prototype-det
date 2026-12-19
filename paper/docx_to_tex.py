"""把 Manuscript_Measurement_D1D3.docx 转成 Elsevier elsarticle LaTeX 源。

设计原则：
  * 不改写正文文字，只做排版层面的转换（段落/标题/表/图/公式/参考文献）；
  * 五条编号公式用 amsmath 重写为真正的数学环境（源 docx 里是纯文本线性式）；
  * 用 XeLaTeX 编译，Unicode 符号（σ α τ × ≤ − 等）交给字体处理。

用法：python paper/docx_to_tex.py [--docx PATH] [--out DIR]
输出：<out>/manuscript.tex 与 <out>/figs/*.png
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parent.parent
FIGS = {  # 图号 -> 文件（docx 里图与 caption 相邻，按 caption 号绑定，避免顺序错位）
    1: "fig1_architecture.png",
    2: "fig2_motivation.png",
    3: "fig3_seeds.png",
    4: "fig4_per_class.png",
}

TITLE = ("Confusion-aware prototype regularization for hot-rolled strip steel "
         "surface defect detection: an inference-free training objective with a "
         "frequency-stream ablation")

# 正文里的行内数学片段 -> LaTeX。按长度降序替换，避免短串抢先命中。
INLINE = [
    ("x − G(x)", r"$x-G(x)$"),
    ("x_s = G * x", r"$x_{s}=G*x$"),
    ("x_s + x_h = x", r"$x_{s}+x_{h}=x$"),
    ("R^{C×128}", r"$\mathbb{R}^{C\times128}$"),
    ("R^512", r"$\mathbb{R}^{512}$"),
    ("H_8, H_16 and H_32", r"$H_{8}$, $H_{16}$ and $H_{32}$"),
    ("h_s and h_h", r"$h_{s}$ and $h_{h}$"),
    ("z_0", r"$z_{0}$"),
    ("x_s", r"$x_{s}$"),
    ("x_h", r"$x_{h}$"),
    ("h_s", r"$h_{s}$"),
    ("h_h", r"$h_{h}$"),
    ("H_8", r"$H_{8}$"),
    ("H_16", r"$H_{16}$"),
    ("H_32", r"$H_{32}$"),
    ("F_i'", r"$F_{i}'$"),
    ("F_i", r"$F_{i}$"),
    ("α_i", r"$\alpha_{i}$"),
    ("g_i(c)", r"$g_{i}(c)$"),
    ("g_i", r"$g_{i}$"),
    ("W_i c + b_i", r"$W_{i}c+b_{i}$"),
    ("p_c", r"$p_{c}$"),
    ("m_c", r"$m_{c}$"),
    ("L_HSIC", r"$L_{\mathrm{HSIC}}$"),
    ("L_proto", r"$L_{\mathrm{proto}}$"),
    ("L_aux", r"$L_{\mathrm{aux}}$"),
    ("L_det", r"$L_{\mathrm{det}}$"),
    ("HSIC_k", r"$\mathrm{HSIC}_{k}$"),
    ("(P ∈ R^{C×128})", r"($P\in\mathbb{R}^{C\times128}$)"),
    ("5×5", r"$5\times5$"),
    ("10^-8", r"$10^{-8}$"),
    ("10^-4", r"$10^{-4}$"),
    ("5×10^-4", r"$5\times10^{-4}$"),
    ("σ = 1.2", r"$\sigma=1.2$"),
    ("α = 1", r"$\alpha=1$"),
    ("τ = 0.07", r"$\tau=0.07$"),
    ("β = 0.5", r"$\beta=0.5$"),
    ("ε = 10", r"$\varepsilon=10$"),
    ("g ≈ 0.036", r"$g\approx0.036$"),
]

# 五条编号公式（源 docx 为居中的纯文本行）
EQUATIONS = {
    "(1)": r"""\begin{equation}
F_{i}' = F_{i} + \alpha_{i}\, g_{i}(c)\, H_{i},
\label{eq:inject}
\end{equation}""",
    "(2)": r"""\begin{equation}
L_{\mathrm{HSIC}} = \sqrt{\mathrm{HSIC}_{k}(h_{s}, h_{h}) + \varepsilon},
\label{eq:hsic}
\end{equation}""",
    "(3)": r"""\begin{equation}
L_{\mathrm{proto}} = -\frac{1}{|\mathcal{M}|}\sum_{(b,c)\in\mathcal{M}}
\log \operatorname{softmax}_{c}\!\left(\frac{z_{b}\cdot p_{c}}{\tau}\right),
\qquad \tau = 0.07,
\label{eq:proto}
\end{equation}""",
    "(4)": r"""\begin{equation}
m_{c} = \beta \max_{k\neq c} \cos(p_{c}, p_{k}), \qquad \beta = 0.5,
\label{eq:margin}
\end{equation}""",
    "(5)": r"""\begin{equation}
L = L_{\mathrm{det}} + 0.5\,L_{\mathrm{HSIC}} + 0.5\,L_{\mathrm{proto}}
+ 0.2\,L_{\mathrm{aux}} + 0.01 \operatorname{mean}_{i}\, g_{i},
\label{eq:total}
\end{equation}""",
}

HEADINGS_EXTRA = {"CRediT authorship contribution statement", "Declaration of competing interest",
                  "Data availability", "Acknowledgements", "References"}


def esc(text: str) -> str:
    """转义 LaTeX 特殊字符（行内数学已提前占位，不含这些字符）。"""
    out = (text.replace("\\", r"\textbackslash{}")
               .replace("&", r"\&").replace("%", r"\%").replace("#", r"\#")
               .replace("$", r"\$").replace("_", r"\_").replace("{", r"\{")
               .replace("}", r"\}").replace("~", r"\textasciitilde{}")
               .replace("^", r"\textasciicircum{}"))
    # 常见 Unicode 符号直接交给字体（XeLaTeX）
    return out


def inline(text: str) -> str:
    """先替换行内数学，再转义剩余部分。"""
    tokens: list[tuple[str, str]] = []
    for src, rep in INLINE:
        if src in text:
            key = f"\x00{len(tokens)}\x00"
            tokens.append((key, rep))
            text = text.replace(src, key)
    text = esc(text)
    for key, rep in tokens:
        text = text.replace(esc(key) if False else key, rep)
    return text


def classify(p: Paragraph) -> str:
    text = p.text.strip()
    if p._p.xpath('.//*[local-name()="blip"]') or p._p.xpath('.//*[local-name()="drawing"]'):
        return "figure"
    if not text:
        return "skip"
    m = re.search(r"\((\d)\)\s*$", text)
    if m and f"({m.group(1)})" in EQUATIONS and p.alignment is not None \
            and int(p.alignment) == 1:            # CENTER
        return "equation"
    run = p.runs[0] if p.runs else None
    size = run.font.size.pt if (run is not None and run.font.size) else None
    bold = bool(run.bold) if run is not None else False
    if size and abs(size - 9.5) < 0.01 and (text.startswith("Table ") or text.startswith("Fig. ")):
        return "caption"
    if bold and size and size >= 11.4 and text not in ("Highlights",):
        if re.match(r"^\d+\.\d*\s", text) or text in HEADINGS_EXTRA or text == "Abstract":
            return "heading"
    return "body"


def table_tex(tbl: Table) -> str:
    rows = []
    for r in tbl.rows:
        cells = []
        for c in r.cells:
            cells.append(inline(c.text.strip().replace("\n", " ")))
        if cells:
            rows.append(cells)
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    spec = "@{}l" + "c" * (ncol - 1) + "@{}"
    body = []
    for i, r in enumerate(rows):
        if i == 1:
            body.append(r"\midrule")
        body.append(" & ".join(r) + r" \\")
    return ("\\begin{tabular}{" + spec + "}\n\\toprule\n"
            + "\n".join(body) + "\n\\bottomrule\n\\end{tabular}")


def convert(docx_path: Path, out_dir: Path) -> Path:
    doc = Document(str(docx_path))
    body = doc.element.body
    out: list[str] = []
    abstract_paras: list[str] = []
    keywords = ""
    fig_i = 0
    tbl_i = 0
    mode = "front"
    pending_table_caption = None

    for child in body.iterchildren():
        if child.tag.endswith("}tbl"):
            tbl = Table(child, doc)
            tex = table_tex(tbl)
            cap = pending_table_caption or f"Table {tbl_i}."
            pending_table_caption = None
            out.append("\\begin{table}[htbp]\n\\centering\n\\small\n"
                       f"\\caption{{{cap}}}\n"
                       "\\resizebox{\\textwidth}{!}{%\n" + tex + "}\n\\end{table}\n")
            tbl_i += 1
            continue
        if not child.tag.endswith("}p"):
            continue

        p = Paragraph(child, doc)
        kind = classify(p)
        text = p.text.strip()

        if kind == "skip":
            continue

        if kind == "heading":
            if text == "Abstract":
                mode = "abstract"
                continue
            if text == "Highlights":
                mode = "highlights"      # 单独文件交付，正文跳过
                continue
            if mode in ("front", "highlights"):
                continue
            if text == "References":
                out.append("\\section*{References}\n")
                mode = "refs"
                continue
            m = re.match(r"^(\d+)\.(\d*)\s+(.*)$", text)
            if m:
                sec, sub, name = m.groups()
                if sub:
                    out.append(f"\\subsection{{{name}}}\n")
                else:
                    out.append(f"\\section{{{name}}}\n")
            else:
                out.append(f"\\section*{{{text}}}\n")
            continue

        if kind == "caption":
            if text.startswith("Table "):
                pending_table_caption = re.sub(r"^Table\s*\d+\.\s*", "", inline(text))
                continue
            out.append(f"\\captionof{{figure}}{{{inline(text)}}}\n") if False else None
            out.append(f"% FIGCAP {inline(text)}\n")
            continue

        if kind == "figure":
            out.append("\\includegraphics[width=\\textwidth]{figs/@@FIG@@}\n")
            continue

        if kind == "equation":
            m = re.search(r"\((\d)\)\s*$", text)
            out.append(EQUATIONS[f"({m.group(1)})"] + "\n")
            continue

        if mode in ("front", "highlights") and kind != "heading":
            continue

        if mode == "abstract":
            if text.startswith("Keywords"):
                keywords = text.split(":", 1)[1].strip().rstrip(".")
                mode = "body"
                continue
            abstract_paras.append(inline(text))
            continue

        out.append(inline(text) + "\n\n")

    # ---- 组装 ----
    tex_body = "".join(out)

    # 图片连同其下方的 caption 合并成 figure 环境
    def wrap_figures(s: str) -> str:
        lines = s.split("\n")
        res, i = [], 0
        while i < len(lines):
            ln = lines[i]
            if ln.startswith("\\includegraphics"):
                cap, fname = "", FIGS[1]
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                if j < len(lines) and lines[j].startswith("% FIGCAP "):
                    cap = lines[j][len("% FIGCAP "):]
                    m = re.match(r"Fig\.\s*(\d+)", cap)
                    if m and int(m.group(1)) in FIGS:
                        fname = FIGS[int(m.group(1))]
                    cap = re.sub(r"^Fig\.\s*\d+\.\s*", "", cap)   # 编号交给 LaTeX
                    i = j
                img = ln.replace("@@FIG@@", fname)
                res.append("\\begin{figure}[htbp]\n\\centering\n" + img + "\n"
                           + (f"\\caption{{{cap}}}\n" if cap else "")
                           + "\\end{figure}\n")
            elif not ln.startswith("% FIGCAP "):
                res.append(ln)
            i += 1
        return "\n".join(res)

    tex_body = wrap_figures(tex_body)
    tex_body = "\n".join(l for l in tex_body.split("\n") if not l.startswith("% FIGCAP "))

    front = rf"""%% Elsevier elsarticle —— 用 XeLaTeX 编译（Unicode 符号依赖字体）
%% xelatex manuscript.tex && xelatex manuscript.tex
\documentclass[5p,times,twocolumn]{{elsarticle}}
\usepackage{{amsmath,amssymb}}
\usepackage{{graphicx,booktabs,array}}
\usepackage{{fontspec}}
\usepackage{{unicode-math}}
\setmainfont{{Times New Roman}}
\setsansfont{{Arial}}
\setmathfont{{Cambria Math}}
\usepackage[margin=2.5cm]{{geometry}}
\usepackage{{caption}}
\captionsetup{{font=small,labelfont=bf}}

\journal{{Measurement}}

\begin{{document}}

\begin{{frontmatter}}

\title{{{TITLE}}}

\author[a]{{Xiaoquan Yi\corref{{cor1}}}}
\cortext[cor1]{{Corresponding author.}}
\address[a]{{Hunan Mechanical \& Electrical Polytechnic, Changsha 410151, Hunan, China}}
\ead{{1944861045@qq.com}}

\begin{{abstract}}
"""
    abstract = " ".join(abstract_paras)
    tw = len(abstract.split())
    if tw > 250:
        print(f"[warn] abstract = {tw} words (>250, Elsevier limit)")

    tail = rf"""
\end{{abstract}}

\begin{{keyword}}
{keywords}
\end{{keyword}}

\end{{frontmatter}}

\maketitle

"""
    refs_start = tex_body.find("\\section*{References}")
    main, refs = (tex_body[:refs_start], tex_body[refs_start:]) if refs_start > 0 else (tex_body, "")

    # 参考文献：正文里的条目段落 -> thebibliography
    ref_items = re.findall(r"^\[(\d+)\]\s*(.+)$", refs, flags=re.M)
    bib = ["\\begin{thebibliography}{99}"]
    for num, item in ref_items:
        bib.append(f"\\bibitem{{ref{num}}} {item.strip()}")
    bib.append("\\end{thebibliography}\n")

    tex = front + abstract + tail + main + "\n" + "\n".join(bib) + "\n\\end{document}\n"

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "figs").mkdir(exist_ok=True)
    for f in FIGS.values():
        src = ROOT / "paper" / "figs" / f
        if src.exists():
            shutil.copy2(src, out_dir / "figs" / f)
    dst = out_dir / "manuscript.tex"
    dst.write_text(tex, encoding="utf-8")
    print("saved", dst, len(tex), "chars,", tex.count("\\begin{table}"), "tables,",
          tex.count("\\begin{figure}"), "figures,", tex.count("\\begin{equation}"), "equations")
    return dst


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default=str(Path(os.path.dirname(ROOT))
                                          / "Manuscript_Measurement_D1D3.docx"))
    ap.add_argument("--out", default=str(ROOT / "paper" / "submission"))
    a = ap.parse_args()
    convert(Path(a.docx), Path(a.out))
