"""Graph paths, moving values, and reveals on the SpeechKit clock."""

from math import hypot

from drawing import DARK, GOLD, INK, LINE, PAPER, PRIMITIVES, TEAL, WHITE, easing

EDGE = "94B0A4"
MINT = "C1F1DB"
AMBER = "F5D6A2"


def point(samples, t):
    index = max(0, min(t, 1)) * (len(samples) - 1)
    i = min(int(index), len(samples) - 2)
    return tuple(
        a + (b - a) * (index - i)
        for a, b in zip(samples[i], samples[i + 1], strict=True)
    )


def cable(source, target, kind="horizontal"):
    profile = PRIMITIVES["routes"][kind]
    x, y = source
    u, v = target
    return [(x + (u - x) * p, y + (v - y) * q) for p, q in profile]


def stroke(d, a, b, path, color, weight=4, z=4, arrow=False):
    """Make a filled ribbon from one vector route, with consistent joins."""
    points = [path[0]]
    for p in path[1:]:
        if hypot(p[0] - points[-1][0], p[1] - points[-1][1]) > 0.25:
            points.append(p)
    if len(points) < 2:
        return
    up, down = [], []
    for i, (x, y) in enumerate(points):
        left = points[max(0, i - 1)]
        right = points[min(i + 1, len(points) - 1)]
        dx, dy = right[0] - left[0], right[1] - left[1]
        size = max(0.1, hypot(dx, dy))
        ox, oy = -dy * weight / (2 * size), dx * weight / (2 * size)
        up.append((x + ox, y + oy))
        down.append((x - ox, y - oy))
    d.polygon(a, b, up + down[::-1], color, z)
    if arrow:
        x, y = points[-1]
        tip = point(points, max(0, 1 - 2 / (len(points) - 1)))
        dx, dy = x - tip[0], y - tip[1]
        scale = hypot(dx, dy)
        if scale > 0:
            u, v = dx / scale, dy / scale
            d.polygon(
                a,
                b,
                [
                    (x, y),
                    (x - 12 * u + 7 * v, y - 12 * v - 7 * u),
                    (x - 12 * u - 7 * v, y - 12 * v + 7 * u),
                ],
                color,
                z,
            )


def draw_route(d, a, b, path, color=TEAL, duration=650, arrow=True, weight=4, z=4):
    stop = min(b, a + duration)
    d.frames(a, stop)
    for i in range(12):
        start = a + (stop - a) * i / 12
        end = a + (stop - a) * (i + 1) / 12
        progress = easing("draw", (i + 1) / 12)
        before = path[: 1 + int(progress * (len(path) - 1))]
        stroke(d, start, end, [*before, point(path, progress)], color, weight, z, arrow)
    stroke(d, stop, b, path, color, weight, z, arrow)


def mark(d, a, b, path, color, *, delay=0, duration=1050, label=None, z=8):
    start = a + delay
    end = min(b, start + duration)
    if end <= start:
        return
    for i in range(12):
        t0 = round(start + (end - start) * i / 12)
        t1 = round(start + (end - start) * (i + 1) / 12)
        x, y = point(path, easing("travel", i / 12))
        u, v = point(path, easing("travel", (i + 1) / 12))
        d.dot(t0, t1, x, y, 9, color, z, (u, v, t1 - t0))
    x, y = path[-1]
    if label:
        tag(d, end, min(b, end + 750), x, y - 33, label, color, z=z)


def tag(d, a, b, x, y, label, color=GOLD, *, z=9, min_width=72, size=22, fill=None):
    w = max(min_width, len(label) * (size * 0.62) + 38)
    d.rounded(a, b, x - w / 2, y - 20, w, 40, fill or color, z, radius=8)
    d.text(
        a,
        b,
        round(x),
        round(y) - 13,
        label,
        size,
        "mono",
        WHITE if fill == DARK else INK,
        round(w) - 15,
        z=z + 1,
        align=8,
    )


def band(d, a, b, x, y, w, h, color, *, duration=520, z=3):
    """Fill a track toward a destination and hold the completed result."""
    stop = min(b, a + duration)
    d.frames(a, stop)
    for i in range(12):
        position = easing("draw", (i + 1) / 12)
        d.rect(
            a + (stop - a) * i / 12,
            a + (stop - a) * (i + 1) / 12,
            x,
            y,
            w * position,
            h,
            color,
            z,
        )
    d.rect(stop, b, x, y, w, h, color, z)


def edge(
    d,
    a,
    b,
    start,
    end,
    active=False,
    label=None,
    *,
    color=TEAL,
    delay=0,
    kind="horizontal",
    weight=4,
):
    path = cable(start, end, kind)
    stroke(d, a, b, path, LINE, weight - 1, 1, True)
    if active:
        draw_route(d, a + delay, b, path, color, weight=weight)
        mark(
            d,
            a + delay,
            b,
            path,
            GOLD if color == TEAL else AMBER,
            delay=340,
            label=label,
        )
    return path


def card(d, a, b, x, y, w, h, active=False, *, z=2):
    d.rounded(a, b, x, y + 5, w, h, LINE, z, radius=15)
    d.rounded(a, b, x, y, w, h, DARK if active else PAPER, z + 1, radius=15)


def move_pill(d, a, b, source, target, w, label, color=GOLD, arch=0):
    from drawing import bgr, literal

    path = [
        (
            source[0] + (target[0] - source[0]) * t / 24,
            source[1]
            + (target[1] - source[1]) * t / 24
            + 4 * arch * t / 24 * (1 - t / 24),
        )
        for t in range(25)
    ]
    for i in range(8):
        l = round(a + (b - a) * i / 8)
        r = round(a + (b - a) * (i + 1) / 8)
        x, y = map(round, point(path, easing("travel", i / 8)))
        u, v = map(round, point(path, easing("travel", (i + 1) / 8)))
        d.rounded(
            l, r, x - w / 2, y - 22, w, 44, color, 8, 10, (u - w / 2, v - 22, r - l)
        )
        tags = rf"\an8\move({x},{y - 14},{u},{v - 14},0,{r - l})\fnDejaVu Sans Mono\fs24\1c&H{bgr(INK)}&"
        d.event(l, r, 9, tags, literal(label).replace(" ", r"\h"))
