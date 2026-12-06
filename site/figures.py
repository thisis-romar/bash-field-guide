"""Build and validate source figures shared by the guide and transcript."""

import hashlib
import json
import re
import shutil
from collections import defaultdict
from fractions import Fraction
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def milliseconds(stamp):
    clock, _, fraction = stamp.partition(".")
    seconds = 0
    for part in clock.split(":"):
        seconds = seconds * 60 + int(part)
    return seconds * 1000 + int(fraction.ljust(3, "0"))


def narration_timing(public):
    """Resolve the released transcript stamps to the first caption in each passage."""
    blocks = (public / "bash-captions.vtt").read_text().strip().split("\n\n")
    cues, first_in_second = {}, {}
    for block in blocks[1:]:
        number, interval, _ = block.split("\n", 2)
        start, end = map(milliseconds, interval.split(" --> "))
        cues[int(number)] = (start, end)
        first_in_second.setdefault(start // 1000, start)
    transcript = (public / "bash-transcript.txt").read_text()
    stamps = [milliseconds(s) // 1000 for s in re.findall(r"^\[([\d:]+)\] ", transcript, re.M)]
    starts = [first_in_second[s] for s in stamps]
    ends = starts[1:] + [max(end for _, end in cues.values())]
    return cues, dict(zip(stamps, zip(starts, ends), strict=True))


def load_figures(public, chapters, cues, passages):
    rows = json.loads((HERE / "figures.json").read_text())
    mentions = json.loads((public / "bash-mentions.json").read_text())["mentions"]
    lessons = {(m["course_slug"], m["lesson_slug"]) for m in mentions}
    seen = set()
    result = defaultdict(list)
    bounds = {c["number"]: (round(c["start_seconds"] * 1000), round(c["end_seconds"] * 1000))
              for c in chapters}
    for row in rows:
        key = row["id"]
        chapter = row["chapter"]
        if not re.fullmatch(r"[0-9]{2}-[a-z0-9-]+", key) or key in seen:
            raise ValueError(f"Invalid figure ID: {key}")
        seen.add(key)
        first, last = row["narration_cues"]
        start, end = cues[first][0], cues[last][1]
        passage_start, passage_end = passages[row["recording_second"]]
        chapter_start, chapter_end = bounds[chapter]
        if not chapter_start <= passage_start <= start < end <= min(passage_end, chapter_end):
            raise ValueError(f"Narration cues outside the illustrated passage for {key}")
        row["narration_start_ms"], row["narration_end_ms"] = start, end
        if (row["course_slug"], row["lesson_slug"]) not in lessons:
            raise ValueError(f"Uncited source lesson for {key}")
        url = f'https://www.linkedin.com/learning/{row["course_slug"]}/{row["lesson_slug"]}?seekTo={row["source_second"]}'
        if row["source_url"] != url:
            raise ValueError(f"Incorrect lesson timestamp link for {key}")
        if row["image"] != f"figures/{key}.png":
            raise ValueError(f"Invalid image path for {key}")
        path = HERE / row["image"]
        if checksum(path) != row["sha256"]:
            raise ValueError(f"Image checksum mismatch for {key}")
        base = Fraction(*row["time_base"])
        if not row["frame_pts"] * base <= row["source_second"] < row["next_frame_pts"] * base:
            raise ValueError(f"Playback second falls outside the source frame for {key}")
        if "crop" in row:
            x, y, w, h = row["crop"]
            if min(x, y) < 0 or min(w, h) <= 0 or x + w > 100 or y + h > 100:
                raise ValueError(f"Invalid display crop for {key}")
        result[chapter].append(row)
    if set(result) != {c["number"] for c in chapters}:
        raise ValueError("Every published chapter must have an illustration")
    ordered = sorted(rows, key=lambda r: r["narration_start_ms"])
    for previous, following in zip(ordered, ordered[1:]):
        if previous["narration_end_ms"] > following["narration_start_ms"]:
            raise ValueError(f'Overlapping narration cues for {previous["id"]} and {following["id"]}')
        # Hold the image through the breath between consecutive illustrated sentences.
        if (previous["chapter"] == following["chapter"] and
                previous["narration_cues"][1] + 1 == following["narration_cues"][0]):
            previous["narration_end_ms"] = following["narration_start_ms"]
    shutil.copytree(HERE / "figures", public / "figures", dirs_exist_ok=True)
    (public / "figures.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    for name in ("figures.css", "chapter-figures.js", "figure-player.js", "figure-review.csv"):
        shutil.copyfile(HERE / name, public / name)
    return result


def figure(row):
    src = escape(row["image"], quote=True)
    title = escape(row["title"])
    alt = escape(row["alt"], quote=True)
    width, height = row["width"], row["height"]
    x, y, w, h = row.get("crop", (0, 0, 100, 100))
    style = (f"--ratio:{width*w}/{height*h};--img-width:{10000/w:.4f}%;"
             f"--img-x:{-100*x/w:.4f}%;--img-y:{-100*y/h:.4f}%")
    second = row["source_second"]
    minute, sec = divmod(second, 60)
    stamp = f"{minute}:{sec:02}"
    course, lesson = escape(row["course"]), escape(row["lesson"])
    url = escape(row["source_url"], quote=True)
    start, end = row["narration_start_ms"], row["narration_end_ms"]
    return f'''<figure class="lesson-figure" id="figure-{row["id"]}" data-chapter="{row["chapter"]}"
data-start-ms="{start}" data-end-ms="{end}">
<a class="figure-window" href="{src}" style="{style}" aria-label="Open full image: {alt}">
<img src="{src}" width="{width}" height="{height}" alt="{alt}" loading="lazy" decoding="async"></a>
<figcaption><strong class="figure-title">{title}</strong><span class="figure-caption">{escape(row["caption"])}</span>
<span class="figure-credit">LinkedIn Learning · {course}</span>
<a class="figure-source" href="{url}">{lesson} · <time datetime="PT{second}S">{stamp}</time></a>
<a class="figure-narration" href="transcript.html?figure={row["id"]}#recording" data-narration-ms="{start}">Hear this figure</a></figcaption></figure>'''


def figure_templates(groups):
    templates = []
    for chapter, records in groups.items():
        for row in records:
            selector = (row["passage"].rsplit("-p", 1)[1] if "-p" in row["passage"]
                        else "note" if row["passage"].startswith("note") else "course")
            templates.append(f'<template data-figure-chapter="{chapter}" data-anchor="{selector}" '
                             f'data-course="{row["course_slug"]}">{figure(row)}</template>')
    return "".join(templates)


def guide_markup(groups):
    return ("<!-- chapter-figures:start -->" + figure_templates(groups) +
            '<script src="chapter-figures.js"></script><script src="figure-player.js"></script>'
            '<!-- chapter-figures:end -->')


def playback_panel(audio_id, chapter=0, offset=0):
    return f'''<section class="synced-figures" data-audio="{audio_id}" data-chapter="{chapter}"
data-offset="{offset}" aria-label="Synchronized figures" hidden>
<div class="figure-tools"><span class="figure-status" aria-live="polite" aria-atomic="true"></span>
<div class="figure-buttons"><button type="button" data-previous>Previous figure</button>
<button type="button" data-next>Next figure</button></div></div>
<div class="figure-stage"></div></section>'''


def update_source_links(public):
    pattern = re.compile(r'(https://www\.linkedin\.com/learning/[^"\s?#]+)\?t=(\d+)')
    for name in ("bash-mentions.json", "bash-course-inventory.json"):
        path = public / name
        path.write_text(pattern.sub(r"\1?seekTo=\2", path.read_text()))


def update_edition(public, edition, groups, videos):
    existing = {r["file"]: r for r in edition["files"]}
    images = [r["image"] for group in groups.values() for r in group]
    changed = ["bash-guide.html", "bash-mentions.json", "bash-course-inventory.json", "index.html",
               "chapters.html", "transcript.html", "reader.css", "figures.css", "chapter-figures.js",
               "figures.json", "figure-player.js", "figure-review.csv", *images, *videos]
    for name in changed:
        path = public / name
        existing[name] = {"file": name, "bytes": path.stat().st_size, "sha256": checksum(path)}
    edition["files"] = list(existing.values())
    edition["chapter_videos"] = {"count": 22, "index": "videos.html", "captions": "English", "edition": "video-edition.json", "command_index": "command-index.html", "browser_lab": "terminal/lab.html", "motion_checks": "motion-checks.json"}
    edition["chapter_figures"] = {"count": len(images), "index": "figures.json"}
    (public / "bash-edition.json").write_text(json.dumps(edition, ensure_ascii=False, indent=2) + "\n")
