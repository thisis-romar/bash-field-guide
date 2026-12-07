"""Check decoded films, caption parity, motion, source frames, and the voice joins."""

import argparse
import concurrent.futures
from io import BytesIO
import json
import os
import re
import subprocess
from array import array
from html import unescape
from pathlib import Path

from PIL import Image, ImageChops

from course import RATE, chapter_ranges, digest, filename, load

FFMPEG = os.getenv("FFMPEG", "ffmpeg")


def run(*args):
    return subprocess.check_output([FFMPEG, "-v", "error", "-nostdin", *map(str, args)])


def pixels(video, now):
    raw = run("-ss", f"{now / 1000:.3f}", "-i", video, "-frames:v", 1,
              "-vf", "scale=320:180", "-f", "image2pipe", "-c:v", "png", "pipe:1")
    return Image.open(BytesIO(raw)).convert("RGB")


def difference(left, right):
    grayscale = ImageChops.difference(left, right).convert("L")
    return sum(grayscale.histogram()[14:])


def lines(vtt):
    return [" ".join(section.splitlines()[1:]) for section in vtt.strip().split("\n\n") if " --> " in section]


def verify_film(ch, dest, source_root):
    name = filename(ch["number"])
    video = dest / f"{name}.mp4"
    vtt = dest / f"{name}.vtt"
    expected = lines(vtt.read_text(encoding="utf-8"))
    actual = lines(run("-i", video, "-map", "0:s:0", "-f", "webvtt", "pipe:1").decode())
    if actual != expected:
        raise ValueError(f"Caption track mismatch: {name}")
    run("-i", video, "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-")
    first = ch["beats"][0]["startMs"]
    motion = difference(pixels(video, first + 930), pixels(video, first + 2350))
    if motion < 85:
        raise ValueError(f"Chapter motion threshold failed: {name}: {motion}")
    figures = [figure for beat in ch["beats"] for figure in beat.get("figures", [])]
    for fig in figures:
        asset = source_root / fig["image"]
        if digest(asset.read_bytes()) != fig["sha256"]:
            raise ValueError(f"Source image digest differs for {fig['id']}")
        after = pixels(video, fig["screenStart"] + 750)
        # The source card has a light paper surround and the lecture plate is dark.
        if sum(after.getpixel((8, 8))) < 660:
            raise ValueError(f"Missing source frame in {name}: {fig['id']}")
    return {"chapter": ch["number"], "captionCues": len(actual), "motionPixels": motion, "sourceFigures": len(figures)}


def voice_receipt(chapter, voice):
    headroom, gaps = [], []
    entry = load(voice / "manifest.json")["chapters"][filename(chapter["number"])]
    raw = run("-i", voice / entry["file"], "-ac", 1, "-ar", RATE, "-f", "s16le", "pipe:1")
    samples = array("h")
    samples.frombytes(raw)
    if len(samples) != entry["samples"]:
        raise ValueError(f"Unexpected sample count: {entry['file']}")
    for prev, nxt in zip(entry["clips"], entry["clips"][1:]):
        start, end = prev["end"], nxt["start"]
        gaps.append(round((end - start) * 1000 / RATE))
        headroom.append(max(abs(x) for x in samples[start:end]))
    if min(gaps) < 140 or max(headroom) != 0 or not 1 < entry["peak"] < 32767:
        raise ValueError(f"Voice boundary or level check failed: {entry['file']}")
    return len(gaps)


def verify_course_movie(edition, media):
    movie = media / "course.mp4"
    probe = json.loads(subprocess.check_output([
        os.getenv("FFPROBE", "ffprobe"), "-v", "error", "-select_streams", "v:0",
        "-show_packets", "-show_chapters",
        "-show_entries", "format=duration:packet=pts_time,flags:chapter=start_time,end_time:chapter_tags=title",
        "-of", "json", movie,
    ]))
    duration = edition["durationMs"]
    if abs(float(probe["format"]["duration"]) * 1000 - duration) > 34:
        raise ValueError("Full-course video duration differs from the recording clock")
    starts = [float(packet["pts_time"]) * 1000 for packet in probe["packets"] if "K" in packet["flags"]]
    for (chapter, start, end), mark in zip(chapter_ranges(edition["chapters"], duration), probe["chapters"], strict=True):
        name = filename(chapter["number"])
        title = f"{chapter['number']:02} · {chapter['title']}"
        if (round(float(mark["start_time"]) * 1000) != start
                or round(float(mark["end_time"]) * 1000) != end
                or mark["tags"]["title"] != title
                or min(abs(frame - start) for frame in starts) > 2):
            raise ValueError(f"Full-course chapter boundary mismatch at {name}")
        at = 1207
        if difference(pixels(movie, start + at), pixels(media / f"{name}.mp4", at)):
            raise ValueError(f"Full-course video does not show {name} at its chapter boundary")

    def encoded_audio(path):
        return run("-i", path, "-map", "0:a:0", "-c:a", "copy", "-f", "hash", "pipe:1")

    if encoded_audio(movie) != encoded_audio(media / "recording.m4a"):
        raise ValueError("Full-course video audio differs from the continuous recording")
    captions = run("-i", movie, "-map", "0:s:0", "-f", "webvtt", "pipe:1").decode()
    if lines(captions) != lines((media / "recording.vtt").read_text(encoding="utf-8")):
        raise ValueError("Full-course video caption track differs from the recording captions")
    print(f"Verified the continuous video and all {len(probe['chapters'])} chapter markers.", flush=True)


def verify_word_tracks(edition, media):
    active = re.compile(
        r"^(\d+:\d\d:\d\d\.\d{3}) --> [^\n]+\n[^\n]*<c\.spoken><u>([^<]+)</u></c>", re.M
    )

    def marked(path, offset=0):
        cues = []
        for timecode, word in active.findall(path.read_text(encoding="utf-8")):
            hours, minutes, seconds = timecode.split(":")
            millis = int(hours) * 3_600_000 + int(minutes) * 60_000 + round(float(seconds) * 1000)
            cues.append((offset + millis, unescape(word)))
        return cues

    expected = []
    for ch in edition["chapters"]:
        name = filename(ch["number"])
        words = [word for beat in ch["beats"] for clip in beat["clips"] for word in clip["text"].split()]
        chapter = marked(media / f"{name}.words.vtt", ch["recordingStartMs"])
        if [word for _, word in chapter] != words:
            raise ValueError(f"Word highlighting is incomplete in {name}")
        expected.extend(chapter)
    if marked(media / "recording.words.vtt") != expected:
        raise ValueError("Continuous word highlights differ from the chapter tracks")
    print(f"Verified {len(expected):,} word highlights on the chapter and continuous clocks.", flush=True)
    return len(expected)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("public", type=Path)
    ap.add_argument("voice", type=Path)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    public = a.public.resolve()
    version = public / "learn/v2"
    media = version / "media"
    edition = load(version / "edition.json")
    chapters = edition["chapters"]
    timed_words = verify_word_tracks(edition, media)
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        checks = list(pool.map(lambda ch: verify_film(ch, media, public), chapters))
        joins = sum(pool.map(lambda ch: voice_receipt(ch, a.voice), chapters))
    continuous = run("-i", media / "recording.m4a", "-map", "0:a:0",
                     "-ac", 1, "-ar", RATE, "-f", "s16le", "pipe:1")
    if abs(len(continuous) // 2 - sum(ch["samples"] for ch in chapters)) > 1024:
        raise ValueError("Combined recording length drifted from its chapter markers")
    verify_course_movie(edition, media)

    for chapter_no, beat_id, offsets in [
        (3, "c03-concept-1", (1200, 3100)),
        (4, "c04-concept-2", (600, 2070)),
        (14, "c14-concept-3", (3550, 5510)),
    ]:
        chapter = chapters[chapter_no - 1]
        scene = next(beat for beat in chapter["beats"] if beat["id"] == beat_id)
        film = media / (filename(chapter_no) + ".mp4")
        a_ms, b_ms = [scene["startMs"] + offset for offset in offsets]
        if difference(pixels(film, a_ms), pixels(film, b_ms)) < 85:
            raise ValueError(f"Teaching transition absent in {beat_id}")
    status = {"durationMs": edition["durationMs"], "quietVoiceJoins": joins, "timedWords": timed_words,
              "chapters": checks, "figures": sum(ch["sourceFigures"] for ch in checks)}
    (version / "checks.json").write_text(json.dumps(status, indent=2) + "\n")
    print(f"Verified {len(checks)} films, {status['figures']} placed source figures, and {joins} quiet voice joins.")


if __name__ == "__main__":
    main()
