"""Publish typing rounds from the same examples used in the browser lab."""

import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent


def contains_term(code, term):
    # Limit matches to the terms already tagged by the lesson author. Shell
    # delimiters let us distinguish [ from [[ and . from a path or filename.
    delimiter = r"""[\s;'"()&|<>]"""
    return re.search(rf"(?:^|{delimiter}){re.escape(term)}(?=$|{delimiter})", code)


def curriculum(exercises, guide, shell_only):
    terms = {
        name: {"description": description, "kind": kind}
        for field, kind in (("builtins", "Builtin"), ("keywords", "Reserved word"))
        for name, description, *_ in guide[field]
    }
    lessons = []
    practiced = set()
    for exercise in exercises:
        rounds = []
        for index, step in enumerate(exercise["steps"]):
            code = step["code"]
            if exercise["id"] == "named" and index == 0:
                # caller lives in frame(), which the demo normally sets up offscreen.
                code = exercise["setup"] + "\n" + code
            words = [term for term in exercise["covers"] if contains_term(code, term)]
            practiced.update(words)
            rounds.append(
                dict(code=code, clue=step["narration"], output=step["expected"], terms=words)
            )
        lessons.append(
            dict(
                id=exercise["id"],
                title=exercise["title"],
                setup="" if exercise["id"] == "named" else exercise["setup"],
                rounds=rounds,
            )
        )
    if practiced != set(terms):
        raise ValueError(
            f"Typing coverage mismatch: missing {sorted(set(terms) - practiced)}, "
            f"extra {sorted(practiced - set(terms))}"
        )
    return dict(lessons=lessons, terms=terms, shellOnly=shell_only)


def publish_game(exercises, guide, shell_only, dest):
    data = json.dumps(curriculum(exercises, guide, shell_only)).replace("<", r"\u003c")
    template = (HERE / "index.html").read_text()
    tag = '<script id="typing-data" type="application/json">'
    (dest / "index.html").write_text(
        template.replace(tag + "null</script>", tag + data + "</script>", 1)
    )
    for name in ("typing.css", "typing.js", "typing-keyboard.js", "typing-progress.js"):
        shutil.copyfile(HERE / name, dest / name)
