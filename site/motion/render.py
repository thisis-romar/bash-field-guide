"""Render any selection of the 22 narrated Bash films from an extracted study kit."""

import argparse
import math
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from drawing import FONTDIR, PAPER
from edition import prepare, write_captions
from full_audio import build as build_complete_recording
from scenes import draw
from terminal_media import figure_card, mix

FPS = 30


def motion_frames(duration, spans):
    # Keep each authored animation and cut at the full frame rate. Hold stills
    # sparsely so the original audio clock and browser seeking stay inexpensive.
    ranges = []
    for a, b in sorted(spans):
        first = max(0, math.floor(a * FPS / 1000))
        last = math.ceil(b * FPS / 1000)
        if ranges and first <= ranges[-1][1] + 1:
            ranges[-1][1] = max(ranges[-1][1], last)
        else:
            ranges.append([first, last])
    last_frame = math.ceil(duration * FPS / 1000) - 1
    terms = [
        f"not(mod(n,{FPS}))",
        f"gte(n,{last_frame})",
        *(f"between(n,{a},{b})" for a, b in ranges),
    ]
    # A flat sum in the six long indexes can exceed FFmpeg's expression recursion limit.
    while len(terms) > 1:
        terms = [
            "(" + "+".join(terms[j : j + 8]) + ")" for j in range(0, len(terms), 8)
        ]
    return terms[0]


def run(args, cwd=None):
    subprocess.run(
        [
            os.environ.get("FFMPEG", "ffmpeg"),
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            *map(str, args),
        ],
        cwd=cwd,
        check=True,
    )


def render(ch, public, dest, boards_only=False):
    n = ch["number"]
    key = f"{n:02}"
    media = dest / (key + ".mp4")
    vtt = dest / (key + ".vtt")
    write_captions(vtt, ch)
    with TemporaryDirectory(prefix=".bash-board-", dir=dest) as tmp:
        tmp = Path(tmp)
        (tmp / "fonts").symlink_to(FONTDIR.resolve(), target_is_directory=True)
        board = dest / (key + ".ass") if boards_only else tmp / "board.ass"
        spans = draw(ch, board)
        if boards_only:
            return
        audio = mix(ch, public, tmp, run)
        images = []
        for fig in ch["figures"]:
            start, end = fig["screen_start"], fig["screen_end"]
            spans.extend(((start, min(end, start + 380)), (end, end)))
        filters = [
            "[0:v]select='"
            + motion_frames(ch["duration_ms"], spans)
            + "',ass=filename=board.ass:fontsdir=fonts[board]"
        ]
        before = "board"
        for i, fig in enumerate(ch["figures"]):
            card = tmp / f"source-{i}.png"
            figure_card(fig, Path(__file__).resolve().parent.parent, card)
            images.extend(["-i", card])
            after = f"fig{i}"
            start, end = fig["screen_start"] / 1000, fig["screen_end"] / 1000
            filters.append(
                f"[{before}][{3 + i}:v]overlay=x=0:y='34*pow(max(0,1-(t-{start:.3f})/0.38),3)'"
                f":enable='gte(t,{start:.3f})*lt(t,{end:.3f})'[{after}]"
            )
            before = after
        args = [
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x{PAPER}:s=1280x720:r={FPS}:d={ch['duration_ms'] / 1000:.3f}",
            "-i",
            audio,
            "-i",
            vtt,
            *images,
            "-filter_complex_threads",
            "1",
            "-filter_complex",
            ";".join(filters),
            "-map",
            f"[{before}]",
            "-map",
            "1:a:0",
            "-map",
            "2:s:0",
            "-map_chapters",
            "-1",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-g",
            "72",
            "-pix_fmt",
            "yuv420p",
            "-fps_mode",
            "vfr",
            "-c:a",
            "copy",
            "-c:s",
            "mov_text",
            "-metadata:s:s:0",
            "language=eng",
            "-metadata:s:s:0",
            "handler_name=English",
            "-metadata",
            "title=" + ch["title"],
            "-movflags",
            "+faststart",
            tmp / "film.mp4",
        ]
        run(args, tmp)
        (tmp / "film.mp4").replace(media)
        poster_time = (
            ch["courses"][0]["lessons"][0]["at"] + 850
            if ch["courses"]
            else ch["scenes"][min(1, len(ch["scenes"]) - 1)]["ticks"][1] + 900
        )
        run(
            [
                "-ss",
                f"{poster_time / 1000:.3f}",
                "-i",
                media,
                "-frames:v",
                1,
                "-q:v",
                3,
                "-update",
                1,
                dest / (key + ".jpg"),
            ]
        )
    print(
        f"Chapter {key}   {ch['duration_ms'] / 1000:.1f}s   {media.stat().st_size:,} bytes",
        flush=True,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "public",
        type=Path,
        help="Directory containing the released bash-edition.json and chapter audio",
    )
    p.add_argument(
        "dest", type=Path, help="Output directory for the numbered movies and captions"
    )
    p.add_argument("--chapters", type=int, nargs="+", choices=range(1, 23))
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--boards-only", action="store_true")
    a = p.parse_args()
    public = a.public.resolve()
    dest = a.dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    rows = [c for c in prepare(public) if not a.chapters or c["number"] in a.chapters]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        list(pool.map(lambda c: render(c, public, dest, a.boards_only), rows))
    if not a.boards_only and len(rows) == 22:
        build_complete_recording(rows, public, dest, run)


if __name__ == "__main__":
    main()
