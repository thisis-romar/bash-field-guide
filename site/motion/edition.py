"""Join the authored boards and source index to the released SpeechKit cue clock."""

import json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(path):
    return json.loads(path.read_text())


def millis(stamp):
    h, m, s = stamp.split(":")
    seconds, tail = s.split(".")
    return (3600 * int(h) + 60 * int(m) + int(seconds)) * 1000 + int(tail)


def stamp(ms):
    s, fraction = divmod(ms, 1000)
    minutes, seconds = divmod(s, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{fraction:03}"


def clock(ms):
    seconds = ms // 1000
    return f"{seconds // 60}:{seconds % 60:02}"


def drawing_boards():
    rows = []
    for line in (HERE / "lessons.txt").read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        times, kind, title, example, *steps = line.split(" |~| ")
        ticks = list(map(int, times.split(",")))
        labels = [s.split(" :: ", 1) for s in steps]
        if (
            len(ticks) != 3
            or ticks != sorted(set(ticks))
            or len(labels) != 3
            or any(len(s) != 2 for s in labels)
        ):
            raise ValueError(f"Invalid visual states in {title}")
        rows.append(
            {
                "cues": ticks,
                "kind": kind,
                "title": title,
                "example": example,
                "steps": labels,
            }
        )
    return rows


def source_blocks(mentions):
    by_lesson = defaultdict(list)
    for row in mentions:
        by_lesson[row["course_slug"], row["lesson_slug"]].append(row)
    return by_lesson


def citations(rows):
    counts = Counter(r["caption_start_seconds"] for r in rows)
    first = rows[0]
    prefix = f"https://www.linkedin.com/learning/{first['course_slug']}/{first['lesson_slug']}?seekTo="
    return [{"time": s, "count": n, "url": prefix + str(s)} for s, n in counts.items()]


def prepare(public):
    edition = load(public / "bash-edition.json")
    mentions = load(public / "bash-mentions.json")["mentions"]
    by_id = {r["id"]: r for r in mentions}
    by_lesson = source_blocks(mentions)
    display_counts = Counter({m["course_slug"]: m["course"] for m in mentions}.values())
    mapping = load(HERE / "sources.json")
    boards = drawing_boards()
    figs = load(HERE.parent / "figures.json")
    raw = {}
    for block in (public / "bash-captions.vtt").read_text().strip().split("\n\n")[1:]:
        n, interval, text = block.split("\n", 2)
        a, b = interval.split(" --> ")
        raw[int(n)] = (millis(a), millis(b), text)
    used_lessons = set()
    used_cues = set()
    chapters = []
    for source in edition["chapters"]:
        n = source["number"]
        start = round(source["start_seconds"] * 1000)
        end = round(source["end_seconds"] * 1000)
        cues = {
            i: (a - start, b - start, text)
            for i, (a, b, text) in raw.items()
            if start <= a < end
        }
        if (
            not cues
            or min(cues.values())[0] > 1
            or max(b for a, b, s in cues.values()) > end - start
        ):
            raise ValueError(f"Invalid chapter clock {n}")
        used_cues.update(cues)

        starts = {i: value[0] for i, value in cues.items()}
        t = starts.__getitem__

        ch = {
            "number": n,
            "title": source["title"],
            "duration_ms": end - start,
            "audio": source["audio"],
            "cue_count": len(cues),
            "original_samples": round(
                (source["end_seconds"] - source["start_seconds"]) * 22050
            ),
            "figures": [],
            "lessons": [],
            "courses": [],
            "scenes": [],
        }
        chapter_figures = [f for f in figs if f["chapter"] == n]
        first_illustrated = {f["narration_cues"][0] for f in chapter_figures}
        for f in chapter_figures:
            a, b = f["narration_cues"]
            ch["figures"].append(
                {
                    "title": f["title"],
                    "id": f["id"],
                    "image": f["image"],
                    "alt": f["alt"],
                    "crop": f.get("crop"),
                    "course": f["course"],
                    "lesson": f["lesson"],
                    "url": f["source_url"],
                    "time": f["source_second"],
                    "start": t(a),
                    "end": t(b + 1) if b + 1 in first_illustrated else cues[b][1],
                }
            )
        if n <= edition["teaching_chapters"]:
            for board in (b for b in boards if b["cues"][0] in cues):
                ch["scenes"].append({**board, "ticks": [t(i) for i in board["cues"]]})
            if ch["scenes"][0]["ticks"][0] > 1:
                raise ValueError(f"Missing opening scene in chapter {n}")
            note_ids = mapping["lesson_references"][n - 1]
            for i in note_ids:
                m = by_id[i]
                ch["lessons"].append(
                    dict(course=m["course"], title=m["lesson"], **citations([m])[0])
                )
        else:
            for course in mapping["index"][str(n)]:
                slug = course["course"]
                entry = {"slug": slug, "start": t(course["cue"]), "lessons": []}
                for lesson, first, at in course["lessons"]:
                    group = by_lesson[slug, lesson]
                    if (
                        not group
                        or first > at
                        or (entry["lessons"] and t(first) <= entry["lessons"][-1]["at"])
                    ):
                        raise ValueError(f"Invalid lesson cue for {slug}/{lesson}")
                    entry["title"] = group[0]["course"]
                    entry["sense"] = group[0]["sense"]
                    entry["lessons"].append(
                        {
                            "title": group[0]["lesson"],
                            "start": t(first),
                            "at": t(at),
                            "times": citations(group),
                        }
                    )
                    used_lessons.add((slug, lesson))
                if display_counts[entry["title"]] > 1:
                    entry["title"] += ", course edition " + slug.rsplit("-", 1)[-1]
                entry["mentions"] = sum(
                    x["count"] for lesson in entry["lessons"] for x in lesson["times"]
                )
                ch["courses"].append(entry)
        ch["captions"] = cues
        chapters.append(ch)
    if (
        used_cues != set(raw)
        or used_lessons != set(by_lesson)
        or sum(c["cue_count"] for c in chapters) != len(raw)
    ):
        raise ValueError("The recording or the full lesson inventory is not covered")
    if __package__:
        from .terminal_film import adapt
    else:
        from terminal_film import adapt
    return adapt(chapters, public)


def write_captions(path, chapter):
    lines = ["WEBVTT", ""]
    for a, b, words in chapter["captions"].values():
        lines.extend([f"{stamp(a)} --> {stamp(b)}", words, ""])
    path.write_text("\n".join(lines) + "\n")
