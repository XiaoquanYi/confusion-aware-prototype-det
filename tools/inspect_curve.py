import torch

c = torch.load(
    r"runs\detect\runs\cv_f0_rtdetr\weights\last.pt",
    map_location="cpu", weights_only=False)
tr = c["train_results"]
ep = list(tr["epoch"]); m = list(tr["metrics/mAP50(B)"]); cl = list(tr["train/cls_loss"])

def fl(x):
    try:
        return float(x)
    except Exception:
        return float("nan")

last_ok = None
for e, x, y in zip(ep, m, cl):
    e = int(e); mv, cv = fl(x), fl(y)
    if e >= 70:
        flag = "" if (mv == mv and mv > 0) else "  <-- bad"
        print(f"ep {e:3d}  mAP50={mv:.4f}  cls={cv:.4f}{flag}")
    if mv == mv and mv > 0:
        last_ok = e
print("last epoch with nonzero mAP50:", last_ok)
