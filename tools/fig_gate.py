"""图：类条件门控响应（class-conditional gate response）。

在 fold0 测试集（360 幅）上做一次前向，读取门控模块输出的逐尺度门控值
g_i(c) = 2σ(W_i c + b_i)，按真实类别求均值，得到 6 类 × 3 尺度 的响应热图。
分别统计 D1 与 D1+D3 两个最终权重（末轮），用于验证 3.2 节的定性描述。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
import yaml

from data.dataset import build_loader
from engine.train import build_model, _resolve_device

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "paper" / "figs" / "fig5_gate.png"
NAMES = ["crazing", "inclusion", "patches", "pitted_surface", "rolled_in_scale", "scratches"]
SCALES = ["s8", "s16", "s32"]


def load(ck_dir: Path, device):
    cfg = yaml.safe_load((ck_dir / "cfg_used.yaml").read_text(encoding="utf-8"))
    cfg.setdefault("model", {})
    cfg["model"]["pretrained"] = None          # 不再需要 ImageNet/COCO 初始化
    model = build_model(cfg, cfg["data"]["nc"], device)
    ck = torch.load(ck_dir / "last.pt", map_location="cpu", weights_only=False)
    model.load_state_dict(ck["model"], strict=False)
    model.eval()
    return model, cfg


@torch.no_grad()
def gate_by_gt(model, loader, device, nc=6):
    acc = np.zeros((nc, 3))
    cnt = np.zeros(nc)
    pred_acc = np.zeros((nc, nc))
    for batch in loader:
        imgs = batch["img"].to(device)
        out = model(imgs)
        aux = out[1]
        g = aux["gate"].float().cpu().numpy()          # (B,3)
        p = aux["prob"].argmax(1).cpu().numpy()
        cls = batch["cls"].numpy()
        bidx = batch["batch_idx"].numpy()
        for b in range(imgs.shape[0]):
            m = bidx == b
            if not m.any():
                continue
            c = int(cls[m][0])
            acc[c] += g[b]
            cnt[c] += 1
            pred_acc[c, int(p[b])] += 1
    return acc / np.maximum(cnt[:, None], 1), cnt, pred_acc


def main():
    device = _resolve_device("0")
    cfg_d1 = yaml.safe_load((ROOT / "runs/cv_f0_d1/cfg_used.yaml").read_text(encoding="utf-8"))
    root = ROOT / cfg_d1["data"]["root"]
    _, loader = build_loader(root, "test", 640, 6, 16, 0, shuffle=False, mosaic=0.0)

    mats, counts = [], None
    for ck in ("cv_f0_d1", "cv_f0_d1d3"):
        model, _ = load(ROOT / "runs" / ck, device)
        m, counts, pred = gate_by_gt(model, loader, device)
        mats.append(m)
        print(ck, "gate per class:\n", np.round(m, 3))
        print(ck, "aux argmax == GT 占比: %.3f" % ((pred.argmax(1) == np.arange(6)).mean()))
        del model
        torch.cuda.empty_cache()

    fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.4), constrained_layout=True)
    vmax = max(m.max() for m in mats) * 1.15
    for ax, mat, title in zip(axes, mats,
                              ["D1 (fold 0)", "D1 + D3 (fold 0)"]):
        im = ax.imshow(mat, cmap="magma", vmin=0, vmax=vmax, aspect="auto")
        for i in range(mat.shape[0]):
            for j in range(mat.shape[1]):
                v = mat[i, j]
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=10,
                        color="white" if v < vmax * 0.62 else "black")
        ax.set_xticks(range(3), SCALES)
        ax.set_yticks(range(6), NAMES)
        ax.set_xlabel("injection scale")
        ax.set_title(title, fontsize=11)
        ax.set_xticks(np.arange(-0.5, 3, 1), minor=True)
        ax.set_yticks(np.arange(-0.5, 6, 1), minor=True)
        ax.grid(which="minor", color="white", linewidth=0.8)
        ax.tick_params(which="minor", length=0)
    axes[0].set_ylabel("ground-truth class")
    cb = fig.colorbar(im, ax=axes, fraction=0.03, pad=0.02)
    cb.set_label("mean gate $g_i(c)$ (0-2)")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=300, bbox_inches="tight")
    print("saved", OUT, os.path.getsize(OUT))


if __name__ == "__main__":
    main()
