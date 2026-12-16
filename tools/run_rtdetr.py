"""
RT-DETR 原生 runner（ultralytics API），产出与 tools/eval_report.py 同 schema 的 metrics.json。

为什么独立成脚本：
    自定义 engine.train 只包 YOLOv8 检测头 + v8DetectionLoss，与 RT-DETR 的
    Transformer 解码器 / DETR 集合损失不兼容。这里走 ultralytics 原生 RTDETR 训练，
    再把 val/test 结果折算成 eval_report 同一套字段，tools/cv_stats.py 无需改动即可并列。

用法（五折队列里 fold=k）：
    python -m tools.run_rtdetr --fold 0 --epochs 200 --batch 8 --imgsz 640 --seed 0
    python -m tools.run_rtdetr --fold 0 --epochs 2 --batch 4 --name cv_f0_rtdetr_smoke

产物：
    runs/<name>/report/metrics.json
        weights / epoch / params{params,params_m} / gflops / speed{fps,latency_ms}
        val{...} test{...}：mAP50, mAP50-95, precision, recall,
                            precision_per_class, recall_per_class, ap50_per_class
        gpu{peak_vram_mb, train_wall_s, epoch_s}   # 冒烟摸底用，正式表不读
"""
from __future__ import annotations

import argparse
import json
import time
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
    """从 DetMetrics 抽取与 eval_report 一致的字段。"""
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
    ap.add_argument("--fold", type=int, required=True)
    ap.add_argument("--model", default="rtdetr-l.pt")
    ap.add_argument("--epochs", type=int, default=200)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--device", default="0")
    ap.add_argument("--name", default=None)
    ap.add_argument("--project", default="runs")
    ap.add_argument("--nc", type=int, default=6)
    # 稳定化：RT-DETR 在 AMP 半精度下长训练曾于 ep89 梯度溢出(NaN)。
    # 默认关闭 AMP + 降 lr0 + 预热；如显存富余可 --amp 重新开启。
    # 注：本版本 ultralytics cfg 未暴露 clip_grad，梯度裁剪不可用。
    ap.add_argument("--amp", action="store_true", help="开启自动混合精度(默认关闭)")
    ap.add_argument("--no-amp", action="store_true", help="显式关闭 AMP(默认即关闭)")
    ap.add_argument("--lr0", type=float, default=0.0002, help="初始学习率")
    ap.add_argument("--warmup-epochs", type=float, default=3.0)
    # 断点续训：从 last.pt 恢复 epoch/optimizer/scheduler，沿用 ckpt 内固化的 train_args，
    # 继续跑到原 epochs(200)。仅在进程被外部中断、权重干净时使用。
    ap.add_argument("--resume", action="store_true", help="从 --ckpt 断点续训")
    ap.add_argument("--ckpt", default=None, help="resume 用的 last.pt 路径")
    a = ap.parse_args()

    fold_dir = Path(f"datasets/NEU-DET_cv/fold{a.fold}")
    data_yaml = fold_dir / "data.yaml"
    if not data_yaml.exists():
        raise FileNotFoundError(f"缺少折次数据配置：{data_yaml}")

    # 跨平台可移植：忽略 yaml 内可能残留的本机绝对路径，运行时把 path 锁定到当前 fold 实际目录
    import yaml as _yaml
    _cfg = _yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    _cfg["path"] = str(fold_dir.resolve())
    data_yaml = fold_dir / "data_runtime.yaml"
    data_yaml.write_text(
        _yaml.safe_dump(_cfg, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    name = a.name or f"cv_f{a.fold}_rtdetr"
    out_dir = Path(a.project) / name / "report"
    out_dir.mkdir(parents=True, exist_ok=True)

    dev = a.device
    if torch.cuda.is_available() and str(dev).isdigit():
        dev = f"cuda:{dev}"

    # ---- 训练 ----
    use_amp = a.amp and not a.no_amp
    torch.cuda.reset_peak_memory_stats() if torch.cuda.is_available() else None
    t0 = time.perf_counter()
    if a.resume:
        if not a.ckpt:
            raise ValueError("--resume 必须同时提供 --ckpt 路径")
        print(f"[RT-DETR] RESUME 续训 {name}  ckpt={a.ckpt}  "
              f"沿用 ckpt 内固化的 train_args(epochs/amp/lr0/batch...)")
        model = RTDETR(a.ckpt)
        trainer = model.train(
            resume=True,
            project=a.project,
            name=name,
            exist_ok=True,
            device=dev,
            workers=a.workers,
            verbose=False,
        )
    else:
        print(f"[RT-DETR] 训练 {name}  model={a.model} epochs={a.epochs} batch={a.batch} "
              f"amp={use_amp} lr0={a.lr0} warmup={a.warmup_epochs}")
        model = RTDETR(a.model)
        train_kwargs = dict(
            data=str(data_yaml),
            epochs=a.epochs,
            batch=a.batch,
            imgsz=a.imgsz,
            seed=a.seed,
            workers=a.workers,
            project=a.project,
            name=name,
            device=dev,
            exist_ok=True,
            amp=use_amp,
            val=False,            # 训练后统一在 val/test 折自评，口径与 engine 基线一致
            plots=False,
            verbose=False,
            lr0=a.lr0,
            warmup_epochs=a.warmup_epochs,
        )
        trainer = model.train(**train_kwargs)
    train_wall = time.perf_counter() - t0
    peak_vram = (torch.cuda.max_memory_allocated() / 1024 / 1024) if torch.cuda.is_available() else 0.0

    # ultralytics 会把产物放到 trainer.save_dir（可能含 runs/detect 子层），不能写死路径
    save_dir = Path(getattr(trainer, "save_dir", Path(a.project) / name))
    best = save_dir / "weights" / "best.pt"
    if not best.exists():
        # 退回本工程约定的 runs/<name>/weights 布局
        best = Path(a.project) / name / "weights" / "best.pt"
    if not best.exists():
        raise FileNotFoundError(f"训练结束但未找到 best.pt：{save_dir}")

    # 归整到约定布局 runs/<name>/weights，便于五折队列与人工复查
    canon_weights = Path(a.project) / name / "weights"
    canon_weights.mkdir(parents=True, exist_ok=True)
    for w in ("best.pt", "last.pt"):
        src = save_dir / "weights" / w
        if src.exists():
            (canon_weights / w).write_bytes(src.read_bytes())
    best = canon_weights / "best.pt"

    # ---- val / test 自评 ----
    best_model = RTDETR(str(best))
    splits = {}
    speed_inf = 0.0
    for split in ("val", "test"):
        res = best_model.val(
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
        print(f"[RT-DETR] {split} mAP50={splits[split]['mAP50']:.4f}  "
              f"mAP50-95={splits[split]['mAP50-95']:.4f}  "
              f"P={splits[split]['precision']:.4f}  R={splits[split]['recall']:.4f}")

    # ---- 参数量 / GFLOPs / FPS ----
    # 注意：verbose=False 时 ultralytics info 直接返回 None；verbose=True 才回 (layers, params, grads, flops)。
    # RT-DETR 的 Transformer 解码器 thop 不兼容，flops 可能记 0.0，正式表里 GFLOPs 需另行核算。
    info = best_model.info(verbose=True, imgsz=a.imgsz)
    n_params = int(info[1]) if info and len(info) > 1 else sum(p.numel() for p in best_model.model.parameters())
    gflops = round(float(info[3]), 2) if info and len(info) > 3 and float(info[3]) > 0 else None
    fps = 1000.0 / speed_inf if speed_inf > 0 else 0.0

    report = {
        "weights": str(best),
        "epoch": int(getattr(trainer, "epochs", a.epochs)),
        "params": {"params": n_params, "params_m": round(n_params / 1e6, 3)},
        "gflops": gflops,
        "speed": {"fps": round(fps, 1), "latency_ms": round(speed_inf, 3)},
        "val": splits["val"],
        "test": splits["test"],
        "gpu": {
            "peak_vram_mb": round(peak_vram, 1),
            "train_wall_s": round(train_wall, 1),
            "epoch_s": round(train_wall / max(a.epochs, 1), 2),
        },
    }
    (out_dir / "metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OK] 报告已写入 {out_dir / 'metrics.json'}")
    print(f"[GPU] 峰值显存 {peak_vram:.0f} MB  训练 {train_wall:.0f}s  "
          f"约 {train_wall / max(a.epochs, 1):.1f}s/epoch  FPS={fps:.1f}")


if __name__ == "__main__":
    main()
