"""递归遍历 checkpoint 所有张量，检查 NaN/Inf，并打印训练收尾状态。"""
import sys
import torch


def walk(obj, prefix="", hits=None):
    if hits is None:
        hits = []
    if isinstance(obj, torch.Tensor):
        hits.append((prefix, obj))
        return hits
    if isinstance(obj, dict):
        for k, v in obj.items():
            walk(v, f"{prefix}.{k}", hits)
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            walk(v, f"{prefix}[{i}]", hits)
    return hits


for path in sys.argv[1:]:
    print(f"===== {path} =====")
    ckpt = torch.load(path, map_location="cpu", weights_only=False)
    print("epoch:", ckpt.get("epoch"), " best_fitness:", ckpt.get("best_fitness"))
    tr = ckpt.get("train_results")
    if tr is not None:
        print("train_results type:", type(tr).__name__)
        try:
            print("train_results tail:", list(tr)[-3:] if hasattr(tr, "__getitem__") else tr)
        except Exception as e:
            print("train_results:", tr, e)
    scaler = ckpt.get("scaler")
    if scaler is not None:
        print("scaler state:", getattr(scaler, "state_dict", lambda: {})())

    hits = walk(ckpt)
    nan = inf = 0
    bad = []
    for k, v in hits:
        if not torch.is_tensor(v):
            continue
        n_nan = torch.isnan(v).sum().item()
        n_inf = torch.isinf(v).sum().item()
        if n_nan:
            nan += n_nan; bad.append((k, "nan", n_nan))
        if n_inf:
            inf += n_inf; bad.append((k, "inf", n_inf))
    print(f"tensors={len(hits)}  nan_elements={nan}  inf_elements={inf}")
    for k, kind, n in bad[:10]:
        print(f"  {kind:3s} {n:8d}  {k}")
    print("RESULT:", "CORRUPT" if (nan or inf) else "OK")
