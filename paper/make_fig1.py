"""生成 Fig.1 方法总览图（英文标注，期刊风格）。"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import os

plt.rcParams["font.family"] = "DejaVu Sans"

FIG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "paper", "figs")
os.makedirs(FIG_DIR, exist_ok=True)

C_IN = "#e8eef7"; C_SEM = "#dcefdc"; C_HF = "#fde9d9"; C_GATE = "#f2e2f4"
C_HEAD = "#e2e2e2"; C_D3 = "#e6f0fa"; C_LOSS = "#fff6cc"; C_FUSE = "#f7f2e7"


def box(ax, x, y, w, h, text, fc, fs=6.6, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                                fc=fc, ec="#4a4a4a", lw=0.8))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.6)


def arrow(ax, p1, p2, color="#3a3a3a", lw=0.9, ls="-", style="-|>"):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=7,
                                 color=color, lw=lw, linestyle=ls, shrinkA=2, shrinkB=2))


fig, ax = plt.subplots(figsize=(7.3, 3.6), dpi=320)
ax.set_xlim(0, 128); ax.set_ylim(0, 52); ax.axis("off")

ax.text(1, 49.5, "Frequency–semantic decoupled dual-stream with per-scale residual injection",
        fontsize=8.0, fontweight="bold", ha="left")

box(ax, 1, 26, 9.5, 10, "Input\n640×640", C_IN)
box(ax, 14, 32, 12, 7, "Gaussian\nlow-pass", C_IN)
box(ax, 14, 23, 12, 7, "High-pass\nx − G(x)", C_HF)
box(ax, 29.5, 30, 18, 12, "YOLOv8s\nbackbone+neck\n(semantic)", C_SEM)
box(ax, 29.5, 19, 18, 8, "HF branch\ns8 / s16 / s32", C_HF)
box(ax, 24.0, 5.5, 28, 8, "gate$_i$(c), g$\\approx$0.036\nnever activates (Sec. 4.4)", C_GATE)
box(ax, 52, 28, 15, 10, "Fusion\nF$_i$+α$_i$·g$_i$·H$_i$", C_FUSE)
box(ax, 71, 31, 13, 7, "Detect head\nbox/cls/dfl", C_HEAD)
box(ax, 71, 15, 13, 8, "Pool P3\n512-d", C_D3)
box(ax, 90, 30, 16, 8, "Prototype bank\nEMA, 6 classes", C_D3)
box(ax, 90, 18, 16, 8, "Aux cosine clf\nmargin m$_c$", C_D3)
box(ax, 90, 3.5, 16, 8, "Training losses\nHSIC/proto/aux", C_LOSS)

arrow(ax, (10.5, 32.5), (14, 35))
arrow(ax, (10.5, 29.5), (14, 26.5))
arrow(ax, (26, 35.5), (29.5, 37))
arrow(ax, (26, 26.5), (29.5, 23))
arrow(ax, (38.5, 30), (38.5, 13.5), ls="--", lw=0.8, style="-")
arrow(ax, (47.5, 36), (52, 34))
arrow(ax, (47.5, 23), (52, 29.5))
arrow(ax, (38.5, 13.5), (52, 28), color="#8e44ad", lw=0.9)
arrow(ax, (67, 33), (71, 34))
arrow(ax, (67, 30), (71, 20), ls=":", lw=0.8)
arrow(ax, (84, 19), (90, 32))
arrow(ax, (84, 18.5), (90, 22))
arrow(ax, (98, 18), (98, 11.5), ls="--", lw=0.8)
arrow(ax, (77.5, 31), (98, 11.5), ls=":", lw=0.7)

ax.text(1, 1.0, "Inference keeps the semantic stream plus three scaled HF features; the gate adds nothing:  +0.10 M parameters, +0.69 GFLOPs",
        fontsize=6.8, style="italic", color="#444444")

fig.savefig(os.path.join(FIG_DIR, "fig1_architecture.png"), bbox_inches="tight", facecolor="white")
print("saved")

