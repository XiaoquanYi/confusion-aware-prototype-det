#!/usr/bin/env bash
# =============================================================================
# setup_gpu.sh —— GPU 机器从零到可训练（Linux / WSL2）
#
# 做什么：
#   1) 体检：Python / GPU 驱动 / 磁盘
#   2) 建独立虚拟环境 .venv-gpu（不污染系统 Python）
#   3) 装 CUDA 版 torch + torchvision（按驱动能力自动选 cu121 / cu124 / cu118）
#   4) 装 requirements.txt 其余依赖（torch 已装且满足 >=2.2，pip 不会降级）
#   5) 下 yolov8n.pt / yolov8s.pt 预训练权重
#   6) 打印自检结果 + 下一步命令
#
# 用法：
#   bash scripts/setup_gpu.sh                 # 全自动
#   bash scripts/setup_gpu.sh --cuda 121      # 强制 cu121
#   bash scripts/setup_gpu.sh --mirror        # 走清华源装普通包（国内快）
#   bash scripts/setup_gpu.sh --venv .venv2   # 换虚拟环境目录
#
# 说明：脚本可重复执行（幂等），已存在 venv 会复用，已装的包不会重装。
# =============================================================================
set -euo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJ"

CUDA_TAG="auto"
VENV="$PROJ/.venv-gpu"
MIRROR=""
SKIP_WEIGHTS=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --cuda) CUDA_TAG="$2"; shift 2 ;;
    --venv) VENV="$2"; shift 2 ;;
    --mirror) MIRROR="-i https://pypi.tuna.tsinghua.edu.cn/simple"; shift ;;
    --no-weights) SKIP_WEIGHTS=1; shift ;;
    *) echo "未知参数: $1"; exit 1 ;;
  esac
done

say() { printf "\n\033[1;36m==> %s\033[0m\n" "$1"; }
ok()  { printf "    \033[1;32m√ %s\033[0m\n" "$1"; }
warn(){ printf "    \033[1;33m! %s\033[0m\n" "$1"; }
die() { printf "\n\033[1;31m[X] %s\033[0m\n" "$1"; exit 1; }

say "0/6 体检"
command -v python3 >/dev/null || die "没有 python3，先 apt install python3 python3-venv python3-pip"
PYV=$(python3 -V 2>&1)
ok "Python: $PYV"
python3 -c 'import sys; sys.exit(0 if sys.version_info[:2]>=(3,9) else 1)' \
  || die "Python 需 >= 3.9（当前 $PYV）"

command -v nvidia-smi >/dev/null || die "没检测到 nvidia-smi：该机器没有 NVIDIA 驱动，或没装驱动。请先装驱动再回来。"
GPU_NAME=$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)
DRV=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1)
ok "GPU: $GPU_NAME（驱动 $DRV）"

# 驱动支持的最高 CUDA 版本 -> 选 wheel 索引
SUP=$(nvidia-smi | grep -oE 'CUDA Version: [0-9]+\.[0-9]+' | head -1 | grep -oE '[0-9]+\.[0-9]+' || true)
[[ -z "${SUP:-}" ]] && SUP="12.2"
if [[ "$CUDA_TAG" == "auto" ]]; then
  MAJ=${SUP%%.*}; MIN=${SUP#*.}
  if   [[ "$MAJ" -ge 13 ]] || { [[ "$MAJ" -eq 12 ]] && [[ "$MIN" -ge 4 ]]; }; then CUDA_TAG="124"
  elif [[ "$MAJ" -eq 12 ]]; then CUDA_TAG="121"
  else CUDA_TAG="118"
  fi
  ok "驱动最高 CUDA $SUP → 选 cu$CUDA_TAG"
else
  ok "手动指定 cu$CUDA_TAG（驱动最高 CUDA $SUP）"
fi

DISK=$(df -Pk "$PROJ" | awk 'NR==2{print $4}')
if [[ "$DISK" -lt 8000000 ]]; then warn "可用磁盘 $((DISK/1024/1024))GB，建议 >=10GB（torch 约 2.5GB + 缓存）"; else ok "磁盘 $((DISK/1024/1024))GB"; fi

say "1/6 虚拟环境：$VENV"
if [[ ! -x "$VENV/bin/python" ]]; then
  python3 -m venv "$VENV" || die "建 venv 失败（Ubuntu 需 apt install python3-venv）"
  ok "已创建"
else
  ok "已存在，复用"
fi
PY="$VENV/bin/python"
"$PY" -m pip install -q --upgrade pip setuptools wheel $MIRROR
ok "pip $("$PY" -m pip -V | awk '{print $2}')"

say "2/6 安装 CUDA 版 torch（cu$CUDA_TAG，下载约 2.5GB）"
"$PY" -m pip install torch torchvision \
  --index-url "https://download.pytorch.org/whl/cu${CUDA_TAG}"
ok "torch 装完"

say "3/6 安装其余依赖"
if [[ -f requirements.txt ]]; then
  "$PY" -m pip install -r requirements.txt $MIRROR
  ok "requirements.txt 完成"
else
  warn "没找到 requirements.txt，跳过"
fi

say "4/6 CUDA 自检"
"$PY" - <<'PY' || die "torch 看不到 GPU，见上面报错"
import torch
print(f"    torch {torch.__version__}  /  cuda {torch.version.cuda}")
assert torch.cuda.is_available(), "torch.cuda.is_available() == False"
print(f"    device: {torch.cuda.get_device_name(0)}  /  显存 {torch.cuda.get_device_properties(0).total_memory/2**30:.1f} GB")
# 打开 TF32（Ampere 及以后，卷积提速 10~20%，对 mAP 影响 <0.2 点，论文需在实现细节里声明）
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
torch.backends.cudnn.benchmark = True
x = torch.randn(4096, 4096, device="cuda")
print(f"    matmul 4096^2 OK, {float((x@x).sum())*0:.0f}")
print("    ✓ GPU 可用")
PY

say "5/6 预训练权重"
if [[ "$SKIP_WEIGHTS" -eq 1 ]]; then
  warn "按参数跳过"
else
  for w in yolov8n.pt yolov8s.pt; do
    if [[ -f "$PROJ/$w" && $(stat -c%s "$PROJ/$w") -gt 3000000 ]]; then
      ok "$w 已存在（$(du -h "$PROJ/$w" | cut -f1)）"
    else
      "$PY" - "$w" <<'PY' || warn "$w 下载失败：手动下载后放到工程根目录（否则训练静默随机初始化）"
import os, sys, urllib.request
name = sys.argv[1]
cands = [
    f"https://hf-mirror.com/Ultralytics/YOLOv8/resolve/main/{name}",
    f"https://gh-proxy.com/https://github.com/ultralytics/assets/releases/download/v8.4.0/{name}",
    f"https://github.com/ultralytics/assets/releases/download/v8.4.0/{name}",
]
for u in cands:
    try:
        urllib.request.urlretrieve(u, name)
        if os.path.getsize(name) > 3_000_000:
            print(f"    已下载 {name}（{os.path.getsize(name)/2**20:.1f} MB）")
            sys.exit(0)
    except Exception as e:
        print(f"    {u.split('/')[2]} 失败: {e}")
sys.exit(1)
PY
    fi
  done
fi

say "6/6 数据自检"
if [[ -f datasets/NEU-DET/data.yaml ]]; then
  TR=$(find datasets/NEU-DET/images/train -type f 2>/dev/null | wc -l)
  VA=$(find datasets/NEU-DET/images/val   -type f 2>/dev/null | wc -l)
  TE=$(find datasets/NEU-DET/images/test  -type f 2>/dev/null | wc -l)
  ok "NEU-DET: train=$TR val=$VA test=$TE（应为 1260 / 360 / 180）"
  [[ "$TR" -eq 1260 ]] || warn "train 数量异常，检查 data/prepare_neudet.py 是否按 stem 去重"
else
  warn "datasets/NEU-DET/data.yaml 不存在：先跑 python -m data.prepare_neudet --src <原始 NEU-DET 目录>"
fi

cat <<EOF

────────────────────────────────────────────────────────────
setup 完成。接下来三条命令：

  source "$VENV/bin/activate"
  python tools/monitor.py --name base_yolov8s --watch        # 另开一个终端看进度
  bash scripts/run_baseline.sh                               # 后台跑 100 epoch 基线

想改端口/会话：nohup 方式见 scripts/run_baseline.sh --help
────────────────────────────────────────────────────────────
EOF
