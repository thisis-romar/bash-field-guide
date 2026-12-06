"""Place emulator output and its new SpeechKit narration on the chapter film clock."""

import hashlib
import itertools
import json
from bisect import bisect_right
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "terminal"
RATE = 22050


def to_samples(ms):
    return round(ms * RATE / 1000)


def to_ms(samples):
    return round(samples * 1000 / RATE)


def adapt(chapters, public):
    script = (HERE / "exercises.json").read_bytes()
    demos = json.loads(script)
    voice = json.loads((HERE / "voice.json").read_text())
    proof = json.loads((public / "terminal/validation.json").read_text())
    digest = hashlib.sha256(script).hexdigest()
    if (
        digest != voice["script_sha256"]
        or digest != proof["script_sha256"]
        or voice["rate"] != RATE
    ):
        raise ValueError(
            "The browser recordings, voice and authored demonstrations differ"
        )
    for ch in chapters:
        n = ch["number"]
        original = ch["captions"]
        original_duration = ch["duration_ms"]
        ch["original_duration_ms"] = original_duration
        ch["terminal_demos"] = []
        ch["voice_file"] = None
        chapter_voice = voice["chapters"].get(str(n))
        cuts = []
        lengths = []
        extra = []
        if chapter_voice:
            ch["voice_file"] = chapter_voice
            voiced = {d["id"]: d for d in chapter_voice["demos"]}
            for d in (d for d in demos if d["before_cue"] in original):
                k = d["before_cue"]
                record = voiced[d["id"]]
                left = original[k - 1][1]
                right = original[k][0]
                if right - left < 26:
                    raise ValueError(f"No speech boundary for {d['id']}")
                cut = to_samples((left + right) / 2)
                start = cut + sum(lengths)
                cuts.append(cut)
                lengths.append(record["samples"])
                item = {
                    "id": d["id"],
                    "title": d["title"],
                    "covers": d["covers"],
                    "setup": d["setup"],
                    "start": to_ms(start),
                    "end": to_ms(start + record["samples"]),
                    "cut_sample": cut,
                    "voice_sample": record["begin"],
                    "samples": record["samples"],
                    "steps": [],
                }
                for s, clip, observed in zip(
                    d["steps"], record["steps"], proof["results"][d["id"]], strict=True
                ):
                    if (
                        observed["stdout"] != s["expected"]
                        or observed["stderr"]
                        or observed["status"] != 0
                    ):
                        raise ValueError(f"Unverified terminal display for {d['id']}")
                    a = start + clip["start"]
                    b = a + clip["samples"]
                    step = dict(
                        start=to_ms(a),
                        end=to_ms(b),
                        code=s["code"],
                        narration=s["narration"],
                        **observed,
                    )
                    item["steps"].append(step)
                    extra.append(
                        (
                            step["start"],
                            step["end"],
                            escape(s["narration"], quote=False),
                        )
                    )
                ch["terminal_demos"].append(item)

        def shift(ms, cut_points=tuple(cuts), insert_lengths=tuple(lengths)):
            sample = to_samples(ms)
            return to_ms(
                sample + sum(insert_lengths[: bisect_right(cut_points, sample)])
            )

        ch["duration_ms"] = shift(original_duration)
        ch["scenes"] = [
            {**s, "ticks": [shift(t) for t in s["ticks"]]} for s in ch["scenes"]
        ]
        for f in ch["figures"]:
            start, end = f["start"], f["end"]
            # Choose an uninterrupted interval in the original spoken passage so a
            # source figure cannot mask a terminal replay inserted at a sentence break.
            split = [
                start,
                *[to_ms(cut) for cut in cuts if start < to_ms(cut) < end],
                end,
            ]
            options = [
                (a + 110, b - 110) for a, b in itertools.pairwise(split) if b - a > 270
            ]
            if not options:
                raise ValueError(f"No visible source frame interval for {f['id']}")
            a, b = next(
                ((a, b) for a, b in options if b - a >= 4800),
                max(options, key=lambda v: v[1] - v[0]),
            )
            a += min(550, max(0, (b - a - 4300) // 2))
            f["screen_start"] = shift(a)
            f["screen_end"] = shift(min(b, a + 5200))
            f["start"] = shift(start)
            f["end"] = shift(end)
            if not f["start"] <= f["screen_start"] < f["screen_end"] <= f["end"]:
                raise ValueError(f"Invalid film figure timing: {f['id']}")
        cues = sorted(
            [(shift(a), shift(b), s) for a, b, s in original.values()] + extra
        )
        if any(
            a >= b or (i and cues[i - 1][1] > a) for i, (a, b, s) in enumerate(cues)
        ):
            raise ValueError(f"Overlapping speech in chapter {n}")
        ch["captions"] = dict(enumerate(cues, 1))
        ch["cue_count"] = len(cues)
    return chapters
