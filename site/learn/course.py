"""Load the learning path and bind its teaching beats to observed guest commands."""

import hashlib
import json
import re
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
RATE = 22_050
VAULT = "9f1cba61e29a4e1c4a7a47dd2465ed482abdc391"
SPEECHKIT = "22fd8b99e4e3e5d787e9cdfe31b680684a98d9b2"
PRONUNCIATION = {
    "awk": "awk",
    "chmod": "change mode",
    "stdout": "standard output",
    "stdin": "standard input",
    "stderr": "standard error",
    "printf": "print F",
    "umask": "you mask",
    "unalias": "un alias",
    "POSIX": "PAH zicks",
    "PID": "P I D",
    "PATH": "path",
    "CSV": "C S V",
    "TSV": "T S V",
    "JSON": "jay son",
    "CLI": "C L I",
    "TTY": "T T Y",
    "ShellCheck": "shell check",
    "uniq": "unique",
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def packed(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def filename(number):
    return f"chapter-{number:02d}"


def chapter_ranges(chapters, duration):
    ends = [chapter["recordingStartMs"] for chapter in chapters[1:]] + [duration]
    for chapter, end in zip(chapters, ends, strict=True):
        yield chapter, chapter["recordingStartMs"], end


def chapters():
    catalog = tomllib.loads((HERE / "curriculum.toml").read_text(encoding="utf-8"))
    voices = tomllib.loads((HERE / "demo-narration.toml").read_text(encoding="utf-8"))
    demos = {row["id"]: row for row in load(HERE.parent / "terminal/exercises.json")}
    extensions = tomllib.loads((HERE / "curriculum-extensions.toml").read_text(encoding="utf-8"))
    catalog["chapter"].extend(extensions["chapter"])
    for demo in load(HERE / "extension-exercises.json"):
        demos[demo["id"]] = demo
        voices[demo["id"]] = [step["narration"] for step in demo["steps"]]
    used = [key for chapter in catalog["chapter"] for key in chapter["demos"]]
    if len(used) != len(demos) or set(used) != set(demos) or set(voices) != set(demos):
        raise ValueError("The chapter plan must present every verified guest demonstration once")
    for chapter in catalog["chapter"]:
        if len(chapter["demos"]) > len(chapter["scene"]):
            raise ValueError(f"Add a teaching scene before each demonstration in {chapter['title']}")
        for key in chapter["demos"]:
            if len(voices[key]) != len(demos[key]["steps"]):
                raise ValueError(f"Each step needs a separate narration in {key}")
    built = []
    for number, chapter in enumerate(catalog["chapter"], 1):
        beats = []
        for index, scene in enumerate(chapter["scene"]):
            beats.append({**scene, "id": f"c{number:02}-concept-{index + 1}", "kind": "concept"})
            if index >= len(chapter["demos"]):
                continue
            key = chapter["demos"][index]
            demo = demos[key]
            for step, (record, voice) in enumerate(zip(demo["steps"], voices[key], strict=True)):
                beats.append({
                    "id": f"c{number:02}-{key}-{step + 1}",
                    "title": demo["title"],
                    "kind": "terminal",
                    "example": key,
                    "step": step,
                    "covers": demo["covers"] if step == 0 else [],
                    "code": record["code"],
                    "voice": voice,
                })
        built.append({
            **{key: chapter[key] for key in ("title", "level", "outcome", "lab")},
            "number": number,
            "beats": beats,
        })
    return built


def spoken_text(text):
    for word, phonetic in PRONUNCIATION.items():
        text = re.sub(r"\b" + re.escape(word) + r"\b", phonetic, text)
    return text


def script(chapter):
    segments = []
    for beat in chapter["beats"]:
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", beat["voice"])
        middle = (len(sentences) + 1) // 2
        passages = [" ".join(sentences[:middle]), " ".join(sentences[middle:])]
        if len(sentences) < 4:
            passages = [beat["voice"]]
        for index, text in enumerate(passages, 1):
            segments.append({"id": beat["id"] + f"-v{index}", "text": text, "spokenText": spoken_text(text)})
    return {"schemaVersion": "1.0.0", "segments": segments}
