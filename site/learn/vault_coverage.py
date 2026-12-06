"""Search the pinned vault's transcripts and study notes and verify the cited timestamps."""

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


def audit_vault(vault, index, report, source_catalog):
    if (git(vault, "rev-parse", "HEAD").decode().strip() != VAULT
            or git(vault, "status", "--porcelain", "--", "Courses").strip()):
        raise ValueError(f"Use a clean course tree at {VAULT}")
    expected = collections.defaultdict(list)
    citations = source_catalog["graphEvidence"] + source_catalog["reviewedEvidence"]
    for key in ("additions", "inlineInput", "followUp"):
        citations += [citation for gap in report[key] for citation in gap["sources"]]
    for citation in citations:
        expected[citation["source"]].append(citation)

    paths = [
        row.decode()
        for row in git(vault, "ls-tree", "-r", "-z", "--name-only", VAULT, "Courses").split(b"\0")
        if row.endswith(b".md")
    ]
    counts = collections.Counter()
    verified = set()
    study_notes = {}
    for rel in paths:
        course, lessons, available, captions, reviewed = read_note(vault / rel)
        counts.update(courses=1, listedLessons=len(lessons), availableTranscripts=len(available),
                      timestampedCaptionBlocks=len(captions), timestampedStudyNotes=len(reviewed),
                      lessonsWithStudyNotes=len({row[0][1] for row in reviewed.values()}))
        if reviewed:
            course_slug = next(iter(lessons)).split("/")[2]
            study_notes[course_slug] = (lessons, reviewed)
        prefix = BASE + quote(rel, safe="/") + "?plain=1#L"
        rows = []
        for entries, kind in ((captions, "caption"), (reviewed, "study note")):
            for line, ((lesson, slug), timestamp, url, caption) in entries.items():
                source = prefix + str(line)
                for citation in expected.get(source, []):
                    resolved = (course, lesson, timestamp, url)
                    recorded = tuple(citation[key] for key in ("course", "lesson", "timestamp", "url"))
                    if resolved != recorded or not caption.strip() or citation.get("kind", "caption") != kind:
                        raise ValueError(f"The cited passage moved or differs: {source}")
                    verified.add(source)
                rows.append((course, lesson, caption, timestamp, url, source, slug, kind))
        index.executemany("INSERT INTO cue VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
    counts["unavailableTranscripts"] = counts["listedLessons"] - counts["availableTranscripts"]
    if report["vaultCommit"] != VAULT or counts != report["scope"] or verified != expected.keys():
        raise ValueError(f"Coverage or citations differ from the audited scope: {dict(counts)}")
    return dict(counts), len(verified), study_notes


def verify_exports(directory, report, study_notes):
    """Match the pinned study notes to timestamped cues in the original course exports."""
    citation_times = {
        (row["url"].split("?")[0], row["timestamp"]): row["captionStartMs"]
        for key in ("inlineInput", "followUp") for gap in report[key] for row in gap["sources"]
    }
    checked = 0
    for course in report["courseReview"]:
        slug = course["slug"]
        lessons, reviewed = study_notes[slug]
        course_dir = directory / slug
        toc = load(course_dir / "toc.json")
        exported = {f"/learning/{slug}/{v['slug']}" for ch in toc["chapters"] for v in ch["videos"]}
        segments = {}
        for file in course_dir.rglob("*.srt"):
            starts = []
            for h, m, s, ms in re.findall(r"^(\d+):(\d{2}):(\d{2}),(\d{3}) --> ", file.read_text(encoding="utf-8"), re.M):
                starts.append((int(h) * 3600 + int(m) * 60 + int(s)) * 1000 + int(ms))
            if not starts or file.stem in segments:
                raise ValueError(f"Empty or duplicate lesson transcript in {course_dir}")
            segments[file.stem] = starts
        if (toc["slug"] != slug or exported != lessons or len(lessons) != course["lessonsReviewed"]
                or segments.keys() != {lesson.rsplit("/", 1)[1] for lesson in lessons}
                or sum(map(len, segments.values())) != course["captionsReviewed"]
                or len(reviewed) != course["linkedNotes"]
                or len({row[0][1] for row in reviewed.values()}) != course["linkedLessons"]):
            raise ValueError(f"The recovered exports or study notes differ for {slug}")
        for (_, path), stamp, url, _ in reviewed.values():
            lesson = path.rsplit("/", 1)[1]
            seek = int(url.rsplit("=", 1)[1])
            exact = citation_times.get((url.split("?")[0], stamp))
            valid = exact in segments[lesson] and exact // 1000 == seek if exact is not None else any(
                ms // 1000 == seek for ms in segments[lesson]
            )
            if not valid:
                raise ValueError(f"No source caption starts at the recorded time: {url}")
            checked += 1
    return checked


def retrieve(index):
    terms = (HERE / "coverage-queries.tsv").read_text(encoding="utf-8").splitlines()
    source_terms = {}
    for line in terms:
        name, query = line.split("\t", 1)
        rows = index.execute(
            """SELECT course, lesson, timestamp, video, source, slug, kind,
                      snippet(cue, 2, '', '', ' … ', 35)
               FROM cue WHERE cue MATCH ?
               ORDER BY bm25(cue, 2, 7, 1), source""",
            (query,),
        )
        by_lesson = {}
        for course, lesson, timestamp, url, source, slug, kind, excerpt in rows:
            if IRRELEVANT.search(f"{course} {lesson} {excerpt}"):
                continue
            by_lesson.setdefault(slug, dict(course=course, lesson=lesson, timestamp=timestamp,
                                           url=url, source=source, kind=kind, sample=excerpt))
        source_terms[name] = {"matchedLessons": len(by_lesson), "reviewQueue": list(by_lesson.values())[:12]}
    return source_terms


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault", type=Path)
    parser.add_argument("review_queue", type=Path, help="Local file for reviewing candidate excerpts")
    parser.add_argument("--course-exports", type=Path, help="Check study-note times against the original SRT exports")
    args = parser.parse_args()
    report = load(HERE / "coverage.json")
    source_catalog = load(HERE / "sources.json")
    args.review_queue.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".vault-review-", dir=args.review_queue.parent) as directory:
        index = sqlite3.connect(Path(directory) / "vault.sqlite")
        try:
            index.execute("""CREATE VIRTUAL TABLE cue USING fts5(course, lesson, caption,
                  timestamp UNINDEXED, video UNINDEXED, source UNINDEXED, slug UNINDEXED, kind UNINDEXED,
                  tokenize='unicode61 remove_diacritics 2')""")
            counts, checked, study_notes = audit_vault(args.vault, index, report, source_catalog)
            index.commit()
            mined = retrieve(index)
        finally:
            index.close()
    args.review_queue.write_text(json.dumps(mined, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result = {"vaultCommit": VAULT, "scope": counts, "distinctPinnedAnchors": checked, "queryGroups": len(mined)}
    if args.course_exports:
        result["studyNotesCheckedAgainstExports"] = verify_exports(args.course_exports, report, study_notes)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
