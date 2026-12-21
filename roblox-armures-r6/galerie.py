"""Assemble les apercus de face de toutes les armures en une planche (galerie.png). Necessite Pillow."""
import glob
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
dirs = [d for d in sorted(glob.glob(os.path.join(HERE, "sortie", "*")))
        if os.path.exists(os.path.join(d, "apercu_face.png"))]
W, H, cols = 380, 450, 5
rows = (len(dirs) + cols - 1) // cols
sheet = Image.new("RGB", (W * cols, (H + 40) * rows), "white")
draw = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 24)
except OSError:
    font = ImageFont.load_default()
for i, d in enumerate(dirs):
    im = Image.open(os.path.join(d, "apercu_face.png")).convert("RGB").resize((W, H))
    x, y = (i % cols) * W, (i // cols) * (H + 40)
    sheet.paste(im, (x, y))
    nom = json.load(open(os.path.join(d, "data.json")))["nom"]
    tw = draw.textlength(nom, font=font)
    draw.text((x + (W - tw) / 2, y + H + 6), nom, fill=(40, 40, 40), font=font)
sheet.save(os.path.join(HERE, "galerie.png"))
print("galerie.png :", len(dirs), "armures")
