# =============================================================================
# queue_cv.ps1 —— NEU-DET 全量 5 折交叉验证队列（4 组配置 × 5 折 × 200 epoch = 20 个 run）
#
# 背景：官方划分只有 180 张测试图，图像级 bootstrap 的 CI 宽约 ±3 个点，
#       2~3 个点的提升无法与抽样噪声区分。5 折交叉验证每折 360 张测试图，
#       5 折合计评估 1800 张，配对检验 df=4。
#
# 用法：
#   pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\queue_cv.ps1
#   pwsh ... -File scripts\queue_cv.ps1 -Epochs 200 -Folds "0,1,2,3,4" -Tags "base,d1,d3,d1d3"
#   pwsh ... -File scripts\queue_cv.ps1 -Folds "0"                  # 只跑第 0 折（约 3 小时）
#
# 产物：runs\cv_f<fold>_<tag>\{best.pt,last.pt,train_log.csv,report\metrics.json}
# 汇总：python tools\cv_stats.py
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
$Log = "runs\cv_queue.log"

function Log($m) {
  $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m
  Add-Content -Path $Log -Value $line -Encoding utf8
  Write-Host $line
}

$cfgMap = @{
  "base" = "configs\baseline.yaml"
  "d1"   = "configs\d1_only.yaml"
  "d3"   = "configs\d3_only.yaml"
  "d1d3" = "configs\default.yaml"
}

$foldList = $Folds.Split(",") | ForEach-Object { [int]$_.Trim() }
$tagList  = $Tags.Split(",")  | ForEach-Object { $_.Trim() }
$py = ".venv-gpu\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

$total = $foldList.Count * $tagList.Count
Log ("5 折 CV 启动：{0} 折 × {1} 配置 × {2} epoch，共 {3} 个 run" -f `
     $foldList.Count, $tagList.Count, $Epochs, $total)

$done = 0
foreach ($k in $foldList) {
  foreach ($t in $tagList) {
    $name = "cv_f{0}_{1}" -f $k, $t
    $root = "datasets\NEU-DET_cv\fold{0}" -f $k
    $rep  = "runs\$name\report\metrics.json"
    $done++
    if (Test-Path $rep) { Log "$name 已有报告，跳过（$done/$total）"; continue }

    # 断点续训：有 last.pt 且没有报告时从上次 epoch 接着跑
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
      Log ("{0} 评估中" -f $name)
      & $py -m tools.eval_report --weights "runs\$name\best.pt" --config $cfgMap[$t] `
          --root $root --split both --out "runs\$name\report" --device $Device 2>&1 | Tee-Object -FilePath $rlog -Append
      if (Test-Path $rep) { Log ("{0} 完成  [{1}/{2}]" -f $name, $done, $total) }
      else { Log ("{0} 评估失败，无 metrics.json" -f $name) }
    } else {
      Log ("{0} 没有 best.pt，跳过评估" -f $name)
    }
  }
}

Log "5 折 CV 全部完成。下一步：python tools\cv_stats.py"
