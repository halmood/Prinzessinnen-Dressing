"""Erzeugt kachelbare Stoffmuster: Damast/Brokat, Spitzenborte, Goldstickerei, Samt-Struktur.
Aufruf: python3 make_textures.py <zielordner>"""
import sys, os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
N = 512

def motif(draw, cx, cy, s, fill, w=0):
    """Damast-Lilie: mittlere Knospe, zwei gespiegelte S-Ranken, Blätter. Spiegelsymmetrisch."""
    lw = max(2, int(s * .075))
    def pt(x, y): return (cx + x * s, cy + y * s)
    for side in (-1, 1):
        # Ranken als Kreisbögen (mathematische Winkel, y nach oben), gespiegelt
        def arc(ax, ay, r, a0, a1):
            pts = [pt(side * (ax + r * math.cos(math.radians(t))), -(ay + r * math.sin(math.radians(t))))
                   for t in np.linspace(a0, a1, 40)]
            draw.line(pts, fill=fill, width=lw, joint="curve")
        arc(.36, .22, .26, 150, 470)      # große Ranke oben
        arc(.42, .18, .11, 90, 330)       # Einrollung
        arc(.3, -.32, .2, 170, -110)      # untere Ranke
        arc(.36, -.36, .08, 200, 470)
        # Blatt
        leaf = [pt(side * (.05 + .4 * t), .45 - .25 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 20)]
        leaf += [pt(side * (.05 + .4 * t), .45 - .05 * math.sin(math.pi * t)) for t in np.linspace(1, 0, 20)]
        draw.polygon(leaf, fill=fill)
        draw.ellipse([*pt(side * .7 - .07, -.62), *pt(side * .7 + .07, -.48)] if side > 0 else [*pt(side * .7 - .07, -.62), *pt(side * .7 + .07, -.48)], fill=fill)
    bud = [pt(.2 * math.sin(math.pi * t) * (1 - t * .4), -.8 + 1.3 * t) for t in np.linspace(0, 1, 24)]
    bud += [pt(-.2 * math.sin(math.pi * t) * (1 - t * .4), -.8 + 1.3 * t) for t in np.linspace(1, 0, 24)]
    draw.polygon(bud, fill=fill)
    draw.ellipse([*pt(-.1, .55), *pt(.1, .75)], fill=fill)

# Damast: helles Motiv auf etwas dunklerem Grund (wird im Browser mit der Kleiderfarbe multipliziert)
img = Image.new("L", (N, N), 205)
d = ImageDraw.Draw(img)
for (cx, cy) in [(N * .25, N * .25), (N * .75, N * .75), (N * .25 + N, N * .25), (N * .75 - N, N * .75), (N * .25, N * .25 + N), (N * .75, N * .75 - N)]:
    motif(d, cx, cy, N * .2, 255)
for (cx, cy) in [(N * .75, N * .25), (N * .25, N * .75)]:
    d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=245)
img = img.filter(ImageFilter.GaussianBlur(1.2))
img.convert("RGB").save(os.path.join(out, "damask.jpg"), quality=88)

# Spitze: Bogenkante mit Lochmuster, Alpha = Faden
W, H = 256, 128
a = Image.new("L", (W, H), 0); d = ImageDraw.Draw(a)
for i in range(2):
    cx = W * (i + .5) / 2
    d.pieslice([cx - W / 4, H * .25, cx + W / 4, H * 1.25], 180, 360, fill=255)
d.rectangle([0, H * .72, W, H], fill=255)
holes = Image.new("L", (W, H), 0); dh = ImageDraw.Draw(holes)
for i in range(2):
    cx = W * (i + .5) / 2
    for k, (dx, dy, r) in enumerate([(0, .55, 14), (-34, .7, 9), (34, .7, 9), (-18, .42, 6), (18, .42, 6), (0, .86, 6)]):
        dh.ellipse([cx + dx - r, H * dy - r, cx + dx + r, H * dy + r], fill=255)
    dh.ellipse([cx - W / 4 + 8, H * .25 + 8, cx + W / 4 - 8, H * 1.25 - 8], outline=255, width=3)
for x in range(0, W, 8):
    dh.ellipse([x + 2, H * .9 - 2, x + 6, H * .9 + 2], fill=255)
alpha = np.array(a, dtype=np.int16) - np.array(holes, dtype=np.int16)
alpha = Image.fromarray(np.clip(alpha, 0, 255).astype(np.uint8))
lace = Image.merge("RGBA", (Image.new("L", (W, H), 255),) * 3 + (alpha,))
lace.save(os.path.join(out, "lace.png"))

# Goldstickerei: senkrechtes Rankenband in der Mitte des Mieders, Alpha = Stickerei
W, H = 256, 256
a = Image.new("L", (W, H), 0); d = ImageDraw.Draw(a)
for cy in range(30, H, 70):
    motif(d, W / 2, cy, 46, 255)
d.line([(W / 2, 0), (W / 2, H)], fill=255, width=3)
for side in (-1, 1):
    x = W / 2 + side * 96
    for y in range(0, H, 14):
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=255)
a = a.filter(ImageFilter.GaussianBlur(.6))
emb = Image.merge("RGBA", (Image.new("L", (W, H), 255),) * 3 + (a,))
emb.save(os.path.join(out, "embroidery.png"))
print(sorted(os.listdir(out)))
