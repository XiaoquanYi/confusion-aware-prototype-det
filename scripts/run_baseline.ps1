# =============================================================================
# run_baseline.ps1 —— 一键跑基线（可断点续训，可后台，可自动出报告）
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\run_baseline.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\run_baseline.ps1 -Name d1d3_neu -Config configs\default.yaml
#   powershell -ExecutionPolicy Bypass -File scripts\run_baseline.ps1 -Detach
#   powershell -ExecutionPolicy Bypass -File scripts\run_baseline.ps1 -Resume runs\base_yolov8s\last.pt
#
# 断点续训：不给 -Resume 时，若 runs\<Name>\last.pt 存在则自动续训
#           engine/train.py 会恢复 model / optimizer / extra / epoch / best / 学习率进度
# =============================================================================
param(
  [string]$Name    = "base_yolov8s",
  [string]$Config  = "configs\baseline.yaml",
  [string]$Device  = "0",
  [string]$Resume  = "",
  [int]$Epochs     = 0,      # >0 时覆盖配置里的 epochs
  [int]$Seed       = -1,     # >=0 时覆盖配置里的 train.seed
  [switch]$Detach,
  [switch]$NoEval
)
$ErrorActionPreference = "Stop"

$PROJ = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $PROJ

function Say($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }
function Ok($m)  { Write-Host "    √ $m" -ForegroundColor Green }
function Warn($m){ Write-Host "    ! $m" -ForegroundColor Yellow }
function Die($m) { Write-Host "`n[X] $m" -ForegroundColor Red; exit 1 }

$py = "python"
if (Test-Path ".venv-gpu\Scripts\python.exe") { $py = ".venv-gpu\Scripts\python.exe" }

Say "1/4 环境自检"
$chk = @'
import torch
assert torch.cuda.is_available(), "torch.cuda.is_available() == False"
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
torch.backends.cudnn.benchmark = True
free, total = torch.cuda.mem_get_info()
print(f"    torch {torch.__version__} | {torch.cuda.get_device_name(0)} | 显存 {total/2**30:.1f}GB / 空闲 {free/2**30:.1f}GB")
'@
$chk | & $py -
if ($LASTEXITCODE -ne 0) { Die "GPU 不可用：先跑 scripts\setup_gpu.ps1" }
Ok "CUDA 可用"

if (-not (Test-Path $Config)) { Die "配置文件不存在：$Config" }
Ok "配置 $Config"

if (-not (Test-Path "datasets\NEU-DET\data.yaml")) { Die "数据未就绪：datasets\NEU-DET\data.yaml 缺失" }
$tr = (Get-ChildItem "datasets\NEU-DET\images\train" -File).Count
$va = (Get-ChildItem "datasets\NEU-DET\images\val" -File).Count
Ok "数据 train=$tr val=$va"

# 预训练权重必须真实存在，否则静默随机初始化
$readPre = "import sys,yaml;cfg=yaml.safe_load(open(sys.argv[1],encoding='utf-8'));print(cfg.get('model',{}).get('pretrained') or '')"
$pre = ("$(& $py -c $readPre $Config)").Trim()
if ($pre -and -not (Test-Path $pre)) {
  Warn "缺预训练权重 $pre —— 尝试下载"
  & $py -c "import sys,shutil;from ultralytics.utils.downloads import attempt_download_asset as a;p=a(sys.argv[1]);shutil.copy(p,sys.argv[1]);print('    ok',sys.argv[1])" $pre
  if ($LASTEXITCODE -ne 0) { Die "下载失败：请手动下载 $pre 放到工程根目录" }
}
if ($pre) { Ok "权重 $pre" }

Say "2/4 训练任务：$Name"
New-Item -ItemType Directory -Force -Path "runs\$Name" | Out-Null

if (-not $Resume -and (Test-Path "runs\$Name\last.pt")) {
  $Resume = "runs\$Name\last.pt"
  Warn "检测到已有 last.pt → 自动断点续训"
}

$cmd = @("-m", "engine.train", "--config", $Config, "--name", $Name, "--device", $Device)
if ($Epochs -gt 0) { $cmd += @("--epochs", "$Epochs"); Ok "epochs 覆盖为 $Epochs" }
if ($Seed -ge 0)   { $cmd += @("--seed", "$Seed");     Ok "seed 覆盖为 $Seed" }
if ($Resume) {
  if (-not (Test-Path $Resume)) { Die "断点文件不存在：$Resume" }
  $cmd += @("--resume", $Resume)
  Ok "从 $Resume 续训（epoch / optimizer / best 均会恢复）"
} else { Ok "从头训练" }

$log = "runs\${Name}_log.txt"
"命令：$py $($cmd -join ' ')" | Tee-Object -FilePath $log -Append | Out-Null
"日志：$log" | Tee-Object -FilePath $log -Append | Out-Null

if ($Detach) {
  $p = Start-Process -FilePath $py -ArgumentList $cmd -NoNewWindow -PassThru `
        -RedirectStandardOutput "runs\$Name\stdout.txt" -RedirectStandardError "runs\$Name\stderr.txt"
  $p.Id | Out-File "runs\$Name\pid" -Encoding ascii
  Ok "已后台启动，PID $($p.Id)"
  Write-Host "    看进度：python tools\monitor.py --name $Name --watch"
  Write-Host "    看日志：Get-Content runs\$Name\stdout.txt -Wait"
  Write-Host "    停止：  Stop-Process -Id $($p.Id)"
  exit 0
}

Say "3/4 训练中（Ctrl+C 可中断，下次自动续训）"
& $py @cmd 2>&1 | Tee-Object -FilePath $log -Append
if ($LASTEXITCODE -ne 0) { Warn "训练进程退出码 $LASTEXITCODE（手动中断可忽略，last.pt 已保留）" }

Say "4/4 评估出表"
if (-not $NoEval -and (Test-Path "runs\$Name\best.pt")) {
  & $py -m tools.eval_report --weights "runs\$Name\best.pt" --config $Config `
      --split both --out "runs\$Name\report" --device $Device 2>&1 | Tee-Object -FilePath $log -Append

  $sum = @'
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
'@
  $sum | & $py - $Name
} else { Warn "跳过评估（无 best.pt 或 -NoEval）" }

Ok "完成。产物在 runs\$Name\"
