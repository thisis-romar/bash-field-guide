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
from scenes import draw

FPS = 16


def motion_frames(ch):
    # Keep the complete frame rate during actual motion and a one-second held
    # frame elsewhere. Variable frame rate preserves the recording's timestamps.
    ticks = {0}
    for scene in ch["scenes"]:
        ticks.update(scene["ticks"])
    for course in ch["courses"]:
        ticks.add(course["start"])
        for lesson in course["lessons"]:
            ticks.update([lesson["start"], lesson["at"]])
    for fig in ch["figures"]:
        ticks.update([fig["start"], fig["end"]])
    ranges = []
    for t in sorted(ticks):
        first = math.floor(t * FPS / 1000)
        last = first + math.ceil(1.3 * FPS)
        if ranges and first <= ranges[-1][1] + 1:
            ranges[-1][1] = max(ranges[-1][1], last)
        else:
            ranges.append([first, last])
    last_frame = math.ceil(ch["duration_ms"] * FPS / 1000) - 1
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
        draw(ch, board)
        if boards_only:
            return
        args = [
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x{PAPER}:s=1280x720:r={FPS}:d={ch['duration_ms'] / 1000:.3f}",
            "-i",
            public / ch["audio"],
            "-i",
            vtt,
            "-filter_threads",
            "1",
            "-vf",
            "select='" + motion_frames(ch) + "',ass=filename=board.ass:fontsdir=fonts",
            "-map",
            "0:v:0",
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
            "48",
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


if __name__ == "__main__":
    main()
