"""生成《论文中文版》Word 文档（中文学术论文规范：黑体标题、宋体正文、三线表、动态目录）。"""
import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

try:
    import omml
except ImportError:
    from paper import omml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, 'paper', 'figs')
OUT = os.environ.get('MS_CN_OUT') or os.path.join(
    os.path.dirname(ROOT), '论文中文版_Measurement.docx')

doc = Document()

sec = doc.sections[0]
sec.page_height = Cm(29.7)
sec.page_width = Cm(21.0)
for attr in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
    setattr(sec, attr, Cm(2.5))

# ---------------- 样式 ----------------
normal = doc.styles['Normal']
normal.font.name = 'Times New Roman'
normal.font.size = Pt(10.5)
normal.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_before = Pt(0)
normal.paragraph_format.space_after = Pt(0)

for name, size, before, after in (('Heading 1', 14, 12, 6), ('Heading 2', 10.5, 6, 3)):
    st = doc.styles[name]
    st.font.name = 'Times New Roman'
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.color.rgb = RGBColor(0, 0, 0)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), '黑体')
    st.paragraph_format.space_before = Pt(before)
    st.paragraph_format.space_after = Pt(after)
    st.paragraph_format.line_spacing = 1.5
    st.paragraph_format.first_line_indent = Pt(0)
    st.paragraph_format.keep_with_next = True


def _cn(run, size=10.5, font='宋体', bold=False):
    run.font.name = 'Times New Roman'
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), font)


CIT = re.compile(r'(\[[0-9][0-9,\-–]*\])')


def body(text, indent=True, size=10.5):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if indent:
        pf.first_line_indent = Pt(size * 2)
    for seg in CIT.split(text):
        if not seg:
            continue
        run = p.add_run(seg)
        _cn(run, size)
        if CIT.fullmatch(seg):
            run.font.superscript = True
    return p


def h1(text):
    p = doc.add_paragraph(text, style='Heading 1')
    for run in p.runs:
        _cn(run, 14, '黑体', True)
    return p


def h2(text):
    p = doc.add_paragraph(text, style='Heading 2')
    for run in p.runs:
        _cn(run, 10.5, '黑体', True)
    return p


def caption(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(4)
    pf.line_spacing = 1.0
    pf.first_line_indent = Pt(0)
    run = p.add_run(text)
    _cn(run, 9, '黑体')
    return p


def equation(omml_xml, num):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(3)
    pf.space_after = Pt(3)
    pf.line_spacing = 1.5
    pf.first_line_indent = Pt(0)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf.tab_stops.add_tab_stop(Cm(8.0), WD_TAB_ALIGNMENT.CENTER)
    pf.tab_stops.add_tab_stop(Cm(16.0), WD_TAB_ALIGNMENT.RIGHT)
    p.add_run('\t')
    p._p.append(parse_xml(omml_xml))
    run = p.add_run('\t（%d）' % num)
    _cn(run, 10.5)
    return p


def _border(cell, edges, sz=8):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn('w:tcBorders'))
    if borders is None:
        borders = OxmlElement('w:tcBorders')
        tcPr.append(borders)
    for edge in edges:
        el = OxmlElement('w:' + edge)
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), str(sz))
        el.set(qn('w:color'), '000000')
        borders.append(el)


def table(rows, widths, align_first='center', left_cols=()):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tblPr = t._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for edge, sz in (('top', 12), ('bottom', 12), ('left', 0), ('right', 0),
                     ('insideH', 0), ('insideV', 0)):
        el = OxmlElement('w:' + edge)
        el.set(qn('w:val'), 'single' if sz else 'none')
        el.set(qn('w:sz'), str(sz or 0))
        el.set(qn('w:color'), '000000')
        borders.append(el)
    tblPr.append(borders)
    for i, row in enumerate(rows):
        row_cells = t.rows[i].cells
        for j, val in enumerate(row):
            cell = row_cells[j]
            cell.width = Cm(widths[j])
            cell.paragraphs[0].paragraph_format.line_spacing = 1.0
            cell.paragraphs[0].paragraph_format.first_line_indent = Pt(0)
            cell.paragraphs[0].paragraph_format.space_before = Pt(2)
            cell.paragraphs[0].paragraph_format.space_after = Pt(2)
            if i == 0:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif j in left_cols:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            elif j == 0 and align_first == 'center':
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = cell.paragraphs[0].add_run(str(val))
            _cn(run, 9, bold=(i == 0))
            if i == 0:
                _border(cell, ('bottom',), 8)
    row = t.rows[0]
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement('w:tblHeader')
    trPr.append(el)
    for r in t.rows:
        trPr = r._tr.get_or_add_trPr()
        cant = OxmlElement('w:cantSplit')
        trPr.append(cant)
    return t


def figure(path, width_cm=13.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.first_line_indent = Pt(0)
    p.add_run().add_picture(path, width=Cm(width_cm))


# ---------------- 页脚页码 ----------------
def page_number(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    fld = OxmlElement('w:fldSimple')
    fld.set(qn('w:instr'), 'PAGE')
    run._r.append(fld)


page_number(sec)

# ---------------- 题名与作者 ----------------
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(0)
p.paragraph_format.space_after = Pt(12)
p.paragraph_format.line_spacing = 1.3
p.add_run('')
run = p.add_run('纹理与语义解耦：面向热轧带钢表面缺陷的频域双流检测器与混淆感知原型正则化')
_cn(run, 18, '黑体', True)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(4)
run = p.add_run('易小泉，Xianghong Deng，Sichao Zhang')
_cn(run, 12, '楷体')

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
run = p.add_run('湖南机电职业技术学院，湖南 长沙 410151')
_cn(run, 9, '宋体')

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(12)
run = p.add_run('通信作者邮箱：1944861045@qq.com；其他作者：403106424@qq.com（X. Deng）、84788536@qq.com（S. Zhang）')
_cn(run, 9, '宋体')

# ---------------- 摘要 ----------------
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(6)
run = p.add_run('摘  要：')
_cn(run, 9, '黑体', True)
run = p.add_run(
    '带钢表面缺陷的区分主要依赖纹理而非形状：龟裂是致密细裂纹，氧化铁皮压入是大面积氧化斑，'
    '去趋势后二者径向功率谱的余弦相似度达 0.95。以形状为主导的检测器会漏掉证据位于高频段的类别。'
    '本文加入两个仅在训练期生效的耦合模块，几乎不改变 YOLOv8s 的推理代价。D1 用固定高斯低通滤波'
    '分解输入，将残差送入步长 8/16/32 的轻量分支，并经初始值接近零的门控注入颈部；诊断表明该门控从未'
    '打开，分支实际是一个学习到的逐尺度注入，强度不超过纹理特征的 2%；'
    'Hilbert–Schmidt 独立性准则使两流相互独立。D3 对语义特征做池化，维护动量更新的类原型，'
    '并把类间原型相似度转换为余弦分类器的自适应角度间隔。二者共增加 0.10 M 参数与 0.69 GFLOPs。'
    '在全部 1800 幅 NEU-DET 图像上做分层五折交叉验证，每幅图像仅被预测一次、仅评估固定日程的末轮权重，'
    'D3 把测试 mAP50 从 0.718±0.003 提升至 0.736±0.013（+1.8 点，配对 t=3.24，p=0.032）；'
    'D1 单独使用时为 −0.1 点（p=0.671），二者组合为 0.728±0.013。增益出现在设计预期之处：'
    '氧化铁皮压入的 AP50 由 0.568±0.037 升至 0.630±0.038，置信度 0.25 下的召回率由 21.0% 升至 23.9%。'
    '在 GC10-DET 上的迁移实验给出零差异（Δ D1+D3 为 −0.3 点，p=0.87），把方法的适用边界定位在'
    '类内样本稀缺之处。真正起作用的是原型间隔，而非频域分支。')
_cn(run, 9, '仿宋')

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(6)
run = p.add_run('关键词：')
_cn(run, 9, '黑体', True)
run = p.add_run('钢材表面缺陷检测；NEU-DET；频域解耦；逐尺度残差注入；'
                'Hilbert–Schmidt 独立性准则；原型对比学习；YOLOv8')
_cn(run, 9, '仿宋')

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(6)
run = p.add_run('Highlights')
_cn(run, 9, '黑体', True)
for item in ['固定低通分解把承载纹理的残差从语义流中分离出来。',
             '门控诊断解释了频域分支为何没有带来增益。',
             'HSIC 使纹理流与语义流在设计上即相互独立。',
             '真正带来增益的是原型间隔，而非频域分支。',
             '五折结果：+1.8 个 mAP50 点（p=0.032）；GC10 迁移为零。']:
    q = doc.add_paragraph(item, style='List Bullet')
    q.paragraph_format.space_after = Pt(0)
    q.paragraph_format.line_spacing = 1.15
    for run in q.runs:
        _cn(run, 9)

# ---------------- 目录 ----------------
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(12)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run('目  录')
_cn(run, 14, '黑体', True)

p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.0
fld = OxmlElement('w:fldSimple')
fld.set(qn('w:instr'), r'TOC \o "1-2" \h \z \u')
r = OxmlElement('w:r')
t = OxmlElement('w:t')
t.text = '（请在 Word 中按 F9 更新目录）'
r.append(t)
fld.append(r)
p._p.append(fld)

doc.add_page_break()

# ==================================================================
h1('1  引言')
body('表面缺陷是热轧带钢降级的主要原因，其自动检测已从手工纹理描述子转向单阶段卷积检测器。'
     '完备局部二值模式曾为 NEU 的六个类别提供噪声稳健的描述[1]，多层级特征融合随后把端到端检测'
     '引入同一任务[2]。此后研究集中于 YOLO 系列的架构升级：更大的感受野与可变形卷积[3]、'
     '无注意力加权与重新设计的 SPPF[4]、以轻量特征提取与感受野注意力颈部改进的 YOLOv8n[5]，'
     '以及把小波分解直接嵌入卷积的频域前端[6]。NEU-DET 上报告的增益通常相对相应基线为 1 至 5 个 mAP50 点。')
body('这些报告中反复出现的现象是：增益在类别之间并不均衡。龟裂与氧化铁皮压入最常停留在 0.6 AP50 以下，'
     '而斑块与划痕则超过 0.85。我们在该数据集全部 1800 幅图像上的测量异常清晰地重现了这一格局：'
     '置信度取 0.25 时，基线检测器在 689 个龟裂实例中只召回 20 个（2.9%），在 628 个氧化铁皮压入实例中'
     '召回 132 个（21.0%），而斑块与划痕的召回率为 74.6% 与 84.3%。与此同时，这两类的径向功率谱几乎'
     '不可区分（图 2）：去除共同的 1/f 趋势之后，其余弦相似度为 0.95，是全部十五个类对中最高的。')
figure(os.path.join(FIG, 'fig2_motivation.png'), 14.0)
caption('图 2  两个最困难类别为何困难。(a) 六类的径向功率谱（去直流）；(b) 相对共同 1/f 趋势的偏离，'
        '龟裂与氧化铁皮压入在高频段一同抬升；(c) 去趋势谱的余弦相似度，龟裂/氧化铁皮压入为 0.95，'
        '龟裂/夹杂为 −0.99；(d) 训练集的实例分布。')

body('这一组合——恰在谱重合之处召回最差——提示困难并非容量不足，而是表征偏置。为定位而优化的检测器'
     '学到的是对边缘与团块响应的滤波器；把龟裂与洁净表面区分开的证据是致密的高频纹理，它对边框回归'
     '贡献很小，因而被分类分支系统性地低估。然而把高频证据重新注入并非没有代价：直接把小波系数拼进特征[6]'
     '会重复主干已经具备的信息，并使纹理分支漂移成第二个冗余的形状检测器。')
body('因此我们提出一个比文献更窄的问题：能否以“依被检类别而定、在重复语义时受罚、推理时廉价”的方式'
     '接纳高频证据？回答分两部分。D1 用固定高斯低通滤波分解输入，使语义流只看到低频成分，而残差承载纹理；'
     '步长 8/16/32 的分支编码残差，并经以预测类别分布为条件的门控注入颈部，门控初始化接近零，'
     '使训练从与基线完全相同的函数出发。两流池化表征上的 Hilbert–Schmidt 独立性准则阻止它们塌缩到'
     '同一子空间。D3 从标签侧处理同一混淆：由池化语义特征维护类原型，并把原型的成对相似度转换为'
     '辅助余弦分类器的自适应角度间隔，使检测器最易合并的类对在训练中由构造而非偶然被推开。')
body('主要贡献为：（1）频域解耦的双流表述，其初始化可证明等价于基线检测器，并附带一个门控诊断，'
     '表明我们所设计的类条件从未被激活——正是这一点使该分支退化为一个固定的微小注入；'
     '（2）混淆感知的原型正则项，其间隔由实测类间相似度导出，而非固定超参数；'
     '（3）在全部 1800 幅 NEU-DET 图像上的五折交叉验证消融，清晰分离两个模块，认定原型间隔是有效成分、'
     '把频域分支作为零结果报告，解释同一消融在 100 轮时为何呈负，并记录两个使此类双流训练静默失败的'
     '实施陷阱（损失缩放与零梯度平方根）。')

h1('2  相关工作')
h2('2.1  带钢表面的检测器')
body('早期检测流程把该问题视为纹理分类，依赖手工设计的描述子[1]。端到端检测器随多层级特征融合出现[2]，'
     '后续工作优化 YOLO 的主干与检测头：带可变形卷积与 EIoU 的 SPPCSPC[3]、无注意力的区域加权[4]、'
     '以快速轻量特征提取与感受野注意力颈部提升小目标精度的改进版[5]。这些方法共享同一套配方（更大的感受野、'
     '更丰富的多尺度融合、改进的回归损失），也共享同一套评价协议：1800 幅图像、六个类别的 NEU-DET。'
     '改进通常以聚合 mAP50 报告，而该指标平均了难度相差三倍的各类。')
h2('2.2  工业检测中的频域线索')
body('小波与傅里叶分解长期用于表面检测，既作为纹理分类器[7]，也作为检测器的前端。另一条路线把小波分解'
     '直接嵌入卷积，作为替代普通下采样的频域前端[6]，从而在主干之前就把低频结构与方向细节分开。'
     '反复出现的设计选择是“在哪里融合”：早期（预处理）、中期（特征注入）或后期（决策融合）。'
     '中期融合表达力最强，却约束最少，因为没有机制阻止注入的频带重新编码主干已表达的内容。'
     'D1 保留中期融合，但增加针对两流池化表征的显式独立性目标，这正是我们认为上述设计所缺少的部分。')
h2('2.3  面向易混类的原型正则化')
body('原型网络表明，嵌入空间的类中心在样本稀少时也是强分类器[8]。在检测中，原型式正则项被用于对抗'
     '长尾与标签噪声；带角度间隔的余弦分类器在人脸验证中已是标准做法，因为它们让决策边界依赖类间几何'
     '而非 logit 尺度。较少见的是由数据本身的实测类间相似度导出间隔。D3 正是如此：类别 c 的间隔'
     '正比于其原型与其他任一原型之间余弦相似度的最大值，于是谱重合的那两类获得最强的分离压力。')

h1('3  方法')
h2('3.1  总体结构')
body('检测器保持 YOLOv8s 的拓扑（CSPDarknet 主干、PAN 颈部、解耦无锚头），只改变输入通路与训练目标'
     '（图 1）。推理时网络只计算语义流并加上三个缩放后的高频特征；高频分支仅用于产生注入特征，可折入颈部，'
     '因此实测额外开销是 0.10 M 参数与 0.69 GFLOPs，而不是第二个完整主干。')
figure(os.path.join(FIG, 'fig1_architecture.png'), 14.5)
caption('图 1  检测器总体结构。固定高斯低通滤波产生语义流，残差送入轻量高频分支，'
        '逐尺度门控把三个高频尺度注入颈部。D3 作用于池化语义特征，只贡献训练期损失。')

h2('3.2  D1：频域—语义解耦与逐尺度注入')
body('设输入图像为 x，G 为 σ=1.2 的 5×5 高斯核，按深度方向作用并保持固定。语义流接收 G 与 x 的'
     '低通结果，纹理流接收残差 x−G(x)。由于 G 已归一化且固定，两者严格满足分解恒等式，'
     '因此输入信息没有被丢弃，只是被重新路由。')
body('纹理流经过四块卷积编码器，在步长 8、16、32 上产生特征 H8、H16、H32，通道数为 32、48、64。'
     '这些特征在检测头之前注入对应的颈部特征：')
equation(omml.eq_inject(), 1)
body('其中 αi 是逐尺度学习的标量，初始化为 0.1；c 是辅助分类器在池化 P3 特征上预测的类别分布；'
     'gi(c)=2σ(Wic+bi) 是取值于 [0,2] 的逐通道门控。门控参数被初始化到训练开始时 g≈0.036，'
     '使式（1）在最初若干次迭代中与基线检测器数值等价；网络因此从预训练的 COCO 函数出发，'
     '而不是从一个被扰动的函数出发。对 c 的依赖本应是它与普通注意力门控的本质差别：'
     '类龟裂的预测打开细尺度通道，而类斑块的预测让它们近乎关闭。')
body('以上是设计。实测并非如此，我们按实测结果而非设计意图报告：在 200 轮固定日程末轮，门控对每一类、'
     '每一尺度都取 0.0358±0.0001（范围 0.0357–0.0359，初始值为 0.0360），而驱动它的类别估计不具判别性'
     '——在第 0 折测试集上 top-1 准确率为 16.7%（D1）与 16.4%（D1+D3），六类问题下即随机水平，'
     '最大类别概率均值仅 0.17。因此门控从未打开，式（1）退化为 αi·g·Hi 且 g 为常数，即一个固定尺度的'
     '残差注入，其强度完全由优化器通过 α 设定：D1 为 α=(0.10, 0.26, 0.47)，D1+D3 为 α=(0.10, 0.32, 0.25)，'
     '注入量不超过所承载高频特征幅值的 1.7%。部分原因也在训练日程之中：式（5）的稀疏项从一开始就把门控'
     '压向零，而当门控输入不含类别信息时，检测损失中没有足够强的反向梯度把它打开。第 4.4 节量化这一诊断，'
     '图 4 给出三条测量。之所以写入本文，是因为另一种做法——把该分支描述为类条件机制、让读者以为它确实'
     '生效——会把表 3 的全部结果归因于一个从未被激活的门控。')
body('为阻止纹理分支重新编码语义，我们用 Hilbert–Schmidt 独立性准则[9]惩罚两流池化表征之间的统计依赖：')
equation(omml.eq_hsic(), 2)
body('其中核函数为高斯核，带宽取中位数启发式。平方根使该项跨批次尺度无关；根号内的 ε=10⁻⁸ 并非装饰：'
     '缺少它时，HSIC=0 处的导数无界，只要有一个批次关闭了纹理流，就会把 NaN 注入主干的每一个参数'
     '（见 4.6 节）。')

h2('3.3  D3：混淆感知的类原型解耦')
body('池化语义特征 z0 被投影为 128 维嵌入并做 L2 归一化，随后与原型库 P 比较；原型库以动量 0.99 由'
     '批次内各类的嵌入更新。从未被观测到的类原型不参与比较，而不是被当作零向量，同样是为了避免'
     '退化的归一化。')
body('原型目标是一个带温度的对比项：')
equation(omml.eq_proto(), 3)
body('其中 M 为（样本，出现类别）对的集合，τ=0.07，取值足够小，使该项由每幅图像中最难的已出现类别主导。'
     '它的作用不是分类（检测头已经承担分类），而是让嵌入几何足够稳定，使式（4）的间隔具有意义。')
body('辅助分类器基于余弦相似度，并带类别可加间隔。类别 c 的间隔由原型几何设定：')
equation(omml.eq_margin(), 4)
body('于是原型近乎平行的类别获得较大间隔，而分离良好的类别几乎不获间隔。尺度 β=0.5 使间隔落在余弦'
     'logit 的动态范围内；分类器以多热标签上的二元交叉熵训练，温度取 10。它按设计应向式（1）的门控'
     '提供输入，从而闭合回路：间隔锐化类别估计，而类别估计决定接纳多少纹理。但在本文实现的模型中，'
     '门控的输入来自另一个未由该损失获得梯度的投影层，门控因此停在其初始值（见 3.2 节）。间隔项'
     '实际只作用于检测器的嵌入几何，本文全篇按这一理解表述。')

h2('3.4  总目标')
body('检测损失为标准的 YOLOv8 损失（边框、分类、DFL）。训练目标在此基础上加入若干正则项，其权重在'
     '验证集上一次性调定：')
equation(omml.eq_total(), 5)
body('末项使门控保持稀疏，使纹理分支只解释它本应解释的残差。四项均只在训练期生效。推理时只有第一项'
     '留存：原型库与辅助分类器被丢弃，且由于 g 为常数，门控分支压缩为逐尺度标量 αi，这也解释了为何'
     'D1 的参数开销只来自高频编码器。')

h2('3.5  复杂度')
body('相对 YOLOv8s，参数量由 11.195 M 增至 11.299 M，计算量由 28.66 GFLOPs 增至 29.35 GFLOPs，'
     '即 +0.9% 与 +2.4%。在本文使用的 RTX 4060 Laptop 上，批大小为 1 时吞吐为基线 170 FPS、'
     'D1 154 FPS、D1+D3 149 FPS（表 5）。高频分支是唯一降低吞吐的部件；D3 在推理时零成本。')

h1('4  实验')
h2('4.1  数据集与协议')
body('NEU-DET 包含热轧带钢六类缺陷的 1800 幅 200×200 灰度图像，每类 300 幅[2]。我们不采用官方发布的'
     '1260/360/180 划分（其 180 幅测试集无法分辨约三个 mAP50 点以下的差异），而是在全部 1800 幅图像上'
     '做分层五折交叉验证：每折每类留出 60 幅（共 360 幅）作测试集，每类 24 幅（共 144 幅）作验证集'
     '用于收敛监测，其余每类 216 幅（共 1296 幅）用于训练。因此数据集中每幅图像都被预测且仅被预测一次，'
     '配置之间的比较在折层面配对。由于验证集每类仅 24 幅，在其上选出的检查点带有与所测模块无关的噪声成分；'
     '本文全程评估的权重因此是固定 200 轮余弦日程的末轮权重，4.9 节量化若改用另一种选择会改变什么。'
     '类别顺序采用官方顺序，图像按 letterbox 缩放至 640×640。由于原图仅 200×200，mosaic 增强会把每个'
     '缺陷缩小到四分之一尺度，而这恰是本研究依赖的纹理证据，因此我们关闭 mosaic 与随机缩放，并明确记录'
     '这一偏离，使与文献中 mosaic 训练的基线比较不被混淆。几何与光度增强（水平翻转、HSV 亮度抖动）'
     '只作用于训练集；验证与测试图像不做增强。')
caption('表 1  NEU-DET 的构成与逐类边框几何，由本研究使用的标注文件在全部 1800 幅图像上直接统计'
        '（共 4189 个框）。框面积比为框的 w·h 均值除以 200×200；每折按每类 216/24/60 幅划分'
        '训练/验证/测试。')
table([['类别', '图像数', '实例数', '平均边框 (w×h, px)', '框面积比'],
       ['crazing', '300', '689', '125.1 × 75.3', '0.231'],
       ['inclusion', '300', '1011', '28.5 × 85.1', '0.071'],
       ['patches', '300', '881', '56.2 × 83.4', '0.128'],
       ['pitted_surface', '300', '432', '127.3 × 173.0', '0.567'],
       ['rolled_in_scale', '300', '628', '73.1 × 77.8', '0.147'],
       ['scratches', '300', '548', '61.3 × 115.0', '0.092']],
      [4.6, 2.0, 2.0, 4.4, 2.4], left_cols=(0,))

h2('4.2  实现细节')
body('所有运行都从 COCO 预训练的 YOLOv8s 权重出发，训练 200 轮，优化器为 SGD（动量 0.937，'
     '权重衰减 5×10⁻⁴），学习率 0.01，前 3 轮按迭代做 warm-up，随后余弦衰减至 0.0001，批大小 16，'
     '开启自动混合精度，EMA 衰减 0.999。水平翻转保持 0.5，HSV 亮度抖动 0.4（图像为灰度，'
     '故关闭色相与饱和度），不使用 mosaic 与随机缩放。不设早停：二十次运行均跑满日程，'
     '这正是末轮协议得以良好定义的前提。硬件为单块 RTX 4060 Laptop GPU（8 GB），'
     '一次 200 轮运行耗时 45–52 分钟，本文报告的二十次运行合计约 17 小时。表 3 中的每种配置都在'
     '相同的五折上、以相同随机种子（0）与相同数据顺序从头训练，因此各行之间的差异只来自启用的模块；'
     '表 3、表 4 的所有数字均为五折的均值±标准差，显著性用五对折上的配对 t 检验评估（df=4，'
     '双侧临界值 t=2.776）。被评估的权重是该日程的末轮；4.9 节用“验证集最优”选择重做整套消融，'
     '使这一选择的代价可见，而不是被假定。')
caption('表 2  训练配置。消融的所有行共享该设置。')
table([['设置', '取值', '设置', '取值'],
       ['主干／宽度', 'YOLOv8s，width 0.5', '优化器', 'SGD，动量 0.937'],
       ['输入尺寸', '640×640 letterbox', '学习率日程', '余弦 0.01 → 1e−4，warm 3 轮'],
       ['轮数／批大小', '200 / 16', '权重衰减', '5×10⁻⁴'],
       ['Mosaic／随机缩放', '0.0 / 0.0（关闭）', 'AMP／EMA', '开启 / 0.999'],
       ['翻转／HSV-V', '0.5 / 0.4（仅训练）', '验证集', '每折 144 幅（监测）'],
       ['高频分支宽度', '32 / 48 / 64', '损失权重', '0.5、0.5、0.2、0.01'],
       ['门控初始化', 'g ≈ 0.036', '原型', '动量 0.99，τ=0.07，β=0.5']],
      [3.6, 4.4, 3.0, 5.0], left_cols=(0, 1, 2, 3))

h2('4.3  评价指标')
body('我们报告 mAP50、mAP50-95 以及 IoU 0.5 下的精确率与召回率，置信度阈值取 0.001，NMS IoU 取 0.7，'
     '由自研实现计算，并在官方权重上与 Ultralytics 交叉核对（验证集 mAP50 为 0.7342 对 0.7420，'
     '0.008 的差异可归因于 NMS 细节）。不做测试时增强：每折的训练数据加载器只增强训练集，'
     '验证与测试图像原样送入，因此同一检查点总是给出同一数字。被评估的权重是固定 200 轮余弦日程的'
     '末轮，故测试列不含任何基于验证数据的选择；4.9 节展示若改用常规的“验证集最优”检查点会改变什么。'
     '主要差异所附的 95% 区间为图像级配对 bootstrap：五折测试集合并为 1800 幅图像，有放回重采样 2000 次，'
     '并在相同重采样下标下由两个模型缓存的检测结果重算 mAP50，即在图像层面配对。')

h2('4.4  消融实验')
body('表 3 在五折上分离两个模块及其组合。D1 使测试 mAP50 改变 −0.1 点，由 0.718 变为 0.717，'
     '折配对上的 t 检验给出 t=−0.46（p=0.671，不显著）——这是严格意义上的零结果：没有系统方向，'
     '而不只是尚未证实的增益。D3 是更强的成分，带来 1.8 点（0.718→0.736，t=3.24，p=0.032，'
     '在 p<0.05 下显著），且其 mAP50-95 的折间离散度是所有行中最小的，这正是“稳定嵌入而非增加容量”的'
     '正则项特征。组合达到 0.728，即高于基线 1.0 点，但低于 D3 单独 0.8 点（t=1.97，p=0.120，不显著）。'
     '两个模块因此并不叠加，而下面的诊断说明了它们为何不可能叠加：门控关闭时，频域分支的注入量至多为'
     '高频特征的 1.7%，不足以改变原型间隔已经作出的判断。D3 的测试精确率由'
     '0.687 变为 0.679、召回率由 0.575 变为 0.617；增益因此由召回驱动，以 0.8 点精确率为代价，'
     '而非来自阈值平移。对合并的 1800 幅测试图像做 2000 次有放回重采样证实该排序：差值的图像级 95% '
     '区间对 D3 为 [+0.5, +3.6] 点（+2.0 点，单侧 p=0.004），对组合为 [−0.6, +2.7] 点（+1.1，p=0.096），'
     '对 D1 为 [−1.5, +1.7] 点（+0.1，p=0.446）。因此 D3 是唯一在两种统计下区间都排除零的配置。')
caption('表 3  NEU-DET 五折交叉验证消融（200 轮，五折均值±标准差；关闭 mosaic 与随机缩放，'
        '评估不做增强）。权重为固定日程的末轮，故无验证数据进入模型选择；每幅测试图像仅被预测一次。')
table([['配置', '测试 mAP50', '测试 mAP50-95', '测试 P', '测试 R'],
       ['基线 YOLOv8s', '0.718 ± 0.003', '0.445 ± 0.017', '0.687 ± 0.019', '0.575 ± 0.024'],
       ['+ D1', '0.717 ± 0.003', '0.442 ± 0.015', '0.686 ± 0.019', '0.592 ± 0.016'],
       ['+ D3', '0.736 ± 0.013', '0.450 ± 0.007', '0.679 ± 0.009', '0.617 ± 0.019'],
       ['D1 + D3', '0.728 ± 0.013', '0.454 ± 0.023', '0.691 ± 0.015', '0.589 ± 0.023']],
      [4.4, 3.2, 3.4, 2.8, 2.8], left_cols=(0,))
body('折层面的视图比聚合数字更重要。图 3 给出各折的单独结果：D3 在 5 折中全部胜过其配对基线，'
     'D1 为 5 折中 2 折，D1+D3 为 5 折中 4 折。由于折配对消除了数据集层面的方差，配对差值正是上述 '
     't 检验所量化的对象：D3 为 +1.8±1.3 点（dz=1.4），组合为 +1.0±1.2 点（dz=0.9）。')
figure(os.path.join(FIG, 'fig3_seeds.png'), 13.0)
caption('图 3  四种配置在 5 折测试集上的 mAP50；柱线标出折均值，点线为基线均值。'
        'D3 在 5 折中全部高于其配对基线。')

body('D1 的零结果有一个机械层面的解释，把这一解释测出来本身也是结果的一部分。在第 0 折的 360 幅测试图像上，'
     '对末轮权重记录式（1）实际使用的三个逐尺度门控值，以及驱动它们的类别估计 c。门控对每一类、每一尺度'
     '都取 0.0358±0.0001（范围 0.0357–0.0359，初始值为 0.0360），而 c 不具判别性：六类问题下 D1 的 '
     'top-1 准确率为 16.7%、D1+D3 为 16.4%，即随机水平，最大类别概率均值 0.17。门控因此从未打开，'
     '网络真正训练的是逐尺度标量：D1 的 α=(0.10, 0.26, 0.47)，D1+D3 为 (0.10, 0.32, 0.25)，'
     '使注入项仅为其所承载高频特征幅值的 0.4%–1.7%。部分原因也写在训练日程里：式（5）的稀疏项从一开始'
     '就把门控压向零，而当门控输入不携带类别信息时，检测损失中没有足够强的反向梯度把它打开。图 4 给出'
     '这三项测量。之所以写入本文，是因为另一种做法——把该分支描述为类条件机制、让读者假定其生效——'
     '会把表 3 的全部结果归因于一个从未被激活的门控。')
figure(os.path.join(FIG, 'fig7_gate_diag.png'), 13.0)
caption('图 4  第 0 折测试集（360 幅，末轮权重）上的门控诊断。(a) D1 与 D1+D3 在三个注入尺度上的门控均值，'
        '虚线为初始化值；(b) 学到的逐尺度 α 与有效注入量 α·g；(c) 驱动门控的类别估计 top-1 准确率与随机水平。')

h2('4.5  增益在哪里，又在哪里丢失')
body('表 4 与图 5 把聚合数字按类别拆解到测试集（五折合并）。径向谱几乎相同的两个类别正是设计目标，'
     '它们在 D3 下随之移动：龟裂 0.361±0.060→0.383±0.055（+2.2 点），氧化铁皮压入 '
     '0.568±0.037→0.630±0.038（+6.2 点）。在 D1 下同两类分别变化 −5.0 与 +0.1 点，'
     '这正是单靠频域分支无法越过显著性门槛的原因。证据由形状或面积主导的类别，在所有配置中都停留在'
     '基线值的一两点之内，这是作用于类别边界而非作用于输入的模块所应有的不变性。组合并非处处优于 D3：'
     'pitted_surface 相对基线有所损失，这是表 3 聚合结果的逐类对应。AP 的排序在同样 1800 幅图像上、'
     '置信度 0.25 的工作点召回中得到印证：氧化铁皮压入在 D3 下由其 628 个实例的 21.0% 提升到 23.9%，'
     '而龟裂在所有配置中都停留在 2.9% 至 3.9% 之间，因为它长而破碎的框很少达到 IoU 0.5，'
     '其 AP 由工作点所丢弃的低置信检出支撑。')
caption('表 4  测试集逐类 AP50，五折均值±标准差。龟裂与氧化铁皮压入是设计所针对的类别。')
table([['类别', '基线', '+ D1', '+ D3', 'D1 + D3'],
       ['crazing', '0.361 ± 0.060', '0.311 ± 0.066', '0.383 ± 0.055', '0.364 ± 0.106'],
       ['inclusion', '0.786 ± 0.045', '0.803 ± 0.017', '0.784 ± 0.038', '0.801 ± 0.032'],
       ['patches', '0.890 ± 0.030', '0.899 ± 0.038', '0.895 ± 0.024', '0.893 ± 0.029'],
       ['pitted_surface', '0.820 ± 0.054', '0.831 ± 0.040', '0.843 ± 0.034', '0.812 ± 0.048'],
       ['rolled_in_scale', '0.568 ± 0.037', '0.569 ± 0.026', '0.630 ± 0.038', '0.612 ± 0.058'],
       ['scratches', '0.884 ± 0.037', '0.888 ± 0.021', '0.883 ± 0.012', '0.887 ± 0.026']],
      [4.2, 3.3, 3.3, 3.3, 3.3], left_cols=(0,))
figure(os.path.join(FIG, 'fig4_per_class.png'), 13.0)
caption('图 5  表 3 四种配置的测试集逐类 AP50；误差棒为五折标准差。')

body('图 6 展示了该工作点在单幅图像上究竟度量了什么（第 0 折）。两幅龟裂图像中，目标区域的纹理清晰可见，'
     '基线在 0.25 阈值下没有给出该区域的任何检测，而 D3 在其上给出了框；两幅氧化铁皮压入图像中，'
     '基线分别漏掉 3 个中的 2 个与 2 个中的 1 个实例，D3 将其找回。我们不把这理解为容量效应：'
     'D3 新增的框落在基线在更低置信度下本已响应的同一片纹理上，这正是类别边界上的间隔所应带来的效果。')
figure(os.path.join(FIG, 'fig6_qualitative.png'), 14.0)
caption('图 6  第 0 折四幅测试图像在置信度 0.25 下的检测结果（末轮权重）。绿色虚线为真值，'
        '红色为预测框并标注置信度。上行为龟裂，下行为氧化铁皮压入；左两列与右两列为同类别的两幅不同图像；'
        'TP 统计所示类别在 IoU 0.5 下被正确检出的实例数。')

h2('4.6  两个必须避免的失败模式')
body('有两个实现细节让我们损失了若干次训练，值得记录，因为它们以静默而非报错的方式失败。')
body('第一，把正则项与高频分支是否存在绑在一起。在最初的实现中，附加损失仅在纹理分支存在时被激活，'
     '这使“仅 D3”那一行被当作普通 YOLOv8s 训练，并逐位复现基线，看上去是一次干净的消融，'
     '实际上是一次空消融。正则项作用于语义特征，必须与输入通路独立启用。')
body('第二，HSIC 项的平方根形式在零点处导数无界。关闭纹理分支时，池化的高频表征恒为零，HSIC 为零，'
     '即便该项权重为零，反向传播仍会产生 0×∞=NaN 并传播到整个主干：分类损失跳到 11.5，'
     'mAP 塌陷到 0.005，曲线看起来像超参数选得不好，而不是数值缺陷。在根号内加入 ε 并跳过权重为零的项'
     '即可消除该病态；两者都已在公开代码中实现。')

h2('4.7  效率与部署')
body('表 5 汇总开销。D1 花费基线 FLOPs 的 2.4%，在批大小 1 时损失约一成吞吐；D3 在推理时免费，'
     '因为原型库与辅助分类器只在训练期存在。组合以 149 FPS 运行，比基线低 12%。在本文使用的 8 GB '
     '笔记本 GPU 上，组合模型训练峰值显存为 4.8 GB，同一硬件上仍有余量支撑更大批大小或更宽的主干。')
caption('表 5  复杂度与速度。FPS 为批大小 1、FP16、RTX 4060 Laptop GPU 上三次测量的均值；'
        '峰值显存取自单次训练运行。')
table([['模型', '参数量 (M)', 'GFLOPs', 'FPS (bs=1)', '训练峰值 (MiB)'],
       ['基线 YOLOv8s', '11.195', '28.66', '170.0', '4320'],
       ['+ D1', '11.299', '29.35', '153.5', '4677'],
       ['+ D3', '11.195', '28.66', '170.7', '4380'],
       ['D1 + D3', '11.299', '29.35', '149.1', '4944']],
      [4.0, 3.0, 2.6, 3.2, 3.0], left_cols=(0,))

h2('4.8  讨论')
body('由这些数字可以得到三点观察。第一，原型间隔是针对性工具而非通用升级：它移动了证据为纹理的类别，'
     '而对证据为形状或面积的类别基本没有影响。对这样的模块只报告聚合 mAP50，会同时掩盖增益与不变性，'
     '这正是表 4 比表 3 更有信息量的原因。相比之下，频域分支在这里并未被证明具有针对性，因为这些运行中'
     '它从未真正条件化：诚实的表述是，1.7% 的注入量没有改变任何可测量的东西。')
body('第二，结果对收敛的依赖强于对模块的依赖。本研究的第一版用种子 0 训练四种配置各 100 轮，'
     '在测试集上完全没有提升，氧化铁皮压入甚至由 0.620 掉到 0.498；同一份代码跑 200 轮则为 D3 带来 '
     '1.8 点，并使该类别回到基线水平以上。早期的数字并非模块的属性：在余弦衰减到 1×10⁻⁴ 的日程下，'
     '100 轮时注入强度与原型库尚未完成移动，比较实际测量的是两个训练未完成的模型。我们报告这一点，'
     '因为“单种子、短日程、小测试集”的消融恰好是最容易被噪声抵消真实效应的情形。')
body('第三，结果的统计状态被明确陈述。在五对折下（df=4，双侧临界值 t=2.776），D3 的配对差为 '
     '+1.8±1.3 点（t=3.24，p=0.032），组合为 +1.0±1.2 点（t=1.97，p=0.120）。因此我们不主张组合优于 D3。'
     '折所确立的是：原型间隔移动了两个困难类别，而频域分支单独不能；前者作为本文的贡献呈现，'
     '后者作为同一协议使之可见的负结果呈现，其机制由 4.4 节的门控诊断给出。')

h2('4.9  检查点选择的敏感性')
body('已发表的 NEU-DET 消融大多保留验证集 mAP 最优的检查点。在 360 幅的划分上这一选择是合理的，'
     '但此处每折每类只留 24 幅作验证，被选中的轮次会因与模块无关的原因在折间漂移。表 6 在该协议下'
     '重做整套消融。点估计几乎不动（D3 +1.9 点、D1 +0.9 点、组合 +1.4 点），但基线自身的折间离散度'
     '由 0.003 增至 0.016，这种膨胀进入每个配对差值的方差：D3 的 t 统计量由 3.24 降到 1.60，'
     'p 值由 0.032 升到 0.186（不显著）。两者都报告，因为它们之间的差别不是结果，而是检查点选择方式的'
     '副产物；用常规协议复现本消融的读者会得到相同的点估计和更弱的检验。')
caption('表 6  改用“验证集最优”检查点选择（而非末轮）的同一消融，五折均值±标准差。'
        '与表 3 对照：点估计一致，方差不然。')
table([['配置', '测试 mAP50', '测试 mAP50-95', 'Δ mAP50（对基线）', 'p（配对 t）'],
       ['基线 YOLOv8s', '0.710 ± 0.016', '0.436 ± 0.025', '—', '—'],
       ['+ D1', '0.719 ± 0.010', '0.442 ± 0.020', '+0.9', '0.200'],
       ['+ D3', '0.730 ± 0.016', '0.448 ± 0.016', '+1.9', '0.186'],
       ['D1 + D3', '0.724 ± 0.011', '0.445 ± 0.014', '+1.4', '0.236']],
      [4.2, 3.4, 3.4, 3.4, 2.6], left_cols=(0,))

h2('4.10  GC10-DET 上的跨数据集迁移')
body('在单一基准上测得的增益，在被别处检验之前只是关于该基准的断言，因此我们在 GC10-DET 上重复整套消融。'
     '该数据集是产线上采集的连铸坯与热轧带钢的十类集合[19]。在其 2292 幅可用图像（3563 个框）中，'
     '划分远比 NEU-DET 偏斜：silk_spot 贡献 734 幅图像与 884 个框，而 rolled_pit 仅贡献 46 幅图像与 '
     '85 个框，相差一个数量级；另有 475 幅图像带有多于一个类别。协议沿用 4.1 节：200 轮、余弦日程至 '
     '1×10⁻⁴、关闭 mosaic 与随机缩放、末轮权重、相同种子。数据迫使两处偏离：折由迭代分层构建，'
     '使每折保留稀有类别，而不是 NEU-DET 那样的逐类计数；图像尺寸为 2048×1000 而非 200×200。'
     '每折约 1650 幅训练、184 幅验证、458 幅测试。')
body('表 7 给出聚合答案：三种配置与基线均无差异。D1 使测试 mAP50 改变 −1.81 点（t=−1.19，p=0.30），'
     'D3 改变 −1.04 点（t=−0.48，p=0.66），组合改变 −0.31 点（t=−0.17，p=0.87）；配对差值的每个 '
     'bootstrap 区间都包含零（D1 为 [−4.19, +0.90]，D3 为 [−4.50, +2.86]，组合为 [−3.35, +2.48]）。'
     '然而基线本身在该数据集上的折间标准差为 3.9 点，而在 NEU-DET 上仅 0.3 点，因此在 df=4 的配对检验下，'
     '此处无法分辨约三个点以下的效应，“无显著差异”是比“有显著差异”更弱的证据。原型间隔的增益因此'
     '没有被复现，我们也不主张它被复现。')
caption('表 7  GC10-DET 上的迁移检验，协议同表 3（五折、200 轮、末轮权重、无 mosaic 与随机缩放）。'
        'Δ 为折上配对差的均值；95% 区间为五对折上的 bootstrap。')
table([['配置', '测试 mAP50', 'Δ（对基线，点）', '配对 t', 'p', '95% 置信区间（点）', '胜出折'],
       ['基线', '0.6510 ± 0.0389', '—', '—', '—', '—', '—'],
       ['+ D1', '0.6329 ± 0.0184', '−1.81', '−1.19', '0.302', '[−4.19, +0.90]', '1/5'],
       ['+ D3', '0.6406 ± 0.0131', '−1.04', '−0.48', '0.655', '[−4.50, +2.86]', '2/5'],
       ['D1 + D3', '0.6479 ± 0.0194', '−0.31', '−0.17', '0.871', '[−3.35, +2.48]', '2/5']],
      [3.4, 3.2, 2.6, 1.8, 1.4, 3.4, 1.6], left_cols=(0,))
body('表 8 显示移动去了哪里。它并不是弥散的：在 D1+D3 下 inclusion 增益 +11.3 点、oil_spot +3.1、'
     'crescent_gap +2.5，而 rolled_pit 损失 16.4 点、waist_folding 损失 2.6。损失集中在最稀有的类别：'
     'rolled_pit 有 85 个框分布在 46 幅图像上（平均每幅 1.8 个，最多 6 个），因此每折其原型仅由约'
     '十七个框估计，方向由恰好落入该折的个别缺陷主导，这正是动量平均的类原型引入噪声而非间隔的情形。'
     '剔除唯一框数少于一百的类别后，九类均值为：基线 0.6905、D1 0.6884、D3 0.6853、组合 0.7053'
     '（+1.48 点，t=1.01，p=0.37，五折中三折更好）。D1+D3 是唯一不低于基线的配置，'
     '且其增益落在 NEU-DET 分析所指认的中频类别上。')
caption('表 8  GC10-DET 测试集逐类 AP50（五折平均）。末两行分别对全部十类、以及框数不少于一百的九类取均值，'
        'rolled_pit 为被剔除的类别。')
table([['类别', '框数', '基线', '+ D1', '+ D3', 'D1 + D3', 'Δ（D1+D3）'],
       ['crease', '74', '0.288', '0.256', '0.279', '0.283', '−0.5'],
       ['crescent_gap', '265', '0.892', '0.885', '0.914', '0.917', '+2.5'],
       ['inclusion', '347', '0.333', '0.398', '0.346', '0.446', '+11.3'],
       ['oil_spot', '569', '0.661', '0.713', '0.684', '0.692', '+3.1'],
       ['punching_hole', '329', '0.984', '0.979', '0.980', '0.985', '+0.1'],
       ['rolled_pit', '85', '0.295', '0.133', '0.238', '0.132', '−16.4'],
       ['silk_spot', '884', '0.633', '0.632', '0.616', '0.640', '+0.8'],
       ['waist_folding', '143', '0.800', '0.730', '0.757', '0.774', '−2.6'],
       ['water_spot', '354', '0.812', '0.806', '0.817', '0.814', '+0.1'],
       ['welding_line', '512', '0.812', '0.796', '0.774', '0.797', '−1.4'],
       ['十类均值', '3563', '0.651', '0.633', '0.641', '0.648', '−0.31'],
       ['九类均值（剔除 < 100 框）', '3478', '0.690', '0.688', '0.685', '0.705', '+1.48']],
      [4.6, 1.8, 2.0, 2.0, 2.0, 2.2, 2.6], left_cols=(0,))
body('一种修补方式呼之欲出，却并不奏效，这值得报告，因为它指出了边界究竟是什么。如果 rolled_pit 的损失'
     '源于不可靠的原型污染了共享嵌入，那么在对比项中降低稀有类权重应当能把它救回来。于是我们以类频次'
     '加权的原型损失重跑五折，w∝N 归一化到单位均值（α=1，第一折中 rolled_pit 为 0.24、silk_spot 为 2.53），'
     '其余不变。表 9 给出结果：聚合值降至 0.6384（−1.25 点，p=0.51），rolled_pit 进一步下降，'
     '由 0.238 降到 0.189，而基线为 0.295。加权唯一买到的是稳定性：折间标准差由 1.3 点降到 0.6 点，'
     '是本研究所有配置中最紧的。对一个优化压力本就不足的类别减轻压力，是错误的处方：每折约六十个框时，'
     'rolled_pit 需要的是更多信号而不是更少，瓶颈在样本数而非目标的加权方式。上文所述的适用边界'
     '因此不是一个调坏了的超参数的副产物；我们报告这次失败的修补，而不去报告一次平静无事的修补。')
caption('表 9  GC10-DET 上的频次加权原型损失：对 rolled_pit 退化的尝试性修补。'
        '权重为 w∝N 并归一化到单位均值，其余设置同表 7。')
table([['配置', '测试 mAP50', 'Δ（对基线，点）', 'p', 'rolled_pit AP50', '折间 SD（点）'],
       ['基线', '0.6510 ± 0.0389', '—', '—', '0.295', '3.9'],
       ['+ D3', '0.6406 ± 0.0131', '−1.04', '0.66', '0.238', '1.3'],
       ['+ D3，频次加权', '0.6384 ± 0.0061', '−1.25', '0.51', '0.189', '0.6']],
      [4.2, 3.4, 3.2, 1.4, 3.0, 2.6], left_cols=(0,))

h1('5  局限')
body('正面证据来自单一数据集与单一检测器尺度。NEU-DET 含 1800 幅 200×200 图像，因此缺陷的几何（不只是'
     '纹理）受到约束，且其六个类别各有 300 幅而相互平衡，这是有利于类原型项的情形。4.10 节的迁移检验'
     '消除了部分异议，并给出否定回答：在 GC10-DET 上三种配置与基线无差异，方法仅在框数多于一百的九类上'
     '得以保留；按类频次对原型损失加权这一显而易见的修补，使稀有类别更糟而非更好（表 9），'
     '把边界定位在样本数而非目标函数上。因此尚未检验的，不是增益能否经受数据集更换，而是它能否在数据集'
     '固定而类平衡改变时存活：GC10-DET 混淆了这两者，平衡类别的 APDDD 或全分辨率线扫图像可以把它们分开。'
     '类条件门控是本文最清楚的缺口：在本文报告的模型中它从未离开初始值（图 4），因此表 3 所评估的'
     '只是一个不超过高频特征 1.7% 的固定逐尺度注入。这既是机制的局限，更是证据的局限——以预测类别为条件'
     '接纳纹理究竟是否有益，仍未得到检验；而能让这种门控打开的训练信号（注入点处具有判别性的类别估计，'
     '以及弱到允许其增长的稀疏项）必须先被确立，这个问题才可能回答。其标定在域偏移（如氧化皮颜色变化'
     '或不均匀照明）下未作研究，原因相同。'
     '每折贡献 360 幅测试图像，且各比较共用相同的折，因此折层面 t 检验是主要统计量；合并 1800 幅预测的'
     '图像级 bootstrap 与之并列报告，两种统计对“哪种配置与基线不同”的判断一致。统计没有解决的是幅度：'
     '两点左右的聚合增益处于六类基准的分辨极限，而逐类移动（氧化铁皮压入上六点）才是证据集中之处。'
     '最后，频域分支单独并不奏效，而 4.4 节的门控诊断给出了机制层面的原因：注入从未超过高频特征的 1.7%。')

h1('6  结论')
body('混淆感知的原型间隔是一种廉价、可解释的方式，用来挽回以形状为主导的检测器所漏掉的缺陷类别；'
     '而催生它的频域分支，最终并不是产生增益的那一部分。在覆盖全部 1800 幅 NEU-DET 图像的五折交叉验证下，'
     '原型模块 D3 把测试 mAP50 由 0.718 提升到 0.736（+1.8 点，配对 t=3.24，p=0.032，'
     '图像级 95% 区间 [+0.5, +3.6]），把氧化铁皮压入的 AP50 由 0.568±0.037 提升到 0.630±0.038，'
     '且推理零成本。频域分支 D1 单独带来 −0.1 点（不显著），组合（0.728）也未超过 D3。'
     'GC10-DET 上的迁移检验对三种配置都给出零差异；剔除唯一框数少于一百的类别后，组合是唯一仍高于基线的'
     '配置（九类均值 +1.5 点），这把方法的边界定位在类内样本稀缺之处，而非数据集边界。'
     '留下的是两样东西：一项在缺陷物理规律指示之处确实生效的机制，以及一份关于它移动了什么、'
     '又原样留下了什么的逐类说明。支撑这份说明的协议（折配对、每折 360 幅测试图像、1800 幅图像各被预测一次）'
     '足以暴露零效应而非掩盖零效应；配方也可复现到那两个会静默使双流消融失效的数值陷阱。')

h1('作者贡献声明')
body('易小泉：概念构思、方法设计、软件实现、验证、形式分析、调查研究、初稿撰写、审阅与编辑、项目监督。'
     'Xianghong Deng：数据整理、调查研究、验证。Sichao Zhang：形式分析、可视化、审阅与编辑。')
h1('利益冲突声明')
body('作者声明，本文不存在已知的可能影响其工作的经济利益冲突或个人关系。')
h1('基金资助')
body('本文受湖南省自然科学基金面上项目（2026JJ80015）与湖南省教育厅科学研究项目（25B1021）资助。')
h1('数据可用性')
body('NEU-DET 由东北大学公开提供，GC10-DET 来自文献[19]的基准发布；本文使用的分层五折划分、'
     '复现表 3 至表 9 的代码、配置与训练权重，可向作者索取。')
h1('致谢')
body('感谢 Ultralytics 框架的开发者提供本研究使用的基线实现。')

h1('参考文献')
REFS = [
    'SONG K, YAN Y. A noise robust method based on completed local binary patterns for hot-rolled '
    'steel strip surface defects[J]. Applied Surface Science, 2013, 285: 858-864.',
    'HE Y, SONG K, MENG Q, et al. An end-to-end steel surface defect detection approach via fusing '
    'multiple hierarchical features[J]. IEEE Transactions on Instrumentation and Measurement, 2020, '
    '69(4): 1493-1504.',
    'JIANG X, CUI Y, CUI Y, et al. Optimization algorithm of steel surface defect detection based on '
    'YOLOv8n-SDEC[J]. IEEE Access, 2024, 12: 95106-95117.',
    'YOU C, KONG H. Improved steel surface defect detection algorithm based on YOLOv8[J]. IEEE Access, '
    '2024, 12: 99570-99577.',
    'NI Y, WU Q, ZHANG X. FMR-YOLO: an improved YOLOv8 algorithm for steel surface defect '
    'detection[J]. IET Image Processing, 2025, 19(1): e70009.',
    'FUJIEDA S, TAKAYAMA K, HACHISUKA T. Wavelet convolutional neural networks[EB/OL]. '
    'arXiv:1802.08091, 2018.',
    'BELILA D, KHALDI B, AIADI O. Wavelet texture descriptor for steel surface defect '
    'classification[J]. Materials, 2024, 17: 5873.',
    'SNELL J, SWERSKY K, ZEMEL R. Prototypical networks for few-shot learning[C]//Advances in Neural '
    'Information Processing Systems 30. 2017.',
    'GRETTON A, BOUSQUET O, SMOLA A, et al. Measuring statistical dependence with Hilbert-Schmidt '
    'norms[C]//Algorithmic Learning Theory. 2005: 63-77.',
    'LIN T Y, DOLLAR P, GIRSHICK R, et al. Feature pyramid networks for object detection[C]//CVPR. 2017.',
    'HE K, ZHANG X, REN S, et al. Deep residual learning for image recognition[C]//CVPR. 2016.',
    'LIN T Y, GOYAL P, GIRSHICK R, et al. Focal loss for dense object detection[C]//ICCV. 2017.',
    'GE Z, LIU S, WANG F, et al. YOLOX: exceeding YOLO series in 2021[EB/OL]. arXiv:2107.08430, 2021.',
    'JOCHER G, CHAURASIA A, QIU J. Ultralytics YOLOv8[EB/OL]. 2023. '
    'https://github.com/ultralytics/ultralytics.',
    'BERGMANN P, FAUSER M, SATTLEGGER D, et al. MVTec AD: a comprehensive real-world dataset for '
    'unsupervised anomaly detection[C]//CVPR. 2019.',
    'LOSHHILOV I, HUTTER F. SGDR: stochastic gradient descent with warm restarts[C]//ICLR. 2017.',
    'KINGMA D P, BA J. Adam: a method for stochastic optimization[C]//ICLR. 2015.',
    'DENG J, DONG W, SOCHER R, et al. ImageNet: a large-scale hierarchical image database[C]//CVPR. 2009.',
    'LV X, DUAN F, JIANG J, et al. Deep metallic surface defect detection: the new benchmark and '
    'detection network[J]. Sensors, 2020, 20(6): 1562.',
]
for i, ref in enumerate(REFS, 1):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.0
    pf.space_after = Pt(2)
    pf.left_indent = Pt(21)
    pf.first_line_indent = Pt(-21)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = p.add_run('[%d] %s' % (i, ref))
    _cn(run, 9)

doc.save(OUT)
print('saved', OUT)
