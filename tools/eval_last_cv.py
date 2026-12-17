"""
对照协议：用固定 200 epoch 的 last.pt（而非 val 挑出的 best.pt）在干净口径下评估
5 折 CV 的每个 run，结果写入 runs/<name>/report/metrics_last.json。

动机：每折 val 只有 144 张（24/类），best.pt 的选择噪声会把折间方差放大，
从而掩盖模块的真实效应。固定 schedule（cosine → 1e-4，200 epoch）下的最后一个
epoch 是确定性的，不需要任何数据参与模型选择。

用法：
    python -m tools.eval_last_cv --device 0 --folds 0,1,2,3,4 --tags base,d1,d3,d1d3
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
import yaml

from data.dataset import build_loader
from engine.train import build_model
from engine.validate import evaluate

TAG_CFG = {"base": "configs/baseline.yaml", "d1": "configs/d1_only.yaml",
           "d3": "configs/d3_only.yaml", "d1d3": "configs/default.yaml",
           "v8n": "configs/baseline_n.yaml"}

DATASETS = {
    "neu": {"cfg": TAG_CFG, "root": "datasets/NEU-DET_cv/fold{fold}", "prefix": ""},
    "gc10": {"cfg": {**{t: f"configs/gc10_{t}.yaml" for t in TAG_CFG},
                     "d3w": "configs/gc10_d3w.yaml"},
             "root": "datasets/GC10-DET_cv/fold{fold}", "prefix": "gc10_"},
}


def one(name: str, fold: int, tag: str, device: str, batch: int = 8, ds: str = "neu"):
    d = DATASETS[ds]
    cfg = yaml.safe_load(open(d["cfg"][tag], encoding="utf-8"))
    cfg["data"]["root"] = d["root"].format(fold=fold)
    nc, imgsz = int(cfg["data"]["nc"]), int(cfg["data"]["imgsz"])
    dev = torch.device(device if device in ("cpu", "mps") else f"cuda:{device}")
    model = build_model(cfg, nc, dev)
    ck = torch.load(f"runs/{name}/last.pt", map_location="cpu", weights_only=False)
    model.load_state_dict(ck["model"], strict=False)
    model.eval()

    rep = {"weights": f"runs/{name}/last.pt", "epoch": ck.get("epoch"),
           "eval_protocol": "final epoch, no test-time augmentation"}
    for split in ("val", "test"):
        _, dl = build_loader(cfg["data"]["root"], split, imgsz, nc, batch, 0,
                             shuffle=False, mosaic=0.0)
        r = evaluate(model, dl, nc, conf=float(cfg["val"]["conf"]), verbose=False)
        rep[split] = r
        print(f"  {name} {split}: mAP50={r['mAP50']:.4f} mAP50-95={r['mAP50-95']:.4f}", flush=True)
    out = Path(f"runs/{name}/report")
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics_last.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False),
                                           encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folds", default="0,1,2,3,4")
    ap.add_argument("--tags", default="base,d1,d3,d1d3")
    ap.add_argument("--device", default="0")
    ap.add_argument("--dataset", default="neu", choices=["neu", "gc10"])
    a = ap.parse_args()
    pfx = DATASETS[a.dataset]["prefix"]
    for k in [int(x) for x in a.folds.split(",")]:
        for t in a.tags.split(","):
            name = f"{pfx}cv_f{k}_{t}"
            if not Path(f"runs/{name}/last.pt").exists():
                print(f"[skip] {name} 无 last.pt")
                continue
            if Path(f"runs/{name}/report/metrics_last.json").exists():
                print(f"[skip] {name} 已有 metrics_last.json")
                continue
            print(f"[eval] {name}", flush=True)
            one(name, k, t, a.device, ds=a.dataset)


if __name__ == "__main__":
    main()
