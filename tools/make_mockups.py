#!/usr/bin/env python3
"""Render "final look" mockups of every screen into docs/images/.

These composite the real atlas frames + real fonts at the coordinates used in
docs/development-guide.md, so you can see what each screen should look like
while building it. They are layout references, not engine screenshots.

Output: docs/images/*.png
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
META_DIR = ROOT / "data" / "atlas"
ATLAS_DIR = ROOT / "assets" / "atlas"
FONT_DIR = ROOT / "assets" / "fonts"
OUT_DIR = ROOT / "docs" / "images"

W, H = 1920, 1080
DOWNSCALE = 2

GOLD = (255, 214, 92, 255)
WHITE = (255, 255, 255, 255)

FONT_CN = "Sun Yun He Xuan Li Ti.ttf"
FONT_TITLE = "ObelixPro.ttf"
FONT_BODY = "DroidSans.ttf"
FONT_BOLD = "DroidSansBold.ttf"

_frames_cache: dict[str, dict] = {}
_pages_cache: dict[str, object] = {}
_font_cache: dict[tuple[str, int], object] = {}


def font(name: str, size: int):
    from PIL import ImageFont
    key = (name, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(str(FONT_DIR / name), size)
    return _font_cache[key]


def frames(atlas: str) -> dict:
    if atlas not in _frames_cache:
        path = META_DIR / f"{atlas}.json"
        _frames_cache[atlas] = {
            f["name"]: f for f in json.loads(path.read_text("utf-8"))["frames"]
        }
    return _frames_cache[atlas]


def page(name: str):
    from PIL import Image
    if name not in _pages_cache:
        _pages_cache[name] = Image.open(ATLAS_DIR / name).convert("RGBA")
    return _pages_cache[name]


def layer_ellipse(cx, cy, r, fill):
    """Draw a filled ellipse on its own transparent layer."""
    from PIL import Image, ImageDraw
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)
    return layer


def shade(x, y, w, h, color):
    """Semi-transparent rectangle on its own layer."""
    from PIL import Image, ImageDraw
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).rectangle((x, y, x + w, y + h), fill=color)
    return layer


class Canvas:
    def __init__(self, bg=(0, 0, 0, 255)):
        from PIL import Image
        self.img = Image.new("RGBA", (W, H), bg)

    def frame(self, atlas: str, name: str):
        f = frames(atlas).get(name)
        if f is None:
            raise KeyError(f"{atlas}/{name}")
        crop = page(f["page"]).crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))
        return crop, f

    def put(self, atlas, name, cx, cy, anchor="center", scale=1.0):
        """anchor: center | topleft | bottom | left (cx = left edge, vertically centered)."""
        crop, f = self.frame(atlas, name)
        if scale != 1.0:
            crop = crop.resize(
                (max(1, int(crop.width * scale)), max(1, int(crop.height * scale))), 1
            )
        if anchor == "center":
            x, y = int(cx - crop.width / 2), int(cy - crop.height / 2)
        elif anchor == "topleft":
            x, y = int(cx), int(cy)
        elif anchor == "bottom":
            x, y = int(cx - crop.width / 2), int(cy - crop.height)
        elif anchor == "left":
            x, y = int(cx), int(cy - crop.height / 2)
        elif anchor == "right":
            x, y = int(cx - crop.width), int(cy - crop.height / 2)
        else:
            raise ValueError(anchor)
        self.img.alpha_composite(crop, (x, y))
        return x, y, crop.width, crop.height

    def text(self, x, y, s, size=28, fnt=FONT_BODY, color=WHITE, anchor="left"):
        from PIL import ImageDraw
        d = ImageDraw.Draw(self.img)
        f = font(fnt, size)
        if anchor != "left":
            bbox = d.textbbox((0, 0), s, font=f)
            w = bbox[2] - bbox[0]
            if anchor == "center":
                x -= w / 2
            elif anchor == "right":
                x -= w
        # shadow for readability over art
        d.text((x + 2, y + 2), s, font=f, fill=(0, 0, 0, 200))
        d.text((x, y), s, font=f, fill=color)

    def rounded(self, x, y, w, h, fill, outline=None, radius=18, width=3):
        from PIL import Image, ImageDraw
        if fill is not None and len(fill) == 4 and fill[3] < 255:
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(layer).rounded_rectangle(
                (x, y, x + w, y + h), radius=radius, fill=fill)
            self.img.alpha_composite(layer)
            if outline:
                ImageDraw.Draw(self.img).rounded_rectangle(
                    (x, y, x + w, y + h), radius=radius, outline=outline, width=width)
            return
        ImageDraw.Draw(self.img).rounded_rectangle(
            (x, y, x + w, y + h), radius=radius, fill=fill, outline=outline, width=width)

    def circle(self, cx, cy, r, fill, outline=None, width=3):
        from PIL import Image, ImageDraw
        if fill is not None and len(fill) == 4 and fill[3] < 255:
            # Semi-transparent fills must go through alpha_composite; ImageDraw
            # writes RGBA straight into the buffer and renders as opaque black.
            self.img.alpha_composite(layer_ellipse(cx, cy, r, fill))
        ImageDraw.Draw(self.img).ellipse(
            (cx - r, cy - r, cx + r, cy + r), outline=outline, width=width
        )

    def line(self, points, color=(220, 90, 90, 200), width=4):
        from PIL import ImageDraw
        ImageDraw.Draw(self.img).line(points, fill=color, width=width)

    def save(self, name: str):
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out = OUT_DIR / f"{name}.png"
        self.img.convert("RGB").resize((W // DOWNSCALE, H // DOWNSCALE), 1).save(
            out, optimize=True
        )
        print("wrote", out.relative_to(ROOT))


# ---------------------------------------------------------------- screens


def boot():
    c = Canvas((0, 0, 0, 255))
    c.put("screen_splash", "logo_image", 870, 520, scale=1.0)
    c.put("screen_splash", "logo_text", 1290, 540, scale=1.0)
    c.save("01-boot")


def main_menu():
    c = Canvas()
    c.put("screen_slots", "main_menu_bg", W // 2, H // 2)

    buttons = [
        ("main_menu_start_normal", "main_menu_start_down", "main_menu_t_start_normal_zh-Hans"),
        ("main_menu_options_normal", "main_menu_options_down", "main_menu_t_options_normal_zh-Hans"),
        ("main_menu_credits_normal", "main_menu_credits_down", "main_menu_t_credits_normal_zh-Hans"),
        ("main_menu_quit_normal", "main_menu_quit_down", "main_menu_t_quit_normal_zh-Hans"),
    ]
    y = 300
    for normal, _down, label in buttons:
        c.put("screen_slots", normal, 300, y)
        c.put("screen_slots", label, 300, y)
        y += 132

    # save slots bottom-right
    for i in range(3):
        cx = 1180 + i * 250
        c.put("screen_slots", "main_menu_slot_normal", cx, 900)
        if i == 0:
            c.put("screen_slots", "main_menu_t_slot_1_normal_zh-Hans", cx, 880)
            c.text(cx, 915, "1 灰鸦港口 ★★☆", size=20, fnt=FONT_CN, color=(230, 220, 200, 255), anchor="center")
        else:
            c.put("screen_slots", "main_menu_t_slot_2_normal_zh-Hans", cx, 880)
            c.text(cx, 915, "空", size=20, fnt=FONT_CN, color=(180, 180, 175, 255), anchor="center")
    c.save("02-main-menu")


def options():
    c = Canvas((18, 22, 20, 255))
    c.put("view_options", "options_bg_notxt", W // 2, H // 2 + 40, scale=1.35)

    # title banner sits on the panel top
    c.text(W // 2, 190, "选项", size=44, fnt=FONT_CN, color=(70, 55, 30, 255), anchor="center")

    rows = [
        ("音乐", "options_sounds_0003"),
        ("音效", "options_sounds_0004"),
        ("难度", "options_sounds_0006"),
    ]
    y = 380
    for label, icon in rows:
        c.text(700, y - 18, label, size=34, fnt=FONT_CN, color=(235, 225, 200, 255))
        c.put("view_options", icon, 660, y)
        if label == "难度":
            c.put("view_options", "options_difArrows_0001", 790, y)
            c.text(860, y - 18, "普通", size=32, fnt=FONT_CN, color=(235, 225, 200, 255))
            c.put("view_options", "options_difArrows_0001", 1030, y)
        else:
            c.rounded(760, y - 14, 470, 28, (20, 22, 20, 235), (150, 130, 80, 255), radius=14)
            c.rounded(760, y - 14, 330, 28, (196, 168, 84, 255), None, radius=14)
            c.circle(1090, y, 17, (255, 224, 130, 255), (110, 90, 40, 255))
        y += 130

    c.put("view_options", "options_button_bg_0001", 700, 850, scale=1.1)
    c.text(700, 838, "返回", size=30, fnt=FONT_CN, color=(90, 70, 35, 255), anchor="center")
    c.save("03-options")


def credits():
    c = Canvas((20, 24, 20, 255))
    c.put("screen_credits", "credits_new_bg", W // 2, H // 2)

    # credits_logo already contains the "A GAME BY" line.
    c.put("screen_credits", "credits_logo", W // 2, 330, scale=0.78)

    lines = [
        "王国保卫战：起源  复刻项目",
        "",
        "引擎            Godot 4",
        "脚本            GDScript",
        "美术/音频        Ironhide Game Studio",
        "关卡数据重建     OpenRush",
        "",
        "本项目仅用于学习与个人研究",
    ]
    y = 560
    for line in lines:
        c.text(W // 2, y, line, size=26, fnt=FONT_CN, color=(80, 68, 48, 255), anchor="center")
        y += 44

    c.put("view_options", "options_button_bg_0001", 180, 980, scale=0.9)
    c.text(180, 970, "返回", size=26, fnt=FONT_CN, color=(90, 70, 35, 255), anchor="center")
    c.save("04-credits")


def world_map():
    c = Canvas()
    c.put("screen_map", "map_background_0001", W // 2, H // 2)

    # stage node 1: unlocked
    c.put("screen_map", "stage_thumbs_0001", 430, 760, scale=0.42)
    c.circle(430, 760, 96, None, (255, 214, 92, 235), 5)
    c.text(430, 640, "第 1 关", size=26, fnt=FONT_CN, color=GOLD, anchor="center")
    c.text(430, 878, "★★★", size=28, fnt=FONT_BODY, color=GOLD, anchor="center")

    # stage node 2: locked
    c.put("screen_map", "stage_thumbs_0002", 840, 540, scale=0.42)
    c.circle(840, 540, 96, (0, 0, 0, 110), (120, 120, 120, 200), 4)
    c.text(840, 652, "未解锁", size=24, fnt=FONT_CN, color=(180, 180, 180, 255), anchor="center")

    # side panel
    c.rounded(W - 400, 90, 350, 560, (28, 30, 26, 225), (150, 130, 80, 220), radius=14)
    c.text(W - 380, 120, "战役", size=34, fnt=FONT_CN, color=GOLD)
    c.text(W - 380, 190, "★ 3 / 66", size=30, fnt=FONT_CN, color=(235, 225, 200, 255))
    c.text(W - 380, 260, "已解锁 1 / 22 关", size=24, fnt=FONT_CN, color=(200, 195, 180, 255))

    c.put("screen_map", "map_configBtns_0001", W - 360, 560)
    c.put("screen_map", "mapButtons-notxt_0001", W - 220, 560, scale=0.85)

    c.put("view_options", "options_button_bg_0001", 140, 1010, scale=0.9)
    c.text(140, 1000, "返回", size=26, fnt=FONT_CN, color=(90, 70, 35, 255), anchor="center")
    c.save("05-world-map")


def level_select():
    c = Canvas()
    c.put("screen_map", "map_background_0001", W // 2, H // 2)
    c.img.alpha_composite(shade(0, 0, W, H, (0, 0, 0, 165)))

    # levelSelect_background is the real book-style panel (1188x705)
    c.put("screen_map", "levelSelect_background", W // 2, H // 2 + 10, scale=1.0)

    # stage thumbnail sits in the left page
    c.put("screen_map", "stage_thumbs_0001", 660, 430, scale=0.78)

    c.text(1260, 250, "第 1 关", size=40, fnt=FONT_CN, color=(96, 74, 38, 255), anchor="center")
    c.text(1260, 312, "灰鸦港口", size=40, fnt=FONT_CN, color=(110, 86, 44, 255), anchor="center")
    c.text(1260, 372, "英雄模式：英雄模式描述 1", size=20, fnt=FONT_CN,
           color=(130, 106, 62, 255), anchor="center")
    c.text(1260, 400, "钢铁模式：无弓兵 / 无法师塔", size=20, fnt=FONT_CN,
           color=(130, 106, 62, 255), anchor="center")

    # difficulty buttons row on the right page
    for i, (label, selected) in enumerate([("休闲", False), ("普通", True), ("老兵", False)]):
        cx = 1080 + i * 180
        c.put("screen_map", "difficulty_select_btn_0001", cx, 500)
        color = GOLD if selected else (150, 128, 88, 255)
        c.text(cx, 490, label, size=26, fnt=FONT_CN, color=color, anchor="center")

    # mode flags (campaign / heroic / iron)
    for i, frame in enumerate(["levelSelect_Mode_notxt_0001", "levelSelect_Mode_notxt_0002",
                               "levelSelect_Mode_notxt_0003"]):
        c.put("screen_map", frame, 1070 + i * 100, 620, scale=1.35)

    # start button
    c.put("screen_map", "levelSelect_startMode_notxt_0001", 1330, 700, scale=1.0)
    c.text(1330, 690, "开始", size=30, fnt=FONT_CN, color=(60, 48, 24, 255), anchor="center")

    c.put("view_options", "options_button_bg_0001", 150, 1010, scale=0.85)
    c.text(150, 1000, "返回", size=24, fnt=FONT_CN, color=(90, 70, 35, 255), anchor="center")
    c.save("06-level-select")


def loading():
    from PIL import Image
    c = Canvas()
    bg = Image.open(ATLAS_DIR / "loading_elven_woods-1.png").convert("RGBA")
    c.img.alpha_composite(bg.resize((W, H), 1), (0, 0))

    c.img.alpha_composite(shade(0, 830, W, H, (0, 0, 0, 130)))

    bx, by, bw, bh = c.put("loading_common", "loading_barBg_0001", W // 2, 940, scale=1.15)
    # progress fill clipped to ~62%
    bar, _ = c.frame("loading_common", "loading_bar")
    bar = bar.resize((int(bar.width * 0.95), int(bar.height * 0.95)), 1)
    filled = bar.crop((0, 0, int(bar.width * 0.62), bar.height))
    c.img.alpha_composite(filled, (bx + int(bw * 0.06), by + bh // 2 - filled.height // 2))

    c.text(W // 2, 1010, "提示：点击下一波可以提前召唤，并获得额外金币。",
           size=24, fnt=FONT_CN, color=(235, 230, 215, 255), anchor="center")
    c.save("07-loading")


def level_hud():
    c = Canvas()
    c.put("go_stage01_bg", "Stage01_0001", W // 2, H // 2)

    # build spots at the four real tower positions
    for x, y in [(380, 620), (700, 560), (1050, 500), (1400, 460)]:
        c.put("go_towers", "build_terrain_0001", x, y)

    # path
    c.line([(60, 980), (260, 880), (430, 860), (620, 740),
            (820, 770), (1040, 640), (1260, 690), (1470, 560),
            (1700, 610), (1900, 430)], (240, 80, 80, 170), 5)

    # ---- HUD top-left: hearts + gold ----
    c.put("gui_common", "top_left", 260, 54, scale=1.0)
    c.put("gui_common", "heart_0002", 138, 54)
    c.text(172, 34, "20", size=30, fnt=FONT_BOLD, color=WHITE)
    c.put("gui_common", "gold_gnome", 320, 54, scale=0.42)
    c.text(360, 34, "180", size=30, fnt=FONT_BOLD, color=WHITE)

    # wave counter
    c.text(W // 2, 32, "第 1 / 6 波", size=32, fnt=FONT_CN, color=WHITE, anchor="center")

    # pause
    c.put("gui_common", "pause_btn_0001", W - 70, 54)

    # next wave button bottom-right
    c.put("gui_common", "nextwave_0001", W - 130, H - 110)
    c.text(W - 130, H - 44, "下一波", size=24, fnt=FONT_CN, color=GOLD, anchor="center")

    # enemies walking
    c.put("go_enemies_elven_woods", "gnoll_gnawer_0030", 620, 740, anchor="bottom")
    c.put("go_enemies_elven_woods", "gnoll_gnawer_0060", 830, 770, anchor="bottom")
    c.put("go_enemies_elven_woods", "gnoll_gnawer_0090", 1040, 640, anchor="bottom")

    # one tower built
    c.put("go_towers", "archer_towers_0001", 700, 560)
    c.put("go_towers", "archer_shooter_0001", 700, 545)
    c.save("08-level-hud")


def tower_menu():
    c = Canvas()
    c.put("go_stage01_bg", "Stage01_0001", W // 2, H // 2)

    spot_x, spot_y = 700, 560
    c.put("go_towers", "build_terrain_0001_over", spot_x, spot_y)

    # build menu panel above the spot
    px, py, pw, ph = 440, 240, 700, 250
    c.put("gui_common", "tooltip_bg_standard", px + pw // 2, py + ph // 2, scale=2.55)

    choices = [
        ("main_icons_0100", "猎人之树", 70),
        ("main_icons_0101", "防御者兵营", 80),
        ("main_icons_0102", "秘法师高台", 100),
        ("main_icons_0103", "石环阵", 120),
    ]
    cx = px + 110
    for icon, label, price in choices:
        c.put("gui_common", icon, cx, py + 105, scale=1.05)
        c.text(cx, py + 158, label, size=18, fnt=FONT_CN, color=(225, 220, 205, 255), anchor="center")
        c.text(cx, py + 188, str(price), size=24, fnt=FONT_BOLD, color=GOLD, anchor="center")
        cx += 160

    c.put("gui_common", "tooltip_arrow", spot_x, py + ph + 30, scale=1.4)
    c.save("09-tower-build-menu")


def victory():
    c = Canvas((14, 16, 13, 255))
    c.put("go_stage01_bg", "Stage01_0001", W // 2, H // 2)
    c.img.alpha_composite(shade(0, 0, W, H, (0, 0, 0, 175)))

    # badge is 658x516 at scale 1.15 -> ~757x593; centre at y=470
    c.put("gui_common", "victoryBadges_notxt_0001", W // 2, 470, scale=1.15)
    c.text(W // 2, 92, "胜  利", size=60, fnt=FONT_CN, color=GOLD, anchor="center")

    # stars sit on the banner inside the badge
    for x in [W // 2 - 160, W // 2, W // 2 + 160]:
        c.put("gui_common", "victory_star", x, 420, scale=2.3)

    c.text(W // 2, 810, "剩余生命 20 / 20", size=30, fnt=FONT_CN,
           color=(235, 230, 215, 255), anchor="center")
    c.text(W // 2, 856, "奖励金币 +80", size=30, fnt=FONT_CN,
           color=(235, 230, 215, 255), anchor="center")

    for label, x in [("继续", W // 2 - 200), ("重试", W // 2 + 200)]:
        c.put("gui_common", "button_border_large_0001", x, 960, scale=1.45)
        c.text(x, 950, label, size=28, fnt=FONT_CN, color=(70, 55, 30, 255), anchor="center")
    c.save("10-victory")


def defeat():
    c = Canvas((14, 16, 13, 255))
    c.put("go_stage01_bg", "Stage01_0001", W // 2, H // 2)
    c.img.alpha_composite(shade(0, 0, W, H, (35, 0, 0, 180)))

    # defeat_bg_notxt has a dark text area in its middle; put the title in it.
    c.put("gui_common", "defeat_bg_notxt", W // 2, 440, scale=1.2)
    c.text(W // 2, 300, "失  败", size=54, fnt=FONT_CN, color=(228, 130, 110, 255), anchor="center")
    c.text(W // 2, 400, "你的防线被突破了", size=30, fnt=FONT_CN,
           color=(205, 195, 180, 255), anchor="center")
    c.text(W // 2, 460, "提升塔的等级，或更早召唤下一波", size=24, fnt=FONT_CN,
           color=(170, 165, 155, 255), anchor="center")

    c.text(W // 2, 745, "生命值已耗尽", size=28, fnt=FONT_CN,
           color=(225, 215, 205, 255), anchor="center")

    for label, x in [("重试", W // 2 - 200), ("退出", W // 2 + 200)]:
        c.put("gui_common", "button_border_0001", x, 880, scale=1.5)
        c.text(x, 870, label, size=26, fnt=FONT_CN, color=(70, 55, 30, 255), anchor="center")
    c.save("11-defeat")


def main() -> int:
    boot()
    main_menu()
    options()
    credits()
    world_map()
    level_select()
    loading()
    level_hud()
    tower_menu()
    victory()
    defeat()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
