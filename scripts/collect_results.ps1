# 把正式五折指标从 runs/ 归集到 results/（随 git 公开，供审稿人核对数字）。
# 可重复运行：云端 RT-DETR 五折补齐后再次执行即可刷新，未齐的折次只告警不报错。
[CmdletBinding()]
param(
    [string[]]$Tags = @('base', 'd1', 'd3', 'd1d3', 'v8n', 'rtdetr'),
    [int[]]$Folds = 0..4
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$runs = Join-Path $root 'runs'
$out = Join-Path $root 'results'
$perFold = Join-Path $out 'per_fold'

New-Item -ItemType Directory -Force -Path $out, $perFold | Out-Null

# 1) 汇总文件（注意 best-on-val 与 final-epoch 两套口径分开命名，不混用）
$summaryFiles = @(
    @{ src = 'cv_stats_last.json';        dst = 'cv_stats_last.json' },
    @{ src = 'cv_stats.json';             dst = 'cv_stats_best.json' },
    @{ src = 'bootstrap_ci_cv.json';      dst = 'bootstrap_ci_cv.json' },
    @{ src = 'gc10_cv_stats_last.json';   dst = 'gc10_cv_stats_last.json' },
    @{ src = 'cv_table_last.csv';         dst = 'cv_table_last.csv' }
)
foreach ($f in $summaryFiles) {
    $s = Join-Path $runs $f.src
    if (Test-Path $s) {
        Copy-Item -LiteralPath $s -Destination (Join-Path $out $f.dst) -Force
        Write-Host "OK 汇总 $($f.dst)"
    } else {
        Write-Warning "缺失汇总文件：$($f.src)"
    }
}

# 2) 各折 metrics.json（只认正式命名 cv_f<k>_<tag>，自动排除 smoke/interrupted 等目录）
$copied = 0
$missing = 0
foreach ($tag in $Tags) {
    foreach ($k in $Folds) {
        $name = "cv_f${k}_${tag}"
        $s = Join-Path $runs "$name\report\metrics.json"
        if (Test-Path $s) {
            Copy-Item -LiteralPath $s -Destination (Join-Path $perFold "${name}_metrics.json") -Force
            $copied++
        } else {
            Write-Warning "未齐：$name（等对应折次跑完后重跑本脚本）"
            $missing++
        }
    }
}
Write-Host "各折 metrics 已复制 $copied 个，未齐 $missing 个。"
