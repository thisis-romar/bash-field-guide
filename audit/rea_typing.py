"""Replay the Bash typing game using the REA source checkout on the test runner."""

import argparse
import functools
import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path

TERMINAL = Path(__file__).resolve().parents[1] / "site" / "terminal"
sys.path.insert(0, str(TERMINAL))
from guest import guide_data
from typing_game import curriculum, publish_game


def step(name, action, selector=None, **options):
    result = dict(step_id=name, action=action, timeout_ms=10000, **options)
    if selector is not None:
        result["locator"] = {"kind": "css", "selector": selector}
    return result


def wait(name, selector, state="visible"):
    return step(name, "wait_for", selector, state=state)


def input_value(name, action, selector, value):
    return step(name, action, selector, value={"source": "literal", "value": value})


def cases(demos, base_url):
    lesson = {demo["id"]: demo for demo in demos}
    redirect = base_url + "?example=redirect"
    completion = "#completion:not([hidden])"
    editor = "#command"
    redirection = [
        wait("left-shift-cue", "#keyboard [data-code=ShiftLeft].next"),
        wait("bracket-key-cue", "#keyboard [data-code=BracketLeft].next"),
        step("mistype", "press", editor, key="x"),
        wait("error-feedback", '#command[aria-invalid="true"]'),
        input_value("type-redirection", "fill", editor, lesson["redirect"]["rounds"][0]["code"]),
        wait("result-card", completion),
        wait("three-stars", '#stars[aria-label="3 of 3 accuracy stars"]'),
        wait("xp-awarded", '#result-stats dd:text-is("+60 XP")'),
        step("open-problem-keys", "click", "#review-keys"),
        wait("problem-key-recorded", '#library-list .item-progress:text-is("1/2 missed")'),
        step("open-targeted-drill", "click", "#library-list .library-item"),
        wait("targeted-drill", '#lesson-title:text-is("Practice {")'),
        input_value("practice-problem-key", "fill", editor, "{{{ *** ||| {{{"),
        wait("targeted-drill-complete", completion),
        wait("drill-preserves-credits", '#course-progress[value="1"]'),
        step("return-to-command", "click", "#next"),
        step("choose-round-two", "click", "#round-nav li:nth-child(2) button"),
        wait("round-two", '#round-nav li:nth-child(2) button[aria-current="step"]'),
    ]
    yield "redirection-and-drill", redirect, (1280, 900), redirection

    hand_placement = [
        wait("left-index-home", '#fingers [data-finger="3"][data-home="F"]'),
        wait("right-index-home", '#fingers [data-finger="6"][data-home="J"]'),
        wait("left-pinky-holds-shift", '#fingers [data-finger="0"].next.modifier'),
        wait("right-pinky-types-brace", '#fingers [data-finger="9"].next'),
        input_value("type-brace", "fill", editor, "{"),
        wait("left-thumb-for-space", '#fingers [data-finger="4"].next'),
        wait("right-thumb-for-space", '#fingers [data-finger="5"].next'),
        step("type-space", "press", editor, key="Space"),
        wait("progress-advanced", '#characters:text-is("2 / 30")'),
        wait("left-middle-for-e", '#fingers [data-finger="2"].next'),
    ]
    yield "hand-placement", redirect + "#coach", (1280, 1200), hand_placement

    settings = [
        step("open-settings", "click", "#open-settings"),
        wait("settings-open", "#settings[open]"),
        input_value("choose-dvorak", "select_option", 'select[name="layout"]', "dvorak"),
        input_value("right-hand-cues", "select_option", 'select[name="hands"]', "right"),
        input_value("five-minute-goal", "select_option", 'select[name="dailyGoal"]', "5"),
        step("hide-live-scores", "uncheck", 'input[name="live"]'),
        step("enable-error-sound", "check", 'input[name="errorsSound"]'),
        step("save-settings", "click", '#settings button[value="save"]'),
        wait("hide-live-scores-applied", "#live-score", "hidden"),
        wait("two-hands-disabled", "#fingers .hand-guide:first-child", "hidden"),
        wait("right-hand-visible", "#fingers .hand-guide:last-child"),
        wait("daily-goal-updated", '#daily-goal:text-is("5 min goal")'),
        step("enable-recall", "click", "#recall-mode"),
        wait("answer-hidden-in-recall", "#sample-code", "hidden"),
        step("reveal-hint", "click", "#hint"),
        wait("answer-shown", "#sample-code"),
        step("reopen-lesson", "goto", destination={"url": redirect}, wait_until="load"),
        wait("recall-saved", '#recall-mode[aria-pressed="true"]'),
        wait("goal-saved", '#daily-goal:text-is("5 min goal")'),
        step("reopen-settings", "click", "#open-settings"),
        wait("layout-saved", 'select[name="layout"] option[value="dvorak"]:checked', "attached"),
        wait("audio-setting-saved", 'input[name="errorsSound"]:checked'),
        step("close-settings", "click", '#settings button[value="cancel"]'),
    ]
    yield "settings-and-recall", redirect, (1280, 900), settings

    multiline_url = base_url + "?example=patterns"
    command = lesson["patterns"]["rounds"][0]["code"]
    first, second = command.split("\n")
    multiline = [
        wait("practice-visible", editor),
        input_value("type-first-line", "fill", editor, first),
        step("insert-line-break", "press", editor, key="Enter"),
        wait("line-break-matched", '#characters:text-is("' + str(len(first) + 1) + " / " + str(len(command)) + '")'),
        input_value("type-both-lines", "fill", editor, first + "\n" + second),
        wait("multiline-result", completion),
    ]
    yield "mobile-multiline", multiline_url, (390, 844), multiline

    rounds = [round_ for demo in demos for round_ in demo["rounds"]]
    campaign = []
    for index, round_ in enumerate(rounds, 1):
        campaign.extend([
            input_value(f"type-round-{index}", "fill", editor, round_["code"]),
            wait(f"pass-round-{index}", editor + "[readonly]"),
        ])
        if index < len(rounds):
            campaign.append(step(f"advance-round-{index}", "press", editor, key="Enter"))
    campaign.extend([
        wait("all-rounds-cleared", f'#course-progress[value="{len(rounds)}"]'),
        wait("all-terms-practiced", '#term-count:text-is("83 / 83")'),
        wait("experience-total", f'#xp:text-is("{60 * len(rounds)} XP")'),
    ])
    yield "full-course", base_url + "?example=" + demos[0]["id"], (1280, 900), campaign


def run_scenario(audit_root, chrome, name, url, viewport, actions):
    evidence = audit_root / "evidence"
    width, height = viewport
    scenario = {
        "browser": {"mode": "launch", "executable_path": str(chrome)},
        "start_url": {"url": url},
        "environment": {
            "viewport": {"width": width, "height": height, "device_scale_factor": 1},
            "locale": "en-CA",
            "timezone": "America/Toronto",
            "reduced_motion": "reduce",
        },
        "actions": actions,
        "capture": {"at_end": ["accessibility", "url"]},
    }
    if name == "hand-placement":
        scenario["capture"]["at_end"].append("screenshot")
    source = evidence / f"{name}.scenario.json"
    source.write_text(json.dumps(scenario, indent=2) + "\n", encoding="utf-8")
    cli = ["node", str(audit_root / "rea" / "scripts" / "rea.mjs")]
    for command in ("validate-browser-scenario", "capture-browser-scenario"):
        args = [*cli, command, str(source), "--json"]
        if name == "hand-placement" and command == "capture-browser-scenario":
            args.extend(["--detail", "complete"])
        process = subprocess.run(
            args,
            text=True,
            capture_output=True,
            timeout=210,
        )
        if process.returncode:
            print(process.stdout, process.stderr, file=sys.stderr)
            process.check_returncode()
        payload = json.loads(process.stdout)
        if not isinstance(payload, dict) or payload.get("error"):
            raise ValueError(f"{name} {command}: {payload}")
        if command == "validate-browser-scenario":
            if payload.get("valid") is not True or payload.get("actions") != len(actions):
                raise ValueError(f"{name} received an incomplete REA validation")
        (evidence / f"{name}.{command}.json").write_text(
            json.dumps(payload, indent=2) + "\n", encoding="utf-8"
        )
    print(f"REA passed {name} ({len(actions)} browser actions).", flush=True)


def main(audit_root, chrome):
    guide = guide_data(audit_root)
    exercises = json.loads((TERMINAL / "exercises.json").read_text())
    data = curriculum(exercises, guide, [])
    public = audit_root / "preview"
    dest = public / "terminal"
    dest.mkdir(parents=True, exist_ok=True)
    publish_game(exercises, guide, [], dest)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=public)
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            base_url = f"http://127.0.0.1:{server.server_port}/terminal/index.html"
            for name, url, viewport, actions in cases(data["lessons"], base_url):
                run_scenario(audit_root, chrome, name, url, viewport, actions)
        finally:
            server.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit_root", type=Path)
    parser.add_argument("chrome", type=Path)
    arguments = parser.parse_args()
    if not arguments.chrome.is_file():
        parser.error("Supply the installed Chrome executable")
    main(arguments.audit_root.resolve(), arguments.chrome.resolve())
