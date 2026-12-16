"""
Fig.3 = 每折 test mAP50 散点；Fig.4 = 逐类 AP50（5 折 mean±std，test）。
数据源：runs/cv_f<k>_<tag>/report/metrics.json（5 折交叉验证）。

用法：python paper/make_fig3_4.py
"""
import glob
import json
import os
import re
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "paper", "figs")
os.makedirs(FIG, exist_ok=True)
RUN = os.path.join(ROOT, "runs")

TAGS = [("base", "Baseline", "#9aa5b1"), ("d1", "+D1", "#4c72b0"),
        ("d3", "+D3", "#dd8452"), ("d1d3", "D1+D3", "#55a868")]
CLASS_TAG = ["Cr", "In", "Pa", "PS", "RS", "Sc"]


def load(tag):
    """返回 {fold: metrics}。"""
    out = {}
    for p in sorted(glob.glob(os.path.join(RUN, f"cv_f*_{tag}", "report", os.environ.get("CV_REPORT", "metrics_last.json")))):
        m = re.search(r"cv_f(\d+)_", p.replace("\\", "/"))
        if m:
            out[int(m.group(1))] = json.load(open(p, encoding="utf-8"))
    return out


plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.linewidth"] = 0.8

data = {t: load(t) for t, _, _ in TAGS}
nfold = max(len(v) for v in data.values())
allv = [m["test"]["mAP50"] for v in data.values() for m in v.values()]
lo, hi = min(allv) - 0.02, max(allv) + 0.02

# ---------------- Fig.3 每折 -----------------
fig, ax = plt.subplots(figsize=(6.4, 3.0), dpi=320)
for i, (t, lab, c) in enumerate(TAGS):
    folds = sorted(data[t])
    v = [data[t][k]["test"]["mAP50"] for k in folds]
    ax.scatter([i] * len(v), v, s=26, color=c, zorder=3, label=lab)
    if v:
        ax.hlines(st.mean(v), i - 0.24, i + 0.24, color=c, lw=2.2, zorder=4)
ax.axhline(st.mean([m["test"]["mAP50"] for m in data["base"].values()]),
           ls=":", lw=0.9, color="#666666")
ax.set_xticks(range(len(TAGS)))
ax.set_xticklabels([f"{lab}\n(n={len(data[t])})" for t, lab, _ in TAGS], fontsize=8.5)
ax.set_xlim(-0.5, len(TAGS) - 0.5)
ax.set_ylim(lo, hi)
ax.set_ylabel("test mAP$_{50}$", fontsize=9)
ax.tick_params(labelsize=8)
ax.grid(axis="y", ls=":", lw=0.5, color="#cccccc")
ax.set_axisbelow(True)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig3_seeds.png"), bbox_inches="tight", facecolor="white")
print(f"saved fig3_seeds.png ({nfold} folds)")

# ---------------- Fig.4 逐类 (test) ----------------
fig, ax = plt.subplots(figsize=(6.8, 3.0), dpi=320)
x = np.arange(len(CLASS_TAG))
w = 0.19
for i, (t, lab, c) in enumerate(TAGS):
    vals = np.array([m["test"]["ap50_per_class"] for m in data[t].values()])
    mean = vals.mean(axis=0)
    std = vals.std(axis=0, ddof=1) if len(vals) > 1 else np.zeros_like(mean)
    ax.bar(x + (i - 1.5) * w, mean, w, yerr=std, label=lab, color=c, edgecolor="white",
           lw=0.4, error_kw={"lw": 0.7, "capsize": 1.6, "capthick": 0.7})
ax.set_xticks(x)
ax.set_xticklabels(CLASS_TAG, fontsize=8)
ax.set_ylabel("AP$_{50}$ (test)", fontsize=8)
ax.set_ylim(0.15, 1.05)
ax.tick_params(labelsize=7)
ax.grid(axis="y", ls=":", lw=0.5, color="#cccccc")
ax.set_axisbelow(True)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.legend(fontsize=7, ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.12))
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig4_per_class.png"), bbox_inches="tight", facecolor="white")
print(f"saved fig4_per_class.png ({nfold} folds, mean±std)")

