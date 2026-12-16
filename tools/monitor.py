#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
训练监控：读 runs/<name>/train_log.csv，打印进度、收敛曲线摘要、ETA 与最优 epoch。

用法：
    python tools/monitor.py --name base_yolov8s            # 看一次
    python tools/monitor.py --name base_yolov8s --watch    # 每 20 秒刷新（Ctrl+C 退出）
    python tools/monitor.py --name d1d3_neu --last 20      # 只看最近 20 个 epoch

为什么不用 `tail -f`：训练日志是整行覆盖打印的，tail 出来没法看趋势；
这里直接从 CSV 读结构化的每个 epoch 记录，顺带算 ETA。
"""
from __future__ import annotations

import argparse
import csv
import os
import time
from pathlib import Path


def fmt_eta(sec: float) -> str:
    if sec <= 0 or sec != sec:
        return "-"
    h, m = int(sec // 3600), int((sec % 3600) // 60)
    return f"{h}h{m:02d}m" if h else f"{m}m"


def snapshot(name: str, root: str, last: int) -> str:
    log = Path(root) / name / "train_log.csv"
    if not log.exists():
        return f"[{time.strftime('%H:%M:%S')}] {log} 还不存在：训练尚未写出第一个 epoch"

    rows = []
    with open(log, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    if not rows:
        return f"[{time.strftime('%H:%M:%S')}] {log} 存在但为空"

    def num(r, k, d=0.0):
        try:
            v = float(r.get(k) or d)
            return d if v != v else v   # NaN -> d
        except Exception:
            return d

    epochs_done = int(num(rows[-1], "epoch", 0))
    times = [num(r, "time_s") for r in rows]
    valid_times = [t for t in times if t > 0]
    avg = sum(valid_times) / len(valid_times) if valid_times else 0

    # 目标 epoch 数：优先从 cfg_used.yaml 读
    total = None
    cfgp = Path(root) / name / "cfg_used.yaml"
    if cfgp.exists():
        try:
            import yaml
            total = int(yaml.safe_load(cfgp.read_text(encoding="utf-8"))["train"]["epochs"])
        except Exception:
            total = None

    best = max((num(r, "mAP50", -1) for r in rows), default=-1)
    best_ep = max(rows, key=lambda r: num(r, "mAP50", -1))
    best_done_at = int(num(best_ep, "epoch", 0))

    lines = []
    lines.append(f"[{time.strftime('%H:%M:%S')}] {name}: {epochs_done}"
                 + (f"/{total}" if total else "") + " epoch"
                 + (f"  进度 {(100.0 * epochs_done / total):.0f}%" if total else ""))
    lines.append(f"  最近 loss={num(rows[-1], 'loss'):.3f}  lr={num(rows[-1], 'lr'):.5f}"
                 f"  本轮 {num(rows[-1], 'time_s'):.1f}s  平均 {avg:.1f}s/epoch")
    if total and avg:
        lines.append(f"  ETA {fmt_eta(avg * (total - epochs_done))}（{total - epochs_done} 个 epoch 剩余）")
    lines.append(f"  历史最优 mAP50={best:.4f} @ epoch {best_done_at}")

    lines.append("")
    head = f"  {'ep':>4} {'loss':>7} {'box':>7} {'cls':>7} {'dfl':>7} {'hsic':>7} {'proto':>7} {'mAP50':>7} {'t(s)':>6}"
    lines.append(head)
    for r in rows[-last:]:
        lines.append(f"  {int(num(r, 'epoch')):>4} {num(r, 'loss'):>7.3f} {num(r, 'box'):>7.3f} "
                     f"{num(r, 'cls'):>7.3f} {num(r, 'dfl'):>7.3f} {num(r, 'hsic'):>7.3f} "
                     f"{num(r, 'proto'):>7.3f} {num(r, 'mAP50'):>7.4f} {num(r, 'time_s'):>6.1f}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="runs/<name>")
    ap.add_argument("--root", default="runs")
    ap.add_argument("--last", type=int, default=8)
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--interval", type=int, default=20)
    a = ap.parse_args()

    if not a.watch:
        print(snapshot(a.name, a.root, a.last))
        return
    try:
        while True:
            os.system("cls" if os.name == "nt" else "clear")
            print(snapshot(a.name, a.root, a.last))
            print(f"\n（每 {a.interval}s 刷新，Ctrl+C 退出）")
            time.sleep(a.interval)
    except KeyboardInterrupt:
        print("\n已退出监控。")


if __name__ == "__main__":
    main()
