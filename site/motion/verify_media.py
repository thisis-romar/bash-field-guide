"""Check the actual MP4 subtitle clock, inserted audio boundaries and 47 source frames."""

import argparse
import html
import os
import subprocess
from array import array
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from edition import prepare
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


def quiet_at(samples, ms):
    center = to_samples(ms)
    block = round(RATE * 0.01)

    # Measure silence around this edit. Unvoiced syllables remain audible to this low threshold.
    def length(direction):
        quiet = 0
        for i in range(130):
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


if __name__ == "__main__":
    main()
