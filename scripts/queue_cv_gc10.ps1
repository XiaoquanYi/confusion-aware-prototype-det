# =============================================================================
# queue_cv_gc10.ps1 —— GC10-DET 跨数据集 5 折交叉验证队列
#   4 配置 × 5 折 × 200 epoch = 20 个 run（每个约 70~80 分钟，总计约 24 小时）
#
# 与 NEU-DET 队列的差异：
#   - 数据根 datasets\GC10-DET_cv\fold<k>（10 类，2292 张，2048x1000 原图）
#   - run 名加 gc10_ 前缀，避免与 NEU 的 cv_f*_* 冲突
#   - 同时产出 report\metrics.json（best.pt）与 report\metrics_last.json（末轮，主口径）
#
# 用法：
#   pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\queue_cv_gc10.ps1
#   pwsh ... -File scripts\queue_cv_gc10.ps1 -Folds "0" -Tags "base,d3"
# =============================================================================
param(
  [int]$Epochs = 200,
  [string]$Folds = "0,1,2,3,4",
  [string]$Tags = "base,d1,d3,d1d3",
  [string]$Device = "0",
  [int]$Seed = 0
)
$ErrorActionPreference = "Continue"

$PROJ = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $PROJ
$Log = "runs\gc10_queue.log"

function Log($m) {
  $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m
  Add-Content -Path $Log -Value $line -Encoding utf8
  Write-Host $line
}

$cfgMap = @{
  "base" = "configs\gc10_base.yaml"
  "d1"   = "configs\gc10_d1.yaml"
  "d3"   = "configs\gc10_d3.yaml"
  "d1d3" = "configs\gc10_d1d3.yaml"
  "d3w"  = "configs\gc10_d3w.yaml"
}

$foldList = $Folds.Split(",") | ForEach-Object { [int]$_.Trim() }
$tagList  = $Tags.Split(",")  | ForEach-Object { $_.Trim() }
$py = ".venv-gpu\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

$total = $foldList.Count * $tagList.Count
Log ("GC10-DET 5 折 CV 启动：{0} 折 × {1} 配置 × {2} epoch，共 {3} 个 run" -f `
     $foldList.Count, $tagList.Count, $Epochs, $total)

$done = 0
$t0 = Get-Date
foreach ($k in $foldList) {
  foreach ($t in $tagList) {
    $name = "gc10_cv_f{0}_{1}" -f $k, $t
    $root = "datasets\GC10-DET_cv\fold{0}" -f $k
    $repLast = "runs\$name\report\metrics_last.json"
    $done++
    if ((Test-Path $repLast) -and (Test-Path "runs\$name\report\metrics.json")) {
      Log "$name 已有两份报告，跳过（$done/$total）"; continue
    }

    $resume = ""
    if (Test-Path "runs\$name\last.pt") { $resume = "runs\$name\last.pt"; Log "$name 检测到 last.pt -> 续训" }

    $rlog = "runs\${name}_log.txt"
    $trainArgs = @("-m", "engine.train", "--config", $cfgMap[$t], "--name", $name,
                   "--root", $root, "--device", $Device, "--epochs", "$Epochs", "--seed", "$Seed")
    if ($resume) { $trainArgs += @("--resume", $resume) }

    Log ("开始 {0}（fold={1}, {2}, {3} epoch）  [{4}/{5}]" -f $name, $k, $cfgMap[$t], $Epochs, $done, $total)
    "命令：$py $($trainArgs -join ' ')" | Out-File -FilePath $rlog -Append -Encoding utf8
    & $py @trainArgs 2>&1 | Tee-Object -FilePath $rlog -Append
    $rc = $LASTEXITCODE
    if ($rc -ne 0) { Log ("{0} 训练退出码 {1}（last.pt 已保留，可续训）" -f $name, $rc) }

    if (Test-Path "runs\$name\best.pt") {
      Log ("{0} 评估 best.pt（敏感性口径）" -f $name)
      & $py -m tools.eval_report --weights "runs\$name\best.pt" --config $cfgMap[$t] `
          --root $root --split both --out "runs\$name\report" --device $Device 2>&1 | Tee-Object -FilePath $rlog -Append
    } else {
      Log ("{0} 没有 best.pt，跳过 best 评估" -f $name)
    }
    if (Test-Path "runs\$name\last.pt") {
      Log ("{0} 评估 last.pt（主口径）" -f $name)
      & $py -m tools.eval_last_cv --dataset gc10 --folds "$k" --tags "$t" --device $Device 2>&1 | Tee-Object -FilePath $rlog -Append
    }
    if (Test-Path $repLast) {
      Log ("{0} 完成  [{1}/{2}]  已用 {3} h" -f $name, $done, $total,
           [math]::Round(((Get-Date) - $t0).TotalHours, 1))
    } else {
      Log ("{0} 缺少 metrics_last.json，请检查" -f $name)
    }
  }
}

Log ("GC10-DET 5 折 CV 全部结束，总耗时 {0} h。下一步：python tools\cv_stats.py --dataset gc10" -f `
     [math]::Round(((Get-Date) - $t0).TotalHours, 1))
