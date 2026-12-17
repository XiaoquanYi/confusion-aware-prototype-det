"""
用各折已保存的 last.pt（final-epoch 口径）补做 val/test 评估，
生成与 metrics.json 同 schema 的 metrics_last.json，使 RT-DETR 与
base/d1/d3/d1d3/v8n 在同一 final-epoch 口径下可比。

为什么需要本脚本：
    tools/run_rtdetr.py 训练后只加载 best.pt 评估并写 metrics.json（best-on-val 口径），
    而论文主口径是 final-epoch(last.pt)。last.pt 已随训练保存，本脚本仅做推理、无需重训。

用法（五折）：
    python -m tools.eval_rtdetr_last --folds 0,1,2,3,4
产物：
    runs/cv_f<k>_rtdetr/report/metrics_last.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch

from ultralytics import RTDETR

CLASSES = ["crazing", "inclusion", "patches", "pitted_surface", "rolled_in_scale", "scratches"]


def _aligned(vec, idx, nc, fill=0.0):
    """把 Metric 里按 ap_class_index 排列的逐类向量，对齐到类别 0..nc-1。"""
    out = [fill] * nc
    for i, c in enumerate(idx):
        out[int(c)] = float(vec[i])
    return out


def split_metrics(res, nc: int):
    """从 DetMetrics 抽取与 eval_report / run_rtdetr 一致的字段。"""
    b = res.box
    idx = list(b.ap_class_index)
    ap50 = list(b.ap50) if b.ap50 is not None else []
    p = list(b.p) if b.p is not None else []
    r = list(b.r) if b.r is not None else []
    return {
        "mAP50": float(b.map50),
        "mAP50-95": float(b.map),
        "precision": float(b.mp),
        "recall": float(b.mr),
        "precision_per_class": _aligned(p, idx, nc),
        "recall_per_class": _aligned(r, idx, nc),
        "ap50_per_class": _aligned(ap50, idx, nc),
        "ap_per_class_all": [],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folds", default="0,1,2,3,4")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--device", default="0")
    ap.add_argument("--project", default="runs")
    ap.add_argument("--nc", type=int, default=6)
    a = ap.parse_args()
    folds = [int(x) for x in a.folds.split(",") if x.strip() != ""]

    dev = a.device
    if torch.cuda.is_available() and str(dev).isdigit():
        dev = f"cuda:{dev}"

    for k in folds:
        name = f"cv_f{k}_rtdetr"
        run_dir = Path(a.project) / name
        rep_dir = run_dir / "report"
        last = run_dir / "weights" / "last.pt"
        base_metrics = rep_dir / "metrics.json"
        if not last.exists():
            raise FileNotFoundError(f"缺少 last.pt：{last}")
        if not base_metrics.exists():
            raise FileNotFoundError(f"缺少 best 口径基准 metrics.json：{base_metrics}")

        # data_runtime.yaml 已由 run_rtdetr 生成；若缺失则回退原始 data.yaml
        fold_dir = Path(f"datasets/NEU-DET_cv/fold{k}")
        data_yaml = fold_dir / "data_runtime.yaml"
        if not data_yaml.exists():
            data_yaml = fold_dir / "data.yaml"

        model = RTDETR(str(last))
        splits = {}
        speed_inf = 0.0
        for split in ("val", "test"):
            res = model.val(
                data=str(data_yaml),
                split=split,
                imgsz=a.imgsz,
                device=dev,
                workers=a.workers,
                conf=0.001,
                iou=0.7,
                plots=False,
                verbose=False,
            )
            splits[split] = split_metrics(res, a.nc)
            speed_inf = max(speed_inf, float(res.speed.get("inference", 0.0)))
            print(f"[LAST] fold{k} {split} mAP50={splits[split]['mAP50']:.4f} "
                  f"mAP50-95={splits[split]['mAP50-95']:.4f} "
                  f"P={splits[split]['precision']:.4f} R={splits[split]['recall']:.4f}")

        # 以 best 口径 metrics.json 为模板：保留 params/gflops/gpu 与整体结构，
        # 仅替换口径相关字段（weights/val/test/speed），确保 cv_stats 可直接读取。
        report = json.loads(base_metrics.read_text(encoding="utf-8"))
        report["weights"] = str(last)
        report["val"] = splits["val"]
        report["test"] = splits["test"]
        report["speed"] = {
            "fps": round(1000.0 / speed_inf, 1) if speed_inf > 0 else 0.0,
            "latency_ms": round(speed_inf, 3),
        }
        out_path = rep_dir / "metrics_last.json"
        out_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"[OK] {out_path}")


if __name__ == "__main__":
    main()
