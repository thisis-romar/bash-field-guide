"""Teaching diagrams and the animated source index, laid out for 720p."""

from drawing import (
    DARK,
    GOLD,
    INK,
    LINE,
    MUTED,
    PALE,
    PAPER,
    RUST,
    TEAL,
    WHITE,
    Drawing,
)
from edition import HERE, clock


def header(d, c):
    a, b = 0, c["duration_ms"]
    d.rect(a, b, 64, 36, 9, 31, TEAL)
    d.text(a, b, 86, 35, "Bash field guide", 27, "bold", width=350)
    d.text(
        a,
        b,
        1216,
        41,
        f"{c['number']:02}   /   {c['title']}",
        22,
        "sans",
        MUTED,
        760,
        align=9,
    )
    d.rect(a, b, 64, 79, 1152, 2, LINE)


def main_title(d, a, b, text):
    d.text(a, b, 64, 105, text, 53, "serif", INK, 1150, 1, fade=160)


def example(d, a, b, txt):
    d.rect(a, b, 64, 192, 1152, 84, DARK)
    d.rect(a, b, 64, 192, 7, 84, GOLD, 2)
    d.text(a, b, 90, 215, txt, 33, "mono", WHITE, 1090)


def readout(d, a, b, label, value):
    d.rect(a, b, 64, 562, 1152, 72, PALE)
    d.rect(a, b, 64, 562, 6, 72, TEAL, 2)
    d.text(a, b, 87, 581, label, 27, "bold", TEAL, 314)
    d.text(a, b, 415, 578, value, 32, "sans", INK, 778)


def trace(d, a, b, i, steps, kind, opening):
    # Different grammars have different geometry: parallel lanes, a fork, or a chain.
    if kind in ("flow", "array"):
        for j, (label, value) in enumerate(steps):
            x = 66 + 405 * j if kind == "flow" else 78 + 375 * j
            w = 325 if kind == "flow" else 372
            y = 350 if kind == "flow" else 370
            active = j == i
            fill = DARK if active else PALE
            d.rect(a, b, x, y, w, 118, fill, 2)
            if kind == "array":
                d.rect(a, b, x, y - 32, w, 30, LINE, 1)
                headers = {
                    36: ("Filename", "Filename", "Result"),
                    85: ("Capture", "Forward", "Assemble"),
                    113: ("Last stage", "Rightmost failure", "All stages"),
                    187: ("Indexed", "Indexed", "Keyed"),
                    235: ("Row 1", "Row 2", "Row 3"),
                    330: ("Script", "Name", "Argument"),
                }
                d.text(
                    a, b, x + 14, y - 29, headers[opening][j], 20, "mono", INK, w - 24
                )
            d.text(
                a,
                b,
                x + 18,
                y + 13,
                label,
                30,
                "bold",
                WHITE if active else INK,
                w - 34,
                2,
            )
            d.text(
                a,
                b,
                x + 18,
                y + 65,
                value,
                24,
                "sans",
                WHITE if active else MUTED,
                w - 35,
                2,
            )
            if kind == "flow" and j < 2:
                d.arrow(a, b, x + w + 5, y + 58, x + 395, y + 58, j + 1 == i)
        if kind == "array":
            x = 78 + 375 * i
            d.dot(a, b, x + 186, 335, 8, GOLD, motion=(x + 186, 355, 310))
    elif kind in ("compare", "channels", "terminal", "choice"):
        if kind == "choice":
            d.rect(a, b, 72, 360, 210, 99, DARK, 2)
            d.text(a, b, 177, 393, "Choose", 31, "bold", WHITE, 180, align=8)
        if kind == "terminal":
            d.rect(a, b, 65, 306, 1150, 221, DARK)
        for j, (label, value) in enumerate(steps):
            y = 326 + j * 64
            active = j == i
            if kind == "choice":
                d.arrow(a, b, 284, 411, 455, y + 21, active)
                d.rect(a, b, 467, y - 3, 740, 53, PALE if active else PAPER)
                d.text(
                    a, b, 485, y + 3, label, 25, "bold", TEAL if active else INK, 242
                )
                d.text(a, b, 740, y + 4, value, 24, "sans", INK, 450)
            elif kind == "terminal":
                if j > i:
                    continue
                d.text(a, b, 93, y, "›", 32, "mono", GOLD, 44)
                d.text(a, b, 135, y + 1, label, 28, "mono", WHITE, 310)
                d.text(
                    a,
                    b,
                    459,
                    y + 2,
                    value,
                    27,
                    "mono",
                    WHITE if active else "AECDC0",
                    726,
                    fade=240 if active else 0,
                )
                if active:
                    d.rect(a, min(b, a + 520), 1190, y + 8, 4, 25, GOLD, 6)
            elif kind == "channels":
                d.text(a, b, 78, y, label, 29, "bold", TEAL if active else INK, 320)
                d.arrow(a, b, 391, y + 20, 602, y + 20, active)
                d.text(a, b, 631, y, value, 29, "sans", INK, 564)
            else:
                d.rect(a, b, 64, y - 5, 1152, 55, PALE if active else PAPER)
                d.rect(a, b, 65, y - 5, 6, 55, TEAL if active else LINE, 2)
                d.text(a, b, 86, y + 2, label, 28, "bold", INK, 335)
                d.text(a, b, 450, y + 2, value, 28, "sans", INK, 737)
    elif kind == "state":
        y = 369
        for j, (label, value) in enumerate(steps):
            x = 226 + j * 412
            if j < 2:
                d.arrow(a, b, x + 20, y, x + 386, y, j + 1 == i)
            d.dot(a, b, x, y, 17, TEAL if j <= i else LINE)
            if j == i:
                d.dot(a, b, x, y, 7, GOLD, 5)
            d.text(a, b, x, y + 39, label, 28, "bold", INK, 330, 2, align=8)
            d.text(a, b, x, y + 93, value, 23, "sans", MUTED, 330, 2, align=8)
    else:
        raise ValueError(f"Unknown drawing {kind}")


def diagrams(d, a, b, i, board):
    kind = board["kind"]
    if kind == "workers":
        x0, x1 = 309, 1162
        for j, label in enumerate(("Slot 1", "Slot 2")):
            y = 350 + j * 78
            d.text(a, b, 80, y - 6, label, 30, "bold", INK, 211)
            d.rect(a, b, x0, y + 6, x1 - x0, 18, LINE)
        is_pool = board["cues"][0] == 393
        finish_a, finish_b = 912, 628
        bars = [(x0, finish_a, 350, "A"), (x0, finish_b, 428, "B")]
        if is_pool and i == 2:
            bars.append((finish_b + 10, 1030, 428, "C"))
        for j, (x, end, y, label) in enumerate(bars[: i + 1]):
            d.rect(a, b, x, y, end - x, 33, DARK if j == 0 else TEAL)
            d.text(a, b, x + 10, y + 2, label, 22, "bold", WHITE, 47, z=5)
            d.dot(
                a, min(b, a + 1150), x + 20, y + 16, 6, GOLD, 6, (end - 10, y + 16, 940)
            )
        if i == 2:
            d.text(
                a,
                b,
                x0,
                495,
                "Completion order   B → A"
                if not is_pool
                else "Slot 2 accepts C as soon as B completes",
                27,
                "mono",
                INK,
                865,
            )
    elif kind == "fdmap":
        for j, label in enumerate(("1   stdout", "2   stderr")):
            y = 330 + j * 124
            d.pill(a, b, 86, y, 275, label, True)
        for j, label in enumerate(("terminal", "log file")):
            d.pill(a, b, 891, 330 + j * 124, 265, label, j == 1 and i > 0)
        targets = ((0, 0), (1, 1), (1, 0))[i]
        for j, target in enumerate(targets):
            y = 353 + j * 124
            d.arrow(a, b, 373, y, 875, 353 + target * 124, True)
    elif kind in ("rename", "preserve"):
        d.text(a, b, 84, 319, "Staging file", 26, "bold", MUTED, 350)
        d.text(a, b, 784, 319, "Published path", 26, "bold", MUTED, 375)
        success = kind == "rename"
        left = (
            ("new · validated", "path removed", "path absent")
            if success
            else ("not created", "partial data", "discarded")
        )[i]
        right = (
            ("old report", "new report", "new report")
            if success
            else ("known good", "known good", "known good")
        )[i]
        d.pill(a, b, 85, 390, 360, left, False)
        d.pill(a, b, 784, 390, 362, right, True)
        if success and i == 1:
            d.arrow(a, b, 461, 412, 760, 412, True)
        if not success and i >= 1:
            d.line(a, b, 505, 412, 622, 412, LINE)
            d.line(a, b, 617, 399, 642, 424, RUST, 5)
            d.line(a, b, 617, 424, 642, 399, RUST, 5)
        d.text(
            a, b, 84, 486, "Same directory, same filesystem", 28, "sans", MUTED, 1050
        )
    elif kind == "words":
        d.pill(a, b, 85, 395, 300, ["'$x'", '"$x"', "$x"][i], True)
        d.arrow(a, b, 407, 416, 609, 416, True)
        outputs = [["$x"], ["May notes"], ["May", "notes"]][i]
        for j, word in enumerate(outputs):
            d.pill(a, b, 632 + j * 276, 395, 247, word, True)
        d.text(a, b, 88, 336, "Source expression", 26, "bold", MUTED, 370)
        d.text(a, b, 632, 336, "Arguments received", 26, "bold", MUTED, 550)
    elif kind == "paths":
        for j, name in enumerate(("/", "home", "lee", "notes", "May notes")):
            x = 74 + j * 230
            d.pill(a, b, x, 396, 192, name, j == (3, 4, 2)[i])
            if j < 4:
                d.arrow(a, b, x + 195, 418, x + 224, 418, j + 1 == (3, 4, 2)[i])
        d.text(
            a,
            b,
            78,
            327,
            (
                "Current directory is /home/lee/notes",
                "A relative name starts inside notes",
                "Home for this example is /home/lee",
            )[i],
            30,
            "sans",
            INK,
        )
    elif kind == "scope":
        for j, label in enumerate(("Parent shell", "Loop environment")):
            d.text(a, b, 83 + j * 630, 331, label, 28, "bold", MUTED, 466)
        d.pill(a, b, 84, 401, 367, ("count = 1", "count = 0", "count = 0")[i], True)
        d.pill(
            a,
            b,
            718,
            401,
            402,
            ("same shell", "copy → count = 1", "child has exited")[i],
        )
        d.arrow(a, b, 466, 423, 690, 423, i == 1)
    elif kind == "loops":
        d.text(a, b, 84, 320, "Input", 27, "bold", MUTED, 290)
        d.text(a, b, 821, 320, "Loop variable", 27, "bold", MUTED, 353)
        values = (["May", "June"], ["May", "June"], ["line 1", "line 2"])[i]
        for j, s in enumerate(values):
            d.pill(a, b, 85 + j * 220, 389, 202, s, j == 0 and i > 0)
        d.arrow(a, b, 537, 411, 793, 411, i > 0)
        d.pill(a, b, 821, 389, 313, ("choose loop", "May", "line 1")[i], True)
        d.text(
            a,
            b,
            85,
            482,
            (
                "Argument vector or delimited stream?",
                "for takes the next existing argument",
                "read takes the next record from a stream",
            )[i],
            27,
            "sans",
            MUTED,
        )
    elif kind == "counts":
        active = i
        vals = [("ok", "1", "0"), ("fail", "1", "1"), ("ok", "2", "1")]
        token, ok, fail = vals[i]
        for j, name in enumerate(("ok", "fail", "ok")):
            d.pill(a, b, 76 + 158 * j, 378, 137, name, j == active)
        d.arrow(a, b, 560, 399, 755, 399, True)
        d.text(a, b, 771, 319, "Counters", 27, "bold", MUTED, 390)
        d.pill(a, b, 778, 368, 185, "ok = " + ok, token == "ok")
        d.pill(a, b, 985, 368, 185, "fail = " + fail, token == "fail")
        d.text(
            a,
            b,
            76,
            475,
            [
                "After reading the first row",
                "After reading the second row",
                "The report is ready to validate",
            ][i],
            28,
            "sans",
            MUTED,
        )
    elif kind == "sorting":
        data = [["api", "web", "api"], ["api", "api", "web"], ["2 api", "1 web"]][i]
        d.text(
            a,
            b,
            78,
            322,
            [
                "Selected service names",
                "Equal names become adjacent",
                "Count each run of equal names",
            ][i],
            30,
            "bold",
            INK,
        )
        for j, item in enumerate(data):
            x = 84 + j * 364
            d.pill(a, b, x, 410, 315, item, True)
        if i == 1:
            d.arrow(a, b, 84 + 2 * 364 + 150, 487, 84 + 364 + 150, 487, True)
    elif kind == "substring":
        d.text(a, b, 82, 320, "Input pathname", 27, "bold", MUTED, 460)
        for j, (name, w, x) in enumerate(
            [("reports/", 260, 80), ("May notes", 330, 346), (".csv", 201, 682)]
        ):
            d.pill(a, b, x, 390, w, name, j in ((1, 2), (1, 2), (1,))[i])
        d.text(
            a,
            b,
            81,
            476,
            [
                "Remove through the first slash   →   May notes.csv",
                "Remove through the final slash   →   May notes.csv",
                "Set name to May notes.csv, then strip .csv   →   May notes",
            ][i],
            27,
            "mono",
            INK,
        )
    elif kind == "regex":
        parts = [("api", 360), ("-", 168), ("42", 280)]
        coords = [87, 462, 645]
        for j, (text, w) in enumerate(parts):
            d.pill(
                a,
                b,
                coords[j],
                387,
                w,
                text,
                i == 0 or (i == 1 and j == 0) or (i == 2 and j == 2),
            )
        left, right = [(87, 925), (87, 447), (645, 925)][i]
        d.line(a, b, left, 462, right, 462, TEAL, 4)
        for x in (left, right):
            d.line(a, b, x, 449, x, 463, TEAL, 4)
        d.text(
            a,
            b,
            85,
            318,
            ["Full match", "First parenthesized group", "Second parenthesized group"][
                i
            ],
            30,
            "bold",
            INK,
        )
    elif kind == "options":
        d.text(a, b, 78, 320, "Positional arguments", 27, "bold", MUTED, 840)
        vals = (
            ["-v", "--", "north west", "", "-dash"]
            if i == 0
            else ["north west", "", "-dash"]
        )
        for j, name in enumerate(vals):
            d.pill(
                a,
                b,
                78 + j * 227,
                393,
                202,
                name if name else '""',
                i == 2 or (i == 0 and j < 2),
            )
        d.text(
            a,
            b,
            78,
            486,
            [
                "getopts consumes the switches and their terminator",
                "Shift removes the consumed slots",
                "Quoted forwarding preserves three remaining arguments",
            ][i],
            28,
            "sans",
            INK,
        )
    elif kind == "empty":
        d.text(
            a,
            b,
            80,
            326,
            [
                "Quoted empty expansion",
                "Unquoted empty expansion",
                "Count the quoted empty value",
            ][i],
            30,
            "bold",
            INK,
        )
        d.pill(a, b, 83, 395, 285, ['"$x"', "$x", 'set -- ""'][i], True)
        d.arrow(a, b, 394, 417, 646, 417, True)
        d.pill(
            a,
            b,
            673,
            395,
            431,
            ["[ empty string ]", "[ no arguments ]", "argc = 1"][i],
            True,
        )
    else:
        trace(d, a, b, i, board["steps"], kind, board["cues"][0])


def lessons(d, ch):
    boards = ch["scenes"]
    observations = dict(
        line.split("  ", 1)
        for line in (HERE / "observations.txt").read_text().splitlines()
        if line
    )
    for j, board in enumerate(boards):
        end = boards[j + 1]["ticks"][0] if j + 1 < len(boards) else ch["duration_ms"]
        a = board["ticks"][0]
        main_title(d, a, end, board["title"])
        example(d, a, end, board["example"])
        for i, (t, until) in enumerate(zip(board["ticks"], board["ticks"][1:] + [end])):
            diagrams(d, t, until, i, board)
            note = observations.get(str(board["cues"][0]))
            if note:
                d.rect(t, until, 64, 562, 1152, 72, PALE)
                d.text(t, until, 85, 581, note, 27, "sans", INK, 1110)
            else:
                readout(d, t, until, *board["steps"][i])


def source_index(d, ch):
    courses = ch["courses"]
    for k, c in enumerate(courses):
        a = c["start"]
        end = courses[k + 1]["start"] if k + 1 < len(courses) else ch["duration_ms"]
        d.text(a, end, 64, 96, c["title"], 47, "serif", INK, 1150, 2, fade=150)
        lesson_count = len(c["lessons"])
        meta = (
            f"{lesson_count} matching lesson"
            + ("s" if lesson_count != 1 else "")
            + f"     /     {c['mentions']} mention"
            + ("s" if c["mentions"] != 1 else "")
        )
        if c["sense"] != "Shell context":
            meta += "     /     " + c["sense"]
        d.text(a, end, 70, 231, meta, 25, "bold", TEAL, 1125)
        first = c["lessons"][0]["start"]
        d.rect(a, first, 67, 299, 1145, 237, PALE)
        d.text(
            a, first, 95, 334, "Course → lesson → source time", 42, "serif", INK, 1075
        )
        d.text(
            a,
            first,
            98,
            421,
            "Each time marks the beginning of a matching caption block.",
            29,
            "sans",
            MUTED,
            1070,
        )
        for l, lesson in enumerate(c["lessons"]):
            s = lesson["start"]
            at = lesson["at"]
            stop = c["lessons"][l + 1]["start"] if l + 1 < lesson_count else end
            d.rect(s, stop, 64, 286, 1152, 90, DARK)
            d.text(
                s, stop, 85, 303, lesson["title"], 35, "bold", WHITE, 1110, 2, fade=120
            )
            times = lesson["times"]
            d.text(
                s,
                stop,
                73,
                406,
                "Position in the source lesson",
                26,
                "bold",
                MUTED,
                1110,
            )
            # Each dot sits on the lesson clock; the right edge is labeled explicitly.
            last = max(x["time"] for x in times)
            scale = max(60, ((last + 59) // 60) * 60)
            x0, x1, y = 90, 1187, 479
            d.line(s, stop, x0, y, x1, y, LINE, 4)
            d.text(s, stop, x0, 491, "0:00", 20, "mono", MUTED, 100)
            d.text(
                s, stop, x1, 491, clock(scale * 1000), 20, "mono", MUTED, 100, align=9
            )
            for tick in times:
                x = round(x0 + (x1 - x0) * tick["time"] / scale)
                d.dot(s, stop, x, y, 8, TEAL)
                d.dot(at, min(stop, at + 820), x, y - 30, 6, GOLD, 6, (x, y, 500))
            gap = 13
            w = (1148 - (len(times) - 1) * gap) // len(times)
            for j, tick in enumerate(times):
                x = 66 + j * (w + gap)
                label = clock(tick["time"] * 1000) + (
                    f" ×{tick['count']}" if tick["count"] > 1 else ""
                )
                d.pill(s, at, x, 560, w, label)
                d.pill(at, stop, x, 560, w, label, True)


def draw(ch, path):
    d = Drawing()
    header(d, ch)
    if ch["courses"]:
        source_index(d, ch)
    else:
        lessons(d, ch)
    for f in ch["figures"]:
        title = f"Figure   /   {f['title']}   ·   source {clock(f['time'] * 1000)}"
        d.text(f["start"], f["end"], 65, 661, title, 22, "sans", MUTED, 1147)
    from terminal_media import replay
    replay(d,ch)
    d.save(path)
