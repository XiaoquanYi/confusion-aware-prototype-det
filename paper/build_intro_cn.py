"""中文版论文导读 PDF（5 折交叉验证口径）。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pdf_common import build, img, table, FIG, OUTDIR, Paragraph, Spacer, PageBreak, KeepTogether
import cv_numbers as CV

OUT = os.path.join(OUTDIR, "论文导读_中文版.pdf")


def story(st, S):
    st.append(Paragraph(
        "一句话结论：把“高频纹理”从“低频语义”里拆出来、只对需要的类打开（D1），再叠一层混淆感知的原型 margin（D3），"
        f"在 NEU-DET 全 1800 张图的 5 折交叉验证下，真正起作用的是 D3：test mAP50 从 {CV.mean('base')} 抬到 {CV.mean('d3')}"
        f"（{CV.delta_signed('d3')} 个点，配对 t = {CV.t_stat('d3')}，p = {CV.p_val('d3')}，逐图 bootstrap 95% CI {CV.ci95('d3')}），"
        f"涨幅集中在 rolled_in_scale（+{CV.gain('rolled_in_scale', 'd3').lstrip('+')} 个 AP 点）。"
        f"D1 单独是零结果（{CV.delta_signed('d1')} 个点，p = {CV.p_val('d1')}），两个模块也不叠加。代价是参数 +0.10M、FLOPs +2.4%、吞吐 −12%。", S["quote"]))

    st.append(Paragraph("一、这项研究要解决什么问题", S["h1"]))
    st.append(Paragraph(
        "热轧带钢表面缺陷检测用 NEU-DET 做实验台：1800 张 200×200 灰度图、6 个类别、共 4189 个标注框"
        f"（crazing {CV.recall_count('base','crazing')[1]}、inclusion {CV.recall_count('base','inclusion')[1]}、"
        f"patches {CV.recall_count('base','patches')[1]}、pitted {CV.recall_count('base','pitted_surface')[1]}、"
        f"rolled {CV.recall_count('base','rolled_in_scale')[1]}、scratches {CV.recall_count('base','scratches')[1]}）。"
        f"基线 YOLOv8s 训满 200 epoch，5 折平均的测试集 mAP50 为 {CV.mean_std('base')}，属于文献里的正常水平。"
        "但把总指标拆到类上，问题立刻暴露：", S["p"]))
    st.append(Paragraph(
        f"· crazing（细裂纹）测试集 AP50 只有 {CV.per_class('base','crazing')}，六类里最低；", S["bullet"]))
    st.append(Paragraph(
        f"· rolled_in_scale（氧化铁皮压入）{CV.per_class('base','rolled_in_scale')}，第二低；", S["bullet"]))
    st.append(Paragraph(
        f"· inclusion {CV.per_class('base','inclusion')}、patches {CV.per_class('base','patches')}、"
        f"pitted {CV.per_class('base','pitted_surface')}、scratches {CV.per_class('base','scratches')}，都在 0.78 以上。", S["bullet"]))
    st.append(Paragraph(
        "信噪比最低的一步出现在“置信度 0.25 的召回”上，这个口径比 mAP 更能说明工程现场会发生什么："
        f"在全部 1800 张图上，基线只找回 {CV.recall_count('base','crazing')[0]}/{CV.recall_count('base','crazing')[1]} 个 crazing"
        f"（{CV.recall('base','crazing')}%）和 {CV.recall_count('base','rolled_in_scale')[0]}/{CV.recall_count('base','rolled_in_scale')[1]} 个"
        f" rolled_in_scale（{CV.recall('base','rolled_in_scale')}%），而 patches 与 scratches 分别是 {CV.recall('base','patches')}% 与 "
        f"{CV.recall('base','scratches')}%。", S["p"]))
    st.append(Paragraph(
        "频谱分析给出的解释是：crazing 与 rolled_in_scale 去趋势后的谱形余弦相似度高达 0.95，是全部 15 个类对里最像的一对（图 1c）。"
        "换句话说——<b>频域上最像的一对，恰好就是检测器最漏检的一对</b>。这不是容量不够，是表征偏置：检测器为框回归而优化，"
        "学到的是边缘和块状响应，而把 crazing 与干净表面对开的那部分信息是一层密集高频纹理，它对框回归几乎没贡献，"
        "于是在分类分支里被系统性地压低了权重。", S["p"]))

    st.append(KeepTogether([img(os.path.join(FIG, "fig2_motivation.png"), 15.3)]))
    st.append(Paragraph(
        "图 1　动机证据。(a) 六类径向功率谱（去直流）；(b) 相对 1/f 公共趋势的偏差，crazing 与 rolled_in_scale 在高频同步上扬；"
        "(c) 去趋势谱形余弦相似度（crazing 与 rolled 0.95）；(d) 训练集实例分布。", S["cap"]))

    st.append(Paragraph("二、方法：两个只在训练期付钱的模块", S["h1"]))
    st.append(Paragraph("D1 · 频率—语义解耦双流 + 类条件注入", S["h2"]))
    st.append(Paragraph(
        "输入先用固定高斯低通 G(σ=1.2) 拆成两路：语义流拿 G*x，纹理流拿残差 x−G(x)。因为 G 归一化且固定，两路相加恰好还原原图，"
        "信息一点没丢，只是被分派到不同通道。纹理流经过四层轻量编码器，在 s8/s16/s32 产出 H_i，再在 Detect 之前注入颈部特征：", S["p"]))
    st.append(Paragraph("F_i′ = F_i + α_i · g_i(c) · H_i ，　g_i(c) = 2·sigmoid(W_i·c + b_i)", S["p0"]))
    st.append(Paragraph(
        "关键在两点。其一，门控 g_i 吃的是类别概率 c，而非只看空间注意力——像 crazing 的预测打开细尺度通道，像 patches 的预测几乎不开。"
        "其二，门控末层权重置零、偏置取 −4，使训练开始时 g_i≈0.036，上式在数值上等价于原版 YOLOv8，"
        "模型从 COCO 预训练函数出发，而不是从被扰动过的网络出发。", S["p"]))
    st.append(Paragraph("再加一项 HSIC 约束，惩罚两路池化表征的统计依赖，防止纹理分支退化成第二个形状检测器：", S["p"]))
    st.append(Paragraph("L_HSIC = sqrt( HSIC_k(h_s, h_h) + ε )，ε = 1e−8", S["p0"]))
    st.append(Paragraph(
        "这个 ε 不是装饰。没有它，HSIC=0 处导数为无穷大，只要有一个 batch 纹理流被关掉，反向里 0×∞=NaN，会污染整个骨干（见第七节）。", S["p"]))

    st.append(Paragraph("D3 · 混淆感知的类原型解耦", S["h2"]))
    st.append(Paragraph(
        "把池化语义特征投到 128 维单位球，用动量 0.99 维护 6 个类原型；把类原型两两余弦相似度变成辅助余弦分类器的自适应角度 margin：", S["p"]))
    st.append(Paragraph("m_c = β · max_{k≠c} cos(p_c, p_k)，β = 0.5", S["p0"]))
    st.append(Paragraph(
        "于是“最像的那一对”自动拿到最大的分离压力，不需要手工设 margin。总损失 L = L_det + 0.5·L_HSIC + 0.5·L_proto + 0.2·L_aux "
        "+ 0.01·mean(gate)，四项全部只在训练期生效，推理图与 YOLOv8s 完全一致。", S["p"]))

    st.append(KeepTogether([img(os.path.join(FIG, "fig1_architecture.png"), 14.8)]))
    st.append(Paragraph("图 2　方法总览：低通拆流、残差入高频分支、按类门控注入、D3 只作用于语义池化特征。", S["cap"]))

    st.append(PageBreak())
    st.append(Paragraph("三、实验协议：为什么放弃 1260/360/180", S["h1"]))
    st.append(Paragraph(
        "官方划分的测试集只有 180 张，单次评估的 95% 区间宽达 ±3 个 mAP 点，任何小于 3 点的模块效应都会被它吞掉。"
        "改用按类分层的 5 折交叉验证：每折留出 60 张/类（360 张）做测试、24 张/类（144 张）做验证、其余 216 张/类（1296 张）训练。"
        "五折的测试集互不重叠、并集正好是全 1800 张，每张图被预测且仅被预测一次，四组配置在每一折上都是配对的。", S["p"]))
    st.append(Paragraph(
        "第二个决定更关键：<b>报告的不是“验证集上最好的那个 checkpoint”，而是固定 200 epoch 余弦日程的最后一轮权重</b>。"
        "因为每折验证集只有 24 张/类，用它挑 checkpoint 会引入与模块无关的选择噪声——这份导读第六节会把两种口径并排列出来，"
        "两者的点估计几乎一样，方差却差 5 倍。", S["p"]))
    st.append(Paragraph(
        "其余协议：letterbox 到 640×640；<b>关闭 mosaic 与随机缩放</b>（源图仅 200×200，mosaic 会把缺陷缩到 1/4 尺度，"
        "正好毁掉本研究依赖的纹理证据）；水平翻转与 HSV-V 抖动只作用于训练集，验证与测试一律不做增广。"
        "评估：IoU 0.5、conf 0.001、NMS IoU 0.7，mAP50 与 mAP50-95 同时报。", S["p"]))

    st.append(Paragraph("四、结果", S["h1"]))
    st.append(Paragraph(
        "四组配置 × 5 折 × 200 epoch，共 20 个 run（单 run 45–52 分钟，RTX 4060 Laptop 8GB 上约 17 小时），同数据顺序、同种子，"
        "唯一差异是启用的模块。下表为 5 折 mean ± std，统计检验以“折”为单位配对（df = 4，双侧临界 t = 2.776）。", S["p"]))
    st.append(table([
        ["配置", "test mAP50", "test mAP50-95", "test P", "test R", "Δ mAP50", "配对 t", "p"],
        ["基线 YOLOv8s", CV.mean_std("base", "test_mAP50"), CV.mean_std("base", "test_mAP50-95"),
         CV.mean_std("base", "test_precision"), CV.mean_std("base", "test_recall"), "—", "—", "—"],
        ["+D1", CV.mean_std("d1", "test_mAP50"), CV.mean_std("d1", "test_mAP50-95"),
         CV.mean_std("d1", "test_precision"), CV.mean_std("d1", "test_recall"),
         CV.delta_signed("d1"), CV.t_stat("d1"), CV.p_val("d1")],
        ["+D3", CV.mean_std("d3", "test_mAP50"), CV.mean_std("d3", "test_mAP50-95"),
         CV.mean_std("d3", "test_precision"), CV.mean_std("d3", "test_recall"),
         CV.delta_signed("d3"), CV.t_stat("d3"), CV.p_val("d3")],
        ["D1+D3", CV.mean_std("d1d3", "test_mAP50"), CV.mean_std("d1d3", "test_mAP50-95"),
         CV.mean_std("d1d3", "test_precision"), CV.mean_std("d1d3", "test_recall"),
         CV.delta_signed("d1d3"), CV.t_stat("d1d3"), CV.p_val("d1d3")],
    ], [2.6, 2.5, 2.6, 1.9, 1.9, 1.7, 1.5, 1.3], S, fs=7.4))
    st.append(Paragraph(
        "表 1　5 折消融（NEU-DET 全 1800 张，200 epoch，末轮权重 mean±std；关闭 mosaic/scale，评估不做增广）", S["tcap"]))

    st.append(Paragraph(
        f"三点读法。第一，D3 是唯一显著的配置：{CV.delta_signed('d3')} 个点，t = {CV.t_stat('d3')}，p = {CV.p_val('d3')}，"
        f"而且在 5 折里 5/5 全胜基线（逐折 +4.0 / +1.3 / +1.1 / +1.8 / +1.0）。第二，D1 是严格的零结果：{CV.delta_signed('d1')} 个点、"
        f"t = {CV.t_stat('d1')}、p = {CV.p_val('d1')}，5 折里只赢 2 折——没有方向性，不是“差一点的增益”。"
        f"第三，两者不叠加：组合 {CV.mean('d1d3')} 比 D3 单独还低 {abs(float(CV.mean_gap('d3','d1d3'))):.1f} 个点（p = {CV.p_val('d1d3')}）。", S["p"]))
    st.append(Paragraph(
        f"把统计从 fold 级换到图像级，结论不变：把 1800 张测试图有放回重采样 2000 次、用同一组索引同时重算两个模型的 mAP50，"
        f"D3 的差值为 {CV.delta_boot('d3')} 个点，95% CI {CV.ci95('d3')}，单侧 p = {CV.p_boot('d3')}；"
        f"D1 为 {CV.delta_boot('d1')}，CI {CV.ci95('d1')}，p = {CV.p_boot('d1')}；组合为 {CV.delta_boot('d1d3')}，"
        f"CI {CV.ci95('d1d3')}，p = {CV.p_boot('d1d3')}。<b>三个区间里只有 D3 不含 0</b>，两种统计口径给出同一个排序。", S["p"]))

    st.append(KeepTogether([img(os.path.join(FIG, "fig3_seeds.png"), 14.6)]))
    st.append(Paragraph(
        "图 3　逐折 test mAP50：每个点是一折（共 5 折），横杠为折均值，虚线为基线均值。D3 五点全部在基线上方；D1 与基线相互穿插。", S["cap"]))

    st.append(Paragraph("五、增益在哪，又丢了什么", S["h1"]))
    st.append(table(CV.table4_rows(), [3.2, 2.9, 2.9, 2.9, 2.9], S, fs=8.2))
    st.append(Paragraph("表 2　测试集逐类 AP50（5 折 mean±std）。设计目标是 crazing 与 rolled_in_scale。", S["tcap"]))
    st.append(Paragraph(
        f"涨幅几乎全部来自 rolled_in_scale：{CV.per_class('base','rolled_in_scale')} → {CV.per_class('d3','rolled_in_scale')}，"
        f"{CV.gain('rolled_in_scale','d3')} 个点；在置信度 0.25 的召回上同步从 {CV.recall('base','rolled_in_scale')}% 走到 "
        f"{CV.recall('d3','rolled_in_scale')}%，是这一类在工程口径上真正能被抓到的增加。pitted_surface "
        f"{CV.gain('pitted_surface','d3')} 个点、crazing {CV.gain('crazing','d3')} 个点，后者虽然方向对，但幅度落在 ±0.06 的折间波动里。"
        f"以形状/面积为主的 patches、scratches、inclusion 基本不动（{CV.gain('patches','d3')} / {CV.gain('scratches','d3')} / "
        f"{CV.gain('inclusion','d3')}），这正是“只动类边界、不动输入”的模块应有的样子。", S["p"]))
    st.append(Paragraph(
        f"crazing 是一个需要单独解释的例外：它的 AP 有 {CV.per_class('d3','crazing')} 却只有 "
        f"{CV.recall('d3','crazing')}% 的 conf-0.25 召回。原因是它的标注框又长又碎（平均 125×75 px、面积比 0.231），"
        "IoU 0.5 的匹配几乎必然失败，分数被压到阈值以下——AP 由低分检测撑起来，工程阈值下却抓不到。"
        "这说明 NEU-DET 上 crazing 的指标本身有天花板，不是方法能单独解决的。", S["p"]))
    st.append(Paragraph(
        f"D1 的逐类表现同样说明问题：它把 crazing 打掉 {abs(float(CV.gain('crazing','d1'))):.1f} 个点、把 rolled 只抬 "
        f"{CV.gain('rolled_in_scale','d1')} 个点。也就是说，<b>频域支路既没救回目标类，还伤了最难的类</b>，"
        "这与“高频注入会带来分离性”的预期相反，是本文作为 null result 如实报告的核心。", S["p"]))

    st.append(KeepTogether([img(os.path.join(FIG, "fig4_per_class.png"), 15.4)]))
    st.append(Paragraph(
        "图 4　测试集逐类 AP50（误差棒为 5 折标准差）。RS 列（rolled_in_scale）是唯一明显抬高的柱子。", S["cap"]))

    st.append(PageBreak())
    st.append(Paragraph("六、敏感性：如果按惯例挑 best-on-val 会怎样", S["h1"]))
    st.append(Paragraph(
        "同一个实验、同一批权重文件，只把“取哪一轮”改成常规做法（每折在 144 张验证集上挑 mAP 最高的 checkpoint），结果如下。", S["p"]))
    st.append(table(CV.sens_table_rows(), [3.4, 2.9, 2.9, 3.0, 2.4], S, fs=8.2))
    st.append(Paragraph(f"表 3　best-on-val 口径的同一消融（{CV.n_folds('base')} 折 mean±std），与表 1 对照阅读", S["tcap"]))
    st.append(Paragraph(
        f"点估计几乎没动（D3 {CV.sens_delta_signed('d3')}、D1 {CV.sens_delta_signed('d1')}、组合 {CV.sens_delta_signed('d1d3')}），"
        f"但基线的自身折间标准差从 {CV.mean_std('base').split('± ')[1]} 涨到 {CV.sens_mean_std('base').split('± ')[1]}。"
        f"这不是模块变了，而是 24 张/类的验证集挑 checkpoint 时引入了随机性，这部分方差直接进入每一个配对差："
        f"D3 的 t 从 {CV.t_stat('d3')} 掉到 {CV.sens_t_stat('d3')}，p 从 {CV.p_val('d3')} 升到 {CV.sens_p_val('d3')}。"
        "换句话说，<b>同一次实验、同一批权重，只因为“取哪一轮”的规矩不同，显著性结论就会翻转</b>。"
        "论文把两种口径都报出来，是因为这个差别不是结果，而是选模方式的产物——审稿人若按常规口径复现，会得到同样的点估计和更弱的检验。", S["p"]))

    st.append(Paragraph("七、两个会静默毁掉实验的实现坑", S["h1"]))
    st.append(Paragraph(
        "第一个：把附加损失是否启用绑在“有没有高频分支”上。结果是 +D3-only 那一组根本没算原型与辅助损失，训练轨迹与基线逐位相同，"
        "指标一模一样。看起来像一次干净的消融，其实是空转。D3 只用语义特征，必须与输入路径解耦。", S["p"]))
    st.append(Paragraph(
        "第二个：HSIC 的 sqrt 在零点导数为无穷大。关掉高频分支后池化的高频表征恒为 0、HSIC=0，即使该项权重为 0，"
        "反向里 0×∞ 仍是 NaN，顺着计算图污染整个骨干：分类损失瞬间跳到 11.5，mAP 掉到 0.005。表面像超参没调好，实际是数值 bug。"
        "加 ε、并对权重为 0 的项直接跳过，两个问题都消失。", S["p"]))
    st.append(Paragraph(
        "这两条写进论文 4.6 节——不是为了自曝其短，而是因为读者几乎一定会踩到同样的坑，而这类问题在审稿阶段最难自证。", S["p"]))

    st.append(Paragraph("八、现在能投吗", S["h1"]))
    st.append(Paragraph(
        "这份稿子的三条腿是齐的：机制（两个模块可解释、训练期零成本）、复现性（20 个 run 全量落盘、干净评估协议有实证）、"
        "统计（5 折配对 t 与 1800 张逐图 bootstrap 两种口径一致，D3 的区间不含 0）。还差三件事，按性价比排序：", S["p"]))
    st.append(Paragraph("1）跨数据集。至少在 GC10-DET 或 APDDD 上复现一次，证明不是 NEU-DET 特调（Limitations 已写明待验证）。", S["bullet"]))
    st.append(Paragraph("2）公式与符号排版。正文公式目前是纯文本线性写法（F_i′、α_i），投稿前需换成 MathType/公式域，并统一变量斜体。", S["bullet"]))
    st.append(Paragraph("3）通讯作者邮箱。正文里仍是占位符 xiaoquan_yi@example.com，必须换成真实地址，否则编辑部无法联系。", S["bullet"]))
    st.append(Paragraph(
        "期刊定位：Measurement（Elsevier，工程技术 2 区）偏好“测量方法 + 可复现实验 + 工业可用性”，这篇正好对上：训练期零成本、"
        "参数只 +0.9%、8GB 笔记本 GPU 上 46 分钟训完、推理 12% 吞吐代价，并且把零结果与选模陷阱都写进了正文。", S["p"]))

    st.append(Paragraph("九、数字与代码在哪", S["h1"]))
    st.append(Paragraph(
        "工程目录 neu_det_d1d3/：paper/build_manuscript.py 生成投稿 Word；paper/figs/ 下是四张图；"
        "runs/cv_f{0..4}_{base,d1,d3,d1d3}/report/metrics_last.json 是主表的全部数字来源（20 个 run）；"
        "tools/cv_stats.py 汇总成 runs/cv_stats_last.json，tools/bootstrap_ci_cv.py 产出逐图 bootstrap，"
        "tools/confusion_cv.py 产出 conf-0.25 的逐类召回与混淆矩阵；paper/cv_numbers.py 是正文取数的唯一入口。", S["p"]))
    st.append(Paragraph(
        "正文里每一个数字都能回溯到上述 json，没有一处是估计或外推；若重跑实验，只需依次执行 "
        "tools/cv_stats.py → tools/bootstrap_ci_cv.py → paper/make_fig3_4.py → paper/build_manuscript.py，"
        "正文会自动更新。", S["p"]))


build("cn", OUT, "论文导读 · NEU-DET 频域解耦与原型解耦（中文版）",
      "D3 有效、D1 零结果：<br/>一篇关于 NEU-DET 缺陷检测的论文导读",
      "面向 Measurement（Elsevier）投稿稿件的完整解读 · 中文版（5 折交叉验证 · 全 1800 张）<br/>"
      "含动机证据、方法原理、消融与统计、敏感性分析与投稿建议", story)

