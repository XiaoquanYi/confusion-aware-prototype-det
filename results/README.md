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

每个文件对应一次训练的 `report/metrics.json`，命名为 `cv_f<折>_<配置>_metrics.json`。

- 内部四配置 `base / d1 / d3 / d1d3`：fold 0–4 全齐（20 个），均为 final-epoch 口径。
- 外部基线 `v8n`：fold 0–4 全齐（5 个）；`rtdetr`：fold 0 已齐，fold 1–4 随云端训练补齐。

## 协议差异（务必随表注保留）

- 内部四配置使用 **final-epoch 权重（last.pt）**，不参与模型选择，无选择偏差。
- 外部检测器 YOLOv8n、RT-DETR-l 使用 **best-on-val 权重（best.pt）**；二者与主表同五折、同 200 epoch、
  同 seed，仅 checkpoint 选择不同。同表对比时该差异已在表注写明。
- 所有数字与 `paper/cv_numbers.py` 的取数一致；本目录不含手算或临时统计。
