"""Generate the browsable command index and revised, seekable video transcripts."""

import json
from html import escape, unescape
from urllib.parse import quote

# Step numbers select the spoken explanation for the term, even for punctuation.
PLACEMENT = {
    "resolution": [["type"], ["command"], ["builtin", "help"]],
    "alias": [["alias"], ["echo"], ["unalias"]],
    "status": [["true", "false"], ["!", ":"]],
    "directories": [["cd", "pwd"], ["pushd", "dirs"], ["popd"]],
    "file-mask": [["umask"], []],
    "argv": [["set"], ["printf"]],
    "capture": [[], [], ["eval"]],
    "redirect": [["{", "}"], []],
    "pipe-status": [[], ["set"]],
    "environment": [["export"], ["unset"], ["readonly"]],
    "source": [["."], ["source"], ["hash"]],
    "branching": [["test", "["], ["if", "then", "elif", "else", "fi", "[[", "]]"]],
    "dispatch": [["case", "in", "esac"], ["let"]],
    "selection": [["select"], ["break"]],
    "loops": [["for", "do", "done", "break", "continue"], ["while", "until"]],
    "records": [["read"], ["mapfile", "readarray"]],
    "named": [["function", "local", "return", "caller"], ["declare", "typeset"]],
    "options": [["getopts"], ["shift"]],
    "count": [[], []],
    "matches": [[], []],
    "clean": [["trap", "exit"], []],
    "limits": [["ulimit"], []],
    "workers": [["jobs"], ["kill", "wait"]],
    "foreground": [["bg"], ["fg"]],
    "detach": [["disown"], ["suspend"], ["logout"]],
    "clock": [["time"], ["times"]],
    "child": [[], ["exec"]],
    "patterns": [[], []],
    "references": [["local", "declare"], []],
    "descriptors": [["exec", "read"], []],
    "coprocess": [["coproc"], []],
    "rolling": [["wait"], []],
    "editing": [["bind"], ["history", "fc"]],
    "completion": [["compgen"], ["complete", "compopt"]],
    "shell-options": [["shopt"], ["enable"]],
    "publication": [["if"], ["exit"]],
}


def render(public, chapters, shell, clock):
    refs = {}
    manifest = []
    recording_offset = 0
    for ch in chapters:
        n = ch["number"]
        name = f"video-{n:02}.html"

        def jump(ms, filename=name):
            return f"{filename}#t={ms / 1000:.3f}"

        steps = {s["start"]: (d, s) for d in ch["terminal_demos"] for s in d["steps"]}
        body = [
            f'<p class="meta">Chapter {n:02} · Video transcript</p><h1>{escape(ch["title"])}</h1>',
            f'<p class="links"><a href="{name}">Play the video</a> <a href="videos/{n:02}.txt">Plain text</a> <a href="command-index.html">Command index</a></p>',
        ]
        plain = [ch["title"], "Chapter video transcript", ""]
        for a, b, words in ch["captions"].values():
            display = unescape(words)
            if a in steps:
                d, s = steps[a]
                if s is d["steps"][0]:
                    body.append(
                        f'<h2 id="demo-{d["id"]}">{escape(d["title"])}</h2><p class="links">'
                        f'<a href="terminal/index.html?example={d["id"]}">Type this example</a>'
                        f'<a href="terminal/lab.html?example={d["id"]}">Run this example in Bash</a></p>'
                    )
                    if d["setup"]:
                        body.append(
                            "<details><summary>Example setup</summary><pre>"
                            + escape(d["setup"])
                            + "</pre></details>"
                        )
                body.append(
                    f'<p class="film-speech"><a href="{jump(a)}">{clock(a)}</a> {escape(display)}</p>'
                )
                result = s["stdout"] + s["stderr"]
                body.append('<pre class="term-code">' + escape(s["code"]) + "</pre>")
                if result:
                    body.append(
                        '<pre class="term-output">'
                        + escape(result.rstrip("\n"))
                        + "</pre>"
                    )
                plain.extend([f"[{clock(a)}] {display}", s["code"]])
                if result:
                    plain.append(result.rstrip("\n"))
            else:
                body.append(
                    f'<p class="film-speech"><a href="{jump(a)}">{clock(a)}</a> {escape(display)}</p>'
                )
                plain.append(f"[{clock(a)}] {display}")
        for d in ch["terminal_demos"]:
            locations = PLACEMENT[d["id"]]
            if set(d["covers"]) != {t for line in locations for t in line}:
                raise ValueError(f"Missing explanation link for {d['id']}")
            for idx, terms in enumerate(locations):
                for term in terms:
                    refs.setdefault(term, []).append(
                        (
                            n,
                            d["title"],
                            d["id"],
                            jump(d["steps"][idx]["start"]),
                            clock(d["steps"][idx]["start"]),
                        )
                    )
        (public / f"video-text-{n:02}.html").write_text(
            shell("Video transcript · " + ch["title"], "".join(body))
        )
        (public / "videos" / f"{n:02}.txt").write_text("\n".join(plain) + "\n")
        manifest.append(
            {
                "chapter": n,
                "title": ch["title"],
                "duration_ms": ch["duration_ms"],
                "recording_start_ms": recording_offset,
                "captions": ch["cue_count"],
                "demonstrations": [
                    {k: d[k] for k in ("id", "title", "start", "end", "covers")}
                    for d in ch["terminal_demos"]
                ],
                "figures": [
                    {k: f[k] for k in ("id", "screen_start", "screen_end", "url")}
                    for f in ch["figures"]
                ],
            }
        )
        recording_offset += ch["duration_ms"]
    proof = json.loads((public / "terminal/validation.json").read_text())
    if set(refs) != set(proof["builtins"] + proof["keywords"]):
        raise ValueError("Incomplete command index")
    body = [
        '<h1>Bash command index</h1><p>Practice a builtin or reserved word in the '
        '<a href="terminal/index.html">Bash typing game</a>, listen to its spoken explanation, '
        'or run the demonstration in the <a href="terminal/lab.html">browser Bash lab</a>.</p>'
    ]
    for title, field in [
        ("61 builtins", "builtins"),
        ("22 reserved words", "keywords"),
    ]:
        body.append(f'<h2>{title}</h2><ul class="command-index">')
        for term in proof[field]:
            n, title_, ident, url, stamp = refs[term][0]
            body.append(
                f'<li><code>{escape(term)}</code><span><a href="{url}">Chapter {n:02} · {stamp}</a> · {escape(title_)}</span>'
                f'<span class="links"><a href="terminal/index.html?term={quote(term, safe="")}">Practice</a>'
                f'<a href="terminal/lab.html?example={ident}">Run example</a></span></li>'
            )
        body.append("</ul>")
    body.append(
        '<p><a href="terminal/validation.json">See results from the validated GNU Bash guest</a></p>'
    )
    (public / "command-index.html").write_text(
        shell("Bash command index", "".join(body))
    )
    (public / "video-edition.json").write_text(
        json.dumps(
            {
                "bash": proof["bash"],
                "recording": "videos/guide.m4a",
                "transcript": "videos/guide.txt",
                "captions": "videos/guide.vtt",
                "duration_ms": recording_offset,
                "chapters": manifest,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    return [
        "command-index.html",
        "video-edition.json",
        "videos/guide.m4a",
        "videos/guide.txt",
        "videos/guide.vtt",
        *[f"video-text-{n:02}.html" for n in range(1, 23)],
        *[f"videos/{n:02}.txt" for n in range(1, 23)],
        *[
            str(f.relative_to(public))
            for f in sorted((public / "terminal").glob("*"))
            if f.is_file()
        ],
    ]
