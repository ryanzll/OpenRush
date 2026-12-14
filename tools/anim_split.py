#!/usr/bin/env python3
"""Group atlas frames into sprite sequences and render annotation strips.

KR atlas frame names look like ``gnoll_gnawer_0001``; consecutive frames belong
to one animation but the atlas gives no semantic labels (idle/walk/attack/...).
This tool:

  * groups frames by prefix (number suffix stripped);
  * sorts by numeric suffix;
  * collapses consecutive frames that share the same quad (the atlas stores
    duplicated frames as ``alias`` entries);
  * writes data/sequences/<atlas>.json with each group's ordered frames;
  * renders tools/_previews/strips/<atlas>/<group>.png contact strips with
    frame indices, so animation segments can be labelled by eye;
  * optionally writes an animated GIF per group (--gif) so you can watch the
    sequence and decide where idle/walk/attack/death start and end.

Examples:
  python tools/anim_split.py --atlas go_enemies_elven_woods
  python tools/anim_split.py --atlas go_towers --group archer_shooter --group mage_tower_shooter
  python tools/anim_split.py --atlas go_enemies_elven_woods --list
  python tools/anim_split.py --atlas go_enemies_elven_woods --gif --gif-fps 12
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
META_DIR = ROOT / "data" / "atlas"
SEQ_DIR = ROOT / "data" / "sequences"
STRIP_DIR = ROOT / "tools" / "_previews" / "strips"
ATLAS_DIR = ROOT / "assets" / "atlas"

NUM_SUFFIX = re.compile(r"^(?P<prefix>.+?)_(?P<num>\d{3,4})$")


def group_frames(frames: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    loose: list[dict[str, Any]] = []
    for f in frames:
        match = NUM_SUFFIX.match(f["name"])
        if match:
            groups.setdefault(match.group("prefix"), []).append(
                {**f, "_num": int(match.group("num"))}
            )
        else:
            loose.append(f)

    for key, items in groups.items():
        items.sort(key=lambda f: f["_num"])
        groups[key] = items
    if loose:
        groups["_singles"] = sorted(loose, key=lambda f: f["name"])
    return groups


def collapse_duplicates(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop consecutive frames with identical quads (atlas alias duplicates)."""
    out: list[dict[str, Any]] = []
    last_quad: tuple[int, int, int, int] | None = None
    for f in items:
        quad = (f["x"], f["y"], f["w"], f["h"])
        if quad == last_quad:
            continue
        out.append(f)
        last_quad = quad
    return out


def write_sequences(atlas: str, groups: dict[str, list[dict[str, Any]]]) -> Path:
    SEQ_DIR.mkdir(parents=True, exist_ok=True)
    # "_singles" contains non-animated one-off frames; list them but do not
    # pretend they form a sequence.
    data = {
        "atlas": atlas,
        "groups": {
            name: {
                "count": len(items),
                "frames": [f["name"] for f in items],
            }
            for name, items in groups.items()
            if name != "_singles"
        },
    }
    singles = groups.get("_singles", [])
    if singles:
        data["singles"] = [f["name"] for f in singles]
    out = SEQ_DIR / f"{atlas}.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def render_strips(atlas: str, groups: dict[str, list[dict[str, Any]]], cols: int, cell: int) -> int:
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise RuntimeError("Pillow required for strips: pip install pillow") from exc

    pages: dict[str, Image.Image] = {}
    for png in sorted(ATLAS_DIR.glob(f"{atlas}-*.png")):
        pages[png.name] = Image.open(png).convert("RGBA")
    if not pages:
        raise FileNotFoundError(f"no atlas page in {ATLAS_DIR} for {atlas}; run atlas_extract.py first")

    out_dir = STRIP_DIR / atlas
    out_dir.mkdir(parents=True, exist_ok=True)
    written = 0

    for name, items in sorted(groups.items()):
        if name == "_singles" or not items:
            continue
        label_h = 16
        rows = (len(items) + cols - 1) // cols
        sheet = Image.new("RGBA", (cols * cell, rows * (cell + label_h) + 20), (28, 30, 32, 255))
        draw = ImageDraw.Draw(sheet)
        draw.text((4, 3), f"{atlas} / {name} ({len(items)})", fill=(235, 235, 235, 255))

        for i, f in enumerate(items):
            page = pages.get(f["page"])
            if page is None:
                continue
            crop = page.crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))
            crop.thumbnail((cell - 6, cell - 6), Image.LANCZOS)
            cx = (i % cols) * cell
            cy = 20 + (i // cols) * (cell + label_h)
            sheet.paste(
                crop,
                (cx + (cell - crop.width) // 2, cy + (cell - crop.height) // 2),
                crop,
            )
            draw.rectangle((cx, cy, cx + cell - 1, cy + cell - 1), outline=(64, 66, 70, 255))
            draw.text((cx + 3, cy + cell + 1), f"{i} {f['name'][-4:]}", fill=(200, 200, 200, 255))

        safe = re.sub(r'[\\/:*?"<>|\[\]]', "_", name)
        sheet.save(out_dir / f"{safe}.png")
        written += 1

    return written


def render_gifs(atlas: str, groups: dict[str, list[dict[str, Any]]], fps: int) -> int:
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Pillow required for GIFs: pip install pillow") from exc

    pages: dict[str, Image.Image] = {}
    for png in sorted(ATLAS_DIR.glob(f"{atlas}-*.png")):
        pages[png.name] = Image.open(png).convert("RGBA")
    if not pages:
        raise FileNotFoundError(f"no atlas page in {ATLAS_DIR} for {atlas}; run atlas_extract.py first")

    out_dir = STRIP_DIR / atlas / "gif"
    out_dir.mkdir(parents=True, exist_ok=True)
    written = 0

    for name, items in sorted(groups.items()):
        if name == "_singles" or len(items) < 2:
            continue
        # Lay every frame on the same canvas so the animation does not jump.
        max_w = max(f["source_w"] for f in items)
        max_h = max(f["source_h"] for f in items)
        canvas_w, canvas_h = max(max_w, 64), max(max_h, 64)
        images: list[Image.Image] = []
        for f in items:
            page = pages.get(f["page"])
            if page is None:
                continue
            crop = page.crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))
            frame = Image.new("RGBA", (canvas_w, canvas_h), (30, 32, 34, 255))
            px = (canvas_w - f["source_w"]) // 2 + f["offset_x"]
            py = (canvas_h - f["source_h"]) // 2 + f["offset_y"]
            frame.paste(crop, (px, py), crop)
            images.append(frame.convert("P", palette=Image.ADAPTIVE))
        if len(images) < 2:
            continue
        safe = re.sub(r'[\\/:*?"<>|\[\]]', "_", name)
        images[0].save(
            out_dir / f"{safe}.gif",
            save_all=True,
            append_images=images[1:],
            duration=int(1000 / max(fps, 1)),
            loop=0,
        )
        written += 1

    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--atlas", required=True, help="atlas name, e.g. go_enemies_elven_woods")
    parser.add_argument("--group", action="append", default=[], help="only these group prefixes")
    parser.add_argument("--cols", type=int, default=10)
    parser.add_argument("--cell", type=int, default=128, help="cell size in strip images")
    parser.add_argument("--keep-duplicates", action="store_true")
    parser.add_argument("--list", action="store_true", help="list groups and counts, no files")
    parser.add_argument("--no-strips", action="store_true")
    parser.add_argument("--gif", action="store_true", help="also render animated GIFs per group")
    parser.add_argument("--gif-fps", type=int, default=12)
    args = parser.parse_args()

    meta_path = META_DIR / f"{args.atlas}.json"
    if not meta_path.is_file():
        raise FileNotFoundError(f"missing {meta_path}; run atlas_extract.py first")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    groups = group_frames(meta["frames"])
    if args.group:
        groups = {k: v for k, v in groups.items() if k in args.group or k == "_singles"}

    if args.list:
        for name, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            if name == "_singles":
                continue
            unique = len(collapse_duplicates(items))
            print(f"{unique:5d} unique / {len(items):5d} total  {name}")
        return 0


    if not args.keep_duplicates:
        groups = {k: (v if k == "_singles" else collapse_duplicates(v)) for k, v in groups.items()}

    seq_path = write_sequences(args.atlas, groups)
    animatable = sum(1 for k, v in groups.items() if k != "_singles" and len(v) > 1)
    print(f"{args.atlas}: {animatable} group(s) -> {seq_path.relative_to(ROOT)}")

    if not args.no_strips:
        written = render_strips(args.atlas, groups, args.cols, args.cell)
        print(f"  {written} strip(s) -> {(STRIP_DIR / args.atlas).relative_to(ROOT)}")
    if args.gif:
        gifs = render_gifs(args.atlas, groups, args.gif_fps)
        print(f"  {gifs} gif(s) -> {(STRIP_DIR / args.atlas / 'gif').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
