"""Check the actual MP4 subtitle clock, inserted audio boundaries and 47 source frames."""

import argparse
import html
import os
import subprocess
from array import array
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from edition import prepare, stamp
from PIL import Image, ImageChops, ImageStat
from terminal_film import RATE, to_samples
from terminal_media import figure_card, pcm


def ff(*args):
    return subprocess.check_output(
        [
            os.environ.get("FFMPEG", "ffmpeg"),
            "-nostdin",
            "-hide_banner",
            "-v",
            "error",
            *map(str, args),
        ]
    )


def parsed_vtt(data):
    out = []
    for block in data.strip().split("\n\n")[1:]:
        rows = block.splitlines()
        k = next(i for i, v in enumerate(rows) if " --> " in v)

        def ms(t):
            parts = t.split(":")
            sec, frac = parts.pop().split(".")
            return int(frac) + 1000 * (
                int(sec)
                + 60 * int(parts.pop())
                + (3600 * int(parts.pop()) if parts else 0)
            )

        a, b = map(ms, rows[k].split(" --> "))
        out.append((a, b, html.unescape(" ".join(rows[k + 1 :]))))
    return out


def quiet_at(samples, ms, radius_ms=1300):
    center = to_samples(ms)
    block = round(RATE * 0.01)

    # Measure silence around this edit. Unvoiced syllables remain audible to this low threshold.
    def length(direction):
        quiet = 0
        for i in range(radius_ms // 10):
            a = center + i * block if direction == 1 else center - (i + 1) * block
            if max(map(abs, samples[max(0, a) : a + block]), default=0) > 180:
                break
            quiet += 10
        return quiet

    return length(-1) + length(1)


def check(ch, public):
    n = ch["number"]
    file = public / "videos" / f"{n:02}.mp4"
    actual = parsed_vtt(ff("-i", file, "-map", "0:s:0", "-f", "webvtt", "-").decode())
    expected = parsed_vtt(file.with_suffix(".vtt").read_text())
    if actual != expected or len(actual) != ch["cue_count"]:
        raise ValueError(f"Caption mismatch in chapter {n}")
    samples = array("h")
    samples.frombytes(pcm(file))
    if abs(len(samples) / RATE - ch["duration_ms"] / 1000) > 0.055:
        raise ValueError(f"Audio duration mismatch in chapter {n}")
    gaps = []
    for demo in ch["terminal_demos"]:
        for at in (demo["start"], demo["end"]):
            gap = quiet_at(samples, at)
            gaps.append(gap)
            if not 15 <= gap <= 1150:
                raise ValueError(f"Unexpected edit gap {gap}ms at {demo['id']}/{at}")
        for s in demo["steps"]:
            body = samples[to_samples(s["start"]) : to_samples(s["end"])]
            if max(map(abs, body), default=0) < 1400:
                raise ValueError(f"Inaudible step in {demo['id']}")
    with TemporaryDirectory() as tmp:
        for f in ch["figures"]:
            t = (f["screen_start"] + f["screen_end"]) / 2000
            raw = ff(
                "-ss",
                f"{t:.4f}",
                "-i",
                file,
                "-frames:v",
                "1",
                "-vf",
                "scale=160:90",
                "-pix_fmt",
                "rgb24",
                "-f",
                "rawvideo",
                "-",
            )
            actual_frame = Image.frombytes("RGB", (160, 90), raw)
            png = Path(tmp) / "expected.png"
            figure_card(f, Path(__file__).resolve().parent.parent, png)
            with Image.open(png) as expected_frame:
                err = (
                    sum(
                        ImageStat.Stat(
                            ImageChops.difference(
                                actual_frame,
                                expected_frame.resize(
                                    (160, 90), Image.Resampling.LANCZOS
                                ),
                            )
                        ).mean
                    )
                    / 3
                )
            if err > 7:
                raise ValueError(
                    f"Figure {f['id']} differs from its source at {t:.3f}s: {err:.1f}"
                )
    ff("-xerror", "-i", file, "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-")
    print(
        f"Chapter {n:02}: decoded, {len(expected)} captions, {len(ch['figures'])} source frames, {len(gaps)} edits",
        flush=True,
    )
    return gaps


def audio_window(decoded, start_ms, duration_ms):
    decoded.seek(2 * to_samples(start_ms))
    return array("h", decoded.read(2 * to_samples(duration_ms)))


def matches_recording(original, full):
    ref = original[::12]
    energy = sum(x * x for x in ref)
    if energy < len(ref) * 300**2:
        return False
    for lag in range(to_samples(10) + 1):
        part = full[lag : lag + len(original) : 12]
        norm = (energy * sum(x * x for x in part)) ** 0.5
        if norm and sum(a * b for a, b in zip(ref, part, strict=True)) > 0.92 * norm:
            return True
    return False


def check_recording_clock(chapters, marks, folder, decoded):
    offset = 0
    cues = []
    pauses = []
    for ch, mark in zip(chapters, marks, strict=True):
        fields = dict(line.split("=", 1) for line in mark.strip().splitlines())
        scale = 1000 * Fraction(fields["TIMEBASE"])
        if (
            round(int(fields["START"]) * scale),
            round(int(fields["END"]) * scale),
            fields["title"],
        ) != (
            offset,
            offset + ch["duration_ms"],
            f"Chapter {ch['number']:02} · {ch['title']}",
        ):
            raise ValueError(
                f"Incorrect complete-recording chapter mark for {ch['number']}"
            )
        if offset:
            seam = audio_window(decoded, offset - 3000, 6000)
            gap = quiet_at(seam, 3000, radius_ms=3000)
            if not 100 <= gap <= 2500:
                raise ValueError(
                    f"Unexpected pause of {gap}ms before chapter {ch['number']}"
                )
            pauses.append(gap)
        # Compare an audible passage against its own film, allowing for rounding of the millisecond clock.
        sample_ms = next(a for a, b, _ in ch["captions"].values() if b - a > 1250) + 700
        begin = to_samples(sample_ms)
        original = array(
            "h",
            pcm(folder / f"{ch['number']:02}.mp4")[
                2 * begin : 2 * (begin + to_samples(500))
            ],
        )
        full = audio_window(decoded, offset + sample_ms - 5, 510)
        if not matches_recording(original, full):
            raise ValueError(
                f"Full recording differs from the movie in chapter {ch['number']}"
            )
        cues.extend(
            (offset + a, offset + b, html.unescape(s))
            for a, b, s in ch["captions"].values()
        )
        offset += ch["duration_ms"]
    if parsed_vtt((folder / "guide.vtt").read_text()) != cues:
        raise ValueError("The complete captions differ from the chapter passages")
    lines = set((folder / "guide.txt").read_text().splitlines())
    if any(f"[{stamp(a)}] {words}" not in lines for a, _, words in cues):
        raise ValueError("The full transcript differs from the spoken chapter passages")
    if abs(os.fstat(decoded.fileno()).st_size // 2 - to_samples(offset)) > 1024:
        raise ValueError(
            "The complete recording and its chapter clocks differ in duration"
        )
    print(
        f"Verified {len(marks)} chapter marks and voices, {len(cues)} full captions and {len(pauses)} chapter joins ({min(pauses)}–{max(pauses)}ms of quiet).",
        flush=True,
    )
    return pauses


def check_complete(chapters, public):
    folder = public / "videos"
    audio = folder / "guide.m4a"
    marks = ff("-i", audio, "-f", "ffmetadata", "-").decode().split("[CHAPTER]")[1:]
    # Decode once from the beginning. Per-seek AAC priming can shift a waveform by one packet.
    with TemporaryDirectory() as tmp:
        raw = Path(tmp) / "complete.pcm"
        ff(
            "-xerror",
            "-i",
            audio,
            "-map",
            "0:a:0",
            "-ar",
            RATE,
            "-ac",
            1,
            "-f",
            "s16le",
            raw,
        )
        with raw.open("rb") as decoded:
            return check_recording_clock(chapters, marks, folder, decoded)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("public", type=Path)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    chapters = prepare(a.public)
    with ThreadPoolExecutor(a.jobs) as pool:
        gaps = [
            v
            for group in pool.map(lambda ch: check(ch, a.public), chapters)
            for v in group
        ]
    print(
        f"Verified {len(gaps)} narration edits; measured quiet intervals {min(gaps)}–{max(gaps)}ms.",
        flush=True,
    )
    check_complete(chapters, a.public)


if __name__ == "__main__":
    main()
