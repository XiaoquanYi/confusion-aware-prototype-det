# =============================================================================
# queue_ablation.ps1 —— 消融队列：等 d1d3_neu 跑完，自动接着跑 d1_only、d3_only
#
# 用法（后台跑，不用一直守着）：
#   pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\queue_ablation.ps1
#
# 逻辑：
#   1) 轮询 runs\d1d3_neu\train_log.csv，等到写满 100 行（或进程消失）才进入下一步
#   2) 依次执行 d1_only、d3_only，每组跑完自动调用 eval_report 出 metrics
#   3) 全程追加日志到 runs\queue_log.txt
#
# 每组约 28 分钟（4060 Laptop / 640 / 100 epoch），两组共约 1 小时。
# =============================================================================
param(
  [string]$WaitFor = "d1d3_neu",
  [int]$ExpectedEpochs = 100,
  [int]$PollSeconds = 30
)
$ErrorActionPreference = "Continue"

$PROJ = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $PROJ
$QueueLog = Join-Path $PROJ "runs\queue_log.txt"

function Log($m) {
  $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m
  Write-Host $line
  Add-Content -Path $QueueLog -Value $line -Encoding utf8
}

Log "队列启动，先等 $WaitFor 跑完（目标 $ExpectedEpochs epoch）"

# 1) 等待前一个任务
while ($true) {
  $csv = Join-Path $PROJ "runs\$WaitFor\train_log.csv"
  $done = $false
  if (Test-Path $csv) {
    $rows = (Get-Content $csv).Count - 1
    if ($rows -ge $ExpectedEpochs) { $done = $true }
  }
  # 兜底：训练进程已经消失，也算结束（哪怕日志行数不够）
  $running = Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
             Where-Object { $_.CommandLine -like "*--name $WaitFor*" }
  if (-not $running -and (Test-Path $csv)) { $done = $true }
  if ($done) { break }
  Start-Sleep -Seconds $PollSeconds
}
Log "$WaitFor 已结束，开始跑消融"

# 2) 依次跑两个消融（run_baseline.ps1 会在训完自动出报告）
$jobs = @(
  @{ Name = "d1_only"; Config = "configs\d1_only.yaml" },
  @{ Name = "d3_only"; Config = "configs\d3_only.yaml" }
)
foreach ($j in $jobs) {
  Log ("开始 {0}（{1}）" -f $j.Name, $j.Config)
  # 注意：run_baseline.ps1 自己会 Tee 到 runs\<name>_log.txt，这里不能再重定向同一文件
  & pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "run_baseline.ps1") `
      -Name $j.Name -Config $j.Config -Device 0
  Log ("{0} 结束，退出码 {1}" -f $j.Name, $LASTEXITCODE)
}

Log "全部消融完成，可运行 python tools/monitor.py 逐个查看，或看 runs\*_report\metrics.json"
