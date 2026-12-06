"""Search the entire pinned vault and recheck each course addition's exact caption."""

import argparse
import collections
import json
import re
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

from audit import BASE, VAULT, git, read_note
from course import HERE, load

IRRELEVANT = re.compile(
    r"exploit|ethical hacking|penetration testing|pen testing|password cracking|"
    r"reverse shell|malware|sql injection|ransomware|denial of service|meterpreter",
    re.I,
)


def audit_vault(vault, index, report):
    if (git(vault, "rev-parse", "HEAD").decode().strip() != VAULT
            or git(vault, "status", "--porcelain", "--", "Courses").strip()):
        raise ValueError(f"Use a clean course tree at {VAULT}")
    expected = collections.defaultdict(list)
    for gap in report["additions"]:
        for citation in gap["sources"]:
            expected[citation["source"]].append(citation)

    paths = [
        row.decode()
        for row in git(vault, "ls-tree", "-r", "-z", "--name-only", VAULT, "Courses").split(b"\0")
        if row.endswith(b".md")
    ]
    counts = collections.Counter()
    verified = set()
    for rel in paths:
        course, lessons, available, captions = read_note(vault / rel)
        counts.update(courses=1, listedLessons=len(lessons), availableTranscripts=len(available),
                      timestampedCaptionBlocks=len(captions))
        prefix = BASE + quote(rel, safe="/") + "?plain=1#L"
        rows = []
        for line, ((lesson, slug), timestamp, url, caption) in captions.items():
            source = prefix + str(line)
            for citation in expected.get(source, []):
                resolved = (course, lesson, timestamp, url)
                recorded = tuple(citation[key] for key in ("course", "lesson", "timestamp", "url"))
                if resolved != recorded or not caption.strip():
                    raise ValueError(f"The cited passage moved or differs: {source}")
                verified.add(source)
            rows.append((course, lesson, caption, timestamp, url, source, slug))
        index.executemany("INSERT INTO cue VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
    counts["unavailableTranscripts"] = counts["listedLessons"] - counts["availableTranscripts"]
    if report["vaultCommit"] != VAULT or counts != report["scope"] or verified != expected.keys():
        raise ValueError(f"Coverage or citations differ from the audited scope: {dict(counts)}")
    return dict(counts), len(verified)


def retrieve(index):
    terms = (HERE / "coverage-queries.tsv").read_text(encoding="utf-8").splitlines()
    source_terms = {}
    for line in terms:
        name, query = line.split("\t", 1)
        rows = index.execute(
            """SELECT course, lesson, timestamp, video, source, slug,
                      snippet(cue, 2, '', '', ' … ', 35)
               FROM cue WHERE cue MATCH ?
               ORDER BY bm25(cue, 2, 7, 1), source""",
            (query,),
        )
        by_lesson = {}
        for course, lesson, timestamp, url, source, slug, excerpt in rows:
            if IRRELEVANT.search(f"{course} {lesson} {excerpt}"):
                continue
            by_lesson.setdefault(slug, dict(course=course, lesson=lesson, timestamp=timestamp,
                                           url=url, source=source, sample=excerpt))
        source_terms[name] = {"matchedLessons": len(by_lesson), "reviewQueue": list(by_lesson.values())[:12]}
    return source_terms


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault", type=Path)
    parser.add_argument("review_queue", type=Path, help="Local file for reviewing candidate excerpts")
    args = parser.parse_args()
    report = load(HERE / "coverage.json")
    args.review_queue.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".vault-review-", dir=args.review_queue.parent) as directory:
        index = sqlite3.connect(Path(directory) / "vault.sqlite")
        try:
            index.execute("""CREATE VIRTUAL TABLE cue USING fts5(course, lesson, caption,
                  timestamp UNINDEXED, video UNINDEXED, source UNINDEXED, slug UNINDEXED,
                  tokenize='unicode61 remove_diacritics 2')""")
            counts, checked = audit_vault(args.vault, index, report)
            index.commit()
            mined = retrieve(index)
        finally:
            index.close()
    args.review_queue.write_text(json.dumps(mined, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"scope": counts, "distinctCaptionAnchors": checked, "queryGroups": len(mined)}, indent=2))


if __name__ == "__main__":
    main()
