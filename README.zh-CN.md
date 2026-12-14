[中文](README.zh-CN.md) | [English](README.md)

# OpenRush

用 Godot 4 复刻 Kingdom Rush Origins 的启动界面、主菜单、关卡选择和第一关（灰鸦港口）的个人项目。目标是先能玩，再逐步接近原版。

当前状态：素材整理和开发指南已完成，游戏功能尚未开始编写，按 [开发指南](docs/development-guide.md) 的 M1–M9 逐步实现。

## 声明

本项目是非官方、非商业的同人项目，仅用于学习。它与 Kingdom Rush Origins 的开发方 Ironhide Game Studio 没有任何关联，也未获其认可或赞助。本项目不分发游戏的任何素材。

## 环境要求

- [Godot 4.8](https://godotengine.org/download)
- Python 3
- [7-Zip](https://www.7-zip.org/)
- **正版 Kingdom Rush Origins（Steam 桌面版）**。项目的图片、音频、字体都来自这款游戏，仓库不包含它们。

## 开始使用

### 1. 取得素材

1. 找到 Steam 的安装目录：Steam → 库 → 右键游戏 → 管理 → 浏览本地文件。
2. 用 7-Zip 打开该目录下的 `Kingdom Rush Origins.exe`（右键 → 7-Zip → 打开压缩包）。
3. 把压缩包里的 `all-desktop` 和 `kr3-desktop` 两个目录解压到本工程的 `_assets/` 下，解压后的结构是：

   ```text
   OpenRush/
   └─ _assets/
      ├─ all-desktop/
      └─ kr3-desktop/
   ```

4. 在工程根目录运行：

   ```bash
   py -3 tools/setup_assets.py
   ```

   它会把需要的 30 张图集页、58 个音频、5 个字体复制到 `assets/` 下。缺文件时会列出具体是哪些。

   没有 `py` 启动器的系统（例如 macOS、Linux）改用 `python3 tools/setup_assets.py`。

数据和生成数据时使用的游戏版本是 6.4.46。版本不同时图集的排布可能不一样，脚本发现图集页尺寸对不上会给出警告。

### 2. 打开工程

1. 用 Godot 4.8 打开 `project.godot`，等待素材导入完成。
2. 在「项目设置 → 显示 → 窗口」里设置两项：宽高为 1920×1080，拉伸比例为 `keep`（目前工程文件里的拉伸比例是 `expand`，需要改过来）。
3. 之后按[开发指南](docs/development-guide.md)从 M1 开始做。目前工程里还没有可运行的主场景。

## 仓库内容

| 目录 | 内容 | 是否包含原版素材 |
|---|---|---|
| `data/` | 图集帧坐标、动画分组、文本、关卡和塔的数据 | 否（由原版文件生成的数据） |
| `docs/` | 开发指南、素材调查、存档格式说明 | `docs/images/` 下的界面示意图由原版画面拼成 |
| `tools/` | 素材提取和数据处理脚本 | 否 |
| `assets/` | Godot 读取的图片、音频、字体 | 是，不进仓库，由脚本从 `_assets/` 复制 |
| `_assets/` | 从游戏解压出来的原始文件 | 是，不进仓库 |

`data/` 里的帧坐标、动画分组和文本已经提交，所以只运行工程不需要重新生成它们。要修改这些数据，需要按 [tools/README.md](tools/README.md) 安装额外的工具。

## 许可

本项目的代码和工具脚本采用 MIT 许可，见 [LICENSE](LICENSE)。该许可只适用于本项目自己编写的代码，不适用于游戏素材和从游戏提取的数据。

Kingdom Rush Origins 及其美术、音乐、文本的版权归 Ironhide Game Studio 所有。本项目不分发这些素材，也不附带它们；使用本项目需要自行购买游戏。`data/` 和 `docs/` 中从游戏提取或生成的数据与图片同样归原版权方所有，不在 MIT 许可范围内。
