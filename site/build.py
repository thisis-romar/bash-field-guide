"""Build the illustrated guide, chapter players, and transcript from the released edition."""

import json
import re
import shutil
import sys
from html import escape
from pathlib import Path
from motion.pages import publish as publish_videos
from figures import (figure, figure_templates, guide_markup, load_figures, narration_timing,
                     playback_panel, update_edition, update_source_links)


def page(title, body, *, transcript=False):
    nav = []
    for label, url in (("Chapter videos", "videos.html"), ("Chapter audio", "chapters.html"), ("Transcript", "transcript.html")):
        current = ' aria-current="page"' if label == title else ""
        nav.append(f'<a href="{url}"{current}>{label}</a>')
    layout = "wrap transcript" if transcript else "wrap"
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · A field guide to Bash</title><link rel="stylesheet" href="reader.css"><link rel="stylesheet" href="figures.css">
<script defer src="figure-player.js"></script></head>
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


def chapter_cards(chapters, lesson_count, figures):
    cards = []
    for chapter in chapters:
        n = chapter["number"]
        title = escape(chapter["title"])
        src = escape(chapter["audio"], quote=True)
        duration = clock(chapter["end_seconds"] - chapter["start_seconds"])
        guide = guide_link(chapter, lesson_count)
        link_text = "Read the lesson" if n <= lesson_count else "View course entries"
        visual = figures[n][0]
        cards.append(f'''<li class="card" id="chapter-{n}">
<div class="meta">Chapter {n:02d} · {duration}</div><h3 id="title-{n}">{title}</h3>
<audio id="audio-{n}" controls preload="none" aria-labelledby="title-{n}" src="{src}"></audio>
{playback_panel(f"audio-{n}", n, chapter["start_seconds"])}
<div class="links"><a href="video-{n:02}.html">Watch chapter video</a><a href="{guide}">{link_text}</a>
<a href="transcript.html#chapter-{n}">Transcript</a><a href="transcript.html#figure-{visual['id']}">View chapter figures</a><a href="{src}">Audio file</a></div></li>''')
    return '<ul class="cards">' + "\n".join(cards) + '</ul>'


def chapter_page(chapters, lesson_count, figures):
    intro = '''<p class="intro">Play any chapter on its own, or listen to the
<a href="transcript.html#recording">complete recording with figures</a>.</p>'''
    groups = [("Lessons", chapters[:lesson_count]), ("Spoken source index", chapters[lesson_count:])]
    body = intro + ''.join(f"<h2>{name}</h2>" + chapter_cards(rows, lesson_count, figures) for name, rows in groups)
    return page("Chapter audio", body + figure_templates(figures))


def transcript_page(chapters, lesson_count, original, figures, timings):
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
        seen = set()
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
                              f'data-narration-ms="{timings[seconds][0]}" '
                              f'aria-label="Play from {stamp}">{stamp}</a>{escape(words)}</p>')
            for row in figures[n]:
                if row["recording_second"] == seconds:
                    paragraphs.append(figure(row))
                    seen.add(row["id"])
        if len(seen) != len(figures[n]):
            raise ValueError(f"Figure does not match a transcript passage in chapter {n}")
        guide = guide_link(chapter, lesson_count)
        passages.append(f'''<section class="passage" id="chapter-{n}">
<h2>{n:02d} · {title}</h2><div class="links"><span class="meta">{start}</span>
<a href="video-{n:02}.html">Chapter video</a><a href="chapters.html#chapter-{n}">Chapter audio</a><a href="{guide}">Open in the guide</a></div>
{''.join(paragraphs)}</section>''')
    intro = '''<p class="intro">Select a timestamp to listen from that passage.
<a href="bash-transcript.txt">Plain text transcript</a></p>'''
    player = f'''<section id="recording" class="transcript-player" aria-labelledby="recording-title">
<h2 id="recording-title">Complete recording</h2>
<audio id="full-recording" controls preload="metadata" aria-labelledby="recording-title" src="bash-course.m4a">
<a href="bash-course.m4a">Open the audio file</a></audio>
{playback_panel("full-recording")}</section>'''
    jump = '<details><summary>Jump to a chapter</summary><ol>' + ''.join(contents) + '</ol></details>'
    return page("Transcript", intro + player + jump + ''.join(passages), transcript=True)


def build(public):
    edition = json.loads((public / "bash-edition.json").read_text())
    chapters = edition["chapters"]
    lesson_count = edition["teaching_chapters"]
    for chapter in chapters:
        if not (public / chapter["audio"]).is_file():
            raise FileNotFoundError(chapter["audio"])

    cues, timings = narration_timing(public)
    figures = load_figures(public, chapters, cues, timings)
    guide = (public / "bash-guide.html").read_text()
    guide = re.sub(r"<!-- chapter-figures:start -->.*?<!-- chapter-figures:end -->", "", guide, flags=re.S)
    links = {
        '<a href="bash-transcript.txt">Transcript</a>':
            '<a href="chapters.html">Chapter audio</a><a href="transcript.html">Transcript</a>',
        f'<a href="{edition["source_query"]}">Verified GitHub query</a>':
            '<a href="bash-course-inventory.json">Verified course inventory</a>',
        "lessons[r.lesson].videoPath+'?t='": "lessons[r.lesson].videoPath+'?seekTo='",
    }
    for original, published in links.items():
        if original not in guide and guide.count(published) == 1:
            continue
        if guide.count(original) != 1:
            raise ValueError(f"Expected one guide link matching {original}")
        guide = guide.replace(original, published)

    video_nav = '<a href="videos.html">Chapter videos</a><a href="terminal/index.html">Bash typing game</a><a href="terminal/lab.html">Browser Bash lab</a>'
    original_video_nav = '<a href="videos.html">Chapter videos</a><a href="terminal/index.html">Browser Bash lab</a>'
    former_video_nav = '<a href="videos.html">Chapter videos</a>'
    if original_video_nav in guide:
        guide = guide.replace(original_video_nav, video_nav, 1)
    elif video_nav not in guide and former_video_nav in guide:
        guide = guide.replace(former_video_nav,video_nav,1)
    if video_nav not in guide:
        anchor = '<a href="chapters.html">Chapter audio</a>'
        if guide.count(anchor) != 1:
            raise ValueError("Cannot locate the chapter navigation")
        guide = guide.replace(anchor, video_nav + anchor)

    if '<link rel="stylesheet" href="figures.css">' not in guide:
        guide = guide.replace("</head>", '<link rel="stylesheet" href="figures.css"></head>')
    if 'data-audio="audio"' not in guide:
        guide = guide.replace('<div class="playerBox">', '<div class="playerBox" id="recording">')
        anchor = '<div class="playerFoot">'
        if guide.count(anchor) != 1:
            raise ValueError("Could not locate the complete recording controls")
        guide = guide.replace(anchor, playback_panel("audio") + anchor)
    guide = guide.replace("</body>", guide_markup(figures) + "</body>")
    for name in ("index.html", "bash-guide.html"):
        (public / name).write_text(guide)
    (public / "chapters.html").write_text(chapter_page(chapters, lesson_count, figures))
    transcript = (public / "bash-transcript.txt").read_text()
    (public / "transcript.html").write_text(
        transcript_page(chapters, lesson_count, transcript, figures, timings))
    shutil.copyfile(Path(__file__).with_name("reader.css"), public / "reader.css")
    update_source_links(public)
    videos = publish_videos(public)
    update_edition(public, edition, figures, videos)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
