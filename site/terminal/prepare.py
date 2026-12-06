"""Install the pinned VM assets, course exercises and guest filesystem into Pages."""

import argparse
import hashlib
import json
import shutil
import tarfile
from pathlib import Path

from guest import build, extension_exercises, guide_data
from typing_game import publish_game

HERE = Path(__file__).resolve().parent


def install(inputs, public):
    dest = public / "terminal"
    dest.mkdir(parents=True, exist_ok=True)
    lock = json.loads((HERE / "inputs.json").read_text())
    for asset in lock:
        p = inputs / asset["name"]
        if hashlib.sha256(p.read_bytes()).hexdigest() != asset["sha256"]:
            raise ValueError(f"Emulator asset digest mismatch: {p.name}")
    for name in ("seabios.bin", "vgabios.bin", "vmlinuz-lts"):
        shutil.copyfile(inputs / name, dest / name)
    for pkg, names in [
        (
            "v86-0.5.494.tgz",
            {
                "package/build/libv86.js": "libv86.js",
                "package/build/v86.wasm": "v86.wasm",
                "package/build/v86-fallback.wasm": "v86-fallback.wasm",
                "package/LICENSE": "LICENSE-v86.txt",
            },
        ),
        (
            "xterm-6.0.0.tgz",
            {
                "package/lib/xterm.js": "xterm.js",
                "package/css/xterm.css": "xterm.css",
                "package/LICENSE": "LICENSE-xterm.txt",
            },
        ),
    ]:
        with tarfile.open(inputs / pkg) as tar:
            for source, target in names.items():
                (dest / target).write_bytes(tar.extractfile(source).read())
    exercises = json.loads((HERE / "exercises.json").read_text())
    extensions = extension_exercises()
    source = guide_data(public)
    build(
        [inputs / a["name"] for a in lock if a["name"].endswith(".apk")],
        public,
        exercises + extensions,
        dest / "root.cpio.gz",
    )
    for name in (
        "lab.html",
        "terminal.js",
        "terminal.css",
        "NOTICE.txt",
        "inputs.json",
    ):
        shutil.copyfile(HERE / name, dest / name)
    choices = [
        {
            "id": d["id"],
            "title": d["title"],
            "group": "Video demonstrations",
            "covers": d["covers"],
        }
        for d in exercises
    ]
    choices.extend(
        {
            "id": case["id"],
            "title": case["title"],
            "group": "Supplemental lessons" if case["id"].startswith("supp-") else "Vault audit lessons",
        }
        for case in extensions
    )
    shell_only = []
    for code, label, field in (
        ("lab", "Chapter labs", "labs"),
        ("extra", "Advanced experiments", "experiments"),
    ):
        for n, l in enumerate(source[field], 1):
            ident = f"{code}-{n:02}"
            shell_only.append(ident)
            choices.append(
                {
                    "id": ident,
                    "title": l.get("labTitle", l["title"]),
                    "group": label,
                }
            )
    choices.append({
        "id": "report-project",
        "title": "Run the reporting CLI tests",
        "group": "Learning path project",
    })
    (dest / "examples.json").write_text(json.dumps(choices, ensure_ascii=False))
    publish_game(exercises, source, shell_only, dest)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", type=Path)
    p.add_argument("public", type=Path)
    a = p.parse_args()
    install(a.inputs, a.public)
