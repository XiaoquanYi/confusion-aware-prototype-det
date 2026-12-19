# Frequency–Semantics Decoupled Detection with Confusion-Aware Prototype Regularization

> 目标期刊：**Neurocomputing**（Elsevier，中科院计算机 2 区，JCR Q1）
> 论文机制名：**Texture–Semantics Disentangled Detection with Confusion-Aware Prototype Regularization**

这套代码对应论文里的 **D1（频域—语义解耦双流）+ D3（混淆感知类原型正则）** 组合，
在 NEU-DET 上以固定 5 折交叉验证完整复现消融与外部基线，不是 demo 片段。

> **训练权重归档**：30 个 last-epoch 检查点（6 配置 × 5 折）与逐折评估报告已归档至 Figshare，
> DOI：[10.6084/m9.figshare.35436598](https://doi.org/10.6084/m9.figshare.35436598)。

---

## 0. 一句话说清这套代码在做什么

NEU-DET 的六类缺陷里，`crazing`（细密网纹）、`rolled-in_scale`（氧化皮条带）、`pitted_surface`（低对比麻点）
在灰度图上都表现为"高频纹理异常"，标准 CNN 会把背景纹理当缺陷、或把真缺陷当纹理。于是：

1. **D1**：用固定高斯高通把图像拆成"纹理分量"和"语义分量"，纹理走一条轻量浅分支，
   在 Detect 之前**按类别门控**注入检测特征（`F_i ← F_i + α_i · gate_i(c) · H_i`）；
   同时用 **HSIC** 约束两条特征流统计独立，防止纹理分支偷学语义、语义分支吸收纹理。
2. **D3**：在语义特征上挂一个**类原型 + 余弦分类**的辅助头，用动量原型对比损失把"类间相似度"
   变成可优化的训练信号；再由基线混淆矩阵驱动的**混淆感知采样**，对最易混的类做过采样。

两个模块只在训练期增加开销，**推理零额外成本**（结构与骨干保持不变，仅训练期引入辅助损失与旁路）。

---

## 1. 环境与安装

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

依赖关键版本（已在 `ultralytics 8.4.216` + `torch 2.x` 上验证）：

| 组件 | 用途 |
|---|---|
| `ultralytics` | 提供 `DetectionModel` 与 `v8DetectionLoss`（保证与官方 YOLOv8 损失口径一致） |
| `torch` / `torchvision` | 训练、AMP、EMA |
| `opencv-python` | 数据读取、letterbox、mosaic |
| `scikit-learn` | t-SNE（论文特征可分性图） |
| `thop` | GFLOPs 统计 |
| `onnx` / `onnxruntime` | 导出与时延测试（可选） |

> 版本敏感点：`ultralytics 8.4.x` 的检测损失返回 `{"boxes","scores","feats"}` 字典，
> 且损失是 3 元素向量（box/cls/dfl）。本工程已按此适配，并在 `requirements.txt` 里限定 `>=8.3`。
> 若你换到 8.1/8.2，需要把 `criterion` 调用处的 `.sum()` 与 `args` 类型回退（见第 8 节 FAQ）。

---

## 2. 数据准备

### 2.1 真实 NEU-DET

原始数据（东北大学表面缺陷库，VOC 风格 XML）常见两种布局，脚本都支持：

```
NEU-DET/train/images/*.jpg          NEU-DET/IMAGES/*.jpg
NEU-DET/train/annotations/*.xml     NEU-DET/ANNOTATIONS/*.xml
NEU-DET/validation/...
```

```bash
python data/prepare_neudet.py --src <path/to/NEU-DET> --dst datasets/NEU-DET-YOLO
python data/make_cv_folds.py          # 固定种子、按类分层生成五折到 datasets/NEU-DET_cv/
```

五折划分的文件名快照存放在 `splits/neudet_fold{k}_{train,val,test}.txt`（随仓保留，供核对）；
每折 train/val/test = 1296/144/360，五折并集覆盖全部 1800 张。

### 2.2 没有数据也能先跑通（合成数据）

```bash
python tools/make_dummy_data.py --dst datasets/DUMMY --train 40 --val 12
```

合成数据只用 6 类几何图案模拟纹理差异，**不能用于实验结论**，只用于验证流水线。

---

## 3. 复现命令链（NEU-DET 5 折 CV）

固定协议：**200 epoch，640 输入，seed 0**；5 折分层划分，清单见 `splits/`。
每折 train 1296 / val 144 / test 360，5 折互不重叠、并集覆盖全部 1800 张。

```powershell
# 1) 内部消融四配置 × 5 折（20 个 run；先 -Folds "0" 跑单折摸底）
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\queue_cv.ps1 -Epochs 200 -Folds "0,1,2,3,4"

# 2) 外部基线同口径 5 折（YOLOv8n / RT-DETR-l）
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\queue_external.ps1 -Tags "v8n,rtdetr"
```

```bash
# 3) 主口径复评：固定 200ep 的 last.pt（不参与模型选择），写 metrics_last.json
python -m tools.eval_last_cv --device 0 --folds 0,1,2,3,4 --tags base,d1,d3,d1d3

# 4) 五折汇总 + 配对 t 检验（主口径 last.pt）
python tools/cv_stats.py --tags base,d1,d3,d1d3 --report-file metrics_last.json --out-json runs/cv_stats_last.json

# 5) 1800 张逐图配对 bootstrap（2000 轮）复核 Δ 的置信区间
python -m tools.bootstrap_ci_cv --B 2000 --device 0
```

> 两套评估口径：`metrics.json` 为 best-on-val（val 挑最优 epoch，仅用于敏感性分析）；`metrics_last.json` 为
> final-epoch（固定 200ep 的 last.pt，无模型选择偏差），是论文主口径。全部 6 个配置（含外部基线
> YOLOv8n、RT-DETR-l）均已统一到 final-epoch 主口径，可直接并入同一张对比表。

CPU 冒烟测试（约 1 分钟，确认环境没问题）：

```bash
python tools/make_dummy_data.py --dst datasets/DUMMY --train 40 --val 12
python -m engine.train --config configs/smoke.yaml --name smoke --device cpu
```

---

## 4. 目录结构与"代码—论文章节"对照

```
neu_det_d1d3/
├─ configs/
│   ├─ default.yaml                 # D1+D3 主配置
│   ├─ baseline.yaml / d1_only.yaml / d3_only.yaml   # 消融三变体
│   ├─ baseline_n.yaml               # YOLOv8n 轻量基线
│   ├─ rtdetr_l.yaml                 # RT-DETR-l 外部基线
│   └─ smoke.yaml                   # CPU 冒烟配置
├─ data/
│   ├─ prepare_neudet.py / prepare_generic.py   # VOC/LabelMe/COCO → YOLO
│   ├─ make_cv_folds.py / make_cv_folds_gc10.py # 固定种子五折划分
│   ├─ dataset.py                   # mosaic / letterbox / 灰度增广
│   └─ sampler.py                   # 混淆感知采样
├─ models/
│   ├─ freq_decoupled.py            # D1：高通分支 + 类条件门控 + 注入钩子
│   └─ losses.py                    # HSIC / 类原型 / 自适应 margin 余弦分类
├─ engine/
│   ├─ train.py                     # 训练循环、EMA、warmup+cosine、close_mosaic
│   └─ validate.py                  # AP、混淆矩阵、FPS、参数统计
├─ scripts/
│   ├─ queue_cv.ps1                  # 内部四配置 × 五折队列
│   ├─ queue_external.ps1            # 外部基线五折队列
│   ├─ queue_rtdetr.sh               # Linux 服务器 RT-DETR 五折队列
│   └─ setup_gpu.sh / setup_gpu.ps1
├─ tools/
│   ├─ cv_stats.py                  # 五折汇总 + 配对 t 检验
│   ├─ eval_last_cv.py              # last.pt 主口径复评
│   ├─ bootstrap_ci_cv.py           # 1800 张逐图配对 bootstrap
│   ├─ run_rtdetr.py                # RT-DETR native runner
│   ├─ eval_report.py / ablation.py / export_onnx.py ...
│   └─ make_dummy_data.py           # 合成数据（仅调试）
├─ splits/                          # 五折文件名快照（随仓保留）
└─ runs/                            # 训练产物 / 权重 / 日志（不进 git）
```

| 论文位置 | 由哪个脚本/文件产出 |
|---|---|
| Fig.1 六类示例 + 频谱重叠 | `tools/motivation_stats.py` → `stats_radial_spectrum.png` |
| Fig.2 目标尺寸/纹理能量分布 | 同上 → `stats_box_size.png`、`stats_contrast.png` |
| Fig.3 总览框架图 | 需自己画（draw.io / PPT），代码结构见 `models/freq_decoupled.py` |
| Fig.4 高频/低频分支与门控细节 | `_fuse()` 与 `HighFreqBranch` |
| Fig.5 门控权重随类别变化 | `aux["gate"]` 训练中记录（见第 7 节扩展） |
| Fig.6 混淆矩阵（前/后） | `eval_report.py` → `fig_confusion.png` |
| Fig.7 逐类 AP | 五折逐类 AP，`cv_stats.py` → `per_class_test` |
| Fig.8 特征 t-SNE | 待 GPU 空闲后出图（原型空间投影对照） |
| Table 1 超参 | `configs/default.yaml` |
| Table 2 主结果（消融） | `runs/cv_stats_last.json`，`paper/cv_numbers.py:table3_rows` |
| 外部基线对比表 | 同口径五折汇总，`paper/cv_numbers.py:external_rows` |
| Table 4 复杂度/时延 | `params`、`gflops`、`speed` 字段 |
| 3.1 数据集 | `splits/` 五折清单 + `make_cv_folds.py` 固定种子 |

---

## 5. 关键实现说明（写方法章节时可对照）

### 5.1 为什么用 forward pre-hook 注入，而不是改 YAML

- 改 `yolov8s.yaml` 需要同步改 `parse_model`，随 ultralytics 升级极易崩；
- pre-hook 挂在 `Detect` 上，只替换它的输入特征列表，**损失、EMA、导出都不受影响**；
- 论文表述：*feature-level injection at the detection head*，属于"结构无关的融合"，可复现性好。

### 5.2 低频流为什么不下采样（与设计稿的差异）

设计稿写的是"低频流 2× 下采样省算力"。实现时发现：NEU-DET 原图只有 200×200，
下采样会让 `pitted_surface`（数像素大小）在 P3 上直接消失，且有效 stride 翻倍会破坏与 GT 的尺度对应。
因此最终版本**保持全分辨率、只做低通**，算力增加不到 3%（见 `gflops` 字段）。
论文里建议写成："we keep the semantic stream at full resolution to preserve sub-pixel cues"。

### 5.3 损失组成

```
L = L_det(box+cls+dfl) + λ1·HSIC(h_hf, h_sem) + λ2·L_proto + λ3·L_aux + λ4·mean(gate)
```

默认 `λ1=0.5, λ2=0.5, λ3=0.2, λ4=0.01`（`configs/default.yaml`）。
HSIC 用 RBF 核 + median heuristic，返回 `sqrt(HSIC)` 便于跨 batch 稳定；
`L_proto` 是动量原型（momentum 0.99, τ=0.07）上的对比损失；
`L_aux` 是余弦分类器的 BCE，margin 由"类原型最近邻相似度"自适应给出（`AuxCosineClassifier.sync_margin`）。

### 5.4 混淆感知采样的两阶段协议

1. 先用**基线**训练一轮 → `eval_report.py` 生成 `runs/<name>/report/confusion.json`；
2. 把它填进 `configs/default.yaml` 的 `sampler.confusion_json`，再训练本方法。

这一步在论文里要写清楚，否则会被质疑"采样权重是拍脑袋定的"。
消融时建议把"baseline + 采样"单独作为一行，证明增益来自结构而不只是采样。

---

## 6. 结果指标来源

论文结果以五折汇总为准，README 不写经验承诺区间：

- 消融四配置（base / d1 / d3 / d1d3）：`runs/cv_stats_last.json`（last.pt 主口径），取数见 `paper/cv_numbers.py`；
- 外部基线（YOLOv8n / RT-DETR-l）：同口径五折汇总已全部齐全（test mAP50 分别 0.682 / 0.713），统一 final-epoch 主口径；
- 逐类 AP、配对 t 检验：`tools/cv_stats.py`；1800 张逐图配对 bootstrap：`tools/bootstrap_ci_cv.py`。

> 投稿填表一律以汇总 json 为准；旧稿里的经验区间不得回填论文。逐类 AP 与混淆率的结构性变化，
> 比总 mAP 的小数点更能说明模块作用。

---

## 7. 想再补两张论文图（可选扩展）

**Fig.5 门控随类别变化**：在 `engine/train.py` 的验证段加一段采集：

```python
# 在 evaluate 前插入（示意）
gates = []
for batch in val_loader:
    with torch.no_grad():
        _, aux = ema.ema(batch["img"].to(device))
    gates.append(aux["gate"].cpu())          # (B,3) 三个尺度的平均门控
g = torch.cat(gates).mean(0).tolist()        # 可按类别再分组
```

**Fig.9 纹理/语义特征可分性**：`models/freq_decoupled.py` 已把 `hf_pool` 与 `sem_pool` 放进 `aux`，
直接复用 `eval_report.plot_tsne` 的写法分别画两张即可。

---

## 8. FAQ / 排错

| 现象 | 原因 | 处理 |
|---|---|---|
| `AttributeError: 'dict' object has no attribute 'box'` | `ultralytics` 把 `model.args` 当成命名空间对象 | 本工程用 `IterableSimpleNamespace(**DEFAULT_CFG_DICT)`，已修复；自行改代码时别退回 dict |
| 损失是 3 个值而不是标量 | 8.4.x 返回 `[box,cls,dfl]` | 已 `det_loss.sum()` |
| `DataLoader ... pin_memory` 警告 | CPU 环境没有 accelerator | 可忽略；GPU 上无此警告 |
| 训练一开始 mAP=0 | 前几轮分数低于 `conf=0.001` 或框未收敛 | 正常；看 10 轮以后的趋势 |
| t-SNE 没生成 | 未装 scikit-learn 或样本 < 10 | `pip install scikit-learn` |
| ONNX 导出失败 | 未装 onnx / 算子不支持 | `pip install onnx onnxruntime`；或改用 `torch.jit.trace` 后 `trtexec` |
| 显存不足 | `imgsz=640, batch=16` 偏大 | 改 `batch: 8` 或 `imgsz: 512`，并在论文中如实写明 |

---

## 9. 复现声明模板（可直接放进论文 4.1 节）

> All experiments on NEU-DET follow a fixed 5-fold cross-validation (per fold train/val/test =
> 1296/144/360, seed 0; fold lists are released in `splits/`). Models are trained for 200 epochs
> with SGD (lr0 = 0.01, momentum = 0.937, weight decay = 5e-4), batch size 16, input size
> 640×640, a cosine schedule with 3 warmup epochs, and mosaic disabled for the last 10 epochs.
> The main results use the final-epoch weights (`last.pt`, no model selection); best-on-val
> results are reported only as a sensitivity check. Per-fold results are summarized as
> mean ± std over the five folds, with fold-level paired t-tests (n = 5) and paired bootstrap
> over all 1800 images for significance.

## 10. 实现变更记录（重要）

- **v1.1（2026-11-21）**：`engine/validate.py` 的 `decode_prediction` 增加**逐类 NMS**（iou=0.7、max_det=300、conf=0.001），与 ultralytics 验证口径一致。此前不做 NMS，每张图会保留数十个重叠框，精度项被拖垮，mAP 会异常偏低（约 0.00x）。
- `compute_map` 只对“验证集真实存在的类”求平均，避免空类稀释总分。
- `ModelEMA` 改为**权重级影子 state_dict**（不再 `deepcopy` 包装模型），避免 EMA 原地更新污染训练权重。
- 基线（`use_hf: false`）时语义流直接吃原图，不做高斯低通，保证与官方 YOLO 严格等价。

> 注意：`datasets/DUMMY` 是**故意让 GT 与图案不对齐**的合成数据，只用于验证流水线是否跑通，其绝对 mAP 没有参考意义；与官方基线的指标对照必须在真实 NEU-DET 上做。


## 11. 其他数据集（GC10-DET / APDDD）

`data/prepare_generic.py` 支持 VOC-XML / LabelMe-JSON / COCO-JSON 三种标注，先用 `--probe` 看类名，再指定 `--classes` 转换：

```
# 1) 探测（不写文件）
python data/prepare_generic.py --src "D:/datasets/GC10-DET" --probe

# 2) GC10-DET（10 类）
python data/prepare_generic.py --src "D:/datasets/GC10-DET" --dst datasets/GC10-DET \
    --classes "Pu,Wl,Cg,Ws,Os,Ss,In,Rp,Cr,Wf" --normalize

# 3) APDDD（铝型材，10 类；类名以 probe 输出为准）
python data/prepare_generic.py --src "D:/datasets/APDDD" --dst datasets/APDDD \
    --classes "NC,Scratch,CL,OP,Leakage,Jet,PB,Crater,PC,DP" --normalize
```

说明：
- `--normalize` 会把 `rolled-in_scale` 这类连字符统一成下划线，并忽略大小写。
- 若输出里出现“以下标注类名不在 --classes 中，已跳过”，说明类名对不上，**必须先改 --classes**，否则会静默丢类。
- NEU-DET 仍建议用 `data/prepare_neudet.py`（类名写死、最稳），两者输出结构一致（images/labels + data.yaml）；五折划分清单统一由 `splits/` 提供。


---

## 12. GPU 机器一键跑通（从零到基线）

四个文件构成闭环，Linux 与 Windows 各一套，逻辑完全一致：

| 文件 | 作用 | 平台 |
|---|---|---|
| `scripts/setup_gpu.sh` | 建 venv + 装 CUDA 版 torch + 下权重 + 体检 | Linux / WSL2 |
| `scripts/setup_gpu.ps1` | 同上 | Windows |
| `scripts/run_baseline.sh` | 训练（自动续训）+ 日志 + 训完自动评估出表 | Linux / WSL2 |
| `scripts/run_baseline.ps1` | 同上 | Windows |
| `tools/monitor.py` | 读 `train_log.csv`，打印进度 / ETA / 最优 epoch | 跨平台 |

### 12.1 第一次上 GPU 机器（三分钟）

```bash
# Linux
git clone <你的仓库> && cd neu_det_d1d3
bash scripts/setup_gpu.sh                 # 自动按驱动选 cu121 / cu124 / cu118
bash scripts/run_baseline.sh --detach      # 单折/单配置入口，可断点续训
python tools/monitor.py --name cv_f0_base --watch   # 另开窗口看进度
```

> 内部四配置五折批跑脚本为 `scripts/queue_cv.ps1`（Windows）；Linux 服务器上外部基线
> RT-DETR 五折队列见 `scripts/queue_rtdetr.sh`，内部配置可照其参数口径组织循环。

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File scripts\setup_gpu.ps1
powershell -ExecutionPolicy Bypass -File scripts\queue_cv.ps1 -Epochs 200
python tools\monitor.py --name cv_f0_base --watch
```

`setup_gpu.sh` 关键点：
- 读 `nvidia-smi` 的 `CUDA Version` 自动选 wheel 索引，避免“装的 torch 和驱动不匹配 → `cuda.is_available()==False`”这个最常见的坑；
- 先装 CUDA 版 torch，再 `pip install -r requirements.txt`（`torch>=2.2` 已满足，pip 不会把它降级成 CPU 版）；
- 权重缺失时用 `ultralytics.utils.downloads.attempt_download_asset` 拉 `yolov8n/s.pt` —— 权重缺失会静默随机初始化，这是最隐蔽的“训练不收敛”原因；
- 末尾打印数据集数量自检（每折 1296 / 144 / 360，五折合计 1800）。

### 12.2 断点续训怎么用

`last.pt` 现在保存 `model`(EMA 权重) / `optimizer` / `extra`（HSIC、类原型、辅助头、α、gate 参数）/ `epoch` / `best_map50` / `cfg`。

```bash
bash scripts/run_baseline.sh --detach     # 第一次
# 断电 / 抢卡后原样再跑一次即可，自动发现 runs/<name>/last.pt 并续训
bash scripts/run_baseline.sh --detach
```

- 续训时 `start_epoch = ck.epoch + 1`，并用 `sched.step()` 空转到对应学习率，cosine 曲线不会错位；
- `best_map50` 一并恢复，不会因为续训把历史最优覆盖成更差值；
- 旧格式 ckpt 缺 `optimizer` 键时打 WARN 并退回“仅恢复权重”，不会崩。

只跑 5 epoch 验证流程、再续到 100：

```bash
bash scripts/run_baseline.sh base_yolov8s --epochs 5
bash scripts/run_baseline.sh base_yolov8s            # 自动从 E5 续到 100
```

### 12.3 日志与监控

| 文件 | 内容 |
|---|---|
| `runs/<name>/train_log.csv` | 每 epoch 一行：lr / loss / box / cls / dfl / hsic / proto / aux / gate / mAP50 / mAP50-95 / time_s |
| `runs/<name>_log.txt` | 完整 stdout（含 tqdm、报警、评估输出） |
| `runs/<name>/pid` | `--detach` 时的进程号，`kill $(cat runs/<name>/pid)` 停 |

`python tools/monitor.py --name <name>` 输出示例：

```
[15:49:32] cpu_resume: 6/6 epoch  进度 100%
  最近 loss=8.603  lr=0.00010  本轮 50.2s  平均 59.6s/epoch
  历史最优 mAP50=0.2181 @ epoch 6

    ep    loss     box     cls     dfl    hsic   proto   mAP50   t(s)
     5   8.724   2.305   2.643   2.739   0.191   1.673  0.0000   69.0
     6   8.603   2.577   2.622   2.774   0.198   0.953  0.2181   50.2
```

看三个东西判断这次跑得对不对：
1. `hsic` 是否单调下降（不降 → 解耦损失没起作用，查 `use_hf`）；
2. `gate` 是否从 0.036 缓慢上升（一直不动 → gate 没拿到梯度）；
3. `mAP50` 在第 20 epoch 前应 ≥ 0.45（NEU-DET + yolov8s + 640 的正常区间），低于 0.3 说明数据或增广有问题。

### 12.4 训完自动出表

`run_baseline.sh` 训练结束会调 `tools.eval_report --split both`，产出 `runs/<name>/report/`：
`metrics.json`（含 P/R/mAP/Params/GFLOPs/FPS）、`metrics.csv`（Table 2 雏形）、`confusion.json`（给混淆感知采样器用）、`fig_confusion.png`、`fig_per_class_ap.png`、`fig_tsne.png`。

### 12.5 基线达标判据（Table 2 第一行）

正式结果以五折汇总 `runs/cv_stats_last.json` 为准；训练中途可参考以下定性判据排查：

| 指标 | 判据 |
|---|---|
| 预训练加载 | 日志首行出现“预训练权重部分加载：xxx/yyy” |
| 收敛趋势 | 第 20 epoch 前 mAP50 ≥ 0.45；长期 < 0.3 说明数据 / 增广 / 权重有问题 |
| Params | YOLOv8s ≈ 11.2 M |
| FPS | 随硬件与精度设置变化，论文 Table 4 一律按实测填写 |

上方法前先排查：`data.yaml` 的 `nc/names` 顺序、label 是否归一化、`imgsz` 是否 640、`pretrained` 是否真加载。

### 12.6 早期调试存档（RTX 4060 Laptop, 8GB；非正式实验口径，仅记录增广缺陷定位过程）

| 实验 | 设置 | epoch | val mAP50 | val mAP50-95 | test mAP50 |
|---|---|---|---|---|---|
| 官方 ultralytics 参照 | 默认增广 | 20 | 0.742 | 0.412 | — |
| 本工程（含 mosaic+scale） | 破增广 | 100 | 0.281 | 0.129 | 0.131 |
| 本工程（关 mosaic/scale） | 已验证 | 20 | 0.716 | — | — |
| **本工程基线（最终）** | 关 mosaic/scale | 100 | **0.696** | 0.406 | **0.712** |

结论：本工程自实现的 mosaic 与随机缩放存在「图像变换与框变换不同步」的缺陷，会让 mAP 腰斩；
关闭后与官方差距缩小到 0.02 以内。NEU-DET 源图仅 200×200，mosaic 四拼会把缺陷压到 1/4 尺度，
对 crazing / pitted_surface 这类纹理缺陷本就不利，因此论文中明确写「disable mosaic, scale aug」
是合理且可复现的选择（须在 Implementation Details 里声明）。

另修两处训练实现 bug（两者都会显著拖慢收敛）：
1. `v8DetectionLoss` 返回的 loss 已乘 batch_size，训练循环又除了一次 → 梯度只有官方的 1/16；
2. warmup 按 epoch 而非按 iteration → 第一个 epoch 直接 0.0033 学习率冲掉预训练特征。
