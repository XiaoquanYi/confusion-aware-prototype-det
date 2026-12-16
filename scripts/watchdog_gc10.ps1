# =============================================================================
# watchdog_gc10.ps1 —— 每 10 分钟由计划任务调用一次，检查 GC10 队列是否还活着
#
# 背景：这台机器夜间会休眠/锁屏，宿主 PowerShell 被杀后队列静默停止，
#       但 last.pt 完好，可以续训。这个脚本只做一件事：
#       发现"没有训练进程"且"还没跑完"→ 重新拉起 queue_cv_gc10.ps1。
#
# 判定：
#   - runs\gc10_done.flag 存在        → 已全部完成，什么都不做
#   - 有进程命令行含 engine.train      → 正在训练，什么都不做
#   - 有进程命令行含 queue_cv_gc10     → 队列在跑（可能在评估），什么都不做
#   - 其余情况                        → 拉起队列
# =============================================================================
$ErrorActionPreference = "SilentlyContinue"
# 工程根 = 本脚本所在 scripts/ 的上一级；脚本随工程拷贝到任意机器均可自适应
$PROJ = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $PROJ
$wdLog = Join-Path $PROJ "runs\gc10_watchdog.log"
function WLog($m) {
  Add-Content -Path $wdLog -Value ("[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m) -Encoding utf8
}

if (Test-Path (Join-Path $PROJ "runs\gc10_done.flag")) { exit 0 }

$busy = Get-CimInstance Win32_Process | Where-Object {
  $_.CommandLine -and ($_.CommandLine -match "engine\.train" -or $_.CommandLine -match "queue_cv_gc10")
}
if ($busy) { exit 0 }

# 确认还有没跑完的 run（缺 metrics_last.json 的 fold/tag 组合）
$missing = 0
foreach ($k in 0..4) {
  foreach ($t in @("base", "d1", "d3", "d1d3")) {
    if (-not (Test-Path (Join-Path $PROJ "runs\gc10_cv_f$k`_$t\report\metrics_last.json"))) { $missing++ }
  }
}
if ($missing -eq 0) { exit 0 }

WLog "未检测到训练进程，缺 $missing 个 run 报告 -> 重新拉起队列"
$exe = "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
Start-Process -FilePath $exe -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass",
  "-File", "$PROJ\scripts\queue_cv_gc10.ps1", "-Epochs", "200") -WindowStyle Hidden `
  -RedirectStandardOutput (Join-Path $PROJ "runs\_gc10_q_out.txt") `
  -RedirectStandardError  (Join-Path $PROJ "runs\_gc10_q_err.txt")
WLog "队列已由看门狗重启"
