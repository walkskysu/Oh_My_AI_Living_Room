"""Nova's source art: images/Nova.png already has a transparent background.

python make_alpha.py  ->  src/omalr_nova_alpha.png (transparent) and src/omalr_nova_white.png
(white background), cropped to the figure with 40px sides and PAD px of headroom on top: the
bored pose stretches her arms above her head and every pose must share one frame (edited poses
are matched to it with align.py, by the crossed legs).
"""
import numpy as np
from PIL import Image

PAD = 150
src = Image.open('../../images/Nova.png').convert('RGBA')
a = np.asarray(src)[..., 3]
ys, xs = np.where(a > 20)
x0, x1 = xs.min() - 40, xs.max() + 41
box = src.crop((x0, 0, x1, src.height))
rgba = Image.new('RGBA', (box.width, box.height + PAD), (255, 255, 255, 0))
rgba.paste(box, (0, PAD))
rgba.save('src/omalr_nova_alpha.png')
white = Image.new('RGB', rgba.size, 'white'); white.paste(rgba, mask=rgba.split()[3])
white.save('src/omalr_nova_white.png')
print('saved', rgba.size)
