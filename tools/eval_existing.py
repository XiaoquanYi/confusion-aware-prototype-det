"""评估已有 checkpoint 在 fold0 val/test 上的指标，判断权重是否可抢救。"""
import argparse
from ultralytics import RTDETR

ap = argparse.ArgumentParser()
ap.add_argument("--weights", required=True)
ap.add_argument("--fold", type=int, default=0)
ap.add_argument("--imgsz", type=int, default=640)
a = ap.parse_args()

data = f"datasets/NEU-DET_cv/fold{a.fold}/data.yaml"
model = RTDETR(a.weights)
for split in ("val", "test"):
    res = model.val(data=data, split=split, imgsz=a.imgsz, conf=0.001,
                    iou=0.7, plots=False, verbose=False)
    b = res.box
    print(f"{split}: mAP50={float(b.map50):.4f}  mAP50-95={float(b.map):.4f}  "
          f"P={float(b.mp):.4f}  R={float(b.mr):.4f}")
