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


def load_figures(public, chapters):
    rows = json.loads((HERE / "figures.json").read_text())
    mentions = json.loads((public / "bash-mentions.json").read_text())["mentions"]
    lessons = {(m["course_slug"], m["lesson_slug"]) for m in mentions}
    seen = set()
    result = defaultdict(list)
    for row in rows:
        key = row["id"]
        chapter = row["chapter"]
        if not re.fullmatch(r"[0-9]{2}-[a-z0-9-]+", key) or key in seen:
            raise ValueError(f"Invalid figure ID: {key}")
        seen.add(key)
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
    shutil.copytree(HERE / "figures", public / "figures", dirs_exist_ok=True)
    for name in ("figures.json", "figures.css", "chapter-figures.js", "figure-review.csv"):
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
    return f'''<figure class="lesson-figure" id="figure-{row["id"]}">
<a class="figure-window" href="{src}" style="{style}" aria-label="Open full image: {alt}">
<img src="{src}" width="{width}" height="{height}" alt="{alt}" loading="lazy" decoding="async"></a>
<figcaption><strong class="figure-title">{title}</strong><span class="figure-caption">{escape(row["caption"])}</span>
<span class="figure-credit">LinkedIn Learning · {course}</span>
<a class="figure-source" href="{url}">{lesson} · <time datetime="PT{second}S">{stamp}</time></a></figcaption></figure>'''


def guide_markup(groups):
    templates = []
    for chapter, records in groups.items():
        for row in records:
            selector = (row["passage"].rsplit("-p", 1)[1] if "-p" in row["passage"]
                        else "note" if row["passage"].startswith("note") else "course")
            templates.append(f'<template data-figure-chapter="{chapter}" data-anchor="{selector}" '
                             f'data-course="{row["course_slug"]}">{figure(row)}</template>')
    return ("<!-- chapter-figures:start -->" + "".join(templates) +
            '<script src="chapter-figures.js"></script><!-- chapter-figures:end -->')


def update_source_links(public):
    pattern = re.compile(r'(https://www\.linkedin\.com/learning/[^"\s?#]+)\?t=(\d+)')
    for name in ("bash-mentions.json", "bash-course-inventory.json"):
        path = public / name
        path.write_text(pattern.sub(r"\1?seekTo=\2", path.read_text()))


def update_edition(public, edition, groups):
    existing = {r["file"]: r for r in edition["files"]}
    images = [r["image"] for group in groups.values() for r in group]
    changed = ["bash-guide.html", "bash-mentions.json", "bash-course-inventory.json", "index.html",
               "chapters.html", "transcript.html", "reader.css", "figures.css", "chapter-figures.js",
               "figures.json", "figure-review.csv", *images]
    for name in changed:
        path = public / name
        existing[name] = {"file": name, "bytes": path.stat().st_size, "sha256": checksum(path)}
    edition["files"] = list(existing.values())
    edition["chapter_figures"] = {"count": len(images), "index": "figures.json"}
    (public / "bash-edition.json").write_text(json.dumps(edition, ensure_ascii=False, indent=2) + "\n")
