"""Diagnostic figure: did the class-conditional gate ever open?

For fold 0 final-epoch weights of D1 and D1+D3, forward the 360 test images and
record, per image: the three per-scale gate values actually used in Eq. (1)
(model._aux["gate"]) and the arg-max class of the auxiliary classifier that
drives them. Also read the learned per-scale scalars alpha and the effective
injection alpha*mean(g).

Writes
  paper/figs/fig7_gate_diag.png
  paper/gate_diag.json      (numbers quoted in Section 3.2 / 4.2 / Limitations)
"""
from __future__ import annotations

import json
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
OUT = ROOT / "paper" / "figs" / "fig7_gate_diag.png"
JSON = ROOT / "paper" / "gate_diag.json"
NAMES = ["crazing", "inclusion", "patches", "pitted_surface", "rolled_in_scale", "scratches"]
SCALES = ["s8", "s16", "s32"]
G_INIT = 2.0 / (1.0 + np.exp(4.0))          # 2*sigmoid(-4.0) = 0.03597


def load(ck_dir: Path, device, nc=6):
    cfg = yaml.safe_load((ck_dir / "cfg_used.yaml").read_text(encoding="utf-8"))
    cfg.setdefault("model", {})
    cfg["model"]["pretrained"] = None
    model = build_model(cfg, nc, device)
    ck = torch.load(ck_dir / "last.pt", map_location="cpu", weights_only=False)
    model.load_state_dict(ck["model"], strict=False)
    model.eval()
    return model, cfg


@torch.no_grad()
def probe(model, loader, device, nc=6):
    gate = np.zeros((nc, 3))
    cnt = np.zeros(nc)
    hit = 0
    total = 0
    conf = []
    for batch in loader:
        imgs = batch["img"].to(device)
        out = model(imgs)
        aux = out[1]
        g = aux["gate"].float().cpu().numpy()
        prob = torch.softmax(aux["prob"].float(), 1).cpu().numpy()
        p = prob.argmax(1)
        cls = batch["cls"].numpy()
        bidx = batch["batch_idx"].numpy()
        for b in range(imgs.shape[0]):
            m = bidx == b
            if not m.any():
                continue
            c = int(cls[m][0])
            gate[c] += g[b]
            cnt[c] += 1
            hit += int(p[b] == c)
            total += 1
            conf.append(prob[b].max())
    return gate / np.maximum(cnt[:, None], 1), hit / max(total, 1), float(np.mean(conf)), int(total)


def main():
    device = _resolve_device("0")
    cfg_ref = yaml.safe_load((ROOT / "runs/cv_f0_d1/cfg_used.yaml").read_text(encoding="utf-8"))
    root = ROOT / cfg_ref["data"]["root"]
    _, loader = build_loader(root, "test", 640, 6, 16, 0, shuffle=False, mosaic=0.0)

    rec = {"gate_init": G_INIT, "runs": {}}
    for tag in ("cv_f0_d1", "cv_f0_d1d3"):
        model, _ = load(ROOT / "runs" / tag, device)
        gate, acc, conf, n = probe(model, loader, device)
        alpha = model.alpha.detach().cpu().numpy().tolist()
        eff = (gate * np.array(alpha)[None, :]).mean(0)
        rec["runs"][tag] = {
            "gate_per_class": gate.round(4).tolist(),
            "gate_mean": float(gate.mean()),
            "gate_std": float(gate.std()),
            "gate_min": float(gate.min()),
            "gate_max": float(gate.max()),
            "aux_top1": acc,
            "aux_mean_conf": conf,
            "n_images": n,
            "alpha": alpha,
            "effective_injection": eff.round(4).tolist(),
        }
        print(tag, "gate mean %.4f std %.5f range [%.4f, %.4f]" %
              (gate.mean(), gate.std(), gate.min(), gate.max()))
        print("   aux top-1 %.3f (chance %.3f), mean max-prob %.3f" % (acc, 1 / 6, conf))
        print("   alpha", np.round(alpha, 3), " eff alpha*g", np.round(eff, 4))
        del model
        torch.cuda.empty_cache()

    JSON.write_text(json.dumps(rec, indent=2), encoding="utf-8")

    # ---------------- figure ----------------
    d1, d13 = rec["runs"]["cv_f0_d1"], rec["runs"]["cv_f0_d1d3"]
    fig, axes = plt.subplots(1, 3, figsize=(15.2, 4.2), constrained_layout=True,
                             gridspec_kw={"width_ratios": [1.55, 1.0, 0.85]})

    # (a) per-class gate, three scales, both configurations, init line
    ax = axes[0]
    x = np.arange(3)
    w = 0.38
    for k, (d, lab, hatch) in enumerate([(d1, "D1", None), (d13, "D1 + D3", "///")]):
        vals = np.array(d["gate_per_class"])
        ax.bar(x + (k - 0.5) * w, vals.mean(0), w, label=f"{lab} (mean over 6 classes)",
               color="#3b6ea5" if k == 0 else "#b45252", edgecolor="black", linewidth=0.6,
               hatch=hatch, yerr=vals.std(0), capsize=3,
               error_kw={"elinewidth": 0.8, "ecolor": "black"})
    ax.axhline(G_INIT, color="black", linestyle="--", linewidth=1.0)
    ax.text(2.42, G_INIT + 0.012, "initialisation 0.036", ha="right", fontsize=9)
    ax.set_xticks(x, [f"stride {s[1:]}" for s in SCALES])
    ax.set_ylabel(r"gate value $2\sigma(W_i c+b_i)$")
    ax.set_ylim(0, 0.30)
    ax.set_title("(a) The gate never leaves its initialisation", fontsize=11)
    ax.legend(fontsize=8.5, loc="upper left")

    # (b) what actually carries the injection: alpha
    ax = axes[1]
    for k, (d, lab, col, hatch) in enumerate([(d1, "D1", "#3b6ea5", None),
                                              (d13, "D1 + D3", "#b45252", "///")]):
        a = np.array(d["alpha"])
        e = np.array(d["effective_injection"])
        ax.bar(x + (k - 0.5) * w + 0.19, a, 0.17, label=fr"$\alpha$ ({lab})", color=col,
               edgecolor="black", linewidth=0.6, hatch=hatch)
        ax.bar(x + (k - 0.5) * w - 0.19, e, 0.17, label=fr"$\alpha\cdot g$ ({lab})",
               color="white", edgecolor=col, linewidth=1.1, hatch=hatch)
    ax.axhline(0.1, color="grey", linestyle=":", linewidth=0.9)
    ax.text(-0.42, 0.106, r"$\alpha$ init 0.1", ha="left", fontsize=8.5, color="dimgrey")
    ax.set_xticks(x, [f"stride {s[1:]}" for s in SCALES])
    ax.set_ylabel("value")
    ax.set_title(r"(b) Adaptation goes into $\alpha$, not the gate", fontsize=11)
    ax.legend(fontsize=7.8, ncol=2, loc="upper left", framealpha=0.9)

    # (c) auxiliary classifier quality
    ax = axes[2]
    accs = [d1["aux_top1"], d13["aux_top1"]]
    ax.bar([0, 1], accs, 0.55, color=["#3b6ea5", "#b45252"], edgecolor="black", linewidth=0.6)
    ax.axhline(1 / 6, color="black", linestyle="--", linewidth=1.0)
    ax.text(-0.42, 1 / 6 + 0.007, "chance 1/6", ha="left", fontsize=8.5)
    for i, v in enumerate(accs):
        ax.text(i, v + 0.010, f"{v * 100:.1f}%", ha="center", fontsize=9)
    ax.set_xticks([0, 1], ["D1", "D1 + D3"])
    ax.set_ylim(0, 0.30)
    ax.set_ylabel("top-1 accuracy of $c$")
    ax.set_title("(c) Gate input is not discriminative", fontsize=11)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=300, bbox_inches="tight")
    print("saved", OUT)


if __name__ == "__main__":
    main()
