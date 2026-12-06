"""Publish the complete video narration with chapter marks and one caption clock."""

import re
import wave
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory

from edition import stamp, write_captions
from terminal_film import RATE, to_samples
from terminal_media import narration_pcm


def build(chapters, public, dest, run):
    total = 0
    captions = []
    text = ["A field guide to Bash", "Complete video narration", ""]
    meta = [";FFMETADATA1", "title=A field guide to Bash — Complete video narration"]
    with TemporaryDirectory(prefix=".guide-audio-", dir=dest) as temporary:
        tmp = Path(temporary)
        with wave.open(str(tmp / "guide.wav"), "wb") as output:
            output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            for ch in chapters:
                start = total
                total += ch["duration_ms"]
                span = 2 * (to_samples(total) - to_samples(start))
                audio = narration_pcm(ch, public)
                if abs(len(audio) - span) > 2 * to_samples(2):
                    raise ValueError(
                        f"Recording length differs in chapter {ch['number']}"
                    )
                # The published cues resolve to milliseconds; the voice is measured in samples.
                output.writeframesraw(audio[:span].ljust(span, b"\0"))
                title = f"Chapter {ch['number']:02} · {ch['title']}"
                label = re.sub(r"([\\=;#])", r"\\\1", title)
                meta.extend(
                    [
                        "[CHAPTER]",
                        "TIMEBASE=1/1000",
                        f"START={start}",
                        f"END={total}",
                        f"title={label}",
                    ]
                )
                text.extend([f"[{stamp(start)}] {title}", ""])
                steps = {
                    s["start"]: s for d in ch["terminal_demos"] for s in d["steps"]
                }
                for a, b, words in ch["captions"].values():
                    captions.append((start + a, start + b, words))
                    text.append(f"[{stamp(start + a)}] {unescape(words)}")
                    if a in steps:
                        step = steps[a]
                        text.append(step["code"])
                        if observed := (step["stdout"] + step["stderr"]).rstrip("\n"):
                            text.append(observed)
                text.append("")
        metadata = tmp / "chapters.txt"
        metadata.write_text("\n".join(meta) + "\n")
        run(
            [
                "-i",
                tmp / "guide.wav",
                "-f",
                "ffmetadata",
                "-i",
                metadata,
                "-map",
                "0:a:0",
                "-map_metadata",
                "1",
                "-map_chapters",
                "1",
                "-c:a",
                "aac",
                "-b:a",
                "80k",
                "-movflags",
                "+faststart",
                tmp / "guide.m4a",
            ]
        )
        (tmp / "guide.m4a").replace(dest / "guide.m4a")
    write_captions(dest / "guide.vtt", {"captions": dict(enumerate(captions))})
    (dest / "guide.txt").write_text("\n".join(text) + "\n")
    print(
        f"Complete recording: {len(chapters)} chapter marks, {len(captions)} captions, {stamp(total)}",
        flush=True,
    )
