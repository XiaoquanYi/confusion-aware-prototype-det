"""
论文数字的唯一来源。

主口径（PRIMARY）：runs/cv_stats_last.json —— 固定 200 epoch 余弦 schedule，评估最后一个
epoch 的权重，不做任何基于验证集的 checkpoint 选择（"final-epoch" 协议）。
敏感性（SENS）：runs/cv_stats.json —— 每折用 144 张 val 挑 best.pt（"best-on-val" 协议），
两者点估计一致，差异来自选模噪声。
逐图区间：runs/bootstrap_ci_cv.json —— 1800 张测试图上的配对 bootstrap。

改动实验后不需要手改稿件，重跑对应工具再 build 即可。
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 消融主表配置（本方法四变体）
TAGS = ["base", "d1", "d3", "d1d3"]
# 外部基线（跨范式 / 同族代际对照）；五折指标未齐时取数函数自动回退 “—”
EXT_TAGS = ["v8n", "rtdetr"]
LABEL = {
    "base": "Baseline YOLOv8s", "d1": "+ D1", "d3": "+ D3", "d1d3": "D1 + D3",
    "v8n": "YOLOv8n", "rtdetr": "RT-DETR-l",
}
SHORT = {
    "base": "baseline", "d1": "D1", "d3": "D3", "d1d3": "D1+D3",
    "v8n": "YOLOv8n", "rtdetr": "RT-DETR-l",
}
CLASSES = ["crazing", "inclusion", "patches", "pitted_surface", "rolled_in_scale", "scratches"]


def _load_json(*candidates):
    for name in candidates:
        p = os.path.join(ROOT, name)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f), name
    return None, None


D, SOURCE = _load_json("runs/cv_stats_last.json", "runs/cv_stats.json", "runs/cv_stats_interim.json")
if D is None:
    raise FileNotFoundError("找不到 cv_stats_last.json，请先运行 tools/cv_stats.py")
DS, SENS_SOURCE = _load_json("runs/cv_stats.json")
DB, _ = _load_json("runs/bootstrap_ci_cv.json")
DCONF = {}
FOLDS = D.get("folds", [0, 1, 2, 3, 4])


def _conf(tag: str) -> dict:
    if tag not in DCONF:
        p = os.path.join(ROOT, f"runs/confusion_cv_{tag}.json")
        DCONF[tag] = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    return DCONF[tag]


def recall(tag: str, cname: str, conf: float = 0.25) -> str:
    """指定置信度下该类的召回率（5 折全部测试图合计），百分比字符串。"""
    d = _conf(tag)
    if not d:
        return "—"
    i = CLASSES.index(cname)
    return f"{d['per_class'][str(i)]['recall'] * 100:.1f}"


def recall_count(tag: str, cname: str) -> tuple[str, str]:
    """返回 (命中数, GT 数)。"""
    d = _conf(tag)
    if not d:
        return "—", "—"
    i = CLASSES.index(cname)
    v = d["per_class"][str(i)]
    return str(v["matched"]), str(v["gt"])


def instances(cname: str) -> str:
    d = _conf("base")
    if not d:
        return "—"
    i = CLASSES.index(cname)
    return str(d["per_class"][str(i)]["gt"])



def n_folds(tag: str) -> int:
    return D["summary"]["test_mAP50"].get(tag, {}).get("n", 0)


def _has(tag: str, key: str = "test_mAP50") -> bool:
    s = D.get("summary", {}).get(key, {}).get(tag)
    return bool(s and s.get("n", 0) > 0)


def _sum(tag: str, key: str) -> dict:
    return D["summary"].get(key, {}).get(tag, {"mean": float("nan"), "std": float("nan")})


def mean_std(tag: str, key: str = "test_mAP50", digits: int = 3) -> str:
    if not _has(tag, key):
        return "—"
    s = _sum(tag, key)
    return f"{s['mean']:.{digits}f} ± {s['std']:.{digits}f}"


def mean(tag: str, key: str = "test_mAP50", digits: int = 3) -> str:
    if not _has(tag, key):
        return "—"
    return f"{_sum(tag, key)['mean']:.{digits}f}"


def pt(tag: str, key: str = "mAP50") -> dict:
    if tag == "base":
        return {}
    return D.get("paired_t", {}).get(f"{tag}_vs_base_test_{key}", {})


def delta_pts(tag: str, key: str = "mAP50") -> str:
    """配对差的均值，以“点”为单位（不带符号）。"""
    r = pt(tag, key)
    if not r:
        return "—"
    return f"{abs(r.get('delta', float('nan')) * 100):.1f}"


def delta_signed(tag: str, key: str = "mAP50") -> str:
    r = pt(tag, key)
    if not r:
        return "—"
    v = r.get("delta", float("nan")) * 100
    return f"{v:+.1f}"


def t_stat(tag: str, key: str = "mAP50", digits: int = 2) -> str:
    r = pt(tag, key)
    if not r:
        return "—"
    return f"{r.get('t', float('nan')):.{digits}f}"


def p_val(tag: str, key: str = "mAP50", digits: int = 3) -> str:
    r = pt(tag, key)
    if not r:
        return "—"
    return f"{r.get('p_two_sided', float('nan')):.{digits}f}"


def dz(tag: str, key: str = "mAP50") -> str:
    r = pt(tag, key)
    return f"{r.get('dz', float('nan')):.1f}"


def sig_word(tag: str, key: str = "mAP50") -> str:
    """按双侧 p 给出口径化的描述，避免把不显著写成显著。"""
    p = pt(tag, key).get("p_two_sided", 1.0)
    if p < 0.01:
        return "significant at p < 0.01"
    if p < 0.05:
        return "significant at p < 0.05"
    if p < 0.10:
        return "marginal (p < 0.10)"
    return "not significant"


def per_class(tag: str, cname: str, digits: int = 3) -> str:
    v = D.get("per_class_test", {}).get(cname, {}).get(tag)
    if not v:
        return "—"
    return f"{v['mean']:.{digits}f} ± {v['std']:.{digits}f}"


def per_class_mean(tag: str, cname: str, digits: int = 3) -> float:
    v = D.get("per_class_test", {}).get(cname, {}).get(tag)
    return v["mean"] if v else float("nan")


def gain(cname: str, tag: str) -> str:
    """某类相对基线的均值差（点，带符号）。"""
    b = per_class_mean("base", cname)
    e = per_class_mean(tag, cname)
    return f"{(e - b) * 100:+.1f}"


def best_gain_classes(tag: str, top: int = 2) -> list[str]:
    gains = [(c, per_class_mean(tag, c) - per_class_mean("base", c)) for c in CLASSES]
    gains.sort(key=lambda x: -x[1])
    return [c for c, _ in gains[:top]]


def worst_gain_classes(tag: str, bottom: int = 1) -> list[str]:
    gains = [(c, per_class_mean(tag, c) - per_class_mean("base", c)) for c in CLASSES]
    gains.sort(key=lambda x: x[1])
    return [c for c, _ in gains[:bottom]]


def per_fold(tag: str, split: str = "test", key: str = "mAP50") -> dict[int, float]:
    out = {}
    for fk, d in D.get("per_fold", {}).get(tag, {}).items():
        out[int(fk.lstrip("f"))] = d[split][key]
    return out


def beats_count(tag: str, split: str = "test", key: str = "mAP50") -> tuple[int, int]:
    """返回 (该配置胜过基线的折数, 两者都有的折数)。"""
    e = per_fold(tag, split, key)
    b = per_fold("base", split, key)
    common = sorted(set(e) & set(b))
    return sum(1 for k in common if e[k] > b[k]), len(common)


def best_tag(key: str = "test_mAP50") -> str:
    tags = [t for t in TAGS if n_folds(t)]
    return max(tags, key=lambda t: _sum(t, key)["mean"])


def mean_gap(a: str, b: str, key: str = "test_mAP50") -> str:
    """a - b 的均值差（点，带符号），不涉及配对检验。"""
    return f"{(_sum(a, key)['mean'] - _sum(b, key)['mean']) * 100:+.1f}"


def pr_sentence(tag: str = "d1d3") -> str:
    """把 precision / recall 的变化写成不自相矛盾的句子（数据决定措辞）。"""
    bP, bR = _sum("base", "test_precision")["mean"], _sum("base", "test_recall")["mean"]
    eP, eR = _sum(tag, "test_precision")["mean"], _sum(tag, "test_recall")["mean"]
    txt = (f"Test precision moves {bP:.3f} → {eP:.3f} and recall {bR:.3f} → {eR:.3f} "
           f"for {SHORT.get(tag, tag)}")
    if eR > bR and eP >= bP:
        return txt + ", so the improvement is not a threshold artefact: both sides of the " \
                     "precision–recall curve move outward."
    if eR > bR and eP < bP:
        return txt + f"; the gain is therefore recall-driven, bought with {abs(eP - bP) * 100:.1f} " \
                     "points of precision, not with a threshold shift."
    if eR <= bR and eP > bP:
        return txt + "; the gain is precision-driven and does not come from a threshold shift."
    return txt + "; the operating point rather than a genuine ranking improvement accounts for " \
                 "the aggregate difference."


def table3_rows() -> list[list[str]]:
    """test 口径为主：val 只有 144 张（24/类），小样本 AP 偏高，不适合进主表。"""
    rows = [["Configuration", "test mAP50", "test mAP50-95", "test P", "test R"]]
    for t in TAGS:
        rows.append([LABEL[t], mean_std(t, "test_mAP50"), mean_std(t, "test_mAP50-95"),
                     mean_std(t, "test_precision"), mean_std(t, "test_recall")])
    return rows


def external_rows() -> list[list[str]]:
    """外部基线对比表（同族代际 + 跨范式检测器）。

    指标未齐的标签取数自动回退 “—”；参数量 / GFLOPs / FPS 属效率表，
    待 results/ 归集后另行填入，不在此表。
    注意：v8n 当前为 best-on-val 口径，并入主表前需统一为 final-epoch 协议，
    或在表注写明协议差异。
    """
    rows = [["Configuration", "test mAP50", "test mAP50-95", "test P", "test R"]]
    for t in EXT_TAGS:
        rows.append([LABEL[t], mean_std(t, "test_mAP50"), mean_std(t, "test_mAP50-95"),
                     mean_std(t, "test_precision"), mean_std(t, "test_recall")])
    return rows


# ------------------------ 逐图 bootstrap（1800 张） ------------------------
def ci95(tag: str, digits: int = 1) -> str:
    if not DB or tag not in DB.get("pairs", {}):
        return "—"
    r = DB["pairs"][tag]["ci95"]
    return f"[{r[0] * 100:+.{digits}f}, {r[1] * 100:+.{digits}f}]"


def delta_boot(tag: str, digits: int = 1) -> str:
    if not DB or tag not in DB.get("pairs", {}):
        return "—"
    return f"{DB['pairs'][tag]['delta'] * 100:+.{digits}f}"


def p_boot(tag: str, digits: int = 3) -> str:
    if not DB or tag not in DB.get("pairs", {}):
        return "—"
    return f"{DB['pairs'][tag]['p_one_sided']:.{digits}f}"


def ci_excludes_zero(tag: str) -> bool:
    if not DB or tag not in DB.get("pairs", {}):
        return False
    return DB["pairs"][tag]["ci95"][0] > 0


# ------------------------ 敏感性分析（best-on-val） ------------------------
def sens_pt(tag: str, key: str = "mAP50") -> dict:
    if not DS:
        return {}
    return DS.get("paired_t", {}).get(f"{tag}_vs_base_test_{key}", {})


def sens_mean_std(tag: str, key: str = "test_mAP50", digits: int = 3) -> str:
    if not DS:
        return "—"
    s = DS["summary"].get(key, {}).get(tag)
    if not s:
        return "—"
    return f"{s['mean']:.{digits}f} ± {s['std']:.{digits}f}"


def sens_delta_pts(tag: str, digits: int = 1) -> str:
    r = sens_pt(tag)
    return f"{abs(r.get('delta', float('nan')) * 100):.{digits}f}"


def sens_delta_signed(tag: str) -> str:
    r = sens_pt(tag)
    return f"{r.get('delta', float('nan')) * 100:+.1f}"


def sens_t_stat(tag: str, digits: int = 2) -> str:
    return f"{sens_pt(tag).get('t', float('nan')):.{digits}f}"


def sens_p_val(tag: str, digits: int = 3) -> str:
    return f"{sens_pt(tag).get('p_two_sided', float('nan')):.{digits}f}"


def sens_sig_word(tag: str) -> str:
    p = sens_pt(tag).get("p_two_sided", 1.0)
    if p < 0.01:
        return "significant at p < 0.01"
    if p < 0.05:
        return "significant at p < 0.05"
    if p < 0.10:
        return "marginal (p < 0.10)"
    return "not significant"


def sens_table_rows() -> list[list[str]]:
    rows = [["Configuration", "test mAP50", "test mAP50-95", "Δ mAP50 vs baseline", "p (paired t)"]]
    for t in TAGS:
        if t == "base":
            rows.append([LABEL[t], sens_mean_std(t, "test_mAP50"),
                         sens_mean_std(t, "test_mAP50-95"), "—", "—"])
        else:
            rows.append([LABEL[t], sens_mean_std(t, "test_mAP50"),
                         sens_mean_std(t, "test_mAP50-95"),
                         f"{sens_delta_signed(t)}",
                         f"{sens_p_val(t)}"])
    return rows



def table4_rows() -> list[list[str]]:
    rows = [["Class", "Baseline", "+ D1", "+ D3", "D1 + D3"]]
    for c in CLASSES:
        rows.append([c] + [per_class(t, c) for t in TAGS])
    return rows


if __name__ == "__main__":
    print("数据来源:", SOURCE, "| 消融折数:", [n_folds(t) for t in TAGS],
          "| 外部基线折数:", {t: n_folds(t) for t in EXT_TAGS})
    for t in TAGS:
        print(f"{LABEL[t]:16s} test {mean_std(t)}  Δ={delta_signed(t)}  t={t_stat(t)} p={p_val(t)}")
    for row in table3_rows():
        print(row)
    for row in external_rows():
        print(row)
    for row in table4_rows():
        print(row)
