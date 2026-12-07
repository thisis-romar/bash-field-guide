"""Render and verify the chapter films on the SpeechKit sample clock."""

import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import textwrap
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from course import HERE, RATE, SPEECHKIT, chapter_ranges, chapters, digest, filename, load, packed, script
from draw import BG, board
from drawing import FONTDIR
from render import FPS, motion_frames, run
from terminal_media import figure_card
from word_captions import STYLE as WORD_STYLE, chapter_cues


def ms(samples):
    return round(samples * 1000 / RATE)


def stamp(value):
    whole, remainder = divmod(value, 1000)
    minutes, second = divmod(whole, 60)
    hour, minute = divmod(minutes, 60)
    return f"{hour:02}:{minute:02}:{second:02}.{remainder:03}"


def vtt(path, rows, style=None):
    lines = ["WEBVTT", ""]
    if style:
        lines.extend(("STYLE", style, ""))
    for start, end, text in rows:
        lines.extend([f"{stamp(start)} --> {stamp(end)}", text, ""])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def subtitle_rows(clips, offset=0):
    for clip in clips:
        groups = textwrap.wrap(clip["text"], width=43, break_long_words=False, break_on_hyphens=False)
        pairs = ["\n".join(groups[i:i + 2]) for i in range(0, len(groups), 2)]
        widths = [len(pair) for pair in pairs]
        total = sum(widths)
        start = offset + clip["startMs"]
        duration = clip["endMs"] - clip["startMs"]
        cursor = 0
        for pair, width in zip(pairs, widths, strict=True):
            end = cursor + width
            yield start + round(duration * cursor / total), start + round(duration * end / total), pair
            cursor = end


def prepare(voice, public):
    manifest = load(voice / "manifest.json")
    if (manifest["speechkit"], manifest["sampleRate"]) != (SPEECHKIT, RATE):
        raise ValueError("SpeechKit asset version mismatch")
    guest = load(public / "terminal/validation.json")
    if guest["bash"].split("(")[0] != "5.3.3" or guest["results"]["report-project"] != [
        {"stdout": "Report project: seven checks passed.\n", "stderr": "", "status": 0}
    ]:
        raise ValueError("Validate the browser guest and reporting CLI before rendering")
    figures = {fig["id"]: fig for fig in load(HERE.parent / "figures.json")}
    placements = load(HERE / "figure-map.json")
    mapped = [name for names in placements.values() for name in names]
    if len(set(mapped)) != len(mapped):
        raise ValueError("A source frame is assigned to more than one teaching scene")
    prepared = chapters()
    all_beats = {beat["id"] for ch in prepared for beat in ch["beats"] if beat["kind"] == "concept"}
    if not placements.keys() <= all_beats:
        raise ValueError("A source figure is assigned to an unknown teaching scene")
    covered = set()
    for ch in prepared:
        name = filename(ch["number"])
        expected = script(ch)
        asset = manifest["chapters"][name]
        audio = voice / asset["file"]
        if asset["scriptSha256"] != digest(packed(expected)) or asset["sha256"] != digest(audio.read_bytes()):
            raise ValueError(f"Voice asset or script digest mismatch for {name}")
        clip_groups = {}
        previous = 0
        for item, clip in zip(expected["segments"], asset["clips"], strict=True):
            if (item["id"] != clip["id"] or clip["start"] - previous < round(.13 * RATE)
                or not clip["start"] < clip["end"] <= asset["samples"]):
                raise ValueError(f"Missing voice or quiet boundary at {item['id']}")
            previous = clip["end"]
            beat_id = item["id"].rpartition("-v")[0]
            clip_groups.setdefault(beat_id, []).append({
                "id": clip["id"], "startMs": ms(clip["start"]), "endMs": ms(clip["end"]),
                "text": item["text"],
            })
        ch["durationMs"] = ms(asset["samples"])
        ch["samples"] = asset["samples"]
        ch["audio"] = audio
        for i, beat in enumerate(ch["beats"]):
            clips = clip_groups[beat["id"]]
            beat["clips"] = clips
            beat["startMs"] = 0 if not i else clips[0]["startMs"] - 165
            beat["endMs"] = ch["durationMs"]
            if i:
                ch["beats"][i - 1]["endMs"] = beat["startMs"]
            if beat["kind"] == "terminal":
                beat["observed"] = guest["results"][beat["example"]][beat["step"]]
                covered.update(beat["covers"])
        for beat in ch["beats"]:
            attached = placements.get(beat["id"], [])
            start = beat["startMs"]
            end = beat["endMs"]
            if attached:
                hold = min(5200, max(3600, (end - start - 9000) // len(attached)))
                begin = end - hold * len(attached) - 350
                if begin - start < 6500:
                    raise ValueError(f"Figures would cover the teaching motion at {beat['id']}")
                beat["figures"] = [
                    {**figures[key], "screenStart": begin + i * hold, "screenEnd": begin + (i + 1) * hold}
                    for i, key in enumerate(attached)
                ]
    if covered != set(guest["builtins"] + guest["keywords"]):
        raise ValueError("Guest command inventory is missing a timestamped demonstration")
    return prepared


def render(chapter, dest):
    name = filename(chapter["number"])
    captions = list(subtitle_rows(clip for beat in chapter["beats"] for clip in beat["clips"]))
    vtt(dest / f"{name}.vtt", captions)
    with TemporaryDirectory(prefix=".bash-learn-", dir=dest) as temporary:
        tmp = Path(temporary)
        (tmp / "fonts").symlink_to(FONTDIR.resolve(), target_is_directory=True)
        board_file = tmp / "plate.ass"
        spans = board(chapter, board_file)
        figures = [fig for beat in chapter["beats"] for fig in beat.get("figures", [])]
        image_inputs = []
        graphs = []
        prior = "plate"
        for i, fig in enumerate(figures):
            card = tmp / f"source-{i}.png"
            figure_card({**fig, "time": fig["source_second"]}, HERE.parent, card)
            image_inputs.extend(["-i", card])
            a, b = fig["screenStart"], fig["screenEnd"]
            spans.extend([(a, a + 320), (b, b)])
            graphs.append(
                f"[{prior}][{3+i}:v]overlay=x=0:y='42*pow(max(0,1-(t-{a / 1000:.3f})/.32),3)'"
                f":enable='gte(t,{a / 1000:.3f})*lt(t,{b / 1000:.3f})'[fig{i}]"
            )
            prior = f"fig{i}"
        select = f"[0:v]select='{motion_frames(chapter['durationMs'], spans)}',ass=filename=plate.ass:fontsdir=fonts[plate]"
        duration = chapter["durationMs"] / 1000
        run([
            "-f", "lavfi", "-i", f"color=c=0x{BG}:s=1280x720:r={FPS}:d={duration:.3f}",
            "-i", chapter["audio"], "-i", (dest / f"{name}.vtt").resolve(), *image_inputs,
            "-filter_complex_threads", 1, "-filter_complex", ";".join([select, *graphs]),
            "-map", f"[{prior}]", "-map", "1:a:0", "-map", "2:s:0",
            "-c:v", "libx264", "-threads", 2, "-preset", "veryfast", "-crf", 21,
            "-g", 70, "-pix_fmt", "yuv420p", "-fps_mode", "vfr",
            "-c:a", "aac", "-b:a", "80k", "-c:s", "mov_text",
            "-metadata:s:s:0", "language=eng", "-metadata:s:s:0", "handler_name=English",
            "-metadata", f"title={chapter['title']}", "-movflags", "+faststart", tmp / "chapter.mp4",
        ], tmp)
        (tmp / "chapter.mp4").replace(dest / f"{name}.mp4")
    run(["-ss", "3.2", "-i", dest / f"{name}.mp4", "-frames:v", 1,
         "-q:v", 3, "-update", 1, dest / f"{name}.jpg"])
    print(f"{name}: {duration:.1f}s, {len(captions)} captions, {len(figures)} source figures", flush=True)


def complete(chapters, dest):
    cursor = 0
    captions = []
    marks = [";FFMETADATA1", "title=Bash Learning Path — Complete SpeechKit recording"]
    with TemporaryDirectory(prefix=".bash-full-", dir=dest) as temporary:
        tmp = Path(temporary)
        with wave.open(str(tmp / "master.wav"), "wb") as w:
            w.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            for ch in chapters:
                ch["recordingStartMs"] = ms(cursor)
                pcm = subprocess.check_output([
                    os.getenv("FFMPEG", "ffmpeg"), "-v", "error", "-i", str(ch["audio"]),
                    "-f", "s16le", "-ac", "1", "-ar", str(RATE), "pipe:1",
                ])
                if len(pcm) != 2 * ch["samples"]:
                    raise ValueError(f"Lossless audio duration mismatch in {ch['title']}")
                w.writeframesraw(pcm)
                title = f"{ch['number']:02} · {ch['title']}"
                marks.extend(["[CHAPTER]", f"TIMEBASE=1/{RATE}", f"START={cursor}",
                              f"END={cursor+ch['samples']}", "title=" + re.sub(r"([\\=;#])",r"\\\1",title)])
                cursor += ch["samples"]
                captions.extend(subtitle_rows(
                    (clip for beat in ch["beats"] for clip in beat["clips"]), ch["recordingStartMs"]
                ))
        (tmp / "chapters.txt").write_text("\n".join(marks) + "\n", encoding="utf-8")
        run(["-i", tmp / "master.wav", "-f", "ffmetadata", "-i", tmp / "chapters.txt",
             "-map", "0:a:0", "-map_metadata", "1", "-map_chapters", "1",
             "-c:a", "aac", "-b:a", "80k", "-movflags", "+faststart", tmp / "recording.m4a"])
        (tmp / "recording.m4a").replace(dest / "recording.m4a")
    vtt(dest / "recording.vtt", captions)
    return ms(cursor)


def course_movie(chapters, duration, dest):
    """Join the chapter films on the continuous recording's clock without encoding them again."""
    ranges = list(chapter_ranges(chapters, duration))
    vtt(dest / "chapters.vtt", [
        (start, end, f"{chapter['number']:02} · {chapter['title']}")
        for chapter, start, end in ranges
    ])
    with TemporaryDirectory(prefix=".bash-course-", dir=dest) as temporary:
        tmp = Path(temporary)
        clips = ["ffconcat version 1.0"]
        for chapter, start, end in ranges:
            clips.extend((f"file ../{filename(chapter['number'])}.mp4", f"duration {(end - start) / 1000:.3f}"))
        (tmp / "films.ffconcat").write_text("\n".join(clips) + "\n", encoding="utf-8")
        # The films hold still frames sparsely. Give the final packet its frame length
        # so the muxer doesn't extend the course by the preceding frame's hold.
        run([
            "-copyts", "-f", "concat", "-safe", 0, "-i", tmp / "films.ffconcat",
            "-i", dest / "recording.m4a", "-i", dest / "recording.vtt",
            "-map", "0:v:0", "-map", "1:a:0", "-map", "2:s:0", "-map_chapters", 1,
            "-c:v", "copy", "-bsf:v", f"setts=pts=PTS:dts=DTS:duration=1/({FPS}*TB)",
            "-c:a", "copy", "-c:s", "mov_text",
            "-metadata", "title=Bash Learning Path — Complete course",
            "-metadata:s:s:0", "language=eng", "-metadata:s:s:0", "handler_name=English",
            "-movflags", "+faststart", tmp / "course.mp4",
        ])
        (tmp / "course.mp4").replace(dest / "course.mp4")


def word_tracks(chapters, voice, dest):
    combined = []
    for chapter, (name, cues) in zip(chapters, chapter_cues(chapters, voice), strict=True):
        vtt(dest / f"{name}.words.vtt", cues, WORD_STYLE)
        offset = chapter["recordingStartMs"]
        combined.extend((offset + start, offset + end, text) for start, end, text in cues)
    vtt(dest / "recording.words.vtt", combined, WORD_STYLE)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("public", "voice"):
        ap.add_argument(key, type=Path)
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    public, voice = a.public.resolve(), a.voice.resolve()
    ready = prepare(voice, public)
    dest = public / "learn/v2/media"
    dest.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        list(pool.map(lambda chapter: render(chapter, dest), ready))
    duration = complete(ready, dest)
    word_tracks(ready, load(voice / "manifest.json"), dest)
    course_movie(ready, duration, dest)
    for ch in ready:
        del ch["audio"]
    spec = {"durationMs": duration, "chapters": ready}
    (dest.parent / "edition.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Complete recording: {stamp(duration)}, {len(ready)} chapters", flush=True)


if __name__ == "__main__":
    main()
