"""Draw the new lessons with the edition's shared GSAP and D3 motion primitives."""

from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent.parent / "motion"))

from drawing import Drawing, font  # noqa: E402
from motion_design import cable, draw_route, mark, move_pill, stroke  # noqa: E402
from terminal_media import terminal_text  # noqa: E402

BG = "11231E"
PANEL = "20392E"
LINE = "517468"
TEXT = "F0F6E9"
SOFT = "BDD4C2"
MINT = "A3EBBB"
AMBER = "F4CF87"
WARN = "F3A88B"


def panel(d, a, b, x, y, w, h, heading, detail, active=False):
    d.rounded(a, b, x, y, w, h, LINE if active else PANEL, radius=17)
    d.rounded(a, b, x, y, 6, h, MINT if active else LINE, radius=3)
    d.text(a, b, x + 22, y + 24, heading, 25, "bold", TEXT, w - 42, 2)
    d.text(a, b, x + 22, y + 74, detail, 20, "sans", MINT if active else SOFT, w - 42, 2)


def line_label(d, a, b, value):
    d.rounded(a, b, 64, 190, 1152, 91, PANEL, radius=12)
    limit = 2
    for n, line in enumerate(value.strip().splitlines()[:limit]):
        d.text(a, b, 86, 208 + n * 31, line, 25, "mono", MINT, 1110)


def header(d, chapter, beat):
    a, b = beat["startMs"], beat["endMs"]
    d.rect(a, b, 0, 0, 1280, 720, BG)
    d.rect(a, b, 64, 84, 1152, 2, LINE)
    d.text(a, b, 65, 36, "BASH / LEARNING PATH", 21, "bold", MINT, 620)
    d.text(a, b, 1215, 36, f"{chapter['number']:02}  /  {chapter['title']}",
           21, "sans", SOFT, 650, align=9)
    d.text(a, b, 64, 108, beat["title"], 47, "serif", TEXT, 1152, enter=11)


def connector(d, a, b, start, end, active, token=None, start_at=None, color=MINT, direction="horizontal"):
    path = cable(start, end, direction)
    stroke(d, a, b, path, LINE, weight=4, z=1, arrow=True)
    if active:
        begin = a if start_at is None else start_at
        draw_route(d, begin, b, path, color, duration=740, weight=5, z=4)
        mark(d, begin, b, path, AMBER, delay=420, duration=1250, label=token, z=8)


def graph(d, beat):
    a, b = beat["startMs"], beat["endMs"]
    line_label(d, a, b, beat["code"])
    split = beat["clips"][-1]["startMs"]
    mode = beat.get("mode", "chain")
    if mode == "choice":
        boxes = [(80, 415, 300, 122), (877, 318, 300, 122), (877, 500, 300, 122)]
        edges = [(0, 1), (0, 2)]
    else:
        boxes = [(68, 400, 300, 132), (490, 400, 300, 132), (912, 400, 300, 132)]
        edges = [(0, 1), (1, 2)]
    times = [a + 450, a + 1100, max(a + 2450, split - 250)]
    for n, (node, box) in enumerate(zip(beat["nodes"], boxes, strict=True)):
        change = min(b, times[n])
        panel(d, a, change, *box, *node)
        panel(d, change, b, *box, *node, active=True)
    for stage, (i, j) in enumerate(edges):
        x, y, w, h = boxes[i]
        u, v, _, ht = boxes[j]
        connector(d, a, b, (x + w, y + h // 2), (u - 6, v + ht // 2), True,
                  beat["token"], times[stage + 1], MINT if not stage or mode != "choice" else WARN)
    if mode == "cycle":
        path = [(1062, 540), (1062, 590), (637, 615), (218, 590), (218, 540)]
        loop = min(b, times[2] + 950)
        draw_route(d, loop, b, path, MINT, duration=800)
        mark(d, loop, b, path, AMBER, delay=350, duration=1150, label="next")


def arguments(d, beat):
    a, b = beat["startMs"], beat["endMs"]
    line_label(d, a, b, beat["code"])
    panel(d, a, b, 68, 402, 292, 124, "path", "May notes.tsv", True)
    first = a + 1500
    second = max(first + 2700, beat["clips"][-1]["startMs"] - 1600)
    for y, begin, label, tokens in [
        (385, first, 'Quoted "$path"', ("May notes.tsv",)),
        (535, second, "Unquoted $path", ("May", "notes.tsv")),
    ]:
        d.text(a, b, 612, y - 41, label, 24, "bold", SOFT, 540)
        for n, token in enumerate(tokens):
            x = 608 + 282 * n
            d.rounded(a, b, x, y, 258, 63, PANEL, radius=10)
            target = (x + 129, y + 31)
            connector(d, a, b, (361, 465), (x - 3, y + 31), True, start_at=begin,
                      color=MINT if y < 500 else WARN)
            width = min(238, round(font("mono", 24).getlength(token)) + 27)
            move_pill(d, begin + 700, begin + 1780, (387, 465), target, width, token,
                      AMBER if y < 500 else WARN, arch=-30 if n == 0 else 20)
            d.text(begin + 1780, b, x + 17, y + 15, token, 24, "mono",
                   MINT if y < 500 else WARN, 225)


def redirection(d, beat):
    a, b = beat["startMs"], beat["endMs"]
    swap = beat["clips"][-1]["startMs"] + 3200
    for start, end, command, both in [
        (a, swap, "emit >combined.log 2>&1", True),
        (swap, b, "emit 2>&1 >data.log", False),
    ]:
        line_label(d, start, end, command)
        d.text(start, end, 69, 313, "PROCESS DESCRIPTORS", 21, "bold", SOFT, 500)
        d.text(start, end, 882, 313, "DESTINATIONS", 21, "bold", SOFT, 325)
        panel(d, start, end, 68, 358, 263, 115, "stdout / 1", "Data row", True)
        panel(d, start, end, 68, 510, 263, 115, "stderr / 2", "Warning", True)
        panel(d, start, end, 873, 358, 339, 115, "combined.log" if both else "data.log", "Open for writing", True)
        panel(d, start, end, 873, 510, 339, 115, "Terminal", "Original standard output", not both)
        connector(d, start, end, (331, 417), (868, 417), True, "row", start + (1000 if both else 2400))
        connector(d, start, end, (331, 565), (868, 448 if both else 565), True, "warning",
                  start + (3400 if both else 650), WARN)


def workers(d, beat):
    a, b = beat["startMs"], beat["endMs"]
    line_label(d, a, b, beat["code"])
    done = a + 3850
    enter = max(done + 1800, beat["clips"][-1]["startMs"] - 2000)
    panel(d, a, b, 64, 411, 251, 125, "Queue", "One file waiting")
    panel(d, a, b, 491, 324, 299, 123, "Slot 1", "Worker A still running", True)
    panel(d, a, done, 491, 494, 299, 123, "Slot 2", "Worker B active", True)
    panel(d, done, enter, 491, 494, 299, 123, "Slot 2", "B finished · slot free")
    panel(d, enter, b, 491, 494, 299, 123, "Slot 2", "Worker C active", True)
    panel(d, a, done, 965, 411, 248, 125, "Completed", "Pending results")
    panel(d, done, b, 965, 411, 248, 125, "Completed", "Worker B · status 0", True)
    connector(d, a, b, (790, 552), (960, 481), True, "B", done, MINT)
    connector(d, a, b, (315, 485), (485, 550), True, "C", enter - 750, AMBER)


def terminal(d, beat):
    a, b = beat["startMs"], beat["endMs"]
    actual = beat["observed"]
    commands = beat["code"].splitlines()
    out = [(text, TEXT) for text in actual["stdout"].splitlines()]
    out += [(text, WARN) for text in actual["stderr"].splitlines()]
    all_lines = commands + [text for text, _ in out]
    width = max(font("mono", 26).getlength(line) for line in all_lines)
    size = min(26, max(16, int(1090 * 26 / max(width, 1))))
    spacing = min(41, 374 // (len(all_lines) + 1))
    if spacing < 17 or width * size / 26 > 1110:
        raise ValueError(f"Transcript does not fit the terminal plate: {beat['id']}")
    d.rounded(a, b, 64, 188, 1152, 444, PANEL, radius=15)
    d.text(a, b, 88, 205, "GNU BASH 5.3.3  /  CAPTURED IN THE BROWSER", 17, "bold", SOFT, 1090)
    duration = min(3200, round((b - a) * .32))
    typed = a
    for n, code in enumerate(commands):
        show = a + round(duration * (n + 1) / len(commands))
        lead = "$ " if not n else "> "
        y = 250 + spacing * n
        pieces = min(20, max(2, len(code)))
        for i in range(pieces):
            begin = typed + round((show - typed) * i / pieces)
            end = typed + round((show - typed) * (i + 1) / pieces)
            fragment = code[:round(len(code) * (i + 1) / pieces)]
            terminal_text(d, begin, end, 91, y, lead + fragment + "▌", size, MINT)
        terminal_text(d, show, b, 91, y, lead + code, size, MINT)
        typed = show
    reveal = a + duration + 220
    y = 256 + spacing * len(commands)
    for n, (text, color) in enumerate(out or [("(no output)", SOFT)]):
        terminal_text(d, reveal + 90 * n, b, 91, y + spacing * n, text, size, color)
    label = f"Exit {actual['status']}"
    d.text(reveal, b, 1188, 591, label, 23, "mono", MINT if not actual["status"] else WARN, 250, align=9)


SPECIAL = {
    "c03-concept-1": arguments,
    "c04-concept-2": redirection,
    "c14-concept-3": workers,
}


def board(chapter, path):
    d = Drawing()
    for beat in chapter["beats"]:
        header(d, chapter, beat)
        if beat["kind"] == "terminal":
            terminal(d, beat)
        else:
            SPECIAL.get(beat["id"], graph)(d, beat)
    d.save(path)
    return d.frame_spans
