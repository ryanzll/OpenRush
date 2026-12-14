#!/usr/bin/env python3
"""Build data/strings/*.json from the game's decompiled string tables.

Reads the LJD-decompiled zh-Hans.lua / en.lua in tools/_tmp/ and writes only the
keys this project uses (menus, chapter 1, towers, first-stage enemies), so we
never hand-copy names into JSON and get them wrong.

Usage:
  python tools/ljd_decompile.py          # first: decompile strings to tools/_tmp
  python tools/build_strings.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / "tools" / "_tmp"
OUT = ROOT / "data" / "strings"

# Keys needed for M1–M9 (start screen -> stage 01 victory).
KEYS = [
    # menus
    "MENU_START", "MENU_OPTIONS", "MENU_CREDITS", "MENU_QUIT",
    "MENU_NEW_GAME", "MENU_SLOT", "MENU_BACK",
    # chapter 1 stage titles (map + level select)
    "LEVEL_1_TITLE", "LEVEL_2_TITLE", "LEVEL_3_TITLE",
    "LEVEL_4_TITLE", "LEVEL_5_TITLE", "LEVEL_6_TITLE",
    "LEVEL_1_HEROIC", "LEVEL_1_IRON", "LEVEL_1_IRON_UNLOCK",
    # towers (real names, 3 levels each)
    "TOWER_ARCHER_1_NAME", "TOWER_ARCHER_2_NAME", "TOWER_ARCHER_3_NAME",
    "TOWER_BARRACK_1_NAME", "TOWER_BARRACK_2_NAME", "TOWER_BARRACK_3_NAME",
    "TOWER_MAGE_1_NAME", "TOWER_MAGE_2_NAME", "TOWER_MAGE_3_NAME",
    "TOWER_ROCK_THROWER_1_NAME", "TOWER_ROCK_THROWER_2_NAME", "TOWER_ROCK_THROWER_3_NAME",
    # first-stage enemies
    "ENEMY_GNOLL_GNAWER_NAME", "ENEMY_GNOLL_BLIGHTER_NAME",
    "ENEMY_GNOLL_BURNER_NAME", "ENEMY_GNOLL_REAVER_NAME",
    "ENEMY_HYENA_NAME", "ENEMY_PERYTHON_NAME", "ENEMY_GNOLL_CATAPULT_NAME",
    "ENEMY_ETTIN_NAME", "ENEMY_TWILIGHT_ELF_HARASSER_NAME",
    # difficulty
    "DIFFICULTY_SELECTION_EASY_DESCRIPTION",
    "DIFFICULTY_SELECTION_NORMAL_DESCRIPTION",
    "DIFFICULTY_SELECTION_HARD_DESCRIPTION",
]

# Difficulty labels only exist as images in the atlas, so supply them here.
DIFFICULTY_LABELS = {
    "zh-Hans": {"DIFFICULTY_EASY": "休闲", "DIFFICULTY_NORMAL": "普通", "DIFFICULTY_HARD": "老兵"},
    "en": {"DIFFICULTY_EASY": "CASUAL", "DIFFICULTY_NORMAL": "NORMAL", "DIFFICULTY_HARD": "VETERAN"},
}


def parse_table(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in re.finditer(r'^\s*([A-Za-z0-9_]+)\s*=\s*"((?:[^"\\]|\\.)*)"', text, re.M):
        key, value = m.group(1), m.group(2)
        value = value.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")
        out[key] = value
    return out


def build(lang: str, source: Path) -> int:
    if not source.is_file():
        print(f"ERROR: missing {source}. Run:", file=sys.stderr)
        print("  py -3 tools/.ljd/main.py -f _assets/kr3-desktop/strings/"
              f"{'zh-Hans' if lang == 'zh-Hans' else 'en'}.lua -o tools/_tmp/{'zh' if lang == 'zh-Hans' else 'en'}.lua",
              file=sys.stderr)
        return 1

    table = parse_table(source.read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    missing = []
    for key in KEYS:
        if key in table:
            out[key] = table[key]
        elif not key.startswith(("MENU_", "DIFFICULTY_SELECTION")):
            missing.append(key)

    out.update(DIFFICULTY_LABELS[lang])

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{lang}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    print(f"{lang}: {len(out)} keys -> {path.relative_to(ROOT)}")
    if missing:
        print(f"  not found in game data (fill in manually): {', '.join(missing)}", file=sys.stderr)
    return 0


def main() -> int:
    rc = build("zh-Hans", TMP / "zh.lua")
    rc |= build("en", TMP / "en.lua")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
