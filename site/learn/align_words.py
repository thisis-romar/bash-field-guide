"""Force-align the existing SpeechKit recording to the authored narration text."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import unicodedata

import numpy as np
import onnxruntime as ort

from course import RATE, chapters, digest, filename, load, packed, script, spoken_text

MODEL_SHA = "cd5040c147381580ed73258143dd8e0c28e800a09e74ee42ee2b3e8cb4d760a3"
VOCAB_SHA = "4178db26b3c7570f6a47f14ac6a1c7b32950b8c2800fb097287e53776934f1c5"
ALIGN_RATE = 16_000
FRAME_MS = 20


def labels(text, vocab):
    """Keep each displayed word attached to all the characters it is spoken as."""
    tokens, words = [], []
    for word in text.split():
        expanded = unicodedata.normalize("NFKD", spoken_text(word).upper().replace("’", "'"))
        pronounced = "|".join(re.findall(r"[A-Z]+(?:'[A-Z]+)*", expanded))
        if not pronounced:
            raise ValueError(f"No pronunciation for {word!r}")
        if tokens:
            tokens.append(vocab["|"])
        start = len(tokens)
        tokens.extend(vocab[letter] for letter in pronounced)
        words.append((start, len(tokens)))
    return tokens, words


def best_path(logits, tokens, blank):
    """Follow the highest-scoring CTC path through the required text."""
    states = np.full(2 * len(tokens) + 1, blank)
    states[1::2] = tokens
    skips = (states[2:] != blank) & (states[2:] != states[:-2])
    score = np.full(states.size, -np.inf)
    score[0] = 0
    predecessor = np.zeros((len(logits), states.size), dtype=np.uint8)
    for t, frame in enumerate(logits):
        best = score.copy()
        advance = score[:-1] > best[1:]
        best[1:][advance] = score[:-1][advance]
        predecessor[t, 1:][advance] = 1
        advance = skips & (score[:-2] > best[2:])
        best[2:][advance] = score[:-2][advance]
        predecessor[t, 2:][advance] = 2
        score = best + frame[states]
    state = states.size - 2 + np.argmax(score[-2:])
    if not np.isfinite(score[state]):
        raise ValueError("The clip is too short for its narration")
    path = np.empty(len(logits), dtype=np.int32)
    for t in range(len(logits) - 1, -1, -1):
        path[t] = state
        state -= predecessor[t, state]
    return path


def align(session, samples, text, vocab):
    tokens, words = labels(text, vocab)
    signal = (samples - samples.mean()) / np.sqrt(samples.var() + 1e-7)
    logits, = session.run(None, {"input_values": signal[None, :]})
    path = best_path(logits[0], tokens, vocab["<pad>"])
    frames = [np.flatnonzero(path == 2 * pos + 1) for pos in range(len(tokens))]
    spans = [(int(frames[a][0]) * FRAME_MS, (int(frames[b - 1][-1]) + 1) * FRAME_MS) for a, b in words]
    ends = [a for a, _ in spans[1:]] + [len(samples) * 1000 // ALIGN_RATE]
    # Bridge short waits for the next character while leaving longer pauses unhighlighted.
    return [(a, min(next_start, b + 70)) for (a, b), next_start in zip(spans, ends, strict=True)]


def chapter_timing(chapter, voice, session, vocab):
    name = filename(chapter["number"])
    data = load(voice / "manifest.json")["chapters"][name]
    request = script(chapter)
    audio = voice / data["file"]
    if (data["scriptSha256"] != digest(packed(request)) or data["sha256"] != digest(audio.read_bytes())):
        raise ValueError(f"Voice inputs do not match {name}")
    pcm = subprocess.check_output([
        os.getenv("FFMPEG", "ffmpeg"), "-v", "error", "-i", audio,
        "-ac", "1", "-ar", str(ALIGN_RATE), "-f", "f32le", "pipe:1",
    ])
    samples = np.frombuffer(pcm, dtype="<f4")
    output = {}
    for segment, clip in zip(request["segments"], data["clips"], strict=True):
        if segment["id"] != clip["id"]:
            raise ValueError(f"Narration and voice clip differ at {clip['id']}")
        start = round(clip["start"] * ALIGN_RATE / RATE)
        end = round(clip["end"] * ALIGN_RATE / RATE)
        output[clip["id"]] = align(session, samples[start:end], segment["text"], vocab)
    print(f"{name}: {sum(map(len, output.values()))} timed words", flush=True)
    return name, {"voiceSha256": data["sha256"], "scriptSha256": data["scriptSha256"], "clips": output}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("voice", "model", "vocab", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    if digest(args.model.read_bytes()) != MODEL_SHA or digest(args.vocab.read_bytes()) != VOCAB_SHA:
        raise ValueError("Speech alignment model or vocabulary differs from the pinned download")
    if load(args.voice / "manifest.json")["sampleRate"] != RATE:
        raise ValueError("Unexpected recording sample rate")
    vocab = load(args.vocab)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(args.model), sess_options=options, providers=["CPUExecutionProvider"])
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        result = dict(pool.map(lambda ch: chapter_timing(ch, args.voice, session, vocab), chapters()))
    # Put each clip on one line so a changed cue can be reviewed in Git.
    blocks = []
    for name, chapter in result.items():
        header = {key: chapter[key] for key in ("voiceSha256", "scriptSha256")}
        clips = [f"      {json.dumps(key)}: {json.dumps(spans, separators=(',', ':'))}"
                 for key, spans in chapter["clips"].items()]
        blocks.append(f"    {json.dumps(name)}: " + json.dumps(header)[:-1] + ', "clips": {\n'
                      + ",\n".join(clips) + "\n    }}")
    output = '{"modelSha256": ' + json.dumps(MODEL_SHA) + ', "chapters": {\n' + ",\n".join(blocks) + "\n}}\n"
    temporary = args.output.with_suffix(".tmp")
    temporary.write_text(output, encoding="utf-8")
    temporary.replace(args.output)


if __name__ == "__main__":
    main()
