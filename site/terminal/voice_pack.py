"""Synthesize the terminal narration with the edition's pinned SpeechKit voice."""

import argparse
import concurrent.futures
import hashlib
import itertools
import json
import os
import re
import subprocess
import wave
from pathlib import Path

RATE = 22050
HERE = Path(__file__).resolve().parent
NAMES = {
    "printf": "print F",
    "pwd": "P W D",
    "cd": "C D",
    "pipefail": "pipe fail",
    "readonly": "read only",
    "unalias": "un alias",
    "pushd": "push D",
    "popd": "pop D",
    "dirs": "dirs",
    "elif": "else if",
    "esac": "ee sack",
    "ulimit": "you limit",
    "uniq": "unique",
    "nullglob": "null glob",
    "bg": "B G",
    "fg": "F G",
    "fc": "F C",
    "tty": "T T Y",
    "exec": "exec",
    "stderr": "standard error",
    "Bash 5.3": "Bash five point three",
    "getopts": "get opts",
    "typeset": "type set",
}


def spoken(step):
    text = step.get("spoken", step["narration"])
    for key, value in NAMES.items():
        text = re.sub(r"\b" + re.escape(key) + r"\b", value, text, flags=re.IGNORECASE)
    return text


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_chapter(n, demos, a):
    import numpy as np

    folder = a.cache / f"{n:02}"
    folder.mkdir(parents=True, exist_ok=True)
    profile = a.speechkit / "profiles/ljspeech-high.json"
    segments = [
        {"id": f"{d['id']}-{j + 1}", "text": s["narration"], "spokenText": spoken(s)}
        for d in demos
        for j, s in enumerate(d["steps"])
    ]
    request = folder / "request.json"
    request.write_text(
        json.dumps(
            {"schemaVersion": "1.0.0", "segments": segments},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    cache = folder / digest(request)[:16]
    with (folder / "voice.log").open("w") as log:
        subprocess.run(
            [
                str(a.python),
                str(a.speechkit / "src/voice.py"),
                "synthesize",
                "--runtime",
                str(a.runtime),
                "--profile",
                str(profile),
                "--script",
                str(request),
                "--out",
                str(cache),
            ],
            stdout=log,
            stderr=log,
            check=True,
        )
    pcm = []
    cursor = 0
    table = []

    def append(chunk):
        nonlocal cursor
        pcm.append(chunk)
        cursor += len(chunk)

    def silence(ms):
        append(np.zeros(round(ms * RATE / 1000), dtype="<i2"))

    for d in demos:
        begin = cursor
        part = {"id": d["id"], "begin": begin, "steps": []}
        silence(55)
        for j, s in enumerate(d["steps"]):
            f = cache / (d["id"] + "-" + str(j + 1) + ".wav")
            audit = json.loads(f.with_suffix(".wav.json").read_bytes())
            assert audit["sha256"] == digest(f) and audit["deliveryWpm"] <= 155
            with wave.open(str(f), "rb") as wav:
                assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (
                    RATE,
                    1,
                    2,
                )
                x = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").copy()
            voiced = np.flatnonzero(np.abs(x.astype(np.int32)) > 25)
            if not len(voiced):
                raise ValueError(f"Empty narration at {f}")
            x = x[
                max(0, int(voiced[0]) - round(0.075 * RATE)) : min(
                    len(x), int(voiced[-1]) + round(0.10 * RATE) + 1
                )
            ]
            ramp = min(65, len(x) // 4)
            x[:ramp] = (x[:ramp] * np.linspace(0, 1, ramp)).round().astype("<i2")
            x[-ramp:] = (x[-ramp:] * np.linspace(1, 0, ramp)).round().astype("<i2")
            assert (
                0.002 < np.sqrt(np.mean((x / 32768.0) ** 2))
                and max(abs(x.astype(np.int32))) < 32768
            )
            part["steps"].append({"start": cursor - begin, "samples": len(x)})
            append(x)
            if j + 1 < len(d["steps"]):
                silence(210)
        silence(65)
        part["samples"] = cursor - begin
        table.append(part)
    raw = np.concatenate(pcm).astype("<i2").tobytes()
    asset = a.out / f"{n:02}.flac"
    subprocess.run(
        [
            os.environ.get("FFMPEG", "ffmpeg"),
            "-v",
            "error",
            "-y",
            "-f",
            "s16le",
            "-ar",
            str(RATE),
            "-ac",
            "1",
            "-i",
            "pipe:0",
            "-c:a",
            "flac",
            "-compression_level",
            "8",
            str(asset),
        ],
        input=raw,
        check=True,
    )
    print(
        f"Chapter {n:02}: {len(segments)} voiced steps, {cursor / RATE:.1f}s",
        flush=True,
    )
    return str(n), {
        "file": asset.name,
        "sha256": digest(asset),
        "samples": cursor,
        "demos": table,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("speechkit", "runtime", "cache", "out", "python"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--jobs", type=int, default=3)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    demos = json.loads((HERE / "exercises.json").read_text())
    # The first cue is the published start of each teaching chapter.
    starts = [
        1,
        36,
        68,
        98,
        125,
        151,
        178,
        206,
        235,
        264,
        291,
        320,
        349,
        376,
        403,
        430,
        461,
    ]
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        jobs = [
            pool.submit(
                make_chapter, i + 1, [d for d in demos if lo <= d["before_cue"] < hi], a
            )
            for i, (lo, hi) in enumerate(itertools.pairwise(starts))
        ]
        index = dict(j.result() for j in jobs)
    profile = a.speechkit / "profiles/ljspeech-high.json"
    manifest = {
        "rate": RATE,
        "model_sha256": json.loads(profile.read_text())["modelSha256"],
        "profile_sha256": digest(profile),
        "script_sha256": digest(HERE / "exercises.json"),
        "chapters": index,
    }
    (a.out / "voice.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
