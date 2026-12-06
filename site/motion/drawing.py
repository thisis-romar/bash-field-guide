"""Vector primitives for the Bash films. Coordinates are 1280 by 720; times are ms."""

import json
import os
from functools import lru_cache
from math import hypot
from pathlib import Path

from PIL import ImageFont

PAPER, INK, MUTED = "F7F3E9", "162D2A", "47605B"
TEAL, DARK, PALE = "006B60", "113C37", "DAEDE2"
LINE, WHITE, GOLD, RUST = "B9C9BE", "FFFFFF", "E7B264", "9B452D"
FACES = {
    "sans": ("DejaVu Sans", "DejaVuSans.ttf"),
    "bold": ("DejaVu Sans", "DejaVuSans-Bold.ttf"),
    "mono": ("DejaVu Sans Mono", "DejaVuSansMono.ttf"),
    "serif": ("DejaVu Serif", "DejaVuSerif.ttf"),
}
FONTDIR = Path(os.environ.get("MOTION_FONTS", "/usr/share/fonts/truetype/dejavu"))
PRIMITIVES = json.loads(Path(__file__).with_name("motion-primitives.json").read_text())


def bgr(rgb):
    return rgb[4:6] + rgb[2:4] + rgb[:2]


def timecode(ms):
    centis = round(ms / 10)
    whole, cs = divmod(centis, 100)
    minutes, s = divmod(whole, 60)
    h, m = divmod(minutes, 60)
    return f"{h}:{m:02}:{s:02}.{cs:02}"


def literal(s):
    # The invisible break keeps examples such as printf '\n' literal in libass.
    return s.replace("\\", "\\\u200b").replace("{", r"\{").replace("}", r"\}")


@lru_cache(maxsize=192)
def font(face, size):
    return ImageFont.truetype(str(FONTDIR / FACES[face][1]), size)


@lru_cache(maxsize=4096)
def fit(text, face, size, width, lines):
    for actual in range(size, 14, -1):
        run = [""]
        for word in text.split(" "):
            candidate = (run[-1] + " " + word).strip()
            if run[-1] and font(face, actual).getlength(candidate) > width:
                run.append(word)
            else:
                run[-1] = candidate
        if len(run) <= lines and all(
            font(face, actual).getlength(item) <= width for item in run
        ):
            return actual, run
    raise ValueError(f"Text exceeds {width} × {lines} lines: {text}")


class Drawing:
    def __init__(self):
        self.events = []
        self.frame_spans = []

    def frames(self, a, b):
        if a <= b:
            self.frame_spans.append((round(a / 10) * 10, round(b / 10) * 10))

    def event(self, a, b, z, tags, body):
        if round(b / 10) <= round(a / 10):
            return
        self.events.append(
            f"Dialogue: {z},{timecode(a)},{timecode(b)},Base,,0,0,0,,{{{tags}}}{body}"
        )
        self.frames(a, a)
        self.frames(b, b)

    def text(
        self,
        a,
        b,
        x,
        y,
        text,
        size=32,
        face="sans",
        color=INK,
        width=1100,
        lines=1,
        z=5,
        fade=0,
        align=7,
        enter=0,
    ):
        actual, parts = fit(str(text), face, size, width, lines)
        tags = rf"\an{align}\fn{FACES[face][0]}\fs{actual}\b{int(face == 'bold')}\1c&H{bgr(color)}&"
        if fade:
            self.frames(a, min(b, a + fade))
            tags += rf"\fad({fade},0)"
        body = r"\N".join(literal(line) for line in parts)
        if enter:
            finish = min(a + 440, b)
            self.frames(a, finish)
            for l, r, y0, y1 in movement(a, finish, (x, y + enter), (x, y), "enter"):
                place = rf"\move({y0[0]},{y0[1]},{y1[0]},{y1[1]},0,{r - l})"
                self.event(l, r, z, tags + place, body)
            a = finish
        self.event(a, b, z, tags + rf"\pos({x},{y})", body)

    def shape(self, a, b, x, y, path, color, z=1, motion=None):
        place = rf"\pos({x},{y})"
        if motion:
            tx, ty, span = motion
            place = rf"\move({x},{y},{tx},{ty},0,{max(1, round(span))})"
            self.frames(a, min(b, a + span))
        self.event(a, b, z, rf"\an7{place}\p1\1c&H{bgr(color)}&", path)

    def rect(self, a, b, x, y, w, h, color, z=1):
        w, h = round(w), round(h)
        if w > 0 and h > 0:
            self.shape(a, b, x, y, f"m 0 0 l {w} 0 {w} {h} 0 {h}", color, z)

    def rounded(self, a, b, x, y, w, h, color, z=2, radius=12, motion=None):
        w, h = round(w), round(h)
        r = min(radius, w // 2, h // 2)
        q = round(r * 0.45)
        path = (
            f"m {r} 0 l {w - r} 0 b {w - q} 0 {w} {q} {w} {r} "
            f"l {w} {h - r} b {w} {h - q} {w - q} {h} {w - r} {h} "
            f"l {r} {h} b {q} {h} 0 {h - q} 0 {h - r} "
            f"l 0 {r} b 0 {q} {q} 0 {r} 0"
        )
        self.shape(a, b, x, y, path, color, z, motion)

    def polygon(self, a, b, points, color, z):
        left = min(x for x, y in points)
        top = min(y for x, y in points)
        coordinates = [f"{round(x - left)} {round(y - top)}" for x, y in points]
        self.shape(
            a,
            b,
            round(left),
            round(top),
            "m " + coordinates[0] + " l " + " ".join(coordinates[1:]),
            color,
            z,
        )

    def dot(self, a, b, x, y, r, color, z=4, motion=None):
        r = round(r)
        k = round(r * 0.5523)
        d = 2 * r
        path = f"m {r} 0 b {r + k} 0 {d} {r - k} {d} {r} {d} {r + k} {r + k} {d} {r} {d} {r - k} {d} 0 {r + k} 0 {r} 0 {r - k} {r - k} 0 {r} 0"
        if motion:
            tx, ty, span = motion
            motion = (tx - r, ty - r, span)
        self.shape(a, b, x - r, y - r, path, color, z, motion)

    def line(self, a, b, x, y, tx, ty, color=LINE, weight=3, z=2):
        dx, dy = tx - x, ty - y
        length = hypot(dx, dy)
        if length < 1:
            return
        ox, oy = -dy * weight / (2 * length), dx * weight / (2 * length)
        points = [(ox, oy), (dx + ox, dy + oy), (dx - ox, dy - oy), (-ox, -oy)]
        left = min(px for px, py in points)
        top = min(py for px, py in points)
        pts = [f"{round(px - left)} {round(py - top)}" for px, py in points]
        self.shape(
            a,
            b,
            round(x + left),
            round(y + top),
            "m " + pts[0] + " l " + " ".join(pts[1:]),
            color,
            z,
        )

    def arrow(self, a, b, x, y, tx, ty, active=False):
        col = TEAL if active else LINE
        dx, dy = tx - x, ty - y
        length = hypot(dx, dy)
        if not length:
            return
        ux, uy = dx / length, dy / length
        self.line(a, b, x, y, tx, ty, col)
        for sign in (-1, 1):
            self.line(
                a,
                b,
                tx,
                ty,
                tx - 11 * ux + sign * 6 * uy,
                ty - 11 * uy - sign * 6 * ux,
                col,
            )
        if active:
            span = min(850, (b - a) * 0.65)
            self.dot(a, min(b, a + span + 120), x, y, 7, GOLD, 6, (tx, ty, span))

    def pill(self, a, b, x, y, w, label, active=False):
        self.rounded(a, b, x, y, w, 44, DARK if active else PALE, 3, radius=9)
        self.text(
            a,
            b,
            x + w // 2,
            y + 7,
            label,
            25,
            "mono",
            WHITE if active else INK,
            w - 18,
            align=8,
            z=5,
        )

    def save(self, path):
        header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Base,DejaVu Sans,32,&H00000000,&H00000000,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        path.write_text(header + "\n".join(self.events) + "\n")


def easing(name, t):
    table = PRIMITIVES["ease"][name]
    index = min(max(t, 0), 1) * (len(table) - 1)
    left = min(int(index), len(table) - 2)
    return table[left] + (table[left + 1] - table[left]) * (index - left)


def movement(a, b, source, target, ease="travel", segments=6):
    starts = [round(a + (b - a) * i / segments) for i in range(segments + 1)]

    def point(i):
        f = easing(ease, i / segments)
        return tuple(
            round(s + (t - s) * f) for s, t in zip(source, target, strict=True)
        )

    return [(starts[i], starts[i + 1], point(i), point(i + 1)) for i in range(segments)]
