# OpenRush 开发指南

> 目标：用 Godot 4 复刻 Kingdom Rush Origins 的启动界面、主菜单、关卡选择、第一关。
> 读者：你本人。按本文顺序做，每一步都写清了节点树、资源帧名、文件路径、代码。
> 配套：[资源调查报告](asset-survey.md)、[存档格式](save-format.md)、[工具说明](../tools/README.md)。
> 原则：先能玩，再像原版。每个阶段有可验收的结果。

---

## 资料来源总表（改数据前先看这里）

本文所有具体值都来自下面 5 个来源之一。**每个值都能回到原文件核对**。修改任何数据前，先确认它属于哪一类：能查原文的不要猜，查不到的才用占位值。

### S1. 解包资源 — `_assets/`

来源：你购买的正版 Kingdom Rush Origins 桌面版。安装目录下的主程序 `Kingdom Rush Origins.exe` 本身是一个压缩包，用 7-Zip 打开它，把里面的 `all-desktop` 和 `kr3-desktop` 两个目录解压到工程的 `_assets/` 下：

```text
Kingdom Rush Origins.exe        ← 7-Zip → 打开压缩包
├─ all-desktop\                 ┐
└─ kr3-desktop\                 ┘ 只解压这两个目录 → <工程>/_assets/
```

解压后运行 `py -3 tools/setup_assets.py`，它会把工程需要的图集页、音频、字体复制到 `assets/` 下并核对是否齐全。完整步骤见仓库根目录的 `README.zh-CN.md`（英文版是 `README.md`）。

| 子路径 | 内容 | 数量 | 用途 |
|---|---|---|---|
| `kr3-desktop/images/fullhd/` | 图集 PNG + 同名 `.lua` 索引 | 360 个文件 / 17 个图集 | 所有美术帧坐标 |
| `kr3-desktop/sounds/files/` | ogg / mp3 音频 | 590 个 | 音乐、音效、语音 |
| `kr3-desktop/strings/` | 11 种语言字符串表（`.lua` 字节码） | 11 个 | 所有界面文本 |
| `kr3-desktop/icons/` | icon256.png | 1 个 | 窗口图标 |
| `all-desktop/fonts/` | ttf / otf 字体 | 22 个 | 界面字体 |
| `all-desktop/cursors/` | 鼠标指针 | 7 个 | 可选 |
| `all-desktop/shaders/` | 原引擎 bgfx 着色器 | — | **用不到**，Godot 不复用 |

**格式提醒**：`images/fullhd/*.lua` 和 `strings/*.lua` 都是 **LuaJIT 2.0 字节码**（文件头 `1B 4C 4A 01`），不是明文。用 `tools/.ljd` + `tools/atlas_extract.py` 解码。

### S2. 游戏运行时存档 — 本机 AppData

来源：你实际玩过的存档，**明文 Lua**，可直接用文本编辑器打开。

```text
%APPDATA%\kingdom_rush_origins\
├─ global.lua            首次启动时间
├─ settings.lua          画面 / 音量 / 语言
├─ slot_1.lua            存档槽 1（关卡进度、解锁内容、升级）
└─ steam_autocloud.vdf   Steam 云同步元数据
```

| 文件 | 能查到什么 | 本文用在哪 |
|---|---|---|
| `slot_1.lua` | `levels[n].stars`、`seen`（已解锁塔/敌人/教程）、`upgrades`、`difficulty`、`gems` | 第一关出现了哪些敌人、塔的真实 id、存档格式 |
| `settings.lua` | 分辨率、`locale`、`texture_size`、音量 | 选项界面字段、分辨率约定 |
| `global.lua` | 首次启动时间 | 无 |

完整结构见 [save-format.md](save-format.md)。

> 想看更多关卡的数据，就在游戏里玩几个关卡，然后重新打开 `slot_N.lua`。**这是确认波次/敌人构成最可靠的本地途径。**

### S3. 游戏内字符串表（由 S1 解码得到）

来源：`_assets/kr3-desktop/strings/zh-Hans.lua` 和 `en.lua`，各约 2100 个键，用 LJD 反编译后提取。

| 键前缀 | 内容 | 示例 |
|---|---|---|
| `LEVEL_<n>_TITLE` | 关卡名 | `LEVEL_1_TITLE` = 灰鸦港口 / Gray Ravens |
| `LEVEL_<n>_HEROIC` / `_IRON` / `_IRON_UNLOCK` | 英雄/钢铁模式说明与限制 | 钢铁 1 = 无弓兵\n无法师塔 |
| `TOWER_<T>_<n>_NAME` | 塔 1/2/3 级名称 | `TOWER_ROCK_THROWER_1_NAME` = 石环阵 |
| `ENEMY_<X>_NAME` / `_DESCRIPTION` | 敌人名/描述 | `ENEMY_GNOLL_GNAWER_NAME` = 豺狼人咬噬者 |
| `DIFFICULTY_SELECTION_*` | 难度名/描述 | 普通 = 不错的挑战！ |
| `MENU_*` / `CREDITS_*` | 菜单、制作人员 | 不存在（菜单文字是预烘焙图，见下） |

**注意**：菜单按钮文字（`MENU_START` 等）在原版里是**预烘焙图**（`main_menu_t_*_zh-Hans`），字符串表里没有对应键。所以 `build_strings.py` 对这几个键会提示缺失，需要手写或直接用图。

重新生成：见下方「S5 工具链」。

### S4. 图集索引（由 S1 解码得到）

来源：`_assets/kr3-desktop/images/fullhd/*.lua`，每个图集一个索引文件。

产出：`data/atlas/<atlas>.json`（17 个，共 15,995 条帧记录）和 `data/sequences/<atlas>.json`（动画分组）。

| 图集 | 帧数 | 页数 | 本文用在哪 |
|---|---:|---:|---|
| `screen_splash` | 18 | 1 | 启动画面 |
| `screen_slots` | 299 | 2 | 主菜单、存档槽 |
| `view_options` | 19 | 1 | 选项界面 |
| `screen_credits` | 5 | 1 | 制作人员 |
| `screen_map` | 817 | 5 | 世界地图、关卡选择 |
| `screen_map_animations` | 5402 | 5 | 地图动画（第一版未用） |
| `loading_elven_woods` | 1 | 1 | 加载背景 |
| `loading_common` | 4 | 1 | 加载进度条 |
| `go_stage01_bg` | 1 | 1 | 第一关背景 |
| `go_stage01` | 46 | 1 | 第一关场景 NPC |
| `gui_common` | 694 | 2 | 战斗 HUD、胜负、暂停 |
| `gui_tutorial` | 14 | 2 | 教程气泡 |
| `gui_notifications_common` | 68 | 1 | 通知、新敌人 |
| `go_towers` | 6315 | 3 | 塔、弹道、建塔点 |
| `go_enemies_elven_woods` | 918 | 1 | 第一关敌人（gnoll 系） |
| `go_enemies_common` | 1060 | 1 | ettin、twilight harasser |
| `go_decals` | 314 | 1 | 地面贴花（可选） |

每个图集的帧名、尺寸、图集页、trim 偏移，都在 `data/atlas/<atlas>.json` 里，**这是最终依据**。

### S5. 工具链 — `tools/`

只想把工程跑起来，用第一条命令就够了（只需要 Python）：

```bash
py -3 tools/setup_assets.py     # 复制图集页、音频、字体到 assets/，并核对是否齐全
```

下面这些工具用于从原版文件重新生成 `data/`，改数据时才需要：

| 工具 | 从哪读 | 产出什么 |
|---|---|---|
| `setup_assets.py` | `_assets/` 里的图集页、音频、字体 | `assets/atlas/`、`assets/audio/`、`assets/fonts/` |
| `atlas_extract.py` | `_assets/.../*.lua` + `*.png` | `data/atlas/*.json`、`assets/atlas/*.png` |
| `anim_split.py` | `data/atlas/*.json` | `data/sequences/*.json`、`tools/_previews/` |
| `build_strings.py` | `tools/_tmp/{zh,en}.lua` | `data/strings/*.json` |
| `copy_media.py` | `_assets/.../sounds`、`fonts` | `assets/audio/`、`assets/fonts/` |
| `layout_marker.py` | `assets/atlas/go_stage01_bg-1.png` + 你的点击 | `tools/_tmp/stage01_layout.json` |
| `make_mockups.py` | `data/atlas` + `assets/fonts` | `docs/images/*.png`（本文配图） |
| `gen_asset_appendix.py` | `data/atlas` | 本文附录 A |
| `verify_doc_refs.py` | 本文 + `data/` | 校验帧名/路径是否存在 |
| `verify_data.py` | `data/` | 校验 id/名称键/精灵组是否一致 |

重跑顺序（换机器或改了数据后）：

```bash
# 1. 图集
tools/.venv/Scripts/python tools/atlas_extract.py --atlas <atlas>... --copy-pages
tools/.venv/Scripts/python tools/anim_split.py --atlas <atlas> --gif

# 2. 文本
py -3 tools/.ljd/main.py -f _assets/kr3-desktop/strings/zh-Hans.lua -o tools/_tmp/zh.lua
py -3 tools/.ljd/main.py -f _assets/kr3-desktop/strings/en.lua -o tools/_tmp/en.lua
py -3 tools/build_strings.py

# 3. 校验
py -3 tools/verify_data.py
py -3 tools/verify_doc_refs.py

# 4. 刷新配图
tools/.venv/Scripts/python tools/make_mockups.py
```

### 数据可信度分级

本文每个值都标了可信度。**做的时候按这个判断哪些可以直接信、哪些要实测**。

| 级别 | 含义 | 典型内容 | 处理方式 |
|---|---|---|---|
| **A 原文** | 从 S1/S2/S3/S4 直接读出 | 所有名称、所有帧坐标、图集页、存档结构 | 直接用，不要改 |
| **B 实测** | 观察原版画面得出 | 初始金币/生命、塔伤害/射程、波次构成 | 缺，需要你进游戏确认 |
| **C 占位** | 我编的近似值 | 大部分数值、路径坐标、建塔点 | 能跑通即可，后期替换 |

`data/` 里带 `_placeholder: true` 或 `confidence: "low"` 的字段就是 B/C 级。

### 查不到的东西（资源包里确实没有）

这些**不在任何解包文件里**，只能靠实测或观察：

| 缺什么 | 为什么没有 | 怎么补 |
|---|---|---|
| 关卡路径 / 建塔点坐标 | 关卡布局存在引擎二进制里 | `tools/layout_marker.py` 手动标 |
| 波次表 | 同上 | 在游戏里数每一波的敌人 |
| 敌人 / 塔数值 | 同上 | 进游戏看塔面板、观察击杀耗时 |
| 初始金币 / 生命 | 同上 | 进第一关看屏幕 |
| 动画语义（哪段是 walk/attack/death） | 帧名只有序号 | 看 `tools/_previews/strips/**/*.gif` 人工标注 |
| `main_icons_*` 编号含义 | 帧名只有编号 | 看 `tools/_previews` 对照图 |
| `stage_thumbs_*` 与关卡编号对应 | 帧名只有序号 | 对照世界地图截图 |

### 外部参考（可选，用于交叉验证）

本站数据来自本机，网上资料只用于确认。**优先信本机数据**。

| 来源 | 用途 | 可信度 |
|---|---|---|
| [Kingdom Rush Wiki](https://kingdomrush.fandom.com/) | 敌人/塔数值、波次 | 中，玩家整理，可能有版本差异 |
| [Ironhide 官网](https://www.ironhidegames.com/) | 版本信息、平衡性更新 | 高，官方 |
| Steam 社区截图 | 界面布局对照 | 中，版本可能不同 |
| 本机 `slot_1.lua` | 实际进度、解锁内容 | **最高** |
| 本机解包资源 | 名称、美术、音频 | **最高** |

> 本机游戏版本：`kr3-desktop-6.4.46`（来自 `slot_1.lua` 的 `version_string`）。查网上资料时注意版本，老攻略可能对应旧版数值。

---

## 0. 技术选型与边界

| 项目 | 决定 |
|---|---|
| 引擎 | Godot 4.8（`project.godot` 已标记） |
| 脚本 | GDScript，强类型优先 |
| 渲染 | 2D，1920×1080，`canvas_items` + `keep` |
| 数据 | JSON，放在 `data/` |
| 图集 | 不切图，保留 2048 图集，用 `AtlasTexture.region` 取帧 |
| 动画 | 自研 `AtlasAnimator`，因为图集有 trim 偏移 |
| 素材 | `assets/` 是标准 Godot 素材根目录；只有从原版复制来的三个子目录被 git 忽略 |
| 原始资源 | `_assets/` 只作本地原料仓库，`.gdignore` + gitignore |
| 全局服务 | 5 个 Autoload：`DataDB` / `AtlasDB` / `SaveManager` / `Audio` / `ScreenRouter`；一局对战的状态只放在 `Level` 场景里（见第 3 节） |

**本文的范围到第一关为止（M1–M9）**。

**第一版不做**：完整升级树、难度切换、英雄系统、成就/图鉴/商店、其他关卡、剧情漫画、联网/内购。

---

## 1. 目录结构（标准 Godot 布局）

```text
OpenRush/
├─ project.godot
├─ icon.svg
├─ .gitignore
│
├─ assets/                    # ★ 标准 Godot 素材根目录
│  ├─ atlas/                  # 图集页 PNG（从 _assets 复制；gitignore）
│  ├─ audio/                  # 音乐/音效 ogg（gitignore）
│  ├─ fonts/                  # 字体 ttf/otf（gitignore）
│  └─ placeholder/            # 自绘/CC0 占位图（可提交）
│
├─ data/                      # 游戏数据，纯 JSON（可提交）
│  ├─ atlas/                  # 图集帧坐标元数据（工具生成）
│  ├─ sequences/              # 动画分组帧名（工具生成）
│  ├─ stages/stage01.json
│  ├─ waves/stage01.json
│  ├─ enemies/*.json
│  ├─ towers/*.json
│  ├─ map/campaign.json
│  └─ strings/zh-Hans.json
│
├─ scenes/                    # 场景与脚本同目录（Godot 推荐）
│  ├─ boot/
│  │  ├─ boot.tscn
│  │  └─ boot.gd
│  ├─ menu/
│  │  ├─ main_menu.tscn / .gd
│  │  ├─ save_slot.tscn / .gd
│  │  ├─ options_menu.tscn / .gd
│  │  └─ credits.tscn / .gd
│  ├─ map/
│  │  ├─ world_map.tscn / .gd
│  │  ├─ map_stage_node.tscn / .gd
│  │  └─ level_select_panel.tscn / .gd
│  ├─ level/
│  │  ├─ loading_screen.tscn / .gd
│  │  ├─ level.tscn / level_controller.gd
│  │  ├─ enemy.tscn / enemy.gd
│  │  ├─ tower.tscn / tower.gd
│  │  ├─ build_spot.gd          # 不需要场景文件，由 Level 用代码创建
│  │  ├─ projectile.tscn / projectile.gd
│  │  ├─ soldier.tscn / soldier.gd
│  │  ├─ path_route.gd
│  │  └─ wave_manager.gd
│  └─ ui/
│     ├─ hud.tscn / hud.gd
│     ├─ tower_build_menu.tscn / .gd
│     ├─ tower_info_panel.tscn / .gd
│     ├─ pause_menu.tscn / .gd
│     ├─ result_screen.tscn / .gd
│     └─ tutorial_controller.tscn / .gd
│
├─ scripts/                   # 跨场景的类
│  ├─ core/
│  │  ├─ atlas_frame.gd
│  │  └─ atlas_animator.gd
│  └─ util/
│     └─ debug_keys.gd
│
├─ autoload/                  # 全局单例
│  ├─ data_db.gd
│  ├─ atlas_db.gd
│  ├─ save_manager.gd
│  ├─ audio.gd
│  └─ screen_router.gd
│
├─ tools/                     # 开发工具（可提交）
│  ├─ README.md
│  ├─ atlas_extract.py
│  ├─ anim_split.py
│  ├─ copy_media.py
│  ├─ layout_marker.py
│  ├─ lua_table.py
│  ├─ requirements.txt
│  ├─ _previews/              # 联系表/GIF（gitignore）
│  └─ _tmp/                   # 反编译缓存（gitignore）
│
├─ docs/
│  ├─ asset-survey.md
│  └─ development-guide.md
│
└─ _assets/                   # 原始解包资源（.gdignore + gitignore）
```

### 为什么这么分

- `assets/` 就是 Godot 标准素材目录，不自造 `assets_local` 这种临时名字。
- 只有 `assets/atlas/`、`assets/audio/`、`assets/fonts/` 三处放原版文件，所以只忽略这三个子目录；将来你自己画的图放 `assets/placeholder/` 或 `assets/ui/`，可以正常提交。
- `data/` 是纯数据，和 `assets/` 分开：Godot 不会导入 JSON，调数值也不碰素材。
- `scenes/` 里场景和脚本同目录，改界面时不用来回跳。
- `scripts/core` 只放被多处复用的类；单场景逻辑留在同目录。
- `autoload/` 只放五个全局服务，不放业务逻辑。一局对战的金币、生命、波次都属于 `Level` 场景，关掉关卡就随之销毁。

---

## 2. 准备（M0，已完成）

### 2.1 项目设置

`project.godot` 已存在（Godot 4.8，Forward+）。在编辑器里确认：

| 设置项 | 值 |
|---|---|
| `display/window/size/viewport_width` | `1920` |
| `display/window/size/viewport_height` | `1080` |
| `display/window/stretch/mode` | `canvas_items` |
| `display/window/stretch/aspect` | `keep` |
| `rendering/textures/default_filters/use_nearest_mipmap_filter` | `false` |
| `application/run/main_scene` | `res://scenes/boot/boot.tscn`（M1 后设） |

> **当前 `project.godot` 和上表不一致的两项，先改掉再往下做**：视口宽高没有设置（默认是 1152×648，关卡代码里的屏幕中心 `(960, 540)` 会不对）；拉伸比例是 `expand`（要改成 `keep`，否则不同宽高比的窗口下界面会拉开，和 1920×1080 的坐标约定对不上）。

> `addons/godot_ai` 是编辑器辅助插件，不要接进游戏场景。

### 2.2 工具（已装好）

先取得素材：用 7-Zip 打开游戏安装目录下的 `Kingdom Rush Origins.exe`，把 `all-desktop` 和 `kr3-desktop` 解压到 `_assets/`，然后运行 `py -3 tools/setup_assets.py`。

下面这些只在需要重新生成 `data/` 时用到：

```bash
git clone https://gitlab.com/znixian/luajit-decompiler.git tools/.ljd
py -3 -m venv tools/.venv
tools/.venv/Scripts/python -m pip install -r tools/requirements.txt
```

### 2.3 已生成的数据

```text
assets/atlas/      30 张图集页（约 62MB，gitignore）
assets/audio/      58 个 ogg（gitignore）
assets/fonts/      5 个字体（gitignore）
data/atlas/        17 个图集的帧坐标 JSON（可提交）
data/sequences/    敌人/塔的动画分组（可提交）
```

> `data/atlas/*.json` 里每页的 `res_path` 必须指向 `res://assets/atlas/<页>.png`。如果看到 `assets_local` 字样，说明是旧版本工具生成的，按下面的命令重新生成。

重新生成：

```bash
tools/.venv/Scripts/python tools/atlas_extract.py --atlas screen_splash screen_slots \
  screen_map screen_map_animations view_options screen_credits loading_elven_woods \
  loading_common gui_common gui_tutorial gui_notifications_common go_stage01 \
  go_stage01_bg go_enemies_elven_woods go_enemies_common go_towers go_decals --copy-pages
tools/.venv/Scripts/python tools/anim_split.py --atlas go_enemies_elven_woods --gif
tools/.venv/Scripts/python tools/anim_split.py --atlas go_towers --list
py -3 tools/copy_media.py
```

### 2.4 帧字段含义

```json
{"name":"gnoll_gnawer_0003","page":"go_enemies_elven_woods-1.png",
 "x":1205,"y":6,"w":134,"h":95,
 "source_w":196,"source_h":152,"offset_x":19,"offset_y":52,"trimmed":true}
```

- `x/y/w/h` → `AtlasTexture.region`
- `source_w/source_h` → 原始画布，动画对齐用
- `offset_x/offset_y` → 裁剪掉的左/上边距
- 原版把裁剪帧贴回 `source_w×source_h` 画布的 `(offset_x, offset_y)`

### 2.5 真实数据来源（重要）

下面这些**不是猜的**，来自你本机安装的正版游戏：

| 数据 | 来源 | 可信度 |
|---|---|---|
| 关卡名、塔名、敌人名、难度描述 | `_assets/kr3-desktop/strings/{zh-Hans,en}.lua`（LuaJIT 字节码，LJD 反编译后提取） | **高，原文** |
| 存档结构、难度字段、已解锁内容 | `%APPDATA%\kingdom_rush_origins\slot_1.lua`（明文 Lua） | **高，原文** |
| 设置项、分辨率、语言 | 同目录 `settings.lua`（明文 Lua） | **高，原文** |
| 精灵帧、图集坐标 | `_assets/.../*.lua` 图集索引 | **高，原文** |
| 波次表、敌人/塔数值、路径、建塔点 | **资源包里没有** | 低，占位值 |

已确认的真实值（不要再猜）：

| 项目 | 真实值 |
|---|---|
| 第一关 | `LEVEL_1_TITLE` = **灰鸦港口 / Gray Ravens** |
| 第二关 | `LEVEL_2_TITLE` = **高桥 / The High Cross** |
| 第三关 | **瀑布小径 / Waterfalls Trail** |
| 第四关 | **红杉阻击战 / Redwood Stand** |
| 第五关 | **皇家庭园 / Royal Gardens** |
| 第六关 | **狮鹫驿站 / Gryphon Point** |
| 弓箭塔 1/2/3 级 | **猎人之树 / 看护者之树 / 看守者之树**（Hunter / Watcher / Sentinel Arbor） |
| 兵营 1/2/3 级 | **防御者兵营 / 看守者兵营 / 游侠兵营**（Defender / Warden / Ranger Barracks） |
| 法师塔 1/2/3 级 | **秘法师高台 / 奥术师高台 / 异能师高台**（Mystic / Arcanist / Eldritch Dais） |
| 第四类塔 1/2/3 级 | **石环阵 / 巨石环阵 / 石柱环阵**（Stone / Boulder / Menhir Circle） |
| 敌人 | 咬噬者 / 摧残者 / 纵火者 / 盗匪（Gnoll Gnawer/Blighter/Burner/Reaver）、鬣狗 Hyena、佩利顿鹰 Perython、豺狼人投石车 Gnoll Catapult、双头食人魔 Ettin、暮光骚扰者 Twilight Harasser |
| 难度描述 | 休闲「策略游戏新手！」/ 普通「不错的挑战！」/ 老兵「硬核级别！有风险！」 |
| 第一关钢铁模式限制 | 无弓兵、无法师塔 |

**关键修正**：第四类塔在原版里叫 **Rock Thrower（石环阵）**，不是通用「炮塔 Artillery」。它的数据键是 `TOWER_ROCK_THROWER_*`，存档升级键是 `rocks`。内部 id 用 `rock_thrower`，但**图集精灵组名仍是 `artillery_*`**，因为美术资源没改名。

这些值已经写进 `data/strings/*.json`、`data/towers/*.json`、`data/stages/stage01.json`、`data/map/campaign.json`，**代码里不要再硬编码名字**。

重新生成字符串：

```bash
py -3 tools/.ljd/main.py -f _assets/kr3-desktop/strings/zh-Hans.lua -o tools/_tmp/zh.lua
py -3 tools/.ljd/main.py -f _assets/kr3-desktop/strings/en.lua -o tools/_tmp/en.lua
py -3 tools/build_strings.py
```

存档格式详见 [save-format.md](save-format.md)。

---

## 3. 全局架构

### 3.1 谁负责什么

```text
场景流程   Boot → MainMenu → WorldMap → LoadingScreen → Level ──→ WorldMap
                                                    └─→ 暂停菜单 / 结算界面（都是 Level 内部的界面）

全局服务（Autoload，5 个，游戏运行期间一直在）     Level 场景内部（一局对战，离开即销毁）
  DataDB        读 data/*.json                       LevelController    金币、生命、胜负、建塔/升级/出售、点击分发
  AtlasDB       读 data/atlas/*.json                 WaveManager        按波次表出敌人，判断「这一波清完了」
  SaveManager   存档槽、设置                         Enemy / Soldier    沿路径走、被拦、受伤、死亡
  Audio         音乐、音效、音量                     Tower / Projectile 在射程内选目标、发射弹道
  ScreenRouter  切换场景、传参                       HUD、建塔菜单、塔面板、暂停、结算：只显示和转发操作
```

### 3.2 五条约定

后面的代码都遵守这五条。自己写新功能时也照这个来。

1. **一局对战的状态只有一个主人。** 金币、生命、波次进度只存在 `Level` 场景里，不放进 Autoload。这样关卡场景可以单独运行和调试（编辑器里打开 `level.tscn` 按 F6，不经过菜单，默认加载第一关），换关卡、重开时也不用担心上一局的状态残留。波次、敌人、塔之间的通知都用**场景内部的信号**，从发出者直接连到 `Level`。
2. **数据只从 `DataDB` / `AtlasDB` 取。** 脚本里不直接读 JSON，不硬编码名称和帧名。特别是动画帧名：`go_towers.json` 有 6315 帧，不能每个塔实例都解析一遍，统一走 `DataDB.sequence(atlas, group)`（内部有缓存）。
3. **`setup()` 只存参数，用到子节点的初始化写在 `_ready()`。** `@onready` 变量在节点进入场景树之后才有值，`global_position` 也要有父节点才准确。所以固定的调用顺序是：`instantiate()` → `setup(参数)` → `add_child()`。反过来的写法（先 `setup` 里就用子节点）会报空对象错误。
4. **界面和逻辑是单向的。** 界面节点读 `Level` 的状态来显示，调用 `Level` 的方法（或发出信号）来改变状态；`Level` 不去操作界面的内部节点。
5. **帧的透明边在 `AtlasDB` 里补回来。** 原版图集把每帧四周的透明边裁掉了。`AtlasDB.get_frame()` 返回的 `AtlasFrame.texture` 用 `AtlasTexture.margin` 把边补回去，所以它的尺寸和位置就是原版画布的：界面控件直接用这个 texture；`Sprite2D` 把 `offset` 设成 `AtlasFrame.foot_offset`，画布底边中点就落在节点原点（角色的脚底）。不需要再手工计算偏移。

### 3.3 Autoload 注册

`项目 → 项目设置 → 全局 → 自动加载`，按顺序添加（`Audio` 启动时要读 `SaveManager` 的音量设置，所以排在它后面）：

| Name | Path | 职责 |
|---|---|---|
| `DataDB` | `res://autoload/data_db.gd` | 读 `data/` 下的 JSON，带缓存 |
| `AtlasDB` | `res://autoload/atlas_db.gd` | 读 `data/atlas/`，产出 `AtlasFrame` |
| `SaveManager` | `res://autoload/save_manager.gd` | 存档槽、当前槽、设置 |
| `Audio` | `res://autoload/audio.gd` | 音乐、音效池、音量（自动创建 Music / SFX 总线） |
| `ScreenRouter` | `res://autoload/screen_router.gd` | 场景切换，进关卡时传递参数 |

> 先在编辑器里打开一次工程再运行。`class_name` 声明的类（`AtlasFrame`、`Enemy` 等）要靠编辑器打开工程时登记，命令行第一次直接运行会报「找不到类型」。

### 3.4 `autoload/data_db.gd`

```gdscript
extends Node

## 读取 res://data 下的 JSON。游戏脚本只通过这里取数据，不自己读文件。

const DATA_ROOT := "res://data"
const LANGUAGE := "zh-Hans"

var _cache: Dictionary = {}   # "stages/stage01" -> Dictionary
var _groups: Dictionary = {}  # 动画图集名 -> {组名: 帧名数组}，第一次用到时才加载

func _ready() -> void:
	for sub in ["stages", "waves", "enemies", "towers", "map", "strings"]:
		var dir: String = DATA_ROOT + "/" + sub
		if not DirAccess.dir_exists_absolute(dir):
			continue
		for file in DirAccess.get_files_at(dir):
			if file.ends_with(".json"):
				_cache[sub + "/" + file.get_basename()] = _read_json(dir + "/" + file)

func _read_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		push_error("DataDB: missing " + path)
		return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not parsed is Dictionary:
		push_error("DataDB: bad json " + path)
		return {}
	return parsed

func _fetch(key: String) -> Dictionary:
	var data: Dictionary = _cache.get(key, {})
	if data.is_empty():
		push_error("DataDB: no data for '%s'" % key)
	return data

func stage(id: String) -> Dictionary:
	return _fetch("stages/" + id)

func waves(id: String) -> Dictionary:
	return _fetch("waves/" + id)

func enemy(id: String) -> Dictionary:
	return _fetch("enemies/" + id)

func tower(id: String) -> Dictionary:
	return _fetch("towers/" + id)

## 所有塔的 id，按文件名排序：archer / barracks / mage / rock_thrower
func tower_ids() -> Array:
	var out: Array = []
	for key in _cache:
		if key.begins_with("towers/"):
			out.append(key.trim_prefix("towers/"))
	out.sort()
	return out

func campaign() -> Dictionary:
	return _fetch("map/campaign")

func text(key: String) -> String:
	var strings: Dictionary = _cache.get("strings/" + LANGUAGE, {})
	return str(strings.get(key, key))

## 某个动画组的帧名（有序）。单帧资源（如 arrow）不在 groups 里，按帧名返回。
func sequence(atlas: String, group: String) -> Array[String]:
	var groups: Dictionary = _groups.get(atlas, {})
	if groups.is_empty():
		var data := _read_json(DATA_ROOT + "/sequences/" + atlas + ".json")
		for g in data.get("groups", {}):
			groups[g] = data["groups"][g]["frames"]
		_groups[atlas] = groups
	var frames: Array = groups.get(group, [])
	if frames.is_empty() and AtlasDB.has_frame(atlas, group):
		frames = [group]
	var out: Array[String] = []
	for f in frames:
		out.append(str(f))
	return out
```

### 3.5 `scripts/core/atlas_frame.gd`

```gdscript
class_name AtlasFrame
extends RefCounted

## 图集里的一帧。texture 已经用 AtlasTexture.margin 把裁掉的透明边补回来，
## 所以它的尺寸和位置就是原版画布的，可以直接交给 UI 控件。

var texture: AtlasTexture
var size: Vector2            # 原始画布 source_w x source_h
var foot_offset: Vector2     # 赋给 Sprite2D.offset：让画布底边中点落在节点原点（脚底）
```

### 3.6 `autoload/atlas_db.gd`

```gdscript
extends Node

## 读取 data/atlas/*.json，按「图集名 + 帧名」产出 AtlasFrame。

const META_ROOT := "res://data/atlas"

var _frames: Dictionary = {}     # atlas -> {帧名: 帧数据}
var _pages: Dictionary = {}      # atlas -> {页文件名: res 路径}
var _textures: Dictionary = {}   # 页文件名 -> Texture2D
var _cache: Dictionary = {}      # "atlas/帧名" -> AtlasFrame

func _ready() -> void:
	for file in DirAccess.get_files_at(META_ROOT):
		if not file.ends_with(".json"):
			continue
		var atlas := file.get_basename()
		var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(META_ROOT + "/" + file))
		if not data is Dictionary:
			push_error("AtlasDB: bad json " + file)
			continue
		var by_name := {}
		for f in data["frames"]:
			by_name[f["name"]] = f
		_frames[atlas] = by_name
		var pages := {}
		for p in data["pages"]:
			pages[p["name"]] = p["res_path"]
		_pages[atlas] = pages

func has_frame(atlas: String, frame_name: String) -> bool:
	return _frames.has(atlas) and _frames[atlas].has(frame_name)

func get_frame(atlas: String, frame_name: String) -> AtlasFrame:
	var key := atlas + "/" + frame_name
	if _cache.has(key):
		return _cache[key]
	if not has_frame(atlas, frame_name):
		push_error("AtlasDB: missing frame %s/%s" % [atlas, frame_name])
		return null

	var f: Dictionary = _frames[atlas][frame_name]
	var page: String = f["page"]
	var tex: Texture2D = _textures.get(page)
	if tex == null:
		tex = load(_pages[atlas][page])
		_textures[page] = tex

	var w := float(f["w"])
	var h := float(f["h"])
	var canvas := Vector2(f["source_w"], f["source_h"])

	var at := AtlasTexture.new()
	at.atlas = tex
	at.region = Rect2(f["x"], f["y"], w, h)
	# 把裁掉的透明边补回来：margin.position 是左/上裁掉的量，margin.size 是总共裁掉的量
	at.margin = Rect2(f["offset_x"], f["offset_y"], canvas.x - w, canvas.y - h)
	at.filter_clip = true

	var out := AtlasFrame.new()
	out.texture = at
	out.size = canvas
	out.foot_offset = Vector2(0, -canvas.y / 2.0)
	_cache[key] = out
	return out

func get_animation_frames(atlas: String, names: Array) -> Array[AtlasFrame]:
	var out: Array[AtlasFrame] = []
	for n in names:
		var f := get_frame(atlas, n)
		if f != null:
			out.append(f)
	return out

## 把帧赋给节点。TextureButton 赋给正常态；TextureRect 直接贴；Sprite2D 脚底对齐节点原点。
func apply_to(node: CanvasItem, atlas: String, frame_name: String) -> AtlasFrame:
	var f := get_frame(atlas, frame_name)
	if f == null:
		return null
	if node is TextureButton:
		node.texture_normal = f.texture
	elif node is TextureRect:
		node.texture = f.texture
	elif node is Sprite2D:
		node.texture = f.texture
		node.offset = f.foot_offset
	return f
```

### 3.7 `scripts/core/atlas_animator.gd`

播放「一组帧名」组成的动画。敌人、塔的射手、士兵都用它。

```gdscript
class_name AtlasAnimator
extends Node2D

## 播放「一组帧名」组成的动画。节点原点 = 画布底边中点（角色脚底）。

signal finished              # 非循环动画播完最后一帧时发出一次

@export var atlas_name: String = ""
@export var fps: float = 12.0
@export var flip_h: bool = false:
	set(value):
		flip_h = value
		if not _frames.is_empty():
			_apply()

var animations: Dictionary = {}     # 动画名 -> 帧名数组，如 {"walk": ["gnoll_gnawer_0001", ...]}
var current: String = ""
var playing := false

var _frames: Array[AtlasFrame] = []
var _index := 0
var _clock := 0.0
var _loop := true
var _anchor := Vector2.ZERO     # 所有动画共用的高度，保证切换动画时不跳动

@onready var sprite: Sprite2D = $Sprite2D

## anims: 动画名 -> 帧名数组。必须在节点进入场景树之后调用。
func setup(anims: Dictionary, initial: String, anim_fps: float = 12.0) -> void:
	animations = anims
	fps = anim_fps
	var max_height := 0.0
	for names in animations.values():
		for n in names:
			var f := AtlasDB.get_frame(atlas_name, n)
			if f != null:
				max_height = maxf(max_height, f.size.y)
	_anchor = Vector2(0, -max_height / 2.0)
	play(initial, true)

func play(anim: String, should_loop: bool = true) -> void:
	if not animations.has(anim):
		push_warning("AtlasAnimator: no anim '%s'" % anim)
		return
	if current == anim and playing:
		return
	current = anim
	_loop = should_loop
	_index = 0
	_clock = 0.0
	_frames = AtlasDB.get_animation_frames(atlas_name, animations[anim])
	playing = not _frames.is_empty()
	if playing:
		_apply()

func _process(delta: float) -> void:
	if not playing:
		return
	_clock += delta
	var step := 1.0 / maxf(fps, 1.0)
	while _clock >= step and playing:
		_clock -= step
		_index += 1
		if _index >= _frames.size():
			if _loop:
				_index = 0
			else:
				_index = _frames.size() - 1
				playing = false
				_apply()
				finished.emit()
				return
		_apply()

func _apply() -> void:
	var f := _frames[_index]
	sprite.texture = f.texture
	sprite.flip_h = flip_h
	sprite.offset = _anchor
```

用它的节点固定是三层：

```text
持有者（Enemy / Soldier / Tower 里的 Shooter）
└─ AtlasAnimator (Node2D, script = atlas_animator.gd)
   └─ Sprite2D
```

调用方法：`setup(动画表, 初始动画, 帧率)`。动画表的格式是 `{动画名: [帧名, ...]}`，帧名从 `DataDB.sequence()` 取，再用 `slice()` 截出区间。非循环动画播完会发出一次 `finished` 信号（敌人死亡后用它来销毁节点）。

### 3.8 `autoload/audio.gd`

```gdscript
extends Node

## 音乐走 Music 总线，音效走 SFX 总线（启动时自动创建，不用手动建 bus layout）。

const AUDIO_ROOT := "res://assets/audio/"
const SFX_POOL_SIZE := 8

var _music: AudioStreamPlayer
var _sfx: Array[AudioStreamPlayer] = []
var _sfx_next := 0
var _cache: Dictionary = {}     # 文件名 -> AudioStream

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS     # 暂停游戏时音乐不中断
	_ensure_bus("Music")
	_ensure_bus("SFX")
	_music = AudioStreamPlayer.new()
	_music.bus = "Music"
	add_child(_music)
	for i in SFX_POOL_SIZE:
		var p := AudioStreamPlayer.new()
		p.bus = "SFX"
		add_child(p)
		_sfx.append(p)
	var settings: Dictionary = SaveManager.settings()
	set_music_volume(float(settings.get("music", 1.0)))
	set_sfx_volume(float(settings.get("sfx", 1.0)))

func play_music(file: String, loop := true) -> void:
	var stream := _stream(file)
	if stream == null:
		return
	if stream is AudioStreamOggVorbis:
		stream.loop = loop
	if _music.stream == stream and _music.playing:
		return                          # 同一首曲子接着播，不从头开始
	_music.stream = stream
	_music.play()

func stop_music() -> void:
	_music.stop()

func play_sfx(file: String) -> void:
	var stream := _stream(file)
	if stream == null:
		return
	var p := _sfx[_sfx_next]
	_sfx_next = (_sfx_next + 1) % _sfx.size()
	p.stream = stream
	p.play()

## 0.0 ~ 1.0，0 表示静音
func set_music_volume(linear: float) -> void:
	_set_bus_volume("Music", linear)

func set_sfx_volume(linear: float) -> void:
	_set_bus_volume("SFX", linear)

func _set_bus_volume(bus: String, linear: float) -> void:
	var idx := AudioServer.get_bus_index(bus)
	AudioServer.set_bus_volume_db(idx, linear_to_db(maxf(linear, 0.0001)))
	AudioServer.set_bus_mute(idx, linear <= 0.001)

func _ensure_bus(bus: String) -> void:
	if AudioServer.get_bus_index(bus) != -1:
		return
	AudioServer.add_bus()
	AudioServer.set_bus_name(AudioServer.bus_count - 1, bus)

func _stream(file: String) -> AudioStream:
	if not _cache.has(file):
		var path := AUDIO_ROOT + file
		if not ResourceLoader.exists(path):
			push_error("Audio: missing " + path)
			return null
		_cache[file] = load(path)
	return _cache[file]
```

### 3.9 `autoload/save_manager.gd`

```gdscript
extends Node

## 存档槽在 user://saves/slot_N.json，音量等设置在 user://settings.json。

const SAVE_DIR := "user://saves"
const SETTINGS_PATH := "user://settings.json"
const SLOT_COUNT := 3
const DEFAULT_SETTINGS := {"music": 1.0, "sfx": 1.0}

var current_slot := 0          # 0 = 还没有选择存档槽

func slot_path(slot: int) -> String:
	return SAVE_DIR + "/slot_%d.json" % slot

func has_slot(slot: int) -> bool:
	return FileAccess.file_exists(slot_path(slot))

## 打开一个存档槽：没有就新建。之后本局的一切读写都针对 current_slot。
func open_slot(slot: int) -> Dictionary:
	current_slot = slot
	if has_slot(slot):
		return read_slot(slot)
	return new_slot(slot)

func new_slot(slot: int) -> Dictionary:
	var data := {
		"version": 1,
		"slot": slot,
		"created_at": Time.get_datetime_string_from_system(),
		"stages": {},        # 关卡 id -> {"completed": true, "stars": n}
		"stars": 0,          # 全部关卡星星总和
	}
	write_slot(slot, data)
	return data

func read_slot(slot: int) -> Dictionary:
	if not has_slot(slot):
		return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(slot_path(slot)))
	return parsed if parsed is Dictionary else {}

func write_slot(slot: int, data: Dictionary) -> void:
	DirAccess.make_dir_recursive_absolute(SAVE_DIR)
	data["updated_at"] = Time.get_datetime_string_from_system()
	var f := FileAccess.open(slot_path(slot), FileAccess.WRITE)
	if f == null:
		push_error("SaveManager: cannot write " + slot_path(slot))
		return
	f.store_string(JSON.stringify(data, "\t"))
	f.close()

func delete_slot(slot: int) -> void:
	if has_slot(slot):
		DirAccess.remove_absolute(slot_path(slot))

## 某个关卡的最好成绩；没打过返回 0
func stage_stars(stage_id: String) -> int:
	var stages: Dictionary = read_slot(current_slot).get("stages", {})
	return int(stages.get(stage_id, {}).get("stars", 0))

func has_stage(stage_id: String) -> bool:
	return stage_stars(stage_id) > 0

## 通关后记录成绩，只保留更好的星星数
func record_win(stage_id: String, stars: int) -> void:
	if current_slot == 0:
		return
	var data := read_slot(current_slot)
	var stages: Dictionary = data.get("stages", {})
	stages[stage_id] = {"completed": true, "stars": maxi(stars, stage_stars(stage_id))}
	var total := 0
	for entry in stages.values():
		total += int(entry["stars"])
	data["stages"] = stages
	data["stars"] = total
	write_slot(current_slot, data)

func settings() -> Dictionary:
	var out: Dictionary = DEFAULT_SETTINGS.duplicate()
	var parsed: Variant = null
	if FileAccess.file_exists(SETTINGS_PATH):
		parsed = JSON.parse_string(FileAccess.get_file_as_string(SETTINGS_PATH))
	if parsed is Dictionary:
		out.merge(parsed)
	return out

func write_settings(data: Dictionary) -> void:
	var f := FileAccess.open(SETTINGS_PATH, FileAccess.WRITE)
	f.store_string(JSON.stringify(data, "\t"))
	f.close()
```

### 3.10 `autoload/screen_router.gd`

```gdscript
extends Node

## 场景切换。进关卡时把参数放在这里，Loading 和 Level 场景自己来取。

var pending_stage_id := ""
var pending_slot := 0

func goto(path: String) -> void:
	get_tree().paused = false        # 从暂停菜单或结算界面离开时恢复游戏
	get_tree().change_scene_to_file(path)

func goto_boot() -> void:
	goto("res://scenes/boot/boot.tscn")

func goto_main_menu() -> void:
	goto("res://scenes/menu/main_menu.tscn")

func goto_options() -> void:
	goto("res://scenes/menu/options_menu.tscn")

func goto_credits() -> void:
	goto("res://scenes/menu/credits.tscn")

func goto_world_map() -> void:
	goto("res://scenes/map/world_map.tscn")

func goto_level(stage_id: String, slot: int) -> void:
	pending_stage_id = stage_id
	pending_slot = slot
	goto("res://scenes/level/loading_screen.tscn")
```

---

## 4. 实现顺序

| 阶段 | 内容 | 验收 |
|---|---|---|
| M1 | Autoload + Boot/Splash | 启动看到 Logo，2.5 秒进主菜单 |
| M2 | 主菜单 → 选项 → 制作人员 | 三个界面互通，设置能存 |
| M3 | 存档槽 + 世界地图 + 关卡选择 + 加载 | 新游戏 → 地图 → 选第一关 → 加载 |
| M4 | 第一关外壳：背景/路径/建塔点/HUD | 背景、红线、旗子、金币/生命正确 |
| M5 | 敌人行走 + 扣命 + 波次 | 不建塔能跑完 6 波并失败 |
| M6 | 建塔/射击/击杀/金币/升级/出售 | 猎人之树能杀死敌人 |
| M7 | 兵营阻挡 + 士兵 | 兵营能拦路 |
| M8 | 胜利/失败/暂停/存档 | 第一关可通关并保存星星 |
| M9 | 教程/通知/音效 | 有提示、有声音 |

**顺序原则**：先把敌人跑完并失败（M5），再做塔（M6）。不要反过来。

成就、图鉴、商店、英雄和其他关卡不在本文范围内。

---

## 5. 逐界面实现

> 每个界面给出：效果示意 → 节点树 → 资源清单（帧名 + 路径）→ 步骤 → 验收。
> 帧名都来自 `data/atlas/<atlas>.json`，路径都是 `res://` 路径，可直接复制。

### 5.0 资源路径速查

| 用途 | Godot 路径 |
|---|---|
| 图集页 | `res://assets/atlas/<page>.png` |
| 帧坐标 | `res://data/atlas/<atlas>.json` |
| 动画分组 | `res://data/sequences/<atlas>.json` |
| 音乐/音效 | `res://assets/audio/<file>.ogg` |
| 字体 | `res://assets/fonts/<file>.ttf` |
| 关卡数据 | `res://data/stages/stage01.json` |

代码里取帧统一写：

```gdscript
var f := AtlasDB.get_frame("screen_splash", "logo_image")
texture_rect.texture = f.texture
```

### 5.0.1 「资源清单」表格怎么读

每个界面下面都有一张资源清单表，四列含义如下：

| 列名 | 含义 | 怎么用 |
|---|---|---|
| **用途** | 这个帧在界面上干什么 | 告诉你该放到哪个节点 |
| **atlas** | 图集名，对应 `data/atlas/<atlas>.json` 的文件名，也是 `AtlasDB.get_frame()` 的第一个参数 | 直接抄进代码 |
| **帧名** | 图集里这一帧的名字，是 `AtlasDB.get_frame()` 的第二个参数 | 直接抄进代码 |
| **尺寸** | 该帧 **裁剪后** 的像素宽×高（即 `AtlasTexture.region` 的 `w×h`） | 用来定 `custom_minimum_size` / 布局 |

#### atlas 是什么

一张 `2048×2048` 的 PNG 里密密麻麻排了几百上千个小图，这张大图叫**图集（atlas）**。`atlas` 列写的就是**哪一张图集**。

举个例子：`atlas = screen_slots` 表示这帧在 `assets/atlas/screen_slots-1.png` 或 `screen_slots-2.png` 里（具体哪一页由 `data/atlas/screen_slots.json` 的 `page` 字段决定，一个图集可能有多页）。

为什么用图集而不是一张张小图：

- 一次绘制调用画完整个界面，性能好；
- 原版资源就是这么打包的，拆图反而要额外工作；
- 帧坐标是数据，可以随时改，不用重新切图。

#### 帧名是什么

帧名就是图集里那一小块的**唯一标识**，是原版打包时定的名字。命名不完全统一，常见的几类：

| 形态 | 例子 | 含义 |
|---|---|---|
| 单纯名字 | `main_menu_bg` | 单个静态帧 |
| 名字 + 4 位序号 | `victoryStars_0025` | 动画的一帧，序号决定播放顺序 |
| 名字 + `_0001..0005` | `archer_towers_0001..0005` | 一个小动画 / 一组状态 |
| 带 `_notxt` | `options_bg_notxt` | 底图，文字要另外渲染 |
| 带 `_normal` / `_hover` / `_down` | `main_menu_start_normal` | 按钮的三种状态 |
| 带 `_disabled` | `main_icons_0100_disabled` | 禁用态 |
| 带 `_zh-Hans` | `main_menu_t_start_normal_zh-Hans` | 已烤进图里的简体中文文字 |
| 带 `-1` / `-2` | `go_towers-1.png` | 这是**图集页**编号，不是帧名 |

本文表里的写法约定：

| 写法 | 意思 |
|---|---|
| `gnoll_gnawer_0003` | 精确的一帧 |
| `victoryStars_0001..0054` | 从 1 到 54 的连续帧（动画） |
| `archer_shooter_*` | 这个前缀下的所有帧（一整组动画） |
| `main_menu_start_normal` / `main_menu_start_down` | 两个并列的帧，通常对应两个按钮状态 |
| `（5 帧）` | 这一组的帧数，不是尺寸 |

#### 尺寸是什么

`尺寸` 是这帧**在图集里实际占的像素**，也就是裁剪后的 `w×h`。

**注意**：它不等于这帧的"原始画布"。原版为了省空间会把透明边裁掉，所以有**两个尺寸**，`data/atlas/<atlas>.json` 里分别叫：

| JSON 字段 | 含义 | 例子（`main_menu_start_normal`） |
|---|---|---|
| `w` / `h` | 裁剪后实际占的像素 | **231×115** ← 表里写的是这个 |
| `source_w` / `source_h` | 原始画布（未裁剪） | 237×117 |

两个数不一样就说明这帧被裁过（`trimmed: true`），此时还有 `offset_x` / `offset_y` 记着左边和上边各裁掉了多少像素。

**为什么重要**：直接把这帧贴到 `Sprite2D`，角色会偏移，因为 `Sprite2D` 默认按纹理中心对齐，而纹理已经是裁剪后的。`AtlasDB.get_frame()` 返回的 `AtlasFrame.texture` 已经把裁掉的透明边补回来了（`AtlasTexture.margin`），所以它的尺寸就是原始画布：界面控件（`TextureRect`、`TextureButton`）直接用这个 texture，位置就是原版画布里的位置；`Sprite2D` 另外把 `offset` 设成 `AtlasFrame.foot_offset`，让画布底边中点落在节点原点。

```gdscript
var f := AtlasDB.get_frame("screen_slots", "main_menu_start_normal")
# f.size        = Vector2(237, 117)   ← 原始画布，也是 f.texture 的尺寸
# f.foot_offset = Vector2(0, -58.5)   ← 让画布底边中点落在节点原点
sprite.texture = f.texture
sprite.offset = f.foot_offset   # Sprite2D 需要这一行；界面控件不需要
```

详见 3.5 `AtlasFrame` 和 3.6 `AtlasDB`。

**尺寸用在哪**

| 场景 | 用法 |
|---|---|
| `TextureRect`（UI） | `custom_minimum_size = Vector2(w, h)` |
| `Sprite2D`（游戏对象） | `offset` 设为 `AtlasFrame.foot_offset`（脚底对齐节点原点） |
| 布局参考 | 按尺寸排节点、算间距 |

#### 完整例子

以主菜单的"开始"按钮为例：

| 用途 | atlas | 帧名 | 尺寸 |
|---|---|---|---|
| 开始 正常/按下 | `screen_slots` | `main_menu_start_normal` / `main_menu_start_down` | 231×115 / 228×109 |

读法：

```text
这个帧用来做"开始"按钮的底图。
它在 screen_slots 这个图集里。
正常态帧名叫 main_menu_start_normal，裁剪后 231×115。
按下态帧名叫 main_menu_start_down，裁剪后 228×109（比正常态矮 6px，是按下效果）。
```

代码：

```gdscript
var normal := AtlasDB.get_frame("screen_slots", "main_menu_start_normal")
var down := AtlasDB.get_frame("screen_slots", "main_menu_start_down")

var btn := TextureButton.new()
btn.texture_normal = normal.texture
btn.texture_pressed = down.texture
```

想确认某个帧到底长什么样，查 `data/atlas/<atlas>.json`，或跑：

```bash
tools/.venv/Scripts/python tools/anim_split.py --atlas screen_slots --group main_menu_start --cell 200
```

---

### 5.1 Boot / Splash（M1）

**效果**

```text
┌────────────────────────────────────────────┐
│                                            │
│         [IRONHIDE 橙色鸟 Logo]             │
│         [IRONHIDE GAME STUDIO 文字]        │
│                                            │
│                  (黑底)                    │
└────────────────────────────────────────────┘
   2.5 秒后自动进入主菜单；任意键/点击可跳过
```


![01-boot](images/01-boot.png)

> 上图由 `tools/make_mockups.py` 用原版图集帧 + 字体按本文坐标拼成，**是照着做应该得到的效果**。改布局后重跑该脚本即可更新。

**节点树**

> 代码里用 `%LogoImage` 这种写法取节点，对应节点必须勾选「作为唯一名称访问」（节点名右键菜单）。

```text
Boot (Control, anchors full rect)
├─ Bg (ColorRect)             color = Color(0,0,0)
├─ Center (CenterContainer)    全屏
│  └─ Row (HBoxContainer)
│     ├─ LogoImage (TextureRect)   ← 勾选「作为唯一名称访问」
│     └─ LogoText (TextureRect)    ← 勾选「作为唯一名称访问」
└─ Timer (Timer)               ← 勾选「作为唯一名称访问」
```

**资源清单**

| 节点/用途 | atlas | 帧名 | 尺寸（裁剪后） | 页 |
|---|---|---|---|---|
| Logo 橙色鸟 | `screen_splash` | `logo_image` | 303×282 | `screen_splash-1.png` |
| Logo 文字 | `screen_splash` | `logo_text` | 626×268 | `screen_splash-1.png` |
| 闪光（可选） | `screen_splash` | `logo_image_shine_0001/0003/0005…` | 213×126 等 | `screen_splash-1.png` |
| 进入音效 | — | `GUITransitionOpen.ogg` | — | `assets/audio/` |

**步骤**

1. 新建 `scenes/boot/boot.tscn`，根 `Control`，Layout → Full Rect。
2. 加 `ColorRect`，颜色黑，Full Rect。
3. 加 `CenterContainer`（Full Rect），里面放 `HBoxContainer`。
4. 在 HBox 里放两个 `TextureRect`：`logo_image`、`logo_text`。用 `@onready` + `AtlasDB.get_frame(...)` 赋值，`stretch_mode = KEEP_ASPECT_CENTERED`。
5. 加 `Timer`，`wait_time=2.5`，`one_shot=true`，`timeout` 连 `_on_timeout`。
6. `_ready()` 里：`Timer.start()`；`Audio.play_music` 可选（按原版 splash 无音乐）。
7. `_on_timeout()` 与 `_unhandled_input`（任意键/鼠标按下）都调用 `_go()`。
8. `_go()`：`Audio.play_sfx("GUITransitionOpen.ogg")`，`ScreenRouter.goto_main_menu()`。加 `_done` 布尔防重复。
9. 项目设置 `application/run/main_scene = res://scenes/boot/boot.tscn`。

**`scenes/boot/boot.gd`**

```gdscript
extends Control

@onready var logo_image: TextureRect = %LogoImage
@onready var logo_text: TextureRect = %LogoText
@onready var timer: Timer = %Timer

var _done := false

func _ready() -> void:
    var a := AtlasDB.get_frame("screen_splash", "logo_image")
    var b := AtlasDB.get_frame("screen_splash", "logo_text")
    if a: logo_image.texture = a.texture
    if b: logo_text.texture = b.texture
    timer.timeout.connect(_go)
    timer.start(2.5)

func _unhandled_input(event: InputEvent) -> void:
    if event.is_pressed():
        _go()

func _go() -> void:
    if _done:
        return
    _done = true
    Audio.play_sfx("GUITransitionOpen.ogg")
    ScreenRouter.goto_main_menu()
```

**验收**：启动看到 Logo；2.5 秒或点击后进主菜单；无报错。

---

### 5.2 主菜单（M2）

**效果**

```text
┌──────────────────────────────────────────────────────────┐
│  [KINGDOM RUSH ORIGINS 大标题在背景图里]                  │
│                                                          │
│           ┌──────────────┐                               │
│           │   开 始      │  ← main_menu_start_*          │
│           ├──────────────┤                               │
│           │   选 项      │                               │
│           ├──────────────┤                               │
│           │ 制作人员     │                               │
│           ├──────────────┤                               │
│           │   退 出      │                               │
│           └──────────────┘                               │
│                                                          │
│   [存档槽 1]  [存档槽 2]  [存档槽 3]   ← 右下               │
└──────────────────────────────────────────────────────────┘
```


![02-main-menu](images/02-main-menu.png)

> 上图由 `tools/make_mockups.py` 用原版图集帧 + 字体按本文坐标拼成，**是照着做应该得到的效果**。改布局后重跑该脚本即可更新。

**节点树**

```text
MainMenu (Control, full rect)
├─ Background (TextureRect)        main_menu_bg (1920x1080)
├─ MenuButtons (VBoxContainer)     左侧/中左
│  ├─ StartBtn (TextureButton)
│  ├─ OptionsBtn (TextureButton)
│  ├─ CreditsBtn (TextureButton)
│  └─ QuitBtn (TextureButton)
├─ Slots (HBoxContainer)           右下
│  ├─ Slot1 (SaveSlot)
│  ├─ Slot2 (SaveSlot)
│  └─ Slot3 (SaveSlot)
└─ ConfirmDialog (Control, hidden) homeMenu_confirm_menu_0001
```

**资源清单**

| 用途 | atlas | 帧名 | 尺寸 |
|---|---|---|---|
| 背景（含 Logo） | `screen_slots` | `main_menu_bg` | 1920×1080 |
| 中文副标题（可选） | `screen_slots` | `main_menu_subtitle_cn` | 371×60 |
| 开始 正常/按下 | `screen_slots` | `main_menu_start_normal` / `main_menu_start_down` | 231×115 / 228×109 |
| 选项 正常/按下 | `screen_slots` | `main_menu_options_normal` / `main_menu_options_down` | 219×107 / 217×100 |
| 制作人员 正常/按下 | `screen_slots` | `main_menu_credits_normal` / `main_menu_credits_down` | 196×85 / 191×80 |
| 退出 正常/按下 | `screen_slots` | `main_menu_quit_normal` / `main_menu_quit_down` | 171×70 / 169×63 |
| 存档槽 正常/按下 | `screen_slots` | `main_menu_slot_normal` / `main_menu_slot_down` | 200×105 / 196×100 |
| 存档槽背景 | `screen_slots` | `main_menu_slots_bg` | 279×385 |
| 删除按钮 正常/悬停/按下 | `screen_slots` | `main_menu_slot_close_normal` / `_hover` / `_down` | 26×26 |
| 确认框 | `screen_slots` | `homeMenu_confirm_menu_0001` | 671×218 |
| 中文“开始”文字 | `screen_slots` | `main_menu_t_start_normal_zh-Hans` | 138×68 |
| 中文“选项” | `screen_slots` | `main_menu_t_options_normal_zh-Hans` | 103×52 |
| 中文“新游戏” | `screen_slots` | `main_menu_t_new_game_normal_zh-Hans` | 107×36 |
| 中文“制作人员” | `screen_slots` | `main_menu_t_credits_normal_zh-Hans` | 145×46 |
| 中文“退出” | `screen_slots` | `main_menu_t_quit_normal_zh-Hans` | 68×33 |
| 中文“存档 1..3” | `screen_slots` | `main_menu_t_slot_1_normal_zh-Hans` 等 | 84×31 |
| 星星图标 | `screen_slots` | `main_menu_icon_star` | 22×21 |
| 英雄模式图标 | `screen_slots` | `main_menu_icon_heroic` | 24×22 |
| 钢铁模式图标 | `screen_slots` | `main_menu_icon_iron` | 19×23 |
| 按钮音效 | — | `Sound_GUIButtonCommon.ogg` | — |
| 主菜单音乐 | — | `kro_bgmusic_maintheme[master_25-08].ogg` | — |

**两种文字方案**

- **A 预烘焙（最像原版）**：按钮只显示底图，上面叠一个 `TextureRect` 放 `main_menu_t_*_zh-Hans`。
- **B 字体渲染（好维护）**：按钮用 `Label` + `assets/fonts/Sun Yun He Xuan Li Ti.ttf`。

第一版建议 A 做开始/选项/退出，B 做存档槽信息（槽号、星星数）。

**步骤**

1. `MainMenu` 根 `Control` Full Rect；`Background` `TextureRect`，`stretch_mode = KEEP_ASPECT_COVERED`。
2. 左侧 `VBoxContainer`，`separation = 8`，位置约 `(120, 380)`。
3. 四个 `TextureButton`：
   - `texture_normal`/`texture_pressed`/`texture_hover` 用对应帧。
   - `ignore_texture_size = false`，`stretch_mode = KEEP_ASPECT_CENTERED`。
   - 每个按钮下挂 `TextureRect` 放中文文字帧，居中。
4. 存档槽：右下 `HBoxContainer`，三个 `SaveSlot`（见 5.2.1）。
5. 按钮逻辑：
   - 开始：打开 1 号存档槽（和点 1 号槽的效果相同，见 5.2.1）。
   - 选项：`ScreenRouter.goto_options()`。
   - 制作人员：`ScreenRouter.goto_credits()`。
   - 退出：`get_tree().quit()`。
6. `_ready()`：`Audio.play_music("kro_bgmusic_maintheme[master_25-08].ogg")`；刷新三个槽。
7. 每个按钮 `pressed` 里先 `Audio.play_sfx("Sound_GUIButtonCommon.ogg")`。

#### 5.2.1 `SaveSlot`（`scenes/menu/save_slot.tscn`）

```text
SaveSlot (Control)
├─ Bg (TextureButton)            main_menu_slot_normal/down
├─ CloseBtn (TextureButton)      main_menu_slot_close_*（仅已有存档显示）
├─ SlotLabel (Label)             “存档 1”
├─ InfoLabel (Label)             “第 1 关 · ★2” 或 “空”
└─ StarIcon (TextureRect)        main_menu_icon_star
```

完整脚本：

```gdscript
extends Control

@export var slot_index := 1

@onready var info_label: Label = %InfoLabel
@onready var close_btn: TextureButton = %CloseBtn

func refresh() -> void:
	if SaveManager.has_slot(slot_index):
		info_label.text = "%d 星" % int(SaveManager.read_slot(slot_index).get("stars", 0))
		close_btn.visible = true
	else:
		info_label.text = "空"
		close_btn.visible = false

## 点击槽：打开它（没有就新建），并把它设为当前存档槽，然后进世界地图
func _on_pressed() -> void:
	Audio.play_sfx("Sound_GUIButtonCommon.ogg")
	SaveManager.open_slot(slot_index)
	ScreenRouter.goto_world_map()

func _on_close_pressed() -> void:
	SaveManager.delete_slot(slot_index)
	refresh()
```

**验收**：三个槽显示正确；新建后变“★0”；删除后变“空”；按钮能进选项/制作人员/退出。

---

### 5.3 选项界面（M2）

**效果**

```text
┌──────────────────────────────────────────────┐
│  ┌────────────────────────────┐              │
│  │  [深色藤蔓木框 + 顶部横幅] │              │
│  │                            │              │
│  │  ♪ 音乐    ─────O──────    │              │
│  │  ♫ 音效    ──O────────    │              │
│  │  ◆ 难度    ◀  普通  ▶     │              │
│  │                            │              │
│  │  [ 返回 ]                  │              │
│  └────────────────────────────┘              │
└──────────────────────────────────────────────┘
```

> 原版选项界面**没有语言选择**（语言跟随系统/启动器），第三行是**难度**，不是语言。难度值来自 `settings.lua` 同级的 `slot_1.lua` 的 `difficulty` 字段。


![03-options](images/03-options.png)

> 上图由 `tools/make_mockups.py` 用原版图集帧 + 字体按本文坐标拼成，**是照着做应该得到的效果**。改布局后重跑该脚本即可更新。

**节点树**

```text
OptionsMenu (Control, full rect)
├─ Background (TextureRect)      options_bg_notxt
├─ TitleBar (TextureRect)        options_barBg
├─ Rows (VBoxContainer)
│  ├─ MusicRow (HBoxContainer)   MusicIcon + HSlider
│  ├─ SfxRow   (HBoxContainer)   SfxIcon + HSlider
│  └─ DiffRow  (HBoxContainer)   options_difArrows + 难度文字（第一版只显示）
└─ BackBtn (TextureButton)       options_button_bg_0001/0002
```

**资源清单**

| 用途 | atlas | 帧名 | 尺寸 |
|---|---|---|---|
| 主底图 | `view_options` | `options_bg_notxt` | 672×534 |
| 顶部横条 | `view_options` | `options_barBg` + `options_bar` | 421×33 / 396×10 |
| 按钮 正常/按下 | `view_options` | `options_button_bg_0001` / `_0002` | 176×68 / 180×71 |
| 下拉框 | `view_options` | `options_comboBox_0001` / `_0002` | 187×36 |
| 左右箭头 | `view_options` | `options_difArrows_0001` / `_0002` | 19×28 |
| 音量图标（开/关等） | `view_options` | `options_sounds_0001..0006` | 47×51 |
| 难度左右箭头 | `view_options` | `options_difArrows_0001` / `_0002` | 19×28 |
| 难度文字（预烘焙） | `view_options` | `options_difTxt_0001` / `_0002` / `_0003` = CASUAL / NORMAL / VETERAN | 173×36 |
| 选中底图 | `view_options` | `select_bg` | 206×36 |
| 按钮音效 | — | `Sound_GUIButtonCommon.ogg` | — |

**步骤**

1. 背景 `options_bg_notxt`，居中，约 672×534（按原版放大 1.5 倍也可）。
2. 两行设置；图标用 `options_sounds_0001`（音乐）/`_0002`（音效），具体开/关对应哪个编号看 `tools/_previews` 联系表。
3. 滑块 `value_changed`：

```gdscript
@onready var music_slider: HSlider = %MusicSlider
@onready var sfx_slider: HSlider = %SfxSlider

func _ready() -> void:
	var s := SaveManager.settings()
	music_slider.value = float(s["music"])
	sfx_slider.value = float(s["sfx"])
	music_slider.value_changed.connect(_on_volume_changed.bind("music"))
	sfx_slider.value_changed.connect(_on_volume_changed.bind("sfx"))

## 滑块取值 0.0 ~ 1.0；音量由 Audio 统一换算并写入音频总线
func _on_volume_changed(v: float, which: String) -> void:
	if which == "music":
		Audio.set_music_volume(v)
	else:
		Audio.set_sfx_volume(v)
	var s := SaveManager.settings()
	s[which] = v
	SaveManager.write_settings(s)
```

4. `_ready()` 读取 settings 并回填滑块。
5. 难度行第一版只做显示：预烘焙文字 `options_difTxt_0002`（NORMAL），或者用字体渲染 `DataDB.text("DIFFICULTY_NORMAL")`。第一关版本难度固定为普通，切换难度不在范围内。
6. 返回 → `ScreenRouter.goto_main_menu()`。

**验收**：拖滑块立即改变音量；重启游戏后保留；返回正常。

---

### 5.4 制作人员（M2）

**效果**

```text
┌──────────────────────────────────────────────┐
│   ┌──────────────────────────────┐           │
│   │  A GAME BY                   │           │
│   │  [Ironhide Logo]             │  自动滚动 │
│   │  ...credits 文本...          │           │
│   └──────────────────────────────┘           │
└──────────────────────────────────────────────┘
```


![04-credits](images/04-credits.png)

> 上图由 `tools/make_mockups.py` 用原版图集帧 + 字体按本文坐标拼成，**是照着做应该得到的效果**。改布局后重跑该脚本即可更新。

**节点树**

```text
Credits (Control, full rect)
├─ Background (TextureRect)      credits_new_bg
├─ Scroll (ScrollContainer)
│  └─ Text (RichTextLabel)
└─ BackBtn (TextureButton)       options_button_bg_0001
```

**资源清单**

| 用途 | atlas | 帧名 | 尺寸 |
|---|---|---|---|
| 背景 | `screen_credits` | `credits_new_bg` | 1920×1080 |
| 卷轴底 | `screen_credits` | `credits_back_bg_0001` / `_0002` | 312×237 |
| Logo | `screen_credits` | `credits_logo` | 600×243 |
| 装饰 | `screen_credits` | `credits_knife` | 257×245 |
| 返回按钮 | `view_options` | `options_button_bg_0001/0002` | 176×68 |
| 音乐 | — | `kro_bgmusic_creditos[master].ogg` | — |

**步骤**

1. 背景 `credits_new_bg`。
2. `ScrollContainer` 放在中间，`RichTextLabel` 设 `fit_content = true`，字体用 `assets/fonts/Comic Book Italic.ttf`。
3. `_process(delta)` 里让文字自动向上滚动：用一个 `float` 变量累加 `40 * delta`，再赋给 `scroll.scroll_vertical`（它是整数，直接累加小数会被截断），到底后停止。
4. `_ready()` 播放 `kro_bgmusic_creditos[master].ogg`。
5. 返回 → `ScreenRouter.goto_main_menu()`。

**验收**：文字自动滚动；能返回。

---

### 5.5 世界地图 / 关卡选择（M3）

**效果**

```text
┌──────────────────────────────────────────────────────────┐
│ ┌──────────────────────────────────────┐  ┌───────────┐  │
│ │                                      │  │ ★ 12      │  │
│ │        [世界地图 1920x1080]          │  │ 第一关    │  │
│ │                                      │  │ [缩略图]  │  │
│ │        ● 第一关节点（可点）          │  │ 普通▾     │  │
│ │        ○ 第二关（锁定）              │  │ [ 开始 ]  │  │
│ └──────────────────────────────────────┘  └───────────┘  │
└──────────────────────────────────────────────────────────┘
```


![05-world-map](images/05-world-map.png)

> 上图由 `tools/make_mockups.py` 用原版图集帧 + 字体按本文坐标拼成，**是照着做应该得到的效果**。改布局后重跑该脚本即可更新。

**节点树**

```text
WorldMap (Control, full rect)
├─ MapBg (TextureRect)             map_background_0001
├─ StageNodes (Node2D)
│  └─ (运行时生成 MapStageNode)
├─ SidePanel (Control)
│  ├─ StarsLabel (Label)
│  └─ BackBtn (TextureButton)
└─ LevelSelectPanel (Control, hidden)
   ├─ Dim (ColorRect)
   ├─ Thumb (TextureRect)          stage_thumbs_*
   ├─ NameLabel (Label)
   ├─ DifficultyOption (OptionButton)
   └─ StartBtn (TextureButton)     levelSelect_startMode_notxt_0001
```

**资源清单**

| 用途 | atlas | 帧名 | 尺寸 |
|---|---|---|---|
| 地图背景 | `screen_map` | `map_background_0001` | 1920×1080 |
| 关卡缩略图 | `screen_map` | `stage_thumbs_0001..0022` | 342×246 |
| 关卡旗帜 | `screen_map` | `map_flag_0001..` | 15×8（裁剪） |
| 英雄模式旗 | `screen_map` | `map_flag_heroic_0001..` | 60×34 |
| 旗帜星 | `screen_map` | `mapFlag_star_0001..` | 17×15 |
| 开始按钮 | `screen_map` | `levelSelect_startMode_notxt_0001` | 115×100 |
| 难度按钮 | `screen_map` | `difficulty_select_btn_0001` / `_0002` | 184×45 |
| 难度插图 | `screen_map` | `difficulty_btns_ilustraciones_0001..0004` | 239×209 |
| 难度背景 | `screen_map` | `difficulty_select_bg` | 206×44 |
| 徽章 | `screen_map` | `levelSelect_badges_0001..` | 26×24 |
| 星星数字 | `screen_map` | `mapStarsContainer_numbers_0001..` | 16×30 |
| 配置按钮 | `screen_map` | `map_configBtns_0001..` | 84×84 |
| 黄色分隔条 | `screen_map` | `YellowBar` | 10×372 |
| 地图音乐 | — | `kre_bgmusic_map[master_25-08].ogg` | — |
| 新旗音效 | — | `Sound_MapNewFlag.ogg` | — |
| 路线音效 | — | `Sound_MapRoad.ogg` | — |

**`data/map/campaign.json`**

以磁盘文件为准：第一章共 6 关，每关一条记录，字段是 `id`、`level_index`、`title_key`（关卡名的文本键）、`thumb_frame`（缩略图帧名）、`map_pos`（1920×1080 屏幕坐标）、`unlocked_by_default`。目前只有 `stage01` 默认解锁；缩略图和关卡的对应关系、地图坐标都是占位值，需要对照世界地图截图核对。

> `map_pos` 用 1920×1080 屏幕坐标。先按截图粗略摆，后面微调。

**步骤**

1. 背景 `map_background_0001`，Full Rect。
2. `_ready()` 读 `DataDB.campaign()`，对每个 stage 实例化 `map_stage_node.tscn`，设 `position = map_pos`。
3. `MapStageNode` 用 `TextureButton`，`texture_normal` = `thumb_frame`；下面叠一个 `Label` 显示关卡序号/星星。
4. 解锁规则：`unlocked_by_default` 为 true，或者前一关已经有通关记录（`SaveManager.stage_stars(前一关 id) > 0`）。未解锁的关卡 `modulate = Color(0.4,0.4,0.4,1)`，`disabled = true`。
5. 点击 → `LevelSelectPanel.open(stage_id)`，面板用 **`levelSelect_background`**（1188×705 的书本样式，左页放缩略图、右页放信息）：
   - 左页：`stage_thumbs_*` 缩略图。
   - 右页：关卡名、描述、三个难度按钮（`difficulty_select_btn_0001`）、三个模式旗（`levelSelect_Mode_notxt_0001..0003`）、开始按钮（`levelSelect_startMode_notxt_0001`）。
   - 开始：`ScreenRouter.goto_level(stage_id, SaveManager.current_slot)`。关卡 id 和存档槽号会由 `ScreenRouter` 带给后面的加载界面和关卡场景。
6. 返回 → `ScreenRouter.goto_main_menu()`。
7. `_ready()` 播放地图音乐。

![06-level-select](images/06-level-select.png)

> 上图由 `tools/make_mockups.py` 用原版图集帧 + 字体按本文坐标拼成，**是照着做应该得到的效果**。改布局后重跑该脚本即可更新。

> 注意：`difficulty_btns_ilustraciones_0001..0004` 是**英雄头像**，不是难度插图，别拿来做难度按钮。

**验收**：从主菜单进地图；第一关可点，其他锁定；点开始进加载。

---

### 5.6 加载界面（M3）

**效果**

```text
┌──────────────────────────────────────────────┐
│                                              │
│      [森林小路加载图 1920x1080]              │
│                                              │
│         [========= 进度条 =========]         │
│         提示：点击可召唤下一波……              │
└──────────────────────────────────────────────┘
```


![07-loading](images/07-loading.png)

> 上图由 `tools/make_mockups.py` 用原版图集帧 + 字体按本文坐标拼成，**是照着做应该得到的效果**。改布局后重跑该脚本即可更新。

**节点树**

```text
LoadingScreen (Control, full rect)
├─ Background (TextureRect)      loading_elven_woods-1.png
├─ ProgressBg (TextureRect)      loading_barBg_0001
├─ ProgressFill (TextureProgressBar)
└─ TipLabel (Label)
```

**资源清单**

| 用途 | atlas / 直接 | 帧名 | 尺寸 |
|---|---|---|---|
| 加载背景 | `loading_elven_woods` | 整页（1 帧） | 1920×1080 |
| 进度条底 | `loading_common` | `loading_barBg_0001` | 577×171（画布 1200×202） |
| 进度条填充 | `loading_common` | `loading_bar` | 566×30 |
| 暗角（可选） | `loading_common` | `loading_vignette_small` | 400×225 |
| 加载音乐 | — | `kro_bgmusic_t1_prebattle1_[master_25-08].ogg` | — |

**步骤**

1. 背景直接用整页 `res://assets/atlas/loading_elven_woods-1.png`（不需要走 AtlasDB）。
2. 进度条：`TextureProgressBar`，`texture_under = loading_barBg_0001`，`texture_progress = loading_bar`；`fill_mode = FILL_LEFT_TO_RIGHT`；宽度约 560。
3. `_ready()`：
   - 关卡 id 和存档槽号已经由 `ScreenRouter.goto_level()` 存好，`Level` 场景会自己读取，这里不用处理。
   - 假加载：`await get_tree().create_timer(1.2).timeout`，期间把 `value` 从 0 补间到 100。
   - 然后 `get_tree().change_scene_to_file("res://scenes/level/level.tscn")`。
4. 后续可换 `ResourceLoader.load_threaded_request`。

**验收**：选第一关看到森林图，约 1.2 秒后进战斗。

---

### 5.7 第一关外壳（M4）

**效果**

```text
┌──────────────────────────────────────────────────────────┐
│ ♥20  ●180            [波次 1/6]              [Ⅱ]         │  ← HUD
│                                                          │
│        [第一关背景 1980x1080，左右各裁 30px]              │
│                                                          │
│      ⚑ 建塔点1      ⚑ 建塔点2                            │
│   ───────路径（不可见，F6 显示红线）───────▶              │
│      ⚑ 建塔点3      ⚑ 建塔点4                            │
│                                                          │
│                                      [下一波  ⟳]         │
└──────────────────────────────────────────────────────────┘
```

![08-level-hud](images/08-level-hud.png)

> 上图由 `tools/make_mockups.py` 用原版图集帧 + 字体按本文坐标拼成。改布局后重跑该脚本即可更新。

**节点树**

```text
Level (Node2D)                       script = level_controller.gd
├─ Background (Sprite2D)             第一关背景
├─ WorldRoot (Node2D)                position = (-30, 0)
│  ├─ PathLayer (Node2D)             调试红线；visible 默认关，F6 切换
│  ├─ BuildSpots (Node2D)            运行时生成 BuildSpot
│  ├─ Towers (Node2D)
│  ├─ Enemies (Node2D)               y_sort_enabled = true（士兵和敌人按脚底高度排前后遮挡）
│  ├─ Projectiles (Node2D)
│  └─ Effects (Node2D)               预留
├─ WaveManager (Node)                script = wave_manager.gd
├─ DebugKeys (Node)                  script = scripts/util/debug_keys.gd（见第 8 节）
└─ UILayer (CanvasLayer)             layer = 10
   ├─ HUD (hud.tscn 实例)
   ├─ TowerBuildMenu (tower_build_menu.tscn 实例，默认隐藏)
   ├─ TowerInfoPanel (tower_info_panel.tscn 实例，默认隐藏)
   ├─ PauseMenu (pause_menu.tscn 实例，默认隐藏，process_mode = When Paused）
   └─ ResultScreen (result_screen.tscn 实例，默认隐藏，process_mode = When Paused）
```

**坐标约定（必须遵守）**

- 背景 1980×1080，视口 1920×1080。
- `Background.position = (960, 540)`（居中），`WorldRoot.position = (-30, 0)`。
- **关卡数据里的路径点和建塔点都用背景像素坐标（0..1980，0..1080）**，放进 `WorldRoot` 下就自动对齐画面。
- 关卡里没有摄像机，所以世界坐标等于界面坐标。建塔菜单、塔面板这类「贴着建塔点显示」的界面，直接把 `position` 设成建塔点的 `global_position` 即可。
- 建塔点、塔、敌人的节点原点都在「画布底边中点」（脚底）。

**资源清单**

| 用途 | atlas / 直接 | 帧名 | 尺寸 |
|---|---|---|---|
| 背景 | `go_stage01_bg` | 整页 `go_stage01_bg-1.png` | 1980×1080 |
| 空建塔点 | `go_towers` | `build_terrain_0001..0006`（六种地形，关卡数据里选一种） | 131×74 |
| 空建塔点·悬停态 | `go_towers` | `build_terrain_0001_over..0006_over` | 151×96 |
| HUD 顶栏底 | `gui_common` | `base_info_bar` / `base_info_bar_bg` | 149×18 / 154×24 |
| 生命图标 | `gui_common` | `heart_0002` | 29×27 |
| 金币图标 | `gui_common` | `gold_gnome` | 88×96 |
| 下一波按钮 | `gui_common` | `bg_bottom_nextwave` + `nextwave_0001` | 94×72 / 73×74 |
| 暂停按钮 | `gui_common` | `pause_base` + `pause_btn_0001` | 72×75 / 54×52 |
| 战斗音乐 | — | `kro_bgmusic_t1_battle1_v4[master_03-11].ogg` | — |
| 环境音 | — | `kro_sfx_ambience_branchesandfaery1.ogg` | — |

> `build_archer` / `build_barracks` / `build_mage` / `build_artillery` 是**建塔之后的地形底座**，不要用来做空建塔点。

**关卡数据：`data/stages/stage01.json`**

以磁盘上的文件为准，不在本文里重复。代码会用到这些字段：

| 字段 | 含义 |
|---|---|
| `background` | 背景整页图片路径 |
| `initial_gold` / `initial_lives` | 开局金币、生命（占位值） |
| `paths` | `{路径id: {points: [[x, y], ...]}}`，坐标是背景像素 |
| `build_spots` | `[{id, pos: [x, y], towers: [允许建的塔 id]}]` |
| `build_terrain_style` | 空建塔点用哪种地形图，如 `build_terrain_0001` |

> 路径点和建塔点目前是示意值，必须用 `tools/layout_marker.py` 在背景图上重新标（见第 7 节）。

**`scenes/level/level_controller.gd`**

一局对战的中枢。它做四件事：开局搭建（背景、路径、建塔点）、连接波次和界面、保管金币和生命、处理点击。

```gdscript
extends Node2D

## 一局对战的中枢：金币、生命、胜负、建塔/升级/出售、点击分发。
## 本场景可以单独运行（编辑器里按 F6）：不经过菜单时默认打开 stage01。
##
## 约定：UI（HUD、建塔菜单、塔信息面板、暂停、结算）只做两件事——
##   读 Level 的状态来显示；调用 Level 的方法或发出信号让 Level 改状态。
## Level 不反过来引用 UI 的内部节点。

signal gold_changed(value: int)
signal lives_changed(value: int)
signal game_won(stars: int)
signal game_lost

const TOWER_SCENE := preload("res://scenes/level/tower.tscn")
const BATTLE_MUSIC := "kro_bgmusic_t1_battle1_v4[master_03-11].ogg"
const AMBIENCE := "kro_sfx_ambience_branchesandfaery1.ogg"
const PICK_RADIUS := 60.0          # 点击建塔点的判定半径（像素）
const STARS_FOR_3 := 18            # 通关时剩余生命 >= 18 得 3 星
const STARS_FOR_2 := 10            # >= 10 得 2 星

var stage: Dictionary = {}
var slot := 0
var gold := 0
var lives := 0
var ended := false
var paths: Dictionary = {}         # 路径 id -> PathRoute
var spots: Array[BuildSpot] = []

@onready var background: Sprite2D = $Background
@onready var world_root: Node2D = $WorldRoot
@onready var path_layer: Node2D = $WorldRoot/PathLayer
@onready var wave_manager: WaveManager = $WaveManager
@onready var hud: Control = $UILayer/HUD
@onready var build_menu: Control = $UILayer/TowerBuildMenu
@onready var info_panel: Control = $UILayer/TowerInfoPanel
@onready var pause_menu: Control = $UILayer/PauseMenu
@onready var result_screen: Control = $UILayer/ResultScreen

func _ready() -> void:
	var stage_id := ScreenRouter.pending_stage_id
	if stage_id.is_empty():
		stage_id = "stage01"
	slot = ScreenRouter.pending_slot
	stage = DataDB.stage(stage_id)
	if stage.is_empty():
		return

	_setup_background()
	_build_paths()
	_build_spots()
	gold = int(stage.get("initial_gold", 0))
	lives = int(stage.get("initial_lives", 20))

	# 波次 -> 本场景
	wave_manager.setup(DataDB.waves(stage_id), paths, $WorldRoot/Enemies)
	wave_manager.wave_cleared.connect(_on_wave_cleared)
	wave_manager.all_waves_cleared.connect(_on_all_waves_cleared)
	wave_manager.enemy_killed.connect(_on_enemy_killed)
	wave_manager.enemy_escaped.connect(_on_enemy_escaped)

	# UI -> 本场景
	build_menu.tower_chosen.connect(_on_tower_chosen)
	info_panel.upgrade_pressed.connect(upgrade_tower)
	info_panel.sell_pressed.connect(sell_tower)
	gold_changed.connect(build_menu.refresh)
	gold_changed.connect(info_panel.refresh)
	hud.bind(self)

	gold_changed.emit(gold)
	lives_changed.emit(lives)

	Audio.play_music(BATTLE_MUSIC)
	Audio.play_sfx(AMBIENCE)
	wave_manager.begin()

# ---- 金币 / 生命 / 胜负（供 UI 和子模块调用）----

func can_afford(cost: int) -> bool:
	return gold >= cost

func add_gold(amount: int) -> void:
	gold += amount
	gold_changed.emit(gold)

## 够钱就扣掉并返回 true；不够返回 false，金币不变
func spend_gold(amount: int) -> bool:
	if gold < amount:
		return false
	gold -= amount
	gold_changed.emit(gold)
	return true

func toggle_pause() -> void:
	if ended:
		return
	var paused := not get_tree().paused
	get_tree().paused = paused
	pause_menu.visible = paused

func restart() -> void:
	ScreenRouter.goto_level(stage["id"], slot)

func quit_to_map() -> void:
	ScreenRouter.goto_world_map()

func close_menus() -> void:
	build_menu.hide()
	info_panel.hide()

func _on_enemy_killed(_enemy: Enemy, bounty: int) -> void:
	add_gold(bounty)

func _on_enemy_escaped(_enemy: Enemy) -> void:
	if ended:
		return
	lives -= 1
	lives_changed.emit(lives)
	Audio.play_sfx("Sound_LooseLife.ogg")
	if lives <= 0:
		_finish(false)

func _on_wave_cleared(_number: int, reward: int) -> void:
	add_gold(reward)

func _on_all_waves_cleared() -> void:
	_finish(true)

func _finish(won: bool) -> void:
	if ended:
		return
	ended = true
	close_menus()
	var stars := 0
	if won:
		stars = 3 if lives >= STARS_FOR_3 else (2 if lives >= STARS_FOR_2 else 1)
		SaveManager.record_win(stage["id"], stars)
	get_tree().paused = true          # PauseMenu / ResultScreen 的 process_mode 必须是 WHEN_PAUSED
	result_screen.open(won, stars, stage)

# ---- 建塔 / 升级 / 出售 ----

func build_tower(spot: BuildSpot, tower_id: String) -> bool:
	var tower_data := DataDB.tower(tower_id)
	if tower_data.is_empty() or not spot.can_build(tower_id):
		return false
	var cost := int(tower_data["levels"][0]["cost"])
	if not spend_gold(cost):
		return false
	var tower: Tower = TOWER_SCENE.instantiate()
	tower.setup(tower_data, spot)
	tower.invested = cost
	tower.fired.connect(_on_node_fired.bind("Projectiles"))
	tower.soldier_spawned.connect(_on_node_fired.bind("Enemies"))
	$WorldRoot/Towers.add_child(tower)
	tower.position = spot.position
	spot.set_occupied(tower)
	Audio.play_sfx("Sound_TowerBuilding.ogg")
	return true

func upgrade_tower(tower: Tower) -> bool:
	if tower == null or ended:
		return false
	var cost := tower.upgrade_cost()
	if cost < 0 or not spend_gold(cost):
		return false
	tower.invested += cost
	tower.level_index += 1
	tower.apply_level()
	Audio.play_sfx("Sound_GUIBuyUpgrade.ogg")
	return true

func sell_tower(tower: Tower) -> bool:
	if tower == null or ended:
		return false
	add_gold(tower.sell_value())
	tower.spot.set_occupied(null)
	tower.queue_free()
	close_menus()
	Audio.play_sfx("Sound_TowerSell.ogg")
	return true

## 弹道和士兵都由 Tower 生成后发信号过来，这里放进 WorldRoot 下对应的层
func _on_node_fired(node: Node2D, layer: String) -> void:
	world_root.get_node(layer).add_child(node)

# ---- 点击：建塔点和已有塔共用同一套距离判定；点空白处关闭菜单 ----

func _unhandled_input(event: InputEvent) -> void:
	var click := event as InputEventMouseButton
	if ended or click == null or not click.pressed or click.button_index != MOUSE_BUTTON_LEFT:
		return
	var spot := _spot_at(world_root.get_local_mouse_position())
	if spot == null:
		close_menus()
	elif spot.tower == null:
		Audio.play_sfx("Sound_GUIOpenTowerMenu.ogg")
		info_panel.hide()
		build_menu.open(spot, gold)
	else:
		Audio.play_sfx("Sound_GUIOpenTowerMenu.ogg")
		build_menu.hide()
		info_panel.open(spot.tower, gold)

func _spot_at(point: Vector2) -> BuildSpot:
	var best: BuildSpot = null
	var best_d := PICK_RADIUS
	for s in spots:
		var d := s.pick_center().distance_to(world_root.to_global(point))
		if d <= best_d:
			best_d = d
			best = s
	return best

# ---- 搭建关卡 ----

func _setup_background() -> void:
	var tex: Texture2D = load(stage["background"])
	background.texture = tex
	background.centered = true
	background.position = Vector2(960, 540)
	world_root.position = Vector2(-30, 0)

func _build_paths() -> void:
	for id in stage["paths"]:
		var route := PathRoute.new()
		route.id = id
		var curve := Curve2D.new()
		for p in stage["paths"][id]["points"]:
			curve.add_point(Vector2(p[0], p[1]))
		route.curve = curve
		route.length = curve.get_baked_length()
		paths[id] = route
		# 调试红线。整个 PathLayer 在场景里默认隐藏，F6 切换显示
		var line := Line2D.new()
		line.points = curve.get_baked_points()
		line.width = 3.0
		line.default_color = Color(1, 0, 0, 0.6)
		path_layer.add_child(line)

func _build_spots() -> void:
	var style: String = stage.get("build_terrain_style", "build_terrain_0001")
	for entry in stage["build_spots"]:
		var spot := BuildSpot.new()
		spot.setup(entry, style)
		spot.position = Vector2(entry["pos"][0], entry["pos"][1])
		$WorldRoot/BuildSpots.add_child(spot)
		spots.append(spot)
```

**`scenes/level/path_route.gd`**

```gdscript
class_name PathRoute
extends RefCounted

## 一条敌人行进路线。敌人用「沿曲线走过的像素数」定位，不用 PathFollow2D。

var id: String = ""
var curve: Curve2D
var length: float = 0.0

func pos_at(distance: float) -> Vector2:
	return curve.sample_baked(clampf(distance, 0.0, length))
```

**`scenes/level/build_spot.gd`**

建塔点不需要单独的场景文件，由 `Level` 用 `BuildSpot.new()` 创建。点击判定统一放在 `Level._unhandled_input()` 里：算出离点击位置最近、且在判定半径内的建塔点。这样做的原因是——界面控件会先消费掉落在自己身上的点击，剩下的点击才轮到 `_unhandled_input`，所以点界面按钮不会「点穿」到建塔点；而已有塔的建塔点和空建塔点用同一套判定，点空位弹出建塔菜单，点已建的塔弹出塔信息面板。

```gdscript
class_name BuildSpot
extends Node2D

## 一个建塔点。只负责显示；点击判定由 Level 统一处理（见 level_controller.gd）。
## 节点原点 = 地形底图的底边中点，塔和它的画布底边对齐在这里。

const HOVER_RADIUS := 60.0

var data: Dictionary = {}       # 来自 stage JSON：id / pos / towers（这里允许建哪些塔）
var tower: Node2D = null        # 已建的塔；null 表示空位

var _idle: AtlasFrame
var _over: AtlasFrame
var _icon: Sprite2D

func setup(spot_data: Dictionary, terrain_style: String) -> void:
	data = spot_data
	_idle = AtlasDB.get_frame("go_towers", terrain_style)
	_over = AtlasDB.get_frame("go_towers", terrain_style + "_over")

func _ready() -> void:
	_icon = Sprite2D.new()
	add_child(_icon)
	_show(_idle)

func _process(_delta: float) -> void:
	if tower != null:
		return
	var hovering := pick_center().distance_to(get_global_mouse_position()) <= HOVER_RADIUS
	_show(_over if hovering else _idle)

## 建塔后传入塔节点；出售后传回 null
func set_occupied(tower_node: Node2D) -> void:
	tower = tower_node
	if _icon != null:
		_icon.visible = tower_node == null

## 点击判定用的中心点（原点在底边，所以往上移半个高度）
func pick_center() -> Vector2:
	return global_position + Vector2(0, -_idle.size.y / 2.0)

func can_build(tower_id: String) -> bool:
	return tower == null and data["towers"].has(tower_id)

func _show(f: AtlasFrame) -> void:
	if _icon == null or f == null:
		return
	_icon.texture = f.texture
	_icon.offset = f.foot_offset
```

#### 5.7.1 `scenes/ui/hud.gd`

```text
HUD (Control, anchors full rect, mouse_filter = Ignore)
├─ GoldIcon (TextureRect)            ← 勾选「作为唯一名称访问」
├─ GoldLabel (Label)                 ← 同上
├─ LivesIcon (TextureRect)           ← 同上
├─ LivesLabel (Label)                ← 同上
├─ WaveLabel (Label)                 ← 同上
├─ NextWaveBtn (TextureButton)       ← 同上；mouse_filter = Stop
└─ PauseBtn (TextureButton)          ← 同上；mouse_filter = Stop
```

HUD 根节点设为 Ignore 是为了让空白区域的点击继续传给 `Level`（用来关闭菜单）。

```gdscript
extends Control

## 只显示状态、转发点击。所有数值都从 Level 读。

var level: Node2D

@onready var gold_label: Label = %GoldLabel
@onready var lives_label: Label = %LivesLabel
@onready var wave_label: Label = %WaveLabel
@onready var next_wave_btn: TextureButton = %NextWaveBtn
@onready var pause_btn: TextureButton = %PauseBtn

## 由 Level 在 _ready() 里调用
func bind(level_node: Node2D) -> void:
	level = level_node
	level.gold_changed.connect(func(v: int) -> void: gold_label.text = str(v))
	level.lives_changed.connect(func(v: int) -> void: lives_label.text = str(v))
	pause_btn.pressed.connect(level.toggle_pause)
	next_wave_btn.pressed.connect(level.wave_manager.call_next_wave)
	gold_label.text = str(level.gold)
	lives_label.text = str(level.lives)

func _ready() -> void:
	AtlasDB.apply_to(%GoldIcon, "gui_common", "gold_gnome")
	AtlasDB.apply_to(%LivesIcon, "gui_common", "heart_0002")
	AtlasDB.apply_to(next_wave_btn, "gui_common", "nextwave_0001")
	AtlasDB.apply_to(pause_btn, "gui_common", "pause_btn_0001")

func _process(_delta: float) -> void:
	if level == null:
		return
	var wm: WaveManager = level.wave_manager
	next_wave_btn.disabled = not wm.can_call_next()
	if wm.can_call_next():
		wave_label.text = "%d / %d   下一波 %d 秒" % [wm.current_wave, wm.total_waves, ceili(wm.countdown)]
	else:
		wave_label.text = "%d / %d" % [wm.current_wave, wm.total_waves]
```

**步骤**

1. 在项目设置里确认视口是 1920×1080、拉伸模式 `canvas_items`、拉伸比例 `keep`（见 2.1）。
2. 按节点树建 `level.tscn`。`HUD` 等 5 个界面先用空的 `Control` 占位也可以，后面的步骤再换成实例。
3. 写 `level_controller.gd`、`path_route.gd`、`build_spot.gd`。此时 `WaveManager` 和塔的场景还不存在，先把 `_ready()` 里「波次 -> 本场景」那一段和 `TOWER_SCENE` 那一行注释掉。
4. 在编辑器里打开 `level.tscn`，按 F6 单独运行，检查背景和四个建塔点。

**验收**：看到完整背景；按 F6 出现红色路线，并且贴合路面；四个建塔点显示地形图，鼠标移上去有高亮；HUD 显示 180 金币、20 生命。

---

### 5.8 敌人（M5）

**职责**：沿 `PathRoute` 前进，到终点消失；受伤、死亡；被士兵拦住（见 5.11）。敌人自己不扣玩家的生命、不加金币，它只发出信号，由 `WaveManager` 转给 `Level` 处理。

**节点树** `scenes/level/enemy.tscn`

```text
Enemy (Node2D)                       script = enemy.gd
└─ AtlasAnimator (Node2D)            script = atlas_animator.gd
   └─ Sprite2D
```

**资源清单（第一关敌人）**

| 敌人 id | 动画图集 | 动画组 | 帧数 | 类型 |
|---|---|---|---:|---|
| `gnoll_gnawer` | `go_enemies_elven_woods` | `gnoll_gnawer` | 96 | 地面 |
| `gnoll_blighter` | `go_enemies_elven_woods` | `gnoll_blighter` | 121 | 地面 |
| `gnoll_burner` | `go_enemies_elven_woods` | `gnoll_burner` | 77 | 地面 |
| `gnoll_reaver` | `go_enemies_elven_woods` | `gnoll_reaver` | 56 | 地面 |
| `hyena` | `go_enemies_elven_woods` | `hyena` | 51 | 地面 |
| `perython` | `go_enemies_elven_woods` | `perython` | 31 | **飞行**（不能被士兵拦住） |
| `gnoll_catapult` | `go_enemies_elven_woods` | `catapult-f` | 54 | 地面 |
| `ettin` | `go_enemies_common` | `ettin` | 89 | 地面 |
| `twilight_harasser` | `go_enemies_common` | `harraser` | 87 | 地面 |

每个敌人一个数据文件 `data/enemies/<id>.json`（以磁盘文件为准）。代码用到这些字段：

| 字段 | 含义 |
|---|---|
| `atlas` / `seq_group` | 动画在哪个图集、哪一组 |
| `animations` | `{walk: [起, 止], attack: [...], death: [...]}`，帧区间**包含两端**。目前是占位值，看 `tools/_previews/strips/` 里的动图后再改 |
| `stats.hp` / `armor` / `speed` / `bounty` | 生命 / 护甲 / 速度（像素每秒）/ 赏金 |
| `stats.damage` / `attack_interval` | 被拦住时攻击士兵的伤害和间隔 |
| `stats.flying` / `blockable` | 是否飞行、能否被士兵拦住 |

物理伤害会先减去护甲（至少造成 1 点），魔法伤害无视护甲。

**核心思路**

- **位置用「走过的距离」表示。** `progress` 是沿曲线走过的像素数，每帧加 `speed × delta`，再用 `curve.sample_baked(progress)` 换算成坐标。不用 `PathFollow2D`，因为塔选目标时需要直接比较敌人沿路线走了多远（`progress` 最大的就是最靠前的）。
- **死亡分两步。** `dead` 一置为 true，敌人就立刻停止移动、不再被塔选中，并发出 `died` 信号（赏金马上结算）；然后播放一次死亡动画，播完才销毁节点。
- **`setup()` 在加入场景树之前调用**，初始化放在 `_ready()`（见 3.2 约定 3）。

**`scenes/level/enemy.gd`**

```gdscript
class_name Enemy
extends Node2D

## 一个敌人。沿 PathRoute 前进；被士兵拦住时停下并攻击拦截者。

signal died(enemy: Enemy, bounty: int)     # 死亡动画开始时发出（节点还要留到动画播完）
signal escaped(enemy: Enemy)               # 走到终点

const ANIM_FPS := 14.0
const LOOK_AHEAD := 8.0                    # 朝向判断：往前看多少像素

var data: Dictionary = {}
var route: PathRoute
var progress := 0.0          # 沿路径走过的像素；塔用它选出「最靠前」的敌人
var hp := 1.0
var dead := false            # true = 已死亡（含播放死亡动画期间），塔不再选它

var _speed := 0.0
var _bounty := 0
var _attack_clock := 0.0
var _blockers: Array[Node2D] = []
var _anim: AtlasAnimator

## 只存参数。需要子节点的初始化放在 _ready()，所以先 setup() 再 add_child() 是安全的。
func setup(enemy_data: Dictionary, path_route: PathRoute) -> void:
	data = enemy_data
	route = path_route
	var stats: Dictionary = data["stats"]
	hp = stats.get("hp", 100.0)
	_speed = stats.get("speed", 50.0)
	_bounty = int(stats.get("bounty", 0))

func _ready() -> void:
	add_to_group("enemies")
	_anim = $AtlasAnimator
	_anim.atlas_name = data["atlas"]
	_anim.setup(_build_anims(), "walk", ANIM_FPS)
	position = route.pos_at(0.0)

## 把 JSON 里的帧区间（[起, 止]，含两端）换算成帧名数组
func _build_anims() -> Dictionary:
	var frames := DataDB.sequence(data["atlas"], data["seq_group"])
	var anims := {}
	for anim_name in data["animations"]:
		if anim_name.begins_with("_"):
			continue
		var span: Array = data["animations"][anim_name]
		anims[anim_name] = frames.slice(int(span[0]), int(span[1]) + 1)
	return anims

func _process(delta: float) -> void:
	if dead:
		return
	if is_blocked():
		_fight_blocker(delta)
		return
	progress += _speed * delta
	if progress >= route.length:
		_escape()
		return
	var p := route.pos_at(progress)
	var ahead := route.pos_at(progress + LOOK_AHEAD)
	position = p
	_anim.flip_h = ahead.x < p.x          # 素材默认朝右；向左走时镜像

func take_damage(amount: float, type: String) -> void:
	if dead:
		return
	if type == "physical":
		amount = maxf(1.0, amount - float(data["stats"].get("armor", 0.0)))
	hp -= amount
	if hp <= 0.0:
		_die()

# ---- 阻挡（兵营士兵用，见 5.11）----

func can_be_blocked() -> bool:
	return not dead and data["stats"].get("blockable", true) and _blockers.is_empty()

func is_blocked() -> bool:
	return not _blockers.is_empty()

func is_blocked_by(soldier: Node2D) -> bool:
	return _blockers.has(soldier)

func add_blocker(soldier: Node2D) -> void:
	if not _blockers.has(soldier):
		_blockers.append(soldier)

func remove_blocker(soldier: Node2D) -> void:
	_blockers.erase(soldier)

func _fight_blocker(delta: float) -> void:
	for s in _blockers.duplicate():
		if not is_instance_valid(s):
			_blockers.erase(s)
	if _blockers.is_empty():
		return
	_anim.play("attack", true)
	_attack_clock -= delta
	if _attack_clock > 0.0:
		return
	_attack_clock = float(data["stats"].get("attack_interval", 1.0))
	_blockers[0].take_damage(float(data["stats"].get("damage", 0.0)), "physical")

func _die() -> void:
	if dead:
		return
	dead = true
	died.emit(self, _bounty)
	if _anim.animations.has("death"):
		_anim.finished.connect(queue_free, CONNECT_ONE_SHOT)
		_anim.play("death", false)
	else:
		queue_free()

func _escape() -> void:
	dead = true
	escaped.emit(self)
	queue_free()
```

**验收**：F2 生成测试敌人，沿路线行走，到终点消失。

---

### 5.9 波次（M5）

**职责**：按波次表定时生成敌人；判断一波什么时候清完；在全部波次清完后通知 `Level`。

**波次数据：`data/waves/stage01.json`**

以磁盘文件为准（6 波，全部是占位值）。每一波的字段：

| 字段 | 含义 |
|---|---|
| `countdown` | 上一波清完后，隔多少秒开始这一波。玩家可以点「下一波」提前 |
| `reward` | 这一波清完后的金币奖励 |
| `groups` | 若干组敌人，每组 `{enemy, count, interval, start_delay, path}`：敌人 id、数量、生成间隔、这波开始后多久出第一只、走哪条路径 |

**状态机**

```text
IDLE ──begin()──▶ COUNTDOWN ──倒计时归零──▶ RUNNING ──本波敌人全部消失──▶ COUNTDOWN（下一波）──▶ … ──▶ DONE
                     ▲                          │
                     └──── wave_cleared ────────┘   最后一波清完时发 all_waves_cleared
```

**核心思路**

- **用计数器判断「清完」，不用计时器猜。** `_alive` 记录已生成且还没消失的敌人数：生成时加一，敌人死亡或到达终点时减一。当「所有分组都生成完」并且 `_alive == 0`，这一波才算清完。
- **定时生成不用 `await`。** 每个分组是一条任务记录，存着「还剩几只」和「距离下一只还有几秒」，每帧更新。这样游戏暂停时生成自然停止，也不会有「等待到一半场景被销毁」的问题。
- 调试生成的敌人（F2）不计入 `_alive`，否则会卡住波次。

**`scenes/level/wave_manager.gd`**

```gdscript
class_name WaveManager
extends Node

## 按波次表生成敌人，并判断「这一波清完了」。
## 只管时间和生成；金币、生命、胜负都在 Level 里处理。

signal wave_started(number: int)                       # 这一波的第一只敌人开始出现
signal wave_cleared(number: int, reward: int)          # 这一波的敌人全部消失（杀死或走掉）
signal all_waves_cleared
signal enemy_spawned(enemy: Enemy)
signal enemy_killed(enemy: Enemy, bounty: int)
signal enemy_escaped(enemy: Enemy)

enum State { IDLE, COUNTDOWN, RUNNING, DONE }

const ENEMY_SCENE := preload("res://scenes/level/enemy.tscn")

var state: State = State.IDLE
var current_wave := 0          # 从 1 开始
var total_waves := 0
var countdown := 0.0           # 距离下一波开始的秒数；只在 COUNTDOWN 状态有意义

var _waves: Array = []
var _routes: Dictionary = {}   # 路径 id -> PathRoute
var _enemies_parent: Node2D
var _alive := 0                # 已生成且还没消失的敌人数
var _tasks: Array[Dictionary] = []   # 还没生成完的分组，每项见 _launch_wave()

func setup(wave_data: Dictionary, routes: Dictionary, enemies_parent: Node2D) -> void:
	_waves = wave_data.get("waves", [])
	_routes = routes
	_enemies_parent = enemies_parent
	total_waves = _waves.size()

func begin() -> void:
	_next_wave()

## 玩家点「下一波」：倒计时归零。只有倒计时中才有效。
func call_next_wave() -> bool:
	if state != State.COUNTDOWN:
		return false
	countdown = 0.0
	return true

func can_call_next() -> bool:
	return state == State.COUNTDOWN

## 调试用（F2）：立刻在本波路线上生成一只敌人，不计入波次统计
func spawn_extra(enemy_id: String, path_id: String) -> void:
	_spawn(enemy_id, path_id, false)

func _process(delta: float) -> void:
	match state:
		State.COUNTDOWN:
			countdown -= delta
			if countdown <= 0.0:
				_launch_wave()
		State.RUNNING:
			_run_spawn_tasks(delta)

func _next_wave() -> void:
	current_wave += 1
	if current_wave > total_waves:
		state = State.DONE
		all_waves_cleared.emit()
		return
	state = State.COUNTDOWN
	countdown = float(_waves[current_wave - 1].get("countdown", 5.0))

func _launch_wave() -> void:
	state = State.RUNNING
	for g in _waves[current_wave - 1]["groups"]:
		_tasks.append({
			"enemy": g["enemy"],
			"path": g.get("path", "main"),
			"left": int(g["count"]),                 # 还剩几只没生成
			"interval": float(g.get("interval", 1.0)),
			"clock": float(g.get("start_delay", 0.0)),  # 距离下一只生成的秒数
		})
	wave_started.emit(current_wave)
	_run_spawn_tasks(0.0)       # start_delay 为 0 的分组立刻出第一只

func _run_spawn_tasks(delta: float) -> void:
	for i in range(_tasks.size() - 1, -1, -1):
		var task: Dictionary = _tasks[i]
		task["clock"] -= delta
		while task["clock"] <= 0.0 and task["left"] > 0:
			_spawn(task["enemy"], task["path"], true)
			task["left"] -= 1
			task["clock"] += task["interval"]
		if task["left"] <= 0:
			_tasks.remove_at(i)
	if _tasks.is_empty() and _alive <= 0:
		_clear_wave()

func _clear_wave() -> void:
	var reward := int(_waves[current_wave - 1].get("reward", 0))
	wave_cleared.emit(current_wave, reward)
	_next_wave()

func _spawn(enemy_id: String, path_id: String, counted: bool) -> void:
	var enemy_data := DataDB.enemy(enemy_id)
	var route: PathRoute = _routes.get(path_id)
	if enemy_data.is_empty() or route == null:
		return
	var enemy: Enemy = ENEMY_SCENE.instantiate()
	enemy.setup(enemy_data, route)
	if counted:
		enemy.died.connect(_on_enemy_died)
		enemy.escaped.connect(_on_enemy_escaped)
		_alive += 1
	_enemies_parent.add_child(enemy)
	enemy_spawned.emit(enemy)

func _on_enemy_died(enemy: Enemy, bounty: int) -> void:
	_alive -= 1
	enemy_killed.emit(enemy, bounty)

func _on_enemy_escaped(enemy: Enemy) -> void:
	_alive -= 1
	enemy_escaped.emit(enemy)
```

**信号一览**

| 信号 | 何时发出 | `Level` 的处理 |
|---|---|---|
| `enemy_killed(enemy, bounty)` | 敌人死亡 | `add_gold(bounty)` |
| `enemy_escaped(enemy)` | 敌人到达终点 | 生命减 1；生命归零则失败 |
| `wave_cleared(number, reward)` | 一波清完 | `add_gold(reward)` |
| `all_waves_cleared` | 最后一波清完 | 胜利结算 |

**验收**：不建塔的情况下，6 波敌人依次出现；生命归零时进入失败结算。

---

### 5.10 塔（M6）

**效果**

```text
点建塔点 → 周围弹出 4 个塔图标和价格 → 选猎人之树 → 金币 -70 → 塔出现 → 射箭 → 敌人死 → 金币 +8
点已建的塔 → 弹出信息面板 → 升级（金币足够时）或出售
```

![09-tower-build-menu](images/09-tower-build-menu.png)

> 上图由 `tools/make_mockups.py` 用原版图集帧 + 字体按本文坐标拼成。改布局后重跑该脚本即可更新。

> **命名不一致是原版遗留**：第四类塔在数据里叫 Rock Thrower（`TOWER_ROCK_THROWER_*`、存档键 `rocks`），但美术资源里仍用 `artillery_*` 前缀。规则：**业务 id**（`data/towers/`、存档、关卡数据）一律用 `rock_thrower`；**帧名和动画组名**用 `artillery_*`。不要为了「统一」去改帧名。

**节点树** `scenes/level/tower.tscn`

```text
Tower (Node2D)                       script = tower.gd
├─ Body (Sprite2D)                   塔身：body_group 这一组的第 1 帧
└─ Shooter (Node2D)                  script = atlas_animator.gd；射手，循环播放 shooter_group
   └─ Sprite2D
```

塔身和射手是两张独立的图，画布大小不同，所以射手靠 `shooter_offset`（射手相对塔底的像素位置）摆到塔身上。这个值在塔数据里，是占位值，需要对照原版画面调整。

**塔数据：`data/towers/{archer,barracks,mage,rock_thrower}.json`**

以磁盘文件为准。四类塔共用一套字段：

| 字段 | 位置 | 含义 |
|---|---|---|
| `atlas` | 顶层 | 塔的图集（都是 `go_towers`） |
| `preview_frame` | 顶层 | 建塔菜单里显示的预览图帧名 |
| `hits_flying` | 顶层 | 能否攻击飞行单位。石环阵为 `false` |
| `projectile_group` | 顶层 | 弹道的帧或动画组。没有这个字段的是兵营 |
| `sell_ratio` | 顶层 | 出售时返还的建造花费比例 |
| `cost` / `name_key` | 每一级 | 建造或升到这一级的费用、这一级的名称文本键 |
| `damage` / `damage_type` / `range` / `attack_interval` | 每一级 | 伤害 / 伤害类型（`physical`、`magic`）/ 射程 / 攻击间隔 |
| `body_group` / `shooter_group` | 每一级 | 塔身、射手的动画组。兵营没有 `shooter_group` |
| `shooter_offset` | 每一级 | 射手相对塔底的位置，占位值 |
| `area_radius` | 每一级 | 范围伤害半径，只有石环阵有 |
| `soldier_count` / `soldier_hp` / `soldier_damage` / `respawn_time` / `soldier_group` | 每一级 | 兵营的士兵数量、生命、伤害、重生秒数、士兵动画组 |

**核心思路**

- **塔只负责「找目标、发弹道」，不碰金币。** 建造、升级、出售的花费结算都在 `Level` 里；塔提供 `upgrade_cost()`（满级返回 -1）和 `sell_value()` 两个查询。
- **出售价按累计花费算。** 塔记住 `invested`（建造费 + 所有升级费），出售价 = `invested × sell_ratio`。
- **弹道不自己找父节点。** 塔生成弹道后发出 `fired(projectile)` 信号，由 `Level` 放进 `WorldRoot/Projectiles`。士兵同理（`soldier_spawned`），放进 `WorldRoot/Enemies`，和敌人排在同一层做前后遮挡。
- **选目标规则：** 射程内沿路线走得最远的敌人。石环阵跳过飞行单位。

**`scenes/level/tower.gd`**

```gdscript
class_name Tower
extends Node2D

## 一座已建成的塔。射击型塔（弓箭/法师/石环）自己找目标并发出 fired 信号；
## 兵营不射击，负责生成士兵。升级、出售的金币结算在 Level 里。

signal fired(projectile: Node2D)             # Level 接到后放进 WorldRoot/Projectiles
signal soldier_spawned(soldier: Node2D)      # Level 接到后放进 WorldRoot/Enemies（和敌人同层做前后遮挡）

const PROJECTILE_SCENE := preload("res://scenes/level/projectile.tscn")
const SOLDIER_SCENE := preload("res://scenes/level/soldier.tscn")
const ATLAS_FPS := 12.0
const MUZZLE := Vector2(0, -70)              # 弹道出发点，相对塔底

static var show_range := false               # F7：是否画出射程圈

var data: Dictionary = {}
var spot: BuildSpot
var level_index := 0         # data["levels"] 的下标，0 = 1 级
var invested := 0            # 建造 + 升级累计花费，出售价按它算

var _lv: Dictionary = {}     # 当前等级的数据
var _cooldown := 0.0
var _soldiers: Array[Node2D] = []

@onready var body: Sprite2D = $Body
@onready var shooter: AtlasAnimator = $Shooter

## 只存参数，初始化在 _ready()。Level 在 add_child() 之前设好 level_index 和 invested。
func setup(tower_data: Dictionary, build_spot: BuildSpot) -> void:
	data = tower_data
	spot = build_spot

func _ready() -> void:
	apply_level()

func current_level() -> Dictionary:
	return _lv

func level_name() -> String:
	return DataDB.text(_lv["name_key"])

func range_px() -> float:
	return float(_lv["range"])

## 下一级的建造费；已满级返回 -1
func upgrade_cost() -> int:
	if level_index >= data["levels"].size() - 1:
		return -1
	return int(data["levels"][level_index + 1]["cost"])

func sell_value() -> int:
	return int(invested * float(data["sell_ratio"]))

## 按 level_index 刷新塔身、射手、士兵。建造和升级后都调用它。
func apply_level() -> void:
	_lv = data["levels"][level_index]
	var atlas: String = data["atlas"]
	AtlasDB.apply_to(body, atlas, DataDB.sequence(atlas, _lv["body_group"])[0])
	if _lv.has("shooter_group"):
		var offset: Array = _lv.get("shooter_offset", [0, -70])
		shooter.position = Vector2(offset[0], offset[1])
		shooter.atlas_name = atlas
		shooter.setup({"idle": DataDB.sequence(atlas, _lv["shooter_group"])}, "idle", ATLAS_FPS)
	if _lv.has("soldier_group"):
		_respawn_soldiers()
	queue_redraw()

func _process(delta: float) -> void:
	if not data.has("projectile_group"):
		return                               # 兵营不射击
	_cooldown -= delta
	if _cooldown > 0.0:
		return
	var target := _find_target()
	if target != null:
		_shoot(target)
		_cooldown = float(_lv["attack_interval"])

## 射程内走得最远的敌人。石环阵打不到飞行单位（hits_flying = false）。
func _find_target() -> Enemy:
	var best: Enemy = null
	for node in get_tree().get_nodes_in_group("enemies"):
		var enemy := node as Enemy
		if enemy == null or enemy.dead:
			continue
		if enemy.data["stats"].get("flying", false) and not data.get("hits_flying", true):
			continue
		if enemy.global_position.distance_to(global_position) > range_px():
			continue
		if best == null or enemy.progress > best.progress:
			best = enemy
	return best

func _shoot(target: Enemy) -> void:
	var atlas: String = data["atlas"]
	var projectile: Node2D = PROJECTILE_SCENE.instantiate()
	projectile.setup(
		global_position + MUZZLE, target,
		float(_lv["damage"]), _lv["damage_type"],
		atlas, DataDB.sequence(atlas, data["projectile_group"]),
		float(_lv.get("area_radius", 0.0))
	)
	fired.emit(projectile)

func _respawn_soldiers() -> void:
	for s in _soldiers:
		if is_instance_valid(s):
			s.queue_free()
	_soldiers.clear()
	for i in int(_lv["soldier_count"]):
		var soldier: Node2D = SOLDIER_SCENE.instantiate()
		soldier.setup(self, i)
		_soldiers.append(soldier)
		soldier_spawned.emit(soldier)

func _draw() -> void:
	if show_range and data.has("projectile_group"):
		draw_arc(Vector2.ZERO, range_px(), 0.0, TAU, 64, Color(1, 1, 1, 0.35), 2.0)
```

**`scenes/level/projectile.tscn`**

```text
Projectile (Node2D)
└─ Sprite2D
```

**核心思路**

- 弹道一直追着目标飞（追踪弹），到达后结算伤害。
- 单帧弹道（箭矢）旋转到飞行方向；多帧弹道（法师弹、石块）循环播放帧动画。
- 石环阵的弹道有 `area_radius`：落点附近的敌人都受伤；目标中途死了也会照常落地。
- `setup()` 在加入场景树之前调用，但位置要等 `_ready()` 再设置——那时才有正确的父节点，`global_position` 才是准的。

**`scenes/level/projectile.gd`**

```gdscript
extends Node2D

## 一枚弹道。一直追着目标飞，到达后造成伤害。
## 单帧弹道（箭矢）朝向飞行方向旋转；多帧弹道（法师弹、石块）循环播放帧动画。

const HIT_DISTANCE := 12.0
const ANIM_FPS := 20.0
const TARGET_HEIGHT := Vector2(0, -24)      # 瞄准敌人身体而不是脚底

var target: Node2D
var damage := 0.0
var speed := 600.0
var damage_type := "physical"
var area_radius := 0.0                      # > 0 表示范围伤害（石环阵）

var _from := Vector2.ZERO
var _frames: Array[AtlasFrame] = []
var _index := 0
var _clock := 0.0

@onready var sprite: Sprite2D = $Sprite2D

## 只存参数；位置和贴图在 _ready() 里设置（那时已经有了父节点，global_position 才准确）。
func setup(from: Vector2, to: Node2D, dmg: float, dtype: String,
		atlas: String, frame_names: Array[String], area := 0.0, spd := 600.0) -> void:
	_from = from
	target = to
	damage = dmg
	damage_type = dtype
	area_radius = area
	speed = spd
	_frames = AtlasDB.get_animation_frames(atlas, frame_names)

func _ready() -> void:
	global_position = _from
	if not _frames.is_empty():
		sprite.texture = _frames[0].texture

func _process(delta: float) -> void:
	_animate(delta)
	if not is_instance_valid(target) or target.dead:
		if area_radius <= 0.0:
			queue_free()                    # 目标已经死了，箭矢消失
			return
	var to := target.global_position + TARGET_HEIGHT
	var to_target := to - global_position
	var step := speed * delta
	if to_target.length() <= step + HIT_DISTANCE:
		global_position = to
		_hit()
		return
	global_position += to_target.normalized() * step
	if _frames.size() == 1:
		rotation = to_target.angle() + PI      # 箭矢素材默认朝左，所以加 PI

func _animate(delta: float) -> void:
	if _frames.size() <= 1:
		return
	_clock += delta
	if _clock >= 1.0 / ANIM_FPS:
		_clock = 0.0
		_index = (_index + 1) % _frames.size()
		sprite.texture = _frames[_index].texture

func _hit() -> void:
	if area_radius > 0.0:
		for node in get_tree().get_nodes_in_group("enemies"):
			var enemy := node as Enemy
			if enemy != null and not enemy.dead \
					and enemy.global_position.distance_to(global_position) <= area_radius:
				enemy.take_damage(damage, damage_type)
	elif is_instance_valid(target) and not target.dead:
		target.take_damage(damage, damage_type)
	queue_free()
```

#### 5.10.1 建塔菜单 `scenes/ui/tower_build_menu.gd`

四个塔按钮围在建塔点四周。按钮在代码里按 `DataDB.tower_ids()` 生成，不需要在场景里手摆。

```gdscript
extends Control

signal tower_chosen(spot: BuildSpot, tower_id: String)

## 四个按钮相对建塔点的位置：左、上、右、下（顺序同 data 里塔 id 的字母顺序）
const OFFSETS := [Vector2(-150, -56), Vector2(-56, -126), Vector2(38, -56), Vector2(-56, 24)]

var _spot: BuildSpot
var _buttons: Dictionary = {}     # tower_id -> {"button": TextureButton, "cost": int}

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE     # 根节点不拦截点击，只让按钮接收
	for id in DataDB.tower_ids():
		var data := DataDB.tower(id)
		var cost := int(data["levels"][0]["cost"])
		var btn := TextureButton.new()
		AtlasDB.apply_to(btn, data["atlas"], data["preview_frame"])
		btn.position = OFFSETS[_buttons.size()]
		btn.pressed.connect(_on_pressed.bind(id))
		btn.tooltip_text = "%s\n%d 金币" % [DataDB.text(data["levels"][0]["name_key"]), cost]
		add_child(btn)
		_buttons[id] = {"button": btn, "cost": cost}
	visible = false

func open(spot: BuildSpot, gold: int) -> void:
	_spot = spot
	position = spot.global_position
	for id in _buttons:
		_buttons[id]["button"].visible = spot.can_build(id)
	refresh(gold)
	show()

## 金币变化时由 Level 的 gold_changed 信号调用
func refresh(gold: int) -> void:
	for id in _buttons:
		_buttons[id]["button"].disabled = gold < int(_buttons[id]["cost"])

func _on_pressed(tower_id: String) -> void:
	tower_chosen.emit(_spot, tower_id)
```

#### 5.10.2 塔信息面板 `scenes/ui/tower_info_panel.tscn`

照「约定 4」自己写，和 `Level` 的接口是固定的：

| 方向 | 接口 | 说明 |
|---|---|---|
| Level → 面板 | `open(tower: Tower, gold: int)` | 显示在塔的旁边，刷新内容 |
| Level → 面板 | `refresh(gold: int)` | 金币变化时刷新「升级」按钮是否可用 |
| 面板 → Level | `signal upgrade_pressed(tower: Tower)` | `Level.upgrade_tower()` 会处理，返回 `false` 表示不能升级 |
| 面板 → Level | `signal sell_pressed(tower: Tower)` | `Level.sell_tower()` 会处理 |

面板上显示：塔名（`tower.level_name()`）、当前等级的数值、升级按钮（文字是 `upgrade_cost()`，满级时禁用）、出售按钮（文字是 `sell_value()`）。

**步骤**

1. 先只做弓箭塔：建 `tower.tscn`、`projectile.tscn`，写 `tower.gd`、`projectile.gd`，恢复 `level_controller.gd` 里注释掉的部分。
2. 写建塔菜单，在 `level.tscn` 的 `UILayer` 下用场景实例替换占位的 `Control`。
3. 验证弓箭塔能杀死敌人、赏金到账之后，再做法师塔和石环阵（只是数据不同，代码不用改）。
4. 写塔信息面板，接上升级和出售。

**验收**：建塔扣钱、射箭、击杀加钱；金币不足时按钮变灰；升级和出售的金额正确；出售后建塔点恢复为空；石环阵打不到飞行敌人。

---

### 5.11 兵营与士兵（M7）

**效果**

```text
建兵营 → 兵营旁的集结点出现 3 个士兵 → 地面敌人靠近时士兵上前拦住 → 近战 → 士兵阵亡后过几秒重生
```

**核心思路**

- **「拦截」是敌人和士兵之间的一份登记。** 士兵贴到敌人身边后调用 `enemy.add_blocker(self)`；敌人只要登记表不为空就停下不动，并按攻击间隔打登记表里的第一个士兵。士兵阵亡或被移除时调用 `remove_blocker`，登记表空了敌人就继续走。
- **一对一。** 一个士兵同时只拦一个敌人，一个敌人同时只被一个士兵拦住（`Enemy.can_be_blocked()`）。士兵发现目标已被别人拦住，就另找一个。
- 飞行敌人和不可拦截的敌人不会被拦：`can_be_blocked()` 返回 false，士兵会直接跳过。
- 士兵放在 `WorldRoot/Enemies` 层，和敌人一起按脚底高度排前后遮挡。
- 阵亡的士兵不销毁，只是隐藏并倒数；重生时回到自己的站位。兵营升级时所有士兵重新生成，使用新的数值。

**节点树** `scenes/level/soldier.tscn`

```text
Soldier (Node2D)
└─ AtlasAnimator (Node2D)            script = atlas_animator.gd
   └─ Sprite2D
```

**资源清单**

| 用途 | atlas | 帧名 / 组名 | 尺寸 |
|---|---|---|---|
| 兵营塔身 | `go_towers` | 动画组 `barracks_towers_layer1`（5 帧：0001 / 0026 / 0051 / 0076 / 0101），2–3 级用 `barracks_towers_layer2`（29 帧） | 152×127 |
| 士兵 | `go_towers` | 动画组 `soldiers_123`（77 帧） | 画布 76×65 |
| 集结点标记（可选） | `gui_common` | `rally_circle` | 193×193 |
| 士兵战斗音 | — | `Sound_SoldiersFighting-01..05.ogg` | — |

**`scenes/level/soldier.gd`**

```gdscript
class_name Soldier
extends Node2D

## 兵营的士兵。守在集结点附近；有地面敌人靠近就上去拦住它近战；死亡后过一段时间在集结点重生。
## 拦截规则：一个士兵同一时间只拦一个敌人，一个敌人同一时间只被一个士兵拦住。

const ENGAGE_RANGE := 150.0      # 敌人离集结点多远内会被拦截
const ATTACK_RANGE := 28.0
const ANIM_FPS := 14.0
const RALLY_OFFSET := Vector2(40, 8)                                 # 集结点，相对兵营
const SLOTS := [Vector2(-14, -8), Vector2(16, -16), Vector2(0, 10)]  # 士兵在集结点周围的站位

var tower: Node2D              # 所属兵营
var home := Vector2.ZERO       # 自己的站位
var hp := 1.0

var _max_hp := 1.0
var _damage := 5.0
var _respawn_time := 5.0
var _attack_interval := 1.0
var _speed := 70.0
var _target: Enemy = null
var _attack_clock := 0.0
var _respawn_clock := 0.0      # > 0 表示阵亡，等待重生

@onready var anim: AtlasAnimator = $AtlasAnimator

## 只存参数。由 Tower 在 add_child() 之前调用；Level 会把士兵放进和敌人同一个父节点。
func setup(owner_tower: Node2D, slot_index: int) -> void:
	tower = owner_tower
	var lv: Dictionary = tower.current_level()
	_max_hp = float(lv["soldier_hp"])
	_damage = float(lv["soldier_damage"])
	_respawn_time = float(lv["respawn_time"])
	_attack_interval = float(lv.get("attack_interval", 1.0))
	hp = _max_hp
	home = tower.position + RALLY_OFFSET + SLOTS[slot_index % SLOTS.size()]

func _ready() -> void:
	var atlas: String = tower.data["atlas"]
	var frames := DataDB.sequence(atlas, tower.current_level()["soldier_group"])
	anim.atlas_name = atlas
	anim.setup({"walk": frames, "attack": frames.slice(0, 9)}, "walk", ANIM_FPS)
	position = home

func _process(delta: float) -> void:
	if _respawn_clock > 0.0:
		_respawn_clock -= delta
		if _respawn_clock <= 0.0:
			_revive()
		return
	_pick_target()
	if _target == null:
		_return_home(delta)
		return
	if global_position.distance_to(_target.global_position) > ATTACK_RANGE:
		_move(_target.global_position - global_position, delta)
		return
	# 已经贴身：登记为拦截者，然后按攻击间隔出手
	_target.add_blocker(self)
	anim.play("attack")
	_attack_clock -= delta
	if _attack_clock <= 0.0:
		_attack_clock = _attack_interval
		_target.take_damage(_damage, "physical")

func take_damage(amount: float, _type: String) -> void:
	if _respawn_clock > 0.0:
		return
	hp -= amount
	if hp <= 0.0:
		_die()

# ---- 内部 ----

## 当前目标失效（死了 / 被别的士兵拦住）时，在集结点附近另找一个能拦的敌人
func _pick_target() -> void:
	if _target != null and is_instance_valid(_target) and not _target.dead \
			and (_target.is_blocked_by(self) or _target.can_be_blocked()):
		return
	_target = null
	var best_d := ENGAGE_RANGE
	for node in get_tree().get_nodes_in_group("enemies"):
		var enemy := node as Enemy
		if enemy == null or not enemy.can_be_blocked():
			continue
		var d := enemy.global_position.distance_to(home)
		if d <= best_d:
			best_d = d
			_target = enemy

func _move(direction: Vector2, delta: float) -> void:
	position += direction.normalized() * _speed * delta
	anim.play("walk")
	if absf(direction.x) > 1.0:
		anim.flip_h = direction.x < 0.0

func _return_home(delta: float) -> void:
	var to_home := home - position
	if to_home.length() > 4.0:
		_move(to_home, delta)

func _die() -> void:
	if is_instance_valid(_target):
		_target.remove_blocker(self)
	_target = null
	_respawn_clock = _respawn_time
	hide()

func _revive() -> void:
	hp = _max_hp
	position = home
	show()
```

士兵的「走」和「攻击」两段动画目前都取自同一组帧（攻击取前 9 帧），是占位做法；看过动图、分清哪些帧是攻击之后，把区间改对即可。

**验收**：兵营能拦住地面敌人；飞行敌人不被拦；士兵全部阵亡后敌人继续前进；士兵过几秒后重生。

---

### 5.12 胜负 / 暂停 / 存档（M8）

**效果**

```text
胜利：星星动画 + [继续] [重试]
失败：defeat 底图 + [重试] [退出]
暂停：pause_base + [继续] [重开] [退出]
```

![10-victory](images/10-victory.png)

> 上图由 `tools/make_mockups.py` 用原版图集帧 + 字体按本文坐标拼成。改布局后重跑该脚本即可更新。

![11-defeat](images/11-defeat.png)

> 失败界面的文字位置：`defeat_bg_notxt` 中间的深色矩形是预留的文字区，标题放这里。

**资源清单**

| 用途 | atlas | 帧名 | 尺寸 |
|---|---|---|---|
| 胜利徽章 | `gui_common` | `victoryBadges_notxt_0001..0003` | 658×516 |
| 星星动画 | `gui_common` | `victoryStars_0001..0054` | 41×38 起 |
| 单颗星 | `gui_common` | `victory_star` | 30×26 |
| 失败底图 | `gui_common` | `defeat_bg_notxt` | 574×427 |
| 暂停底板 | `gui_common` | `pause_base` | 72×75 |
| 大按钮边框 | `gui_common` | `button_border_large_0001/0002` | |
| 继续/重开装饰 | `gui_common` | `button_continue_chains` / `button_restart_chains` | |
| 胜利音乐 | — | `kro_bgmusic_victory[master_03-11].ogg` | — |
| 星星音效 | — | `Sound_WinStars.ogg` | — |
| 失败音效 | — | `Sound_QuestFailed.ogg` | — |

**胜负逻辑已经在 `level_controller.gd` 里**（`_finish()`），这一步只需要做界面：

| 触发 | `Level` 的行为 |
|---|---|
| 最后一波清完 | `_finish(true)`：按剩余生命算星星（≥18 三星，≥10 两星，否则一星），`SaveManager.record_win()` 存档 |
| 生命归零 | `_finish(false)` |
| 两者都会 | 暂停整棵场景树，调用 `result_screen.open(won, stars, stage)` |

**暂停和结算界面要注意的一点**：游戏是通过 `get_tree().paused = true` 暂停的，暂停后默认所有节点都停止处理，包括界面按钮。所以 `PauseMenu` 和 `ResultScreen` 两个节点的 **`process_mode` 必须设为 `When Paused`**，它们的按钮才能点。离开关卡时不用手动恢复：`ScreenRouter.goto()` 会先把暂停解除。

**结算界面 `scenes/ui/result_screen.tscn`**

| 方向 | 接口 |
|---|---|
| Level → 界面 | `open(won: bool, stars: int, stage: Dictionary)` |
| 界面 → Level | 「继续」调用 `level.quit_to_map()`；「重试」调用 `level.restart()` |

胜利时播放 `victoryStars_*` 动画并依次显示星星；失败时显示 `defeat_bg_notxt` 和关卡名。

**暂停菜单 `scenes/ui/pause_menu.tscn`**

显示和隐藏由 `Level.toggle_pause()` 负责（设置它的 `visible`）。界面里的按钮：「继续」调用 `level.toggle_pause()`，「重开」调用 `level.restart()`，「退出」调用 `level.quit_to_map()`。

**存档**

`SaveManager.current_slot` 记录本局用的是哪个存档槽（进关卡时由 `ScreenRouter.pending_slot` 传进来）。通关时 `SaveManager.record_win(stage_id, stars)` 写入 `stages[stage_id] = {"completed": true, "stars": n}`，并保留历史最好的星星数。世界地图用 `SaveManager.stage_stars(stage_id)` 读取。

**验收**：通关显示星星，回到世界地图后第一关显示同样的星星数；生命归零显示失败界面；暂停、继续、重开正常；重试后从第一波重新开始，金币和生命回到初始值。

---

### 5.13 教程 / 通知 / 音效（M9）

**资源清单**

| 用途 | atlas | 帧名 | 尺寸 |
|---|---|---|---|
| 「点这里」气泡 | `gui_tutorial` | `balloon_clickhere_bg` | 268×63 |
| 「在这里建塔」 | `gui_tutorial` | `balloon_buildhere_bg` | 243×86 |
| 「下一波」 | `gui_tutorial` | `balloon_nextwave_bg` | 345×117 |
| 教程整页 | `gui_tutorial` | `tutorial_slide1_notxt..3` | 680×498 |
| 新敌人标题 | `gui_notifications_common` | `notifications_tit_newenemy_bg` | 360×100 |
| 敌人警报图标 | `gui_notifications_common` | `alert_creep_notxt_0001..0040` | 95×83 |
| 新敌人拍立得 | `gui_notifications_common` | `notifications_polaroid_overlay` | 330×302 |
| 通知开 / 关 | — | `Sound_NotificationOpen.ogg` / `Sound_NotificationClose.ogg` | — |
| 下一波来袭 | — | `Sound_WaveIncoming.ogg` | — |
| 下一波可以提前召唤 | — | `Sound_NextWaveReady.ogg` | — |

**步骤**

1. **教程**：做一个 `tutorial_controller.tscn`（挂在 `UILayer` 下，`process_mode = When Paused`），按关卡进度依次显示三个气泡：
   - 开局：`balloon_clickhere_bg` 指向第一个建塔点。显示期间调用 `get_tree().paused = true`，让敌人先不出动。
   - 玩家打开建塔菜单后，换成 `balloon_buildhere_bg`。
   - 第一座塔建成之后，解除暂停，显示 `balloon_nextwave_bg` 指向「下一波」按钮。
   - 教程只在新存档第一次进第一关时显示：在存档里记一个标记（例如 `seen_tutorial`）。
2. **通知**：监听 `WaveManager` 的 `enemy_spawned` 信号；某种敌人第一次出现时，用 `notifications_tit_newenemy_bg` + `notifications_polaroid_overlay` 弹出「新敌人」，名字取 `DataDB.text(enemy.data["name_key"])`。用一个集合记录已经提示过的敌人 id，避免重复弹。
3. **音效**：下表列出每个时机对应的调用位置和文件名。播放函数都是 `Audio.play_sfx("文件名")`。

| 时机 | 加在哪里 | 文件名 |
|---|---|---|
| 打开建塔菜单 / 塔面板 | `Level._unhandled_input()` | `Sound_GUIOpenTowerMenu.ogg` |
| 建塔 | `Level.build_tower()` | `Sound_TowerBuilding.ogg` |
| 升级 | `Level.upgrade_tower()` | `Sound_GUIBuyUpgrade.ogg` |
| 出售 | `Level.sell_tower()` | `Sound_TowerSell.ogg` |
| 敌人到终点 | `Level._on_enemy_escaped()` | `Sound_LooseLife.ogg` |
| 本波开始出敌人 | `Level`（连接 `wave_manager.wave_started`） | `Sound_WaveIncoming.ogg` |
| 进入倒计时、可以提前召唤 | `Level`（连接 `wave_manager.wave_cleared`） | `Sound_NextWaveReady.ogg` |
| 弓箭射击 | `Tower._shoot()`（`projectile_group == "arrow"` 时） | `Sound_ArrowRelease2.ogg` |
| 法师射击 | 同上（`mage_proy`） | `Sound_MageShot.ogg` |
| 石环阵落地 | `Projectile._hit()`（`area_radius > 0` 时） | `Sound_Bomb1.ogg` |
| 士兵近战 | `Soldier._process()` 里每次出手 | `Sound_SoldiersFighting-01.ogg` … `-05.ogg`（随机选一个） |
| 敌人死亡 | `Enemy._die()` | `Sound_EnemyGoblinDead.ogg` / `Sound_EnemyOrcDead.ogg` / `Sound_EnemyBigDead.ogg` |
| 胜利、失败 | `ResultScreen.open()` | `Sound_WinStars.ogg` / `Sound_QuestFailed.ogg` |

**验收**：教程不挡操作，只出现一次；通知不重复弹出；音效不爆音。

---

## 6. 数据 Schema 汇总

| 文件 | 用途 | 数据来源 |
|---|---|---|
| `data/stages/stage01.json` | 背景、初始金币/生命、路径、建塔点 | 名称真实；路径/数值占位 |
| `data/waves/stage01.json` | 波次表 | **全部占位**，资源包里没有 |
| `data/enemies/*.json` | 敌人属性 + 动画帧区间 | 名称真实；数值占位 |
| `data/towers/{archer,barracks,mage,rock_thrower}.json` | 塔等级/价格/伤害/射程 | 名称真实；数值占位 |
| `data/map/campaign.json` | 地图节点、解锁、缩略图帧名 | 名称真实；坐标占位 |
| `data/strings/zh-Hans.json` + `en.json` | 界面文本 | **全部真实**，`tools/build_strings.py` 生成 |
| `docs/save-format.md` | 存档结构 | **全部真实**，来自本机 `slot_1.lua` |

每个文件有哪些字段、代码怎么用，见 5.7（关卡）、5.8（敌人）、5.9（波次）、5.10（塔）。**这些文件以磁盘上的为准**，本文不再内嵌它们的副本，避免两边不一致。
| `data/atlas/*.json` | 图集帧坐标 | **全部真实**，工具生成 |
| `data/sequences/*.json` | 动画分组帧名 | **全部真实**，工具生成 |

### 数值占位说明

带 `_placeholder` 或 `confidence: "low"` 的字段是占位值，代码里必须从 JSON 读，不能在脚本里硬编码。这样以后拿到真实数值只需改 JSON。

| 字段 | 当前值 | 怎么得到真实值 |
|---|---|---|
| `initial_gold` | 180 | 进游戏第一关，看开局金币 |
| `initial_lives` | 20 | 同上，看心形数量 |
| 塔 `cost` / `damage` / `range` | 近似 | 进游戏看塔面板 |
| 敌人 `hp` / `speed` / `bounty` | 近似 | 进游戏观察/查 wiki |
| `waves` | 近似 | 录一局第一关，数每波敌人 |
| `paths` / `build_spots` | 示意 | `tools/layout_marker.py` |

### 文本键（已生成）

`data/strings/zh-Hans.json` 和 `en.json` 由 `tools/build_strings.py` 从游戏字符串表生成，包含 36 个键：

```json
{
  "DIFFICULTY_EASY": "休闲",
  "DIFFICULTY_NORMAL": "普通",
  "DIFFICULTY_HARD": "老兵",
  "DIFFICULTY_SELECTION_EASY_DESCRIPTION": "策略游戏新手！",
  "ENEMY_GNOLL_GNAWER_NAME": "豺狼人咬噬者",
  "LEVEL_1_TITLE": "灰鸦港口",
  "LEVEL_1_HEROIC": "英雄模式描述 1",
  "LEVEL_1_IRON_UNLOCK": "无弓兵\n无法师塔",
  "TOWER_ARCHER_1_NAME": "猎人之树",
  "TOWER_BARRACK_1_NAME": "防御者兵营",
  "TOWER_MAGE_1_NAME": "秘法师高台",
  "TOWER_ROCK_THROWER_1_NAME": "石环阵"
}
```

**不要手写这些值**。要加键就改 `tools/build_strings.py` 的 `KEYS` 列表后重跑。

> `MENU_START` / `MENU_OPTIONS` 这类键在游戏字符串表里不存在（菜单文字是预烘焙图 `main_menu_t_*_zh-Hans`），所以 `build_strings.py` 会在 stderr 提示，需要手写或直接用图。

---

## 7. 标注第一关

```bash
tools/.venv/Scripts/python tools/layout_marker.py --stage stage01
```

- 左键添加路径点；右键撤销上一点；`P` 回到路径模式（默认）；`B` 切到建塔点模式；`N` 新建一条路径；`S` 保存；`Q` 或 `Esc` 退出。
- 输出 `tools/_tmp/stage01_layout.json`，粘进 `data/stages/stage01.json`。
- Godot 里 `F6` 看调试红线。

---

## 8. 调试

| 键 | 功能 |
|---|---|
| `F1` | 金币 +100 |
| `F2` | 生成测试敌人 |
| `F3` | 杀死所有敌人 |
| `F4` | 立即胜利 |
| `F5` | 立即失败 |
| `F6` | 显示/隐藏路径线 |
| `F7` | 显示/隐藏建塔范围 |

把下面的脚本保存为 `scripts/util/debug_keys.gd`，在 `level.tscn` 里加一个 `Node` 子节点（命名 `DebugKeys`）并挂上它。它只调用 `Level` 的公开方法，所以关卡逻辑不需要为调试做任何特殊处理。

```gdscript
extends Node

## 挂在 Level 下，只在编辑器里运行时生效。只调用 Level 的公开方法。

var level: Node2D

func _ready() -> void:
	level = get_parent()
	set_process_unhandled_key_input(OS.has_feature("editor"))

func _unhandled_key_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key == null or not key.pressed or key.echo:
		return
	match key.keycode:
		KEY_F1:
			level.add_gold(100)
		KEY_F2:
			level.wave_manager.spawn_extra("gnoll_gnawer", "main")
		KEY_F3:
			for node in get_tree().get_nodes_in_group("enemies"):
				node.take_damage(99999.0, "magic")
		KEY_F4:
			level._finish(true)
		KEY_F5:
			level._finish(false)
		KEY_F6:
			level.path_layer.visible = not level.path_layer.visible
		KEY_F7:
			Tower.show_range = not Tower.show_range
			for tower in level.get_node("WorldRoot/Towers").get_children():
				tower.queue_redraw()
```

---

## 9. 常见坑

1. **图集黑边**：`AtlasTexture.filter_clip = true`；PNG 导入关 mipmap。
2. **帧偏移**：不要自己拼 `AtlasTexture`。用 `AtlasDB.get_frame()`：界面控件直接用返回的 `texture`；`Sprite2D` 的 `offset` 设为 `foot_offset`。
3. **Godot 卡顿**：`_assets` 必须 `.gdignore`；不要把整个 `sounds/files` 复制进 `assets/`。
4. **UI 点穿**：世界点击用 `_unhandled_input`；UI 用 `Control` 鼠标过滤。
5. **暂停后 UI 不能点**：UI `process_mode = WHEN_PAUSED`。
6. **背景错位**：1980 背景 + 1920 视口，`WorldRoot.position=(-30,0)`。
7. **敌人抖动**：用 `progress` 像素 + `sample_baked`，不要叠加 `PathFollow2D`。
8. **信号重复**：`_ready` 连、`_exit_tree` 断，或 `CONNECT_ONE_SHOT`。
9. **塔打已死目标**：`is_instance_valid(target) and not target.dead`。
10. **音频路径有 `[` `]`**：GDScript 字符串没问题，别用 shell 拼接。
11. **音频文件名**：以 `assets/audio/` 里实际存在的文件名为准（见附录 B）。原版的界面音效大多叫 `Sound_xxx`，**不带** `GUI`，例如建塔是 `Sound_TowerBuilding.ogg`。
12. **先 `setup()` 就报空对象**：`setup()` 里不要碰 `@onready` 变量和子节点，那些放到 `_ready()`（见 3.2 约定 3）。
13. **暂停后按钮点不动**：暂停菜单、结算界面的 `process_mode` 必须是 `When Paused`。
14. **命令行运行报「找不到类型 AtlasFrame」**：`class_name` 要靠编辑器打开一次工程来登记，先在编辑器里打开工程。
15. **导出后读不到数据**：`data/` 下都是 `.json`，默认不会被打进导出包。导出预设的「包含过滤器」里要加上 `data/*.json`，或者 `*.json`。

---

## 10. 第一版完成标准

- 启动 → Splash → 主菜单 → 选槽 → 世界地图 → 第一关 → 加载 → 战斗 → 胜负 → 回地图。
- 第一关：路径/塔位贴合原版；6 波 gnoll；四类塔可建/升级/出售；HUD 正常；暂停/重开正常；星星保存。
- 无 Godot 报错；`_assets`、`assets/atlas`、`assets/audio`、`assets/fonts` 没进 git。

---

## 11. 当前进度与下一步

### 已完成（M0）

- 目录标准化：`assets/`、`data/`、`scenes/`、`scripts/`、`autoload/`。
- 17 个图集解出：`data/atlas/*.json` + `assets/atlas/*.png`（30 页）。
- 动画分组：`data/sequences/*.json`。
- 58 个音频 + 5 个字体在 `assets/`。
- 工具：`atlas_extract.py`、`anim_split.py`、`copy_media.py`、`layout_marker.py`。

### 下一步

1. **M1**：写 5 个 autoload + `boot.tscn`，确认 `AtlasDB.get_frame` 能取帧。
2. 用 `layout_marker.py` 标第一关，填 `data/stages/stage01.json`。
3. **M2 → M3**：主菜单/选项/制作人员 → 地图/关卡选择/加载。
4. **M4 → M9**：第一关外壳 → 敌人 → 波次 → 塔 → 兵营 → 胜负 → 教程。

### 仍需人工补

| 缺口 | 怎么补 |
|---|---|
| 关卡路径/建塔点 | `layout_marker.py` |
| 波次表 | 观察原版或查资料，先近似 |
| 敌人/塔数值 | 占位数值，后续调 |
| 动画语义区间 | 看 `tools/_previews/strips/**/*.gif`，填 `animations` |
| `main_icons_*` / `special_icons_*` 编号含义 | 看联系表逐个核对 |
| `stage_thumbs_*` 与关卡编号 | 对照世界地图截图 |
| 文本 | 已解码出 36 个键（`data/strings/`）；要加键就改 `tools/build_strings.py` 的 `KEYS` 后重跑 |

---

> 本文目标是“照着做就能跑”。如果某一步和实际 Godot 表现不一致，以 `tools/_previews` 里的图为准，再回头改本文。

---

<!-- BEGIN ASSET APPENDIX (generated by tools/gen_asset_appendix.py) -->

## 附录 A：资源引用总表

> 本附录由 `tools/gen_asset_appendix.py` 生成，不要手改。
> 所有 `AtlasDB.get_frame(...)` 都在 `autoload/atlas_db.gd` 里实现；
> 返回的 `AtlasFrame` 有 `.texture`（已补回透明边的 AtlasTexture，尺寸等于原始画布）、`.size`（原始画布）、`.foot_offset`（给 `Sprite2D.offset` 用）。

**统一用法**：

```gdscript
var f := AtlasDB.get_frame("<atlas>", "<frame>")
if f != null:
    $Sprite.texture = f.texture      # Sprite2D
    $Sprite.offset = f.foot_offset   # Sprite2D 需要：画布底边中点落在节点原点
    # 界面控件直接用：AtlasDB.apply_to($Tex, "<atlas>", "<frame>")
    # f.texture 已经补回透明边，尺寸就是原始画布 f.size
```

**整页直接加载**（背景/加载图这类单帧整页）：

```gdscript
var tex: Texture2D = load("res://assets/atlas/<page>.png")
```

#### 启动画面 — `screen_splash`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `logo_image` | 303×282 | `screen_splash-1.png` | `AtlasDB.get_frame("screen_splash", "logo_image")` |
| `logo_text` | 626×268 | `screen_splash-1.png` | `AtlasDB.get_frame("screen_splash", "logo_text")` |
| `logo_image_shine_0001` | 213×126 | `screen_splash-1.png` | `AtlasDB.get_frame("screen_splash", "logo_image_shine_0001")` |
| `logo_image_shine_0003` | 264×179 | `screen_splash-1.png` | `AtlasDB.get_frame("screen_splash", "logo_image_shine_0003")` |
| `logo_image_shine_0005` | 288×187 | `screen_splash-1.png` | `AtlasDB.get_frame("screen_splash", "logo_image_shine_0005")` |

#### 主菜单：背景与按钮 — `screen_slots`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `main_menu_bg` | 1920×1080 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "main_menu_bg")` |
| `main_menu_subtitle_cn` | 371×60 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "main_menu_subtitle_cn")` |
| `main_menu_slots_bg` | 279×385 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "main_menu_slots_bg")` |
| `main_menu_banner_bg` | 485×487 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "main_menu_banner_bg")` |
| `main_menu_start_normal` | 231×115 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "main_menu_start_normal")` |
| `main_menu_start_down` | 228×109 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "main_menu_start_down")` |
| `main_menu_options_normal` | 219×107 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_options_normal")` |
| `main_menu_options_down` | 217×100 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_options_down")` |
| `main_menu_credits_normal` | 196×85 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_credits_normal")` |
| `main_menu_credits_down` | 191×80 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_credits_down")` |
| `main_menu_quit_normal` | 171×70 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_quit_normal")` |
| `main_menu_quit_down` | 169×63 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_quit_down")` |
| `main_menu_slot_normal` | 200×105 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_slot_normal")` |
| `main_menu_slot_down` | 196×100 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_slot_down")` |
| `main_menu_slot_close_normal` | 26×26 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "main_menu_slot_close_normal")` |
| `main_menu_slot_close_hover` | 32×32 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "main_menu_slot_close_hover")` |
| `main_menu_slot_close_down` | 26×25 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "main_menu_slot_close_down")` |
| `homeMenu_confirm_menu_0001` | 671×218 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "homeMenu_confirm_menu_0001")` |

#### 主菜单：中文预烘焙文字 — `screen_slots`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `main_menu_t_start_normal_zh-Hans` | 138×68 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_t_start_normal_zh-Hans")` |
| `main_menu_t_options_normal_zh-Hans` | 103×52 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_t_options_normal_zh-Hans")` |
| `main_menu_t_new_game_normal_zh-Hans` | 107×36 | `screen_slots-1.png` | `AtlasDB.get_frame("screen_slots", "main_menu_t_new_game_normal_zh-Hans")` |
| `main_menu_t_credits_normal_zh-Hans` | 145×46 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_t_credits_normal_zh-Hans")` |
| `main_menu_t_quit_normal_zh-Hans` | 68×33 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_t_quit_normal_zh-Hans")` |
| `main_menu_t_slot_1_normal_zh-Hans` | 84×31 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_t_slot_1_normal_zh-Hans")` |
| `main_menu_t_slot_2_normal_zh-Hans` | 89×32 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_t_slot_2_normal_zh-Hans")` |
| `main_menu_t_slot_3_normal_zh-Hans` | 89×32 | `screen_slots-2.png` | `AtlasDB.get_frame("screen_slots", "main_menu_t_slot_3_normal_zh-Hans")` |

#### 选项界面 — `view_options`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `options_bg_notxt` | 672×534 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_bg_notxt")` |
| `options_bar` | 396×10 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_bar")` |
| `options_barBg` | 421×33 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_barBg")` |
| `options_button_bg_0001` | 176×68 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_button_bg_0001")` |
| `options_button_bg_0002` | 180×71 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_button_bg_0002")` |
| `options_comboBox_0001` | 187×36 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_comboBox_0001")` |
| `options_comboBox_0002` | 187×36 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_comboBox_0002")` |
| `options_difArrows_0001` | 19×28 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_difArrows_0001")` |
| `options_difArrows_0002` | 18×28 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_difArrows_0002")` |
| `options_sounds_0001` | 47×51 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_sounds_0001")` |
| `options_sounds_0002` | 59×58 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_sounds_0002")` |
| `options_sounds_0003` | 47×51 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "options_sounds_0003")` |
| `select_bg` | 206×36 | `view_options-1.png` | `AtlasDB.get_frame("view_options", "select_bg")` |

#### 制作人员 — `screen_credits`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `credits_new_bg` | 1920×1080 | `screen_credits-1.png` | `AtlasDB.get_frame("screen_credits", "credits_new_bg")` |
| `credits_back_bg_0001` | 312×237 | `screen_credits-1.png` | `AtlasDB.get_frame("screen_credits", "credits_back_bg_0001")` |
| `credits_back_bg_0002` | 308×235 | `screen_credits-1.png` | `AtlasDB.get_frame("screen_credits", "credits_back_bg_0002")` |
| `credits_logo` | 600×243 | `screen_credits-1.png` | `AtlasDB.get_frame("screen_credits", "credits_logo")` |
| `credits_knife` | 257×245 | `screen_credits-1.png` | `AtlasDB.get_frame("screen_credits", "credits_knife")` |

#### 世界地图 / 关卡选择 — `screen_map`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `map_background_0001` | 1920×1080 | `screen_map-1.png` | `AtlasDB.get_frame("screen_map", "map_background_0001")` |
| `stage_thumbs_0001` | 342×246 | `screen_map-2.png` | `AtlasDB.get_frame("screen_map", "stage_thumbs_0001")` |
| `stage_thumbs_0002` | 342×246 | `screen_map-2.png` | `AtlasDB.get_frame("screen_map", "stage_thumbs_0002")` |
| `YellowBar` | 10×372 | `screen_map-5.png` | `AtlasDB.get_frame("screen_map", "YellowBar")` |
| `map_configBtns_0001` | 84×84 | `screen_map-2.png` | `AtlasDB.get_frame("screen_map", "map_configBtns_0001")` |
| `levelSelect_startMode_notxt_0001` | 115×100 | `screen_map-1.png` | `AtlasDB.get_frame("screen_map", "levelSelect_startMode_notxt_0001")` |
| `levelSelect_badges_0001` | 26×24 | `screen_map-2.png` | `AtlasDB.get_frame("screen_map", "levelSelect_badges_0001")` |
| `difficulty_select_bg` | 206×44 | `screen_map-1.png` | `AtlasDB.get_frame("screen_map", "difficulty_select_bg")` |
| `difficulty_select_btn_0001` | 184×45 | `screen_map-1.png` | `AtlasDB.get_frame("screen_map", "difficulty_select_btn_0001")` |
| `difficulty_btns_ilustraciones_0001` | 239×209 | `screen_map-4.png` | `AtlasDB.get_frame("screen_map", "difficulty_btns_ilustraciones_0001")` |
| `mapStarsContainer_numbers_0001` | 16×30 | `screen_map-3.png` | `AtlasDB.get_frame("screen_map", "mapStarsContainer_numbers_0001")` |

#### 加载进度条 — `loading_common`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `loading_bar` | 566×30 | `loading_common-1.png` | `AtlasDB.get_frame("loading_common", "loading_bar")` |
| `loading_barBg_0001` | 577×171 | `loading_common-1.png` | `AtlasDB.get_frame("loading_common", "loading_barBg_0001")` |
| `loading_barBg_0002` | 603×59 | `loading_common-1.png` | `AtlasDB.get_frame("loading_common", "loading_barBg_0002")` |
| `loading_vignette_small` | 400×225 | `loading_common-1.png` | `AtlasDB.get_frame("loading_common", "loading_vignette_small")` |

#### 加载背景 — `loading_elven_woods`

整页 1920×1080，直接 `load("res://assets/atlas/loading_elven_woods-1.png")`。

#### 第一关背景 — `go_stage01_bg`

`AtlasDB.get_frame("go_stage01_bg", "Stage01_0001")` 或整页 `load("res://assets/atlas/go_stage01_bg-1.png")`，尺寸 1980×1080。

#### 第一关场景 NPC — `go_stage01`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `stage1_gandalf_0001` | 50×59 | `go_stage01-1.png` | `AtlasDB.get_frame("go_stage01", "stage1_gandalf_0001")` |
| `stage1_gandalf_0002` | 49×60 | `go_stage01-1.png` | `AtlasDB.get_frame("go_stage01", "stage1_gandalf_0002")` |
| `stage1_gandalf_0046` | 50×59 | `go_stage01-1.png` | `AtlasDB.get_frame("go_stage01", "stage1_gandalf_0046")` |

#### 战斗 HUD — `gui_common`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `base_info_bar` | 149×18 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "base_info_bar")` |
| `base_info_bar_bg` | 154×24 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "base_info_bar_bg")` |
| `base_gui_kr3_tile` | 70×38 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "base_gui_kr3_tile")` |
| `base_info_icons_0001` | 17×22 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "base_info_icons_0001")` |
| `heart_0002` | 29×27 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "heart_0002")` |
| `heart_0014` | 27×26 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "heart_0014")` |
| `gold_gnome` | 88×96 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "gold_gnome")` |
| `victory_star` | 30×26 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "victory_star")` |
| `bg_bottom_nextwave` | 94×72 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "bg_bottom_nextwave")` |
| `nextwave_0001` | 73×74 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "nextwave_0001")` |
| `nextwaveTimer_0001` | 52×51 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "nextwaveTimer_0001")` |
| `waveReward_0000` | 18×24 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "waveReward_0000")` |
| `pause_base` | 72×75 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "pause_base")` |
| `pause_btn_0001` | 54×52 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "pause_btn_0001")` |
| `pause_btn_0002` | 54×52 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "pause_btn_0002")` |
| `defeat_bg_notxt` | 574×427 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "defeat_bg_notxt")` |
| `victoryBadges_notxt_0001` | 658×516 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "victoryBadges_notxt_0001")` |
| `victoryStars_0001` | 41×38 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "victoryStars_0001")` |
| `victoryStars_0048` | 173×99 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "victoryStars_0048")` |
| `button_border_0001` | 188×71 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "button_border_0001")` |
| `tooltip_bg_standard` | 268×175 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "tooltip_bg_standard")` |
| `tooltip_bg_small` | 268×134 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "tooltip_bg_small")` |
| `tooltip_arrow` | 24×33 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "tooltip_arrow")` |
| `rally_circle` | 193×193 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "rally_circle")` |
| `heroPortrait_bg` | 99×98 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "heroPortrait_bg")` |
| `main_icons_0005` | 61×59 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "main_icons_0005")` |
| `main_icons_0014` | 61×59 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "main_icons_0014")` |
| `main_icons_0015` | 61×59 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "main_icons_0015")` |
| `main_icons_0019` | 61×59 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "main_icons_0019")` |
| `main_icons_0020` | 61×59 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "main_icons_0020")` |
| `main_icons_over` | 85×86 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "main_icons_over")` |
| `special_icons_bg` | 79×79 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "special_icons_bg")` |
| `special_icons_0020` | 35×35 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "special_icons_0020")` |
| `power_button_icons_0001` | 56×58 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "power_button_icons_0001")` |
| `power_button_mask_0001` | 76×78 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "power_button_mask_0001")` |
| `power_nbrs_0001` | 27×27 | `gui_common-2.png` | `AtlasDB.get_frame("gui_common", "power_nbrs_0001")` |
| `base_powers_bg` | 274×75 | `gui_common-1.png` | `AtlasDB.get_frame("gui_common", "base_powers_bg")` |

#### 教程气泡 — `gui_tutorial`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `balloon_buildhere_bg` | 243×86 | `gui_tutorial-1.png` | `AtlasDB.get_frame("gui_tutorial", "balloon_buildhere_bg")` |
| `balloon_clickhere_bg` | 268×63 | `gui_tutorial-1.png` | `AtlasDB.get_frame("gui_tutorial", "balloon_clickhere_bg")` |
| `balloon_nextwave_bg` | 345×117 | `gui_tutorial-2.png` | `AtlasDB.get_frame("gui_tutorial", "balloon_nextwave_bg")` |
| `tutorial_slide1_notxt` | 680×498 | `gui_tutorial-1.png` | `AtlasDB.get_frame("gui_tutorial", "tutorial_slide1_notxt")` |

#### 通知 / 新敌人 — `gui_notifications_common`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `notifications_tit_newenemy_bg` | 360×100 | `gui_notifications_common-1.png` | `AtlasDB.get_frame("gui_notifications_common", "notifications_tit_newenemy_bg")` |
| `alert_creep_notxt_0001` | 95×83 | `gui_notifications_common-1.png` | `AtlasDB.get_frame("gui_notifications_common", "alert_creep_notxt_0001")` |
| `notifications_polaroid_overlay` | 330×302 | `gui_notifications_common-1.png` | `AtlasDB.get_frame("gui_notifications_common", "notifications_polaroid_overlay")` |

#### 建塔点与塔建造菜单 — `go_towers`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `build_terrain_0001` | 131×74 | `go_towers-1.png` | `AtlasDB.get_frame("go_towers", "build_terrain_0001")` |
| `build_terrain_0001_over` | 151×96 | `go_towers-1.png` | `AtlasDB.get_frame("go_towers", "build_terrain_0001_over")` |
| `build_terrain_0002` | 131×74 | `go_towers-1.png` | `AtlasDB.get_frame("go_towers", "build_terrain_0002")` |
| `build_terrain_0002_over` | 151×96 | `go_towers-1.png` | `AtlasDB.get_frame("go_towers", "build_terrain_0002_over")` |
| `buildbar` | 62×6 | `go_towers-1.png` | `AtlasDB.get_frame("go_towers", "buildbar")` |
| `buildbar_bg` | 68×12 | `go_towers-1.png` | `AtlasDB.get_frame("go_towers", "buildbar_bg")` |
| `tower_preview_archer` | 113×100 | `go_towers-1.png` | `AtlasDB.get_frame("go_towers", "tower_preview_archer")` |
| `tower_preview_barracks` | 103×97 | `go_towers-1.png` | `AtlasDB.get_frame("go_towers", "tower_preview_barracks")` |
| `tower_preview_mage` | 105×90 | `go_towers-1.png` | `AtlasDB.get_frame("go_towers", "tower_preview_mage")` |
| `tower_preview_artillery` | 113×83 | `go_towers-1.png` | `AtlasDB.get_frame("go_towers", "tower_preview_artillery")` |

#### 塔本体/弹道（按 `data/sequences/go_towers.json` 的组名取帧）

| 组名 | 用途 | 用法 |
|---|---|---|
| `archer_shooter` | 1 级弓箭塔 | `seq["groups"]["archer_shooter"]["frames"]` |
| `archer_silver_shooter` | 高级弓箭塔 | 同上 |
| `mage_tower_shooter` | 1 级法师塔 | 同上 |
| `mage_highElven_shooter` | 高级法师塔 | 同上 |
| `artillery_thrower` | 1 级炮塔 | 同上 |
| `artillery_thrower_lvl2` / `_lvl3` | 2/3 级炮塔 | 同上 |
| `soldiers_123` | 兵营士兵 | 同上 |
| `archer_towers` | 弓箭塔底座 | 同上 |
| `artillery_base` | 炮塔底座 | 同上 |
| `mage_towers_layer1/2` | 法师塔底座/升级 | 同上 |
| `barracks_towers_layer1/2` | 兵营底座/升级 | 同上 |

读法：

```gdscript
var frames: Array[String] = DataDB.sequence("go_towers", "archer_shooter")
anim.setup({"idle": frames}, "idle", 12.0)
```

#### 第一关敌人（按 `data/sequences/go_enemies_elven_woods.json` 的组名取帧）

| 组名 | 独立帧 | 说明 |
|---|---:|---|
| `gnoll_gnawer` | 96 | 基础近战 |
| `gnoll_blighter` | 121 | 施法/远程 |
| `gnoll_burner` | 77 | 火焰 |
| `gnoll_reaver` | 56 | 精英 |
| `hyena` | 51 | 快速 |
| `perython` | 31 | 飞行 |
| `catapult-f` | 54 | 敌方投石车 |

读法同塔：`DataDB.sequence("go_enemies_elven_woods", "gnoll_gnawer")`。

#### 地面贴花（可选） — `go_decals`

| 帧名 | 尺寸 | 图集页 | 取用方式 |
|---|---|---|---|
| `decal_arrow` | 19×9 | `go_decals-1.png` | `AtlasDB.get_frame("go_decals", "decal_arrow")` |
| `decal_blood_0001` | 29×8 | `go_decals-1.png` | `AtlasDB.get_frame("go_decals", "decal_blood_0001")` |
| `decal_bomb_crater` | 62×30 | `go_decals-1.png` | `AtlasDB.get_frame("go_decals", "decal_bomb_crater")` |
| `decal_flying_shadow` | 25×5 | `go_decals-1.png` | `AtlasDB.get_frame("go_decals", "decal_flying_shadow")` |

## 附录 B：文件与资源对照（按场景）

| 场景文件 | 需要创建的脚本 | 需要的图集 | 需要的 JSON | 需要的音频 |
|---|---|---|---|---|
| `res://scenes/boot/boot.tscn` | `boot.gd` | `screen_splash` | — | `GUITransitionOpen.ogg` |
| `res://scenes/menu/main_menu.tscn` | `main_menu.gd`、`save_slot.gd` | `screen_slots` | — | `kro_bgmusic_maintheme[master_25-08].ogg`、`Sound_GUIButtonCommon.ogg` |
| `res://scenes/menu/options_menu.tscn` | `options_menu.gd` | `view_options` | — | `Sound_GUIButtonCommon.ogg` |
| `res://scenes/menu/credits.tscn` | `credits.gd` | `screen_credits` | — | `kro_bgmusic_creditos[master].ogg` |
| `res://scenes/map/world_map.tscn` | `world_map.gd`、`map_stage_node.gd`、`level_select_panel.gd` | `screen_map` | `data/map/campaign.json` | `kre_bgmusic_map[master_25-08].ogg`、`Sound_MapNewFlag.ogg` |
| `res://scenes/level/loading_screen.tscn` | `loading_screen.gd` | `loading_elven_woods`、`loading_common` | — | `kro_bgmusic_t1_prebattle1_[master_25-08].ogg` |
| `res://scenes/level/level.tscn` | `level_controller.gd`、`path_route.gd`、`build_spot.gd` | `go_stage01_bg`、`go_towers` | `data/stages/stage01.json`、`data/waves/stage01.json` | `kro_bgmusic_t1_battle1_v4[master_03-11].ogg`、`kro_sfx_ambience_branchesandfaery1.ogg` |
| `res://scenes/level/enemy.tscn` | `enemy.gd` | `go_enemies_elven_woods` | `data/enemies/*.json`、`data/sequences/go_enemies_elven_woods.json` | `Sound_EnemyGoblinDead.ogg` |
| `res://scenes/level/tower.tscn` | `tower.gd` | `go_towers` | `data/towers/*.json`、`data/sequences/go_towers.json` | `Sound_TowerBuilding.ogg`、`Sound_ArrowRelease2.ogg`、`Sound_MageShot.ogg`、`Sound_Bomb1.ogg` |
| `res://scenes/level/projectile.tscn` | `projectile.gd` | `go_towers` | — | — |
| `res://scenes/level/soldier.tscn` | `soldier.gd` | `go_towers` | `data/towers/barracks.json` | `Sound_SoldiersFighting-01..05.ogg` |
| `res://scenes/ui/hud.tscn` | `hud.gd` | `gui_common` | — | `Sound_RallyPointPlaced.ogg`、`Sound_LooseLife.ogg` |
| `res://scenes/ui/tower_build_menu.tscn` | `tower_build_menu.gd` | `go_towers`、`gui_common` | `data/towers/*.json` | `Sound_GUIOpenTowerMenu.ogg`、`Sound_TowerBuilding.ogg` |
| `res://scenes/ui/tower_info_panel.tscn` | `tower_info_panel.gd` | `gui_common` | `data/towers/*.json` | `Sound_GUIBuyUpgrade.ogg`、`Sound_TowerSell.ogg` |
| `res://scenes/ui/pause_menu.tscn` | `pause_menu.gd` | `gui_common` | — | `Sound_GUIButtonCommon.ogg` |
| `res://scenes/ui/result_screen.tscn` | `result_screen.gd` | `gui_common` | — | `kro_bgmusic_victory[master_03-11].ogg`、`Sound_WinStars.ogg` |
| `res://scenes/ui/tutorial_controller.tscn` | `tutorial_controller.gd` | `gui_tutorial`、`gui_notifications_common` | `data/stages/stage01.json` | `Sound_NotificationOpen.ogg` |

### 音频文件路径速查

所有音频都在 `res://assets/audio/`，完整文件名见下表（`Audio.play_sfx("文件名")` 会自动拼前缀）：

| 用途 | 文件名 |
|---|---|
| 主菜单音乐 | `kro_bgmusic_maintheme[master_25-08].ogg` |
| 地图音乐 | `kre_bgmusic_map[master_25-08].ogg` |
| 第一章战斗前 | `kro_bgmusic_t1_prebattle1_[master_25-08].ogg` |
| 第一章战斗 1 | `kro_bgmusic_t1_battle1_v4[master_03-11].ogg` |
| 第一章战斗 2 | `kro_bgmusic_t1_battle2[master_25-08].ogg` |
| 胜利 | `kro_bgmusic_victory[master_03-11].ogg` |
| 制作人员 | `kro_bgmusic_creditos[master].ogg` |
| 按钮 | `Sound_GUIButtonCommon.ogg` |
| 打开塔菜单 | `Sound_GUIOpenTowerMenu.ogg` |
| 建塔 | `Sound_TowerBuilding.ogg` |
| 卖塔 | `Sound_TowerSell.ogg` |
| 设集结点 | `Sound_RallyPointPlaced.ogg` |
| 下一波来袭 | `Sound_WaveIncoming.ogg` |
| 下一波就绪 | `Sound_NextWaveReady.ogg` |
| 拿星 | `Sound_WinStars.ogg` |
| 掉命 | `Sound_LooseLife.ogg` |
| 金币 | `Sound_Coins.ogg` |
| 通知开/关 | `Sound_NotificationOpen.ogg` / `Sound_NotificationClose.ogg` |
| 弓箭射击 | `Sound_ArrowRelease2.ogg` / `Sound_ArrowRelease3.ogg` |
| 法师射击 | `Sound_MageShot.ogg` |
| 炮击 | `Sound_Bomb1.ogg` |
| 士兵战斗 | `Sound_SoldiersFighting-01..05.ogg` |
| 敌人死亡 | `Sound_EnemyGoblinDead.ogg` / `Sound_EnemyOrcDead.ogg` / `Sound_EnemyBigDead.ogg` |
| 环境音 | `kro_sfx_ambience_branchesandfaery1.ogg` / `kro_sfx_ambience_branchesandfaery2.ogg` |

### 字体路径速查

| 用途 | 路径 |
|---|---|
| 中文标题/按钮 | `res://assets/fonts/Sun Yun He Xuan Li Ti.ttf` |
| 英文标题 | `res://assets/fonts/ObelixPro.ttf` |
| 正文/数字 | `res://assets/fonts/DroidSans.ttf` |
| 粗体 | `res://assets/fonts/DroidSansBold.ttf` |
| 手写说明 | `res://assets/fonts/Comic Book Italic.ttf` |

<!-- END ASSET APPENDIX -->
