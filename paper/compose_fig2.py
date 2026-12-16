import os
from PIL import Image
ROOT = os.path.abspath(".")
FIG = os.path.join(ROOT, "paper", "figs"); RUN = os.path.join(ROOT, "runs")
def load(p, h):
    im = Image.open(p).convert("RGB")
    return im.resize((int(im.width*h/im.height), h), Image.LANCZOS)
h = 760; pad = 18
a = load(os.path.join(RUN,"stats_neu","stats_radial_spectrum.png"), h)
b = load(os.path.join(RUN,"stats_neu","stats_spectrum_ratio.png"), h)
c = load(os.path.join(RUN,"stats_neu","stats_spectrum_similarity.png"), h)
d = load(os.path.join(RUN,"stats_neu","stats_class_dist.png"), h)
w1 = max(a.width, c.width); w2 = max(b.width, d.width)
W = w1 + w2 + pad; H = 2*h + pad
canvas = Image.new("RGB", (W, H), "white")
canvas.paste(a, (0,0)); canvas.paste(b, (w1+pad, 0))
canvas.paste(c, (0, h+pad)); canvas.paste(d, (w1+pad, h+pad))
canvas.save(os.path.join(FIG, "fig2_motivation.png"), dpi=(320,320))
print("ok", canvas.size)
