# Results — 论文配套指标

本目录存放论文中所有报告数字对应的**正式指标文件**，供审稿人逐折核对。数据集图像、训练权重与
运行缓存不随仓分发（见根目录 `.gitignore`），其外部托管链接见根 `README.md` 与稿内 Data availability。

## 汇总文件

| 文件 | 口径 | 用途 |
|---|---|---|
| `cv_stats_last.json` | **final-epoch（last.pt，主口径）** | 主消融表、五折 mean±std、配对 t 检验、逐类 AP |
| `cv_stats_best.json` | best-on-val（best.pt） | 仅用于敏感性分析，不进主表 |
| `bootstrap_ci_cv.json` | 全部 1800 张逐图配对 bootstrap（2000 轮） | 增益 Δ 的置信区间复核 |
| `gc10_cv_stats_last.json` | GC10-DET 迁移五折，final-epoch | 跨数据集泛化（结果为 null，见正文） |
| `cv_table_last.csv` | 主口径表格导出 | 便于快速核对 |

## per_fold/ — 逐折报告

每个配置每折有两个文件：`cv_f<折>_<配置>_metrics_last.json`（final-epoch，主口径）与
`cv_f<折>_<配置>_metrics.json`（best-on-val，敏感性口径）。6 个配置 × 5 折 × 2 口径 = 60 个文件，全部齐全。

- 内部四配置 `base / d1 / d3 / d1d3` 与外部基线 `v8n / rtdetr` 均在同一五折、同一 200 epoch、同一 seed 下完成。

## 口径说明

- **主口径 final-epoch（last.pt）**：所有 6 个配置统一使用固定 200 epoch 计划的最后一个权重，不参与模型选择，
  无选择偏差，对应主消融表与 `*_metrics_last.json`。
- **敏感性 best-on-val（best.pt）**：仅用于敏感性分析，不进主表，对应 `*_metrics.json`。
- 所有数字与 `paper/cv_numbers.py` 的取数一致；本目录不含手算或临时统计。
