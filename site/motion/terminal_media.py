"""Render actual command bytes, source frames and losslessly joined narration."""

import hashlib
import os
import subprocess
import wave
from array import array
from pathlib import Path

from drawing import (
    DARK,
    GOLD,
    INK,
    MUTED,
    PAPER,
    TEAL,
    WHITE,
    bgr,
    fit,
    font,
    literal,
    movement,
)
from edition import clock
from motion_design import MINT, band
from PIL import Image, ImageDraw, ImageOps
from terminal_film import RATE


def pcm(path):
    return subprocess.check_output(
        [
            os.environ.get("FFMPEG", "ffmpeg"),
            "-v",
            "error",
            "-nostdin",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-ar",
            str(RATE),
            "-f",
            "s16le",
            "pipe:1",
        ]
    )


def narration_pcm(ch, public):
    original = pcm(public / ch["audio"])
    count = ch["original_samples"]
    if len(original) < 2 * count - 2:
        raise ValueError("Truncated source audio")
    original = original[: count * 2]
    if not ch["terminal_demos"]:
        return original
    voice = ch["voice_file"]
    folder = os.environ.get("BASH_NARRATION")
    if not folder:
        raise ValueError("Set BASH_NARRATION to the verified narration bundle")
    asset = Path(folder) / voice["file"]
    if hashlib.sha256(asset.read_bytes()).hexdigest() != voice["sha256"]:
        raise ValueError("Wrong SpeechKit narration file")
    clips = pcm(asset)
    if len(clips) != voice["samples"] * 2:
        raise ValueError("New narration sample count differs")
    cursor = 0
    chunks = []
    for d in ch["terminal_demos"]:
        cut = d["cut_sample"]
        # The published caption gap is digital silence. Reject a cut through speech.
        window = array("h", original[(cut - 65) * 2 : (cut + 65) * 2])
        if max(map(abs, window), default=0) > 160:
            raise ValueError(f"No quiet edit point at {d['id']}")
        a = d["voice_sample"]
        span = clips[2 * a : 2 * (a + d["samples"])]
        if span[:128] != bytes(128) or span[-128:] != bytes(128):
            raise ValueError(f"Non-silent clip edge at {d['id']}")
        chunks.extend([original[cursor * 2 : cut * 2], span])
        cursor = cut
    chunks.append(original[cursor * 2 :])
    audio = b"".join(chunks)
    if abs(len(audio) / (2 * RATE) - ch["duration_ms"] / 1000) > 0.001:
        raise ValueError("Narration and film clocks diverge")
    return audio


def mix(ch, public, tmp, run):
    if not ch["terminal_demos"]:
        return public / ch["audio"]
    audio = narration_pcm(ch, public)
    wav = tmp / "narration.wav"
    with wave.open(str(wav), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframes(audio)
    # Encode the assembled continuous timeline once, with a single AAC priming interval.
    compressed = tmp / "narration.m4a"
    run(["-i", wav, "-c:a", "aac", "-b:a", "80k", compressed])
    return compressed


def text_at(draw, x, y, value, face, size, width, lines=1, fill=INK):
    actual, parts = fit(value, face, size, width, lines)
    for j, line in enumerate(parts):
        draw.text(
            (x, y + round(j * actual * 1.17)),
            line,
            font=font(face, actual),
            fill="#" + fill,
            anchor="lt",
        )


def figure_card(fig, source, path):
    page = Image.new("RGB", (1280, 720), "#" + PAPER)
    p = ImageDraw.Draw(page)
    text_at(p, 66, 36, "From the source lesson", "bold", 27, 1035, fill=TEAL)
    text_at(p, 67, 87, fig["title"], "serif", 43, 1144)
    p.line((65, 149, 1214, 149), fill="#b5c6bb", width=2)
    with Image.open(source / fig["image"]) as src:
        src = src.convert("RGB")
        crop = fig.get("crop")

        def place(pic, box):
            x, y, w, h = box
            pic = ImageOps.contain(pic, (w, h), Image.Resampling.LANCZOS)
            px = x + (w - pic.width) // 2
            py = y + (h - pic.height) // 2
            page.paste(pic, (px, py))
            p.rectangle(
                (px, py, px + pic.width, py + pic.height), outline="#a4b6ae", width=1
            )
            return px, py, pic.width, pic.height

        if crop:
            left, top, w, h = crop
            sw, sh = src.size
            bx = tuple(
                round(v)
                for v in (
                    left * sw / 100,
                    top * sh / 100,
                    (left + w) * sw / 100,
                    (top + h) * sh / 100,
                )
            )
            px, py, pw, ph = place(src, (65, 198, 520, 325))
            p.rectangle(
                (
                    px + left * pw / 100,
                    py + top * ph / 100,
                    px + (left + w) * pw / 100,
                    py + (top + h) * ph / 100,
                ),
                outline="#ffcc68",
                width=3,
            )
            place(src.crop(bx), (607, 181, 606, 365))
            text_at(p, 66, 544, "Lesson frame", "sans", 21, 490, fill=MUTED)
            text_at(p, 608, 544, "Enlarged detail", "sans", 21, 535, fill=MUTED)
        else:
            place(src, (65, 162, 1148, 409))
    p.rectangle((65, 596, 1215, 681), fill="#dcebe1")
    text_at(p, 84, 612, fig["course"], "bold", 25, 1101)
    text_at(
        p,
        84,
        649,
        fig["lesson"] + "   ·   Source " + clock(fig["time"] * 1000),
        "sans",
        24,
        1092,
    )
    page.save(path)


def terminal_text(d, a, b, x, y, line, size, color, z=24, enter=0):
    # Preserve shell indentation, empty fields and repeated spaces in the visible terminal.
    tags = rf"\an7\fnDejaVu Sans Mono\fs{size}\1c&H{bgr(color)}&"
    value = literal(line).replace(" ", r"\h")
    if enter:
        end = min(b, a + 320)
        d.frames(a, end)
        for t0, t1, (x0, y0), (x1, y1) in movement(
            a, end, (x - enter, y), (x, y), "enter"
        ):
            d.event(t0, t1, z, tags + rf"\move({x0},{y0},{x1},{y1},0,{t1 - t0})", value)
        a = end
    d.event(a, b, z, tags + rf"\pos({x},{y})", value)


def replay(d, ch):
    for demo in ch["terminal_demos"]:
        a, b = demo["start"], demo["end"]
        d.rect(a, b, 0, 0, 1280, 720, PAPER, 20)
        d.rect(a, b, 0, 0, 1280, 82, DARK, 21)
        d.rect(a, b, 0, 0, 1280, 5, TEAL, 22)
        d.text(
            a,
            b,
            67,
            37,
            "GNU Bash 5.3   /   Browser terminal",
            28,
            "bold",
            MINT,
            880,
            z=22,
        )
        d.text(
            a,
            b,
            1214,
            44,
            f"Chapter {ch['number']:02}",
            24,
            "sans",
            MINT,
            240,
            z=22,
            align=9,
        )
        d.text(a, b, 64, 102, demo["title"], 49, "serif", INK, 1150, z=22, enter=11)
        d.rounded(a, b, 64, 181, 1152, 454, DARK, 21, radius=13)
        steps = demo["steps"]
        for j, s in enumerate(steps):
            start = a if not j else s["start"]
            end = steps[j + 1]["start"] if j + 1 < len(steps) else b
            span = end - start
            commands = s["code"].splitlines()
            lines = s["stdout"].splitlines() + s["stderr"].splitlines()
            width = max(map(len, [*commands, *lines, " "]))
            size = min(32, int(1128 / (0.604 * (width + 3))))
            if size < 18:
                raise ValueError(f"Command too long to show: {demo['id']}")
            # All commands are actual guest input; the reveal is retimed for reading alongside narration.
            typing = min(2450, round(span * 0.31))
            d.frames(start, start + typing)
            total = sum(len(t) + 1 for t in commands)
            old = 0
            for k, line in enumerate(commands):
                x = 91
                y = 214 + 43 * k
                lead = "$ " if k == 0 else "  "
                t0 = start + round(typing * old / total)
                old += len(line) + 1
                t1 = start + round(typing * old / total)
                segments = min(24, max(2, len(line)))
                for i in range(segments):
                    l = t0 + round((t1 - t0) * i / segments)
                    r = t0 + round((t1 - t0) * (i + 1) / segments)
                    prefix = line[: round(len(line) * (i + 1) / segments)]
                    terminal_text(d, l, r, x, y, lead + prefix + "▌", size, MINT)
                terminal_text(d, t1, end, x, y, lead + line, size, WHITE)
            y_out = 248 + 43 * len(commands)
            show = start + typing + min(320, span * 0.06)
            band(d, show, end, 91, y_out - 10, 1090, 3, "548077", duration=520, z=23)
            if not lines:
                d.text(
                    show,
                    end,
                    92,
                    y_out + 13,
                    "No output",
                    26,
                    "sans",
                    "BCD3C6",
                    1040,
                    z=24,
                )
            for k, line in enumerate(lines):
                terminal_text(
                    d,
                    show + min(k * 260, span * 0.1),
                    end,
                    94,
                    y_out + 7 + k * 37,
                    line,
                    min(31, size),
                    GOLD,
                    enter=11,
                )
            if j == 0 and demo["setup"] and y_out + len(lines) * 37 < 552:
                fixture = "Setup   " + demo["setup"].replace("\n", "; ")
                fsize = min(22, int(1110 / (0.604 * len(fixture))))
                if fsize >= 16:
                    terminal_text(d, start, end, 92, 587, fixture, fsize, "BAD1C4")
            d.text(
                start,
                end,
                66,
                658,
                f"Command {j + 1} of {len(steps)}",
                24,
                "sans",
                MUTED,
                650,
                z=24,
            )
            d.text(
                show,
                end,
                1211,
                658,
                f"Step exit status {s['status']}",
                24,
                "bold",
                TEAL,
                280,
                z=24,
                align=9,
                enter=9,
            )
