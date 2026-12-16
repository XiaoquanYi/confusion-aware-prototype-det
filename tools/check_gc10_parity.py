"""
官方 GC10-DET（VOC XML，百度网盘原始包）与镜像版（HuggingFace YOLO txt）的一致性核对。

用途：论文 Data availability 要写清"用的是哪一份 GC10-DET"，同时确认镜像版
的坐标/类别没有在转换过程中被改动。核对四个层次：
  1. 图像数、XML 数、空标注数；
  2. 框总数，官方每个 <object> 与镜像每行 txt 的对应；
  3. 坐标是否逐框一致（中心点/宽高，6 位小数）；
  4. 类别名映射（官方是 `<id>_<拼音>`，且原文有笔误，需人工确认对应关系）。

用法：
    python tools/check_gc10_parity.py
    python tools/check_gc10_parity.py --official datasets/GC10-DET_official \
        --mirror datasets/GC10-DET_yolo_raw/data --out runs/gc10_parity.json
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import xml.etree.ElementTree as ET

MIRROR_NAMES = ["crease", "crescent_gap", "inclusion", "oil_spot", "punching_hole",
                "rolled_pit", "silk_spot", "waist_folding", "water_spot", "welding_line"]


def load_official(root: pathlib.Path):
    """stem -> [(cx, cy, w, h, cls_name)]，归一化到 0~1。"""
    out = {}
    empty = 0
    for x in (root / "lable").glob("*.xml"):
        r = ET.parse(x).getroot()
        W = float(r.find("size/width").text)
        H = float(r.find("size/height").text)
        objs = r.findall("object")
        if not objs:
            empty += 1
        lst = []
        for o in objs:
            b = o.find("bndbox")
            x1, y1, x2, y2 = [float(b.find(t).text) for t in ("xmin", "ymin", "xmax", "ymax")]
            lst.append(((x1 + x2) / 2 / W, (y1 + y2) / 2 / H,
                        (x2 - x1) / W, (y2 - y1) / H, o.find("name").text))
        out.setdefault(x.stem, []).extend(lst)
    return out, empty


def load_mirror(root: pathlib.Path):
    out = {}
    for s in ("train", "valid", "test"):
        for lab in (root / "labels" / s).glob("*.txt"):
            for line in lab.read_text().strip().splitlines():
                p = line.split()
                if len(p) < 5:
                    continue
                out.setdefault(lab.stem, []).append(
                    (float(p[1]), float(p[2]), float(p[3]), float(p[4]), int(p[0]))
                )
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--official", default="datasets/GC10-DET_official")
    ap.add_argument("--mirror", default="datasets/GC10-DET_yolo_raw/data")
    ap.add_argument("--out", default="runs/gc10_parity.json")
    a = ap.parse_args()

    O, empty = load_official(pathlib.Path(a.official))
    M = load_mirror(pathlib.Path(a.mirror))
    n_box_o = sum(len(v) for v in O.values())
    n_box_m = sum(len(v) for v in M.values())

    pair = collections.Counter()
    mism = []
    for s in set(O) & set(M):
        if len(O[s]) != len(M[s]):
            mism.append({"stem": s, "official_boxes": len(O[s]), "mirror_boxes": len(M[s])})
            continue
        a_o = sorted([(round(v[0], 4), round(v[1], 4), round(v[2], 4), round(v[3], 4), v[4]) for v in O[s]])
        b_m = sorted([(round(v[0], 4), round(v[1], 4), round(v[2], 4), round(v[3], 4), MIRROR_NAMES[v[4]])
                      for v in M[s]])
        for i in range(len(a_o)):
            if sum(abs(a_o[i][j] - b_m[i][j]) for j in range(4)) > 0.003:
                mism.append({"stem": s, "official": a_o[i], "mirror": b_m[i]})
                continue
            pair[(a_o[i][4], b_m[i][4])] += 1

    rep = {
        "official": {"stems": len(O), "boxes": n_box_o, "empty_xml": empty, "dir": a.official},
        "mirror": {"stems": len(M), "boxes": n_box_m, "dir": a.mirror},
        "only_in_official": sorted(set(O) - set(M)),
        "box_mismatch_samples": mism,
        "class_map": [{"official": k[0], "mirror": k[1], "boxes": v} for k, v in pair.most_common()],
    }
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"官方：{len(O)} 个标注文件 / {n_box_o} 个框（空标注 {empty}）")
    print(f"镜像：{len(M)} 个标注文件 / {n_box_m} 个框")
    print(f"仅官方有的图：{len(rep['only_in_official'])} 张 {rep['only_in_official']}")
    print(f"框数/坐标不一致：{len(mism)} 处 {mism[:3]}")
    print("类别映射：")
    for row in rep["class_map"]:
        print(f"  {row['official']:12s} -> {row['mirror']:15s} {row['boxes']}")
    print(f"报告写入 {a.out}")


if __name__ == "__main__":
    main()
