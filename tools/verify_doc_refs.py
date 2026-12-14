#!/usr/bin/env python3
"""Verify every asset reference in the docs actually exists.

Checks:
  * `AtlasDB.get_frame("<atlas>", "<frame>")` in docs -> frame in data/atlas/
  * `[text](../_assets/path)` links -> file exists
  * `res://assets/atlas/<page>.png` -> file exists
  * `res://assets/audio/<file>` -> file exists
  * `res://assets/fonts/<file>` -> file exists
  * `data/sequences/<atlas>.json` -> file exists

Exit code 1 if anything is missing.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = [ROOT / "docs" / "development-guide.md", ROOT / "docs" / "asset-survey.md", ROOT / "tools" / "README.md"]
META_DIR = ROOT / "data" / "atlas"

GET_FRAME = re.compile(r'AtlasDB\.get_frame\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\)')
# Allow spaces in file names (e.g. "Sun Yun He Xuan Li Ti.ttf"); stop at quotes,
# backticks, parens, or line end.
RES_ASSET = re.compile(r'res://assets/(atlas|audio|fonts)/([^"`\n\)]+?\.\w+)')
RES_DATA = re.compile(r'res://data/(atlas|sequences)/([^"`\n\)]+?\.\w+)')
PLACEHOLDER = re.compile(r"[<>\[]")


def is_placeholder(value: str) -> bool:
    return bool(PLACEHOLDER.search(value))


def main() -> int:
    cache: dict[str, set[str]] = {}
    problems: list[str] = []
    checked = 0

    for doc in DOCS:
        if not doc.is_file():
            continue
        text = doc.read_text(encoding="utf-8")

        for atlas, frame in GET_FRAME.findall(text):
            if is_placeholder(atlas) or is_placeholder(frame):
                continue
            checked += 1
            if atlas not in cache:
                meta = META_DIR / f"{atlas}.json"
                if meta.is_file():
                    data = json.loads(meta.read_text(encoding="utf-8"))
                    cache[atlas] = {f["name"] for f in data["frames"]}
                else:
                    cache[atlas] = set()
            if not cache[atlas]:
                problems.append(f"{doc.name}: unknown atlas {atlas!r}")
            elif frame not in cache[atlas]:
                problems.append(f"{doc.name}: {atlas}/{frame} does not exist")

        for kind, rel in RES_ASSET.findall(text):
            rel = rel.strip()
            if is_placeholder(rel):
                continue
            checked += 1
            target = ROOT / "assets" / kind / rel
            if not target.is_file():
                problems.append(f"{doc.name}: missing res://assets/{kind}/{rel}")

        for kind, rel in RES_DATA.findall(text):
            rel = rel.strip()
            if is_placeholder(rel):
                continue
            checked += 1
            target = ROOT / "data" / kind / rel
            if not target.is_file():
                problems.append(f"{doc.name}: missing res://data/{kind}/{rel}")

        for link in re.findall(r"\]\(\.\./_assets/([^)]+)\)", text):
            checked += 1
            if not (ROOT / "_assets" / link).exists():
                problems.append(f"{doc.name}: broken link ../_assets/{link}")

        for img in re.findall(r"\]\((images/[^)]+)\)", text):
            checked += 1
            if not (doc.parent / img).is_file():
                problems.append(f"{doc.name}: missing image {img}")

    print(f"checked {checked} references")
    if problems:
        print(f"{len(problems)} problem(s):", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        return 1
    print("all references resolve")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
