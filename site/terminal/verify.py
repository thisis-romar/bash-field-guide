"""Exercise the self-hosted browser guest over its serial TTY before rendering."""

import argparse
import base64
import functools
import hashlib
import http.server
import json
import os
import re
import threading
from pathlib import Path

from guest import extension_exercises, guide_data
from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent


class QuietServer(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def verify_typing(browser, base_url, demos):
    game = browser.new_page(viewport={"width": 1280, "height": 640})
    game.goto(base_url + "index.html?example=redirect")
    demo = next(row for row in demos if row["id"] == "redirect")
    first_code = demo["steps"][0]["code"]
    editor = game.get_by_role("textbox", name="Your command")
    expect(game.get_by_role("heading", name=demo["title"])).to_be_visible()
    expect(game.get_by_role("link", name="Open Bash lab")).to_have_attribute(
        "href", "lab.html?example=redirect"
    )
    expect(game.locator("#keyboard [data-code=BracketLeft]")).to_have_class(
        re.compile(r"\bnext\b")
    )
    expect(game.locator("#keyboard [data-code=ShiftLeft]")).to_have_class(
        re.compile(r"\bnext\b")
    )
    expect(game.locator('#fingers [data-finger="3"]')).to_have_text("F")
    expect(game.locator('#fingers [data-finger="6"]')).to_have_text("J")
    expect(game.locator('#fingers [data-finger="9"].next')).to_be_visible()
    expect(game.locator('#fingers [data-finger="0"].next.modifier')).to_be_visible()
    assert game.evaluate("""() => {
        const hands = document.querySelector('#fingers').getBoundingClientRect();
        const entry = document.querySelector('#command').getBoundingClientRect();
        return hands.left >= entry.right && hands.bottom <= innerHeight && entry.bottom <= innerHeight;
    }""")
    editor.press("x")
    expect(editor).to_have_attribute("aria-invalid", "true")
    expect(editor).to_have_value("")
    expect(game.locator("#accuracy")).to_have_text("0%")
    editor.press("Backspace")
    editor.press_sequentially(first_code[0])
    expect(game.locator('#fingers .finger-thumb.next')).to_have_count(2)
    editor.press("Space")
    expect(game.locator('#fingers [data-finger="2"].next')).to_be_visible()
    editor.press_sequentially(first_code[2:])
    expect(editor).to_have_attribute("readonly", "")
    expect(game.locator("#feedback")).to_have_text("Exact match. Round cleared.")
    expect(game.locator("#result-output")).to_contain_text("warning")
    expect(game.locator("#stars")).to_have_attribute("aria-label", "3 of 3 accuracy stars")
    expect(game.locator("#result-stats")).to_contain_text("+60 XP")
    game.get_by_role("button", name="Review problem keys").click()
    problem_key = game.locator("#library-list").get_by_role("button", name=re.compile(r"^\{"))
    expect(problem_key).to_contain_text("1/2 missed")
    problem_key.click()
    expect(game.get_by_role("heading", name="Practice {")).to_be_visible()
    editor.fill(game.locator("#target").text_content())
    expect(game.locator("#feedback")).to_have_text("Warm-up complete.")
    expect(game.locator("#round-count")).to_contain_text("1 /")
    game.get_by_role("button", name="Return to lesson").click()
    game.get_by_role("button", name="Round 2", exact=True).click()
    expect(game.locator("#round-index")).to_have_text("Round 2 of 2")
    game.get_by_role("button", name="Settings", exact=True).click()
    dialog = game.get_by_role("dialog", name="Practice settings")
    dialog.get_by_role("combobox", name="Keyboard layout").select_option("dvorak")
    dialog.get_by_role("combobox", name="Finger cues").select_option("right")
    dialog.get_by_role("combobox", name="Daily practice goal").select_option("5")
    dialog.get_by_role("checkbox", name="Live speed and accuracy").uncheck()
    dialog.get_by_role("combobox", name="Mistake handling").select_option("edit")
    dialog.get_by_role("button", name="Save settings").click()
    expect(game.locator("#keyboard [data-code=KeyQ]")).to_contain_text("'")
    expect(game.locator("#fingers .hand-guide:visible")).to_have_count(1)
    expect(game.locator('#fingers [data-side="right"] [data-finger="6"]')).to_have_text("H")
    expect(game.locator("#live-score")).to_be_hidden()
    editor.press("x")
    expect(editor).to_have_value("x")
    editor.press("Backspace")
    game.get_by_role("button", name="Recall", exact=True).click()
    expect(game.locator("#sample-code")).to_be_hidden()
    game.get_by_role("button", name="Show example").click()
    expect(game.locator("#sample-code")).to_be_visible()
    game.reload()
    expect(game.locator("#round-count")).to_contain_text("1 /")
    expect(game.locator("#sample-code")).to_be_hidden()
    expect(game.locator("#daily-goal")).to_have_text("5 min goal")
    expect(game.locator("#live-score")).to_be_hidden()
    game.goto(base_url + "index.html?term=caller")
    game.get_by_role("button", name="Copy", exact=True).click()
    expect(game.locator("#target")).to_contain_text("caller 0")
    game.goto(base_url + "index.html?example=lab-01")
    expect(game.locator("#examples")).to_have_value("lab-01")
    game.close()

    mobile = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True)
    mobile.add_init_script(
        """localStorage.setItem('bash-field-guide.typing.v1',
        JSON.stringify({cleared: ['resolution:1'], streak: 1, best: 2}));"""
    )
    mobile.set_viewport_size({"width": 390, "height": 640})
    mobile.goto(base_url + "index.html?example=redirect")
    expect(mobile.locator("#fingers")).to_be_visible()
    assert mobile.evaluate("""() => {
        const hands = document.querySelector('#fingers').getBoundingClientRect();
        const entry = document.querySelector('#command').getBoundingClientRect();
        return hands.bottom <= entry.top && entry.top <= innerHeight - 24;
    }""")
    mobile.set_viewport_size({"width": 390, "height": 844})
    mobile.goto(base_url + "index.html?example=patterns")
    expect(mobile.locator("#round-count")).to_contain_text("1 /")
    expect(mobile.locator("#best-streak")).to_have_text("Best 2")
    assert mobile.evaluate("document.documentElement.scrollWidth <= innerWidth")
    first, second = mobile.locator("#target").text_content().split("\n")
    editor = mobile.get_by_role("textbox", name="Your command")
    editor.press_sequentially(first)
    editor.press("Enter")
    editor.press_sequentially(second)
    expect(editor).to_have_value(first + "\n" + second)
    expect(mobile.locator("#round-count")).to_contain_text("2 /")
    mobile.close()

    campaign = browser.new_page()
    campaign.goto(base_url + "index.html?example=" + demos[0]["id"])
    data = json.loads(campaign.locator("#typing-data").text_content())
    rounds = [step for lesson in data["lessons"] for step in lesson["rounds"]]
    assert len(rounds) == sum(len(demo["steps"]) for demo in demos)
    unmapped = campaign.evaluate(
        """characters => {
          const keyboard = document.createElement('div');
          const fingers = document.createElement('div');
          const next = document.createElement('p');
          const coach = window.bashTypingKeyboard.guide(keyboard, fingers, next);
          const layouts = [...document.querySelectorAll('[name=layout] option')].map(option => option.value);
          return layouts.flatMap(layout => {
            coach.draw(window.bashTypingProgress.settings({layout}));
            return characters.filter(character => {
              coach.suggest(character, true);
              return !keyboard.querySelector('.keycap.next');
            }).map(character => [layout, character]);
          });
        }""",
        arg=sorted({character for step in rounds for character in step["code"]}),
    )
    assert not unmapped, f"Keyboard hints missing: {unmapped!r}"
    editor = campaign.get_by_role("textbox", name="Your command")
    for step in rounds:
        editor.fill(step["code"])
        expect(editor).to_have_attribute("readonly", "")
        editor.press("Enter")
    expect(campaign.locator("#round-count")).to_have_text(f"{len(rounds)} / {len(rounds)}")
    expect(campaign.locator("#term-count")).to_have_text(f'{len(data["terms"])} / {len(data["terms"])}')
    expect(campaign.locator("#xp")).to_have_text(f"{60 * len(rounds)} XP")
    campaign.close()
    print(f"Typing game: all {len(rounds)} rounds cleared in Chromium.")


def verify(public):
    src = HERE / "exercises.json"
    demos = json.loads(src.read_text())
    guide = guide_data(public)
    cases = {d["id"]: [s["expected"] for s in d["steps"]] for d in demos}
    for label, rows in (("lab", guide["labs"]), ("extra", guide["experiments"])):
        for i, row in enumerate(rows, 1):
            cases[f"{label}-{i:02}"] = [
                row["expected"].replace("{major}", "5").replace("{assoc}", "2") + "\n"
            ]
    cases["report-project"] = ["Report project: seven checks passed.\n"]
    extensions = extension_exercises()
    audit_labs = sum(demo["id"].startswith("cov-") for demo in extensions)
    supplemental_labs = sum(demo["id"].startswith("supp-") for demo in extensions)
    cases.update({demo["id"]: [step["expected"] for step in demo["steps"]] for demo in extensions})
    received = {}
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(QuietServer, directory=public)
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=os.getenv("CHROME_BIN") or None
            )
            base_url = f"http://127.0.0.1:{server.server_port}/terminal/"
            verify_typing(browser, base_url, demos)
            tab = browser.new_page()
            tab.goto(base_url + "lab.html?example=resolution")
            tab.get_by_role("button", name="Start Bash").click()
            tab.wait_for_function(
                "window.bashLab && bashLab.read().includes('bash$ ')", timeout=130000
            )

            def send(command, marker, timeout=45000):
                pos = tab.evaluate("bashLab.read().length")
                tab.evaluate("s=>bashLab.send(s)", command + "\n")
                tab.wait_for_function(
                    "([p,m])=>bashLab.read().slice(p).replaceAll('\\r','').includes(m)",
                    arg=[pos, marker],
                    timeout=timeout,
                )
                return tab.evaluate("p=>bashLab.read().slice(p)", pos).replace("\r", "")

            tab.get_by_role("button", name="Run example").click()
            tab.wait_for_function(
                "bashLab.read().includes('documented\\n') || bashLab.read().includes('documented\\r\\n')",
                timeout=30000,
            )
            setup = "task(){ printf 'completed=%s\\n' \"$1\"; }; complete -W 'check publish' task; printf '@@%s\\n' READY"
            send(setup, "@@READY\n")
            send("task ch\t", "completed=check\n")
            send("rintf '@@%s\\n' CURSOR_READYx\x01p\x05\x7f", "@@CURSOR_READY\n")
            send(
                """history -s 'printf "@@%s\\n" HIST'ORY_READY; printf '@@%s\\n' SEEDED""",
                "@@SEEDED\n",
            )
            send("\x12HISTORY_READY\x05", "@@HISTORY_READY\n")
            meta = send(
                "stty -echo; printf '\\n@@B='; compgen -b | tr '\\n' ' '; printf '\\n@@K='; compgen -k | tr '\\n' ' '; printf '\\n@@V=%s;%s\\n' \"$BASH_VERSION\" \"$(uname -r)\"; printf '@@%s\\n' META",
                "@@META\n",
            )
            builtins = sorted(re.search(r"^@@B=([^\n]+)", meta, re.MULTILINE)[1].split())
            keywords = sorted(re.search(r"^@@K=([^\n]+)", meta, re.MULTILINE)[1].split())
            used = {word for d in demos for word in d["covers"]}
            if (
                builtins != sorted(row[0] for row in guide["builtins"])
                or keywords != sorted(row[0] for row in guide["keywords"])
                or used != set(builtins + keywords)
            ):
                raise ValueError(
                    "The demonstrated inventory differs from the actual Bash runtime"
                )
            version, kernel = re.search(r"^@@V=([^;]+);([^\n]+)", meta, re.MULTILINE).groups()
            for key, expected in cases.items():
                answer = send(
                    f"/lab/start check {key}; printf '@@%s\\n' DONE", "@@DONE\n"
                )
                rows = re.findall(
                    r"^@@ROW\|([^|]+)\|(\d+)\|(\d+)\|([A-Za-z0-9+/=]*)\|([A-Za-z0-9+/=]*)$",
                    answer,
                    re.MULTILINE,
                )
                if len(rows) != len(expected):
                    raise ValueError(f"Incomplete recording for {key}: {answer!r}")
                results = []
                for (ident, num, status, out, err), want in zip(
                    rows, expected, strict=True
                ):
                    stdout = base64.b64decode(out).decode()
                    stderr = base64.b64decode(err).decode()
                    if ident != key or int(status) or stdout != want or stderr:
                        raise ValueError(
                            f"{key} step {num}: stdout {stdout!r}, stderr {stderr!r}, status {status}; expected {want!r}"
                        )
                    results.append(
                        {"stdout": stdout, "stderr": stderr, "status": int(status)}
                    )
                received[key] = results
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    info = {
        "engine": "v86 0.5.494",
        "bash": version,
        "kernel": kernel,
        "script_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
        "builtins": builtins,
        "keywords": keywords,
        "interactive_completion": "check",
        "interactive_editing": {"cursor": "Control-A and Control-E", "history": "Control-R"},
        "audit_labs": audit_labs,
        "supplemental_labs": supplemental_labs,
        "results": received,
    }
    (public / "terminal/validation.json").write_text(json.dumps(info, indent=2) + "\n")
    print(
        f"GNU Bash {version}, Linux {kernel}: {len(demos)} original demonstrations, "
        f"{audit_labs} audit demonstrations, {supplemental_labs} supplemental demonstrations, "
        f"{len(guide['labs'])} labs, "
        f"{len(guide['experiments'])} advanced experiments and interactive Readline checks passed."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("public", type=Path)
    verify(p.parse_args().public.resolve())
