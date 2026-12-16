# =============================================================================
# queue_external.ps1 —— 外部基线 5 折交叉验证队列
#
# 同口径：5 折 × 配置 × 200 epoch，640 / batch 按各模型设定 / seed0
# 产物 runs\cv_f<fold>_<tag>\report\metrics.json（与内部配置同 schema，供 cv_stats 汇总）
#
# runner 三种：
#   engine   —— 自定义 engine.train（仅 YOLOv8 系列头可用）
#   native   —— ultralytics 原生 CLI（RT-DETR），engine.train 不兼容，需独立原生 runner
#   external —— 第三方官方仓（YOLOv10），ultralytics 不原生支持，暂不可用
#
# 用法：
#   pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\queue_external.ps1
#   pwsh ... -File scripts\queue_external.ps1 -Tags "v8n" -Folds "0,1,2,3,4" -Epochs 200
#   pwsh ... -File scripts\queue_external.ps1 -Tags "rtdetr"          # 占位，runner 未实现
#
# 汇总：python tools\cv_stats.py --tags base,v8n,rtdetr
# =============================================================================
param(
  [int]$Epochs = 200,
  [string]$Folds = "0,1,2,3,4",
  [string]$Tags = "v8n",
  [string]$Device = "0",
  [int]$Seed = 0
)
$ErrorActionPreference = "Continue"

$PROJ = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $PROJ
$Log = "runs\cv_external_queue.log"

function Log($m) {
  $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m
  Add-Content -Path $Log -Value $line -Encoding utf8
  Write-Host $line
}

# ---------------------------------------------------------------------------
# tag -> 描述表。status: ready（可跑）/ todo（runner 待实现）/ blocked（环境不支持）
# ---------------------------------------------------------------------------
$runnerMap = @{
  "v8n" = @{
    runner = "engine"; config = "configs\baseline_n.yaml"; status = "ready"
    note   = "纯 YOLOv8n 轻量档基线"
  }
  "rtdetr" = @{
    runner = "native"; model = "rtdetr-l.pt"; config = "configs\rtdetr_l.yaml"; status = "ready"
    note   = "ultralytics 原生 RTDETR，tools/run_rtdetr.py 产出同 schema metrics.json；batch4 本地冒烟通过"
  }
  "v10s" = @{
    runner = "external"; model = "yolov10s"; status = "blocked"
    note   = "ultralytics 不原生支持 YOLOv10（NMS-free 头）；需接官方 YOLOv10 仓，当前不可用"
  }
}

# 为 native runner 生成每折 data.yaml（engine loader 不走 yaml，native CLI 需要）
function Ensure-FoldDataYaml([int]$fold) {
  $root = (Resolve-Path "datasets\NEU-DET_cv\fold$fold").Path
  $yaml = Join-Path $root "data.yaml"
  $names = "crazing, inclusion, patches, pitted_surface, rolled_in_scale, scratches"
  $text = @"
path: $($root -replace '\\','/')
train: images/train
val: images/val
test: images/test
nc: 6
names: [$names]
"@
  if (-not (Test-Path $yaml)) {
    Set-Content -Path $yaml -Value $text -Encoding utf8
    Log "生成 native 数据配置：$yaml"
  }
  return $yaml
}

# engine runner：复用现有 engine.train + eval_report（与 queue_cv.ps1 一致）
function Invoke-EngineRun($desc, [int]$k, [string]$name, [string]$root) {
  $py = ".venv-gpu\Scripts\python.exe"; if (-not (Test-Path $py)) { $py = "python" }
  $rep = "runs\$name\report\metrics.json"
  if (Test-Path $rep) { Log "$name 已有报告，跳过"; return }

  $resume = ""
  if (Test-Path "runs\$name\last.pt") { $resume = "runs\$name\last.pt"; Log "$name 检测到 last.pt -> 续训" }

  $rlog = "runs\${name}_log.txt"
  $trainArgs = @("-m", "engine.train", "--config", $desc.config, "--name", $name,
                 "--root", $root, "--device", $Device, "--epochs", "$Epochs", "--seed", "$Seed")
  if ($resume) { $trainArgs += @("--resume", $resume) }

  "命令：$py $($trainArgs -join ' ')" | Out-File -FilePath $rlog -Append -Encoding utf8
  & $py @trainArgs 2>&1 | Tee-Object -FilePath $rlog -Append
  if ($LASTEXITCODE -ne 0) { Log ("{0} 训练退出码 {1}（last.pt 已保留）" -f $name, $LASTEXITCODE) }

  if (Test-Path "runs\$name\best.pt") {
    Log ("{0} 评估中" -f $name)
    & $py -m tools.eval_report --weights "runs\$name\best.pt" --config $desc.config `
        --root $root --split both --out "runs\$name\report" --device $Device 2>&1 | Tee-Object -FilePath $rlog -Append
    if (Test-Path $rep) { Log "$name 完成" } else { Log "$name 评估失败，无 metrics.json" }
  } else { Log "$name 没有 best.pt，跳过评估" }
}

# native runner：RT-DETR 走 tools/run_rtdetr.py（ultralytics 原生 API），
# 内部完成训练 -> val/test 自评 -> 折算成 eval_report 同 schema 的 metrics.json。
# 8GB 显存冒烟实测：batch4 峰值 3.9GB、约 172s/epoch；batch8 未验证，OOM 再降。
function Invoke-NativeRun($desc, [int]$k, [string]$name) {
  $py = ".venv-gpu\Scripts\python.exe"; if (-not (Test-Path $py)) { $py = "python" }
  $dataYaml = Ensure-FoldDataYaml $k
  $rep = "runs\$name\report\metrics.json"
  if (Test-Path $rep) { Log "$name 已有报告，跳过"; return }

  $rlog = "runs\${name}_log.txt"
  $batch = 4
  $nargs = @("-m", "tools.run_rtdetr", "--fold", "$k", "--epochs", "$Epochs",
             "--batch", "$batch", "--imgsz", "640", "--seed", "$Seed",
             "--workers", "4", "--device", $Device, "--name", $name)
  Log "[$name] native(RT-DETR) 启动 batch=$batch  data=$dataYaml"
  & $py @nargs 2>&1 | Tee-Object -FilePath $rlog -Append
  if ($LASTEXITCODE -ne 0) { Log ("{0} 退出码 {1}" -f $name, $LASTEXITCODE) }
  if (Test-Path $rep) { Log "$name 完成" } else { Log "$name 未产出 metrics.json" }
}

# external runner：YOLOv10，当前 blocked
function Invoke-ExternalRun($desc, [int]$k, [string]$name) {
  Log "[$name] $($desc.note)；跳过。"
}

$foldList = $Folds.Split(",") | ForEach-Object { [int]$_.Trim() }
$tagList  = $Tags.Split(",")  | ForEach-Object { $_.Trim() }
$total = $foldList.Count * $tagList.Count
Log ("外部基线 5 折 CV 启动：{0} 折 × {1} 配置 × {2} epoch，共 {3} 个 run" -f `
     $foldList.Count, $tagList.Count, $Epochs, $total)

$done = 0
foreach ($k in $foldList) {
  foreach ($t in $tagList) {
    $done++
    if (-not $runnerMap.ContainsKey($t)) { Log "未知 tag：$t（跳过）"; continue }
    $desc = $runnerMap[$t]
    $name = "cv_f{0}_{1}" -f $k, $t
    $root = "datasets\NEU-DET_cv\fold{0}" -f $k

    if ($desc.status -eq "blocked") { Invoke-ExternalRun $desc $k $name; continue }
    if ($desc.status -eq "todo")    { Invoke-NativeRun  $desc $k $name; continue }

    Log ("开始 {0}（fold={1}, runner={2}, {3} epoch）  [{4}/{5}]" -f `
         $name, $k, $desc.runner, $Epochs, $done, $total)
    Invoke-EngineRun $desc $k $name $root
  }
}

Log "外部基线队列结束。汇总：python tools\cv_stats.py --tags base,$($Tags -join ',')"
