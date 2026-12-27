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
  - 列表 ↑/↓ 或点击切换帧；Ctrl/Shift 多选，Ctrl+A 全选当前过滤结果
  - “导出所选 PNG...” 把选中的帧导出到指定目录（默认补回透明边还原成原画布）
"""

from __future__ import annotations

import argparse
import json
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
    return atlas_name, pages, frames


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

    def _apply_filter(self) -> None:
        q = self.search_var.get().strip().lower()
        if q:
            self.visible = [f for f in self.frames if q in f["name"].lower()]
        else:
            self.visible = list(self.frames)

        self.listbox.delete(0, "end")
        for f in self.visible:
            self.listbox.insert("end", f["name"])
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
