# =============================================================================
# setup_gpu.ps1 —— GPU 机器从零到可训练（Windows 10/11 + NVIDIA 显卡）
#
# 做什么：
#   1) 体检：Python / GPU 驱动 / 磁盘
#   2) 建独立虚拟环境 .venv-gpu（不污染系统 Python）
#   3) 装 CUDA 版 torch + torchvision（按驱动能力自动选 cu121 / cu124 / cu118）
#   4) 装 requirements.txt 其余依赖
#   5) 下 yolov8n.pt / yolov8s.pt 预训练权重
#   6) 自检 + 下一步命令
#
# 用法（在工程根目录）：
#   powershell -ExecutionPolicy Bypass -File scripts\setup_gpu.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\setup_gpu.ps1 -Cuda 121
#   powershell -ExecutionPolicy Bypass -File scripts\setup_gpu.ps1 -Mirror
# =============================================================================
param(
  [string]$Cuda   = "auto",
  [string]$Venv   = "",
  [string]$TorchSource = "auto",   # auto / mirror / official
  [string]$TorchVer = "2.6.0",     # 镜像源上钉死的大版本
  [string]$TvVer    = "0.21.0",
  [switch]$Mirror,
  [switch]$NoWeights
)
$ErrorActionPreference = "Stop"

$PROJ = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $PROJ
if (-not $Venv) { $Venv = Join-Path $PROJ ".venv-gpu" }

function Say($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }
function Ok($m)  { Write-Host "    √ $m" -ForegroundColor Green }
function Warn($m){ Write-Host "    ! $m" -ForegroundColor Yellow }
function Die($m) { Write-Host "`n[X] $m" -ForegroundColor Red; exit 1 }
$PipArgs = @()
if ($Mirror) { $PipArgs = @("-i", "https://pypi.tuna.tsinghua.edu.cn/simple") }

Say "0/6 体检"
$pyExe = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $pyExe) { Die "没有 python：先装 Python 3.10/3.11（勾选 Add to PATH）" }
Ok "Python: $(& python -V)"

$nv = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if (-not $nv) {
  # 有些机器的 PATH 里没有 System32，直接按标准路径找
  foreach ($p in @("$env:SystemRoot\System32\nvidia-smi.exe", "$env:ProgramFiles\NVIDIA Corporation\NVSMI\nvidia-smi.exe")) {
    if (Test-Path $p) { $nv = Get-Item $p; break }
  }
}
if (-not $nv) { Die "没检测到 nvidia-smi：该机器没装 NVIDIA 驱动或没有独显，无法 CUDA 训练" }
$nvExe = $nv.Source
if (-not $nvExe) { $nvExe = $nv.FullName }
$gpu  = (& $nvExe --query-gpu=name --format=csv,noheader | Select-Object -First 1)
$drv  = (& $nvExe --query-gpu=driver_version --format=csv,noheader | Select-Object -First 1)
Ok "GPU: $gpu（驱动 $drv）"

$sup = (& $nvExe | Select-String -Pattern "CUDA Version:\s*([0-9]+\.[0-9]+)" |
        Select-Object -First 1).Matches.Groups[1].Value
if (-not $sup) { $sup = "12.2" }
if ($Cuda -eq "auto") {
  $maj, $min = $sup.Split(".")
  $tag = if ([int]$maj -ge 13 -or ([int]$maj -eq 12 -and [int]$min -ge 4)) { "124" }
         elseif ([int]$maj -eq 12) { "121" } else { "118" }
  Ok "驱动最高 CUDA $sup → 选 cu$tag"
} else { $tag = $Cuda; Ok "手动指定 cu$tag（驱动最高 CUDA $sup）" }

$free = (Get-PSDrive -Name ($PROJ.Substring(0,2).TrimEnd(':'))).Free
if ($free -lt 8GB) { Warn "可用磁盘 $([math]::Round($free/1GB,1))GB，建议 >=10GB" }
else { Ok "磁盘 $([math]::Round($free/1GB,1))GB" }

Say "1/6 虚拟环境：$Venv"
$vpy = Join-Path $Venv "Scripts\python.exe"
if (-not (Test-Path $vpy)) {
  & python -m venv $Venv
  if ($LASTEXITCODE -ne 0) { Die "建 venv 失败" }
  Ok "已创建"
} else { Ok "已存在，复用" }

& $vpy -m pip install -q --upgrade pip setuptools wheel @PipArgs
Ok "pip $(& $vpy -m pip -V)"

Say "2/6 安装 CUDA 版 torch（cu$tag，约 2.5GB）"
# 关键：必须用 +cuXXX 的本地版本号钉死。
# 否则 pip 会优先从 PyPI/清华源挑到 CPU 版 torch（体积只有 120MB，装完 cuda.is_available() 为 False）。
$installed = $false
if ($TorchSource -ne "official") {
  Write-Host "    尝试镜像源（mirror.sjtu.edu.cn，实测约 15 MB/s）…"
  & $vpy -m pip install "torch==$TorchVer+cu$tag" "torchvision==$TvVer+cu$tag" `
    --find-links "https://mirror.sjtu.edu.cn/pytorch-wheels/cu$tag/torch/" `
    --find-links "https://mirror.sjtu.edu.cn/pytorch-wheels/cu$tag/torchvision/" @PipArgs
  if ($LASTEXITCODE -eq 0) { $installed = $true; Ok "torch 装完（镜像源）" }
  else { Warn "镜像源失败，回落官方源" }
}
if (-not $installed) {
  & $vpy -m pip install torch torchvision --index-url "https://download.pytorch.org/whl/cu$tag"
  if ($LASTEXITCODE -ne 0) { Die "torch 安装失败：检查网络，或改用 -Cuda 118 再试" }
  Ok "torch 装完（官方源）"
}

Say "3/6 安装其余依赖"
if (Test-Path "requirements.txt") {
  & $vpy -m pip install -r requirements.txt @PipArgs
  Ok "requirements.txt 完成"
} else { Warn "没找到 requirements.txt" }

Say "4/6 CUDA 自检"
$check = @'
import torch
print(f"    torch {torch.__version__}  /  cuda {torch.version.cuda}")
assert torch.cuda.is_available(), "torch.cuda.is_available() == False"
print(f"    device: {torch.cuda.get_device_name(0)}  /  显存 {torch.cuda.get_device_properties(0).total_memory/2**30:.1f} GB")
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
torch.backends.cudnn.benchmark = True
x = torch.randn(4096, 4096, device="cuda")
print("    matmul 4096^2 OK")
print("    √ GPU 可用")
'@
$check | & $vpy -
if ($LASTEXITCODE -ne 0) { Die "torch 看不到 GPU，见上面报错" }

Say "5/6 预训练权重"
$ProgressPreference = "SilentlyContinue"
function Get-Weight([string]$name) {
  if (Test-Path $name) {
    $mb = [math]::Round((Get-Item $name).Length / 1MB, 1)
    if ($mb -ge 3) { Ok "$name 已存在（$mb MB）"; return }
    Warn "$name 存在但只有 $mb MB，可能下载不完整，重下"
    Remove-Item $name -Force
  }
  # GitHub 直连在国内经常 10054 断流；先走镜像，最后回落官方
  $cands = @(
    "https://hf-mirror.com/Ultralytics/YOLOv8/resolve/main/$name",
    "https://gh-proxy.com/https://github.com/ultralytics/assets/releases/download/v8.4.0/$name",
    "https://github.com/ultralytics/assets/releases/download/v8.4.0/$name"
  )
  foreach ($u in $cands) {
    try {
      Invoke-WebRequest $u -OutFile $name -TimeoutSec 180
      if ((Get-Item $name).Length -ge 3MB) { Ok "$name 下载成功（$([math]::Round((Get-Item $name).Length/1MB,1)) MB）"; return }
    } catch { Warn "$name 从 $($u.Split('/')[2]) 下载失败" }
  }
  Warn "$name 全部源都失败：手动下载后放到工程根目录（否则训练静默随机初始化，论文不可用）"
}
if ($NoWeights) { Warn "按参数跳过" }
else { foreach ($w in @("yolov8n.pt", "yolov8s.pt")) { Get-Weight $w } }

Say "6/6 数据自检"
if (Test-Path "datasets\NEU-DET\data.yaml") {
  $tr = (Get-ChildItem "datasets\NEU-DET\images\train" -File -ErrorAction SilentlyContinue).Count
  $va = (Get-ChildItem "datasets\NEU-DET\images\val"   -File -ErrorAction SilentlyContinue).Count
  $te = (Get-ChildItem "datasets\NEU-DET\images\test"  -File -ErrorAction SilentlyContinue).Count
  Ok "NEU-DET: train=$tr val=$va test=$te（应为 1260 / 360 / 180）"
  if ($tr -ne 1260) { Warn "train 数量异常：检查 data/prepare_neudet.py 是否按 stem 去重" }
} else {
  Warn "datasets\NEU-DET\data.yaml 不存在：先跑 python -m data.prepare_neudet --src <原始 NEU-DET 目录>"
}

Write-Host @"

────────────────────────────────────────────────────────────
setup 完成。接下来三条命令（新开三个 PowerShell 窗口）：

  .\.venv-gpu\Scripts\Activate.ps1
  python tools\monitor.py --name base_yolov8s --watch
  powershell -ExecutionPolicy Bypass -File scripts\run_baseline.ps1

────────────────────────────────────────────────────────────
"@ -ForegroundColor Cyan
