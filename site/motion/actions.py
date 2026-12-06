"""Animate the values, file descriptors and jobs that change in the lesson."""

from drawing import DARK, GOLD, INK, LINE, MUTED, PALE, RUST, TEAL, WHITE, easing
from motion_design import (
    AMBER,
    MINT,
    band,
    cable,
    card,
    edge,
    mark,
    move_pill,
    stroke,
    tag,
)


def redirections(d, a, b, step, board):
    """Apply each redirection left to right. File descriptor 2 copies the current target of 1."""
    ports = ((306, 363), (306, 463))
    style = ((TEAL, MINT, "row"), (RUST, AMBER, "warning"))
    for y, name, (_, light, _) in zip(
        (363, 463), ("1  stdout", "2  stderr"), style, strict=True
    ):
        d.rounded(a, b, 67, y - 35, 235, 70, light, 3, radius=14)
        d.text(a, b, 187, y - 17, name, 30, "mono", INK, 220, z=6, align=8)
    for y, label in zip((363, 463), ("Terminal", "log"), strict=True):
        card(d, a, b, 973, y - 35, 238, 70, y == 463 and step > 0)
        d.text(
            a,
            b,
            1092,
            y - 17,
            label,
            30,
            "bold",
            WHITE if y == 463 and step > 0 else INK,
            222,
            align=8,
        )

    order = ((">log", "2>&1"), ("2>&1", ">log"))
    # Leave the narration enough time to explain each operator even in the shortest beat.
    second = min(1100, (b - a) * 0.27)
    travel = min(650, (b - a) * 0.18)
    updates = ({}, {0: 0, 1: second}, {0: second})[step]
    for port, (color, light, packet) in enumerate(style):
        change = updates.get(port)
        offset = -9 if port == 0 else 9
        old = (969, 363 + offset)
        new = (969, 463 + offset) if change is not None else old
        if change is not None:
            start = a + change
            settle = min(b, start + travel)
            d.frames(start, settle)
            stroke(d, a, start, cable(ports[port], old), color, 5, 4, True)
            for k in range(14):
                f = easing("travel", (k + 1) / 14)
                endpoint = (new[0], old[1] + (new[1] - old[1]) * f)
                stroke(
                    d,
                    start + (settle - start) * k / 14,
                    start + (settle - start) * (k + 1) / 14,
                    cable(ports[port], endpoint),
                    color,
                    5,
                    4,
                    True,
                )
        else:
            settle = a
        path = cable(ports[port], new)
        stroke(d, settle, b, path, color, 5, 4, True)
        flow_at = a + second + travel + 90 if step else a + 240
        mark(
            d,
            flow_at,
            b,
            path,
            light,
            delay=port * 170,
            duration=min(1180, (b - a) * 0.37),
            label=packet,
        )

    if step:
        one, two = order[step - 1]
        tag(d, a, a + second, 502, 309, one, GOLD)
        tag(d, a + second, b, 502, 309, one, fill=DARK)
        tag(d, a, a + second, 770, 309, two, PALE)
        tag(d, a + second, b, 770, 309, two, GOLD)
        d.line(a, b, 572, 309, 694, 309, LINE, 3, 3)


def argv(d, a, b, step, board):
    variants = (("'$x'", ("$x",)), ('"$x"', ("May notes",)), ("$x", ("May", "notes")))
    source, words = variants[step]
    d.text(a, b, 86, 343, "Source expression", 27, "bold", MUTED, 400)
    d.text(a, b, 654, 343, "Arguments received", 27, "bold", MUTED, 522)
    d.pill(a, b, 86, 402, 300, source, True)
    split = step == 2
    x_positions = (774, 1058) if split else (774,)
    for j, (word, x) in enumerate(zip(words, x_positions, strict=True)):
        d.rounded(a, b, x - 124, 400, 249, 49, PALE, 3, radius=11)
        flight = min(980, (b - a) * 0.45)
        delay = min(j * 130, (b - a) * 0.10)
        until = min(b, a + delay + flight)
        move_pill(
            d,
            a + delay,
            until,
            (388, 426),
            (x, 426),
            min(228, 35 + len(word) * 16),
            word,
            MINT if not j else AMBER,
            arch=-43 if not j else 40,
        )
        d.pill(until, b, x - 124, 402, 249, word, True)
    edge(d, a, b, (392, 426), (639, 426), True)


def sortable(d, a, b, step, board):
    y = 423
    slots = (230, 640, 1049)
    edge_y = y + 58
    for x in slots:
        d.rounded(a, b, x - 151, y - 24, 302, 48, PALE, 2, radius=9)
    if step == 0:
        for j, (name, x) in enumerate(zip(("api", "web", "api"), slots, strict=True)):
            start = a + j * 90
            move_pill(
                d,
                start,
                min(start + 490, b),
                (x - 43, y + 28),
                (x, y),
                236,
                name,
                MINT if name == "api" else AMBER,
            )
            tag(
                d,
                min(start + 490, b),
                b,
                x,
                y,
                name,
                MINT if name == "api" else AMBER,
                min_width=236,
            )
    elif step == 1:
        stop = min(b, a + 1250)
        tag(d, a, b, slots[0], y, "api", MINT, min_width=236)
        move_pill(d, a, stop, (slots[2], y), (slots[1], y), 236, "api", MINT, arch=-65)
        move_pill(d, a, stop, (slots[1], y), (slots[2], y), 236, "web", AMBER, arch=65)
        tag(d, stop, b, slots[1], y, "api", MINT, min_width=236)
        tag(d, stop, b, slots[2], y, "web", AMBER, min_width=236)
        band(d, stop, b, slots[0] - 112, edge_y, slots[1] - slots[0] + 224, 6, TEAL)
    else:
        stop = min(b, a + 950)
        move_pill(d, a, stop, (slots[0], y), (430, y), 236, "api", MINT, arch=-41)
        move_pill(d, a, stop, (slots[1], y), (430, y), 236, "api", MINT, arch=41)
        move_pill(d, a, stop, (slots[2], y), (871, y), 236, "web", AMBER)
        tag(d, stop, b, 430, y, "2 api", MINT, min_width=236)
        tag(d, stop, b, 871, y, "1 web", AMBER, min_width=236)


def worker_lanes(d, a, b, step, board):
    x0, x1 = 252, 1178
    finish_a, finish_b = 924, 633
    for y, label in ((378, "Slot 1"), (473, "Slot 2")):
        d.text(a, b, 82, y - 16, label, 30, "bold", INK, 165)
        d.rounded(a, b, x0, y - 22, x1 - x0, 44, PALE, 2)
    d.rounded(a, b, x0, 356, finish_a - x0, 44, DARK, 3)
    tag(d, a, b, x0 + 42, 378, "A", fill=DARK, z=5)
    if step <= 1:
        mark(d, a, b, cable((x0 + 85, 378), (finish_a - 17, 378)), MINT, duration=1450)
    if step >= 1:
        d.rounded(a, b, x0, 451, finish_b - x0, 44, TEAL, 3)
        tag(d, a, b, x0 + 42, 473, "B", fill=DARK, z=5)
        if step == 1:
            mark(
                d,
                a,
                b,
                cable((x0 + 85, 473), (finish_b - 17, 473)),
                GOLD,
                duration=1200,
            )
    if step != 2:
        return
    first = min(740, (b - a) * 0.26)
    if board["cues"][0] == 393:
        move_pill(d, a, a + first, (784, 319), (finish_b + 48, 473), 84, "C", GOLD)
        band(d, a + first, b, finish_b + 10, 451, 466, 44, TEAL, duration=1120)
        tag(d, a + first, b, finish_b + 53, 473, "C", fill=DARK, z=5)
        mark(
            d,
            a + first,
            b,
            cable((finish_b + 102, 473), (finish_b + 461, 473)),
            GOLD,
            duration=1160,
        )
    else:
        for k, (x, y, name) in enumerate(
            ((finish_b, 473, "B finished"), (finish_a, 378, "A finished"))
        ):
            t = a + first * k
            tag(d, t, b, x + 103, y, name, GOLD if not k else MINT)
            mark(d, t, b, cable((x - 65, y), (x + 18, y)), GOLD, duration=460)


def counter_values(d, a, b, step, board):
    tokens = ("ok", "fail", "ok")
    before = ((0, 0), (1, 0), (1, 1))
    after = ((1, 0), (1, 1), (2, 1))
    selected = (0, 1, 0)[step]
    begin = (159 + 164 * step, 392)
    finish = (859, 365 + 111 * selected)
    for j, name in enumerate(tokens):
        if j != step:
            tag(d, a, b, 159 + 164 * j, 392, name, PALE, z=5, min_width=127)
    change = min(b, a + 1340)
    move_pill(
        d,
        a,
        change,
        begin,
        (finish[0] - 30, finish[1]),
        106,
        tokens[step],
        MINT if not selected else AMBER,
    )
    for j, name in enumerate(("ok", "fail")):
        y = 365 + 111 * j
        card(d, a, b, 863, y - 34, 300, 68, j == selected)
        color = WHITE if j == selected else INK
        d.text(
            a,
            change,
            901,
            y - 16,
            f"{name} = {before[step][j]}",
            31,
            "mono",
            color,
            242,
        )
        d.text(
            change,
            b,
            901,
            y - 16,
            f"{name} = {after[step][j]}",
            31,
            "mono",
            color,
            242,
            enter=14 if j == selected else 0,
        )
    d.text(a, b, 863, 300, "Report counters", 27, "bold", MUTED, 302)


def publication(d, a, b, step, board):
    success = board["kind"] == "rename"
    d.text(a, b, 83, 332, "Staging file", 27, "bold", MUTED, 370)
    d.text(a, b, 787, 332, "Published path", 27, "bold", MUTED, 400)
    stage = (
        ("new · validated", "path removed", "path absent")
        if success
        else ("not created", "partial data", "discarded")
    )
    moving = step == 1 and success
    cut = min(b, a + min(1400, (b - a) * 0.49)) if moving else a
    d.pill(a, cut, 84, 393, 351, stage[0])
    d.pill(cut, b, 84, 393, 351, stage[step])
    d.pill(a, cut, 790, 393, 380, "old report", True)
    d.pill(
        cut,
        b,
        790,
        393,
        380,
        ("old report" if step == 0 else "new report") if success else "known good",
        True,
    )
    if moving:
        edge(d, a, b, (451, 415), (774, 415), True)
        move_pill(d, a, cut, (270, 451), (974, 415), 198, "new report", MINT, arch=60)
    elif not success and step:
        edge(d, a, b, (451, 415), (646, 415), True, color=RUST)
        d.line(a, b, 654, 400, 680, 430, RUST, 6, 7)
        d.line(a, b, 654, 430, 680, 400, RUST, 6, 7)
    if success:
        d.text(
            a, b, 85, 498, "Same directory, same filesystem", 25, "sans", MUTED, 1080
        )


def isolated_scope(d, a, b, step, board):
    for x, y, label in ((85, 386, "Parent shell"), (751, 386, "Loop shell")):
        d.text(a, b, x, y - 62, label, 29, "bold", MUTED, 412)
    d.pill(a, b, 85, 387, 400, ("count = 1", "count = 0", "count = 0")[step], True)
    present = min(b, a + 1050) if step == 1 else a
    d.pill(
        present,
        b,
        751,
        387,
        424,
        ("same shell", "copy: count = 1", "child has exited")[step],
        step == 1,
    )
    if step == 1:
        edge(d, a, b, (498, 409), (740, 409), True)
        move_pill(
            d, a, present, (496, 409), (952, 409), 162, "count = 0", MINT, arch=31
        )


def loop_values(d, a, b, step, board):
    d.text(a, b, 83, 326, "Input", 27, "bold", MUTED, 290)
    d.text(a, b, 833, 326, "Loop variable", 27, "bold", MUTED, 360)
    records = ("May", "June") if step < 2 else ("line 1", "line 2")
    for j, value in enumerate(records):
        tag(d, a, b, 185 + 235 * j, 419, value, PALE, min_width=191)
    if step:
        span = min(1260, (b - a) * 0.24)
        until = min(b, a + span)
        edge(d, a, b, (551, 427), (819, 418), True, kind="vertical")
        move_pill(d, a, until, (185, 419), (980, 419), 181, records[0], MINT, arch=60)
        next_round = min(b, a + (b - a) * 0.55, a + 3250)
        done = min(b, next_round + span)
        d.pill(until, done, 834, 397, 309, records[0], True)
        move_pill(
            d, next_round, done, (420, 419), (980, 419), 181, records[1], AMBER, arch=61
        )
        d.pill(done, b, 834, 397, 309, records[1], True)
    else:
        d.pill(a, b, 834, 397, 309, "choose loop", True)


def remove_text(d, a, b, step, board):
    y = 421
    d.text(a, b, 83, 327, "Input pathname", 27, "bold", MUTED, 437)
    d.rounded(a, b, 76, 386, 1128, 64, PALE, 2)
    if step == 2:
        rest = (("May notes", 112, 420, False), (".csv", 543, 210, True))
    else:
        rest = (
            ("reports/", 80, 300, True),
            ("May notes", 390, 420, False),
            (".csv", 821, 210, False),
        )
    for label, x, w, drop in rest:
        if drop:
            move_pill(
                d,
                a,
                min(b, a + 870),
                (x + w / 2, y),
                (x + w / 2, y + 69),
                w,
                label,
                AMBER,
            )
        else:
            new_x = x if step == 2 else x - 275
            stop = min(b, a + 1010)
            move_pill(d, a, stop, (x + w / 2, y), (new_x + w / 2, y), w, label, MINT)
            tag(d, stop, b, new_x + w / 2, y, label, MINT, min_width=w)


def captures(d, a, b, step, board):
    labels = ("api", "-", "42")
    slots = ((278, 360), (621, 164), (879, 290))
    title = ("Full match", "First parenthesized group", "Second parenthesized group")[
        step
    ]
    d.text(a, b, 82, 326, title, 29, "bold", MUTED, 880)
    for idx, (x, w) in enumerate(slots):
        active = step == 0 or idx == (0 if step == 1 else 2)
        tag(d, a, b, x, 422, labels[idx], MINT if active else PALE, min_width=w)
    low, high = ((78, 1024), (98, 458), (734, 1024))[step]
    band(d, a, b, low, 478, high - low, 5, TEAL, duration=860)
    for x in (low, high):
        d.line(a, b, x, 463, x, 481, TEAL, 4, 4)


ACTIONS = {
    "counts": counter_values,
    "fdmap": redirections,
    "loops": loop_values,
    "preserve": publication,
    "regex": captures,
    "rename": publication,
    "scope": isolated_scope,
    "sorting": sortable,
    "substring": remove_text,
    "words": argv,
    "workers": worker_lanes,
}
