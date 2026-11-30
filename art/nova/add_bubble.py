"""Nova's idle pose: cut the bubble-gum bubble out of the edited pose and add it to the PSD as its own top layer.

See-through tears a translucent bubble into pieces, so the layers come from a bubble-free version of the
same image (src/omalr_nova_idle_nobubble.png, Qwen edit of omalr_nova_idle.png, aligned with align.py) and
the bubble is cut from src/omalr_nova_idle.png with a circle fitted to it (CX, CY, R). Mapped onto the 1024 See-through canvas the way build_psd.py maps the original (fit + centre).

usage: add_bubble.py <psd>   (writes the PSD and layers/bubble.png next to it)
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer

CX, CY, R = 731, 471, 73          # bubble centre / radius in source px (src/omalr_nova_idle.png)
here = os.path.dirname(os.path.abspath(__file__))
withb = Image.open(f'{here}/src/omalr_nova_idle.png').convert('RGB')
k = 4                                          # supersampled, feathered circle
m = Image.new('L', (withb.width * k, withb.height * k))
ImageDraw.Draw(m).ellipse(((CX - R) * k, (CY - R) * k, (CX + R + 1) * k, (CY + R + 1) * k), fill=255)
m = m.resize(withb.size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))
bub = withb.convert('RGBA'); bub.putalpha(m)

psd_path = sys.argv[1]
psd = PSDImage.open(psd_path)
W, H = psd.width, psd.height
s = min(W / bub.width, H / bub.height)
w, h = round(bub.width * s), round(bub.height * s)
canvas = Image.new('RGBA', (W, H))
canvas.paste(bub.resize((w, h), Image.LANCZOS), ((W - w) // 2, (H - h) // 2))
box = canvas.getbbox()
print('bubble canvas bbox', box)

out = PSDImage.new('RGBA', (W, H))
for l in psd:
    if l.name == 'bubble':
        continue
    im = l.topil()
    if im is not None and im.getbbox():
        out.append(PixelLayer.frompil(im.convert('RGBA'), out, l.name, top=l.top, left=l.left))
crop = canvas.crop(box)
out.append(PixelLayer.frompil(crop, out, 'bubble', top=box[1], left=box[0]))
out.save(psd_path)
canvas.save(os.path.join(os.path.dirname(psd_path), 'layers', 'bubble.png'))
