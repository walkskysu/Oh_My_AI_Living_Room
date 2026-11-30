"""Round chat avatar from the source art: python make_avatar.py -> public/characters/nova/avatar.png"""
from PIL import Image, ImageDraw
src = Image.open('src/omalr_nova_alpha.png')
cx, cy, r = 600, 390, 250                       # face centre and crop radius in source px
crop = src.crop((cx - r, cy - r, cx + r, cy + r)).resize((256, 256), Image.LANCZOS)
bg = Image.new('RGBA', (256, 256), (241, 233, 251, 255)); bg.alpha_composite(crop)
m = Image.new('L', (1024, 1024), 0); ImageDraw.Draw(m).ellipse((0, 0, 1023, 1023), fill=255)
out = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); out.paste(bg, (0, 0), m.resize((256, 256), Image.LANCZOS))
out.save('../../public/characters/nova/avatar.png', optimize=True)
