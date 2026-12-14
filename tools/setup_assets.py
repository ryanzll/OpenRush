#!/usr/bin/env python3
"""Copy the game assets the project needs from _assets/ into assets/.

The original art, audio and fonts are copyrighted and are not part of this
repository. Everyone who wants to run the project must own the game and unpack
it into _assets/ first (see README.md).

This command only copies files, so it needs nothing beyond Python itself:
  python tools/setup_assets.py            # copy what is missing, then check
  python tools/setup_assets.py --check    # only check, copy nothing

It copies:
  atlas pages  -> assets/atlas/   (the page names come from data/atlas/*.json)
  audio/fonts  -> assets/audio/, assets/fonts/  (the file lists live in copy_media.py)

Frame coordinates, animation groups and strings are already committed under
data/. Regenerating them from the original .lua files needs extra tools;
see "一次性环境准备" in tools/README.md.
"""

from __future__ import annotations

import argparse
import json
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_ATLAS_DIR = ROOT / "_assets" / "kr3-desktop" / "images" / "fullhd"
ATLAS_META_DIR = ROOT / "data" / "atlas"
OUT_ATLAS_DIR = ROOT / "assets" / "atlas"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_media  # noqa: E402  (same folder; keeps the audio/font lists in one place)


def png_size(path: Path) -> tuple[int, int]:
    """Read width/height from the PNG header without an image library."""
    with path.open("rb") as f:
        header = f.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"not a PNG file: {path}")
    return struct.unpack(">II", header[16:24])


def copy_if_changed(src: Path, dst: Path) -> bool:
    """Copy src to dst when dst is missing or differs in size. Returns True if copied."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_file() and dst.stat().st_size == src.stat().st_size:
        return False
    shutil.copy2(src, dst)
    return True


def run(check_only: bool) -> int:
    missing: list[str] = []
    copied = 0

    # ---- atlas pages ----
    metas = sorted(ATLAS_META_DIR.glob("*.json"))
    if not metas:
        print(f"ERROR: no atlas metadata in {ATLAS_META_DIR.relative_to(ROOT)}", file=sys.stderr)
        return 1
    expected_pages: dict[str, Path] = {}
    for meta in metas:
        data = json.loads(meta.read_text(encoding="utf-8"))
        for page in data["pages"]:
            expected_pages[page["name"]] = RAW_ATLAS_DIR / page["name"]

    for name, src in sorted(expected_pages.items()):
        dst = OUT_ATLAS_DIR / name
        if not src.is_file():
            missing.append(str(src.relative_to(ROOT)))
            continue
        if not dst.is_file() and not check_only:
            copy_if_changed(src, dst)
            copied += 1
        elif dst.is_file() and png_size(dst) != png_size(src):
            # The page exists but has another size: the unpacked game is probably
            # a different version than the one data/atlas was generated from.
            print(f"WARN {name}: size differs from _assets "
                  f"({png_size(dst)} vs {png_size(src)}); the game version may not match", file=sys.stderr)

    # ---- audio and fonts ----
    for names, src_dir, dst_dir in (
        (copy_media.MUSIC + copy_media.AMBIENCE + copy_media.UI + copy_media.COMBAT,
         copy_media.RAW_AUDIO, copy_media.OUT_AUDIO),
        (copy_media.FONTS, copy_media.RAW_FONTS, copy_media.OUT_FONTS),
    ):
        for name in names:
            src = src_dir / name
            if not src.is_file():
                missing.append(str(src.relative_to(ROOT)))
                continue
            if not check_only and copy_if_changed(src, dst_dir / name):
                copied += 1

    # ---- report ----
    action = "checked" if check_only else "copied"
    print(f"atlas pages: {len(expected_pages)} expected, {action}")
    print(f"audio: {len(copy_media.MUSIC + copy_media.AMBIENCE + copy_media.UI + copy_media.COMBAT)} expected, "
          f"{action}")
    print(f"fonts: {len(copy_media.FONTS)} expected, {action}")
    if copied:
        print(f"copied {copied} file(s) into assets/")

    if missing:
        print("\nMISSING in _assets/ (unpack the game first, see README.md):", file=sys.stderr)
        for rel in missing:
            print(f"  {rel}", file=sys.stderr)
        return 1
    print("all assets present")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="only report what is missing, copy nothing")
    args = parser.parse_args()
    if not (ROOT / "_assets").is_dir():
        print("ERROR: _assets/ not found. Unpack the game into _assets/ first (see README.md).",
              file=sys.stderr)
        return 1
    return run(args.check)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 - report one clear line instead of a traceback
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
