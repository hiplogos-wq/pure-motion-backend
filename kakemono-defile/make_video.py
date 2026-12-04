#!/usr/bin/env python3
"""Vidéo défilé enfants pour kakémono numérique (1080x1920, 30 fps).

Usage : python3 make_video.py --images DIR --out defile.mp4 [--logo logo.png]
Sans --logo, un emplacement « VOTRE LOGO » est affiché.
"""
import argparse, math, subprocess, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

W, H, FPS = 1080, 1920, 30
HEADER = 240
IH = H - HEADER  # zone image sous le bandeau logo
LOOK_DUR, TRANS, INTRO, OUTRO = 6.2, 0.9, 3.6, 4.4
CREAM = (247, 241, 232)
GOLD = (196, 160, 98)
INK = (34, 28, 24)

SANS = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
SANS_L = "/usr/share/fonts/opentype/inter/Inter-Light.otf"
SANS_SB = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
SERIF_I = "/usr/share/fonts/truetype/crosextra/Caladea-Italic.ttf"
SERIF_B = "/usr/share/fonts/truetype/crosextra/Caladea-Bold.ttf"

# (fichier, titre, sous-titre, point focal y du zoom)
LOOKS = [
    ("1da0d8ba-image.jpg", "Robe Pétale Ivoire", "Fleur sculptée · jupon tulle", 0.45),
    ("0f4f0350-image.jpg", "Chemise Aquarelle", "Bermuda cargo marine", 0.40),
    ("0deee853-image.jpg", "Robe Rose Bonbon", "Volants organza · rose drapée", 0.45),
    ("3a001540-image.jpg", "Ensemble Cargo Azur", "T-shirt poche · short cargo", 0.42),
    ("c49fae25-image.jpg", "Robe Rouge Plissée", "Boutons dorés · ourlet plissé", 0.42),
    ("04ed179b-image.jpg", "Gilet Rayé", "Maille noir & blanc · short en jean", 0.42),
    ("5e7e9b8b-image.jpg", "Robe Roses Blanches", "Boléro perlé · roses 3D", 0.42),
    ("d0ba1e85-image.jpg", "Tailleur Denim Clair", "Gilet ceinturé · pantalon large", 0.42),
    ("c0d5d931-image.jpg", "Chemise Aquarelle", "Style décontracté", 0.40),
    ("4552e416-image.jpg", "Denim Rose Strass", "Veste & pantalon assortis", 0.42),
    ("4146898a-image.jpg", "Robe Crème Bijou", "Col tailleur · ceinture strass", 0.42),
]


def ease(t):  # easeInOutCubic
    t = max(0.0, min(1.0, t))
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def font(p, s):
    return ImageFont.truetype(p, s)


def spaced(draw, xy, text, f, fill, spacing, anchor_center=True):
    widths = [draw.textlength(c, font=f) for c in text]
    total = sum(widths) + spacing * (len(text) - 1)
    x, y = xy
    if anchor_center:
        x -= total / 2
    for c, w in zip(text, widths):
        draw.text((x, y), c, font=f, fill=fill)
        x += w + spacing
    return total


def with_alpha(img, a):
    if a >= 0.999:
        return img
    r, g, b, al = img.split()
    al = al.point(lambda v: int(v * a))
    return Image.merge("RGBA", (r, g, b, al))


def make_logo_layer(logo_path, max_w=560, max_h=180):
    if logo_path:
        lg = Image.open(logo_path).convert("RGBA")
        sc = min(max_w / lg.width, max_h / lg.height)
        return lg.resize((int(lg.width * sc), int(lg.height * sc)), Image.LANCZOS)
    im = Image.new("RGBA", (440, 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, 437, 127), radius=22, outline=INK + (200,), width=3)
    spaced(d, (220, 44), "VOTRE LOGO", font(SANS_SB, 34), INK + (230,), 8)
    return im


def gradient(h, top_alpha, bottom_alpha, color=(0, 0, 0)):
    g = Image.new("RGBA", (W, h))
    px = []
    for y in range(h):
        t = y / (h - 1)
        a = int(top_alpha + (bottom_alpha - top_alpha) * (t ** 1.6 if bottom_alpha > top_alpha else 1 - (1 - t) ** 1.6))
        px.append(a)
    col = Image.new("L", (1, h))
    col.putdata(px)
    g.paste(color + (0,), (0, 0, W, h))
    g.putalpha(col.resize((W, h)))
    return g


def make_caption(i, n, title, sub):
    im = Image.new("RGBA", (W, 330), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    spaced(d, (W / 2, 10), f"LOOK {i:02d}  /  {n:02d}", font(SANS_SB, 32), (226, 196, 140, 255), 8)
    d.line((W / 2 - 60, 66, W / 2 + 60, 66), fill=(255, 255, 255, 180), width=2)
    ft = font(SERIF_I, 92)
    d.text((W / 2, 90), title, font=ft, fill=(255, 255, 255, 255), anchor="ma")
    spaced(d, (W / 2, 205), sub.upper(), font(SANS, 29), (255, 255, 255, 235), 4)
    return im


class Look:
    def __init__(self, path, focal_y, caption):
        src = Image.open(path).convert("RGB")
        # légère correction : un peu de contraste / netteté
        src = ImageEnhance.Contrast(src).enhance(1.04)
        self.src = src
        self.focal_y = focal_y
        self.caption = caption
        self.base = max(W / src.width, IH / src.height)

    def render(self, t):
        """t : temps (s) depuis l'entrée du look."""
        p = ease(t / LOOK_DUR)
        z = self.base * (1.0 + 0.10 * p)  # avancée façon podium
        sw, sh = self.src.width, self.src.height
        cx = sw / 2 + math.sin(t * 0.6) * 6
        # centre vertical : du plein pied vers la tenue
        cy_full = sh / 2
        cy_focus = sh * self.focal_y + sh * 0.08
        cy = cy_full + (cy_focus - cy_full) * p * 0.5
        # contraindre pour ne jamais sortir de l'image
        half_w, half_h = W / (2 * z), IH / (2 * z)
        cx = min(max(cx, half_w), sw - half_w)
        cy = min(max(cy, half_h), sh - half_h)
        a = 1 / z
        return self.src.transform(
            (W, IH), Image.AFFINE,
            (a, 0, cx - half_w, 0, a, cy - half_h),
            resample=Image.BICUBIC,
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", default="defile.mp4")
    ap.add_argument("--logo")
    ap.add_argument("--preview", type=float, nargs="*", help="exporter des images fixes à ces instants (s)")
    args = ap.parse_args()

    n = len(LOOKS)
    looks = [Look(os.path.join(args.images, f), fy, make_caption(i + 1, n, t, s))
             for i, (f, t, s, fy) in enumerate(LOOKS)]
    logo = make_logo_layer(args.logo)
    top_g = gradient(160, 60, 0)
    bot_g = gradient(820, 0, 225)

    # horaires : intro, puis looks avec chevauchement TRANS, puis outro
    starts = []
    t0 = INTRO - TRANS
    for _ in looks:
        starts.append(t0)
        t0 += LOOK_DUR - TRANS
    outro_start = t0
    total = outro_start + OUTRO
    nframes = int(round(total * FPS))

    # cartons intro / outro
    def card(kind, t):
        im = Image.new("RGBA", (W, H), CREAM + (255,))
        d = ImageDraw.Draw(im)
        e = ease_out(t / 1.2)
        lgc = make_logo_layer(args.logo, 640, 260) if args.logo else None
        if lgc is None:
            lgc = Image.new("RGBA", (560, 170), (0, 0, 0, 0))
            dd = ImageDraw.Draw(lgc)
            dd.rounded_rectangle((2, 2, 557, 167), radius=26, outline=INK + (200,), width=3)
            spaced(dd, (280, 60), "VOTRE LOGO", font(SANS_SB, 42), INK + (230,), 10)
        lgc = with_alpha(lgc, e)
        im.alpha_composite(lgc, (int((W - lgc.width) / 2), int(560 - 40 * (1 - e))))
        e2 = ease_out((t - 0.4) / 1.2)
        y = 900 + 40 * (1 - e2)
        a = int(255 * e2)
        if kind == "intro":
            spaced(d, (W / 2, y), "NOUVELLE COLLECTION", font(SANS, 34), GOLD + (a,), 12)
            d.text((W / 2, y + 70), "Le Défilé", font=font(SERIF_I, 150), fill=INK + (a,), anchor="ma")
            spaced(d, (W / 2, y + 270), "MODE ENFANT · 2 À 10 ANS", font(SANS_L, 30), INK + (int(a * .8),), 8)
        else:
            d.text((W / 2, y), "Entrez découvrir", font=font(SERIF_I, 110), fill=INK + (a,), anchor="ma")
            d.text((W / 2, y + 130), "toute la collection", font=font(SERIF_I, 110), fill=INK + (a,), anchor="ma")
            spaced(d, (W / 2, y + 320), "BIENVENUE EN BOUTIQUE", font(SANS, 34), GOLD + (a,), 12)
        lw = int(260 * ease_out((t - 0.7) / 1.0))
        if lw > 0:
            d.line((W / 2 - lw / 2, 1460, W / 2 + lw / 2, 1460), fill=GOLD + (255,), width=3)
        return im.convert("RGB")

    def look_frame(k, t):
        lk = looks[k]
        fr = Image.new("RGBA", (W, H), CREAM + (255,))
        fr.paste(lk.render(t), (0, HEADER))
        fr.alpha_composite(top_g, (0, HEADER))
        fr.alpha_composite(bot_g, (0, H - bot_g.height))
        fr.alpha_composite(logo, ((W - logo.width) // 2, (HEADER - logo.height) // 2))
        ImageDraw.Draw(fr).line((0, HEADER - 2, W, HEADER - 2), fill=GOLD + (255,), width=3)
        # légende : entre après la transition, sort avant la suivante
        ca = ease_out((t - TRANS - 0.1) / 0.7) * (1 - ease((t - (LOOK_DUR - TRANS - 0.5)) / 0.5))
        if ca > 0.01:
            cap = with_alpha(lk.caption, ca)
            fr.alpha_composite(cap, (0, int(H - 400 + 40 * (1 - ca))))
        # barre de progression
        d = ImageDraw.Draw(fr)
        dots_w = (n - 1) * 34
        for j in range(n):
            x = W / 2 - dots_w / 2 + j * 34
            r = 6 if j == k else 4
            col = GOLD + (255,) if j == k else (255, 255, 255, 140)
            d.ellipse((x - r, H - 70 - r, x + r, H - 70 + r), fill=col)
        return fr.convert("RGB")

    def slide(a_img, b_img, p):
        """b entre par la droite, a recule avec parallaxe."""
        e = ease(p)
        out = Image.new("RGB", (W, H))
        ax = int(-W * 0.35 * e)
        a_dark = ImageEnhance.Brightness(a_img).enhance(1 - 0.45 * e)
        out.paste(a_dark, (ax, 0))
        bx = int(W * (1 - e))
        out.paste(b_img, (bx, 0))
        # liseré doré sur le bord
        if 0 < e < 1:
            ImageDraw.Draw(out).rectangle((bx - 6, 0, bx, H), fill=GOLD)
        return out

    def frame_at(tt):
        if tt < starts[0]:
            return card("intro", tt)
        if tt < INTRO:  # intro -> look 1
            return slide(card("intro", tt), look_frame(0, tt - starts[0]), (tt - starts[0]) / TRANS)
        for k in range(n):
            lt = tt - starts[k]
            nxt_start = starts[k + 1] if k + 1 < n else outro_start
            if tt < nxt_start:
                return look_frame(k, lt)
            if tt < nxt_start + TRANS:
                p = (tt - nxt_start) / TRANS
                b = look_frame(k + 1, tt - nxt_start) if k + 1 < n else card("outro", tt - outro_start)
                if k + 1 < n and tt >= starts[k + 1] + TRANS:
                    continue
                return slide(look_frame(k, lt), b, p)
        return card("outro", tt - outro_start)

    if args.preview:
        for s in args.preview:
            frame_at(s).save(f"{os.path.splitext(args.out)[0]}_t{s:05.1f}.jpg", quality=88)
        return

    print(f"durée {total:.1f}s, {nframes} images")
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
        "-profile:v", "high", "-level", "4.2", "-movflags", "+faststart", args.out,
    ], stdin=subprocess.PIPE)
    for f in range(nframes):
        ff.stdin.write(frame_at(f / FPS).tobytes())
        if f % 150 == 0:
            print(f"{f}/{nframes}", flush=True)
    ff.stdin.close()
    ff.wait()


if __name__ == "__main__":
    main()
