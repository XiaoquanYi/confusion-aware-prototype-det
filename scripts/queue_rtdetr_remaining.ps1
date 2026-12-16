# =============================================================================
# queue_rtdetr_remaining.ps1 —— RT-DETR 剩余折次自动衔接队列
#
# 背景：fold1 已在独立后台任务中运行（同进程训练+评估）。本脚本先等待 fold1
#       完全结束（metrics.json 出现，或进程消失），再严格串行依次跑 fold2/3/4，
#       避免两个训练同时运行导致 8GB 显存 OOM。
#
# 同口径：tools.run_rtdetr，200 epoch / batch4 / imgsz640 / seed0 / workers2 /
#         fp32（AMP 关），optimizer=auto 自动选 AdamW(lr=0.001)，与 fold0/1 一致。
#
# 用法：
#   pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\queue_rtdetr_remaining.ps1
# =============================================================================
$ErrorActionPreference = "Continue"

$PROJ = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $PROJ
$py = ".venv-gpu\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$Log = "runs\rtdetr_remaining_queue.log"

function Log($m) {
  $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m
  Add-Content -Path $Log -Value $line -Encoding utf8
  Write-Host $line
}

function Get-FoldProcs([int]$k) {
  Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -like "*run_rtdetr*" -and $_.CommandLine -like "*--fold $k*" }
}

Log "RT-DETR 剩余折次队列启动，先等待 fold1 结束，再依次 fold2 -> fold3 -> fold4"

# ---------------------------------------------------------------------------
# 1) 等待 fold1 结束：metrics.json 出现=成功；进程全部消失但无报告=崩溃，避免死等
# ---------------------------------------------------------------------------
$fold1Rep = "runs\cv_f1_rtdetr\report\metrics.json"
while ($true) {
  if (Test-Path $fold1Rep) { Log "fold1 metrics.json 已出现，判定 fold1 完成"; break }
  $p1 = Get-FoldProcs 1
  if (-not $p1) { Log "警告：fold1 进程已消失且未产出 metrics.json，疑似崩溃；继续后续折次（fold1 稍后单独补）"; break }
  Start-Sleep -Seconds 30
}

# ---------------------------------------------------------------------------
# 2) 严格串行依次跑 fold2 / fold3 / fold4
# ---------------------------------------------------------------------------
foreach ($k in 2, 3, 4) {
  $name = "cv_f${k}_rtdetr"
  $rep = "runs\$name\report\metrics.json"

  if (Test-Path $rep) { Log "$name 已有 metrics.json，跳过"; continue }

  # 确保没有同折残留进程占用 GPU
  $stale = Get-FoldProcs $k
  if ($stale) { Log "等待 $name 残留进程退出..."; $stale | ForEach-Object { Wait-Process -Id $_.ProcessId -ErrorAction SilentlyContinue } }

  Log "启动 $name（fold=$k, 200ep, batch4, 640, seed0, workers2, fp32）"
  $rlog = "runs\${name}_queue_log.txt"
  & $py -m tools.run_rtdetr --fold $k --epochs 200 --batch 4 --imgsz 640 --seed 0 --workers 2 2>&1 |
    Tee-Object -FilePath $rlog -Append
  $code = $LASTEXITCODE

  if (Test-Path $rep) {
    Log "$name 完成（退出码 $code）"
  } else {
    Log "$name 失败：未产出 metrics.json（退出码 $code）；继续下一折"
  }

  # 留出显存/进程清理时间，再启动下一折
  Start-Sleep -Seconds 10
}

Log "RT-DETR 剩余折次队列结束。汇总：python tools\cv_stats.py --tags base,v8n,rtdetr"
