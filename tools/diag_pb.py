import torch
from models.losses import PrototypeBank
pb = PrototypeBank(6, 128, momentum=0.99, temp=0.07).cuda()
torch.manual_seed(0)
z = torch.randn(4,128,device="cuda")
y = torch.zeros(4,6,device="cuda"); y[range(4),[0,1,2,3]] = 1
with torch.no_grad(): pb.update(z, y)
z2 = z.clone().requires_grad_(True)
l = pb(z2, y)
print("ready", pb.ready.tolist(), "l", float(l), "requires_grad", l.requires_grad)
l.backward(); print("z2.grad", None if z2.grad is None else float(z2.grad.norm()))
