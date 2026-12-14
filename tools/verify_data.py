#!/usr/bin/env python3
"""Validate data/ against the extracted atlas/sequence/string data.

Checks:
  * every enemy/tower name_key exists in data/strings/zh-Hans.json
  * every sprite group referenced by enemies/towers exists in data/sequences
  * every wave enemy id has a data/enemies/<id>.json
  * every stage tower id has a data/towers/<id>.json
  * tower ids use the game's real ids (rock_thrower, not artillery)
  * campaign thumb_frames exist in screen_map
  * stage/level title_keys resolve

Exit code 1 if anything is wrong.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

REAL_TOWER_IDS = {"archer", "barracks", "mage", "rock_thrower"}


def load(path: Path) -> dict:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def frames_of(atlas: str) -> set[str]:
    meta = load(DATA / "atlas" / f"{atlas}.json")
    return {f["name"] for f in meta.get("frames", [])}


def groups_of(atlas: str) -> set[str]:
    seq = load(DATA / "sequences" / f"{atlas}.json")
    return set(seq.get("groups", {}).keys())


def main() -> int:
    problems: list[str] = []
    zh = load(DATA / "strings" / "zh-Hans.json")

    enemies = {p.stem: load(p) for p in sorted((DATA / "enemies").glob("*.json"))}
    towers = {p.stem: load(p) for p in sorted((DATA / "towers").glob("*.json"))}

    # --- tower ids ---
    for tid in towers:
        if tid not in REAL_TOWER_IDS:
            problems.append(f"data/towers/{tid}.json: id {tid!r} is not a real game tower id "
                            f"(expected one of {sorted(REAL_TOWER_IDS)})")

    # --- name keys ---
    # Enemies have one display name. Towers have one name per level, so their
    # name_key lives on each level entry, not on the tower root.
    for eid, doc in enemies.items():
        key = doc.get("name_key")
        if not key:
            problems.append(f"data/enemies/{eid}.json: missing name_key")
        elif key not in zh:
            problems.append(f"data/enemies/{eid}.json: name_key {key!r} not in data/strings/zh-Hans.json")

    for tid, doc in towers.items():
        levels = doc.get("levels", [])
        if not levels:
            problems.append(f"data/towers/{tid}.json: no levels")
        if "name_key" in doc:
            problems.append(f"data/towers/{tid}.json: tower names are per level; remove root name_key")
        for lv in levels:
            lk = lv.get("name_key")
            if not lk:
                problems.append(f"data/towers/{tid}.json level {lv.get('level')}: missing name_key")
            elif lk not in zh:
                problems.append(f"data/towers/{tid}.json: level name_key {lk!r} missing from strings")

    # --- sprite groups ---
    for eid, doc in enemies.items():
        atlas = doc.get("atlas")
        group = doc.get("seq_group")
        if not atlas or not group:
            problems.append(f"data/enemies/{eid}.json: missing atlas/seq_group")
            continue
        seq_path = DATA / "sequences" / f"{atlas}.json"
        if not seq_path.is_file():
            problems.append(f"data/enemies/{eid}.json: no sequences for atlas {atlas!r}")
            continue
        if group not in groups_of(atlas):
            problems.append(f"data/enemies/{eid}.json: group {group!r} not in data/sequences/{atlas}.json")

    for tid, doc in towers.items():
        atlas = doc.get("atlas")
        if not atlas:
            problems.append(f"data/towers/{tid}.json: missing atlas")
            continue
        groups = groups_of(atlas)
        for field in ("base_group",):
            g = doc.get(field)
            if g and g not in groups:
                problems.append(f"data/towers/{tid}.json: {field} {g!r} not in data/sequences/{atlas}.json")
        for lv in doc.get("levels", []):
            for field in ("body_group", "shooter_group", "soldier_group"):
                g = lv.get(field)
                if g and g not in groups:
                    problems.append(
                        f"data/towers/{tid}.json level {lv.get('level')}: {field} {g!r} not in sequences"
                    )

    # --- waves reference real enemies ---
    waves_doc = load(DATA / "waves" / "stage01.json")
    for wave in waves_doc.get("waves", []):
        for g in wave.get("groups", []):
            eid = g.get("enemy")
            if eid not in enemies:
                problems.append(f"data/waves/stage01.json wave {wave.get('number')}: "
                                f"enemy {eid!r} has no data/enemies/{eid}.json")

    # --- stage references real towers + title keys ---
    stage = load(DATA / "stages" / "stage01.json")
    for spot in stage.get("build_spots", []):
        for tid in spot.get("towers", []):
            if tid not in towers:
                problems.append(f"data/stages/stage01.json {spot.get('id')}: tower {tid!r} has no data file")
    title_key = stage.get("title_key")
    if title_key and title_key not in zh:
        problems.append(f"data/stages/stage01.json: title_key {title_key!r} missing from strings")

    # --- campaign thumb frames + title keys ---
    campaign = load(DATA / "map" / "campaign.json")
    map_frames = frames_of("screen_map")
    for st in campaign.get("stages", []):
        tf = st.get("thumb_frame")
        if tf and tf not in map_frames:
            problems.append(f"data/map/campaign.json {st.get('id')}: thumb_frame {tf!r} not in screen_map")
        tk = st.get("title_key")
        if tk and tk not in zh:
            problems.append(f"data/map/campaign.json {st.get('id')}: title_key {tk!r} missing from strings")

    print(f"enemies={len(enemies)} towers={len(towers)} "
          f"strings={len(zh)} waves={len(waves_doc.get('waves', []))}")
    if problems:
        print(f"{len(problems)} problem(s):", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        return 1
    print("data is consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
