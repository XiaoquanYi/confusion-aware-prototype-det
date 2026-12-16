"""把已有分析图拼成期刊用的多面板图 (Fig.2 动机证据 / Fig.3 混淆矩阵)。"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "paper", "figs")
os.makedirs(FIG, exist_ok=True)
RUN = os.path.join(ROOT, "runs")


def compose(paths, out, pad=14, bg="white", heights=None):
    ims = [Image.open(p).convert("RGB") for p in paths]
    if heights:
        ims = [im.resize((int(im.width * h / im.height), h), Image.LANCZOS) for im, h in zip(ims, heights)]
    else:
        h = max(i.height for i in ims)
        ims = [i.resize((int(i.width * h / i.height), h), Image.LANCZOS) for i in ims]
    w = sum(i.width for i in ims) + pad * (len(ims) - 1)
    canvas = Image.new("RGB", (w, max(i.height for i in ims)), bg)
    x = 0
    for im in ims:
        canvas.paste(im, (x, 0))
        x += im.width + pad
    canvas.save(out, dpi=(320, 320))
    print("saved", out, canvas.size)


compose([os.path.join(RUN, "stats_neu", "stats_radial_spectrum.png"),
         os.path.join(RUN, "stats_neu", "stats_spectrum_ratio.png"),
         os.path.join(RUN, "stats_neu", "stats_spectrum_similarity.png")],
        os.path.join(FIG, "fig2_motivation.png"), heights=[1100, 1100, 1100])

compose([os.path.join(RUN, "base100", "report", "fig_confusion.png"),
         os.path.join(RUN, "d1d3_neu", "report", "fig_confusion.png")],
        os.path.join(FIG, "fig3_confusion.png"), heights=[1500, 1500])

# 逐类对比柱图（自绘，用真实数字）
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

names = ["Cr", "In", "Pa", "PS", "RS", "Sc"]
base = [0.318, 0.761, 0.885, 0.828, 0.531, 0.853]
d1 = [0.406, 0.811, 0.895, 0.803, 0.590, 0.859]
d3 = [0.271, 0.809, 0.879, 0.797, 0.570, 0.860]
d13 = [0.333, 0.809, 0.908, 0.786, 0.600, 0.864]

plt.rcParams["font.family"] = "DejaVu Sans"
fig, ax = plt.subplots(figsize=(6.6, 3.0), dpi=320)
x = np.arange(len(names))
w = 0.19
for i, (vals, lab, c) in enumerate([(base, "Baseline", "#9aa5b1"), (d1, "+D1", "#4c72b0"),
                                   (d3, "+D3", "#dd8452"), (d13, "D1+D3", "#55a868")]):
    ax.bar(x + (i - 1.5) * w, vals, w, label=lab, color=c, edgecolor="white", lw=0.4)
ax.set_xticks(x)
ax.set_xticklabels(names, fontsize=8)
ax.set_ylabel("AP$_{50}$ (val)", fontsize=8)
ax.set_ylim(0.2, 1.0)
ax.tick_params(labelsize=7)
ax.grid(axis="y", ls=":", lw=0.5, color="#cccccc")
ax.set_axisbelow(True)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.legend(fontsize=7, ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.12))
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig4_per_class.png"), bbox_inches="tight", facecolor="white")
print("saved fig4")
