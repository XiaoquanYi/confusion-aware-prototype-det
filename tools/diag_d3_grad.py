"""诊断：D3 附加损失的梯度量级是否把检测损失推崩。"""
import sys, yaml, torch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from models.freq_decoupled import FreqDecoupledDetector  # noqa
from models.losses import ExtraLoss  # noqa
from ultralytics.utils.loss import v8DetectionLoss  # noqa

cfg = yaml.safe_load(open("configs/d3_only.yaml", encoding="utf-8"))
dev = "cuda:0"
nc = 6
m = FreqDecoupledDetector(nc=nc, use_hf=cfg["model"].get("use_hf", True),
                          pretrained="yolov8s.pt").to(dev)
m.train()
crit = v8DetectionLoss(m.det)
extra = ExtraLoss(cfg, nc, dim=128).to(dev)

# 造一个假 batch（不必真实数据，只看梯度规模）
imgs = torch.rand(4, 3, 640, 640, device=dev)
batch = {"img": imgs,
         "batch_idx": torch.tensor([0, 0, 1, 2], device=dev, dtype=torch.float32),
         "cls": torch.tensor([[0], [1], [2], [3]], device=dev, dtype=torch.float32),
         "bboxes": torch.tensor([[.5, .5, .1, .1], [.3, .3, .2, .2], [.6, .4, .3, .1], [.2, .7, .15, .15]],
                                device=dev)}

for tag, lam in [("只 det", dict(hsic=0., proto=0., aux=0., gate_l1=0.)),
                 ("det+proto", dict(hsic=0., proto=0.5, aux=0., gate_l1=0.)),
                 ("det+aux", dict(hsic=0., proto=0., aux=0.2, gate_l1=0.))]:
    for k, v in lam.items():
        cfg["loss"][k] = v
    extra = ExtraLoss(cfg, nc, dim=128).to(dev)
    m.zero_grad(set_to_none=True)
    preds, aux = m(imgs)
    det = crit(preds, batch)[0].sum()
    ex, items = extra({k: (v.float() if torch.is_tensor(v) else v) for k, v in aux.items()}, batch) \
        if any(v > 0 for v in lam.values()) else (torch.zeros((), device=dev), {})
    total = det + ex * 4
    total.backward()
    gb = sum(p.grad.abs().sum().item() for p in m.det.model[:-1].parameters() if p.grad is not None)
    ga = sum(p.grad.abs().sum().item() for p in m.aux_cls.parameters() if p.grad is not None)
    ge = sum(p.grad.abs().sum().item() for p in m.emb_head.parameters() if p.grad is not None)
    print(f"{tag:12s} det={det.item():.3f} ex={ex.item():.3f} "
          f"|grad| backbone={gb:.1f} aux_cls={ga:.1f} emb_head={ge:.1f} "
          f"items={ {k: round(float(v), 3) for k, v in items.items()} }")
