"""Publish the versioned learning path and route legacy root anchors to their original guide."""

import json
import re
import shutil
import sys
from collections import defaultdict
from html import escape
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from course import HERE, VAULT, chapter_ranges, digest, filename, load
from word_captions import clip_words, word_timings

PLAYER_ASSETS = ("style.css", "player.js")
PLAYER_VERSION = digest(b"".join((HERE / name).read_bytes() for name in PLAYER_ASSETS))[:12]
MANUAL = "https://www.gnu.org/software/bash/manual/html_node/"
MANUAL_TOPICS = {
    "terminal": ("What-is-Bash_003f", "What is Bash?"),
    "history": ("Command-Line-Editing", "Readline and command editing"),
    "command-lookup": ("Command-Search-and-Execution", "Command search and execution"),
    "exit-status": ("Exit-Status", "Exit status"),
    "paths": ("Bourne-Shell-Builtins", "Directory commands"),
    "globbing": ("Filename-Expansion", "Filename expansion"),
    "permissions": ("Bourne-Shell-Builtins", "The umask builtin"),
    "quoting": ("Quoting", "Quoting"),
    "expansion": ("Shell-Expansions", "Shell expansions"),
    "arrays": ("Arrays", "Arrays"),
    "subshell": ("Command-Substitution", "Command substitution"),
    "streams": ("Redirections", "Shell file descriptors"),
    "redirection": ("Redirections", "Redirections"),
    "pipelines": ("Pipelines", "Pipelines"),
    "environment": ("Environment", "Environment"),
    "startup": ("Bash-Startup-Files", "Bash startup files"),
    "interpreters": ("Shell-Scripts", "Shell scripts"),
    "portability": ("Bash-POSIX-Mode", "Bash POSIX mode"),
    "conditions": ("Conditional-Constructs", "Conditional constructs"),
    "arithmetic": ("Shell-Arithmetic", "Shell arithmetic"),
    "loops": ("Looping-Constructs", "Looping constructs"),
    "functions": ("Shell-Functions", "Shell functions"),
    "options": ("Bourne-Shell-Builtins", "getopts and shift"),
    "filters": ("Pipelines", "Connecting command-line filters"),
    "files": ("Redirections", "When a file redirection opens"),
    "signals": ("Signals", "Signals"),
    "shell-options": ("The-Set-Builtin", "The set builtin"),
    "jobs": ("Job-Control-Basics", "Job control"),
    "timing": ("Pipelines", "Timing a pipeline"),
    "regex": ("Conditional-Constructs", "Pattern matching with double brackets"),
    "process-substitution": ("Process-Substitution", "Process substitution"),
    "concurrency": ("Job-Control-Builtins", "Waiting for children"),
    "testing": ("Invoking-Bash", "Invoking Bash for syntax checks"),
}

GRAPH_TO_BEAT = {
    "terminal": "c01-concept-1", "history": "c15-concept-3",
    "command-lookup": "c05-concept-1", "exit-status": "c09-concept-3",
    "permissions": "c02-concept-3", "globbing": "c13-concept-1",
    "quoting": "c03-concept-1", "expansion": "c03-concept-3",
    "streams": "c04-concept-1", "redirection": "c04-concept-1",
    "pipelines": "c04-concept-3", "environment": "c05-concept-2",
    "startup": "c05-concept-3", "interpreters": "c05-concept-3",
    "conditions": "c06-concept-1", "filters": "c09-concept-1", "signals": "c11-concept-3",
}


def e(value):
    return escape(str(value), quote=True)


def time(ms):
    whole = ms // 1000
    minutes, seconds = divmod(whole, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{seconds:02}" if hours else f"{minutes}:{seconds:02}"


def json_script(value):
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def link(url, label):
    return f'<a href="{e(url)}">{e(label)}</a>'


def write(dest, filename, text):
    (dest / filename).write_text(text, encoding="utf-8")


def inline_code(value):
    return "".join(e(part) if i % 2 == 0 else f"<code>{e(part)}</code>"
                   for i, part in enumerate(value.split("`")))


def citation_backing(row, pinned_label="Pinned transcript"):
    label = "Pinned study note" if row.get("kind") == "study note" else pinned_label
    terms = link(row["source"], label)
    if row.get("manual"):
        terms += link(row["manual"], "GNU Bash manual")
    return terms


def page(title, contents, current=""):
    links = [
        ("Course", "./"), ("Watch", "watch.html"), ("Listen", "recording.html"), ("Commands", "commands.html"),
        ("Project", "project.html"), ("Vault audit", "coverage.html"),
        ("Previous edition", "../../previous-guide.html"),
    ]
    nav = "".join(f'<a href="{url}"{" aria-current=page" if label == current else ""}>{label}</a>'
                  for label, url in links)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · Bash Learning Path</title><link rel="stylesheet" href="style.css?v={PLAYER_VERSION}">
<script src="player.js?v={PLAYER_VERSION}" defer></script></head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header><div class="shell bar">
<a class="brand" href="./"><span aria-hidden="true">&gt;_</span> Bash Learning Path</a>
<nav aria-label="Course navigation">{nav}</nav>
</div></header>
<main class="shell" id="main">{contents}</main>
<footer class="shell"><a href="sources.html">Lesson sources and coverage</a><a href="../../terminal/lab.html">Bash browser lab</a></footer>
</body></html>
"""


def card(ch):
    name = filename(ch["number"])
    return f"""<li class="chapter-card">
<a href="{name}.html" class="chapter-cover"><img src="media/{name}.jpg" width="1280" height="720" loading="lazy" alt=""></a>
<div class="chapter-body"><p class="tag">{ch['number']:02} / {e(ch['level'])} · {time(ch['durationMs'])}</p>
<h3>{link(name + '.html', ch['title'])}</h3><p>{e(ch['outcome'])}</p></div></li>"""


def index(edition):
    chapters = edition["chapters"]
    levels = defaultdict(list)
    for ch in chapters:
        levels[ch["level"]].append(card(ch))
    stage = "".join(
        f'<section class="stage"><h2>{e(level)}</h2><ol class="chapters">{"".join(cards)}</ol></section>'
        for level, cards in levels.items()
    )
    first = chapters[0]
    return page("Learn Bash by building a reporting CLI", f"""<section class="hero">
<div><h1>From your first command to a Bash reporting CLI</h1>
<p>Read one log, turn it into a report, then make the tool hold up under bad input and parallel work.</p>
<div class="actions"><a class="primary" href="watch.html">Watch the full course</a>
{link('chapter-01.html', 'Open chapter 1')}{link('project.html', 'See the project')}</div>
<p class="course-facts">{len(chapters)} chapters · {time(edition['durationMs'])} of narrated teaching · GNU Bash 5.3.3</p>
</div><a class="hero-player" href="chapter-01.html">
<img width="1280" height="720" src="media/chapter-01.jpg" alt="Bash diagram tracing a command from the terminal through the shell to a program">
<span>Watch {e(first['title'])}</span></a></section>
{stage}""", "Course")


def evidence(beat, refs):
    rows = []
    for row in refs.get(beat["id"], []):
        rows.append(f"""<li><strong>{e(row['course'])}</strong>
<p>{inline_code(row['teaches'])}</p><div class="source-links">
{link(row['url'], row['lesson'] + ' · ' + row['timestamp'])}
{citation_backing(row)}</div></li>""")
    if rows:
        title = "Source lesson" if len(rows) == 1 else f"Source lessons ({len(rows)})"
        block = f'<details class="sources"><summary>{title}</summary><ul>{"".join(rows)}</ul></details>'
    else:
        block = ""
    manual = dict.fromkeys(MANUAL_TOPICS[t] for t in beat.get("topics", []))
    if manual:
        block += '<p class="manual">' + " · ".join(link(MANUAL + topic + ".html", label)
                                                   for topic, label in manual) + "</p>"
    return block


def figure_cards(beat):
    return "".join(f"""<figure class="source-figure">
<img src="../../{e(fig['image'])}" alt="{e(fig['alt'])}" width="{fig['width']}" height="{fig['height']}" loading="lazy">
<figcaption><strong>{e(fig['title'])}</strong> {e(fig['caption'])}
<div class="source-links">{link(fig['source_url'], fig['course'] + ' · ' + fig['lesson'] + ' · ' + time(fig['source_second'] * 1000))}
<a href="#{beat['id']}" data-seek="{fig['screenStart']}">Jump to this figure</a></div></figcaption>
</figure>""" for fig in beat.get("figures", []))


def observed(beat):
    if beat["kind"] != "terminal":
        return ""
    result = beat["observed"]
    result_blocks = "".join(
        f"<dt>{name}</dt><dd><pre>{e(result[key].rstrip(chr(10)))}</pre></dd>"
        for key, name in (("stdout", "Standard output"), ("stderr", "Standard error")) if result[key]
    )
    return f"""<dl class="observed">{result_blocks}<dt>Exit status</dt><dd>{result['status']}</dd></dl>
<p>{link('../../terminal/lab.html?example=' + beat['example'], 'Run this example in Bash')}</p>"""


def caption_tracks(name):
    return f"""<track kind="captions" label="English word highlighting" srclang="en" src="media/{name}.words.vtt" default>
<track kind="captions" label="English" srclang="en" src="media/{name}.vtt">"""


def narration_text(beat, timing, offset=0):
    aligned = [
        word for clip in beat["clips"] for word in clip_words(clip, timing[clip["id"]])
    ]
    if [word for word, _, _ in aligned] != beat["voice"].split():
        raise ValueError(f"Word timings differ from the transcript at {beat['id']}")
    words = " ".join(
        f'<span data-word-start="{offset + start}" data-word-end="{offset + end}">{e(word)}</span>'
        for word, start, end in aligned
    )
    return f'<p tabindex="-1">{words}</p>'


def chapter_page(ch, all_chapters, refs, followups, timing):
    n = ch["number"]
    name = filename(n)
    nav = []
    outline = []
    passages = []
    for beat in ch["beats"]:
        key = beat["id"]
        begin = beat["startMs"]
        label = beat["title"]
        if beat["kind"] == "concept" or beat["step"] == 0:
            outline.append(f'<li><a href="#{key}" data-seek="{begin}"><span>{time(begin)}</span>{e(label)}</a></li>')
        onward = ""
        if key in followups:
            onward = '<p class="followup">Continue with ' + " · ".join(followups[key]) + "</p>"
        passages.append(f"""<section id="{key}" class="passage">
<div class="passage-head"><h3>{e(label)}</h3>
<a class="seek" href="#{key}" data-seek="{begin}" aria-label="Jump to {time(begin)}">{time(begin)}</a></div>
{narration_text(beat, timing)}<pre class="code"><code>{e(beat['code'].strip())}</code></pre>
{observed(beat)}{evidence(beat, refs)}{figure_cards(beat)}{onward}</section>""")
    if n > 1:
        nav.append(link(filename(n - 1) + ".html", "← " + all_chapters[n - 2]["title"]))
    if n < len(all_chapters):
        nav.append(link(filename(n + 1) + ".html", all_chapters[n]["title"] + " →"))
    return page(ch["title"], f"""<section class="chapter-intro">
<p class="tag">{n:02} / {e(ch['level'])} · {time(ch['durationMs'])}</p>
<h1>{e(ch['title'])}</h1><p>{e(ch['outcome'])}</p>
<div class="actions">{link('../../terminal/lab.html?example=' + ch['lab'], 'Open the chapter lab')}
{link('watch.html#chapter-' + str(n), 'Watch from this chapter')}
{link('recording.html#chapter-' + str(n), 'Listen in the full recording')}</div>
</section>
<div class="lesson-layout"><div><video controls playsinline preload="metadata" data-player
poster="media/{name}.jpg" src="media/{name}.mp4" aria-label="{e(ch['title'])}">
{caption_tracks(name)}
</video></div><nav class="outline" aria-label="Chapter contents"><h2>In this chapter</h2>
<ol>{''.join(outline)}</ol></nav></div>
<section class="transcript" id="chapter-transcript"><h2>Chapter transcript</h2>{''.join(passages)}</section>
<nav class="next" aria-label="Adjacent chapters">{''.join(nav)}</nav>""", "Course")


def timeline_figure(fig, offset):
    return {
        "start": offset + fig["screenStart"], "end": offset + fig["screenEnd"],
        "image": "../../" + fig["image"], "alt": fig["alt"], "title": fig["title"],
        "source": fig["source_url"],
        "label": f"{fig['course']} · {fig['lesson']} · {time(fig['source_second'] * 1000)}",
    }


def course_player(edition, audio_only=False, figures=""):
    chapters = edition["chapters"]
    duration = edition["durationMs"]
    markers, outline = [], []
    for ch, start, end in chapter_ranges(chapters, duration):
        n = ch["number"]
        chapter_id = f"chapter-{n}"
        label = f"Chapter {n} · {ch['title']}"
        stamp = time(start)
        current = ' aria-current="true"' if n == 1 else ""
        anchor = "" if audio_only else f' id="{chapter_id}"'
        markers.append(
            f'<a{anchor} href="#{chapter_id}" data-seek="{start}" data-chapter-marker{current} '
            f'style="--chapter-length:{end - start}" aria-label="{e(stamp + " · " + label)}" '
            f'title="{e(stamp + " · " + label)}"></a>'
        )
        outline.append(
            f'<li><a href="#{chapter_id}" data-seek="{start}" data-chapter-choice="{n}"{current}>'
            f'<span class="chapter-time">{stamp}</span><strong data-chapter-name>{e(ch["title"])}</strong></a></li>'
        )
    marks = '<track kind="chapters" label="Course chapters" srclang="en" src="media/chapters.vtt">'
    transcript_id = "chapter-1" if audio_only else "transcript-chapter-1"
    read_along = ""
    if audio_only:
        media = f"""<audio src="media/recording.m4a" controls preload="metadata" data-player aria-label="Full course audio">
<track kind="metadata" label="Read along" src="media/recording.words.vtt" data-word-track>{marks}</audio>"""
        read_along = '<div class="read-along" data-read-along role="region" aria-label="Read-along captions"></div>'
        alternate, mode = "watch.html", "Watch the course"
        download = link("media/recording.m4a", "Download audio")
    else:
        media = f"""<video src="media/course.mp4" poster="media/chapter-01.jpg" controls playsinline
preload="metadata" data-player aria-label="Full Bash course">
{caption_tracks("recording")}{marks}
</video>"""
        alternate, mode = "recording.html", "Listen to the course"
        download = link("media/course.mp4", "Download video")
    return f"""<div class="lesson-layout course-player" data-course-player="{duration}">
<div class="course-stage">{media}
<p class="course-now" data-current-chapter role="status">Chapter 1 · {e(chapters[0]['title'])}</p>
<nav class="chapter-rail" aria-label="Chapter markers">{"".join(markers)}</nav>
<div class="source-links">
<a href="{alternate}#chapter-1" data-alternate-player>{mode}</a>
<a href="#{transcript_id}" data-chapter-transcript>Chapter transcript</a>
{download}{link('media/transcript.txt', 'Download transcript')}{link('media/recording.vtt', 'Download captions')}
</div>
{read_along}{figures}</div>
<nav class="outline course-outline" aria-label="Course chapters"><h2>Chapters</h2>
<ol>{"".join(outline)}</ol></nav></div>"""


def watch(edition, refs, timing):
    chapters = course_transcript(edition, refs, timing, "Course transcript", "transcript-chapter-")
    return page("Watch the full Bash course", f"""<section class="chapter-intro">
<h1>Watch the full Bash course</h1>
<p>{time(edition['durationMs'])} · {len(edition['chapters'])} chapters · English captions</p>
</section>{course_player(edition)}{chapters}""", "Watch")


def course_transcript(edition, refs, timing, heading, prefix):
    contents = []
    for ch in edition["chapters"]:
        offset = ch["recordingStartMs"]
        n = ch["number"]
        marks = timing[filename(n)]["clips"]
        passages = []
        for beat in ch["beats"]:
            stamp = offset + beat["startMs"]
            label = link(filename(n) + ".html#" + beat["id"], beat["title"])
            passages.append(f'<section id="recording-{beat["id"]}" class="passage">'
                            f'<div class="passage-head"><h3>{label}</h3>'
                            f'<a class="seek" href="#recording-{beat["id"]}" data-seek="{stamp}" data-play-from '
                            f'aria-label="Play {time(stamp)} · {e(beat["title"])}">Play {time(stamp)}</a></div>'
                            f'{narration_text(beat, marks, offset)}'
                            f'<pre class="code"><code>{e(beat["code"].strip())}</code></pre>'
                            f'{observed(beat)}{evidence(beat, refs)}</section>')
        contents.append(
            f'<details class="recording-chapter" id="{prefix}{n}" data-transcript-chapter="{n}"><summary>'
            f'<span>{time(offset)}</span> {e(ch["title"])}</summary>'
            f'<a href="#chapter-{n}" data-seek="{offset}" data-play-from>Play from {time(offset)}</a>'
            + "".join(passages) + "</details>"
        )
    return f'<section class="transcript"><h2>{e(heading)}</h2>{"".join(contents)}</section>'


def recording(edition, refs, timing):
    chapters = course_transcript(edition, refs, timing, "Recording chapters", "chapter-")
    synced = [timeline_figure(fig, ch["recordingStartMs"])
              for ch in edition["chapters"] for beat in ch["beats"] for fig in beat.get("figures", [])]
    figures = f"""<figure class="now-figure" hidden><img width="1280" height="720" alt=""><figcaption><strong></strong> <a></a></figcaption></figure>
<script type="application/json" id="sync-figures">{json_script(synced)}</script>"""
    return page("Complete recording and transcript", f"""<section class="chapter-intro">
<h1>Complete recording and transcript</h1>
<p>{time(edition['durationMs'])} · {len(edition['chapters'])} chapters · SpeechKit narration</p>
</section>{course_player(edition, audio_only=True, figures=figures)}
{chapters}""", "Listen")


def command_index(edition, guest):
    locations = defaultdict(list)
    for ch in edition["chapters"]:
        for beat in ch["beats"]:
            for word in beat.get("covers", []):
                name = filename(ch["number"]) + ".html#" + beat["id"]
                locations[word].append(link(name, f"{beat['title']} · {time(beat['startMs'])}"))
    sections = []
    for label, terms in (("Builtins", guest["builtins"]), ("Reserved words", guest["keywords"])):
        rows = "".join(f'<li data-term="{e(word)}"><code>{e(word)}</code><div>{" · ".join(locations[word])}</div></li>' for word in terms)
        sections.append(f'<section><h2>{label}</h2><ul class="term-list">{rows}</ul></section>')
    return page("Command index", f"""<section class="chapter-intro"><h1>Command index</h1>
<p>Jump to the recorded example for each builtin and reserved word in GNU Bash 5.3.3.</p></section>
<label class="filter" for="filter">Filter commands <input type="search" id="filter" placeholder="For example, trap" autocomplete="off"></label>
<p id="search-status" role="status"></p>{''.join(sections)}""", "Commands")


def project_page():
    return page("Build the reporting CLI", """<section class="chapter-intro"><h1>Build the reporting CLI</h1>
<p>Count successful events by service from tab-separated logs. The CLI validates inputs, limits its workers,
and publishes one complete report.</p><div class="actions"><a class="primary" href="../../terminal/lab.html?example=report-project">Run all seven tests in Bash</a>
<a href="project.zip">Download the project</a></div></section>
<section class="project"><h2>Run the sample</h2>
<pre class="code"><code>bash report.bash -j 2 -o 'summary report.tsv' -- events.tsv 'more events.tsv'
cat 'summary report.tsv'</code></pre>
<pre class="code output"><code>service&#9;ok_count
api&#9;2
cli&#9;1
web&#9;1</code></pre>
<p>Each input has three tab-separated fields. The service name comes first, then <code>ok</code> or <code>fail</code>, then the message.</p>
<h2>Test the failure path</h2>
<pre class="code"><code>bash report.bash -o 'summary report.tsv' -- malformed.tsv
bash tests.bash</code></pre>
<p>The malformed row fails validation. The saved report still contains the earlier counts. The test suite also checks empty input,
an unavailable input file, filenames with spaces and a leading dash, a rejected worker count, and distinct numeric service names.</p>
<p>The package uses GNU Bash, awk, sort, mktemp, and an <code>mv</code> that supports <code>-T</code>. These are available in the browser guest.</p>
<div class="source-links"><a href="project/report.bash">Read the script</a><a href="project/tests.bash">Read the tests</a>
<a href="chapter-16.html">Watch the capstone</a></div></section>""", "Project")


def sources_page(edition, source, additions):
    counts = source["counts"]
    chapter_map = {beat["id"]: ch["number"] for ch in edition["chapters"] for beat in ch["beats"]}
    evidence = sorted(source["graphEvidence"] + source["reviewedEvidence"] + additions, key=lambda row: (row["course"].lower(), row["url"]))
    items = []
    for row in evidence:
        beat = row.get("beat") or GRAPH_TO_BEAT[row["topic"]]
        chapter = filename(chapter_map[beat]) + ".html#" + beat
        items.append(f'<li><strong>{e(row["course"])}</strong><p>{inline_code(row["teaches"])}</p><div class="source-links">'
                     + link(row["url"], row["lesson"] + " · " + row["timestamp"]) + citation_backing(row)
                     + link(chapter, "Teaching scene") + "</div></li>")
    return page("Lesson sources and coverage", f"""<section class="chapter-intro"><h1>Lesson sources and coverage</h1>
<p>The retrieval pass searched {counts['transcribed']:,} available lesson transcripts across {counts['courses']:,} course notes
for teaching passages by concept. {counts['transcriptsUnavailable']:,} listed lessons lacked transcripts.</p>
<p>Each timestamp connects a teaching scene to its source lesson. The two Chapter 23 courses are in the pinned vault with timestamped study notes.</p>
<div class="source-links">{link('https://github.com/thisis-romar/linkedin-learning-vault/tree/' + VAULT, 'Pinned vault')}
{link(source['graphRun'], 'Original graph evidence run')}{link('coverage.html', 'What the full-vault audit added')}</div></section>
<ul class="citation-list">{''.join(items)}</ul>""")


def validate_sources(edition, source, additions):
    if source["vaultCommit"] != VAULT or len(source["graphEvidence"]) != source["graphCourses"]:
        raise ValueError("Invalid pinned source catalog")
    beats = {beat["id"]: beat for ch in edition["chapters"] for beat in ch["beats"]}
    refs = defaultdict(list)
    for row in source["graphEvidence"] + source["reviewedEvidence"] + additions:
        beat_id = row.get("beat") or GRAPH_TO_BEAT[row["topic"]]
        if row["topic"] not in beats[beat_id]["topics"]:
            raise ValueError(f"Source topic {row['topic']} does not match {beat_id}")
        validate_citation(row)
        refs[beat_id].append(row)
    return refs


def validate_citation(row):
    video = urlsplit(row["url"])
    expected = 0
    for part in row["timestamp"].split(":"):
        expected = expected * 60 + int(part)
    if (video.scheme != "https" or video.netloc != "www.linkedin.com"
            or not video.path.startswith("/learning/")
            or parse_qs(video.query).get("seekTo") != [str(expected)]):
        raise ValueError(f"Invalid lesson timestamp: {row['url']}")
    pin = urlsplit(row["source"])
    if (pin.scheme != "https" or pin.netloc != "github.com"
            or not pin.path.startswith(f"/thisis-romar/linkedin-learning-vault/blob/{VAULT}/Courses/")
            or not re.fullmatch(r"L\d+", pin.fragment)):
        raise ValueError(f"Invalid pinned evidence anchor: {row['source']}")
    if row.get("kind") == "study note" and row["captionStartMs"] // 1000 != expected:
        raise ValueError(f"The source caption and displayed time differ: {row['url']}")
    if row.get("manual"):
        manual = urlsplit(row["manual"])
        if (manual.scheme != "https" or manual.netloc != "www.gnu.org"
                or manual.path != "/software/bash/manual/bash.html" or not manual.fragment):
            raise ValueError(f"Invalid Bash manual link: {row['manual']}")


def coverage_references(coverage, edition, source, guest):
    counts = coverage["scope"]
    source_counts = source["counts"]
    same_scope = (
        coverage["vaultCommit"] == VAULT
        and counts["availableTranscripts"] == source_counts["transcribed"]
        and counts["courses"] == source_counts["courses"]
        and counts["listedLessons"] == source_counts["lessons"]
        and counts["timestampedCaptionBlocks"] == source_counts["captionBlocks"]
        and counts["unavailableTranscripts"] == source_counts["transcriptsUnavailable"]
    )
    if not same_scope:
        raise ValueError("The coverage audit and source review differ on the pinned scope")
    if not guest["interactive_editing"]:
        raise ValueError("The audit's examples need browser Bash and Readline verification")
    chapters = edition["chapters"]
    by_beat = {beat["id"]: ch["number"] for ch in chapters for beat in ch["beats"]}
    groups = {}
    for name, level, proof in (
        ("additions", "Vault audit lessons", "audit_labs"),
        ("inlineInput", "Supplemental lessons", "supplemental_labs"),
    ):
        scenes = {
            beat["id"]: ch["beats"][i + 1]
            for ch in chapters if ch["level"] == level
            for i, beat in enumerate(ch["beats"]) if beat["kind"] == "concept"
        }
        gaps = coverage[name]
        if set(scenes) != {gap["beat"] for gap in gaps} or len(gaps) != len(scenes) or guest[proof] != len(gaps):
            raise ValueError(f"Each scene in {level} needs a finding and a verified example")
        rows = []
        for gap in gaps:
            beat = gap["beat"]
            if (scenes[beat].get("example") != gap["lab"] or not gap["sources"]
                    or any(by_beat[prior] >= by_beat[beat] for prior in gap["related"])
                    or gap["lab"] not in guest["results"]):
                raise ValueError(f"Missing evidence or demonstration for {gap['title']}")
            rows.extend({**row, "topic": gap["topic"], "beat": beat} for row in gap["sources"])
        groups[name] = rows
    return groups["additions"] + groups["inlineInput"]


def coverage_page(coverage, edition, count):
    counts = coverage["scope"]
    chapters = edition["chapters"]
    beats = {beat["id"]: (ch["number"], beat) for ch in chapters for beat in ch["beats"]}
    findings = defaultdict(list)
    inline_rows = []
    for gap in coverage["additions"] + coverage["inlineInput"]:
        number, beat = beats[gap["beat"]]
        hear = filename(number) + ".html#" + beat["id"]
        examples = "../../terminal/lab.html?example=" + gap["lab"]
        related = []
        for key in gap["related"]:
            n, prior = beats[key]
            related.append(link(filename(n) + ".html#" + key, f"Ch. {n} · {prior['title']}"))
        sources = "".join(
            f'<li><strong>{e(row["course"])}</strong>'
            f'<p>{inline_code(row["teaches"])}</p><div class="source-links">'
            + link(row["url"], row["lesson"] + " · " + row["timestamp"]) + citation_backing(row, "Pinned caption")
            + "</div></li>"
            for row in gap["sources"]
        )
        row = f"""<li class="passage" id="{e(gap['id'])}">
<h3>{e(gap['title'])}</h3><p>{e(gap['addition'])}</p>
<div class="actions">{link(hear, "Watch the new scene")}{link(examples, "Run the Bash example")}</div>
<details class="sources"><summary>Related scenes in earlier chapters</summary><ul>
{"".join("<li>" + item + "</li>" for item in related)}</ul></details>
<ul class="audit-sources">{sources}</ul></li>"""
        if chapters[number - 1]["level"] == "Supplemental lessons":
            inline_rows.append(row)
        else:
            findings[number].append(row)
    groups = "".join(
        f'<section class="audit-group"><h2>{e(chapters[n - 1]["title"])}</h2><ol class="audit-findings">'
        + "".join(rows) + "</ol></section>"
        for n, rows in findings.items()
    )
    reviewed = len(coverage["additions"]) + len(coverage["inlineInput"])
    exports = coverage["courseReview"]
    new_lessons = sum(row["lessonsReviewed"] for row in exports)
    new_captions = sum(row["captionsReviewed"] for row in exports)
    followups = []
    for gap in coverage["followUp"]:
        n, related = beats[gap["related"]]
        items = []
        for row in gap["sources"]:
            validate_citation(row)
            items.append(link(row["url"], f"{row['lesson']} · {row['timestamp']}") + citation_backing(row))
        followups.append(f"""<li class="passage" id="{e(gap['id'])}">
<h3>{e(gap['title'])}</h3><p>{inline_code(gap['addition'])}</p>
<pre class="code"><code>{e(gap['code'])}</code></pre>
<div class="source-links">{link(filename(n) + ".html#" + gap["related"], related["title"])}{"".join(items)}</div></li>""")
    return page("What the vault audit added", f"""<section class="chapter-intro">
<h1>What the vault audit added</h1>
<p>{reviewed} concepts gained a dedicated explanation and a browser-tested example across {len(findings) + 1} new chapters.
The scenes cite {count} timestamped passages in LinkedIn Learning.</p>
<div class="actions">{link("chapter-17.html", "Start the audit lessons")}{link("#supplemental-input", "Here-documents and here-strings")}{link("coverage.json", "Download audit data")}</div></section>
<section class="audit-scope">
<h2>Audit scope</h2>
<p>The audit scanned {counts['courses']:,} pinned course notes and {counts['listedLessons']:,} lesson listings.
It indexed {counts['timestampedCaptionBlocks']:,} caption blocks from {counts['availableTranscripts']:,} published transcripts
and {counts['timestampedStudyNotes']:,} study notes. {counts['unavailableTranscripts']:,} listed lessons lack a transcript in the vault.</p>
<p>For the two courses added to the pin, the audit checked {new_captions:,} source captions from all {new_lessons} lessons.
The pinned notes point back to the start of each verified caption.</p>
<div class="source-links">{link("https://github.com/thisis-romar/linkedin-learning-vault/tree/" + VAULT, "Pinned vault")}
{link("https://github.com/thisis-romar/bash-field-guide/commit/" + coverage["baseline"], "Course baseline")}
{link("https://www.gnu.org/software/bash/manual/bash.html", "Bash Reference Manual")}
{link("https://www.gnu.org/software/findutils/manual/html_node/find_html/Unusual-Characters-in-File-Names.html", "GNU filename handling")}</div>
<div class="source-links">{link(coverage['graphCheck']['url'], "Graph Ask check at the previous vault revision")}</div></section>
<section class="audit-group" id="supplemental-input"><h2>Chapter 23 source lessons</h2>
<ol class="supplemental-findings">{"".join(inline_rows)}</ol></section>
<section class="audit-group" id="additional-practice"><h2>Additional practice from the course review</h2>
<ol class="audit-findings">{"".join(followups)}</ol></section>
{groups}""", "Vault audit")


def plain_transcript(edition, refs):
    out = ["Bash Learning Path", "Complete teaching transcript", ""]
    for ch in edition["chapters"]:
        offset = ch["recordingStartMs"]
        out.extend([f"[{time(offset)}] {ch['number']:02} · {ch['title']}", ""])
        for beat in ch["beats"]:
            stamp = time(offset + beat["startMs"])
            out.extend([f"[{stamp}] {beat['title']}", beat["voice"], beat["code"].strip()])
            if actual := beat.get("observed"):
                for label, key in (("Standard output", "stdout"), ("Standard error", "stderr")):
                    if actual[key]:
                        out.extend([label, actual[key].rstrip()])
                out.append(f"Exit status {actual['status']}")
            for source in refs.get(beat["id"], []):
                out.append(f"{source['course']} — {source['lesson']} ({source['timestamp']})")
                out.extend((source["teaches"], source["url"]))
                out.append(source["source"])
                if source.get("manual"):
                    out.append(source["manual"])
            for fig in beat.get("figures", []):
                out.append(f"{fig['title']} · {time(offset + fig['screenStart'])} in the recording")
                out.append(fig["source_url"])
            out.append("")
    return "\n".join(out)


def publish(public):
    dest = public / "learn/v2"
    edition = load(dest / "edition.json")
    timing = word_timings(edition["chapters"])
    source = load(HERE / "sources.json")
    coverage = load(HERE / "coverage.json")
    guest = load(public / "terminal/validation.json")
    additions = coverage_references(coverage, edition, source, guest)
    refs = validate_sources(edition, source, additions)
    for file in PLAYER_ASSETS:
        shutil.copyfile(HERE / file, dest / file)
    project = dest / "project"
    shutil.copytree(HERE / "project", project, dirs_exist_ok=True)
    shutil.make_archive(str(dest / "project"), "zip", dest, "project")
    write(dest / "media", "transcript.txt", plain_transcript(edition, refs))
    write(dest, "index.html", index(edition))
    write(dest, "watch.html", watch(edition, refs, timing))
    write(dest, "recording.html", recording(edition, refs, timing))
    write(dest, "commands.html", command_index(edition, guest))
    write(dest, "project.html", project_page())
    write(dest, "sources.html", sources_page(edition, source, additions))
    write(dest, "coverage.html", coverage_page(coverage, edition, len(additions)))
    shutil.copyfile(HERE / "coverage.json", dest / "coverage.json")
    by_beat = {beat["id"]: ch["number"] for ch in edition["chapters"] for beat in ch["beats"]}
    followups = defaultdict(list)
    for gap in coverage["additions"] + coverage["inlineInput"]:
        url = filename(by_beat[gap["beat"]]) + ".html#" + gap["beat"]
        for prior in gap["related"]:
            followups[prior].append(link(url, gap["title"]))
    for gap in coverage["followUp"]:
        followups[gap["related"]].append(link("coverage.html#" + gap["id"], gap["title"]))
    for ch in edition["chapters"]:
        name = filename(ch["number"])
        write(dest, name + ".html", chapter_page(ch, edition["chapters"], refs, followups, timing[name]["clips"]))

    entry = public / "index.html"
    legacy = public / "previous-guide.html"
    original = entry.read_text(encoding="utf-8")
    if "data-default-learning-path" not in original:
        legacy.write_text(original, encoding="utf-8")
    write(public, "index.html", """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bash Learning Path</title><link rel="canonical" href="learn/v2/">
<script>location.replace(location.hash ? "previous-guide.html" + location.hash : "learn/v2/");</script>
</head><body data-default-learning-path><main><h1>Bash Learning Path</h1>
<p><a href="learn/v2/">Open the course</a></p><p><a href="previous-guide.html">Open the previous guide</a></p>
</main></body></html>
""")
    print(f"Published {len(edition['chapters'])} chapter pages with {sum(map(len, refs.values()))} source citations.")


if __name__ == "__main__":
    publish(Path(sys.argv[1]))
