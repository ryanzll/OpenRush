#!/usr/bin/env python3
"""Browse an atlas metadata JSON and preview every frame.

Pick a ``data/atlas/*.json`` file (or pass it on the command line) and inspect
each frame: the trimmed rectangle inside the atlas page PNG, the same frame
pasted back onto its original ``source_w × source_h`` canvas (what
``AtlasDB.get_frame()`` returns at runtime), and where the frame sits on the
full atlas page.

Page image paths are resolved relative to the project root by default:
``res://assets/atlas/<page>`` from the JSON's ``pages`` table, falling back to
``assets/atlas/<page>``. Use ``--image-dir`` to point at another directory
(relative to the project root unless absolute).

Usage:
  tools/.venv/Scripts/python tools/atlas_viewer.py
  tools/.venv/Scripts/python tools/atlas_viewer.py data/atlas/screen_splash.json
  tools/.venv/Scripts/python tools/atlas_viewer.py data/atlas/go_towers.json --image-dir assets/atlas

Controls:
  - 打开 JSON 选择配置文件
  - 搜索框按名字过滤帧
  - 列表按帧名自然排序；多个名字指向同一图集矩形（别名）时会标出"同矩形"
  - 列表 ↑/↓ 或点击切换帧；Ctrl/Shift 多选，Ctrl+A 全选当前过滤结果
  - “导出所选 PNG...” 把选中的帧导出到指定目录（默认补回透明边还原成原画布）
  - “导出为 Sprite Sheet...” 把选中的等尺寸帧拼成一张 PNG 网格；可设行列、间距、
    排列顺序（先行后列 / 先列后行），尺寸不一致时报错不导出
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any

from PIL import Image, ImageDraw, ImageTk

ROOT = Path(__file__).resolve().parents[1]
META_DIR = ROOT / "data" / "atlas"
ATLAS_DIR = ROOT / "assets" / "atlas"

PREVIEW_W, PREVIEW_H = 420, 370
PAGE_W, PAGE_H = 860, 300
CHECKER = 12
MAX_ZOOM = 6.0
MAX_SHEET_SIDE = 16384


def load_atlas(json_path: Path) -> tuple[str, dict[str, str], list[dict[str, Any]]]:
    """Parse an atlas JSON into (atlas_name, page_name -> res_path, frames)."""
    data = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("JSON 根节点不是对象")
    raw_frames = data.get("frames")
    if not isinstance(raw_frames, list):
        raise ValueError("JSON 缺少 frames 数组")
    if not raw_frames:
        raise ValueError("frames 为空")

    pages: dict[str, str] = {}
    for p in data.get("pages", []) or []:
        if isinstance(p, dict) and "name" in p:
            pages[str(p["name"])] = str(p.get("res_path") or p.get("path") or "")
    single_page = next(iter(pages)) if len(pages) == 1 else ""

    frames: list[dict[str, Any]] = []
    for i, f in enumerate(raw_frames):
        if not isinstance(f, dict):
            continue
        try:
            x = int(f["x"])
            y = int(f["y"])
            w = int(f["w"])
            h = int(f["h"])
        except (KeyError, TypeError, ValueError):
            continue
        page = str(f.get("page") or f.get("a_name") or single_page)
        frames.append(
            {
                "name": str(f.get("name") or f"{data.get('atlas', json_path.stem)}_frame_{i:04d}"),
                "page": page,
                "x": x,
                "y": y,
                "w": w,
                "h": h,
                "source_w": int(f.get("source_w", w)),
                "source_h": int(f.get("source_h", h)),
                "offset_x": int(f.get("offset_x", 0)),
                "offset_y": int(f.get("offset_y", 0)),
                "trimmed": bool(f.get("trimmed", False)),
            }
        )
    if not frames:
        raise ValueError("frames 里没有有效帧")
    atlas_name = str(data.get("atlas") or json_path.stem)
    annotate_aliases(frames)
    return atlas_name, pages, frames


def name_sort_key(name: str) -> tuple:
    """Sort frame names so numbered siblings are in numeric order (0177 after 0176)."""
    parts = re.split(r"(\d+)", name)
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in parts)


def annotate_aliases(frames: list[dict[str, Any]]) -> None:
    """Mark frames that share a packed rectangle (aliases of the same sprite)."""
    groups: dict[tuple, list[dict[str, Any]]] = {}
    for f in frames:
        key = (f["page"], f["x"], f["y"], f["w"], f["h"])
        groups.setdefault(key, []).append(f)
    for group in groups.values():
        if len(group) < 2:
            continue
        canonical = min(group, key=lambda f: name_sort_key(f["name"]))
        for f in group:
            f["same_rect"] = [g["name"] for g in group]
            if f is not canonical:
                f["alias_of"] = canonical["name"]


def resolve_page_image(
    page_name: str,
    page_res: dict[str, str],
    json_path: Path,
    image_dir: str | Path | None = None,
) -> tuple[Path | None, list[str]]:
    """Find the atlas page PNG. Relative paths resolve against the project root."""
    candidates: list[Path] = []
    if image_dir:
        base = Path(image_dir)
        if not base.is_absolute():
            base = ROOT / base
        candidates.append(base / page_name)

    res_path = page_res.get(page_name, "")
    if res_path:
        if res_path.startswith("res://"):
            candidates.append(ROOT / res_path[len("res://") :])
        else:
            p = Path(res_path)
            if p.is_absolute():
                candidates.append(p)
            else:
                candidates.append(json_path.parent / p)
                candidates.append(ROOT / p)

    candidates.append(ATLAS_DIR / page_name)
    candidates.append(json_path.parent / page_name)
    candidates.append(ROOT / page_name)

    tried: list[str] = []
    for c in candidates:
        tried.append(short_path(c))
        if c.is_file():
            return c.resolve(), tried
    return None, tried


def short_path(p: Path) -> str:
    """Project-relative posix path when possible (stable for display)."""
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        return str(p)


def make_checker(w: int, h: int) -> Image.Image:
    light = (78, 78, 78)
    dark = (58, 58, 58)
    img = Image.new("RGB", (w, h), dark)
    draw = ImageDraw.Draw(img)
    for yy in range(0, h, CHECKER):
        for xx in range(0, w, CHECKER):
            if ((xx // CHECKER) + (yy // CHECKER)) % 2 == 0:
                draw.rectangle(
                    [xx, yy, min(xx + CHECKER - 1, w - 1), min(yy + CHECKER - 1, h - 1)],
                    fill=light,
                )
    return img


def render_on_checker(
    img: Image.Image, scale: float, checker_cache: dict[tuple[int, int], Image.Image]
) -> Image.Image:
    w = max(1, int(round(img.width * scale)))
    h = max(1, int(round(img.height * scale)))
    resample = Image.Resampling.NEAREST if scale >= 1.0 else Image.Resampling.LANCZOS
    scaled = img.resize((w, h), resample).convert("RGBA")
    bg = checker_cache.get((w, h))
    if bg is None:
        bg = make_checker(w, h)
        checker_cache[(w, h)] = bg
    out = bg.copy()
    out.paste(scaled, (0, 0), scaled)
    return out


def restore_canvas(crop: Image.Image, frame: dict[str, Any]) -> Image.Image:
    """Paste the trimmed crop back at (offset_x, offset_y) on the source canvas."""
    canvas = Image.new("RGBA", (max(1, frame["source_w"]), max(1, frame["source_h"])), (0, 0, 0, 0))
    canvas.paste(crop, (frame["offset_x"], frame["offset_y"]))
    return canvas


# ------------------------------------------------------------ sprite sheet


def sheet_size(rows: int, cols: int, cell_w: int, cell_h: int, gap: int = 0) -> tuple[int, int]:
    return (
        cols * cell_w + max(cols - 1, 0) * gap,
        rows * cell_h + max(rows - 1, 0) * gap,
    )


def suggest_grid(count: int, cell_w: int, cell_h: int, gap: int = 0) -> tuple[int, int]:
    """Pick (rows, cols) whose output is closest to square, fewest empty cells."""
    best: tuple[tuple[int, int, int], int, int] | None = None
    for cols in range(1, count + 1):
        rows = (count + cols - 1) // cols
        w, h = sheet_size(rows, cols, cell_w, cell_h, gap)
        key = (abs(w - h), rows * cols - count, -cols)
        if best is None or key < best[0]:
            best = (key, rows, cols)
    assert best is not None
    return best[1], best[2]


def resolve_grid(
    count: int,
    rows: int | None,
    cols: int | None,
    cell_w: int,
    cell_h: int,
    gap: int = 0,
) -> tuple[int, int]:
    """Fill in a missing row/col count and validate the resulting grid."""
    if count < 1:
        raise ValueError("没有可导出的帧")
    if rows is None and cols is None:
        rows, cols = suggest_grid(count, cell_w, cell_h, gap)
    elif rows is None:
        assert cols is not None
        rows = (count + cols - 1) // cols
    elif cols is None:
        cols = (count + rows - 1) // rows
    if rows < 1 or cols < 1:
        raise ValueError("行数和列数必须 ≥ 1")
    if rows * cols < count:
        raise ValueError(
            f"行 × 列 = {rows} × {cols} = {rows * cols}，小于帧数 {count}；请增大行列或留空自动计算"
        )
    out_w, out_h = sheet_size(rows, cols, cell_w, cell_h, gap)
    if out_w > MAX_SHEET_SIDE or out_h > MAX_SHEET_SIDE:
        raise ValueError(
            f"输出尺寸 {out_w}×{out_h} 超过上限 {MAX_SHEET_SIDE}，请减少行列或格子间距"
        )
    return rows, cols


def sheet_positions(count: int, rows: int, cols: int, order: str = "row") -> list[tuple[int, int]]:
    """Return (row, col) for each frame index. order='row' fills rows first."""
    out: list[tuple[int, int]] = []
    for i in range(count):
        if order == "col":
            out.append((i % rows, i // rows))
        else:
            out.append((i // cols, i % cols))
    return out


def compose_sheet(
    images: list[Image.Image],
    rows: int,
    cols: int,
    gap: int = 0,
    order: str = "row",
) -> Image.Image:
    if not images:
        raise ValueError("没有可导出的帧")
    if rows < 1 or cols < 1 or rows * cols < len(images):
        raise ValueError("行列数不足以容纳所有帧")
    sizes = {im.size for im in images}
    if len(sizes) != 1:
        raise ValueError("每帧尺寸不一致，无法拼成 Sprite Sheet")
    cell_w, cell_h = images[0].size
    out_w, out_h = sheet_size(rows, cols, cell_w, cell_h, gap)
    sheet = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    for im, (r, c) in zip(images, sheet_positions(len(images), rows, cols, order)):
        sheet.paste(im.convert("RGBA"), (c * (cell_w + gap), r * (cell_h + gap)))
    return sheet


def describe_mismatch(items: list[tuple[str, int, int]]) -> str:
    """Human-readable summary of differing frame dimensions."""
    groups: dict[tuple[int, int], list[str]] = {}
    for name, w, h in items:
        groups.setdefault((w, h), []).append(name)
    lines = [f"选中的 {len(items)} 帧尺寸不一致，无法导出 Sprite Sheet（共 {len(groups)} 种尺寸）："]
    for (w, h), names in list(groups.items())[:6]:
        shown = "、".join(names[:3])
        if len(names) > 3:
            shown += f" 等 {len(names)} 帧"
        lines.append(f"  {w}×{h}（{len(names)} 帧）：{shown}")
    if len(groups) > 6:
        lines.append("  …")
    lines.append("提示：勾选“补回透明边（原画布）”会按 source_w × source_h 还原，可能统一尺寸。")
    return "\n".join(lines)


class SheetDialog(tk.Toplevel):
    """Modal dialog asking for sprite-sheet grid/options."""

    def __init__(
        self,
        master: tk.Misc,
        crop_items: list[tuple[str, int, int]],
        restored_items: list[tuple[str, int, int]],
        restore_default: bool,
    ) -> None:
        super().__init__(master)
        self.title("导出为 Sprite Sheet")
        self.resizable(False, False)
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.result: dict[str, Any] | None = None

        self.crop_items = crop_items
        self.restored_items = restored_items
        self.count = len(crop_items)
        self._setting = False
        self._auto = True

        self.restore_var = tk.BooleanVar(value=restore_default)
        self.rows_var = tk.StringVar()
        self.cols_var = tk.StringVar()
        self.gap_var = tk.StringVar(value="0")
        self.order_var = tk.StringVar(value="row")

        body = tk.Frame(self, padx=14, pady=12)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=f"选中的 {self.count} 帧将排成一张 PNG", anchor="w").pack(fill="x")
        tk.Checkbutton(
            body,
            text="补回透明边（原画布）",
            variable=self.restore_var,
            command=self._on_restore,
        ).pack(anchor="w", pady=(8, 2))
        self.status_label = tk.Label(body, anchor="w", justify="left", font=("Microsoft YaHei UI", 10))
        self.status_label.pack(fill="x")

        grid = tk.Frame(body)
        grid.pack(fill="x", pady=(10, 0))
        tk.Label(grid, text="行").grid(row=0, column=0, sticky="w")
        tk.Entry(grid, textvariable=self.rows_var, width=6).grid(
            row=0, column=1, sticky="w", padx=(4, 14)
        )
        tk.Label(grid, text="列").grid(row=0, column=2, sticky="w")
        tk.Entry(grid, textvariable=self.cols_var, width=6).grid(
            row=0, column=3, sticky="w", padx=(4, 14)
        )
        tk.Button(grid, text="自动推荐", command=self._use_suggestion).grid(row=0, column=4, sticky="w")

        gap_row = tk.Frame(body)
        gap_row.pack(fill="x", pady=(8, 0))
        tk.Label(gap_row, text="格子间距（透明，像素）").pack(side="left")
        tk.Entry(gap_row, textvariable=self.gap_var, width=6).pack(side="left", padx=(6, 0))
        tk.Label(gap_row, text="默认 0；只加在格子之间", fg="#777777").pack(side="left", padx=(8, 0))

        order_box = tk.LabelFrame(body, text="排列顺序", padx=8, pady=4)
        order_box.pack(fill="x", pady=(10, 0))
        tk.Radiobutton(
            order_box,
            text="先行后列：从左到右填满一行，再换下一行（默认）",
            variable=self.order_var,
            value="row",
            command=self._refresh,
        ).pack(anchor="w")
        tk.Radiobutton(
            order_box,
            text="先列后行：从上到下填满一列，再换下一列",
            variable=self.order_var,
            value="col",
            command=self._refresh,
        ).pack(anchor="w")

        self.size_label = tk.Label(body, anchor="w", justify="left", fg="#444444")
        self.size_label.pack(fill="x", pady=(10, 0))

        buttons = tk.Frame(body)
        buttons.pack(fill="x", pady=(12, 0))
        tk.Button(buttons, text="取消", command=self._cancel).pack(side="right")
        tk.Button(buttons, text="导出...", command=self._confirm).pack(side="right", padx=(0, 6))

        self.rows_var.trace_add("write", self._on_grid_edit)
        self.cols_var.trace_add("write", self._on_grid_edit)
        self.gap_var.trace_add("write", self._on_gap_edit)

        self._refresh()
        self.update_idletasks()
        x = master.winfo_rootx() + max((master.winfo_width() - self.winfo_width()) // 2, 0)
        y = master.winfo_rooty() + max((master.winfo_height() - self.winfo_height()) // 2, 0)
        self.geometry(f"+{x}+{y}")
        self.grab_set()

    # ------------------------------------------------------------ state

    def _effective_items(self) -> list[tuple[str, int, int]]:
        return self.restored_items if self.restore_var.get() else self.crop_items

    def _set_grid(self, rows: int, cols: int) -> None:
        self._setting = True
        self.rows_var.set(str(rows))
        self.cols_var.set(str(cols))
        self._setting = False

    def _parse_optional_int(self, var: tk.StringVar, label: str) -> int | None:
        text = var.get().strip()
        if not text:
            return None
        try:
            value = int(text)
        except ValueError:
            raise ValueError(f"{label}必须是正整数") from None
        if value < 1:
            raise ValueError(f"{label}必须 ≥ 1")
        return value

    def _parse_gap(self) -> int:
        text = self.gap_var.get().strip()
        if not text:
            return 0
        try:
            gap = int(text)
        except ValueError:
            raise ValueError("格子间距必须是非负整数") from None
        if gap < 0:
            raise ValueError("格子间距必须是非负整数")
        return gap

    def _grid_params(self, cell_w: int, cell_h: int) -> tuple[int, int, int]:
        gap = self._parse_gap()
        if self._auto:
            rows, cols = suggest_grid(self.count, cell_w, cell_h, gap)
            self._set_grid(rows, cols)
        else:
            rows = self._parse_optional_int(self.rows_var, "行数")
            cols = self._parse_optional_int(self.cols_var, "列数")
            try:
                rows, cols = resolve_grid(self.count, rows, cols, cell_w, cell_h, gap)
            except ValueError as exc:
                raise ValueError(str(exc)) from None
        return rows, cols, gap

    # --------------------------------------------------------- callbacks

    def _on_grid_edit(self, *_args: object) -> None:
        if self._setting:
            return
        self._auto = False
        self._refresh()

    def _on_gap_edit(self, *_args: object) -> None:
        if self._setting:
            return
        self._refresh()

    def _on_restore(self) -> None:
        self._refresh()

    def _use_suggestion(self) -> None:
        self._auto = True
        self._refresh()

    def _refresh(self) -> None:
        items = self._effective_items()
        sizes = {(w, h) for _, w, h in items}
        if len(sizes) != 1:
            self.status_label.config(
                text=f"⚠ 尺寸不一致（{len(sizes)} 种尺寸）", fg="#b00020"
            )
            self.size_label.config(
                text="尺寸一致后才能导出；可尝试切换“补回透明边（原画布）”", fg="#b00020"
            )
            return
        cell_w, cell_h = next(iter(sizes))
        self.status_label.config(
            text=f"每格 {cell_w}×{cell_h}，共 {self.count} 帧，尺寸一致", fg="#2e7d32"
        )
        try:
            rows, cols, gap = self._grid_params(cell_w, cell_h)
        except ValueError as exc:
            self.size_label.config(text=f"⚠ {exc}", fg="#b00020")
            return
        out_w, out_h = sheet_size(rows, cols, cell_w, cell_h, gap)
        empty = rows * cols - self.count
        self.size_label.config(
            text=(
                f"输出 {out_w}×{out_h}  （{rows} 行 × {cols} 列，共 {rows * cols} 格"
                f"，空 {empty} 格）"
            ),
            fg="#444444",
        )

    def _cancel(self) -> None:
        self.result = None
        self.destroy()

    def _confirm(self) -> None:
        items = self._effective_items()
        if len({(w, h) for _, w, h in items}) != 1:
            messagebox.showerror("尺寸不一致", describe_mismatch(items), parent=self)
            return
        cell_w, cell_h = items[0][1], items[0][2]
        try:
            rows, cols, gap = self._grid_params(cell_w, cell_h)
        except ValueError as exc:
            messagebox.showerror("参数错误", str(exc), parent=self)
            return
        self.result = {
            "restore": self.restore_var.get(),
            "rows": rows,
            "cols": cols,
            "gap": gap,
            "order": self.order_var.get(),
        }
        self.destroy()


class AtlasViewer:
    def __init__(self, root: tk.Tk, json_path: Path | None, image_dir: str | None) -> None:
        self.root = root
        self.image_dir = image_dir
        self.json_path: Path | None = None
        self.atlas_name = ""
        self.pages: dict[str, str] = {}
        self.frames: list[dict[str, Any]] = []
        self.visible: list[dict[str, Any]] = []
        self.quad_names: dict[tuple[Any, ...], list[str]] = {}

        self.page_images: dict[str, Image.Image] = {}
        self.image_paths: dict[str, Path | None] = {}
        self.image_tried: dict[str, list[str]] = {}
        self.checker_cache: dict[tuple[int, int], Image.Image] = {}
        self.page_view_cache: dict[str, tuple[float, Image.Image]] = {}
        self._photos: dict[str, ImageTk.PhotoImage] = {}
        self.last_export_dir: Path | None = None

        self._build_ui()
        if json_path is not None:
            self.load_file(json_path)
        else:
            self.root.after(80, self.choose_file)

    # ---------------------------------------------------------------- UI

    def _build_ui(self) -> None:
        self.root.title("Atlas 帧查看器")
        self.root.geometry("1330x870")
        self.root.minsize(1100, 760)

        top = tk.Frame(self.root)
        top.pack(fill="x", padx=8, pady=(8, 2))
        tk.Button(top, text="打开 JSON...", command=self.choose_file).pack(side="left")
        self.file_label = tk.Label(top, text="未打开文件", anchor="w", fg="#555555")
        self.file_label.pack(side="left", padx=10, fill="x", expand=True)

        body = tk.Frame(self.root)
        body.pack(fill="both", expand=True, padx=8, pady=4)

        left = tk.Frame(body)
        left.pack(side="left", fill="y")
        tk.Label(left, text="搜索帧名").pack(anchor="w")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._apply_filter())
        tk.Entry(left, textvariable=self.search_var, width=36).pack(fill="x", pady=(0, 4))
        list_wrap = tk.Frame(left)
        list_wrap.pack(fill="y", expand=True)
        self.listbox = tk.Listbox(
            list_wrap, width=38, exportselection=False, activestyle="dotbox", selectmode="extended"
        )
        scroll = tk.Scrollbar(list_wrap, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scroll.set)
        self.listbox.pack(side="left", fill="y", expand=True)
        scroll.pack(side="left", fill="y")
        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        self.listbox.bind("<Control-a>", self._select_all_visible)
        self.count_label = tk.Label(left, text="", anchor="w", fg="#555555")
        self.count_label.pack(fill="x", pady=(4, 0))

        export_row = tk.Frame(left)
        export_row.pack(fill="x", pady=(6, 0))
        self.restore_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            export_row, text="补回透明边（原画布）", variable=self.restore_var
        ).pack(anchor="w")
        tk.Button(export_row, text="导出所选 PNG...", command=self.export_selected).pack(
            fill="x", pady=(4, 0)
        )
        tk.Button(export_row, text="导出为 Sprite Sheet...", command=self.export_sheet).pack(
            fill="x", pady=(4, 0)
        )
        tk.Label(
            export_row, text="Ctrl/Shift 多选，Ctrl+A 全选当前结果", anchor="w", fg="#777777"
        ).pack(fill="x", pady=(2, 0))

        right = tk.Frame(body)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.info_label = tk.Label(
            right,
            text="请选择一个 atlas JSON 文件",
            anchor="w",
            justify="left",
            font=("Microsoft YaHei UI", 10),
            wraplength=980,
        )
        self.info_label.pack(fill="x")

        preview_row = tk.Frame(right)
        preview_row.pack(fill="x", pady=(6, 0))
        self.canvas_trim, self.trim_title = self._make_panel(preview_row, "PNG 裁剪区", PREVIEW_W, PREVIEW_H)
        self.canvas_restored, self.restored_title = self._make_panel(
            preview_row, "还原原始画布", PREVIEW_W, PREVIEW_H
        )

        self.page_title = tk.Label(right, text="整页定位", anchor="w", fg="#444444")
        self.page_title.pack(fill="x", pady=(8, 2))
        self.canvas_page = tk.Canvas(
            right, width=PAGE_W, height=PAGE_H, bg="#1e1e1e", highlightthickness=1, highlightbackground="#555555"
        )
        self.canvas_page.pack(anchor="w")

    def _make_panel(self, parent: tk.Frame, title: str, w: int, h: int) -> tuple[tk.Canvas, tk.Label]:
        wrap = tk.Frame(parent)
        wrap.pack(side="left", padx=(0, 10))
        label = tk.Label(wrap, text=title, anchor="w", fg="#444444")
        label.pack(fill="x", pady=(0, 2))
        canvas = tk.Canvas(
            wrap, width=w, height=h, bg="#1e1e1e", highlightthickness=1, highlightbackground="#555555"
        )
        canvas.pack()
        return canvas, label

    # ------------------------------------------------------------- data

    def choose_file(self) -> None:
        initial = str(self.json_path.parent) if self.json_path else str(META_DIR)
        path = filedialog.askopenfilename(
            title="选择 atlas JSON",
            initialdir=initial,
            filetypes=[("Atlas JSON", "*.json"), ("所有文件", "*.*")],
        )
        if path:
            self.load_file(Path(path))

    def load_file(self, path: Path) -> None:
        path = Path(path)
        try:
            atlas_name, pages, frames = load_atlas(path)
        except Exception as exc:  # noqa: BLE001 - surface any parse error in UI
            messagebox.showerror("打开失败", f"无法读取 {path}:\n{exc}")
            return

        self.json_path = path
        self.atlas_name = atlas_name
        self.pages = pages
        self.frames = frames
        self.page_images.clear()
        self.image_paths.clear()
        self.image_tried.clear()
        self.page_view_cache.clear()

        self.quad_names = {}
        for f in frames:
            key = (f["page"], f["x"], f["y"], f["w"], f["h"])
            self.quad_names.setdefault(key, []).append(f["name"])

        self.root.title(f"Atlas 帧查看器 - {atlas_name} ({path.name})")
        self.file_label.config(text=f"{short_path(path)}   ·   {len(frames)} 帧")
        self.search_var.set("")
        self._apply_filter()

    def _select_all_visible(self, _event: tk.Event | None = None) -> str:
        if self.visible:
            self.listbox.selection_set(0, "end")
            self.listbox.see(len(self.visible) - 1)
        return "break"

    def export_selected(self) -> None:
        if self.json_path is None:
            return
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("未选择", "先在左侧列表选择要导出的帧（Ctrl/Shift 多选，Ctrl+A 全选）。")
            return
        frames = [self.visible[i] for i in sel if 0 <= i < len(self.visible)]
        if not frames:
            return

        if self.last_export_dir is not None and self.last_export_dir.is_dir():
            initial = self.last_export_dir
        elif (ROOT / "assets" / "ui").is_dir():
            initial = ROOT / "assets" / "ui"
        else:
            initial = ROOT / "assets"
        chosen = filedialog.askdirectory(
            title=f"选择导出目录（{len(frames)} 帧）", initialdir=str(initial)
        )
        if not chosen:
            return
        out_dir = Path(chosen)
        self.last_export_dir = out_dir

        restore = self.restore_var.get()
        existing = [f["name"] for f in frames if (out_dir / f"{f['name']}.png").exists()]
        if existing and not messagebox.askyesno(
            "覆盖确认", f"目标目录已有 {len(existing)} 个同名文件，是否覆盖？"
        ):
            return

        exported = 0
        errors: list[str] = []
        for f in frames:
            page_img, _ = self._get_page_image(f["page"])
            if page_img is None:
                errors.append(f"{f['name']}: 找不到图集页 {f['page']}")
                continue
            if not (
                f["x"] >= 0
                and f["y"] >= 0
                and f["x"] + f["w"] <= page_img.width
                and f["y"] + f["h"] <= page_img.height
            ):
                errors.append(f"{f['name']}: 区域超出图集页")
                continue
            crop = page_img.crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))
            img = restore_canvas(crop, f) if restore else crop
            try:
                img.save(out_dir / f"{f['name']}.png", format="PNG")
            except OSError as exc:
                errors.append(f"{f['name']}: {exc}")
                continue
            exported += 1

        summary = f"已导出 {exported} / {len(frames)} 帧到\n{out_dir}"
        if errors:
            shown = "\n".join(errors[:10]) + ("\n…" if len(errors) > 10 else "")
            messagebox.showwarning("导出完成（有失败）", f"{summary}\n\n失败:\n{shown}")
        else:
            messagebox.showinfo("导出完成", summary)

    def export_sheet(self) -> None:
        if self.json_path is None:
            return
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("未选择", "先在左侧列表选择要拼成一张的帧（Ctrl/Shift 多选，Ctrl+A 全选）。")
            return
        frames = [self.visible[i] for i in sel if 0 <= i < len(self.visible)]
        if not frames:
            return

        restore_default = self.restore_var.get()
        crop_items = [(f["name"], f["w"], f["h"]) for f in frames]
        restored_items = [(f["name"], f["source_w"], f["source_h"]) for f in frames]

        def items_for(restore: bool) -> list[tuple[str, int, int]]:
            return restored_items if restore else crop_items

        active = items_for(restore_default)
        if len({(w, h) for _, w, h in active}) != 1:
            other = items_for(not restore_default)
            if len({(w, h) for _, w, h in other}) == 1:
                hint = (
                    "不过取消勾选“补回透明边（原画布）”后尺寸一致，"
                    "可以那样导出或不勾选后重试。"
                    if restore_default
                    else "不过勾选“补回透明边（原画布）”后尺寸一致，可以那样导出或不勾选后重试。"
                )
            else:
                hint = "两种模式下尺寸都不一致，请缩小选择范围。"
            messagebox.showerror(
                "无法导出 Sprite Sheet",
                describe_mismatch(active) + "\n" + hint,
            )
            return

        dialog = SheetDialog(self.root, crop_items, restored_items, restore_default)
        self.root.wait_window(dialog)
        if dialog.result is None:
            return

        restore = bool(dialog.result["restore"])
        rows = int(dialog.result["rows"])
        cols = int(dialog.result["cols"])
        gap = int(dialog.result["gap"])
        order = str(dialog.result["order"])

        images, errors = self._sheet_images(frames, restore)
        if errors:
            shown = "\n".join(errors[:10]) + ("\n…" if len(errors) > 10 else "")
            messagebox.showerror("无法导出 Sprite Sheet", "以下帧无法读取，未导出：\n" + shown)
            return

        cell_w, cell_h = images[0].size
        out_w, out_h = sheet_size(rows, cols, cell_w, cell_h, gap)
        if self.last_export_dir is not None and self.last_export_dir.is_dir():
            initial = self.last_export_dir
        elif (ROOT / "assets" / "ui").is_dir():
            initial = ROOT / "assets" / "ui"
        else:
            initial = ROOT / "assets"
        chosen = filedialog.asksaveasfilename(
            title="保存 Sprite Sheet",
            initialdir=str(initial),
            initialfile=f"{self.atlas_name}-sheet.png",
            defaultextension=".png",
            filetypes=[("PNG 图片", "*.png")],
            confirmoverwrite=True,
        )
        if not chosen:
            return
        out_path = Path(chosen)
        self.last_export_dir = out_path.parent

        sheet = compose_sheet(images, rows, cols, gap, order)
        try:
            sheet.save(out_path, format="PNG")
        except OSError as exc:
            messagebox.showerror("导出失败", f"无法写入 {out_path}:\n{exc}")
            return
        messagebox.showinfo(
            "导出完成",
            f"已导出 {len(images)} 帧到 {out_path}\n"
            f"尺寸 {out_w}×{out_h}（{rows} 行 × {cols} 列，每格 {cell_w}×{cell_h}，间距 {gap}px）",
        )

    def _sheet_images(
        self, frames: list[dict[str, Any]], restore: bool
    ) -> tuple[list[Image.Image], list[str]]:
        images: list[Image.Image] = []
        errors: list[str] = []
        for f in frames:
            page_img, _ = self._get_page_image(f["page"])
            if page_img is None:
                errors.append(f"{f['name']}: 找不到图集页 {f['page']}")
                continue
            if not (
                f["x"] >= 0
                and f["y"] >= 0
                and f["x"] + f["w"] <= page_img.width
                and f["y"] + f["h"] <= page_img.height
            ):
                errors.append(f"{f['name']}: 区域超出图集页")
                continue
            crop = page_img.crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))
            images.append(restore_canvas(crop, f) if restore else crop)
        return images, errors

    def _apply_filter(self) -> None:
        q = self.search_var.get().strip().lower()
        if q:
            self.visible = [f for f in self.frames if q in f["name"].lower()]
        else:
            self.visible = list(self.frames)
        self.visible.sort(key=lambda f: name_sort_key(f["name"]))

        self.listbox.delete(0, "end")
        for f in self.visible:
            label = f["name"]
            same = f.get("same_rect")
            if same and len(same) > 1:
                shown = "、".join(same[:4]) + ("…" if len(same) > 4 else "")
                label += f"   ［同矩形：{shown}］"
            self.listbox.insert("end", label)
        self.count_label.config(text=f"显示 {len(self.visible)} / {len(self.frames)} 帧")
        if self.visible:
            self.listbox.selection_set(0)
            self.listbox.activate(0)
            self.listbox.see(0)
            self._show_frame(self.visible[0])
        else:
            self._clear_preview("没有匹配的帧")

    def _on_select(self, _event: tk.Event | None = None) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        idx = self.listbox.index("active")
        if idx < 0 or idx not in sel:
            idx = sel[-1]
        if 0 <= idx < len(self.visible):
            self._show_frame(self.visible[idx])

    def _get_page_image(self, page: str) -> tuple[Image.Image | None, Path | None]:
        if page in self.image_paths:
            p = self.image_paths[page]
            return (self.page_images.get(page) if p else None), p

        if self.json_path is None:
            return None, None
        resolved, tried = resolve_page_image(page, self.pages, self.json_path, self.image_dir)
        self.image_paths[page] = resolved
        self.image_tried[page] = tried
        if resolved is None:
            return None, None
        try:
            img = Image.open(resolved).convert("RGBA")
        except OSError as exc:
            self.image_tried[page].append(f"打开失败: {exc}")
            self.image_paths[page] = None
            return None, None
        img.load()
        self.page_images[page] = img
        return img, resolved

    # ----------------------------------------------------------- render

    def _clear_preview(self, message: str) -> None:
        for canvas in (self.canvas_trim, self.canvas_restored, self.canvas_page):
            canvas.delete("all")
            canvas.create_text(
                int(canvas["width"]) // 2,
                int(canvas["height"]) // 2,
                text=message,
                fill="#bbbbbb",
                width=int(canvas["width"]) - 30,
                justify="center",
            )
        self.info_label.config(text=message)

    def _show_frame(self, f: dict[str, Any]) -> None:
        page = f["page"]
        page_img, page_path = self._get_page_image(page)

        header = f"{f['name']}    [{self.atlas_name}]"
        same = f.get("same_rect")
        if same and len(same) > 1:
            header += f"    与 {'、'.join(same)} 同矩形（像素相同）"
        details = (
            f"PNG 区域: {f['w']}×{f['h']} @ ({f['x']}, {f['y']})    "
            f"原画布: {f['source_w']}×{f['source_h']}    "
            f"裁边 offset: ({f['offset_x']}, {f['offset_y']})    "
            f"trimmed={f['trimmed']}"
        )
        if page_img is None:
            tried = "；".join(self.image_tried.get(page, [])[:4])
            self._clear_preview(f"找不到图集页 {page!r}\n尝试过: {tried}")
            self.info_label.config(text=f"{header}\n{details}\n图集页: {page}（未找到图片）")
            return

        in_bounds = (
            f["x"] >= 0
            and f["y"] >= 0
            and f["x"] + f["w"] <= page_img.width
            and f["y"] + f["h"] <= page_img.height
        )
        crop = page_img.crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))
        restored = restore_canvas(crop, f)

        scale = min(
            (PREVIEW_W - 14) / max(f["source_w"], 1),
            (PREVIEW_H - 14) / max(f["source_h"], 1),
            MAX_ZOOM,
        )
        scale = max(scale, 1e-4)

        trim_img = render_on_checker(crop, scale, self.checker_cache)
        restored_img = render_on_checker(restored, scale, self.checker_cache)
        self._photos["trim"] = ImageTk.PhotoImage(trim_img)
        self._photos["restored"] = ImageTk.PhotoImage(restored_img)
        self._draw_centered(self.canvas_trim, self._photos["trim"], PREVIEW_W, PREVIEW_H)
        self._draw_centered(self.canvas_restored, self._photos["restored"], PREVIEW_W, PREVIEW_H)

        self.trim_title.config(text=f"PNG 裁剪区  {f['w']}×{f['h']}")
        self.restored_title.config(
            text=f"还原原始画布  {f['source_w']}×{f['source_h']}  (offset {f['offset_x']},{f['offset_y']})"
        )

        self._render_page_view(page, page_img, page_path, f)

        dup = self.quad_names.get((f["page"], f["x"], f["y"], f["w"], f["h"]), [])
        dup_text = ""
        if len(dup) > 1:
            shown = ", ".join(dup[:4]) + (" …" if len(dup) > 4 else "")
            dup_text = f"    与 {len(dup) - 1} 帧共用同一区域: {shown}"

        zoom_pct = int(round(scale * 100))
        page_disp = short_path(page_path) if page_path else page
        warn = "" if in_bounds else "    ⚠ 区域超出图集页范围"
        self.info_label.config(
            text=(
                f"{header}    图集页: {page_disp} ({page_img.width}×{page_img.height})    "
                f"预览缩放: {zoom_pct}%{warn}\n{details}{dup_text}"
            )
        )

    def _draw_centered(self, canvas: tk.Canvas, photo: ImageTk.PhotoImage, w: int, h: int) -> None:
        canvas.delete("all")
        canvas.create_image(w // 2, h // 2, image=photo)

    def _render_page_view(self, page: str, page_img: Image.Image, page_path: Path | None, f: dict[str, Any]) -> None:
        cached = self.page_view_cache.get(page)
        if cached is None:
            scale = min(PAGE_W / max(page_img.width, 1), PAGE_H / max(page_img.height, 1))
            scaled_w = max(1, int(round(page_img.width * scale)))
            scaled_h = max(1, int(round(page_img.height * scale)))
            dim = Image.blend(
                page_img.convert("RGB"),
                Image.new("RGB", page_img.size, (18, 18, 18)),
                0.6,
            )
            scaled = dim.resize((scaled_w, scaled_h), Image.Resampling.LANCZOS)
            cached = (scale, scaled)
            self.page_view_cache[page] = cached
        scale, base = cached
        view = base.copy()
        draw = ImageDraw.Draw(view)
        x0 = f["x"] * scale
        y0 = f["y"] * scale
        x1 = (f["x"] + f["w"]) * scale
        y1 = (f["y"] + f["h"]) * scale
        pad = 2
        draw.rectangle(
            [x0 - pad, y0 - pad, x1 + pad, y1 + pad],
            outline=(255, 214, 0),
            width=2,
        )
        self._photos["page"] = ImageTk.PhotoImage(view)
        self._draw_centered(self.canvas_page, self._photos["page"], PAGE_W, PAGE_H)
        self.page_title.config(
            text=(
                f"整页定位 — {short_path(page_path) if page_path else page}"
                f" ({page_img.width}×{page_img.height})，黄框为当前帧 PNG 区域"
            )
        )

    def run(self) -> None:
        self.root.mainloop()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("json", nargs="?", help="atlas 元数据 JSON；省略则打开文件选择框")
    parser.add_argument(
        "--image-dir",
        default=None,
        help="图集页 PNG 所在目录；相对路径按项目根目录解析（默认用 JSON 的 res_path / assets/atlas）",
    )
    args = parser.parse_args()

    root = tk.Tk()
    AtlasViewer(root, Path(args.json) if args.json else None, args.image_dir)
    root.mainloop()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
