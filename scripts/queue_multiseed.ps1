# =============================================================================
# queue_multiseed.ps1 —— 方案 A：4 组配置 × 3 种子 × 200 epoch，排队跑通宵
#
# 用法：
#   pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\queue_multiseed.ps1
#   pwsh ... -File scripts\queue_multiseed.ps1 -Epochs 200 -Seeds "0,1,2"
#
# 12 个任务，每个约 50~55 分钟（4060 Laptop / 640 / 200 epoch），总计约 10~11 小时。
# 每个任务训完自动 eval_report，结果在 runs\<name>\report\metrics.json。
# 全部跑完可用：python tools\aggregate_seeds.py --root runs --epochs-tag 200
# =============================================================================
param(
  [int]$Epochs = 200,
  [string]$Seeds = "0,1,2",
  [string]$Device = "0"
)
$ErrorActionPreference = "Continue"

$PROJ = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $PROJ
$Log = "runs\multiseed_queue.log"

function Log($m) {
  $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m
  Add-Content -Path $Log -Value $line -Encoding utf8
  Write-Host $line
}

# 配置顺序：先把基线三个种子跑完（约 2.6 小时就能看到第一批结果），再跑各模块
$jobs = @(
  @{ Tag = "base";  Config = "configs\baseline.yaml" },
  @{ Tag = "d1";    Config = "configs\d1_only.yaml" },
  @{ Tag = "d3";    Config = "configs\d3_only.yaml" },
  @{ Tag = "d1d3";  Config = "configs\default.yaml"  }
)
$seedList = $Seeds.Split(",") | ForEach-Object { [int]$_.Trim() }

Log ("方案 A 启动：{0} 组配置 × {1} 个种子 × {2} epoch，共 {3} 个任务" -f `
     $jobs.Count, $seedList.Count, $Epochs, ($jobs.Count * $seedList.Count))

$done = 0
foreach ($j in $jobs) {
  foreach ($s in $seedList) {
    $name = "{0}_s{1}" -f $j.Tag, $s
    if (Test-Path "runs\$name\report\metrics.json") {
      Log "$name 已有报告，跳过"; $done++; continue
    }
    Log ("开始 {0}（seed={1}, {2} epoch, {3}）" -f $name, $s, $Epochs, $j.Config)
    & pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "run_baseline.ps1") `
        -Name $name -Config $j.Config -Device $Device -Epochs $Epochs -Seed $s
    Log ("{0} 结束，退出码 {1}" -f $name, $LASTEXITCODE)
    $done++
    Log ("进度 {0}/{1}" -f $done, ($jobs.Count * $seedList.Count))
  }
}

Log "全部完成。下一步：python tools\aggregate_seeds.py"
