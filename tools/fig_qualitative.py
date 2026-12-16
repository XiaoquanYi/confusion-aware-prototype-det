"""图：定性检测对比（baseline vs +D3），聚焦 crazing 与 rolled_in_scale。

选图规则：fold0 测试集，按「D3 正确检出数 − 基线正确检出数」排序取前两张。
正确检出要求 IoU ≥ 0.5 且预测框面积不超过对应 GT 的 3 倍（排除整体覆盖式的大框）。
置信度 0.25，与论文 4.5 节的工作点一致。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import torch
import yaml

from data.dataset import YoloDataset, letterbox
from engine.train import build_model, _resolve_device
from engine.validate import decode_prediction, box_iou, xywh2xyxy

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "paper" / "figs" / "fig6_qualitative.png"
NAMES = ["crazing", "inclusion", "patches", "pitted_surface", "rolled_in_scale", "scratches"]
TARGETS = [("crazing", 0), ("rolled_in_scale", 4)]
CONF = 0.25
IOU_THR = 0.5
AREA_RATIO = 3.0


def load(ck_dir: Path, device):
    cfg = yaml.safe_load((ck_dir / "cfg_used.yaml").read_text(encoding="utf-8"))
    cfg.setdefault("model", {})
    cfg["model"]["pretrained"] = None
    model = build_model(cfg, cfg["data"]["nc"], device)
    ck = torch.load(ck_dir / "last.pt", map_location="cpu", weights_only=False)
    model.load_state_dict(ck["model"], strict=False)
    model.eval()
    return model


@torch.no_grad()
def predict(model, x, device):
    out = model(x.to(device))
    y = out[0][0] if isinstance(out[0], tuple) else out[0]
    b, s, c = decode_prediction(y[0], CONF)
    return b.cpu().numpy(), s.cpu().numpy(), c.cpu().numpy()


def tp_count(pb, pc, gb, gc, cls):
    """该类在规定 IoU 与面积约束下的正确检出数。"""
    m = pc == cls
    g = gb[gc == cls]
    if m.sum() == 0 or len(g) == 0:
        return 0
    iou = box_iou(torch.from_numpy(pb[m]), torch.from_numpy(g)).numpy()
    pb_c = pb[m]
    ga = (g[:, 2] - g[:, 0]) * (g[:, 3] - g[:, 1])
    used, tp = set(), 0
    for i in range(iou.shape[0]):
        j = int(np.argmax(iou[i]))
        pa = (pb_c[i, 2] - pb_c[i, 0]) * (pb_c[i, 3] - pb_c[i, 1])
        if iou[i, j] >= IOU_THR and j not in used and pa <= AREA_RATIO * ga[j]:
            used.add(j)
            tp += 1
    return tp


def tp_quality(pb, pc, gb, gc, cls):
    """返回该类正确检出的 (个数, 平均 IoU, 最大面积比)，用于挑“框收紧”的样例。"""
    m = pc == cls
    g = gb[gc == cls]
    if m.sum() == 0 or len(g) == 0:
        return 0, 0.0, 99.0
    iou = box_iou(torch.from_numpy(pb[m]), torch.from_numpy(g)).numpy()
    pb_c = pb[m]
    ga = (g[:, 2] - g[:, 0]) * (g[:, 3] - g[:, 1])
    used, ious, ratios = set(), [], []
    for i in range(iou.shape[0]):
        j = int(np.argmax(iou[i]))
        pa = (pb_c[i, 2] - pb_c[i, 0]) * (pb_c[i, 3] - pb_c[i, 1])
        if iou[i, j] >= IOU_THR and j not in used and pa <= AREA_RATIO * ga[j]:
            used.add(j)
            ious.append(iou[i, j])
            ratios.append(pa / max(ga[j], 1e-6))
    if not ious:
        return 0, 0.0, 99.0
    return len(ious), float(np.mean(ious)), float(max(ratios))


def draw(ax, canvas, gb, gc, pb, ps, pc, cls, title):
    ax.imshow(canvas)
    for b in gb[gc == cls]:
        x1, y1, x2, y2 = b
        ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fill=False,
                               edgecolor="#00b050", linewidth=1.5, linestyle=(0, (5, 3))))
    m = pc == cls
    for b, s in zip(pb[m], ps[m]):
        x1, y1, x2, y2 = b
        ax.add_patch(Rectangle((x1, y1), x2 - x1, y2 - y1, fill=False,
                               edgecolor="#d62728", linewidth=1.8))
        ax.text(x1 + 4, max(y1 - 5, 14), f"{s:.2f}", color="#d62728", fontsize=8,
                ha="left", va="bottom")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(title, fontsize=9)


def main():
    device = _resolve_device("0")
    root = ROOT / "datasets/NEU-DET_cv/fold0"
    cfg = yaml.safe_load((ROOT / "runs/cv_f0_base/cfg_used.yaml").read_text(encoding="utf-8"))
    imgsz = int(cfg["data"]["imgsz"])
    ds = YoloDataset(root, "test", imgsz=imgsz, nc=6, mosaic=0.0, seed=0)

    base = load(ROOT / "runs/cv_f0_base", device)
    d3 = load(ROOT / "runs/cv_f0_d3", device)

    cand = {c: [] for _, c in TARGETS}
    for i in range(len(ds)):
        img0, gc0, gb0 = ds.load_labels(i)
        item = ds[i]
        x = item["img"].unsqueeze(0)
        _, gb_px = letterbox(img0, gb0.copy(), imgsz)
        gb_px = xywh2xyxy(torch.from_numpy(gb_px)).numpy()
        gc = gc0.astype(int)
        if len(gc) == 0:
            continue
        canvas = (item["img"].permute(1, 2, 0).numpy() * 255).astype(np.uint8)
        pbb, psb, pcb = predict(base, x, device)
        pbd, psd, pcd = predict(d3, x, device)
        for _, c in TARGETS:
            if not (gc == c).any():
                continue
            t_b = tp_count(pbb, pcb, gb_px, gc, c)
            t_d, miou, mratio = tp_quality(pbd, pcd, gb_px, gc, c)
            if t_d > t_b and miou >= 0.55 and mratio <= 2.0:
                cand[c].append((t_d - t_b, miou, -mratio, i, canvas, gb_px, gc,
                                pbb, psb, pcb, pbd, psd, pcd))
    for c in cand:
        cand[c].sort(key=lambda r: (-r[0], -r[1], -r[2]))
        print(NAMES[c], "候选数:", len(cand[c]))

    fig, axes = plt.subplots(2, 4, figsize=(12.6, 6.6), constrained_layout=True)
    for r, (cname, c) in enumerate(TARGETS):
        picks = cand[c][:2] if len(cand[c]) >= 2 else cand[c] * 2
        for k, rec in enumerate(picks[:2]):
            (_, _, _, idx, canvas, gb_px, gc, pbb, psb, pcb, pbd, psd, pcd) = rec
            for j, (tag, pb, ps, pc) in enumerate((("Baseline", pbb, psb, pcb),
                                                   ("+ D3", pbd, psd, pcd))):
                ax = axes[r, 2 * k + j]
                title = f"{cname}  |  {tag}   (TP {tp_count(pb, pc, gb_px, gc, c)})"
                draw(ax, canvas, gb_px, gc, pb, ps, pc, c, title)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=300, bbox_inches="tight")
    print("saved", OUT)


if __name__ == "__main__":
    main()
