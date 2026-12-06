"""Cue-driven teaching diagrams and animated lesson clocks at 720p."""

from actions import ACTIONS
from drawing import DARK, GOLD, INK, LINE, MUTED, PALE, PAPER, TEAL, WHITE, Drawing
from edition import HERE, clock
from motion_design import AMBER, MINT, band, cable, card, edge, mark, move_pill, tag
from terminal_media import replay

SURFACE = "FDFBF5"
SOFT = "EDF1E7"
ARRAY_LABELS = {
    36: ("Filename", "Filename", "Result"),
    85: ("Capture", "Forward", "Assemble"),
    113: ("Last stage", "Rightmost failure", "All stages"),
    187: ("Indexed", "Indexed", "Keyed"),
    235: ("Row 1", "Row 2", "Row 3"),
    330: ("Script", "Name", "Argument"),
}


def header(d, chapter):
    a, b = 0, chapter["duration_ms"]
    d.rect(a, b, 0, 0, 1280, 82, DARK)
    d.rect(a, b, 0, 0, 1280, 5, TEAL)
    d.text(a, b, 65, 27, "Bash field guide", 27, "bold", WHITE, 350)
    d.text(
        a,
        b,
        1214,
        32,
        f"{chapter['number']:02}   /   {chapter['title']}",
        22,
        "sans",
        MINT,
        782,
        align=9,
    )


def main_title(d, a, b, title):
    d.text(a, b, 66, 105, title, 54, "serif", INK, 1148, enter=11)


def example(d, a, b, command):
    d.rounded(a, b, 65, 188, 1150, 79, DARK, 2, 12)
    d.rounded(a, b, 65, 188, 10, 79, GOLD, 3, 5)
    d.text(a, b, 90, 210, command, 32, "mono", WHITE, 1100, enter=8)


def lesson_footer(d, a, b, step, detail):
    label, value = detail
    d.rounded(a, b, 65, 561, 1151, 76, DARK, 2, 12)
    for i in range(3):
        x = 91 + i * 29
        due = GOLD if i == step else "709388"
        d.rounded(a, b, x, 596, 19, 6, due, 4, 3)
    d.text(a, b, 195, 576, label, 24, "bold", MINT, 370, enter=9)
    d.text(a, b, 195, 604, value, 22, "sans", WHITE, 971, enter=9)


def flow(d, a, b, i, board):
    if board["kind"] == "array":
        labels = ARRAY_LABELS[board["cues"][0]]
        for j, (label, value) in enumerate(board["steps"]):
            x = 83 + 377 * j
            active = j == i
            card(d, a, b, x, 368, 360, 140, active)
            d.text(
                a,
                b,
                x + 16,
                330,
                labels[j],
                22,
                "mono",
                TEAL if active else MUTED,
                324,
                enter=11 if active else 0,
            )
            d.text(
                a,
                b,
                x + 16,
                384,
                label,
                29,
                "bold",
                WHITE if active else INK,
                322,
                enter=16 if active else 0,
            )
            d.text(
                a,
                b,
                x + 16,
                437,
                value,
                23,
                "sans",
                MINT if active else MUTED,
                326,
                2,
                enter=18 if active else 0,
            )
            if active:
                band(d, a, b, x + 16, 411, 314, 4, GOLD)
        return
    for j, (label, value) in enumerate(board["steps"]):
        x = 83 + 392 * j
        active = j == i
        card(d, a, b, x, 348, 322, 156, active)
        d.text(
            a,
            b,
            x + 18,
            370,
            label,
            30,
            "bold",
            WHITE if active else INK,
            284,
            2,
            enter=17 if active else 0,
        )
        d.text(
            a,
            b,
            x + 18,
            434,
            value,
            23,
            "sans",
            MINT if active else MUTED,
            287,
            2,
            enter=15 if active else 0,
        )
        if j < 2:
            edge(d, a, b, (x + 328, 425), (x + 385, 425), j + 1 == i, weight=5)
    # The same value travels from the previous stage to the newly active one.
    y = 522
    x = 244 + 392 * i
    d.line(a, b, 244, y, 1028, y, LINE, 4, 2)
    if i:
        mark(d, a, b, cable((x - 392, y), (x, y)), TEAL, duration=1150)
    else:
        band(d, a, b, 194, y - 2, 100, 4, TEAL, duration=770)
    d.dot(a, b, x, y, 6, GOLD, 5)


def conditions(d, a, b, i, board):
    card(d, a, b, 84, 369, 225, 94, True)
    d.text(a, b, 197, 402, "Choose", 29, "bold", WHITE, 205, align=8)
    for j, (label, value) in enumerate(board["steps"]):
        y = 319 + 71 * j
        active = j == i
        edge(d, a, b, (314, 416), (513, y + 28), active)
        card(d, a, b, 521, y, 664, 56, active)
        d.text(
            a,
            b,
            538,
            y + 12,
            label,
            25,
            "bold",
            WHITE if active else INK,
            280,
            enter=12 if active else 0,
        )
        d.text(
            a,
            b,
            833,
            y + 13,
            value,
            23,
            "sans",
            MINT if active else MUTED,
            335,
            enter=9 if active else 0,
        )


def comparison(d, a, b, i, board):
    for j, (label, value) in enumerate(board["steps"]):
        y = 315 + 74 * j
        active = i == j
        card(d, a, b, 82, y, 1115, 62, active)
        if active:
            band(d, a, b, 102, y + 53, 1073, 3, TEAL, duration=700, z=4)
        d.text(
            a,
            b,
            104,
            y + 13,
            label,
            26,
            "bold",
            WHITE if active else INK,
            362,
            enter=10 if active else 0,
        )
        d.text(
            a,
            b,
            491,
            y + 14,
            value,
            25,
            "sans",
            MINT if active else MUTED,
            682,
            enter=10 if active else 0,
        )


def channels(d, a, b, i, board):
    for j, (label, value) in enumerate(board["steps"]):
        y = 313 + 74 * j
        active = i == j
        card(d, a, b, 84, y, 245, 61, active)
        d.text(
            a,
            b,
            105,
            y + 14,
            label,
            25,
            "bold",
            WHITE if active else INK,
            201,
            enter=9 if active else 0,
        )
        edge(
            d,
            a,
            b,
            (337, y + 31),
            (560, y + 31),
            active,
            color=TEAL if j != 2 else "9B452D",
        )
        card(d, a, b, 567, y, 629, 61, active)
        d.text(
            a,
            b,
            586,
            y + 14,
            value,
            25,
            "sans",
            MINT if active else MUTED,
            593,
            enter=9 if active else 0,
        )


def example_terminal(d, a, b, i, board):
    d.rounded(a, b, 82, 312, 1116, 217, DARK, 2, radius=12)
    for j, (label, value) in enumerate(board["steps"][: i + 1]):
        y = 339 + j * 57
        active = i == j
        d.text(a, b, 107, y, "›", 30, "mono", GOLD, 44)
        d.text(a, b, 143, y, label, 26, "mono", WHITE, 332, enter=9 if active else 0)
        d.text(
            a,
            b,
            487,
            y + 1,
            value,
            25,
            "mono",
            MINT if active else "ABCBC1",
            673,
            enter=14 if active else 0,
        )
        if active:
            band(d, a, b, 119, y + 34, 1040, 3, TEAL, duration=720)


def state(d, a, b, i, board):
    y = 383
    for j, (label, value) in enumerate(board["steps"]):
        x = 247 + 393 * j
        if j < 2:
            edge(d, a, b, (x + 21, y), (x + 373, y), j + 1 == i)
        d.dot(a, b, x, y, 17, TEAL if j <= i else LINE, 4)
        if j == i:
            d.dot(a, b, x, y, 7, GOLD, 5)
        d.text(
            a,
            b,
            x,
            y + 38,
            label,
            28,
            "bold",
            INK,
            321,
            2,
            align=8,
            enter=11 if j == i else 0,
        )
        d.text(
            a,
            b,
            x,
            y + 88,
            value,
            23,
            "sans",
            MUTED,
            330,
            2,
            align=8,
            enter=10 if j == i else 0,
        )
    if i == 0:
        band(d, a, b, 213, y - 39, 68, 4, TEAL)


def paths(d, a, b, i, board):
    for j, name in enumerate(("/", "home", "lee", "notes", "May notes")):
        x = 84 + 226 * j
        d.pill(a, b, x, 401, 208, name, j == (3, 4, 2)[i])
        if j < 4:
            edge(d, a, b, (x + 209, 423), (x + 225, 423), j + 1 == (3, 4, 2)[i])
    titles = (
        "Working directory: /home/lee/notes",
        "Relative name: start inside notes",
        "Home: /home/lee",
    )
    d.text(a, b, 84, 334, titles[i], 28, "sans", MUTED, 1100, enter=15)
    coords = (84 + 226 * (3, 4, 2)[i] + 104, 442)
    base = (84 + 226 * (2, 3, 3)[i] + 104, 442)
    mark(d, a, b, cable(base, coords), GOLD, duration=min(900, (b - a) * 0.48))


def options(d, a, b, i, board):
    entries = ("-v", "--", "north west", '""', "-dash")
    for j, name in enumerate(entries):
        x = 179 + j * 228
        destination = x - 456 if j >= 2 else x
        if i == 1:
            until = min(a + 1060, b)
            y = 425 if j >= 2 else 359
            move_pill(
                d,
                a,
                until,
                (x, 425),
                (destination, y),
                203,
                name,
                AMBER if j < 2 else MINT,
            )
            if j >= 2:
                tag(d, until, b, destination, y, name, MINT, min_width=203)
        elif i == 0 or j >= 2:
            tag(
                d,
                a,
                b,
                x if i == 0 else destination,
                425,
                name,
                AMBER if i == 0 and j < 2 else MINT,
                min_width=203,
            )
    d.text(a, b, 83, 328, "Positional arguments", 26, "bold", MUTED, 1000)


def empty(d, a, b, i, board):
    source = ('"$x"', "$x", 'set -- ""')[i]
    result = ("empty string", None, "one argument")[i]
    d.pill(a, b, 84, 402, 310, source, True)
    d.rounded(a, b, 757, 391, 423, 67, PALE, 2)
    edge(d, a, b, (409, 424), (738, 424), True)
    end = min(b, a + 930)
    if result:
        move_pill(d, a, end, (414, 424), (930, 424), 136, '""', MINT)
    else:
        move_pill(d, a, end, (414, 424), (638, 479), 136, '""', AMBER)
    label = result or "no arguments"
    tag(d, end, b, 969, 424, label, MINT if result else PAPER, min_width=335)


DIAGRAMS = {
    **ACTIONS,
    "flow": flow,
    "array": flow,
    "choice": conditions,
    "compare": comparison,
    "channels": channels,
    "terminal": example_terminal,
    "state": state,
    "paths": paths,
    "options": options,
    "empty": empty,
}


def lessons(d, ch):
    boards = ch["scenes"]
    observations = dict(
        row.split("  ", 1)
        for row in (HERE / "observations.txt").read_text().splitlines()
        if row
    )
    for j, board in enumerate(boards):
        end = boards[j + 1]["ticks"][0] if j + 1 < len(boards) else ch["duration_ms"]
        start = board["ticks"][0]
        main_title(d, start, end, board["title"])
        example(d, start, end, board["example"])
        d.rounded(start, end, 65, 289, 1151, 252, SOFT, 1, radius=14)
        for i, (at, until) in enumerate(
            zip(board["ticks"], board["ticks"][1:] + [end], strict=True)
        ):
            DIAGRAMS[board["kind"]](d, at, until, i, board)
            label, value = board["steps"][i]
            lesson_footer(
                d, at, until, i, (label, observations.get(str(board["cues"][0]), value))
            )


def source_index(d, ch):
    courses = ch["courses"]
    for k, course in enumerate(courses):
        start = course["start"]
        stop = courses[k + 1]["start"] if k + 1 < len(courses) else ch["duration_ms"]
        d.text(
            start, stop, 65, 105, course["title"], 46, "serif", INK, 1149, 2, enter=15
        )
        n = len(course["lessons"])
        mentions = course["mentions"]
        summary = f"{n} {'lessons' if n != 1 else 'lesson'}  ·  {mentions} {'mentions' if mentions != 1 else 'mention'}"
        if course["sense"] != "Shell context":
            summary += "   ·   " + course["sense"]
        d.text(start, stop, 67, 234, summary, 26, "bold", TEAL, 1133)
        first = course["lessons"][0]["start"]
        d.rounded(start, first, 67, 299, 1147, 232, SOFT, 1, 14)
        for j, (x, title) in enumerate(
            ((253, "Course"), (640, "Lesson"), (1026, "Source time"))
        ):
            open_at = start + j * 120
            card(d, open_at, first, x - 153, 375, 307, 81, j == 0)
            d.text(
                open_at,
                first,
                x,
                398,
                title,
                34,
                "bold",
                WHITE if not j else INK,
                277,
                align=8,
                enter=12,
            )
            if j < 2:
                edge(d, open_at, first, (x + 159, 416), (x + 225, 416), True, delay=90)
        for l, lesson in enumerate(course["lessons"]):
            s = lesson["start"]
            at = lesson["at"]
            end = course["lessons"][l + 1]["start"] if l + 1 < n else stop
            d.rounded(s, end, 65, 283, 1149, 96, DARK, 2, 12)
            d.text(
                s, end, 86, 302, lesson["title"], 35, "bold", WHITE, 1107, 2, enter=13
            )
            times = lesson["times"]
            d.text(
                s,
                end,
                74,
                416,
                "Position in the source lesson",
                26,
                "bold",
                MUTED,
                1110,
            )
            final = max(t["time"] for t in times)
            scale = max(60, ((final + 59) // 60) * 60)
            x0, x1, y = 89, 1189, 486
            d.rounded(s, end, x0, y - 3, x1 - x0, 6, LINE, 2, 3)
            d.text(s, end, x0, 503, "0:00", 21, "mono", MUTED, 110)
            d.text(
                s, end, x1, 503, clock(scale * 1000), 21, "mono", MUTED, 110, align=9
            )
            band(
                d, at, end, x0, y - 3, (x1 - x0) * final / scale, 6, TEAL, duration=620
            )
            hold = min(end, at + 670)
            for t in times:
                x = round(x0 + (x1 - x0) * t["time"] / scale)
                d.dot(s, end, x, y, 8, TEAL, 4)
                d.dot(at, hold, x, y - 32, 8, GOLD, 6, (x, y, hold - at))
                d.dot(hold, end, x, y, 5, GOLD, 5)
            gap = 13
            width = (1148 - (len(times) - 1) * gap) // len(times)
            for j, t in enumerate(times):
                x = 66 + j * (width + gap)
                label = clock(t["time"] * 1000) + (
                    f" ×{t['count']}" if t["count"] > 1 else ""
                )
                d.pill(s, at, x, 558, width, label)
                d.pill(at, end, x, 558, width, label, True)


def draw(ch, path):
    d = Drawing()
    header(d, ch)
    if ch["courses"]:
        source_index(d, ch)
    else:
        lessons(d, ch)
    for f in ch["figures"]:
        title = (
            f"From the source lesson   ·   {f['title']}   ·   {clock(f['time'] * 1000)}"
        )
        d.text(f["start"], f["end"], 65, 664, title, 22, "sans", MUTED, 1150)
    replay(d, ch)
    d.save(path)
    return d.frame_spans
