"""Build selectable WebVTT word highlights from the pinned narration timings."""

from html import escape
import textwrap

from course import HERE, filename, load


STYLE = "::cue(.spoken) { color: #162d21; background-color: #c5f1a8; text-decoration: underline; }"


def clip_words(clip, marks):
    words = clip["text"].split()
    duration = clip["endMs"] - clip["startMs"]
    if len(words) != len(marks):
        raise ValueError(f"Word timing count differs from the narration at {clip['id']}")
    previous = 0
    for start, end in marks:
        if not previous <= start < min(end, duration) or end > duration + 1:
            raise ValueError(f"Invalid word timing at {clip['id']}")
        previous = end
    base = clip["startMs"]
    for i, (word, (start, end)) in enumerate(zip(words, marks, strict=True)):
        following = i + 1
        if following < len(words) and marks[following][0] - end <= 60:
            end = marks[following][0]
        yield word, base + start, base + min(end, duration)


def clip_cues(clip, marks):
    aligned = list(clip_words(clip, marks))
    cursor = 0
    for line in textwrap.wrap(clip["text"], width=53, break_long_words=False, break_on_hyphens=False):
        tokens = [escape(word, quote=False) for word in line.split()]
        words = aligned[cursor:cursor + len(tokens)]
        neutral = " ".join(tokens)
        held_to = words[0][1]
        for i, (_, start, end) in enumerate(words):
            if held_to < start:
                yield held_to, start, neutral
            word = f"<c.spoken><u>{tokens[i]}</u></c>"
            active = " ".join(tokens[:i] + [word] + tokens[i + 1:])
            yield start, end, active
            held_to = end
        cursor += len(tokens)


def word_timings(chapters):
    timing = load(HERE / "word-timings.json")["chapters"]
    names = {filename(chapter["number"]) for chapter in chapters}
    if timing.keys() != names:
        raise ValueError("Word timing tracks are required for every chapter")
    return timing


def chapter_cues(chapters, voice):
    timing = word_timings(chapters)
    for chapter in chapters:
        name = filename(chapter["number"])
        record = timing[name]
        asset = voice["chapters"][name]
        if record["voiceSha256"] != asset["sha256"] or record["scriptSha256"] != asset["scriptSha256"]:
            raise ValueError(f"Word timings do not match the saved narration for {name}")
        clips = [clip for beat in chapter["beats"] for clip in beat["clips"]]
        if record["clips"].keys() != {clip["id"] for clip in clips}:
            raise ValueError(f"Word timings are missing a narration clip in {name}")
        yield name, [cue for clip in clips for cue in clip_cues(clip, record["clips"][clip["id"]])]
