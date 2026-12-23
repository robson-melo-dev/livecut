"""Thumbnails 1280x720 dos longos: apresentador recortado (rembg) com contorno e brilho,
fundo do próprio cenário desfocado + gradiente do tema, tag vermelha e título gigante em 2 linhas.

No edit do longo: "thumbs": [{"at": t_origem, "l1": "LINHA 1", "l2": "LINHA 2", "tag": "TAG", "theme": "red"}]
-> out/thumbnails/<id>-A.jpg, -B.jpg ... (A/B no "Testar e comparar" do YouTube).
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance, ImageOps
from livecut import ctx

W, H = 1280, 720
SESSION = None

THEMES = {
    "red": ((150, 0, 0), (12, 0, 0), (255, 214, 0)),      # topo, base, destaque
    "yellow": ((40, 30, 0), (5, 5, 5), (255, 214, 0)),
    "blue": ((0, 40, 110), (0, 5, 20), (255, 214, 0)),
    "green": ((0, 70, 40), (0, 8, 4), (255, 214, 0)),
    "purple": ((70, 0, 90), (8, 0, 12), (255, 60, 90)),
}


def cutout(t):
    global SESSION
    cache = ctx.P.work / "thumbs" / "cut"
    cache.mkdir(parents=True, exist_ok=True)
    png, raw = cache / f"{t}.png", cache / f"{t}.jpg"
    if not png.exists():
        from rembg import remove, new_session
        ctx.ff("-ss", t, "-i", ctx.P.src, "-frames:v", 1, "-q:v", 2, raw)
        SESSION = SESSION or new_session("u2net_human_seg")
        remove(Image.open(raw).convert("RGB"), session=SESSION, post_process_mask=True).save(png)
    return Image.open(png), Image.open(raw).convert("RGB")


def gradient(top, bottom):
    g = Image.new("RGB", (1, H))
    for y in range(H):
        k = y / (H - 1)
        g.putpixel((0, y), tuple(int(top[i] * (1 - k) + bottom[i] * k) for i in range(3)))
    return g.resize((W, H))


def font(size, name="Anton-Regular.ttf"):
    return ImageFont.truetype(str(ctx.FONTS / name), size)


def fit(text, maxw, start, name="Anton-Regular.ttf"):
    s = start
    while s > 40 and font(s, name).getlength(text) > maxw:
        s -= 4
    return font(s, name)


def make(name, at, l1, l2, tag=None, theme="red"):
    top, bottom, acc = THEMES[theme]
    person, frame = cutout(at)
    # fundo: o próprio estúdio desfocado e tingido + gradiente do tema
    bg = ImageOps.fit(frame, (W, H)).filter(ImageFilter.GaussianBlur(18))
    bg = ImageEnhance.Brightness(bg).enhance(0.45)
    canvas = Image.blend(bg, gradient(top, bottom), 0.62)
    vign = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vign).ellipse((-W * .3, -H * .4, W * 1.3, H * 1.4), fill=255)
    canvas = Image.composite(canvas, Image.new("RGB", (W, H)), vign.filter(ImageFilter.GaussianBlur(120)))

    # pessoa: corta no bbox (cabeça e ombros), ocupa a altura, à direita com contorno branco + brilho
    box = person.getbbox()
    if box is None:
        raise SystemExit(f"no person in frame at {at}s — pick another time (livecut faces)")
    l, t0, r, b = box
    p = person.crop((l, t0, r, min(b, t0 + int((r - l) * 0.85))))
    scale = (H * 0.97) / p.height
    p = p.resize((int(p.width * scale), int(p.height * scale)), Image.LANCZOS)
    p = ImageEnhance.Color(ImageEnhance.Contrast(p).enhance(1.12)).enhance(1.15)
    px, py = W - p.width + 20, H - p.height + 4
    a = p.split()[3]
    stroke = a.filter(ImageFilter.MaxFilter(17))
    glow = a.filter(ImageFilter.MaxFilter(31)).filter(ImageFilter.GaussianBlur(14))
    canvas.paste(Image.new("RGB", p.size, acc), (px, py), glow.point(lambda v: v * 0.55))
    canvas.paste(Image.new("RGB", p.size, "white"), (px, py), stroke)
    canvas.paste(p, (px, py), a)

    d = ImageDraw.Draw(canvas)
    left, maxw = 48, int(W * 0.54)
    if tag:
        tf = font(46, "Montserrat-Black.ttf")
        d.rounded_rectangle((left, 40, left + tf.getlength(tag) + 40, 108), 10, fill=(230, 20, 20))
        d.text((left + 20, 74), tag, font=tf, fill="white", anchor="lm")
    f1, f2 = fit(l1, maxw, 210), fit(l2, maxw, 210)
    y1 = 130
    d.text((left, y1), l1, font=f1, fill="white", stroke_width=10, stroke_fill="black")
    d.text((left, y1 + int(f1.size * 1.02)), l2, font=f2, fill=acc, stroke_width=10, stroke_fill="black")
    od = ctx.P.out / "thumbnails"
    od.mkdir(parents=True, exist_ok=True)
    canvas.save(od / f"{name}.jpg", quality=92)
    print("ok", name)


def run(paths):
    for p in paths:
        edl = ctx.P.load_edit(p)
        for k, t in enumerate(edl.get("thumbs", [])):
            make(f"{edl['id']}-{'ABCDEF'[k]}", t["at"], t["l1"], t["l2"], t.get("tag"), t.get("theme", "red"))
