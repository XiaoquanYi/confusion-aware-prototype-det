"""交叉验证：把本工程训出的 best.pt 转成 ultralytics 可加载的 ckpt，再用官方 val 复核 mAP。

目的：区分「训练真的不行」还是「本工程的 evaluate 有 bug」。
"""
import sys, yaml, torch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ultralytics.cfg import DEFAULT_CFG_DICT
from ultralytics.utils import IterableSimpleNamespace
from engine.train import build_model

cfg = yaml.safe_load(open("configs/baseline.yaml", encoding="utf-8"))
nc = int(cfg["data"]["nc"])
w = sys.argv[1] if len(sys.argv) > 1 else "runs/base_yolov8s/best.pt"
out = "runs/base_yolov8s/ul_ckpt.pt"

model = build_model(cfg, nc, torch.device("cpu"))
ck = torch.load(w, map_location="cpu", weights_only=False)
state = ck["model"] if "model" in ck else ck
model.load_state_dict(state, strict=False)
model.args = IterableSimpleNamespace(**DEFAULT_CFG_DICT)
model.eval()
torch.save({"model": model, "epoch": ck.get("epoch", 100), "best_fitness": None}, out)
print("已写", out)
