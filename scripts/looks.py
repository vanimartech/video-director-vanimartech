"""Scenes drawn in code. No stock footage, no downloaded pictures.

Every scene is a few layers at different depths plus things that move on top.
Coordinates start at the middle of the frame. One unit is 1/1080 of the short side.
"""
from __future__ import annotations

import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

OVER = 1.24  # layers are larger than the frame so the camera can move
SS = 2       # drawn at double size, then reduced, for clean edges

LOOKS = {
    "rain-night": {"zh": "雨夜招牌", "ink": "#FFFFFF", "accent": "#FFB000", "dark": True,
                   "prompt": "rainy street at night lit only by shop signs, amber and coral reflections on wet ground, one person with an umbrella"},
    "fog-city": {"zh": "霧城一件紅外套", "ink": "#14202A", "accent": "#D7332B", "dark": False,
                 "prompt": "grey city in morning fog, flat light, everything desaturated except one red coat"},
    "paper-pop": {"zh": "剪紙動畫", "ink": "#1A1A1A", "accent": "#FFFFFF", "dark": False,
                  "prompt": "paper cut-out stop motion, flat colours, thick white paper edges, halftone dots, jerky ten frames a second"},
    "window-light": {"zh": "一扇窗的光", "ink": "#F6E9D2", "accent": "#F2B872", "dark": True,
                     "prompt": "dark room, a single window as the only light, dust in the beam, one person standing at the edge of the light"},
    "blueprint": {"zh": "藍圖線稿", "ink": "#EAF3FF", "accent": "#FFD34D", "dark": True,
                  "prompt": "technical line drawing on blue paper, white lines being drawn one after another, measured and calm"},
    "big-type": {"zh": "滿版大字", "ink": "#FFFFFF", "accent": "#FFD34D", "dark": True,
                 "prompt": "bold typography only, one flat colour, large outlined letters drifting behind the headline"},
}
SHOTS = {"wide": 1.0, "medium": 1.75, "close": 3.0}


def rgb(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def mix(a, b, p):
    return tuple(round(x + (y - x) * p) for x, y in zip(rgb(a), rgb(b)))


class Sheet:
    """A transparent layer. k enlarges the drawing around a focus point."""

    def __init__(self, size, k=1.0, focus=(0, 0), fill=(0, 0, 0, 0)):
        w, h = size
        self.w, self.h = int(w * OVER) // 2 * 2, int(h * OVER) // 2 * 2
        self.u = min(w, h) / 1080
        self.s = self.u * SS * k
        self.focus = focus
        self.im = Image.new("RGBA", (self.w * SS, self.h * SS), fill)
        self.d = ImageDraw.Draw(self.im, "RGBA")
        self.halfw, self.halfh = w * OVER / 2 / self.u, h * OVER / 2 / self.u

    def p(self, x, y):
        return (self.im.width / 2 + (x - self.focus[0]) * self.s, self.im.height / 2 + (y - self.focus[1]) * self.s)

    def poly(self, pts, c):
        self.d.polygon([self.p(*q) for q in pts], fill=c)

    def rect(self, x, y, w, h, c=None, line=None, lw=4, r=0):
        a, b = self.p(x, y), self.p(x + w, y + h)
        if b[0] - a[0] < 1 or b[1] - a[1] < 1:
            return
        self.d.rounded_rectangle([*a, *b], radius=r * self.s, fill=c, outline=line, width=max(1, round(lw * self.s)) if line else 0)

    def oval(self, x, y, rx, ry, c=None, line=None, lw=4):
        self.d.ellipse([*self.p(x - rx, y - ry), *self.p(x + rx, y + ry)], fill=c, outline=line, width=max(1, round(lw * self.s)) if line else 0)

    def line(self, pts, c, w):
        q = [self.p(*i) for i in pts]
        r = w * self.s / 2
        self.d.line(q, fill=c, width=max(1, round(w * self.s)), joint="curve")
        if r > 1.5:
            for x, y in (q[0], q[-1]):
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=c)

    def fade(self, top, bottom, y0=None, y1=None):
        """Vertical gradient over the whole sheet, y0 and y1 in units."""
        H = self.im.height
        a = 0 if y0 is None else self.p(0, y0)[1]
        b = H if y1 is None else self.p(0, y1)[1]
        col = Image.new("RGBA", (1, H))
        col.putdata([tuple(round(top[i] + (bottom[i] - top[i]) * max(0, min(1, (y - a) / (b - a)))) for i in range(4)) for y in range(H)])
        self.im.alpha_composite(col.resize(self.im.size))

    def glow(self, other, blur, gain=1):
        g = other.im.resize((self.im.width // 8, self.im.height // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(blur * self.s / 8))
        if gain != 1:
            g.putalpha(g.getchannel("A").point(lambda v: min(255, int(v * gain))))
        self.im.alpha_composite(g.resize(self.im.size, Image.BILINEAR))

    def light(self, x, y, r, c):
        """Soft round light. c carries its own alpha."""
        n = 128
        m = Image.radial_gradient("L").resize((n, n)).point(lambda v: max(0, 255 - int(v * 1.42)))
        R = int(r * self.s)
        m = m.resize((R * 2, R * 2), Image.BICUBIC).point(lambda v: v * c[3] // 255)
        px, py = self.p(x, y)
        spot = Image.new("RGBA", self.im.size)
        spot.paste(Image.new("RGBA", m.size, c[:3] + (255,)), (int(px - R), int(py - R)), m)
        self.im.alpha_composite(spot)

    def done(self):
        return self.im.resize((self.w, self.h), Image.BOX)


def person(s, x, y, h, coat, dark, skin, step=0.0, umbrella=None, arms=None, edge=None, hold=False):
    """A small figure, feet at x, y. step runs from -1 to 1 through a walk."""
    f = h / 100
    P = lambda a, b: (x + a * f, y + b * f)
    L = lambda pts, c, w: s.line([P(*q) for q in pts], c, w * f)
    if edge:
        g, c = 3.2, edge
        L([(-3, -46), (-5 - step * 9, -2)], c, 6 + g * 2)
        L([(3, -46), (5 + step * 9, -2)], c, 6 + g * 2)
        s.poly([P(-8 - g, -84 - g), P(8 + g, -84 - g), P(15 + g, -32 + g), P(-15 - g, -32 + g)], c)
        s.oval(*P(0, -93), (6.5 + g) * f, (8 + g) * f, c)
        for side in (-1, 1):
            a = arms(side) if arms else (side * 15, -50 + side * step * 5)
            L([(side * 8, -80), a], c, 6 + g * 2)
    L([(-3, -46), (-5 - step * 9, -2)], dark, 6)
    L([(3, -46), (5 + step * 9, -2)], dark, 6)
    L([(-5 - step * 9, -1.6), (-1 - step * 9, -1.6)], dark, 4)
    L([(5 + step * 9, -1.6), (9 + step * 9, -1.6)], dark, 4)
    for side in (-1, 1):
        a = arms(side) if arms else (side * 15, -50 + side * step * 5)
        if (umbrella or hold) and side == 1:
            a = (14, -70)
        L([(side * 7.5, -79), a], coat, 6)
    s.poly([P(-8, -83), P(-4, -85.5), P(4, -85.5), P(8, -83), P(11, -58), P(15, -33), P(5, -31), P(-5, -31), P(-15, -33), P(-11, -58)], coat)
    L([(0, -84), (0, -88)], skin, 4.5)
    s.oval(*P(0, -93), 5.4 * f, 6.6 * f, skin)
    s.d.chord([*s.p(*P(-6.2, -101.5)), *s.p(*P(6.2, -86.5))], 176, 364, fill=dark)
    if umbrella:
        L([(14, -66), (14, -126)], dark, 1.6)
        pts = [(14 + 30 * math.cos(math.pi + math.pi * i / 24), -110 + 22 * math.sin(math.pi + math.pi * i / 24)) for i in range(25)]
        low = [(44 - i * 2.5, -110 - 4.5 * abs(math.sin(math.pi * i / 6))) for i in range(25)]
        s.poly([P(*q) for q in pts + low], umbrella)


class Scene:
    """Layers from far to near, each with a depth, and a painter for moving things."""

    def __init__(self, look, shot, size, seed=1, colour=None):
        self.look, self.size, self.rng = look, size, random.Random(seed)
        self.k = SHOTS[shot]
        self.tall = size[1] > size[0]
        self.u = min(size) / 1080
        # the subject stands to the right of the words, or below them on a phone
        self.place = (0, 400) if self.tall else (430, 0)
        self.layers, self.colour = [], colour
        getattr(self, "_" + look.replace("-", "_"))()

    def sheet(self, far=1.0, fill=(0, 0, 0, 0)):
        k = 1 + (self.k - 1) * far
        gx, gy = self.place
        # the subject's head stays where it is while everything around it grows
        return Sheet(self.size, k, (gx * (1 - 1 / k), (gy - 150) * (1 - 1 / k)), fill)

    def add(self, s, depth):
        self.layers.append((s.done(), depth))

    # -------------------------------------------------------------- looks
    def _rain_night(self):
        r, (gx, gy) = self.rng, self.place
        floor = 250 + gy
        s = self.sheet(0.3)
        s.fade(rgb("#060D16"), rgb("#1B3247"), -s.halfh, floor)
        s.light(gx - 60, floor - 260, 720, rgb("#FFB000", 70))
        self.add(s, 0.15)
        for depth, tone, al in ((0.35, "#14293B", 130), (0.7, "#0B1926", 255)):
            s, signs = self.sheet(0.5 + depth / 2), self.sheet(0.5 + depth / 2)
            x = -s.halfw - 60
            while x < s.halfw + 60:
                w = r.uniform(130, 250) * (0.7 + depth * .6)
                near = abs(x + w / 2 - gx) / 700
                h = (260 + 620 * min(1.2, near)) * r.uniform(.8, 1.15)
                s.rect(x, floor - h, w, h + 6, rgb(tone))
                for wy in range(int(h // 54)):
                    for wx in range(int(w // 40)):
                        if r.random() < .16:
                            s.rect(x + 12 + wx * 40, floor - h + 18 + wy * 54, 20, 28, rgb("#FFD98A", r.randint(60, al)))
                if depth > .5 or r.random() < .5:
                    c = r.choice(["#FFB000", "#FF5A5F", "#4FD8FF"])
                    sw, sh = r.uniform(46, 76), r.uniform(150, 290)
                    sx, sy = x + w * r.uniform(.1, .6), floor - h * r.uniform(.5, .85)
                    signs.rect(sx, sy, sw, sh, rgb(c, 60), rgb(c, al if depth < .5 else 255), 6, 8)
                    for i in range(int(sh // 48)):
                        a = sy + 18 + i * 46
                        signs.rect(sx + sw * .25, a, sw * .5, 7, rgb(c))
                        signs.rect(sx + sw * r.uniform(.25, .5), a + 14, sw * .25, 12, rgb(c))
                x += w + r.uniform(-10, 24)
            s.glow(signs, 26, 1.6)
            s.im.alpha_composite(signs.im)
            # the street repeats the picture upside down, softened
            line = int(s.p(0, floor)[1])
            if 0 < line < s.im.height:
                n = min(line, s.im.height - line)
                ref = s.im.crop((0, line - n, s.im.width, line)).transpose(Image.FLIP_TOP_BOTTOM)
                ref = ref.resize((ref.width // 6, max(1, ref.height // 30))).resize(ref.size, Image.BICUBIC)
                ref.putalpha(ref.getchannel("A").point(lambda v: v * 120 // 255))
                s.im.paste((0, 0, 0, 0), (0, line, s.im.width, s.im.height))
                s.im.alpha_composite(ref, (0, line))
            self.add(s, depth)
        s = self.sheet()
        s.fade(rgb("#08131E", 0), rgb("#04090F", 235), floor, floor + 420)
        self.add(s, .9)
        self.walk = []
        for st in (-1, -.5, 0, .5, 1):
            s = self.sheet()
            person(s, gx - 5, floor + 70, 520, rgb("#FFB000"), rgb("#FFB000"), rgb("#FFB000"), st, hold=True)
            person(s, gx + 5, floor + 70, 520, rgb("#4FD8FF"), rgb("#4FD8FF"), rgb("#4FD8FF"), st, hold=True)
            person(s, gx, floor + 70, 520, rgb("#14222F"), rgb("#070D14"), rgb("#2A3B49"), st, umbrella=rgb(self.colour or "#FF5A5F"))
            self.walk.append(s.done())
        self.drops = [(r.random(), r.random(), r.uniform(.6, 1.3)) for _ in range(150)]

    def _fog_city(self):
        r, (gx, gy) = self.rng, self.place
        floor = 260 + gy
        s = self.sheet(.2)
        s.fade(rgb("#B9C3C8"), rgb("#EEF1F0"), -s.halfh, floor)
        self.add(s, .1)
        for depth, c, top in ((.25, "#C3CCD0", 620), (.5, "#9EABB2", 520), (.8, "#6F7F89", 400)):
            s = self.sheet(.3 + depth * .6)
            x = -s.halfw - 80
            while x < s.halfw + 80:
                w = r.uniform(110, 230)
                h = top * r.uniform(.45, 1.1) * (.55 + min(1, abs(x + w / 2 - gx) / 520) * .55)
                s.rect(x, floor - h, w, h + 8, rgb(c))
                if r.random() < .35:
                    s.rect(x + w * .4, floor - h - 46, 5, 50, rgb(c))
                for wy in range(int(h // 46)):
                    for wx in range(int(w // 34)):
                        if r.random() < .6:
                            s.rect(x + 12 + wx * 34, floor - h + 18 + wy * 46, 14, 20, mix(c, "#4C5A63", .28))
                x += w + r.uniform(2, 26)
            s.fade(rgb("#EEF1F0", 0), rgb("#EEF1F0", 205), floor - top * .9, floor)
            self.add(s, depth)
        s = self.sheet()
        s.rect(-s.halfw - 50, floor, s.halfw * 2 + 100, 900, rgb("#8C9AA2"))
        s.fade(rgb("#EEF1F0", 190), rgb("#5E6D77", 210), floor, floor + 420)
        s.im.paste((0, 0, 0, 0), (0, 0, s.im.width, max(0, int(s.p(0, floor)[1]))))
        for i in range(7):
            s.line([(-s.halfw - 50, floor + 18 + i * i * 9), (s.halfw + 50, floor + 18 + i * i * 9)], rgb("#FFFFFF", 30), 2)
        self.add(s, .95)
        red = rgb(self.colour or "#D7332B")
        self.walk = []
        for st in (-1, -.5, 0, .5, 1):
            s, sh = self.sheet(), self.sheet()
            person(sh, gx, floor + 80, 500, red, rgb("#1B2731"), rgb("#D9B592"), st)
            line = int(sh.p(0, floor + 82)[1])
            n = min(line, sh.im.height - line)
            if n > 4:
                ref = sh.im.crop((0, line - n, sh.im.width, line)).transpose(Image.FLIP_TOP_BOTTOM).filter(ImageFilter.GaussianBlur(5))
                fall = Image.linear_gradient("L").resize((1, n)).transpose(Image.FLIP_TOP_BOTTOM).resize(ref.size)
                ref.putalpha(ImageChops.multiply(ref.getchannel("A"), fall.point(lambda v: v * 90 // 255)))
                s.im.alpha_composite(ref, (0, line))
            s.im.alpha_composite(sh.im)
            self.walk.append(s.done())
        self.birds = [(r.uniform(-1, .3), r.uniform(-430, -250), r.uniform(.7, 1.2)) for _ in range(6)]

    def _window_light(self):
        r, (gx, gy) = self.rng, self.place
        floor = 270 + gy
        s = self.sheet(.5)
        s.fade(rgb("#0B0806"), rgb("#050302"))
        s.light(gx + 130, gy - 170, 900, rgb("#C98A48", 95))
        self.add(s, .3)
        s, pane = self.sheet(.8), self.sheet(.8)
        x0, y0 = gx + 60, gy - 360
        for i in range(2):
            for j in range(3):
                pane.rect(x0 + i * 112, y0 + j * 112, 102, 102, rgb("#FFE9BF"))
        s.glow(pane, 40, 1.3)
        s.im.alpha_composite(pane.im)
        self.add(s, .5)
        s = self.sheet()
        beam = self.sheet()
        beam.poly([(x0, y0), (x0 + 224, y0), (x0 - 120, floor + 230), (x0 - 560, floor + 230)], rgb("#FFD79A", 30))
        s.glow(beam, 14)
        for i in range(2):
            for j in range(3):
                a, b = x0 - 330 + i * 150 - j * 74, floor + 20 + j * 74
                s.poly([(a, b), (a + 132, b), (a + 74, b + 64), (a - 58, b + 64)], rgb("#FFDCA4", 150))
        self.add(s, .9)
        self.walk = []
        for st in (0, .12, .2, .12, 0):
            s = self.sheet()
            px = gx - (190 if self.tall else 120)
            person(s, px + 6, floor + 90, 500, rgb("#FFDCA4"), rgb("#7A5730"), rgb("#FFE9BF"), st)
            person(s, px, floor + 90, 500, rgb("#3A2A1E"), rgb("#17100B"), rgb("#8A6444"), st)
            self.walk.append(s.done())
        self.dust = [(r.random(), r.random(), r.uniform(1.4, 4.2), r.random() * 6.28) for _ in range(90)]
        self.beam = (x0, y0, floor)

    def _paper_pop(self):
        r, (gx, gy) = self.rng, self.place
        base, second = (self.colour or "#FF6B4A"), "#FFC93C"
        s = self.sheet(.3, rgb(base))
        for i in range(18):
            a, b = i * 20, i * 20 + 10
            q = lambda t: (gx + 2600 * math.cos(math.radians(t)), gy + 2600 * math.sin(math.radians(t)))
            s.poly([(gx, gy), q(a), q(b)], mix(base, "#FFFFFF", .13))
        for iy in range(30):
            for ix in range(60):
                rad = 2 + 11 * max(0, iy - 12) / 18
                s.oval(-s.halfw + ix * 42 + (iy % 2) * 21, -s.halfh + 20 + iy * 46, rad, rad, mix(base, "#1A1A1A", .22))
        self.add(s, .2)
        self.cut = []
        for c, kind in (("#2F6BFF", 0), (second, 1), ("#14B8A0" if base.upper() != "#14B8A0" else "#FF6B4A", 2), ("#FFFFFF", 0), ("#1A1A1A", 1)):
            t = Sheet((300, 300), 1.9)
            for g, col in ((16, "#FFFFFF"), (0, c)):
                if kind == 0:
                    t.oval(0, 0, 300 + g * 2, 300 + g * 2, rgb(col))
                elif kind == 1:
                    t.poly([((330 + g * 2.6) * math.cos(i * math.pi / 5) * (1 if i % 2 else .45), (330 + g * 2.6) * math.sin(i * math.pi / 5) * (1 if i % 2 else .45)) for i in range(10)], rgb(col))
                else:
                    t.rect(-250 - g * 2, -250 - g * 2, 500 + g * 4, 500 + g * 4, rgb(col), r=40)
            self.cut.append(t.done())
        self.walk = []
        poses = [lambda d: (d * 27, -104), lambda d: (d * 22, -62), lambda d: (d * 27, -100 if d > 0 else -58), lambda d: (d * 27, -58 if d > 0 else -100)]
        for i, pose in enumerate(poses):
            s = self.sheet()
            person(s, gx, gy + 330, 640, rgb("#2F6BFF"), rgb("#1A1A1A"), rgb("#FFD9B5"), (-.9, .2, .8, -.3)[i], arms=pose, edge=rgb("#FFFFFF"))
            self.walk.append(s.done())

    def _blueprint(self):
        s = self.sheet(.2, rgb(self.colour or "#123B6D"))
        n = int(s.halfw // 45) + 2
        for i in range(-n, n + 1):
            s.line([(i * 45, -s.halfh), (i * 45, s.halfh)], mix(self.colour or "#123B6D", "#FFFFFF", .2 if i % 4 == 0 else .07), 2)
        n = int(s.halfh // 45) + 2
        for i in range(-n, n + 1):
            s.line([(-s.halfw, i * 45), (s.halfw, i * 45)], mix(self.colour or "#123B6D", "#FFFFFF", .2 if i % 4 == 0 else .07), 2)
        self.add(s, .3)
        gx, gy = self.place
        C = lambda x, y, r, a=0, b=360, m=40: [(gx + x + r * math.cos(math.radians(a + (b - a) * i / m)), gy + y + r * math.sin(math.radians(a + (b - a) * i / m))) for i in range(m + 1)]
        B = lambda x, y, w, h: [(gx + x, gy + y), (gx + x + w, gy + y), (gx + x + w, gy + y + h), (gx + x, gy + y + h), (gx + x, gy + y)]
        M = lambda *q: [(gx + a, gy + b) for a, b in q]
        # a film camera on a tripod, drawn line by line
        self.strokes = [B(-170, -130, 300, 200), C(-90, -230, 96), C(90, -215, 78), C(-90, -230, 22, m=20), C(90, -215, 18, m=20),
                        M((130, -80), (200, -112), (290, -140), (290, 82), (200, 52), (130, 20)), B(200, -112, 22, 164),
                        B(-130, -90, 110, 70), C(70, 10, 26, m=24), M((-60, 70), (-60, 112), (20, 112), (20, 70)),
                        M((-50, 112), (-190, 400)), M((-20, 112), (-20, 400)), M((10, 112), (150, 400)), M((-122, 262), (84, 262)),
                        *[M((-90 + 96 * .36 * math.cos(a), -230 + 96 * .36 * math.sin(a)), (-90 + 80 * math.cos(a), -230 + 80 * math.sin(a))) for a in (0, 1.257, 2.513, 3.77, 5.027)]]
        self.notes = [M((-170, 430), (290, 430)), M((-170, 418), (-170, 442)), M((290, 418), (290, 442)), M((340, -326), (340, 400)), M((328, -326), (352, -326)), M((328, 400), (352, 400))]

    def _big_type(self):
        self.add(self.sheet(0, rgb(self.colour or "#C7372F")), 0)

    # -------------------------------------------------------------- one frame
    def frame(self, t, length, move="push", beat=.5, word="", font=None):
        """t is the time inside the scene, in seconds."""
        W, H = self.size
        p = t / max(length, .01)
        slow = p * p * (3 - 2 * p) * .35 + p * .65
        zoom = {"push": 1 + .11 * slow, "pull": 1.11 - .11 * slow}.get(move, 1.05)
        pan = {"left": 70 - 140 * slow, "right": -70 + 140 * slow}.get(move, 0) * self.u
        if self.look == "paper-pop":  # stop motion holds each picture for three frames
            t = math.floor(t * 10) / 10
            zoom, pan = 1.03, 0
        out = Image.new("RGB", self.size)

        def put(im, depth):
            s = 1 + (zoom - 1) * (.35 + depth * .9)
            cx, cy = im.width / 2 + pan * depth, im.height / 2
            m = (1 / s, 0, cx - W / 2 / s, 0, 1 / s, cy - H / 2 / s)
            f = im.transform(self.size, Image.AFFINE, m, Image.BILINEAR)
            out.paste(f, (0, 0), f)

        for im, d in self.layers:
            put(im, d)
        d = ImageDraw.Draw(out, "RGBA")
        u, mid = self.u, (W / 2, H / 2)
        if self.look == "paper-pop":
            n = int(t / beat)
            spots = [(-.38, -.37), (.42, -.36), (-.12, .41), (.43, .34), (-.41, .41)] if not self.tall else [(-.38, -.44), (.38, -.43), (-.40, .12), (.40, .40), (-.38, .42)]
            for i, im in enumerate(self.cut):
                x, y = spots[(i + n) % 5]
                hop = 1 + .22 * max(0, 1 - (t % beat) / .2)
                z = int((200 + 46 * ((i * 7) % 3)) * u * hop)
                q = im.resize((z, z), Image.BILINEAR).rotate(n * 37 + i * 50, Image.BICUBIC)
                out.paste(q, (int(mid[0] + x * W - z / 2), int(mid[1] + y * H - z / 2)), q)
            f = self.walk[n % 4]
            off = int(-46 * u * abs(math.sin(math.pi * (t % beat) / beat)))
            x, y = (f.width - W) // 2, (f.height - H) // 2
            f = f.crop((x, y - off, x + W, y - off + H))
            out.paste(f, (0, 0), f)
        elif getattr(self, "walk", None):
            phase = (math.sin(t * math.pi / beat / 1.0) + 1) / 2 if self.look != "window-light" else (math.sin(t * 1.3) + 1) / 2
            put(self.walk[min(4, int(phase * 5))], 1)
        if self.look == "rain-night":
            for x, y, v in self.drops:
                yy = ((y + t * 1.5 * v) % 1.1 - .05) * H
                xx = ((x - t * .06 * v) % 1.05) * W
                d.line([(xx, yy), (xx - 10 * u * v, yy + 62 * u * v)], fill=(205, 232, 250, int(70 * v)), width=max(1, round(2.4 * u * v)))
        elif self.look == "fog-city":
            for x, y, v in self.birds:
                xx, yy = mid[0] + (x * 900 + t * 62 * v) * u, mid[1] + (y + 14 * math.sin(t * v)) * u
                a = 15 * u * v
                b = a * .75 * math.sin(t * 9 * v)
                d.line([(xx - a, yy - b), (xx, yy), (xx + a, yy - b)], fill=(40, 54, 64, 190), width=max(1, round(3 * u)))
        elif self.look == "window-light":
            x0, y0, fl = self.beam
            for a, b, z, ph in self.dust:
                q = (b + t * .018) % 1
                y = y0 + (fl + 200 - y0) * q
                x = x0 - 560 * q + a * (224 + 216 * q) + 10 * math.sin(t * .8 + ph)
                al = int(120 + 90 * math.sin(t * 1.4 + ph))
                X, Y, z = mid[0] + x * zoom * u, mid[1] + y * zoom * u, z * u * .8
                d.ellipse([X - z, Y - z, X + z, Y + z], fill=(255, 222, 170, max(0, al)))
        elif self.look == "blueprint":
            self._draw_lines(d, t, length, zoom, pan, mid)
        elif self.look == "big-type" and word and font:
            g = font(int(430 * u))
            tone = mix(self.colour or "#C7372F", "#FFFFFF", .26)
            for i in range(3 if not self.tall else 5):
                text = (word + "　") * 8
                x = -((t * 120 + i * 260) * u) % (g.getlength(word + "　")) - g.getlength(word + "　")
                x = x if i % 2 else -g.getlength(word + "　") * 2 - x
                layer = Image.new("L", self.size)
                ld = ImageDraw.Draw(layer)
                w = max(2, round(4 * u))
                pos = (x, H / 2 + (i - (1 if not self.tall else 2)) * 470 * u)
                ld.text(pos, text, font=g, anchor="lm", fill=255, stroke_width=w)
                ld.text(pos, text, font=g, anchor="lm", fill=0)
                out.paste(tone[:3], (0, 0), layer)
        return out

    def _draw_lines(self, d, t, length, zoom, pan, mid):
        k = self.k if self.k < 2 else 2
        gx, gy = self.place
        tr = lambda q: (mid[0] - pan + (gx + (q[0] - gx) * k) * zoom * self.u, mid[1] + (gy + (q[1] - gy) * k) * zoom * self.u)
        span = min(length * .6, 2.2)

        def part(pts, p):
            seg = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
            left, out = sum(seg) * p, [pts[0]]
            for (a, b), n in zip(zip(pts, pts[1:]), seg):
                if left <= 0:
                    break
                q = min(1, left / n) if n else 1
                out.append((a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q))
                left -= n
            return out

        for group, colour, w, start in ((self.strokes, "#EAF3FF", 5, 0), (self.notes, "#FFD34D", 3, span * .7)):
            for i, pts in enumerate(group):
                a = start + i / len(group) * span * .7
                p = max(0, min(1, (t - a) / (span * .3)))
                if p:
                    q = [tr(z) for z in part(pts, 1 - (1 - p) ** 3)]
                    d.line(q, fill=rgb(colour), width=max(2, round(w * self.u)), joint="curve")
