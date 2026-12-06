"""Publish chapter videos with a static table of contents and active lesson links."""

import json
import shutil
from html import escape

from figures import figure_templates, playback_panel

from .commands import render as render_command_pages
from .edition import HERE, clock, prepare


def text(s):
    return escape(str(s), quote=True)


def link(url, label):
    return f'<a href="{text(url)}">{text(label)}</a>'


def external(url, label):
    return f'<a target="_blank" rel="noopener" href="{text(url)}">{text(label)}</a>'


def filename(n):
    return f"video-{n:02}.html"


def shell(title, body, styles=()):
    extra = "".join(f'<link rel="stylesheet" href="{text(name)}">' for name in styles)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{text(title)} · Bash field guide</title>
<link rel="stylesheet" href="reader.css"><link rel="stylesheet" href="videos.css">{extra}</head>
<body><header><div class="wrap bar"><a class="brand" href="./"><span>$</span> Bash field guide</a>
<nav aria-label="Guide views"><a href="videos.html">Videos</a><a href="chapters.html">Chapter audio</a>
<a href="transcript.html">Transcript</a></nav></div></header><main class="wrap films">{body}</main></body></html>"""


def seek(n, ms, label):
    target = f"videos/{n:02}.mp4#t={ms / 1000:.3f}"
    return f'<a href="{target}" data-seek="{ms}">{text(label)}</a>'


def time_links(lesson):
    return " · ".join(
        external(
            t["url"],
            clock(t["time"] * 1000) + (f" ×{t['count']}" if t["count"] > 1 else ""),
        )
        for t in lesson["times"]
    )


def film_page(ch):
    n = ch["number"]
    stem = f"videos/{n:02}"
    scene_rows = [(s["ticks"][0], s["title"]) for s in ch["scenes"]] or [
        (c["start"], c["title"]) for c in ch["courses"]
    ]
    scene_rows = sorted(
        scene_rows
        + [(d["start"], "Terminal · " + d["title"]) for d in ch["terminal_demos"]]
    )
    contents = "".join(
        "<li>" + seek(n, start, clock(start) + "   " + title) + "</li>"
        for start, title in scene_rows
    )
    lessons = ch["lessons"]
    source_heading = "Source lessons"
    if lessons:
        sources = "".join(
            f"<li>{text(l['course'])} · {external(l['url'], l['title'] + ' · ' + clock(l['time'] * 1000))}</li>"
            for l in lessons
        )
    else:
        source_heading = "Courses, lessons and source timestamps"
        sources = "".join(
            "<li><strong>"
            + text(c["title"])
            + "</strong><ul>"
            + "".join(
                "<li>" + text(l["title"]) + " · " + time_links(l) + "</li>"
                for l in c["lessons"]
            )
            + "</ul></li>"
            for c in ch["courses"]
        )
    related = "".join(
        "<li>"
        + seek(n, f["start"], clock(f["start"]) + "   " + f["title"])
        + " · "
        + external(f["url"], f["course"] + " · " + clock(f["time"] * 1000))
        + "</li>"
        for f in ch["figures"]
    )
    active = []
    for i, course in enumerate(ch["courses"]):
        end = (
            ch["courses"][i + 1]["start"]
            if i + 1 < len(ch["courses"])
            else ch["duration_ms"]
        )
        for j, lesson in enumerate(course["lessons"]):
            until = (
                course["lessons"][j + 1]["start"]
                if j + 1 < len(course["lessons"])
                else end
            )
            active.append(
                {
                    "start": lesson["start"],
                    "end": until,
                    "course": course["title"],
                    "lesson": lesson["title"],
                    "times": lesson["times"],
                }
            )
    data = json.dumps(
        {
            "figures": ch["figures"],
            "lessons": active,
            "demos": [
                {k: d[k] for k in ("id", "title", "start", "end")}
                for d in ch["terminal_demos"]
            ],
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    prev_next = []
    if n > 1:
        prev_next.append(link(filename(n - 1), "← Previous chapter"))
    if n < 22:
        prev_next.append(link(filename(n + 1), "Next chapter →"))
    return shell(
        ch["title"],
        f'''
<p class="meta">Chapter {n:02} · {clock(ch["duration_ms"])} · SpeechKit narration</p><h1>{text(ch["title"])}</h1>
<video id="film" controls preload="metadata" playsinline poster="{stem}.jpg" aria-label="{text(ch["title"])}">
<source src="{stem}.mp4" type="video/mp4"><track kind="captions" srclang="en" label="English" src="{stem}.vtt">
{link(stem + ".mp4", "Open the chapter video")}</video>
<div class="links video-links">{link(stem + ".mp4", "MP4 video")} {link(stem + ".vtt", "English captions")}
{link(f"video-text-{n:02}.html", "Video transcript")} {link("terminal/index.html", "Bash typing game")} {link("terminal/lab.html", "Browser Bash lab")} {link("command-index.html", "Command index")} {link("videos.html", "All 22 videos")}</div>
<div id="demo-now" hidden></div><div id="source-now" hidden></div><div id="figure-now" hidden></div>
<h2>{"Jump to a course" if ch["courses"] else "Jump to a concept"}</h2><ol class="film-chapters">{contents}</ol>
<details><summary>{source_heading}</summary><ul>{sources}</ul></details>
<details><summary>Figures and their lesson links</summary><ul>{related}</ul></details>
<nav aria-label="Adjacent videos" class="links adjacent">{" ".join(prev_next)}</nav>
<script type="application/json" id="film-data">{data}</script><script defer src="videos.js"></script>''',
    )


def complete_player(public, chapters):
    originals = {f["id"]: f for f in json.loads((public / "figures.json").read_text())}
    groups = {}
    offset = 0
    for ch in chapters:
        groups[ch["number"]] = [
            {
                **originals[f["id"]],
                "narration_start_ms": offset + f["screen_start"],
                "narration_end_ms": offset + f["screen_end"],
            }
            for f in ch["figures"]
        ]
        offset += ch["duration_ms"]
    return (
        '<section class="transcript-player" id="recording"><h2 id="complete-recording">Complete video narration</h2>'
        '<audio id="film-audio" controls preload="none" aria-label="Complete video narration" src="videos/guide.m4a"></audio>'
        + playback_panel("film-audio")
        + '<p class="links"><a href="videos/guide.m4a">Download audio</a> <a href="videos/guide.txt">Full timestamped transcript</a> <a href="videos/guide.vtt">English captions</a></p></section>'
        + figure_templates(groups)
        + '<script defer src="figure-player.js"></script>'
    )


def publish(public):
    chapters = prepare(public)
    extra_files = render_command_pages(public, chapters, shell, clock)
    items = []
    for ch in chapters:
        n = ch["number"]
        for ext in ("mp4", "jpg", "vtt"):
            file = public / "videos" / f"{n:02}.{ext}"
            if not file.is_file() or not file.stat().st_size:
                raise FileNotFoundError(f"Missing rendered video asset {file}")
        (public / filename(n)).write_text(film_page(ch))
        items.append(
            f'<li><a href="{filename(n)}"><span class="meta">{n:02}</span><strong>{text(ch["title"])}</strong><span class="runtime">{clock(ch["duration_ms"])}</span></a></li>'
        )
    body = '<h1>Chapter videos</h1><p class="intro">Follow arguments as they split, streams as they change destination, and jobs as they move through a worker pool. Each video includes SpeechKit narration, English captions and a timestamped transcript. Practice a command in the <a href="terminal/index.html">Bash typing game</a> or run the demonstration in the <a href="terminal/lab.html">browser Bash lab</a>.</p>'
    body += complete_player(public, chapters)
    body += '<h2>Learn Bash</h2><ol class="film-index">' + "".join(items[:16]) + "</ol>"
    body += (
        '<h2>Spoken source index</h2><p>Find the lesson behind a mention. Times inside these videos refer to the original LinkedIn Learning lessons.</p><ol class="film-index" start="17">'
        + "".join(items[16:])
        + "</ol>"
    )
    (public / "videos.html").write_text(
        shell("Chapter videos", body, styles=("figures.css",))
    )
    for name in ("videos.css", "videos.js"):
        shutil.copyfile(HERE / name, public / name)
    return (
        extra_files
        + ["videos.html", "videos.css", "videos.js", "motion-checks.json"]
        + [filename(c["number"]) for c in chapters]
        + [
            f"videos/{n:02}.{ext}"
            for n in range(1, 23)
            for ext in ("mp4", "vtt", "jpg")
        ]
    )
