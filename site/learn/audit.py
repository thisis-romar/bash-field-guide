"""Retrieve teaching evidence from every available transcript in the pinned vault."""

import argparse
import collections
import html
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from course import VAULT, chapters, load

RULES = {
    "terminal": r"terminal emulator|command prompt.{0,75}(?:shell|command)|shell.{0,75}(?:terminal window|keystrokes|prompt)|(?:console|terminal) window.{0,70}(?:shell|command)",
    "history": r"reverse.i.search|\breadline\b|(?:command|shell|bash) history|tab complet(?:ion|e)|backward search.{0,50}history",
    "command-lookup": r"\bPATH\b.{0,85}\b(?:find|search|look|directory|executable|order|binary)|(?:executable|command).{0,60}(?:defined as a function|shell builtin|type -a|command -v)|\balias\b.{0,75}(?:shell|profile|command)",
    "exit-status": r"\b(?:exit status|exit code|return status|\$\?).{0,110}(?:non.zero|success|fail|zero|one|value)|\b(?:success|failure|zero|non.zero).{0,75}\b(?:exit status|exit code|return status)",
    "paths": r"(?:relative|absolute) path.{0,100}(?:current|working|directory|slash)|(?:working|current) directory.{0,60}(?:relative|pwd|dot dot)",
    "globbing": r"\b(?:glob(?:bing|star)|wildcard|asterisk).{0,90}\b(?:shell|matches?|expands?|file(?:name)?s|argument)|\b(?:shell|matches?|expands?|filenames?).{0,75}\b(?:glob(?:bing|star)|wildcard)|\b(?:dotglob|nullglob|failglob)\b",
    "permissions": r"chmod.{0,95}(?:permission|execut|read|write|\+x)|(?:permission|execut).{0,85}chmod|\bumask\b",
    "quoting": r"(?:single|double) quot(?:es?|ing).{0,95}(?:argument|space|shell|expand|wildcard|variable|literal)|(?:space in (?:the )?(?:name|path)|shell|arguments?)\b.{0,80}(?:single|double) quotes?|quot(?:es|ing|ed).{0,65}(?:as a single argument|spaces in|wildcard|shell expansion)",
    "expansion": r"\b(?:parameter|brace|tilde|arithmetic|variable) expansion\b|\bword splitting\b|\b(?:default value|unset variable).{0,60}(?:dollar sign|parameter expansion)",
    "arrays": r"(?:bash|shell).{0,100}(?:associative array|indexed array|array element|dollar at)|\b(?:mapfile|readarray|indexed array|associative array|quoted dollar at)\b",
    "subshell": r"\bsubshell\b|\bcommand substitution\b",
    "streams": r"(?:standard input|stdin).{0,95}(?:standard output|standard error)|(?:stdout|standard output).{0,100}(?:stderr|standard error)|\bfile descriptor.{0,65}(?:shell|process|stdin|stdout|stderr)",
    "redirection": r"redirect.{0,95}(?:stdout|stderr|output|input|file|descriptor)|(?:output|input|stderr|stdout).{0,85}redirect|(?:greater.than|less.than).{0,75}(?:output|input|redirect|append)|(?:write|save).{0,45}(?:first \d+ lines|command output).{0,45}(?:a|the) file|\bhead\b.{0,45}\b(?:rows|lines)\b.{0,80}\b(?:file|redirect)\b",
    "pipelines": r"\bpipe(?:d|s|ing)?\b.{0,90}\b(?:output|input|grep|wc|sort|tail|awk|more|less|tee)\b|\b(?:output|grep|wc|sort|tail|awk).{0,65}\bpipe\b|\bpipe (?:operator|character)\b",
    "environment": r"\bexport\b.{0,95}(?:PATH|environment|variable|shell)|(?:environment variable|PATH|environment|child process).{0,85}\bexport\b|environment.{0,80}(?:child process|inherit|parent shell)",
    "startup": r"\b(?:\.bashrc|\.bash_profile|BASH_ENV|login shell|startup file|shell startup|\.zshrc|\.zprofile|interactive shell)\b",
    "interpreters": r"\b(?:shebang|hash bang|hashbang)\b|/usr/bin/env\s+(?:bash|sh)|(?:shell script|interpreter).{0,85}(?:first line|bin bash|bin sh|execute|source command)|(?:dot command|\bsource\b).{0,60}(?:current shell|script)",
    "portability": r"\b(?:POSIX shell|shell form|exec form)\b|(?:dash|zsh|/bin/sh).{0,75}(?:Bash|shell|interpreter)|(?:Bash|shell).{0,70}(?:portable|different shells|command module|shell module|interpreter path)",
    "conditions": r"\b(?:shell|bash|exit status|exit code).{0,80}\b(?:if statement|conditional|then|double brackets|&&|short.circuit)|\b(?:if statement|conditional|double brackets|double ampersand).{0,85}\b(?:bash|shell|exit status|exit code|command succeeds)",
    "arithmetic": r"\b(?:arithmetic expansion|arithmetic evaluation|shell arithmetic|Bash arithmetic|double parentheses)\b|(?:bash|shell).{0,65}(?:integer attribute|base ten|numeric comparison)",
    "loops": r"\b(?:for|while|until) loop.{0,85}\b(?:bash|shell|read command|file names)|\b(?:bash|shell).{0,75}\b(?:for|while|until) loop",
    "functions": r"\b(?:bash|shell) function\b|(?:local variable|function argument|dollar one).{0,75}\b(?:bash|shell)\b",
    "options": r"\b(?:getopts|OPTARG|OPTIND|positional parameters|positional arguments|dollar one|dollar at)\b",
    "filters": r"\b(?:grep|sed|awk|uniq|sort|wc|head|tail|cut|xargs)\b.{0,70}\b(?:lines|fields|column|filter|matches|text|sort|output|records|counts)\b",
    "files": r"\b(?:mktemp|atomic rename|temporary file).{0,95}(?:shell|bash|write|report|file|rename|move)|(?:shell|bash|file).{0,70}(?:mktemp|atomic rename)",
    "signals": r"\b(?:SIGINT|SIGTERM|SIGKILL|SIGTSTP).{0,95}(?:process|signal|graceful|exit|trap)|\b(?:signal|process|exit|trap).{0,65}\b(?:SIGINT|SIGTERM|SIGKILL|SIGTSTP)|\btrap\b.{0,75}\b(?:exit|signal|shell|cleanup)\b",
    "shell-options": r"\b(?:pipefail|errexit|nounset|set -[eux]|shopt|nullglob)\b",
    "jobs": r"\b(?:job control|foreground job|background process|background job|process group)\b|\b(?:foreground|background|ampersand).{0,85}\b(?:shell|process ID|job)",
    "timing": r"\b(?:time command|time builtin|time keyword|times builtin|CPU time).{0,70}(?:command|system|user|pipeline|shell|takes|spent)",
    "regex": r"(?:grep|bash|globbing|double brackets|sed|awk).{0,100}(?:regular expression|regex)|(?:regular expression|regex).{0,100}(?:grep|bash|globbing|double brackets|sed|awk)",
    "process-substitution": r"\b(?:process substitution|named pipe|coprocess).{0,100}|(?:tee|diff).{0,75}\b(?:substitution|descriptor)",
    "concurrency": r"(?:parallel|concurrent).{0,90}(?:bash|shell|worker|background process)|(?:wait command|worker pool|background (?:job|process)).{0,85}(?:finish|wait|complete|limit)",
    "testing": r"\bShellCheck\b|(?:shell script|bash script|shellcheck).{0,85}(?:test|lint|validate|debug|trace)|(?:test|lint|validate|debug|trace).{0,85}(?:shell script|bash script|shellcheck)",
}
GRAPH_TOPICS = {
    "Terminal sessions": "terminal",
    "Permissions": "permissions",
    "Standard streams": "streams",
    "Command lookup": "command-lookup",
    "Script execution": "interpreters",
    "Startup scripts": "startup",
    "Exit status": "exit-status",
    "Command history": "history",
    "Shell environment": "environment",
    "Standard input": "streams",
    "Pipelines": "pipelines",
    "Command-line filters": "filters",
    "Output redirection": "redirection",
    "Shell environments": "environment",
    "Globbing and quoting": "globbing",
    "Shell expansion": "expansion",
    "Signals": "signals",
    "Input redirection": "redirection",
    "Reusable shell scripts": "interpreters",
    "Argument quoting": "quoting",
    "Conditional execution": "conditions",
}

HEADING = re.compile(r"^#### \[(.*?)\]\((https://www\.linkedin\.com/learning/[^)]+)\)")
CAPTION = re.compile(r"^>\s*\*\*\[([\d:]+)\]\((https://www\.linkedin\.com/learning/[^)]+)\)\*\*[ \t]*(.*)")
LINK = re.compile(r"\[([^]\n]+)\]\((?:[^()\s]|\([^()\s]*\))+\)")
WIKI = re.compile(r"\[\[([^]|]+)(?:\|([^]]+))?\]\]")
RULES = {key: re.compile(pattern, re.I) for key, pattern in RULES.items()}
SHELL = re.compile(r"\b(?:shell|terminal|bash|zsh|posix|unix|linux|command.line)\b", re.I)
EXPLAIN = re.compile(r"\b(?:means|so that|because|sends?|passes?|copies|creates?|returns?|records?|writes?|reads?|uses?|selects?|allows?|runs?|checks?|opens?|inherits?)\b", re.I)
OFFENSIVE = re.compile(r"\b(?:exploit(?:s|ing|ation)?|reverse shell|penetration testing|ethical hacking|SQL injection|denial of service|password cracking|metasploit|malware|evasion)\b", re.I)
TRANSCRIPT = "> [!transcript]- Transcript"
BASE = "https://github.com/thisis-romar/linkedin-learning-vault/blob/" + VAULT + "/"


def visible(text):
    return html.unescape(LINK.sub(r"\1", WIKI.sub(lambda m: m[2] or m[1], text))).strip()


def git(vault, *args):
    return subprocess.check_output(["git", "-C", str(vault), *args])


def caption_url(url, stamp):
    parts = urlsplit(html.unescape(url))
    seconds = 0
    for unit in stamp.split(":"):
        seconds = seconds * 60 + int(unit)
    seek = parse_qs(parts.query).get("seekTo", [str(seconds)])[0]
    return f"https://www.linkedin.com{parts.path}?seekTo={int(seek)}"


def read_note(path):
    title = path.stem
    lessons = set()
    transcripts = set()
    captions = {}
    reviewed = {}
    lesson = None
    block = None
    for line, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if raw.startswith("# "):
            title = visible(raw[2:])
        if (heading := HEADING.match(raw)):
            lesson = (visible(heading[1]), urlsplit(heading[2]).path)
            lessons.add(lesson[1])
        elif raw.startswith(("# ", "## ", "### ", "#### ")):
            lesson = None
        if raw in (TRANSCRIPT, "> [!note] Reviewed lesson evidence"):
            block = raw
        elif block and raw.startswith(">") and not raw.startswith("> [!") and lesson:
            if block == TRANSCRIPT and raw[1:].strip():
                transcripts.add(lesson[1])
            if (cap := CAPTION.match(raw)):
                text = visible(cap[3])
                stamp, url = cap[1], cap[2]
                if block == TRANSCRIPT:
                    captions[line] = (lesson, stamp, caption_url(url, stamp), text)
                else:
                    seconds = 0
                    for unit in stamp.split(":"):
                        seconds = seconds * 60 + int(unit)
                    if url != f"https://www.linkedin.com{lesson[1]}?seekTo={seconds}" or not text:
                        raise ValueError(f"Reviewed note has an invalid lesson timestamp at {path}:{line}")
                    reviewed[line] = (lesson, stamp, url, text)
            elif block != TRANSCRIPT and raw[1:].strip():
                raise ValueError(f"Reviewed note needs a timestamp at {path}:{line}")
        else:
            block = None
    return title, lessons, transcripts, captions, reviewed


def graph_records(graph):
    if graph["mode"] != "concept_inventory" or graph["status"] != "answered" or graph["vaultCommit"] != VAULT:
        raise ValueError("Expected a successful pinned Graph Ask concept inventory")
    for course in graph["courses"]:
        for evidence in course["evidence"]:
            url = evidence["source"]
            parsed = urlsplit(url)
            base = urlsplit(BASE)
            if parsed.netloc != base.netloc or not parsed.path.startswith(base.path):
                raise ValueError(f"Graph evidence escaped the vault pin: {url}")
            yield {
                "topic": GRAPH_TOPICS[evidence["topic"]],
                "course": course["title"],
                "lesson": evidence["lesson"],
                "timestamp": evidence["timestamp"],
                "url": evidence["url"],
                "source": "https://github.com" + quote(unquote(parsed.path), safe="/") + "?plain=1#" + parsed.fragment,
                "teaches": evidence["explanation"],
            }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("vault", type=Path)
    cli.add_argument("graph", type=Path)
    cli.add_argument("output", type=Path)
    a = cli.parse_args()
    if git(a.vault, "rev-parse", "HEAD").decode().strip() != VAULT or git(a.vault, "status", "--porcelain", "--", "Courses").strip():
        raise ValueError(f"Check out clean vault courses at {VAULT}")
    topics = {topic for ch in chapters() for beat in ch["beats"] for topic in beat.get("topics", [])}
    if topics != RULES.keys():
        raise ValueError(f"Curriculum and retrieval topics differ: {topics ^ RULES.keys()}")
    graph = load(a.graph)
    expected = {row["source"]: row for row in graph_records(graph)}
    release = load(Path(__file__).with_name("sources.json"))
    reviewed = {row["source"]: row for row in release["reviewedEvidence"]}
    if release["vaultCommit"] != VAULT:
        raise ValueError("Reviewed evidence uses another vault pin")
    confirmed = {}
    confirmed_reviewed = set()
    relative = [item.decode() for item in git(a.vault, "ls-tree", "-r", "-z", "--name-only", VAULT, "Courses").split(b"\0") if item.endswith(b".md")]
    ranked = collections.defaultdict(dict)
    coverage = collections.Counter()
    title_hits = collections.defaultdict(set)
    for rel in relative:
        title, lessons, transcripts, captions, _ = read_note(a.vault / rel)
        coverage.update(courses=1, lessons=len(lessons), transcribed=len(transcripts), captionBlocks=len(captions))
        prefix = BASE + quote(rel, safe="/") + "?plain=1#L"
        for number, ((lesson, lesson_path), stamp, video, text) in captions.items():
            source = prefix + str(number)
            if source in expected:
                graph_row = expected[source]
                if graph_row["url"] != video or not text:
                    raise ValueError(f"Graph citation differs from the pinned caption: {source}")
                confirmed[source] = graph_row
            if source in reviewed:
                if reviewed[source]["url"] != video or not text:
                    raise ValueError(f"Reviewed citation differs from the pinned caption: {source}")
                confirmed_reviewed.add(source)
            if OFFENSIVE.search(title) or OFFENSIVE.search(lesson) or OFFENSIVE.search(text):
                continue
            for key, rule in RULES.items():
                if (match := rule.search(text)) is None:
                    if key != "loops" or not SHELL.search(text + " " + title):
                        continue
                    if not re.search(r"\b(for|while|until) loop\b", lesson, re.I):
                        continue
                    match = re.search(r"\b(?:loop|iterat)s?\w*\b", text, re.I)
                    if match is None:
                        continue
                concept_heading = bool(rule.search(lesson)) or (
                    key == "loops" and re.search(r"\b(for|while|until) loop\b", lesson, re.I) is not None
                )
                context = bool(SHELL.search(text) or SHELL.search(lesson) or SHELL.search(title))
                if key == "arrays" and not context:
                    continue
                excerpt = text[max(0, match.start() - 90):min(len(text), match.end() + 175)]
                score = (6 * concept_heading + 4 * context + 3 * bool(EXPLAIN.search(excerpt))
                         + min(4, len(match.group().split()) // 4))
                title_hits[key].add(lesson_path)
                prev = ranked[key].get(lesson_path)
                if prev is None or score > prev["score"]:
                    ranked[key][lesson_path] = {"score": score, "course": title, "lesson": lesson,
                                                "timestamp": stamp, "url": video, "source": source,
                                                "sample": excerpt}
    if confirmed.keys() != expected.keys():
        raise ValueError(f"Unresolved graph citations: {expected.keys() - confirmed.keys()}")
    if confirmed_reviewed != reviewed.keys():
        raise ValueError(f"Unresolved reviewed citations: {reviewed.keys() - confirmed_reviewed}")
    if coverage["transcribed"] != graph["totals"]["transcriptLessons"] or coverage["courses"] != graph["totals"]["courseNotes"]:
        raise ValueError(f"Vault counts disagree with Graph Ask: {dict(coverage)}")
    registry = {
        "vaultCommit": VAULT,
        "counts": {**coverage, "transcriptsUnavailable": coverage["lessons"] - coverage["transcribed"]},
        "graphCourses": len(graph["courses"]),
        "reviewedCitationsVerified": len(confirmed_reviewed),
        "graphEvidence": list(confirmed.values()),
        "retrieval": {topic: len(title_hits[topic]) for topic in sorted(topics)},
        "candidates": {topic: sorted(ranked[topic].values(), key=lambda x: (-x["score"], x["url"]))[:12]
                       for topic in sorted(topics)},
    }
    a.output.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: registry[key] for key in ("counts", "graphCourses", "retrieval")}, indent=2))


if __name__ == "__main__":
    main()
