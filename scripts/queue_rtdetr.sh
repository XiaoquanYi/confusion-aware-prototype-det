#!/usr/bin/env bash
# =============================================================================
# queue_rtdetr.sh —— RT-DETR-l 外部基线 5 折交叉验证队列（Linux 服务器）
#
# 同口径（与本地冻结实验一致）：
#   5 折 × 200 epoch / 640 / batch 4 / seed 0 / fp32 / lr0=2e-4 / warmup 3
#   产物 runs/cv_f<k>_rtdetr/report/metrics.json（与 engine 基线同 schema，供 cv_stats 汇总）
#
# 为什么单独成队列：
#   engine.train 只包 YOLOv8 检测头 + v8DetectionLoss，与 RT-DETR Transformer 解码器 /
#   DETR 集合损失不兼容；这里走 tools/run_rtdetr.py（ultralytics 原生 RTDETR）。
#
# 用法：
#   bash scripts/queue_rtdetr.sh                          # 全 5 折，默认口径
#   bash scripts/queue_rtdetr.sh --folds 1,2,3,4         # 只补指定折
#   bash scripts/queue_rtdetr.sh --epochs 200 --batch 4 --workers 8 --device 0
#   bash scripts/queue_rtdetr.sh --batch 8                # 24GB 显存可提速（口径需在表注说明）
#
# 跳过规则：某折 runs/cv_f<k>_rtdetr/report/metrics.json 已存在则跳过。
# 断点续训（单折被中断后手动补跑）：
#   python -m tools.run_rtdetr --fold <k> --resume \
#       --ckpt runs/detect/runs/cv_f<k>_rtdetr/weights/last.pt \
#       --epochs 200 --batch 4 --imgsz 640 --seed 0 --workers 8 --name cv_f<k>_rtdetr
#
# 汇总（跑完回到工程根）：
#   python tools/cv_stats.py --tags base,d1,d3,d1d3,v8n,rtdetr --folds 0,1,2,3,4
# =============================================================================
set -uo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJ"

FOLDS="0,1,2,3,4"
EPOCHS=200
BATCH=4
WORKERS=8
DEVICE="0"
IMGSZ=640
SEED=0
LR0=0.0002
WARMUP=3

while [[ $# -gt 0 ]]; do
  case "$1" in
    --folds)    FOLDS="$2"; shift 2 ;;
    --epochs)   EPOCHS="$2"; shift 2 ;;
    --batch)    BATCH="$2"; shift 2 ;;
    --workers)  WORKERS="$2"; shift 2 ;;
    --device)   DEVICE="$2"; shift 2 ;;
    --imgsz)    IMGSZ="$2"; shift 2 ;;
    --seed)     SEED="$2"; shift 2 ;;
    --lr0)      LR0="$2"; shift 2 ;;
    --warmup)   WARMUP="$2"; shift 2 ;;
    -h|--help)  sed -n '2,30p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "未知参数: $1"; exit 1 ;;
  esac
done

# 优先 venv 里的 python
PY="python3"
[[ -x ".venv-gpu/bin/python" ]] && PY=".venv-gpu/bin/python"

CLASSES="crazing, inclusion, patches, pitted_surface, rolled_in_scale, scratches"
QUEUE_LOG="runs/cv_rtdetr_queue.log"
mkdir -p runs

say()  { printf "\n\033[1;36m==> %s\033[0m\n" "$1"; }
ok()   { printf "    \033[1;32m√ %s\033[0m\n" "$1"; }
warn() { printf "    \033[1;33m! %s\033[0m\n" "$1"; }
logq() { local line="[$(date '+%Y-%m-%d %H:%M:%S')] $1"; echo "$line" | tee -a "$QUEUE_LOG"; }

# 为 native runner 生成该折 data.yaml（path 用服务器工程根绝对路径，避免本机残留路径）
ensure_fold_yaml() {
  local k="$1"
  local root="$PROJ/datasets/NEU-DET_cv/fold$k"
  local yaml="$root/data.yaml"
  mkdir -p "$root"
  cat > "$yaml" <<EOF
path: $root
train: images/train
val: images/val
test: images/test
nc: 6
names: [$CLASSES]
EOF
  ok "data.yaml: $yaml"
}

# 体检
"$PY" - <<'PY' || { echo "[X] torch 看不到 GPU，先跑 bash scripts/setup_gpu.sh"; exit 1; }
import torch
assert torch.cuda.is_available(), "CUDA not available"
print(f"    torch {torch.__version__} | {torch.cuda.get_device_name(0)}")
PY

IFS=',' read -ra FOLD_ARR <<< "$FOLDS"
logq "RT-DETR-l 队列启动：folds=${FOLDS} epochs=${EPOCHS} batch=${BATCH} imgsz=${IMGSZ} seed=${SEED} lr0=${LR0} workers=${WORKERS}"

FAILED=()
for k in "${FOLD_ARR[@]}"; do
  k="$(echo "$k" | tr -d ' ')"
  name="cv_f${k}_rtdetr"
  rep="runs/$name/report/metrics.json"

  if [[ -f "$rep" ]]; then
    logq "$name 已有报告，跳过"
    continue
  fi

  ensure_fold_yaml "$k"
  logq "开始 $name（fold=$k, ${EPOCHS} epoch, batch=$BATCH）"

  rlog="runs/${name}_log.txt"
  # runner 默认 amp 关闭（fp32）；lr0/warmup 对齐本地冻结口径
  "$PY" -m tools.run_rtdetr \
    --fold "$k" \
    --epochs "$EPOCHS" \
    --batch "$BATCH" \
    --imgsz "$IMGSZ" \
    --seed "$SEED" \
    --workers "$WORKERS" \
    --device "$DEVICE" \
    --lr0 "$LR0" \
    --warmup-epochs "$WARMUP" \
    --name "$name" 2>&1 | tee -a "$rlog"

  rc=${PIPESTATUS[0]}
  if [[ "$rc" -ne 0 ]]; then
    warn "$name 训练/评估退出码 $rc（last.pt 已保留，可按脚本头部断点命令续训）"
    FAILED+=("$name")
  elif [[ -f "$rep" ]]; then
    ok "$name 完成，报告 $rep"
  else
    warn "$name 未产出 metrics.json"
    FAILED+=("$name")
  fi
done

logq "队列结束。失败/未出报告：${FAILED[*]:-无}"
logq "汇总：python tools/cv_stats.py --tags base,d1,d3,d1d3,v8n,rtdetr --folds ${FOLDS}"
