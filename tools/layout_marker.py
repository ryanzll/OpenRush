#!/usr/bin/env python3
"""Click-to-record level layout points on the stage background.

The original game data (path waypoints, build spots, spawn/exit) is not in the
asset pack. This tool shows the stage background in a window and records where
you click, so you can trace the road and mark tower spots, then paste the JSON
into data/stages/<stage>.json.

Usage:
  python tools/layout_marker.py --stage stage01
  python tools/layout_marker.py --stage stage01 --background go_stage01_bg

Controls:
  left click      add a point to the current path
  right click     undo last point
  B               switch to build-spot mode (click to add a build spot)
  P               switch back to path mode
  N               start a new path (main joins main_2 after main ends)
  S               save JSON to tools/_tmp/<stage>_layout.json
  Ctrl+S          same as S
  Q / Esc         quit

Coordinates are background pixel space (0..1980, 0..1080), matching
data/stages/stage01.json. The window is scaled to fit the screen; saved points
are converted back to background pixels.
"""

from __future__ import annotations

import argparse
import json
import sys
import tkinter as tk
from pathlib import Path
from typing import Any

from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parents[1]
META_DIR = ROOT / "data" / "atlas"
ATLAS_DIR = ROOT / "assets" / "atlas"
OUT_DIR = ROOT / "tools" / "_tmp"


class Marker:
    def __init__(self, stage: str, background_atlas: str) -> None:
        self.stage = stage
        self.background_atlas = background_atlas
        self.paths: dict[str, list[list[int]]] = {"main": []}
        self.path_index = 0
        self.build_spots: list[dict[str, Any]] = []
        self.mode = "path"

        self.image, self.scale = self._load_background()
        self.window_w = self.image.width
        self.window_h = self.image.height

        self.root = tk.Tk()
        self.root.title(f"layout marker - {stage} (scale {self.scale:.2f})")
        self.canvas = tk.Canvas(self.root, width=self.window_w, height=self.window_h)
        self.canvas.pack(fill="both", expand=True)
        self.tk_image = ImageTk.PhotoImage(self.image)
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_image)
        self.status = tk.Label(self.root, anchor="w", justify="left", font=("Consolas", 10))
        self.status.pack(fill="x")
        self._redraw()

        self.canvas.bind("<Button-1>", self._on_left)
        self.canvas.bind("<Button-3>", self._on_right)
        self.root.bind("<KeyPress>", self._on_key)

    def _load_background(self) -> tuple[Image.Image, float]:
        meta_path = META_DIR / f"{self.background_atlas}.json"
        if not meta_path.is_file():
            raise FileNotFoundError(f"missing {meta_path}; run atlas_extract.py first")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        frame = next((f for f in meta["frames"] if f["w"] > 1000), meta["frames"][0])
        page = ATLAS_DIR / frame["page"]
        if not page.is_file():
            raise FileNotFoundError(f"missing {page}; run atlas_extract.py --copy-pages first")
        src = Image.open(page).convert("RGB")
        crop = src.crop((frame["x"], frame["y"], frame["x"] + frame["w"], frame["y"] + frame["h"]))

        # Fit into a 1600x900 window at most.
        scale = min(1.0, 1600 / crop.width, 900 / crop.height)
        if scale < 1.0:
            crop = crop.resize((int(crop.width * scale), int(crop.height * scale)), Image.LANCZOS)
        else:
            scale = 1.0
        return crop, scale

    def _to_bg(self, x: int, y: int) -> list[int]:
        if self.scale <= 0:
            return [x, y]
        return [int(round(x / self.scale)), int(round(y / self.scale))]

    def _to_screen(self, x: float, y: float) -> tuple[float, float]:
        return x * self.scale, y * self.scale

    def _current_path_name(self) -> str:
        return "main" if self.path_index == 0 else f"main_{self.path_index + 1}"

    def _redraw(self) -> None:
        self.canvas.delete("overlay")
        for name, points in self.paths.items():
            if not points:
                continue
            flat: list[float] = []
            for p in points:
                sx, sy = self._to_screen(p[0], p[1])
                flat.extend([sx, sy])
            if len(flat) >= 4:
                self.canvas.create_line(*flat, fill="#ff3b30", width=3, tags="overlay")
            for i, p in enumerate(points):
                sx, sy = self._to_screen(p[0], p[1])
                r = 5 if i not in (0, len(points) - 1) else 8
                color = "#ffffff" if i not in (0, len(points) - 1) else "#ffe600"
                self.canvas.create_oval(sx - r, sy - r, sx + r, sy + r, outline=color, width=2, tags="overlay")
            sx, sy = self._to_screen(points[0][0], points[0][1])
            self.canvas.create_text(sx + 12, sy - 12, text=name, fill="#ff3b30", tags="overlay", anchor="w")

        for i, spot in enumerate(self.build_spots):
            sx, sy = self._to_screen(spot["pos"][0], spot["pos"][1])
            self.canvas.create_oval(sx - 26, sy - 26, sx + 26, sy + 26, outline="#00e676", width=2, tags="overlay")
            self.canvas.create_text(sx, sy - 34, text=spot["id"], fill="#00e676", tags="overlay")

        self.status.config(
            text=(
                f"mode={self.mode}  path={self._current_path_name()} "
                f"({len(self.paths.get(self._current_path_name(), []))} pts)  "
                f"paths={list(self.paths)}  spots={len(self.build_spots)}  "
                f"| L-click add  R-click undo  B build  P path  N new path  S save  Q quit"
            )
        )

    def _on_left(self, event: tk.Event) -> None:
        pos = self._to_bg(event.x, event.y)
        if self.mode == "path":
            self.paths.setdefault(self._current_path_name(), []).append(pos)
        else:
            idx = len(self.build_spots) + 1
            self.build_spots.append(
                {"id": f"bs{idx}", "pos": pos, "towers": ["archer", "barracks", "mage", "artillery"]}
            )
        self._redraw()

    def _on_right(self, event: tk.Event) -> None:
        if self.mode == "path":
            pts = self.paths.get(self._current_path_name(), [])
            if pts:
                pts.pop()
        elif self.build_spots:
            self.build_spots.pop()
        self._redraw()

    def _on_key(self, event: tk.Event) -> None:
        key = (event.keysym or "").lower()
        if key in ("q", "escape"):
            self.root.destroy()
        elif key == "b":
            self.mode = "build"
        elif key == "p":
            self.mode = "path"
        elif key == "n":
            self.path_index += 1
            self.paths.setdefault(self._current_path_name(), [])
        elif key == "s":
            self._save()

    def _save(self) -> None:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        paths = {}
        for name, points in self.paths.items():
            if not points:
                continue
            paths[name] = {
                "points": points,
                "spawn": True,
                "exit": True,
            }
        payload = {
            "id": self.stage,
            "paths": paths,
            "build_spots": self.build_spots,
        }
        out = OUT_DIR / f"{self.stage}_layout.json"
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"saved {out.relative_to(ROOT)}")
        self.status.config(text=f"saved -> {out.relative_to(ROOT)}   (press again to overwrite)")

    def run(self) -> None:
        self.root.mainloop()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", default="stage01")
    parser.add_argument("--background", default=None, help="background atlas name (default: go_<stage>_bg)")
    args = parser.parse_args()

    background = args.background or f"go_{args.stage}_bg"
    Marker(args.stage, background).run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
