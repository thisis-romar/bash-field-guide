"""Generate an offline, sample-timed SpeechKit voice pack for Pages."""

import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

from course import RATE, SPEECHKIT, chapters, digest, filename, load, packed, script


def render(chapter, args):
    name = filename(chapter["number"])
    request = packed(script(chapter))
    request_sha = digest(request)
    if prior := args.previous.get(name):
        source = args.reuse / prior["file"]
        if prior["scriptSha256"] == request_sha and digest(source.read_bytes()) == prior["sha256"]:
            target = args.output / prior["file"]
            if source.resolve() != target.resolve():
                shutil.copyfile(source, target)
            print(f"{name}: copied the verified original voice", flush=True)
            return name, prior
    folder = args.cache / name / request_sha
    folder.mkdir(parents=True, exist_ok=True)
    request_path = folder / "request.json"
    request_path.write_bytes(request)
    clips = folder / "clips"
    with (folder / "voice.log").open("w", encoding="utf-8") as log:
        command = [
            args.python, args.speechkit / "speechkit/src/voice.py", "synthesize",
            "--runtime", args.runtime,
            "--profile", args.speechkit / "speechkit/profiles/ljspeech-high.json",
            "--script", request_path, "--out", clips,
        ]
        result = subprocess.run(list(map(str, command)), stdout=log, stderr=log)
        if result.returncode:
            raise RuntimeError(f"SpeechKit failed in {name}. See {log.name}")

    blocks = []
    rows = []
    cursor = 0
    peak = 0
    max_wpm = 0
    previous_beat = None

    for item in script(chapter)["segments"]:
        beat, _, _ = item["id"].rpartition("-v")
        delay = 230 if beat != previous_beat else 145
        silence = np.zeros(round(delay * RATE / 1000), dtype="<i2")
        blocks.append(silence)
        cursor += len(silence)
        wav_path = clips / (item["id"] + ".wav")
        record = load(wav_path.with_suffix(".wav.json"))
        if record["sha256"] != digest(wav_path.read_bytes()) or record["deliveryWpm"] > 155:
            raise ValueError(f"Unverified SpeechKit clip {wav_path}")
        with wave.open(str(wav_path), "rb") as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (RATE, 1, 2):
                raise ValueError(f"Unexpected sample format in {wav_path}")
            pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").copy()
        content = np.flatnonzero(np.abs(pcm.astype(np.int32)) > 25)
        if not len(content):
            raise ValueError(f"Speech clip is silent in {wav_path}")
        pcm = pcm[max(0, content[0] - round(.07 * RATE)):
                  min(len(pcm), content[-1] + round(.085 * RATE) + 1)]
        ramp = min(round(.003 * RATE), len(pcm) // 4)
        # Taper only the retained quiet edges, where sentences have already finished.
        fade = np.linspace(0, 1, ramp)
        pcm[:ramp] = (pcm[:ramp] * fade).round().astype("<i2")
        pcm[-ramp:] = (pcm[-ramp:] * fade[::-1]).round().astype("<i2")
        peak = max(peak, int(np.max(np.abs(pcm.astype(np.int32)))))
        max_wpm = max(max_wpm, record["deliveryWpm"])
        rows.append({"id": item["id"], "start": cursor, "end": cursor + len(pcm)})
        blocks.append(pcm)
        cursor += len(pcm)
        previous_beat = beat

    blocks.append(np.zeros(round(.36 * RATE), dtype="<i2"))
    pcm = np.concatenate(blocks)
    path = args.output / f"{name}.flac"
    subprocess.run(
        [os.getenv("FFMPEG", "ffmpeg"), "-v", "error", "-y", "-f", "s16le",
         "-ar", str(RATE), "-ac", "1", "-i", "pipe:0", "-c:a", "flac",
         "-compression_level", "7", str(path)],
        input=pcm.tobytes(), check=True,
    )
    print(f"{name}: {len(rows)} clips, {len(pcm)/RATE:.1f} seconds, peak {peak}", flush=True)
    return name, {
        "file": path.name, "sha256": digest(path.read_bytes()), "scriptSha256": request_sha,
        "samples": len(pcm), "clips": rows, "peak": peak, "maxWpm": round(max_wpm, 2),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for param in ("speechkit", "runtime", "cache", "python", "output"):
        ap.add_argument("--" + param, type=Path, required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--reuse", type=Path, help="Keep matching chapters from a verified voice pack")
    a = ap.parse_args()
    a.previous = {}
    if a.reuse:
        previous = load(a.reuse / "manifest.json")
        if (previous["speechkit"], previous["sampleRate"]) != (SPEECHKIT, RATE):
            raise ValueError("Previous voice pack uses a different SpeechKit version or sample rate")
        a.previous = previous["chapters"]
    revision = subprocess.check_output(
        ["git", "-C", a.speechkit, "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != SPEECHKIT:
        raise ValueError(f"SpeechKit must be checked out at {SPEECHKIT}")
    a.output.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as executor:
        results = dict(executor.map(lambda row: render(row, a), chapters()))
    manifest = {"speechkit": SPEECHKIT, "sampleRate": RATE, "chapters": results}
    (a.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
