"""Sample the exported MP4s and check that diagram contents actually move."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from edition import prepare
from PIL import Image, ImageChops
from verify_media import ff

# Pick transitions that visibly carry or reroute data as well as ordinary scenes.
SHOWCASE = (
    (3, "words", 2, 22),
    (4, "fdmap", 1, 16),
    (9, "sorting", 1, 22),
    (10, "rename", 1, 23),
    (14, "workers", 2, 23),
    (16, "counts", 1, 23),
)


def clear_window(chapter, start, length):
    hides = [(f["screen_start"], f["screen_end"]) for f in chapter["figures"]]
    hides.extend((d["start"], d["end"]) for d in chapter["terminal_demos"])
    return start + length <= chapter["duration_ms"] and not any(
        a < start + length and start < b for a, b in hides
    )


def inspect(path, start, index=False):
    # Exclude headers, captions and explanatory text. Test the diagram or time ruler.
    y = 391 if index else 292
    length = 1400
    width, height = 184, 40
    data = ff(
        "-ss",
        f"{start / 1000:.3f}",
        "-i",
        path,
        "-t",
        f"{length / 1000:.3f}",
        "-map",
        "0:v:0",
        "-vf",
        f"crop=1152:250:64:{y},scale={width}:{height}",
        "-fps_mode",
        "passthrough",
        "-pix_fmt",
        "gray",
        "-f",
        "rawvideo",
        "-",
    )
    size = width * height
    if len(data) % size:
        raise ValueError(f"Incomplete comparison frame in {path.name}")
    images = (
        Image.frombytes("L", (width, height), data[i : i + size])
        for i in range(0, len(data), size)
    )
    last = next(images, None)
    changes = 0
    for current in images:
        histogram = ImageChops.difference(current, last).histogram()
        changes += sum(histogram[8:]) >= 10
        last = current
    return len(data) // size, changes


def check(chapter, public):
    num = chapter["number"]
    path = public / "videos" / f"{num:02}.mp4"
    index = bool(chapter["courses"])
    minimum = 7
    if index:
        candidates = [
            (lesson["at"], lesson["title"])
            for c in chapter["courses"]
            for lesson in c["lessons"]
        ]
    else:
        priority = next(
            ((kind, i, floor) for n, kind, i, floor in SHOWCASE if n == num), None
        )
        if priority:
            kind, i, minimum = priority
            candidates = [
                (s["ticks"][i], s["title"])
                for s in chapter["scenes"]
                if s["kind"] == kind
            ]
        else:
            candidates = [
                (t, s["title"]) for s in chapter["scenes"] for t in s["ticks"]
            ]
    best = None
    for t, label in candidates:
        if not clear_window(chapter, t, 1400):
            continue
        frames, changes = inspect(path, t, index)
        best = max(best or (0, 0), (changes, frames))
        if frames >= 17 and changes >= minimum:
            return {
                "chapter": num,
                "title": label,
                "start_ms": t,
                "window_ms": 1400,
                "decoded_frames": frames,
                "changed_frames": changes,
            }
    raise ValueError(
        f"Insufficient visible motion in chapter {num}; best changes and decoded frames: {best}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    chapters = prepare(args.public)
    with ThreadPoolExecutor(args.jobs) as pool:
        samples = list(pool.map(lambda ch: check(ch, args.public), chapters))
    result = {"target_fps_while_moving": 30, "chapters": samples}
    (args.public / "motion-checks.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        f"Sampled visible diagram or time-ruler motion in all {len(samples)} chapters.",
        flush=True,
    )


if __name__ == "__main__":
    main()
