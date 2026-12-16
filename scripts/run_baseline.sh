#!/usr/bin/env bash
# =============================================================================
# run_baseline.sh —— 一键跑基线（可断点续训，可后台，可自动出报告）
#
# 用法：
#   bash scripts/run_baseline.sh                      # 前台：base_yolov8s，100 epoch
#   bash scripts/run_baseline.sh d1d3_neu configs/default.yaml   # 跑 D1+D3 方法
#   bash scripts/run_baseline.sh --detach             # 后台跑（关掉 SSH 也不停）
#   bash scripts/run_baseline.sh --resume runs/base_yolov8s/last.pt   # 指定断点
#   bash scripts/run_baseline.sh --no-eval            # 训完不自动评估
#
# 断点续训逻辑：
#   - 不指定 --resume 时，若 runs/<name>/last.pt 存在 → 自动从它续训
#   - engine/train.py 会恢复 model / optimizer / extra / epoch / best / 学习率进度
#   - 续训后的日志追加到同名 train_log.csv，不覆盖
#
# 输出：
#   runs/<name>/train_log.csv         每 epoch 一行（给 monitor.py 看）
#   runs/<name>/last.pt               含 optimizer 状态，可断点续训
#   runs/<name>/best.pt               最优 mAP50 权重（论文报告用这个）
#   runs/<name>/report/               metrics.json / fig_confusion.png / fig_per_class_ap.png
#   runs/<name>_log.txt               完整 stdout（含 tqdm 与报警）
# =============================================================================
set -euo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJ"

NAME="base_yolov8s"
CONFIG="configs/baseline.yaml"
DEVICE="0"
RESUME=""
DETACH=0
DO_EVAL=1
EPOCHS=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --detach|-d) DETACH=1; shift ;;
    --resume) RESUME="$2"; shift 2 ;;
    --config) CONFIG="$2"; shift 2 ;;
    --device) DEVICE="$2"; shift 2 ;;
    --epochs) EPOCHS="$2"; shift 2 ;;
    --no-eval) DO_EVAL=0; shift ;;
    -h|--help) sed -n '2,30p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) if [[ "$1" == *.yaml ]]; then CONFIG="$1"; else NAME="$1"; fi; shift ;;
  esac
done

say() { printf "\n\033[1;36m==> %s\033[0m\n" "$1"; }
ok()  { printf "    \033[1;32m√ %s\033[0m\n" "$1"; }
warn(){ printf "    \033[1;33m! %s\033[0m\n" "$1"; }
die() { printf "\n\033[1;31m[X] %s\033[0m\n" "$1"; exit 1; }

# 优先用 venv 里的 python
PY="python3"
[[ -x ".venv-gpu/bin/python" ]] && PY=".venv-gpu/bin/python"

say "1/4 环境自检"
"$PY" - <<'PY' || die "GPU 不可用：先跑 bash scripts/setup_gpu.sh"
import torch
assert torch.cuda.is_available(), "torch.cuda.is_available() == False"
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
torch.backends.cudnn.benchmark = True
free, total = torch.cuda.mem_get_info()
print(f"    torch {torch.__version__} | {torch.cuda.get_device_name(0)} | 显存 {total/2**30:.1f}GB / 空闲 {free/2**30:.1f}GB")
PY
ok "CUDA 可用"

[[ -f "$CONFIG" ]] || die "配置文件不存在：$CONFIG"
ok "配置 $CONFIG"

[[ -f datasets/NEU-DET/data.yaml ]] || die "数据未就绪：datasets/NEU-DET/data.yaml 缺失"
TR=$(find datasets/NEU-DET/images/train -type f | wc -l)
VA=$(find datasets/NEU-DET/images/val   -type f | wc -l)
ok "数据 train=$TR val=$VA"

# 权重检查：pretrained 字段指向的文件必须真实存在，否则会静默随机初始化
PRE=$("$PY" - "$CONFIG" <<'PY'
import sys, yaml
cfg = yaml.safe_load(open(sys.argv[1], encoding="utf-8"))
print(cfg.get("model", {}).get("pretrained") or "")
PY
)
if [[ -n "$PRE" && ! -f "$PRE" ]]; then
  warn "缺预训练权重 $PRE —— 现在尝试下载"
  "$PY" - "$PRE" <<'PY' || die "下载失败：从官网手动下 $PRE 放到工程根目录"
import sys, shutil
from ultralytics.utils.downloads import attempt_download_asset
p = attempt_download_asset(sys.argv[1]); shutil.copy(p, sys.argv[1]); print("    ok", sys.argv[1])
PY
fi
[[ -z "$PRE" ]] || ok "权重 $PRE"

say "2/4 训练任务：$NAME"
mkdir -p "runs/$NAME"

if [[ -z "$RESUME" && -f "runs/$NAME/last.pt" ]]; then
  RESUME="runs/$NAME/last.pt"
  warn "检测到已有 last.pt → 自动断点续训"
fi

CMD=( "$PY" -m engine.train --config "$CONFIG" --name "$NAME" --device "$DEVICE" )
if [[ -n "$EPOCHS" ]]; then
  CMD+=( --epochs "$EPOCHS" )
fi
if [[ -n "$RESUME" ]]; then
  [[ -f "$RESUME" ]] || die "断点文件不存在：$RESUME"
  CMD+=( --resume "$RESUME" )
  ok "从 $RESUME 续训（epoch / optimizer / best 均会恢复）"
else
  ok "从头训练"
fi

LOG="runs/${NAME}_log.txt"
echo "    命令：${CMD[*]}" | tee -a "$LOG"
echo "    日志：$LOG" | tee -a "$LOG"

if [[ "$DETACH" -eq 1 ]]; then
  # shellcheck disable=SC2086
  nohup "${CMD[@]}" >> "$LOG" 2>&1 &
  PID=$!
  echo "$PID" > "runs/$NAME/pid"
  ok "已后台启动，PID $PID"
  echo "    看日志：tail -f $LOG"
  echo "    看进度：python tools/monitor.py --name $NAME --watch"
  echo "    停止：  kill $(cat runs/$NAME/pid)"
  exit 0
fi

say "3/4 训练中（Ctrl+C 可中断，下次自动续训）"
set +e
"${CMD[@]}" 2>&1 | tee -a "$LOG"
RC=${PIPESTATUS[0]}
set -e
[[ "$RC" -eq 0 ]] || warn "训练进程退出码 $RC（若是手动中断，忽略即可，last.pt 已保留）"

say "4/4 评估出表"
if [[ "$DO_EVAL" -eq 1 && -f "runs/$NAME/best.pt" ]]; then
  "$PY" -m tools.eval_report --weights "runs/$NAME/best.pt" --config "$CONFIG" \
    --split both --out "runs/$NAME/report" --device "$DEVICE" 2>&1 | tee -a "$LOG"
  "$PY" - "$NAME" <<'PY'
import json, sys
m = json.load(open(f"runs/{sys.argv[1]}/report/metrics.json", encoding="utf-8"))
print("\n──────── 可直接抄进论文 Table 2 ────────")
for split in ("val", "test"):
    if split in m:
        d = m[split]
        print(f"{split:>4}: P={d.get('precision',0):.4f} R={d.get('recall',0):.4f} "
              f"mAP50={d.get('mAP50',0):.4f} mAP50-95={d.get('mAP50-95',0):.4f}")
print(f"Params={m.get('params',{}).get('params_m','?')}M  GFLOPs={m.get('gflops','?')}  "
      f"FPS={m.get('speed',{}).get('fps',0):.1f}")
print("───────────────────────────────────────")
PY
else
  warn "跳过评估（无 best.pt 或 --no-eval）"
fi

ok "完成。产物在 runs/$NAME/"
