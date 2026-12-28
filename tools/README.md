# tools/ 使用说明

这些工具只在本机运行，处理 `_assets/` 里的原版资源。工具本身可以提交，产物按目录区分：`data/atlas/`、`data/sequences/` 可提交，`assets/`、`tools/_previews/` 不提交。

## 0. `setup_assets.py` — 一键复制素材（只需要 Python）

素材不在仓库里。用 7-Zip 打开游戏安装目录下的 `Kingdom Rush Origins.exe`，把 `all-desktop` 和 `kr3-desktop` 两个目录解压到 `_assets/`，然后运行：

```bash
py -3 tools/setup_assets.py            # 复制缺失的图集页、音频、字体到 assets/，再核对一遍
py -3 tools/setup_assets.py --check    # 只核对，不复制；缺什么会列出来
```

图集页的文件名取自 `data/atlas/*.json`，音频和字体的文件名取自 `copy_media.py` 顶部的清单，所以要增减音频就改那份清单。脚本会比对图集页的尺寸：尺寸和 `data/atlas` 记录的不一致，说明解压的游戏版本和生成数据时用的版本（6.4.46）不同，会给出警告。

下面的工具用于从原版文件重新生成 `data/`，或者制作预览图；只运行工程不需要它们。

## 一次性环境准备

```bash
# 1. LuaJIT（把 LJD 反编译出的明文 Lua 转成 JSON）
winget install DEVCOM.LuaJIT

# 2. Python 虚拟环境 + Pillow（切图/预览）
py -3 -m venv tools/.venv
tools/.venv/Scripts/python -m pip install pillow

# 3. LJD（LuaJIT 2.0 字节码反编译器）
git clone https://gitlab.com/znixian/luajit-decompiler.git tools/.ljd
```

> 为什么需要 LJD：游戏里的 `*.lua` 是 **LuaJIT 2.0 字节码**（文件头 `1B 4C 4A 01`）。本机 LuaJIT 2.1 无法加载它，只改版本字节也不行；LJD 支持 2.0 和 2.1 两个版本。

## 1. `atlas_extract.py` — 图集索引 → JSON + 图集页

```bash
# 单个图集
tools/.venv/Scripts/python tools/atlas_extract.py --atlas go_towers

# 多个图集，并复制图集页给 Godot 用
tools/.venv/Scripts/python tools/atlas_extract.py \
  --atlas screen_splash screen_slots go_towers --copy-pages

# 全部图集（很慢，且会复制 400MB+）
tools/.venv/Scripts/python tools/atlas_extract.py --all --copy-pages
```

输出：

| 路径 | 内容 | 是否提交 |
|---|---|---|
| `data/atlas/<atlas>.json` | 帧名、图集页、region、原始尺寸、trim offset | 是 |
| `assets/atlas/<page>.png` | 图集页，Godot 导入用 | 否 |

常用参数：

- `--copy-pages` / `--no-copy-pages`：是否复制图集页（默认复制）。
- `--slice`：把每帧裁成独立 PNG，输出到 `assets/frames/<atlas>/`（需要 Pillow）。
- `--preview`：生成联系表 `tools/_previews/<atlas>-sheet.png`。
- `--preview-max N`：联系表最多显示多少帧（默认 300）。

### 帧字段含义

```json
{"name":"gnoll_gnawer_0003","page":"go_enemies_elven_woods-1.png",
 "x":1205,"y":6,"w":134,"h":95,
 "source_w":196,"source_h":152,"offset_x":19,"offset_y":52,
 "trimmed":true}
```

- `x/y/w/h`：图集页内的矩形，对应 `AtlasTexture.region`。
- `source_w/source_h`：原始画布尺寸，动画对齐用这个。
- `offset_x/offset_y`：被裁掉的**左/上**边距，贴回原始画布时使用。
- `trimmed`：是否裁剪帧。

原版把裁剪帧贴回 `source_w × source_h` 画布的 `(offset_x, offset_y)` 处；角色脚底对齐点也是 `source_h` 底部。

## 2. `anim_split.py` — 帧序号 → 动画分组

图集里的帧名只有序号（`gnoll_gnawer_0001`），没有 idle/walk/attack/death 标签。这个工具按前缀分组、排序、去掉重复帧，再生成可肉眼标注的对照图。

```bash
# 列出每个精灵组有多少独立帧
tools/.venv/Scripts/python tools/anim_split.py --atlas go_enemies_elven_woods --list

# 生成对照条 + GIF 预览
tools/.venv/Scripts/python tools/anim_split.py --atlas go_enemies_elven_woods --gif

# 只看某几个组，放大格子
tools/.venv/Scripts/python tools/anim_split.py --atlas go_towers \
  --group archer_shooter --group mage_tower_shooter --cell 160 --cols 8
```

输出：

| 路径 | 内容 | 是否提交 |
|---|---|---|
| `data/sequences/<atlas>.json` | 分组名 → 有序帧名列表（已去重） | 是 |
| `tools/_previews/strips/<atlas>/<group>.png` | 带帧序号的对照条 | 否 |
| `tools/_previews/strips/<atlas>/gif/<group>.gif` | 动画预览 | 否 |

常用参数：`--cols`、`--cell`、`--gif`、`--gif-fps`、`--keep-duplicates`、`--no-strips`。

### 去重规则

原图集把相邻两帧存成 `alias`（像素完全相同），所以：

- `gnoll_gnawer`：186 个条目 → 96 个独立帧。
- `go_towers`：6315 个条目 → 分组后大幅减少。
- `go_enemies_elven_woods`：918 个条目 → 8 个组。

做动画时用 `data/sequences` 里的帧列表，不要用原始 atlas 条目数。

## 3. `lua_table.py` — LJD 输出的 Lua 表解析器

`atlas_extract.py` 内部使用。它只解析 LJD 生成的受限 Lua 表字面量（表、数组、数字、字符串、布尔、注释），**不执行任何 Lua 代码**。

单独调试：

```bash
py -3 -c "import sys; sys.path.insert(0,'tools'); from lua_table import parse_lua_table; \
t=parse_lua_table(open('tools/_tmp/screen_splash.decompiled.lua',encoding='utf-8').read()); print(len(t))"
```

## 4. 缓存与临时文件

- `tools/_tmp/*.decompiled.lua`：LJD 反编译缓存；删掉会重新生成。
- `tools/.wheels/`：离线 Pillow wheel（网络不稳时用）。
- `tools/.npm/`、`tools/.ljd/`：下载的第三方工具，不提交。

全部已在 `.gitignore` 中忽略。

> `tkinter` 是 Python 自带的标准库，不需要额外安装；`layout_marker.py` 用它显示背景窗口。

## 5. `layout_marker.py` — 标关卡路径和建塔点

原版关卡路径/建塔点不在资源包里，必须自己标。这个工具打开第一关背景，点鼠标记录坐标。

```bash
tools/.venv/Scripts/python tools/layout_marker.py --stage stage01
```

| 操作 | 效果 |
|---|---|
| 左键 | 当前路径加一个点 |
| 右键 | 撤销上一个点 |
| `P` | 路径模式（默认） |
| `B` | 建塔点模式 |
| `N` | 开始一条新路径（`main_2`、`main_3`…） |
| `S` / `Ctrl+S` | 保存到 `tools/_tmp/<stage>_layout.json` |
| `Q` / `Esc` | 退出 |

保存的坐标是**背景像素坐标（0..1980, 0..1080）**，可直接粘进 `data/stages/stage01.json` 的 `paths` 和 `build_spots`。

窗口会按屏幕缩放，但保存时会换算回背景像素，不会因为窗口大小而偏。

## 6. `make_mockups.py` — 生成界面效果图

用原版图集帧 + 原版字体，按 `docs/development-guide.md` 里的坐标拼出每个界面的最终效果，输出到 `docs/images/`，文档直接引用。**改布局后重跑，文档里的图就更新了。**

```bash
tools/.venv/Scripts/python tools/make_mockups.py
```

生成 11 张：

```text
01-boot          02-main-menu     03-options       04-credits
05-world-map     06-level-select  07-loading       08-level-hud
09-tower-build-menu               10-victory       11-defeat
```

这些图是“照着做应该得到的样子”，不是引擎截图。要做的是让 Godot 里的场景和这些图对得上。

## 7. `gen_asset_appendix.py` — 生成资源引用总表

扫描 `data/atlas/*.json`，把指南里引用的每个帧名、尺寸、图集页、`AtlasDB.get_frame(...)` 调用写成附录 A。

```bash
tools/.venv/Scripts/python tools/gen_asset_appendix.py
```

在 `docs/development-guide.md` 里用 `<!-- BEGIN ASSET APPENDIX -->` / `<!-- END ASSET APPENDIX -->` 包住，重跑会原地替换。

## 8. `verify_doc_refs.py` — 校验文档引用

检查文档里所有 `AtlasDB.get_frame(<atlas>, <frame>)`、`res://assets/...`、`res://data/...`、图片链接是否真实存在。**改完文档跑一次**，避免写了一个不存在的帧。尖括号占位符会被跳过。

```bash
py -3 tools/verify_doc_refs.py
```

输出 `all references resolve` 即通过；否则列出缺失项。

## 9. `build_strings.py` — 从游戏字符串表生成文本 JSON

把游戏自带的 `zh-Hans.lua` / `en.lua` 里项目用到的键抽成 `data/strings/*.json`，**不要手写名称**。

```bash
# 1. 先反编译字符串表
py -3 tools/.ljd/main.py -f _assets/kr3-desktop/strings/zh-Hans.lua -o tools/_tmp/zh.lua
py -3 tools/.ljd/main.py -f _assets/kr3-desktop/strings/en.lua -o tools/_tmp/en.lua

# 2. 生成 JSON
py -3 tools/build_strings.py
```

要加新键，改脚本顶部的 `KEYS` 列表后重跑。

## 10. `verify_data.py` — 校验数据一致性

检查 `data/` 里的 id、名称键、精灵组、波次、关卡是否互相对得上：

```bash
py -3 tools/verify_data.py
```

会报出这些错误：

- 塔 id 不是真实 id（例如误用 `artillery`，应为 `rock_thrower`）
- `name_key` 在 `data/strings/zh-Hans.json` 里不存在
- 敌人/塔引用的精灵组在 `data/sequences/*.json` 里不存在
- 波次引用了没有数据文件的敌人
- 关卡建塔点引用了没有数据文件的塔
- `campaign.json` 的 `thumb_frame` / `title_key` 无效

**改完 `data/` 就跑一次**，比在 Godot 里跑到一半报错快得多。

## 11. 新增图集的流程

1. 确认图集名：`ls _assets/kr3-desktop/images/fullhd/*.lua`。
2. `atlas_extract.py --atlas <名字> --copy-pages`
3. 如果是动画图集：`anim_split.py --atlas <名字> --list`，再 `--gif` 看动画。
4. 在 `docs/development-guide.md` 的数据文件里引用 `data/atlas/<名字>.json` 的帧名。
5. 跑 `gen_asset_appendix.py` 和 `verify_doc_refs.py`。

## 12. `atlas_viewer.py` — 逐帧查看图集

选一个图集 JSON，逐帧看每一帧在 PNG 里长什么样、补回透明边后长什么样。

```bash
tools/.venv/Scripts/python tools/atlas_viewer.py                      # 启动后弹出文件选择框
tools/.venv/Scripts/python tools/atlas_viewer.py data/atlas/screen_splash.json
tools/.venv/Scripts/python tools/atlas_viewer.py data/atlas/go_towers.json --image-dir assets/atlas
```

界面分三块：

- **左侧列表**：所有帧名，顶部搜索框按名字过滤，点击或 ↑/↓ 切换；Ctrl/Shift 多选，Ctrl+A 全选当前过滤结果
- **中间预览**：左为 PNG 裁剪区（`AtlasTexture.region`），右为贴回 `source_w × source_h` 画布的还原结果（`AtlasDB.get_frame()` 实际得到的样子），同一缩放比例，棋盘格表示透明
- **底部整页定位**：整张图集页压暗显示，黄框标出当前帧的区域；上方显示坐标、原画布、offset、是否 trimmed 以及共用同一区域的重复帧
- **导出所选 PNG...**：把列表里选中的帧导出到指定目录，文件名是 `<帧名>.png`。默认勾选“补回透明边（原画布）”，导出的就是右侧预览那种原画布尺寸的图，给 Godot UI 编辑器直接用；取消勾选则只导出裁剪区。目标目录已有同名文件时会先确认是否覆盖
- **导出为 Sprite Sheet...**：把选中的帧拼成一张 PNG 网格。弹窗里可设：
  - 行 / 列：打开时按“输出尽量接近正方形且空位最少”自动推荐；只填其中一个、另一个留空会自动补算；两个都填时 `行 × 列` 必须 ≥ 帧数
  - 补回透明边（原画布）：默认跟随左侧复选框；开启时每格是 `source_w × source_h` 画布，关闭时是裁剪区
  - 格子间距：格子之间的透明像素，默认 0
  - 排列顺序：默认“先行后列”（第一行从左到右，再换下一行），可切换“先列后行”（第一列从上到下，再换下一列）
  
  只有选中帧的**实际尺寸全部一致**才会导出；不一致会列出不同尺寸及对应帧名并报错，不写出文件。空余格子保持透明。输出尺寸上限 `16384 × 16384`

图集页路径默认按相对路径解析：先看 JSON 的 `pages[].res_path`（`res://` 按项目根目录转成相对路径），再回退到 `assets/atlas/<page>`。`--image-dir` 可换一个目录，相对路径同样基于项目根目录。
