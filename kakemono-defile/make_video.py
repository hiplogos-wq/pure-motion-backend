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
    ("4552e416-image.jpg", "Gilet Rayé", "Maille noir & blanc · short en jean", 0.42),
    ("5e7e9b8b-image.jpg", "Robe Roses Blanches", "Boléro perlé · roses 3D", 0.42),
    ("d0ba1e85-image.jpg", "Tailleur Denim Clair", "Gilet ceinturé · pantalon large", 0.42),
    ("c0d5d931-image.jpg", "Chemise Aquarelle", "Style décontracté", 0.40),
    ("04ed179b-image.jpg", "Denim Rose Strass", "Veste & pantalon assortis", 0.42),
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


BRAND, BRAND_SUB = "M&N", "FASHION BOUTIQUE"
PHONES = "05 84 44 94 52  ·  07 09 41 66 43"
GOLD_DEEP = (176, 132, 52)


def wordmark(k):
    """Logo typographique doré (en attendant le fichier du logo)."""
    w, h = int(560 * k), int(190 * k)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fm = font(SERIF_B, int(104 * k))
    d.text((w / 2 + 2 * k, 8 * k + 3 * k), BRAND, font=fm, fill=(120, 86, 30, 120), anchor="ma")
    d.text((w / 2, 8 * k), BRAND, font=fm, fill=GOLD_DEEP + (255,), anchor="ma")
    spaced(d, (w / 2, 128 * k), BRAND_SUB, font(SANS_SB, int(28 * k)), GOLD_DEEP + (255,), int(9 * k))
    d.line((w / 2 - 210 * k, 176 * k, w / 2 - 30 * k, 176 * k), fill=GOLD + (255,), width=max(2, int(2 * k)))
    d.line((w / 2 + 30 * k, 176 * k, w / 2 + 210 * k, 176 * k), fill=GOLD + (255,), width=max(2, int(2 * k)))
    d.ellipse((w / 2 - 6 * k, 170 * k, w / 2 + 6 * k, 182 * k), fill=GOLD + (255,))
    return im


def make_logo_layer(logo_path, max_w=560, max_h=180):
    if logo_path:
        lg = Image.open(logo_path).convert("RGBA")
        sc = min(max_w / lg.width, max_h / lg.height)
        return lg.resize((int(lg.width * sc), int(lg.height * sc)), Image.LANCZOS)
    return wordmark(1.0)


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


# ---------------------------------------------------------------------------
# Mode animé : l'enfant détouré bouge (entrée en marchant, balancement, sauts,
# virevolte) sur un décor studio. Nécessite numpy + opencv et les détourages
# produits par segment.py.
MOVES = ["twirl", "sway", "twirl", "hop", "twirl", "hop", "sway", "walk", "bounce", "sway", "twirl"]


def _backdrop():
    import numpy as np
    y = np.linspace(0, 1, IH)[:, None, None]
    top = np.array([241, 247, 251], np.float32)  # BGR
    bot = np.array([205, 221, 232], np.float32)
    bg = top * (1 - y) + bot * y
    bg = np.repeat(bg, W, axis=1)
    # sol plus clair à partir de 74 %
    floor = (y > 0.74).astype(np.float32)
    bg = bg * (1 - floor * 0.04) + floor * 6
    return bg.astype(np.float32)


def _blob(r):
    import numpy as np
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    return np.exp(-(xx ** 2 + yy ** 2) / (2 * (r / 2.2) ** 2)).astype(np.float32)


class AnimLook:
    _bg = None

    def __init__(self, cut_path, move, seed, caption):
        import numpy as np, cv2
        self.np, self.cv2 = np, cv2
        rgba = cv2.imread(cut_path, cv2.IMREAD_UNCHANGED)
        h, w = rgba.shape[:2]
        sc = max(W / w, IH / h)
        lw, lh = int(round(w * sc)), int(round(h * sc))
        lay = cv2.resize(rgba, (lw, lh), interpolation=cv2.INTER_AREA if sc < 1 else cv2.INTER_CUBIC)
        x0 = (lw - W) // 2
        lay = lay[lh - IH:, x0:x0 + W] if lh >= IH else lay[:, x0:x0 + W]
        # prolonger le bas (jambes coupées) pour que les sauts ne laissent pas de vide
        pad = 160
        lay = np.concatenate([lay, np.repeat(lay[-1:], pad, axis=0)], axis=0)
        lay = lay.astype(np.float32)
        lay[:, :, :3] *= lay[:, :, 3:4] / 255.0  # prémultiplié
        self.lay = lay
        a = lay[:IH, :, 3]
        rows = np.where(a.max(axis=1) > 128)[0]
        self.top = rows[0] if len(rows) else 0
        self.move, self.caption = move, caption
        rng = np.random.default_rng(seed)
        self.bokeh = [(rng.uniform(0, W), rng.uniform(0, IH), rng.uniform(40, 110),
                       rng.uniform(0.05, 0.16), rng.uniform(-60, -25), rng.uniform(0, 6.28)) for _ in range(14)]
        if AnimLook._bg is None:
            AnimLook._bg = _backdrop()
            AnimLook._blobs = {r: _blob(r) for r in range(40, 111, 10)}
        self.uu, self.vv = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(IH, dtype=np.float32))

    def _pose(self, t):
        """retourne (échelle x, échelle y, dx, dy, inclinaison haut du corps en px)."""
        m = self.move
        sx = sy = 1.0
        dx = dy = lean = 0.0
        # entrée : avance de 0.86 à 1.0 en 4 pas
        ein = ease_out(t / 1.9)
        s_in = 0.86 + 0.14 * ein
        steps = abs(math.sin(min(t, 1.9) / 1.9 * 4 * math.pi)) * (1 - ein)
        dy -= 26 * steps
        lean += 14 * math.sin(min(t, 1.9) / 1.9 * 4 * math.pi) * (1 - ein * 0.7)
        sx *= s_in * 0.92
        sy *= s_in * 0.92
        # respiration
        sy *= 1 + 0.006 * math.sin(t * 2.4)
        u = (t - 1.9) / 2.8  # phase de pose
        if 0 <= u <= 1:
            env = math.sin(math.pi * u)
            ph = u * 2 * math.pi
            if m == "sway":
                lean += 30 * env * math.sin(ph * 2)
                dx += 10 * env * math.sin(ph * 2)
            elif m == "hop":
                for c in (0.3, 0.7):
                    k = (u - c) / 0.16
                    if -1 < k < 1:
                        hop = 1 - k * k
                        dy -= 55 * hop
                        sy *= 1 + 0.025 * hop
                        sx *= 1 - 0.015 * hop
                    elif -1.35 < k <= -1 or 1 <= k < 1.35:
                        sq = 1 - (abs(k) - 1) / 0.35
                        sy *= 1 - 0.03 * sq
                        sx *= 1 + 0.02 * sq
                lean += 8 * env * math.sin(ph)
            elif m == "twirl":
                sw = math.sin(ph * 1.5)
                sx *= 1 - 0.10 * env * abs(sw)
                lean += 24 * env * sw
                dy -= 10 * env * abs(math.sin(ph * 3))
            elif m == "bounce":
                b = abs(math.sin(ph * 3)) * env
                sy *= 1 - 0.022 * b
                sx *= 1 + 0.01 * b
                lean += 12 * env * math.sin(ph * 1.5)
            elif m == "walk":
                lean += 18 * env * math.sin(ph * 3)
                dy -= 18 * env * abs(math.sin(ph * 3))
                dx += 30 * env * math.sin(ph)
        return sx, sy, dx, dy, lean

    def render(self, t):
        np, cv2 = self.np, self.cv2
        sx, sy, dx, dy, lean = self._pose(t)
        # décor + bokeh qui monte
        bg = AnimLook._bg.copy()
        for (bx, by, r, al, sp, ph) in self.bokeh:
            r = int(round(r / 10) * 10)
            bl = AnimLook._blobs[r]
            cx = int(bx + 20 * math.sin(t * 0.7 + ph))
            cy = int((by + sp * t) % (IH + 2 * r)) - r
            x1, y1 = cx - r, cy - r
            xa, ya = max(x1, 0), max(y1, 0)
            xb, yb = min(x1 + 2 * r + 1, W), min(y1 + 2 * r + 1, IH)
            if xa >= xb or ya >= yb:
                continue
            patch = bl[ya - y1:yb - y1, xa - x1:xb - x1, None] * al * (0.6 + 0.4 * math.sin(t * 1.3 + ph))
            gold = np.array([98, 160, 196], np.float32)  # BGR
            bg[ya:yb, xa:xb] = bg[ya:yb, xa:xb] * (1 - patch) + gold * patch
        # projecteur doux derrière l'enfant
        # transformation inverse : sortie (u,v) -> source
        px, py = W / 2, IH  # pivot aux pieds
        xs = (self.uu - px - dx) / sx + px
        ys = (self.vv - py - dy) / sy + py
        hgt = max(IH - self.top, 1)
        wgt = np.clip((IH - ys) / hgt, 0, 1.2) ** 1.5
        xs = xs - lean * wgt
        lay = cv2.remap(self.lay, xs.astype(np.float32), ys.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        a = lay[:, :, 3:4] / 255.0
        # ombre portée douce
        sh = cv2.resize(lay[:, :, 3], (W // 8, IH // 8), interpolation=cv2.INTER_AREA)
        sh = cv2.GaussianBlur(sh, (0, 0), 3)
        sh = cv2.resize(sh, (W, IH), interpolation=cv2.INTER_LINEAR) / 255.0
        sh = np.pad(sh, ((10, 0), (18, 0)))[:IH, :W][:, :, None] * 0.22
        bg = bg * (1 - sh) + np.array([70, 80, 95], np.float32) * sh
        out = bg * (1 - a) + lay[:, :, :3]
        out = np.clip(out, 0, 255).astype(np.uint8)[:, :, ::-1]
        return Image.fromarray(np.ascontiguousarray(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", default="defile.mp4")
    ap.add_argument("--logo")
    ap.add_argument("--cutouts", help="dossier des détourages (segment.py) : active l'animation des enfants")
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--preview", type=float, nargs="*", help="exporter des images fixes à ces instants (s)")
    args = ap.parse_args()

    n = len(LOOKS)
    if args.cutouts:
        looks = [AnimLook(os.path.join(args.cutouts, os.path.splitext(f)[0] + "_cut.png"), MOVES[i], i,
                          make_caption(i + 1, n, t, s)) for i, (f, t, s, fy) in enumerate(LOOKS)]
    else:
        looks = [Look(os.path.join(args.images, f), fy, make_caption(i + 1, n, t, s))
                 for i, (f, t, s, fy) in enumerate(LOOKS)]
    logo = make_logo_layer(args.logo)
    top_g = gradient(160, 60, 0)
    bot_g = gradient(820, 0, 225, (38, 28, 22) if args.cutouts else (0, 0, 0))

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
            lgc = wordmark(1.6)
        lgc = with_alpha(lgc, e)
        im.alpha_composite(lgc, (int((W - lgc.width) / 2), int(450 - 40 * (1 - e))))
        e2 = ease_out((t - 0.4) / 1.2)
        y = 900 + 40 * (1 - e2)
        a = int(255 * e2)
        if kind == "intro":
            spaced(d, (W / 2, y), "NOUVELLE COLLECTION", font(SANS, 34), GOLD + (a,), 12)
            d.text((W / 2, y + 70), "Le Défilé", font=font(SERIF_I, 150), fill=INK + (a,), anchor="ma")
            spaced(d, (W / 2, y + 270), "MODE ENFANT", font(SANS_L, 30), INK + (int(a * .8),), 8)
        else:
            d.text((W / 2, y), "Entrez découvrir", font=font(SERIF_I, 110), fill=INK + (a,), anchor="ma")
            d.text((W / 2, y + 130), "toute la collection", font=font(SERIF_I, 110), fill=INK + (a,), anchor="ma")
            spaced(d, (W / 2, y + 320), "BIENVENUE EN BOUTIQUE", font(SANS, 34), GOLD + (a,), 12)
            d.text((W / 2, y + 420), PHONES, font=font(SANS_SB, 44), fill=INK + (a,), anchor="ma")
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
    global _FRAME
    _FRAME = frame_at
    import multiprocessing as mp
    with mp.get_context("fork").Pool(args.jobs) as pool:
        for f, buf in enumerate(pool.imap(_render_bytes, range(nframes), chunksize=6)):
            ff.stdin.write(buf)
            if f % 150 == 0:
                print(f"{f}/{nframes}", flush=True)
    ff.stdin.close()
    ff.wait()


_FRAME = None


def _render_bytes(i):
    return _FRAME(i / FPS).tobytes()


if __name__ == "__main__":
    main()
