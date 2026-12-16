import sys, yaml, torch
from pathlib import Path
sys.path.insert(0, ".")
from models.freq_decoupled import FreqDecoupledDetector
from models.losses import ExtraLoss
from ultralytics.utils.loss import v8DetectionLoss
cfg = yaml.safe_load(open("configs/d3_only.yaml", encoding="utf-8"))
dev="cuda:0"; nc=6
m = FreqDecoupledDetector(nc=nc, use_hf=False, pretrained="yolov8s.pt").to(dev); m.train()
extra = ExtraLoss(cfg, nc, dim=128).to(dev)
cfg["loss"]["proto"]=0.5; cfg["loss"]["aux"]=0.0; cfg["loss"]["hsic"]=0.0
extra = ExtraLoss(cfg, nc, dim=128).to(dev)
imgs = torch.rand(4,3,640,640,device=dev)
batch={"img":imgs,"batch_idx":torch.tensor([0,0,1,2],device=dev,dtype=torch.float32),
       "cls":torch.tensor([[0],[1],[2],[3]],device=dev,dtype=torch.float32),
       "bboxes":torch.tensor([[.5,.5,.1,.1],[.3,.3,.2,.2],[.6,.4,.3,.1],[.2,.7,.15,.15]],device=dev)}
m.zero_grad(set_to_none=True)
preds, aux = m(imgs)
z = aux["z"].clone().requires_grad_(True)
aux2 = dict(aux); aux2["z"]=z
ex,items = extra(aux2, batch)
ex.backward()
print("ready", extra.proto.ready.tolist(), "l_proto", items["proto"].item(), "z.requires_grad", z.requires_grad, "z.grad", None if z.grad is None else z.grad.norm().item(),
      "emb_head first-layer grad norm", m.emb_head[0].weight.grad.norm().item() if m.emb_head[0].weight.grad is not None else None)
print("ready", extra.proto.ready)

