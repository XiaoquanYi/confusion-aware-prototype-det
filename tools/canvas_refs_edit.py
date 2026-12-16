"""通过 Canvas CLI 批量修订中文版论文的参考文献与相关表述。"""
import json
import subprocess

TOKEN = "cNGAOvhKAFGQUhLNNBL0jxnaX2W"

EDITS = [
    # [5] 作者与卷期更正（原条目把第一作者写成了 Ni J，期刊卷期缺失）
    ("NI J, et al. FMR-YOLO: an improved YOLOv8 algorithm for steel surface defect detection[J]. "
     "IET Image Processing, 2025. DOI: 10.1049/ipr2.70009.",
     "NI Y, WU Q, ZHANG X. FMR-YOLO: an improved YOLOv8 algorithm for steel surface defect "
     "detection[J]. IET Image Processing, 2025, 19(1): e70009."),
    # [6] 换成可核实的频域前端文献
    ("XIANG Z, XU Z, WU Q, et al. SFCW-Net: a spatial-frequency-domain coupling wavelet network for "
     "industrial surface defect detection[J]. Journal of Intelligent Manufacturing, 2026.",
     "FUJIEDA S, TAKAYAMA K, HACHISUKA T. Wavelet convolutional neural networks[EB/OL]. "
     "arXiv:1802.08091, 2018."),
    # 引言：让描述与 [5] 的实际内容一致
    ("结合动态上采样与 Inner-IoU 损失的 KAN 模块",
     "以轻量特征提取与感受野注意力颈部改进的 YOLOv8n"),
    ("以及基于小波子带的空频耦合",
     "以及把小波分解直接嵌入卷积的频域前端"),
    # 引言第三段：随 [6] 改为小波卷积
    ("简单拼接滤波器组", "直接把小波系数拼进特征"),
    ("或小波子带会重复主干已经具备的信息", "会重复主干已经具备的信息"),
    # 2.1 相关工作
    ("结合 DySample 与 InnerPIoU 的 KAN 增强 C2f 模块",
     "以快速轻量特征提取与感受野注意力颈部提升小目标精度的改进版"),
    # 2.2 相关工作：小波前端
    ("空频耦合网络以小波感知的调制与方向感知增益替代后期拼接",
     "另一条路线把小波分解直接嵌入卷积，作为替代普通下采样的频域前端"),
    ("；小波注意力多频带融合则在主干之前把低频结构与方向细节分离。",
     "，从而在主干之前就把低频结构与方向细节分开。"),
]


def call(pattern, content, rev):
    cmd = ["lark-cli", "docs", "+local-update", "--doc", TOKEN,
           "--command", "str_replace", "--pattern", pattern, "--content", content,
           "--revision-id", str(rev)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="strict")
    out = r.stdout
    start = out.find("{")
    data = {}
    if start >= 0:
        try:
            data = json.loads(out[start:])
        except json.JSONDecodeError:
            data = {}
    return r.returncode, data, out, r.stderr


rev = 0
for old, new in EDITS:
    code, data, out, err = call(old, new, rev)
    ok = data.get("ok")
    new_rev = None
    if isinstance(data.get("data"), dict):
        new_rev = data["data"].get("new_revision_id")
        if new_rev is None and isinstance(data["data"].get("command_result"), dict):
            new_rev = data["data"]["command_result"].get("new_revision_id")
    print(f"code={code} ok={ok} rev={rev}->{new_rev} | {old[:28]}")
    if not ok:
        print("STDOUT:", out[-600:])
        print("STDERR:", err[-300:])
        raise SystemExit(1)
    if new_rev is not None:
        rev = new_rev
print("done, last revision:", rev)
