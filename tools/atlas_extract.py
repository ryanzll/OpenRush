#!/usr/bin/env python3
"""Extract KR Origins atlas metadata and optionally slice/preview frames.

The atlas index files (``*.lua``) are LuaJIT 2.0 bytecode. This tool:

  1. runs LJD (tools/.ljd) to decompile the bytecode to a plain Lua table;
  2. parses that restricted table literal with tools/lua_table.py;
  3. normalizes frame records and can write data/atlas/<atlas>.json;
  4. optionally copies atlas pages for Godot and renders contact sheets.

Examples:
  python tools/atlas_extract.py --atlas screen_splash --copy-pages --preview
  python tools/atlas_extract.py --atlas go_stage01 go_enemies_elven_woods \
      go_towers gui_common --copy-pages --preview
  python tools/atlas_extract.py --all --copy-pages
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable

from lua_table import parse_lua_table

ROOT = Path(__file__).resolve().parents[1]
RAW_IMAGE_DIR = ROOT / "_assets" / "kr3-desktop" / "images" / "fullhd"
LJD_MAIN = ROOT / "tools" / ".ljd" / "main.py"
DEFAULT_JSON_DIR = ROOT / "data" / "atlas"
DEFAULT_ATLAS_OUT = ROOT / "assets" / "atlas"
DEFAULT_FRAMES_OUT = ROOT / "assets" / "frames"
DEFAULT_PREVIEW_OUT = ROOT / "tools" / "_previews"
TMP_DIR = ROOT / "tools" / "_tmp"


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()[:24]
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path}")
    w, h = struct.unpack(">II", data[16:24])
    return int(w), int(h)


def as_quad(value: Any) -> tuple[int, int, int, int] | None:
    """Accept {x,y,w,h}, {x,y,width,height}, or [x,y,w,h]."""
    if isinstance(value, dict):
        x = value.get("x", value.get("left"))
        y = value.get("y", value.get("top"))
        w = value.get("w", value.get("width"))
        h = value.get("h", value.get("height"))
        if None not in (x, y, w, h):
            return int(x), int(y), int(w), int(h)
    if isinstance(value, (list, tuple)) and len(value) >= 4:
        return tuple(int(v) for v in value[:4])  # type: ignore[return-value]
    return None


def as_size(value: Any) -> tuple[int, int] | None:
    if isinstance(value, dict):
        w = value.get("w", value.get("width"))
        h = value.get("h", value.get("height"))
        if w is not None and h is not None:
            return int(w), int(h)
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        return int(value[0]), int(value[1])
    return None


def walk_frame_tables(obj: Any, parent_key: str | None = None) -> Iterable[dict[str, Any]]:
    """Find frame dictionaries in several possible atlas JSON shapes.

    Known shapes:
      {frames: [ {...}, ... ]}
      {alias: {...}, ...}                 (flat map)
      [ {...}, {...} ]                    (array)
    A frame dictionary has an ``f_quad`` member.
    """
    if isinstance(obj, dict):
        if "f_quad" in obj:
            frame = dict(obj)
            if parent_key is not None:
                frame.setdefault("__key", parent_key)
            yield frame
            return
        for key, value in obj.items():
            if key in ("f_quad", "a_size", "size", "trim"):
                continue
            yield from walk_frame_tables(value, str(key))
    elif isinstance(obj, list):
        for value in obj:
            yield from walk_frame_tables(value, parent_key)


def normalize_frames(raw: Any, atlas: str, pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    frames: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    page_names = {p["name"] for p in pages}

    for item in walk_frame_tables(raw):
        quad = as_quad(item.get("f_quad"))
        if quad is None:
            continue
        x, y, w, h = quad
        primary = item.get("__key") or item.get("name")
        if not isinstance(primary, str) or not primary:
            primary = f"{atlas}_frame_{len(frames):04d}"
        page = item.get("a_name") or item.get("page") or item.get("texture")
        if not isinstance(page, str) or page not in page_names:
            # Prefer a page argument preserved by a wrapper; else first page.
            page = pages[0]["name"] if len(pages) == 1 else page
        if page not in page_names:
            print(f"WARN {atlas}: frame {name} has unknown page {page!r}; skipped", file=sys.stderr)
            continue

        src_size = as_size(item.get("size")) or (w, h)
        source_w, source_h = src_size
        trim = item.get("trim")
        offset_x = offset_y = 0
        if isinstance(trim, dict):
            offset_x = int(trim.get("x", trim.get("offset_x", 0)))
            offset_y = int(trim.get("y", trim.get("offset_y", 0)))
        elif isinstance(trim, (list, tuple)) and len(trim) >= 2:
            offset_x, offset_y = int(trim[0]), int(trim[1])

        # LJD emits: alias = { "frame_0002", ... } on the primary frame.
        # Those names share the same quad/trim, so materialize them as frames.
        names = [primary]
        alias = item.get("alias")
        if isinstance(alias, str):
            names.append(alias)
        elif isinstance(alias, list):
            names.extend(a for a in alias if isinstance(a, str))

        for out_name in names:
            key = (out_name, page, x, y, w, h)
            if key in seen:
                continue
            seen.add(key)
            frames.append(
                {
                    "name": out_name,
                    "page": page,
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                    "source_w": source_w,
                    "source_h": source_h,
                    "offset_x": offset_x,
                    "offset_y": offset_y,
                    "trimmed": source_w != w or source_h != h,
                }
            )

    return frames


def load_atlas_table(lua_path: Path) -> Any:
    """Decompile LuaJIT 2.0 bytecode with LJD, then parse its table literal."""
    if not LJD_MAIN.is_file():
        raise RuntimeError(
            "LJD is required to read LuaJIT 2.0 atlas indexes.\n"
            "Install it with:\n"
            "  git clone https://gitlab.com/znixian/luajit-decompiler.git tools/.ljd"
        )
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    decompiled = TMP_DIR / f"{lua_path.stem}.decompiled.lua"
    if not decompiled.is_file():
        proc = subprocess.run(
            [sys.executable, str(LJD_MAIN), "-f", str(lua_path), "-o", str(decompiled)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not decompiled.is_file():
            raise RuntimeError(
                f"LJD failed for {lua_path.name}:\n"
                f"{(proc.stderr or proc.stdout or '').strip()}"
            )
    return parse_lua_table(decompiled.read_text(encoding="utf-8"))


def page_info(atlas: str) -> list[dict[str, Any]]:
    pages = []
    for png in sorted(RAW_IMAGE_DIR.glob(f"{atlas}-*.png")):
        w, h = png_size(png)
        pages.append({"name": png.name, "source": str(png), "width": w, "height": h})
    return pages


def write_metadata(atlas: str, json_dir: Path, copy_pages: bool, atlas_out: Path) -> dict[str, Any]:
    lua_path = RAW_IMAGE_DIR / f"{atlas}.lua"
    if not lua_path.is_file():
        raise FileNotFoundError(f"atlas Lua not found: {lua_path}")
    pages = page_info(atlas)
    if not pages:
        raise FileNotFoundError(f"no PNG pages for atlas {atlas}")

    json_dir.mkdir(parents=True, exist_ok=True)
    raw = load_atlas_table(lua_path)
    frames = normalize_frames(raw, atlas, pages)
    if not frames:
        raise RuntimeError(f"{atlas}: no frames found in metadata")

    if copy_pages:
        atlas_out.mkdir(parents=True, exist_ok=True)
        for p in pages:
            src = Path(p["source"])
            dst = atlas_out / src.name
            if not dst.exists() or dst.stat().st_size != src.stat().st_size:
                shutil.copy2(src, dst)

    meta = {
        "atlas": atlas,
        "source_lua": str(lua_path.relative_to(ROOT)),
        "pages": [
            {
                "name": p["name"],
                "width": p["width"],
                "height": p["height"],
                "res_path": f"res://assets/atlas/{p['name']}",
            }
            for p in pages
        ],
        "frames": frames,
    }

    # Light validation against page bounds.
    page_by_name = {p["name"]: p for p in pages}
    bad = 0
    for f in frames:
        p = page_by_name[f["page"]]
        if f["x"] < 0 or f["y"] < 0 or f["x"] + f["w"] > p["width"] or f["y"] + f["h"] > p["height"]:
            bad += 1
    if bad:
        print(f"WARN {atlas}: {bad} frame(s) outside page bounds", file=sys.stderr)

    out_json = json_dir / f"{atlas}.json"
    out_json.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{atlas}: {len(frames)} frames, {len(pages)} page(s) -> {out_json.relative_to(ROOT)}")
    return meta


def safe_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|\[\]]', "_", name)


def slice_frames(meta: dict[str, Any], frames_out: Path) -> None:
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Pillow is required for --slice. Install with: pip install pillow") from exc

    atlas_dir = frames_out / meta["atlas"]
    atlas_dir.mkdir(parents=True, exist_ok=True)
    page_images: dict[str, Image.Image] = {}
    page_paths = {p["name"]: ROOT / "assets" / "atlas" / p["name"] for p in meta["pages"]}
    for name, path in page_paths.items():
        if not path.is_file():
            raise FileNotFoundError(f"page not copied: {path}; run with --copy-pages")
        page_images[name] = Image.open(path).convert("RGBA")

    for f in meta["frames"]:
        src = page_images[f["page"]].crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))
        if f.get("trimmed"):
            canvas = Image.new("RGBA", (f["source_w"], f["source_h"]), (0, 0, 0, 0))
            canvas.paste(src, (f.get("offset_x", 0), f.get("offset_y", 0)))
            src = canvas
        src.save(atlas_dir / f"{safe_filename(f['name'])}.png")
    print(f"  sliced {len(meta['frames'])} frames -> {atlas_dir.relative_to(ROOT)}")


def make_preview(meta: dict[str, Any], preview_out: Path, max_frames: int) -> None:
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise RuntimeError("Pillow is required for --preview. Install with: pip install pillow") from exc

    frames = meta["frames"]
    if max_frames and len(frames) > max_frames:
        step = len(frames) / max_frames
        frames = [frames[int(i * step)] for i in range(max_frames)]

    page_images = {}
    for p in meta["pages"]:
        path = ROOT / "assets" / "atlas" / p["name"]
        if not path.is_file():
            raise FileNotFoundError(f"page not copied: {path}; run with --copy-pages")
        page_images[p["name"]] = Image.open(path).convert("RGBA")

    cell = 150
    label_h = 18
    cols = 8
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell, rows * (cell + label_h) + 24), (32, 34, 36, 255))
    draw = ImageDraw.Draw(sheet)
    draw.text((6, 4), f"{meta['atlas']}  ({len(frames)} shown)", fill=(240, 240, 240, 255))

    for i, f in enumerate(frames):
        crop = page_images[f["page"]].crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))
        crop.thumbnail((cell - 8, cell - 8), Image.LANCZOS)
        cx = (i % cols) * cell
        cy = 24 + (i // cols) * (cell + label_h)
        x = cx + (cell - crop.width) // 2
        y = cy + (cell - crop.height) // 2
        sheet.paste(crop, (x, y), crop)
        draw.rectangle((cx, cy, cx + cell - 1, cy + cell - 1), outline=(70, 72, 75, 255))
        label = f["name"]
        if len(label) > 23:
            label = label[:20] + "..."
        draw.text((cx + 3, cy + cell + 2), label, fill=(200, 200, 200, 255))

    preview_out.mkdir(parents=True, exist_ok=True)
    out = preview_out / f"{meta['atlas']}-sheet.png"
    sheet.save(out)
    print(f"  preview -> {out.relative_to(ROOT)}")


def discover_atlases() -> list[str]:
    return sorted(p.stem for p in RAW_IMAGE_DIR.glob("*.lua"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--atlas", nargs="+", help="atlas name(s), e.g. go_towers")
    parser.add_argument("--all", action="store_true", help="process every atlas")
    parser.add_argument("--json-dir", type=Path, default=DEFAULT_JSON_DIR)
    parser.add_argument("--atlas-out", type=Path, default=DEFAULT_ATLAS_OUT)
    parser.add_argument("--frames-out", type=Path, default=DEFAULT_FRAMES_OUT)
    parser.add_argument("--preview-out", type=Path, default=DEFAULT_PREVIEW_OUT)
    parser.add_argument(
        "--copy-pages", dest="copy_pages", action="store_true", default=True,
        help="copy atlas pages into assets/atlas (default)",
    )
    parser.add_argument(
        "--no-copy-pages", dest="copy_pages", action="store_false",
        help="do not copy atlas pages",
    )
    parser.add_argument("--slice", action="store_true", help="write individual frame PNGs")
    parser.add_argument("--preview", action="store_true", help="write contact sheet PNGs")
    parser.add_argument("--preview-max", type=int, default=300, help="max frames per contact sheet")
    args = parser.parse_args()

    if not args.atlas and not args.all:
        parser.error("pass --atlas NAME... or --all")

    atlases = discover_atlases() if args.all else args.atlas
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    for atlas in atlases:
        meta = write_metadata(atlas, args.json_dir, args.copy_pages, args.atlas_out)
        if args.slice:
            slice_frames(meta, args.frames_out)
        if args.preview:
            make_preview(meta, args.preview_out, args.preview_max)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
