"""Genera partituras de ejemplo (PNG) para la demostración del MVP 3.

Uso:  .venv\\Scripts\\python demo\\make_demo_scores.py
Crea demo/partituras/*.png con melodías simples en clave de sol, 4/4.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "partituras"
CLEF = ROOT.parent / "frontend" / "public" / "images" / "treble-clef.png"

GAP = 22  # distancia entre líneas del pentagrama
# Paso diatónico relativo a la línea inferior (E4) en clave de sol.
STEP = {"C": -2, "D": -1, "E": 0, "F": 1, "G": 2, "A": 3, "B": 4,
        "c": 5, "d": 6, "e": 7, "f": 8, "g": 9}


def font(size, bold=True):
    for name in ("arialbd.ttf" if bold else "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_staff(img, draw, top, left, right, measures, time_sig=("4", "4")):
    for i in range(5):
        y = top + i * GAP
        draw.line([(left, y), (right, y)], fill="black", width=2)
    bottom = top + 4 * GAP

    if CLEF.exists():
        clef = Image.open(CLEF).convert("RGBA")
        h = int(GAP * 6.5)
        clef = clef.resize((int(clef.width * h / clef.height), h))
        img.paste(clef, (left + 6, top - int(GAP * 1.3)), clef)
        x = left + 6 + clef.width + 14
    else:
        x = left + 80

    f = font(int(GAP * 2.1))
    draw.text((x, top - 4), time_sig[0], font=f, fill="black")
    draw.text((x, top + 2 * GAP - 4), time_sig[1], font=f, fill="black")
    x += 60

    width = (right - x) / len(measures)
    for m, notes in enumerate(measures):
        mx = x + m * width
        slot = width / (len(notes) + 0.6)
        for n, (pitch, dur) in enumerate(notes):
            nx = mx + slot * (n + 0.7)
            ny = bottom - STEP[pitch] * GAP / 2
            # líneas adicionales
            if STEP[pitch] <= -2:
                draw.line([(nx - 18, bottom + GAP), (nx + 18, bottom + GAP)], fill="black", width=2)
            if STEP[pitch] >= 10:
                draw.line([(nx - 18, top - GAP), (nx + 18, top - GAP)], fill="black", width=2)
            box = [nx - 13, ny - 9, nx + 13, ny + 9]
            if dur == "half":
                draw.ellipse(box, outline="black", width=3)
            else:
                draw.ellipse(box, fill="black")
            if STEP[pitch] < 4:  # plica arriba
                draw.line([(nx + 12, ny), (nx + 12, ny - 3.3 * GAP)], fill="black", width=3)
            else:  # plica abajo
                draw.line([(nx - 12, ny), (nx - 12, ny + 3.3 * GAP)], fill="black", width=3)
        bx = mx + width
        draw.line([(bx, top), (bx, bottom)], fill="black", width=2)
    draw.line([(right - 6, top), (right - 6, bottom)], fill="black", width=5)


def score(name, title, staves, photo=False):
    W, H = 1600, 220 + 230 * len(staves)
    img = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(img)
    draw.text((W // 2, 50), title, font=font(46), fill="black", anchor="mm")
    draw.text((W - 80, 110), "Notara · demo", font=font(22, bold=False), fill="black", anchor="rm")
    for i, measures in enumerate(staves):
        draw_staff(img, draw, 190 + i * 230, 70, W - 70, measures)
    if photo:  # simula una foto: leve rotación, desenfoque y fondo gris
        img = img.rotate(2.5, expand=True, fillcolor=(205, 200, 190))
        img = img.filter(ImageFilter.GaussianBlur(1.2))
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / name)
    return OUT / name


q = lambda p: (p, "quarter")
h = lambda p: (p, "half")

ESTRELLITA = [
    [[q("C"), q("C"), q("G"), q("G")], [q("A"), q("A"), h("G")],
     [q("F"), q("F"), q("E"), q("E")], [q("D"), q("D"), h("C")]],
    [[q("G"), q("G"), q("F"), q("F")], [q("E"), q("E"), h("D")],
     [q("G"), q("G"), q("F"), q("F")], [q("E"), q("E"), h("D")]],
]
ODA = [
    [[q("E"), q("E"), q("F"), q("G")], [q("G"), q("F"), q("E"), q("D")],
     [q("C"), q("C"), q("D"), q("E")], [q("E"), q("D"), h("D")]],
]
ESCALA = [
    [[q("C"), q("D"), q("E"), q("F")], [q("G"), q("A"), q("B"), q("c")],
     [q("c"), q("B"), q("A"), q("G")], [q("F"), q("E"), q("D"), q("C")]],
]

if __name__ == "__main__":
    for path in (
        score("01_estrellita.png", "Estrellita", ESTRELLITA),
        score("02_oda_a_la_alegria.png", "Oda a la alegria", ODA),
        score("03_escala_do_mayor.png", "Escala de Do mayor", ESCALA),
        score("04_estrellita_foto_torcida.png", "Estrellita", ESTRELLITA, photo=True),
    ):
        print(path)
