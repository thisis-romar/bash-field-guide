"""Build a reproducible initial RAM filesystem for the browser's x86 Linux guest."""

import gzip
import io
import json
import stat
import tarfile
from pathlib import Path, PurePosixPath

INIT = """#!/bin/busybox sh
export PATH=/bin:/usr/bin:/sbin:/usr/sbin
/bin/busybox --install -s /bin
/bin/busybox mount -t devtmpfs devtmpfs /dev
mkdir -p /dev/pts /proc /sys /tmp /work /root
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devpts devpts /dev/pts
ln -sf /proc/self/fd /dev/fd
ln -sf /proc/self/fd/0 /dev/stdin
ln -sf /proc/self/fd/1 /dev/stdout
ln -sf /proc/self/fd/2 /dev/stderr
chmod 1777 /tmp
# A second serial port carries dimensions. Resizing never inserts commands into stdin.
(
  exec 7<>/dev/ttyS1 || exit
  stty -F /dev/ttyS1 raw -echo
  while IFS=" " read -r lines columns <&7; do
    case "$lines:$columns" in *[!0-9:]*|:*) continue;; esac
    stty -F /dev/ttyS0 rows "$lines" cols "$columns"
  done
) 2>/dev/null &
export HOME=/root TERM=xterm-256color LC_ALL=C
cd /work
while true; do
  setsid /bin/sh -c 'exec </dev/ttyS0 >/dev/ttyS0 2>&1; stty sane -onlcr; exec /bin/bash --noprofile --rcfile /etc/field-guide.rc -i'
done
"""
RC = """PS1='bash$ '
PS2='> '
HISTFILE=/tmp/history
practice() { /lab/start play "$1"; }
printf '\\nGNU Bash %s   |   /work\\n' "$BASH_VERSION"
"""


def guide_data(public):
    import re

    raw = (public / "bash-guide.html").read_text()
    return json.loads(
        re.search(
            r'<script id="guide-data" type="application/json">(.*?)</script>', raw, re.DOTALL
        )[1]
    )


def extension_exercises():
    path = Path(__file__).resolve().parent.parent / "learn/extension-exercises.json"
    return json.loads(path.read_text(encoding="utf-8"))


def build(apks, public, exercises, out):
    entries = {}

    def add(name, mode, body=b""):
        entries[name] = (mode, body)
        parent = PurePosixPath(name).parent
        while str(parent) != ".":
            entries.setdefault(str(parent), (stat.S_IFDIR | 0o755, b""))
            parent = parent.parent

    for apk in apks:
        with tarfile.open(apk, ignore_zeros=True) as t:
            for m in t:
                name = m.name.removeprefix("./").rstrip("/")
                if not name or name[0] in "/." or ".." in PurePosixPath(name).parts:
                    continue
                if m.isfile():
                    add(name, stat.S_IFREG | m.mode, t.extractfile(m).read())
                elif m.issym():
                    add(name, stat.S_IFLNK | 0o777, m.linkname.encode())
                elif m.islnk():
                    add(name, stat.S_IFREG | m.mode, t.extractfile(m).read())
                elif m.isdir():
                    add(name, stat.S_IFDIR | m.mode)
    for name in (
        "dev",
        "proc",
        "sys",
        "work",
        "root",
        "tmp",
        "bin",
        "usr/bin",
        "etc",
        "lab",
    ):
        add(name, stat.S_IFDIR | 0o755)
    add("bin/sh", stat.S_IFLNK | 0o777, b"busybox")
    add("usr/bin/env", stat.S_IFLNK | 0o777, b"/bin/busybox")
    add("guide-init", stat.S_IFREG | 0o755, INIT.encode())
    add("etc/field-guide.rc", stat.S_IFREG | 0o644, RC.encode())
    add("etc/passwd", stat.S_IFREG | 0o644, b"root:x:0:0:root:/root:/bin/bash\n")
    add("etc/group", stat.S_IFREG | 0o644, b"root:x:0:\n")
    guide = guide_data(public)
    files = {}
    for prefix, rows in [("lab", guide["labs"]), ("extra", guide["experiments"])]:
        for n, row in enumerate(rows, 1):
            files[f"{prefix}-{n:02}"] = row["code"]
    files["report"] = (public / "bash-capstone.sh").read_text()
    here = Path(__file__).resolve().parent
    project = here.parent / "learn/project"
    for path in sorted(project.iterdir()):
        if path.suffix in {".bash", ".tsv"}:
            add(f"lab/project/{path.name}", stat.S_IFREG | 0o644, path.read_bytes())
    files["report-project"] = "bash /lab/project/tests.bash"
    add("lab/runner.bash", stat.S_IFREG | 0o755, (here / "runner.bash").read_bytes())
    start_script = """#!/bin/bash
case $2 in
  foreground|editing|cov-cursor|cov-reverse-search|cov-history-designators) exec bash --noprofile --norc -ic 'source /lab/runner.bash "$@"' guide "$@" ;;
  *) exec bash --noprofile --norc /lab/runner.bash "$@" ;;
esac
"""
    add("lab/start", stat.S_IFREG | 0o755, start_script.encode())
    for ex in exercises:
        folder = "lab/steps/" + ex["id"] + "/"
        add(
            folder + "setup",
            stat.S_IFREG | 0o644,
            (ex["setup"] + "\n" if ex["setup"] else "").encode(),
        )
        for index, step in enumerate(ex["steps"], 1):
            add(
                folder + f"{index:02}",
                stat.S_IFREG | 0o644,
                (step["code"] + "\n").encode(),
            )
    for name, script in files.items():
        add(
            f"lab/{name}.bash",
            stat.S_IFREG | 0o755,
            ("#!/bin/bash\n" + script.rstrip() + "\n").encode(),
        )
    stream = io.BytesIO()

    def record(ino, path, mode, data):
        name = path.encode() + b"\0"
        fields = (
            ino,
            mode,
            0,
            0,
            2 if stat.S_ISDIR(mode) else 1,
            0,
            len(data),
            0,
            0,
            0,
            0,
            len(name),
            0,
        )
        stream.write(b"070701" + "".join(f"{v:08x}" for v in fields).encode() + name)
        stream.write(b"\0" * (-stream.tell() % 4))
        stream.write(data)
        stream.write(b"\0" * (-stream.tell() % 4))

    for i, (name, (mode, data)) in enumerate(sorted(entries.items()), 1):
        record(i, name, mode, data)
    record(len(entries) + 1, "TRAILER!!!", 0, b"")
    out.write_bytes(gzip.compress(stream.getvalue(), compresslevel=7, mtime=0))
