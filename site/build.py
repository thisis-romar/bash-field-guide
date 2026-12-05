"""Add a web player for each chapter and a linked reader to the offline edition."""

import json
import re
import shutil
import sys
from html import escape
from pathlib import Path


def page(title, body, *, transcript=False):
    nav = []
    for label, url in (("Chapter audio", "chapters.html"), ("Transcript", "transcript.html")):
        current = ' aria-current="page"' if label == title else ""
        nav.append(f'<a href="{url}"{current}>{label}</a>')
    layout = "wrap transcript" if transcript else "wrap"
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · A field guide to Bash</title><link rel="stylesheet" href="reader.css"></head>
<body><header><div class="wrap bar">
<a class="brand" href="./"><span aria-hidden="true">$</span> Bash field guide</a>
<nav aria-label="Guide views">{' '.join(nav)}</nav></div></header>
<main class="{layout}"><h1>{title}</h1>{body}</main></body></html>'''


def clock(seconds):
    minutes, seconds = divmod(round(seconds), 60)
    return f"{minutes}:{seconds:02d}"


def guide_link(chapter, lesson_count):
    prefix = "c" if chapter["number"] <= lesson_count else "a"
    return f'./#{prefix}{chapter["number"]}'


def chapter_cards(chapters, lesson_count):
    cards = []
    for chapter in chapters:
        n = chapter["number"]
        title = escape(chapter["title"])
        src = escape(chapter["audio"], quote=True)
        duration = clock(chapter["end_seconds"] - chapter["start_seconds"])
        guide = guide_link(chapter, lesson_count)
        link_text = "Read the lesson" if n <= lesson_count else "View course entries"
        cards.append(f'''<li class="card" id="chapter-{n}">
<div class="meta">Chapter {n:02d} · {duration}</div><h3 id="title-{n}">{title}</h3>
<audio controls preload="none" aria-labelledby="title-{n}" src="{src}"></audio>
<div class="links"><a href="{guide}">{link_text}</a>
<a href="transcript.html#chapter-{n}">Transcript</a><a href="{src}">Audio file</a></div></li>''')
    return '<ul class="cards">' + "\n".join(cards) + '</ul>'


def chapter_page(chapters, lesson_count):
    intro = '''<p class="intro">Play any chapter on its own, or listen to the
<a href="bash-course.m4a">complete recording</a>.</p>'''
    groups = [("Lessons", chapters[:lesson_count]), ("Spoken source index", chapters[lesson_count:])]
    body = intro + ''.join(f"<h2>{name}</h2>" + chapter_cards(rows, lesson_count) for name, rows in groups)
    return page("Chapter audio", body + '''
<script>
document.addEventListener('play', event => {
  if (event.target.tagName === 'AUDIO') {
    for (const player of document.querySelectorAll('audio')) {
      if (player !== event.target && !player.paused) player.pause();
    }
  }
}, true);
</script>''')


def transcript_page(chapters, lesson_count, original):
    times = r"\d+(?::\d{2}){1,2}"
    sections = re.split(rf"^(?={times}  )", original, flags=re.MULTILINE)[1:]
    contents, passages = [], []
    for chapter, section in zip(chapters, sections, strict=True):
        heading, _, body = section.partition("\n")
        start, title = heading.split("  ", 1)
        if title != chapter["title"]:
            raise ValueError(f"Transcript heading does not match chapter {chapter['number']}")
        title = escape(title)
        n = chapter["number"]
        contents.append(f'<li><a href="#chapter-{n}">{title}</a></li>')
        paragraphs = []
        for line in body.splitlines():
            if not line.strip():
                continue
            match = re.fullmatch(rf"\[({times})\] (.+)", line)
            if match is None:
                raise ValueError(f"Missing timestamp in chapter {n}")
            stamp, words = match.groups()
            seconds = 0
            for part in stamp.split(":"):
                seconds = seconds * 60 + int(part)
            paragraphs.append(f'<p><a class="stamp" href="bash-course.m4a#t={seconds}" '
                              f'aria-label="Play from {stamp}">{stamp}</a>{escape(words)}</p>')
        guide = guide_link(chapter, lesson_count)
        passages.append(f'''<section class="passage" id="chapter-{n}">
<h2>{n:02d} · {title}</h2><div class="links"><span class="meta">{start}</span>
<a href="chapters.html#chapter-{n}">Chapter audio</a><a href="{guide}">Open in the guide</a></div>
{''.join(paragraphs)}</section>''')
    intro = '''<p class="intro">Timestamps open the full recording at the matching passage.
<a href="bash-transcript.txt">Plain text transcript</a></p>'''
    jump = '<details><summary>Jump to a chapter</summary><ol>' + ''.join(contents) + '</ol></details>'
    return page("Transcript", intro + jump + ''.join(passages), transcript=True)


def build(public):
    edition = json.loads((public / "bash-edition.json").read_text())
    chapters = edition["chapters"]
    lesson_count = edition["teaching_chapters"]
    for chapter in chapters:
        if not (public / chapter["audio"]).is_file():
            raise FileNotFoundError(chapter["audio"])

    # Keep the downloadable edition byte-identical to its verification manifest.
    guide = (public / "bash-guide.html").read_text()
    links = {
        '<a href="bash-transcript.txt">Transcript</a>':
            '<a href="chapters.html">Chapter audio</a><a href="transcript.html">Transcript</a>',
        f'<a href="{edition["source_query"]}">Verified GitHub query</a>':
            '<a href="bash-course-inventory.json">Verified course inventory</a>',
    }
    for original, published in links.items():
        if guide.count(original) != 1:
            raise ValueError(f"Expected one guide link matching {original}")
        guide = guide.replace(original, published)

    (public / "index.html").write_text(guide)
    (public / "chapters.html").write_text(chapter_page(chapters, lesson_count))
    transcript = (public / "bash-transcript.txt").read_text()
    (public / "transcript.html").write_text(transcript_page(chapters, lesson_count, transcript))
    shutil.copyfile(Path(__file__).with_name("reader.css"), public / "reader.css")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
