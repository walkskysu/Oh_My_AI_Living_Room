"""Align an edited pose onto the original frame by matching the part that never moves (legs / stool).

usage: align_pose.py <reference white png> <edited png> <out png> [still-part top as a fraction of height, default 0.62]
Searches the scale + offset that maximise the mask IoU of everything below that line (white background);
the output has the reference's size, so every pose shares one frame. Generic version of <char>/align.py.
"""
import sys
import numpy as np
from PIL import Image

ref = Image.open(sys.argv[1]).convert('RGB')
src = Image.open(sys.argv[2]).convert('RGB')
out = sys.argv[3]
FRAC = float(sys.argv[4]) if len(sys.argv) > 4 else 0.62
W, H = ref.size
LEG_Y = int(H * FRAC)


def mask(im):
    a = np.asarray(im.convert('RGB')).astype(np.int32)
    return (765 - a.sum(-1)) > 60


k = 4
ss = src.resize((src.width // k, src.height // k))
r = mask(ref.resize((W // k, H // k)))[LEG_Y // k:]


def score(s, dx, dy):
    w, h = round(ss.width * s), round(ss.height * s)
    c = Image.new('RGB', (W // k, H // k), 'white'); c.paste(ss.resize((w, h)), (dx // k, dy // k))
    m = mask(c)[LEG_Y // k:]
    return (m & r).sum() / max(1, (m | r).sum())


s_fit = min(W / src.width, H / src.height)
best = (0, s_fit, 0, 0)
for s in np.arange(s_fit * 0.86, s_fit * 1.16, 0.02):
    for dx in range(-240, 241, 16):
        for dy in range(-300, 301, 16):
            v = score(s, dx, dy)
            if v > best[0]: best = (v, s, dx, dy)
_, s0, x0, y0 = best
for s in np.arange(s0 - 0.02, s0 + 0.021, 0.005):
    for dx in range(x0 - 16, x0 + 17, 4):
        for dy in range(y0 - 16, y0 + 17, 4):
            v = score(s, dx, dy)
            if v > best[0]: best = (v, s, dx, dy)
print(sys.argv[2], 'iou %.3f scale %.3f dx %d dy %d' % best)
_, s, dx, dy = best
c = Image.new('RGB', (W, H), 'white')
c.paste(src.resize((round(src.width * s), round(src.height * s)), Image.LANCZOS), (dx, dy))
c.save(out)
