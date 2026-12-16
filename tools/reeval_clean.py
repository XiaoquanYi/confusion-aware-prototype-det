"""
干净协议重算：val / test 评估不再施加任何随机增广（水平翻转 / 亮度抖动）。

背景：data/dataset.py 旧版本对 val/test 也调用 augment()，导致同一权重每次评估
mAP50 抖动可达 5 个绝对点（例：d3_s0 测试集 0.6937 ~ 0.7505）。本脚本用修复后的
数据集（仅 train 划分增广）重算所有 run 的 val/test 指标。

用法（必须用 -m 方式，Windows spawn 安全）：
    python -m tools.reeval_clean --names base_s0,d1_s0,d3_s0 --device cpu
    python -m tools.reeval_clean --all --device cpu --threads 4

产物：
    runs/<name>/report/metrics.json          ← 覆盖为干净结果（含 eval_protocol 标记）
    runs/<name>/report/metrics_biasedaug.json ← 旧（带随机增广）结果，仅留档
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import torch
import yaml

from data.dataset import build_loader
from engine.train import build_model
from engine.validate import count_params, evaluate

# tag -> 配置
TAG_CFG = {
    "base": "configs/baseline.yaml",
    "d1": "configs/d1_only.yaml",
    "d3": "configs/d3_only.yaml",
    "d1d3": "configs/default.yaml",
}


def cfg_for(name: str) -> str:
    tag = name.split("_s")[0]
    if tag not in TAG_CFG:
        raise KeyError(f"未知 run 前缀：{name}")
    return TAG_CFG[tag]


def reeval(name: str, device: str, batch: int = 8, log=print):
    rep_dir = Path("runs") / name / "report"
    mpath = rep_dir / "metrics.json"
    if not mpath.exists():
        log(f"[skip] {name} 没有 metrics.json")
        return None
    old = json.loads(mpath.read_text(encoding="utf-8"))

    cfg_path = cfg_for(name)
    cfg = yaml.safe_load(open(cfg_path, encoding="utf-8"))
    nc = int(cfg["data"]["nc"])
    imgsz = int(cfg["data"]["imgsz"])
    dev = torch.device(device)

    model = build_model(cfg, nc, dev)
    ck = torch.load(Path("runs") / name / "best.pt", map_location="cpu", weights_only=False)
    model.load_state_dict(ck["model"], strict=False)
    model.eval()

    report = {
        "weights": str(Path("runs") / name / "best.pt"),
        "epoch": ck.get("epoch"),
        "params": count_params(model),
        "gflops": old.get("gflops"),
        "speed": old.get("speed"),          # FPS 是 GPU 上 bench 的，不动
        "eval_protocol": "no_test_time_augmentation (flip_lr=0, hsv_v=0, mosaic=0)",
    }
    report["params"].pop("params_trainable", None)

    for split in ("val", "test"):
        _, dl = build_loader(cfg["data"]["root"], split, imgsz, nc, batch, 0,
                             shuffle=False, mosaic=0.0)
        res = evaluate(model, dl, nc, conf=float(cfg["val"]["conf"]), verbose=False)
        report[split] = res
        log(f"  {name} {split}: mAP50={res['mAP50']:.4f} mAP50-95={res['mAP50-95']:.4f}")

    # 旧混淆矩阵口径也受污染，但因为要重跑一遍较慢，先留档并标记
    for k in ("val_confusion", "test_confusion"):
        if k in old:
            report[k] = old[k]
    report["confusion_protocol"] = "legacy (computed with random test-time augmentation)"

    # 备份旧报告
    bpath = rep_dir / "metrics_biasedaug.json"
    if not bpath.exists():
        shutil.copy2(mpath, bpath)
    mpath.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    log(f"[ok] {name}  val={report['val']['mAP50']:.4f}  test={report['test']['mAP50']:.4f}")
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--names", default=None, help="逗号分隔的 run 名；与 --all 二选一")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--log", default="runs/reeval_clean.log")
    a = ap.parse_args()

    torch.set_num_threads(a.threads)

    if a.all:
        names = sorted(p.parent.parent.name for p in Path("runs").glob("*/report/metrics.json"))
        names = [n for n in names if "_s" in n]
    else:
        names = [n.strip() for n in a.names.split(",") if n.strip()]

    logf = Path(a.log)

    def log(msg):
        line = str(msg)
        print(line, flush=True)
        with open(logf, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    log(f"=== 开始 {len(names)} 个 run，device={a.device} threads={a.threads} ===")
    for n in names:
        try:
            reeval(n, a.device, a.batch, log=log)
        except Exception as e:  # noqa: BLE001
            log(f"[fail] {n}: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
