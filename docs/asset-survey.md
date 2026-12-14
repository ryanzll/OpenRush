# Kingdom Rush Origins 本地资源调查报告

> 调查日期：2026-12-13  
> 资源根目录：`F:\work\PersonalProject\OpenRush\_assets`  
> 游戏：Kingdom Rush Origins（王国保卫战 3：起源）桌面版  
> 本文目的：先把“每个界面/第一关需要什么资源、资源在哪、怎么用”梳理清楚。本文不含最终代码架构，架构会在下一步设计。

---

## 0. 先看结论

- 菜单、世界地图、第一关的美术、字体、音效、音乐**基本齐全**。
- 资源不是“一张张散图”，而是 **2048×2048 的打包图集（atlas）**，每个图集配一个同名 `.lua` 索引文件。
- `.lua` 是 **LuaJIT 2.0 编译字节码**（文件头 `1B 4C 4A 01 00`），不是明文 Lua；里面记录了每帧的名字、所属图集页、裁剪区域等信息。**必须解包才能按帧使用**。
- **关卡路径、建塔点、出生点/终点、波次、敌人/塔数值都不在资源包里**。这些要手工重建或从原版游戏中观察。
- `images/fullhd` 是 desktop 全高清资源，**优先使用**；`images/ipad` 是另一套低分辨率重复资源（160MB），本项目不需要。
- `_assets` 目前没有被 `.gitignore` 忽略，而且仓库是 MIT 协议。**原版美术/音频/字体只能本地开发使用，不能提交或随仓库分发**。

---

## 1. 目录与格式

### 1.1 目录树

```text
_assets/
├─ all-desktop/                 # 跨游戏通用资源
│  ├─ fonts/                    # 22 个字体文件
│  ├─ cursors/                  # 鼠标指针
│  └─ shaders/                  # 原引擎 bgfx 着色器（Godot 不用）
└─ kr3-desktop/                 # KR Origins 专用资源
   ├─ icons/                    # icon256.png
   ├─ images/
   │  ├─ fullhd/                # ★ 本项目使用的桌面全高清图集
   │  └─ ipad/                  # 低分辨率重复资源，忽略
   ├─ sounds/
   │  ├─ files/                 # 590 个 ogg/mp3 音频
   │  ├─ sounds.lua             # 音频逻辑名/映射（编译字节码）
   │  ├─ groups.lua             # 音频分组（编译字节码）
   │  ├─ extra.lua              # 额外音频定义（编译字节码）
   │  └─ settings.lua           # 音频设置（编译字节码）
   └─ strings/                  # 11 种语言的本地化字符串（编译字节码）
      ├─ en.lua
      ├─ zh-Hans.lua
      └─ ...
```

### 1.2 数量与体积

| 项目 | 数量/体积 | 说明 |
|---|---:|---|
| 总资源 | 约 516MB | 解包后的完整资源 |
| PNG | 486 个 | fullhd + ipad 两套 |
| Lua | 239 个 | 图集索引、音频定义、字符串，全部是编译字节码 |
| OGG | 571 个 | 音乐、音效、环境音 |
| MP3 | 19 个 | 主要是音乐，和 OGG 重复 |
| 字体 | 22 个 | TTF/OTF |
| `images/fullhd` | 252MB | ★ 使用这一套 |
| `images/ipad` | 160MB | 重复的低分辨率资源，本项目忽略 |
| `sounds` | 63MB | 590 个音频文件 |
| `all-desktop` | 40MB | 字体占主要部分 |
| `strings` | 1.8MB | 11 种语言 |

### 1.3 两套分辨率

| 目录 | 典型图集尺寸 | 用途 |
|---|---|---|
| `images/fullhd` | 2048×2048、1980×1080、1920×1080 | 桌面 1080p，**本项目用这套** |
| `images/ipad` | 更低分辨率 | iPad/移动端，忽略 |

### 1.4 图集元数据格式（关键）

以 `go_enemies_elven_woods` 为例：

```text
go_enemies_elven_woods-1.png   # 图集页 1
go_enemies_elven_woods.lua     # 图集索引（LuaJIT 2.0 字节码）
```

在 `.lua` 里能看到类似字段（下例为 LJD 反编译后的真实结构）：

```lua
{
  f_quad = { 1205, 6, 134, 95 },   -- 图集页内 x, y, w, h
  a_name = "go_enemies_elven_woods-1.png",
  a_size = { 2048, 2048 },
  size = { 196, 152 },             -- 原始画布尺寸
  trim = { 19, 52, 43, 5 },        -- 左, 上, 右, 下
  alias = { "gnoll_gnawer_0004" }  -- 像素完全相同的重复帧
}
```

需要用工具把字节码解析成 JSON，至少得到：

- `name`：帧名，例如 `gnoll_gnawer_0003`
- `page`：图集页，例如 `go_enemies_elven_woods-1.png`
- `x, y, w, h`：图集页内矩形（对应 `AtlasTexture.region`）
- `source_w, source_h`：原始画布尺寸（动画对齐用）
- `offset_x, offset_y`：裁剪掉的左/上边距，贴回原始画布时使用
- `trimmed`：是否为裁剪帧

**没有这层解析，只能看到整张 2048 图集，无法播放指定动画帧。**

> 已实现：`tools/atlas_extract.py` + `tools/anim_split.py` 会生成 `data/atlas/*.json` 和 `data/sequences/*.json`。详见 [tools/README.md](../tools/README.md)。

### 1.5 命名规律

| 前缀/后缀 | 含义 |
|---|---|
| `go_` | game object，游戏内对象（敌人、塔、场景物件、弹道、贴花） |
| `gui_` | 游戏内 HUD/界面控件 |
| `screen_` | 全屏界面（主菜单、地图、设置、制作人员、加载） |
| `loading_` | 关卡加载界面 |
| `comic_` | 剧情漫画页 |
| `encyclopedia_` | 图鉴 |
| `achievements` | 成就 |
| `_0001`、`_0002` | 动画帧序号；通常需要按顺序播放 |
| `-1`、`-2` | 图集页码，例如 `go_towers-2.png` |
| `_notxt` | 只有底图，文字需要另外渲染 |
| `_hover` / `_down` | 鼠标悬停/按下状态 |
| `_disabled` | 禁用状态 |
| `_zh-Hans` / `_zh-Hant` | 简体/繁体中文的预烘焙文字图 |

---

## 2. 关键图集总表

> 帧数按可读帧名/`a_name` 条目估算，精确帧数会在解包工具里输出。

| 图集 | 页数/尺寸 | 主要内容 | 优先级 |
|---|---|---|---|
| [screen_splash](../_assets/kr3-desktop/images/fullhd/screen_splash-1.png) | 1×1024 | Ironhide 工作室 Logo、闪光动画 | 启动 |
| [screen_slots](../_assets/kr3-desktop/images/fullhd/screen_slots-1.png) | 2×2048 | 主菜单背景、Logo、按钮、存档槽、新闻、预烘焙多语言文字 | ★ 主菜单 |
| [screen_map](../_assets/kr3-desktop/images/fullhd/screen_map-1.png) | 5×2048 | 世界地图、关卡节点、旗帜、关卡缩略图、难度选择、英雄房间、成就、图鉴入口 | ★ 关卡选择 |
| [screen_map_animations](../_assets/kr3-desktop/images/fullhd/screen_map_animations-1.png) | 5×2048 | 地图旗帜/云/环境动画 | ★ 地图 |
| [view_options](../_assets/kr3-desktop/images/fullhd/view_options-1.png) | 1×1024 | 选项界面底图、下拉框、难度按钮、音乐/音效开关 | ★ 选项 |
| [screen_credits](../_assets/kr3-desktop/images/fullhd/screen_credits-1.png) | 1×2048 | 制作人员背景、Logo、装饰 | 制作人员 |
| [screen_settings](../_assets/kr3-desktop/images/fullhd/screen_settings-1.png) | 1×1024 | 只有 `game_image`，是宣传缩略图，不是设置界面 | 可忽略 |
| [loading_elven_woods](../_assets/kr3-desktop/images/fullhd/loading_elven_woods-1.png) | 1×1920×1080 | 第一章加载背景 | ★ 第一关 |
| [loading_common](../_assets/kr3-desktop/images/fullhd/loading_common-1.png) | 1×2048 | 加载进度条、暗角 | ★ 第一关 |
| [gui_common](../_assets/kr3-desktop/images/fullhd/gui_common-1.png) | 2×2048 | 战斗 HUD、塔菜单、英雄头像、技能按钮、胜利/失败/暂停、提示图标 | ★ 第一关 |
| [gui_tutorial](../_assets/kr3-desktop/images/fullhd/gui_tutorial-1.png) | 2×1024 | 教程页、点击/建塔/下一波提示气泡 | ★ 第一关 |
| [gui_notifications_common](../_assets/kr3-desktop/images/fullhd/gui_notifications_common-1.png) | 1×2048 | 通知框、警报图标、新敌人/新塔标题底图、教程按钮 | ★ 第一关 |
| [gui_notifications_bg](../_assets/kr3-desktop/images/fullhd/gui_notifications_bg-1.png) | 15 页 | 新敌人/提示幻灯片、力量教学拍立得 | 第一关可选 |
| [gui_shop](../_assets/kr3-desktop/images/fullhd/gui_shop-1.png) | 1×2048×1024 | 内购/宝石商店 | 后续 |
| [gui_shop_bg](../_assets/kr3-desktop/images/fullhd/gui_shop_bg-1.png) | 2 页 | 商店背景 | 后续 |
| [gui_portraits](../_assets/kr3-desktop/images/fullhd/gui_portraits-1.png) | 1×1024 | 英雄/塔/敌人头像 | 后续 |
| [achievements](../_assets/kr3-desktop/images/fullhd/achievements-1.png) | 1×1024 | 成就图标/页面 | 后续 |
| [encyclopedia](../_assets/kr3-desktop/images/fullhd/encyclopedia-1.png) | 96 页 | 图鉴卡片（260×250 为主） | 后续 |
| [encyclopedia_thumbs](../_assets/kr3-desktop/images/fullhd/encyclopedia_thumbs-1.png) | 1×1024 | 图鉴缩略图 | 后续 |
| [go_towers](../_assets/kr3-desktop/images/fullhd/go_towers-1.png) | 3×2048 | 所有塔、塔基、攻击动画、弹道、特效、建塔旗 | ★ 第一关 |
| [go_enemies_elven_woods](../_assets/kr3-desktop/images/fullhd/go_enemies_elven_woods-1.png) | 1×2048 | 第一章敌人：gnoll、hyena、perython、catapult | ★ 第一关 |
| [go_enemies_common](../_assets/kr3-desktop/images/fullhd/go_enemies_common-1.png) | 1×2048 | 通用敌人：蜘蛛、ettin、twilight、蝙蝠等 | 视波次 |
| [go_stage01](../_assets/kr3-desktop/images/fullhd/go_stage01-1.png) | 1×2048 | 第一关专属动画/场景物件（`stage1_gandalf_*`） | ★ 第一关 |
| [go_stage01_bg](../_assets/kr3-desktop/images/fullhd/go_stage01_bg-1.png) | 1×1980×1080 | 第一关完整背景 | ★ 第一关 |
| [go_stages_elven_woods](../_assets/kr3-desktop/images/fullhd/go_stages_elven_woods-1.png) | 1×1024 | 第一章场景小动物/装饰（bambi、ewok） | 第一关可选 |
| [go_decals](../_assets/kr3-desktop/images/fullhd/go_decals-1.png) | 1×2048×1024 | 阴影、血迹、弹坑、旗帜、法术贴花 | 第一关可选/后续 |

---

## 3. 各界面资源明细

### 3.1 启动画面（Splash）

**用途**：启动游戏后先显示 Ironhide Game Studio Logo，再进入主菜单。

**图集**：[screen_splash-1.png](../_assets/kr3-desktop/images/fullhd/screen_splash-1.png)（1024×1024，约 10 帧）

| 帧名 | 用途 |
|---|---|
| `logo_text` | IRONHIDE GAME STUDIO 文字/Logo 主体 |
| `logo_image` | 橙色鸟/图形 Logo |
| `logo_image_shine_0001` … `logo_image_shine_0016` | Logo 闪光动画帧 |

**音频**：
- 启动阶段没有单独的 splash 音效；进入主菜单时可播放 `GUITransitionOpen.ogg`。
- 主菜单音乐建议从 `kro_bgmusic_maintheme[master_25-08].ogg` 开始。

**备注**：
- 这是“工作室 Logo”，不是游戏标题画面。游戏标题在主菜单背景里。
- 如果要缩短启动流程，也可以直接跳过 Splash，进入主菜单。

---

### 3.2 主菜单 / 存档槽

**图集**：
- [screen_slots-1.png](../_assets/kr3-desktop/images/fullhd/screen_slots-1.png)：主菜单美术、布局、按钮、存档槽
- [screen_slots-2.png](../_assets/kr3-desktop/images/fullhd/screen_slots-2.png)：预烘焙的多语言文字图块

**关键帧**：

| 帧名/组 | 用途 |
|---|---|
| `main_menu_bg` | 主菜单大背景（含 Kingdom Rush Origins 标题美术） |
| `main_menu_slots_bg` | 存档槽底图 |
| `main_menu_banner_bg` | 标题/横幅底图 |
| `main_menu_start_normal` / `main_menu_start_down` | 开始按钮 正常/按下 |
| `main_menu_options_normal` / `main_menu_options_down` | 选项按钮 |
| `main_menu_credits_normal` / `main_menu_credits_down` | 制作人员按钮 |
| `main_menu_quit_normal` / `main_menu_quit_down` | 退出按钮 |
| `main_menu_slot_normal` / `main_menu_slot_down` | 存档槽按钮 |
| `main_menu_slot_close_normal` / `_hover` / `_down` | 删除存档/关闭按钮 |
| `homeMenu_confirm_menu_0001` | 确认菜单 |
| `main_menu_icon_star` | 星星图标 |
| `main_menu_icon_heroic` | 英雄模式图标 |
| `main_menu_icon_iron` | 钢铁模式图标 |
| `news_buzon_0001..0016` | 新闻/公告按钮 |
| `news_buzonNew_0001..0015` | “新”标记动画 |
| `news_closeBtn_0001..0003` | 公告关闭按钮 |
| `news_frame` | 公告框 |
| `news_page_circle` | 公告页码圆点 |
| `main_menu_subtitle_cn` | 中文副标题/中文 Logo 文字 |

**简体中文预烘焙文字**（推荐用于 1:1 菜单）：

```text
main_menu_t_start_{normal,hover,down}_zh-Hans
main_menu_t_options_{normal,hover,down}_zh-Hans
main_menu_t_new_game_{normal,hover,down}_zh-Hans
main_menu_t_credits_{normal,hover,down}_zh-Hans
main_menu_t_quit_{normal,hover,down}_zh-Hans
main_menu_t_slot_1_{normal,hover,down}_zh-Hans
main_menu_t_slot_2_{normal,hover,down}_zh-Hans
main_menu_t_slot_3_{normal,hover,down}_zh-Hans
```

**音频**：
- 音乐：`kro_bgmusic_maintheme[master_25-08].ogg`
- 按钮：`Sound_GUIButtonCommon.ogg`
- 界面切换：`GUITransitionOpen.ogg` / `GUITransitionClose.ogg`
- 公告/新内容：`Sound_MapNewFlag.ogg`（或 `GUIMapNewFlah` 逻辑名）

**使用建议**：
- `screen_slots-1.png` 是一张图集页，看起来像完整菜单，但实际要把 `main_menu_bg`、按钮、存档槽等作为独立 `AtlasTexture` 摆放，不能直接当整屏贴图。
- 两种文字做法：
  1. **1:1 还原**：用 `main_menu_t_*_zh-Hans` 预烘焙文字帧，视觉最接近原版。
  2. **可维护**：用字体 + `strings/zh-Hans.lua` 里的文本实时渲染，方便改语言。
- 存档槽还没有存档数据格式，需要自己设计（建议先做 3 个本地槽位，JSON 存档）。

---

### 3.3 选项界面

**图集**：[view_options-1.png](../_assets/kr3-desktop/images/fullhd/view_options-1.png)（1024×1024，约 19 帧）

| 帧名 | 用途 |
|---|---|
| `options_bg_notxt` | 选项界面大底图（深色藤蔓木框） |
| `options_bar` | 顶部/底部横条 |
| `options_barBg` | 横条底图 |
| `options_button_bg_0001` / `_0002` | 按钮底图/按下态 |
| `options_comboBox_0001` / `_0002` | 下拉框/组合框 |
| `options_difArrows_0001` / `_0002` | 难度左右箭头 |
| `options_difTxt_0001` / `_0002` / `_0003` | 预烘焙难度文字：CASUAL / NORMAL / VETERAN |
| `options_sounds_0001..0006` | 音乐/音效开关图标（开/关/悬停等） |
| `select_bg` | 选中/高亮底图 |

**音频**：
- `Sound_GUIButtonCommon.ogg`
- 切换音效可用 `Sound_SpellSelect.ogg`

**备注**：
- [screen_settings-1.png](../_assets/kr3-desktop/images/fullhd/screen_settings-1.png) 只有 `game_image` 一张宣传缩略图，**不是设置界面**；真正的设置界面用 `view_options`。
- 选项界面的难度文字也可以不用预烘焙图，改用字体渲染，方便本地化。

---

### 3.4 制作人员（Credits）

**图集**：[screen_credits-1.png](../_assets/kr3-desktop/images/fullhd/screen_credits-1.png)（2048×2048，5 帧）

| 帧名 | 用途 |
|---|---|
| `credits_back_bg_0001` / `_0002` | 卷轴/纸张背景 |
| `credits_new_bg` | 新版背景 |
| `credits_knife` | 装饰匕首 |
| `credits_logo` | Ironhide Logo |

**音频**：`kro_bgmusic_creditos[master].ogg`

**文字**：`strings/*.lua` 中的 `CREDITS_*` 键；用字体渲染。

---

### 3.5 世界地图 / 关卡选择

**图集**：
- [screen_map-1.png](../_assets/kr3-desktop/images/fullhd/screen_map-1.png) … `screen_map-4.png`
- [screen_map_animations-1.png](../_assets/kr3-desktop/images/fullhd/screen_map_animations-1.png) … `screen_map_animations-5.png`

`screen_map-1.png` 是最有用的**布局参考图**：左边是世界地图，右边是按钮栏、英雄栏、关卡信息、星星等。

**关键帧/组**：

| 帧名/组 | 用途 |
|---|---|
| `map_background_0001..0012` | 世界地图背景/章节地图拼块 |
| `stage_thumbs_0001..0022` | 22 个关卡的缩略图（关卡节点） |
| `map_flag_0001..` | 地图上的关卡旗帜/节点（约 182 帧） |
| `mapFlag_star_0001..` | 旗帜上的星星（约 17 帧） |
| `map_flag_heroic_0001..` | 英雄模式旗帜（约 15 帧） |
| `flag_bullet_0001..0010` | 旗帜装饰/子弹形标记 |
| `mapButtons-notxt_0001..0012` | 右侧地图按钮（无文字） |
| `map_configBtns_0001..0015` | 设置/配置按钮 |
| `mapButtons_portrait_hero_0001..0016` | 英雄头像按钮 |
| `mapStarsContainer_numbers_0001..` | 星星数量容器数字 |
| `hero_bar_init` / `hero_bar_middle` / `hero_bar_end` | 英雄栏 |
| `levelSelect_Mode_notxt_0001..` | 关卡模式（战役/英雄/钢铁） |
| `levelSelect_modeRules_0001..` | 模式规则说明底图 |
| `levelSelect_difficulty_0001..` | 难度选择 |
| `levelSelect_badges_0001..` | 关卡徽章 |
| `levelSelect_startMode_notxt_0001..` | 开始按钮底图 |
| `difficulty_*` | 难度界面底图/按钮/插图 |
| `YellowBar` | 黄色进度/分隔条 |
| `Upgrades_*` / `Disabled_Upgrades_*` | 升级商店入口/图标（后续） |
| `Achievements_*` | 成就入口/页面（后续） |
| `heroroom_*` | 英雄房间（后续） |
| `encyclopedia_*` | 图鉴入口/页面（后续） |

**地图动画**：
- `screen_map_animations-1..5`：旗帜飘动、云、地图环境动画；约 3880 个帧名条目。
- 帧名不一定语义化，需要解包后按图集位置/动画分组来组织。

**音频**：
- 地图音乐：`kre_bgmusic_map[master_25-08].ogg`
- 地图路点/新旗：`Sound_MapRoad.ogg`、`Sound_MapNewFlag.ogg`
- 界面切换：`GUITransitionOpen.ogg` / `GUITransitionClose.ogg`
- 按钮：`Sound_GUIButtonCommon.ogg`

**关卡选择流程建议**：
1. 点 `stage_thumbs_*` 打开关卡信息。
2. 选难度：`levelSelect_difficulty_*` / `difficulty_*`。
3. 选模式：`levelSelect_Mode_notxt_*`。
4. 点开始：`levelSelect_startMode_notxt_*` → 加载界面 → 第一关。

**注意**：
- `stage_thumbs_0001..0022` 对应 22 个关卡，但**序号和关卡编号的对应关系需要解包坐标 + 原版地图位置核对**。第一关先按 `stage_thumbs_0001` 做占位，后面再校正。
- 地图右侧的英雄/成就/图鉴/商店按钮属于 meta 系统，第一版可以先只保留“开始/返回/设置”。

---

### 3.6 难度 / 模式选择

**图集**：主要在 `screen_map` 中，部分在 `view_options`。

| 帧名/组 | 用途 |
|---|---|
| `difficulty_bg_wide_notxt` | 难度选择宽底图 |
| `difficulty_select_bg` | 难度选择背景 |
| `difficulty_select_btn_0001` / `_0002` | 难度选择按钮 |
| `difficulty_btns_ilustraciones_0001..0004` | 难度插图（4 张） |
| `difficulty_btns_notxt_marco_0001..0003` | 难度按钮边框 |
| `levelSelect_difficulty_*` | 关卡信息里的难度选择 |
| `levelSelect_Mode_notxt_*` | 模式切换 |
| `levelSelect_modeRules_*` | 模式规则 |
| `options_difTxt_0001..0003` | CASUAL / NORMAL / VETERAN 预烘焙文字 |

**音频**：
- `Sound_GUIButtonCommon.ogg`
- 开始关卡前可播放 `GUITransitionOpen.ogg`

**备注**：
- 原版难度影响敌人血量/数量/金币等；这些数值不在资源包，需要自己定义。第一版建议先实现“普通”难度，再把难度倍率做成数据配置。

---

### 3.7 关卡加载 / 过场

**加载背景**：[loading_elven_woods-1.png](../_assets/kr3-desktop/images/fullhd/loading_elven_woods-1.png)（1920×1080，第一章森林小路）

**加载 UI**：[loading_common-1.png](../_assets/kr3-desktop/images/fullhd/loading_common-1.png)（2048×2048，4 帧）

| 帧名 | 用途 |
|---|---|
| `loading_bar` | 进度条填充 |
| `loading_barBg_0001` / `_0002` | 进度条底图 |
| `loading_vignette_small` | 暗角/遮罩 |

**过场/漫画**：
- `comic_1-1.png` … `comic_9-*`：剧情漫画页；第一章开头可用 `comic_1`。
- 漫画文字/对白在 `strings` 里（`COMIC_*` 键）。

**音频**：
- 加载/战斗前音乐：`kro_bgmusic_t1_prebattle1_[master_25-08].ogg`
- 进入战斗：`kro_bgmusic_t1_battle1_v4[master_03-11].ogg`
- 切换音效：`GUITransitionOpen.ogg` / `GUITransitionClose.ogg`

**备注**：
- 原版加载界面可能有提示文字（TIP），从 `strings` 里取 `TIP_*`。
- 第一版可以省略漫画，直接加载 → 第一关。

---

### 3.8 战斗 HUD（第一关）

**图集**：[gui_common-1.png](../_assets/kr3-desktop/images/fullhd/gui_common-1.png)、[gui_common-2.png](../_assets/kr3-desktop/images/fullhd/gui_common-2.png)

#### 顶部信息栏

| 帧名/组 | 用途 |
|---|---|
| `base_gui_kr3_tile` | 顶部 HUD 可平铺底纹 |
| `base_info_bar` | 信息栏底板 |
| `base_info_bar_bg` | 信息栏背景 |
| `base_info_icons_0001..0012` | 生命/金币/波次等小图标 |
| `heart_0001..0015` | 生命心形图标/动画 |
| `gold_gnome` | 金币/侏儒图标 |
| `victory_star` | 胜利星图标 |

#### 波次 / 奖励

| 帧名/组 | 用途 |
|---|---|
| `bg_bottom_nextwave` | 底部“下一波”栏背景 |
| `nextwave_0001` / `_0002` | 下一波按钮状态 |
| `nextwave_coin_0001..0014` | 提前召唤奖励金币动画 |
| `nextwaveTimer_0001..0003` / `_0020` / `_Full` | 下一波倒计时数字 |
| `nextwaveTimer_glow_0001..0003` | 倒计时发光 |
| `waveReward_0000..0011` | 波次奖励文字/图标 |
| `waveRewardTimer_0000..0012` | 奖励倒计时 |
| `waveFlag_0001..0004` | 波次旗帜 |

#### 塔建造/升级/出售

| 帧名/组 | 用途 |
|---|---|
| `main_icons_0005/0014/0015/0019/0020/0100..0114` | 主塔图标（不同塔/等级） |
| `main_icons_*_disabled` | 禁用态 |
| `main_icons_over` | 悬停/高亮 |
| `special_icons_0020/0021/0100..0128` | 特殊/升级技能图标 |
| `special_icons_*_disabled` | 禁用态 |
| `special_icons_bg` | 特殊图标背景 |
| `power_button_icons_0001..0018` | 技能/英雄按钮图标 |
| `power_button_mask_0001..0045` | 技能冷却遮罩 |
| `power_nbrs_0001..0003` | 技能数量数字 |
| `power_rank_0001` / `_0002` | 技能等级 |
| `power_loading` | 技能加载/冷却 |
| `button_border_0001` / `_0002` | 小按钮边框 |
| `button_border_large_0001` / `_0002` | 大按钮边框 |
| `glow_ico_main` / `glow_ico_sell` / `glow_ico_special` / `glow_ico_sub` | 图标光效 |
| `tooltip_bg_small` / `tooltip_bg_standard` | 提示框背景 |
| `tooltip_arrow` | 提示框箭头 |
| `tooltip_icons_0001..0010` | 提示框图标 |
| `rally_feedback_0001..0030` | 集结点/移动反馈动画 |
| `confirm_feedback_0001..0011` | 确认反馈 |
| `error_feedback_0001..0014` | 错误/不可用反馈 |
| `effect_powerbuy_0001..0023` | 购买技能/力量特效 |
| `button_continue_chains` / `button_restart_chains` | 继续/重开按钮装饰 |

#### 英雄 / 技能 / 援军指针

| 帧名/组 | 用途 |
|---|---|
| `heroPortrait_0001..0030` | 英雄头像（小） |
| `heroPortrait_L_0001..0030` | 英雄头像（大/左） |
| `heroPortrait_R_0001..0030` | 英雄头像（右） |
| `heroPortrait_bg` / `_selected` / `_dead` / `_separator` | 头像框/选中/死亡/分隔 |
| `pointer_hero_power_0001..0018` | 英雄技能指向/施法动画 |
| `pointer_reinforce_0001..0004` | 援军指针 |
| `pointer_set_rally_0001..0010` | 设置集结点指针 |
| `pointer_area_blue/green/orange_0001..0010` | 范围指示 |
| `pointer_point_blue/green/orange_0001..0010` | 点选指示 |
| `pointer_fireball_0001..0032` | 火球技能指针 |
| `pointer_pirate_cannons` | 海盗炮击指针（后续） |

#### 胜利 / 失败 / 暂停

| 帧名/组 | 用途 |
|---|---|
| `victoryStars_0001..0054` | 胜利星星动画 |
| `victoryBadges_notxt_0001..0003` | 胜利徽章底图 |
| `victory_star` | 单颗星 |
| `defeat_bg_notxt` | 失败界面底图 |
| `pause_base` | 暂停菜单底板 |
| `pause_btn_0001` / `_0002` | 暂停按钮 |
| `button_continue_chains` / `button_restart_chains` | 继续/重开装饰 |

**音频**：
- 战斗音乐：`kro_bgmusic_t1_battle1_v4[master_03-11].ogg`、`kro_bgmusic_t1_battle2[master_25-08].ogg`
- 胜利：`kro_bgmusic_victory[master_03-11].ogg`、`Sound_WinStars.ogg`
- UI：`Sound_GUIButtonCommon.ogg`、`Sound_GUIOpenTowerMenu.ogg`、`Sound_GUIMouseOverTowerIcon.ogg`、`Sound_GUITowerBuilding.ogg`、`Sound_GUITowerSell.ogg`、`Sound_GUIPlaceRallyPoint.ogg`
- 下一波：`Sound_WaveIncoming.ogg`、`Sound_NextWaveReady.ogg`

**备注**：
- `gui_common` 的图标编号不是语义化命名，需要解包后做“帧 → 图标含义”的映射表；上表是按组归类，具体哪个编号对应 Archer/Barracks/Mage/Artillery 还要核对。
- `defeat_bg_notxt` 是失败底图，文字用字体/字符串渲染。

---

### 3.9 第一关塔资源（go_towers）

**图集**：[go_towers-1.png](../_assets/kr3-desktop/images/fullhd/go_towers-1.png)、`go_towers-2.png`、`go_towers-3.png`

#### 建塔旗/塔基

| 帧名 | 用途 |
|---|---|
| `build_archer` | 可建 Archer 塔的旗/标记 |
| `build_barracks` | 可建 Barracks 的旗 |
| `build_mage` | 可建 Mage 塔的旗 |
| `build_artillery` | 可建 Artillery 的旗 |
| `DefenseFlag_water` | 水面防御旗 |
| `archer_towers` | Archer 塔基/底座 |
| `barracks_towers_layer1` / `_layer2` | Barracks 塔基/升级层 |
| `mage_towers_layer1` / `_layer2` | Mage 塔基/升级层 |
| `artillery_base` | Artillery 塔基 |

#### 四类基础塔（第一关）

| 塔 | 主要精灵组 | 说明 |
|---|---|---|
| Archer | `archer_shooter`（20 帧） | 1 级 Archer 塔射击 |
| Archer 升级 | `archer_silver_shooter`（220 帧） | 银射手/高级 Archer |
| Archer 变体 | `archer_arcane_shooter`（64 帧） | Arcane Archer（后续/特殊） |
| Barracks | `soldiers_123`（120 帧） | 兵营士兵（3 个等级共用帧组） |
| Barracks 升级 | `barracks_towers_layer1/2` | 兵营塔基/升级 |
| Barracks 特殊 | `bladeSinger`（133 帧） | Bladesinger（高级兵种/后续） |
| Mage | `mage_tower_shooter`（64 帧） | 1 级 Mage 塔射击 |
| Mage 升级 | `mage_towers_layer1/2`（各 98 帧） | Mage 塔基/升级 |
| High Elven Mage | `mage_highElven_shooter`（138 帧） | 高级 Elven Mage |
| Wild Magus | `mage_wild_shooter`（193 帧） | 高级 Wild Magus |
| Artillery | `artillery_thrower`（145 帧） | 1 级 Artillery 投石 |
| Artillery 升级 | `artillery_thrower_lvl2` / `_lvl3`（各 145 帧） | 2/3 级 Artillery |
| Artillery 特殊 | `artillery_tree_layer1..9`（各 153 帧） | 树塔/森林炮台视觉（后续） |
| Forest Keepers | `forestKeeper`（155 帧） | 森林守护者（特殊塔/后续） |

#### 弹道/特效

| 组 | 用途 |
|---|---|
| `archer_*_proy` | 箭矢/投射物 |
| `mage_proy` / `mage_highElven_proy` / `mage_wild_proy` | 法师弹道 |
| `artillery_thrower_proy` / `artillery_thrower_stones` | 炮弹/石块 |
| `artillery_thrower_explosion` | 炮弹爆炸 |
| `archer_silver_instaKill*` | 银射手秒杀特效 |
| `archer_arcane_sleep_*` | 沉睡箭特效 |
| `forestKeeper_roots` / `_roots2` | 树根缠绕 |
| `stun_big` / `stun_small` | 眩晕特效 |
| `freeze_creep` | 冰冻/减速特效 |

**音频**：
- 弓箭：`Sound_ArrowRelease2.ogg`、`Sound_ArrowRelease3.ogg`、`Sound_ArrowHit2.ogg`、`Sound_ArrowHit3.ogg`
- 法师：`Sound_MageShot.ogg`、`archmage_attack.ogg`
- 炮：`Sound_Bomb1.ogg`
- 士兵：`Sound_SoldiersFighting-01.ogg` … `-05.ogg`
- 建塔/开塔/卖塔：`Sound_TowerBuilding.ogg`、`Sound_TowerOpenDoor.ogg`、`Sound_TowerSell.ogg`
- 兵营语音：`Barrack_Taunt[2]-01c.ogg` 等

**重要缺口**：
- 塔的等级、价格、伤害、射程、攻速不在资源包；需要自己定义。
- 塔动画的“待机/攻击/升级/死亡”帧段没有语义标签，帧名只是序号；需要解包后按动画顺序标注。

---

### 3.10 第一关敌人资源（go_enemies_elven_woods）

**图集**：[go_enemies_elven_woods-1.png](../_assets/kr3-desktop/images/fullhd/go_enemies_elven_woods-1.png)

| 精灵组 | 帧名条目数 | 推断用途 |
|---|---:|---|
| `gnoll_gnawer` | 186 | 基础近战 gnoll（Gnoll Gnawer） |
| `gnoll_blighter` | 206 | 远程/法术 gnoll（Gnoll Blighter，自然腐蚀者） |
| `gnoll_burner` | 148 | 火焰投掷 gnoll（Gnoll Burner） |
| `gnoll_reaver` | 99 | 重甲/精英 gnoll（Gnoll Reaver） |
| `hyena` | 71 | 快速野兽（Hyena） |
| `perython` | 61 | Perython（飞行/特殊敌人，需核对） |
| `catapult-f` | 116 | 敌方投石车/攻城单位（Catapult） |
| `gnoll_blighter_energy` | 31 | Blighter 的能量/法术特效 |

**补充敌人（按波次使用）**：
- `go_enemies_common-1.png`：`webspitterSpider`、`sword_spider`、`ettin`、`screecher_bat`、`twilight_avenger`、`harraser`、`scourger`、`rabbit` 等。
- 第一关如果按原版，应先用 `go_enemies_elven_woods` 的 gnoll/hyena/perython；是否混入 common 敌人需要核对原版第一关波次。

**音频**：
- 敌人语音/攻击音效不一定按敌人名命名；需要解包 `sounds.lua` 的逻辑名来映射。
- 已确认的相关文件示例：
  - `kro_sfx_crystallizedgnoll_v2.ogg`
  - `kro_sfx_gnoll_outofbush_modif.ogg`
  - `kre_sfx_hyena_death.ogg`
  - `kre_sfx_hyena_howl[op1_singrowl].ogg`
  - `kre_sfx_hyena_specialstomp.ogg`
- 通用死亡/攻击：`Sound_EnemyGoblinDead.ogg`、`Sound_EnemyOrcDead.ogg`、`Sound_EnemyBigDead.ogg`、`Sound_WolfAttack.ogg` 等。

**重要缺口**：
- 敌人帧名是纯序号（如 `gnoll_gnawer_0001`），没有 `walk/attack/death` 语义；需要按图集顺序和原版表现标注动画段。
- 敌人血量、护甲、速度、赏金、波次配置不在资源包。

---

### 3.11 第一关场景/装饰

| 资源 | 用途 |
|---|---|
| `go_stage01_bg-1.png` | 第一关完整背景（1980×1080） |
| `go_stage01-1.png` | 第一关专属动画 `stage1_gandalf_0001..0046`（场景 NPC/物件，具体身份需核对） |
| `go_stages_elven_woods-1.png` | 第一章场景小动物/装饰：`bambi_*`、`ewok_*` |
| `go_decals-1.png` | 地面贴花：阴影、血迹、弹坑、旗帜、法术痕迹 |
| `screen_map` 的 `stage_thumbs_0001` | 第一关缩略图（待核对序号） |

**贴花常用帧**：
- `decal_arrow`
- `decal_blood_0001..0005`
- `decal_bomb_crater`
- `decal_flying_shadow`
- `defendFlag_0060` / `defendFlag_0069`
- `artillery_thrower_explosion_decal`
- `forestKeeper_soldierBuff_decal_*`

**音频/环境**：
- `kro_sfx_ambience_branchesandfaery1.ogg` / `2.ogg`
- `kre_sfx_ambience_singlebirdandstream.ogg`
- `kro_sfx_ambience_winds[op1].ogg` / `[op2].ogg`
- `kro_sfx_ambience_windandowls1.ogg`
- `kro_sfx_ambience_wardrums[op1/2/3].ogg`（战斗紧张感）

---

### 3.12 教程 / 通知 / 新内容提示

**教程图集**：[gui_tutorial-1.png](../_assets/kr3-desktop/images/fullhd/gui_tutorial-1.png)、`gui_tutorial-2.png`

| 帧名 | 用途 |
|---|---|
| `tutorial_slide1_notxt` / `_2` / `_3` | 教程整页底图（无文字） |
| `balloon_buildhere_bg` | “在这里建塔”气泡 |
| `balloon_clickhere_bg` | “点击这里”气泡 |
| `balloon_newpower_bg` | “新力量”气泡 |
| `balloon_nextwave_bg` | “下一波”气泡 |
| `balloon_startbattle_bg` | “开始战斗”气泡 |
| `balloon_taphere_bg` | “点这里”气泡 |
| `tutorial_but_gotcha_bg_0001/0002` | “知道了”按钮 |
| `tutorial_but_gotcha_bg_long_0001/0002` | 长按钮 |
| `tutorial_tit_instructions_bg` | 教程标题底图 |

**通知图集**：[gui_notifications_common-1.png](../_assets/kr3-desktop/images/fullhd/gui_notifications_common-1.png)

| 帧名/组 | 用途 |
|---|---|
| `alert_creep_notxt_0001..0040` | 敌人警报/新敌人提示图标 |
| `alert_tip_notxt_0001..0010` | 提示图标 |
| `notifications_tit_generics_bg_0001/0002` | 通用通知标题底图 |
| `notifications_tit_newenemy_bg` | 新敌人标题底图 |
| `notifications_tit_newpower_bg` | 新力量标题底图 |
| `notifications_tit_towers_bg` | 新塔标题底图 |
| `notifications_but_dark_bg_0001/0002` | 深色通知按钮 |
| `notifications_but_lightblue_bg_0001/0002` | 浅蓝通知按钮 |
| `notifications_polaroid_overlay` | 拍立得相框 |
| `notifications_polaroid_overlay_small_shadow` | 拍立得阴影 |
| `notifications_newenemy_polaroidTop` | 新敌人拍立得顶部 |
| `achievements_box_large` | 成就大框 |
| `tutorial_*` | 教程按钮/标题复用 |

**幻灯片图集**：[gui_notifications_bg](../_assets/kr3-desktop/images/fullhd/gui_notifications_bg-1.png)（15 页）

| 帧名 | 用途 |
|---|---|
| `notifications_newenemy` | 新敌人提示大图 |
| `notifications_tips_slides_notxt_0001..0007` | 提示幻灯片（无文字） |
| `tutorial_powers_polaroids_0001..0003` | 力量教学拍立得 |
| `tutorial_arcaneCrystal` | 奥术水晶教学图 |
| `tutorial_magicBlosom` | 魔法花教学图 |
| `tutorial_paralyzingTree` | 麻痹树教学图 |
| `tutorial_venomPlant` | 毒液植物教学图 |

**音频**：
- `Sound_NotificationOpen.ogg` / `Sound_NotificationClose.ogg`
- `Sound_NotificationPaperOver.ogg`
- `Sound_NotificationSecondLevel.ogg`
- `Sound_QuestCompleted.ogg` / `Sound_QuestFailed.ogg`
- `Sound_AchievementWin.ogg`

---

### 3.13 商店 / 升级 / 成就 / 英雄房间 / 图鉴（后续）

这些不是第一阶段目标，但资源已齐，后续可以直接接：

| 界面 | 资源 |
|---|---|
| 升级商店 | `screen_map` 的 `Upgrades_*`、`Disabled_Upgrades_*`、`YellowBar`；`gui_shop` 的 `inaps_*` |
| 宝石/内购商店 | `gui_shop-1.png`（48 帧）、`gui_shop_bg-1/2.png` |
| 成就 | `achievements-1.png`（1024，约 190 帧）；`screen_map` 的 `Achievements_*`；`gui_notifications_common` 的 `achievements_box_large` |
| 英雄房间 | `screen_map` 的 `heroroom_*`；`gui_portraits-1.png`；`gui_common` 的 `heroPortrait_*` |
| 图鉴 | `encyclopedia-1..96.png`（260×250）；`encyclopedia_thumbs-1.png`；`screen_map` 的 `encyclopedia_*` |

这些界面的文字都在 `strings` 里，图标/头像在对应图集里。

---

## 4. 第一关资源包（MVP 汇总）

### 4.1 必用文件

```text
kr3-desktop/images/fullhd/
  go_stage01_bg-1.png          # 第一关背景 1980×1080
  go_stage01-1.png             # 第一关专属动画
  go_enemies_elven_woods-1.png # 第一章敌人（gnoll 等）
  go_towers-1.png              # 塔/弹道/特效
  go_towers-2.png
  go_towers-3.png
  gui_common-1.png             # HUD
  gui_common-2.png
  gui_tutorial-1.png           # 教程
  gui_tutorial-2.png
  gui_notifications_common-1.png
  loading_elven_woods-1.png    # 加载背景
  loading_common-1.png         # 加载条
  go_decals-1.png              # 贴花（可选）
  go_stages_elven_woods-1.png  # 场景小动物（可选）
```

### 4.2 第一关音乐/音效

```text
sounds/files/
  kro_bgmusic_t1_prebattle1_[master_25-08].ogg
  kro_bgmusic_t1_battle1_v4[master_03-11].ogg
  kro_bgmusic_t1_battle2[master_25-08].ogg
  kro_bgmusic_victory[master_03-11].ogg
  kro_sfx_ambience_branchesandfaery1.ogg
  kro_sfx_ambience_branchesandfaery2.ogg
  kre_sfx_ambience_singlebirdandstream.ogg
  Sound_GUIButtonCommon.ogg
  Sound_GUIOpenTowerMenu.ogg
  Sound_GUIMouseOverTowerIcon.ogg
  Sound_GUITowerBuilding.ogg
  Sound_GUITowerSell.ogg
  Sound_GUIPlaceRallyPoint.ogg
  Sound_NextWaveReady.ogg
  Sound_WaveIncoming.ogg
  Sound_ArrowRelease2.ogg
  Sound_ArrowRelease3.ogg
  Sound_ArrowHit2.ogg
  Sound_ArrowHit3.ogg
  Sound_MageShot.ogg
  Sound_Bomb1.ogg
  Sound_SoldiersFighting-01.ogg ... -05.ogg
```

### 4.3 第一关还缺的数据

这些必须在代码/配置里重建，资源包里没有：

1. 路径（spline/waypoints）
2. 建塔点坐标（build spots）
3. 敌人出生点、终点/防守点
4. 波次表：每波敌人类型、数量、间隔、延迟
5. 敌人属性：血量、护甲、速度、赏金、特殊能力
6. 塔属性：价格、伤害、射程、攻速、升级树
7. 初始金币、生命值
8. 难度倍率（Casual/Normal/Veteran）
9. 动画语义：哪个帧段是待机/行走/攻击/死亡
10. UI 布局坐标、锚点、缩放
11. 存档格式

其中 1–4 必须按原版第一关布局手工标注；可以先在背景图上画路径/建塔点，再导出 JSON。

---

## 5. 字体与本地化

### 5.1 字体

目录：`_assets/all-desktop/fonts/`

| 字体 | 建议用途 |
|---|---|
| `ObelixPro.ttf` | 英文标题/按钮/大标题（卡通粗体） |
| `TOONISH.ttf` | 卡通标题/横幅 |
| `Comic Book Italic.ttf` | 对话/说明文字（手写感） |
| `DroidSans.ttf` / `DroidSansBold.ttf` | 正文/数字/工具提示 |
| `DroidSansMono.ttf` | 调试/等宽 |
| `Verdana.ttf` | 通用后备 |
| `Heuristica_Italic.otf` | 正文斜体/说明 |
| `Sun Yun He Xuan Li Ti.ttf` | **简体中文手写风格标题/按钮** |
| `NotoSansCJKjp-Regular/Bold.otf` | 日文/中文后备（CJK） |
| `NotoSansCJKkr-Regular/Bold.otf` | 韩文 |
| `JejuHallasan_Regular.ttf`、`JIMOJW.ttf`、`NanumPen.otf`、`YIKES.ttf` 等 | 韩文/其他语言专用 |

**建议**：
- 中文界面优先用 `Sun Yun He Xuan Li Ti.ttf`，它能保留原版的手绘感。
- 数字/工具提示用 `DroidSans` 或 `Verdana`。
- 英文字体只用于英文模式；中文字体不要直接拿 `ObelixPro` 渲染（缺中文字形）。
- 字体是第三方版权资源，和美术一样不能随 MIT 仓库分发；本地开发可放在 `_assets` 或 `assets/fonts/`（gitignore）。

### 5.2 字符串

目录：`_assets/kr3-desktop/strings/`

| 文件 | 语言 |
|---|---|
| `en.lua` | 英语 |
| `zh-Hans.lua` | 简体中文 |
| `zh-Hant.lua` | 繁体中文 |
| `de.lua` / `es.lua` / `fr.lua` / `ja.lua` / `ko.lua` / `pt.lua` / `ru.lua` / `kr.lua` | 其他语言 |

已确认的键类型：
- `ENEMY_*_NAME` / `ENEMY_*_DESCRIPTION`
- `TOWER_*_NAME` / `TOWER_*_DESCRIPTION`
- `HERO_*`
- `TIP_*`
- `DIFFICULTY_*`
- `LEVEL_MODE_*`
- `CREDITS_*`
- `COMIC_*`
- `ELVES_*`（Origins 专属）

**注意**：这些 `.lua` 也是 LuaJIT 2.0 字节码，需要解码；不能直接用文本编辑器打开。第一版可以：
- 从 `strings/zh-Hans.lua` 解出键值，导出为 `data/strings/zh-Hans.json`；
- 或先用少量手写文本，等解码工具做好再补齐。

---

## 6. 音频总览

目录：`_assets/kr3-desktop/sounds/files/`（590 个文件）

### 6.1 音乐

| 文件 | 用途 |
|---|---|
| `kro_bgmusic_maintheme[master_25-08].ogg` | 主菜单主题 |
| `kre_bgmusic_map[master_25-08].ogg` | 世界地图 |
| `kro_bgmusic_t1_prebattle1_[master_25-08].ogg` | 第一章战斗前 1 |
| `kro_bgmusic_t1_prebattle2[master_30-09].ogg` | 第一章战斗前 2 |
| `kro_bgmusic_t1_battle1_v4[master_03-11].ogg` | 第一章战斗 1 |
| `kro_bgmusic_t1_battle2[master_25-08].ogg` | 第一章战斗 2 |
| `kro_bgmusic_t2_*` / `t3_*` | 后续章节 |
| `kro_bgmusic_bossfight[master].ogg` | Boss 战 |
| `kro_bgmusic_victory[master_03-11].ogg` | 胜利 |
| `kro_bgmusic_creditos[master].ogg` | 制作人员 |
| `MusicSuspense.ogg` | 悬念/过场 |

MP3 与 OGG 基本重复；Godot 优先用 OGG。

### 6.2 UI 音效

```text
Sound_GUIButtonCommon.ogg
Sound_GUIBuyUpgrade.ogg
Sound_GUIMouseOverTowerIcon.ogg
Sound_GUIOpenTowerMenu.ogg
Sound_GUITowerBuilding.ogg
Sound_GUITowerSell.ogg
Sound_GUITowerOpenDoor.ogg
Sound_GUIPlaceRallyPoint.ogg
Sound_GUISpellSelect.ogg
Sound_GUISpellRefresh.ogg
Sound_GUINextWaveIncoming.ogg
Sound_GUINextWaveReady.ogg
Sound_GUIWinStars.ogg
Sound_GUIAchievementWin.ogg
Sound_GUINotificationOpen.ogg
Sound_GUINotificationClose.ogg
Sound_GUINotificationPaperOver.ogg
Sound_GUINotificationSecondLevel.ogg
Sound_GUIQuestCompleted.ogg
Sound_GUIQuestFailed.ogg
Sound_GUILooseLife.ogg
Sound_GUICoins.ogg
GUITransitionOpen.ogg
GUITransitionClose.ogg
```

### 6.3 环境音

```text
kro_sfx_ambience_branchesandfaery1.ogg
kro_sfx_ambience_branchesandfaery2.ogg
kre_sfx_ambience_singlebirdandstream.ogg
kro_sfx_ambience_winds[op1].ogg
kro_sfx_ambience_winds[op2].ogg
kro_sfx_ambience_windandowls1.ogg
kro_sfx_ambience_wardrums[op1/2/3].ogg
kro_sfx_ambience_spiders_v2[op1].ogg
```

### 6.4 单位/塔音效

```text
Sound_ArrowRelease2.ogg / 3.ogg
Sound_ArrowHit2.ogg / 3.ogg
Sound_MageShot.ogg
Sound_Bomb1.ogg
Sound_SoldiersFighting-01.ogg ... -05.ogg
Sound_TowerBuilding.ogg
Sound_TowerOpenDoor.ogg
Sound_TowerSell.ogg
Sound_EnemyGoblinDead.ogg
Sound_EnemyOrcDead.ogg
Sound_EnemyBigDead.ogg
Sound_WolfAttack.ogg
Sound_SpiderAttack2.ogg
Sound_HumanDead1..4.ogg
```

**重要**：
- `sounds.lua`、`groups.lua` 里有逻辑名到文件/分组的映射（例如 `GUIButtonCommon` → `Sound_GUIButtonCommon.ogg`），也是编译字节码；精确的敌人语音/攻击音映射需要解析。
- 先按文件名直接加载可用的音效，后续再做逻辑名映射表。

---

## 7. Godot 4 使用建议

### 7.1 不要直接把 `_assets` 放进 Godot 的导入范围

Godot 会扫描并导入项目目录下所有资源。`_assets` 有 486 张 PNG、590 个音频，直接放进去会让导入非常慢、`.godot` 缓存膨胀。

建议：

1. 在 `_assets/` 下放一个空的 `.gdignore` 文件，让 Godot 忽略整个目录。
2. 原始资源保留在 `_assets`（gitignore）。
3. 只把第一关/菜单需要的少量文件复制到 `assets/atlas/`、`assets/audio/`、`assets/fonts/`（这三个目录 gitignore），让 Godot 导入。
4. 仓库里提交 `tools/` 脚本、`data/atlas/`、`data/sequences/`、其余 `data/` 配置和占位图。

```text
OpenRush/
├─ _assets/                 # 原始资源，.gdignore + .gitignore
├─ assets/                  # 标准 Godot 素材根目录
├─ assets_placeholder/      # 可提交的占位图（自己画的/CC0）
├─ data/atlas/              # 解包出的 JSON 元数据（不含图片，可提交）
├─ data/                    # 关卡/波次/塔/敌人数值（可提交）
├─ tools/atlas/             # 解包脚本（可提交）
├─ scenes/                  # Godot 场景
└─ scripts/                 # GDScript
```

### 7.2 图集读取方式

**推荐**：保留整张图集 PNG，用 `AtlasTexture` 的 `region` 取帧，不切片成几百张小图。

```gdscript
# 概念示例（坐标来自解包后的 JSON）
var atlas: Texture2D = load("res://assets/atlas/go_enemies_elven_woods-1.png")
var frame := AtlasTexture.new()
frame.atlas = atlas
frame.region = Rect2(x, y, w, h)   # 从 atlas JSON 读取
frame.filter_clip = true
sprite.texture = frame
```

优点：
- 一张 2048 图集只导入一次，显存/导入开销低。
- 帧坐标可以热更新（JSON）。
- 不需要生成几千个小 PNG。

注意：
- `trim` 是 `[左, 上, 右, 下]`，不是矩形。裁剪帧必须按 `offset_x/offset_y` 贴回 `source_w × source_h` 画布，否则角色会偏移。
- 角色脚底对齐点是 `source_h` 底部，不是裁剪后的 `h` 底部。
- 原图集把相邻两帧存成 `alias`（像素完全相同）；`gnoll_gnawer` 186 个条目实际只有 96 个独立帧。

### 7.3 动画

- 敌人/塔的帧名是序号，不是语义化动画名。`tools/anim_split.py` 已把帧名切成组并去掉重复帧；语义标注（哪段是 walk/attack/death）仍需人工确认：`tools/_previews/strips/<atlas>/<group>.png` 带帧序号，`--gif` 可以看动画。建议生成一份手工映射：
  ```json
  {
    "gnoll_gnawer": {
      "idle": ["gnoll_gnawer_0001", "gnoll_gnawer_0002"],
      "walk": ["gnoll_gnawer_0003", "..."],
      "attack": ["..."],
      "death": ["..."]
    }
  }
  ```
- Godot 里用 `AnimatedSprite2D` + `SpriteFrames`，或自定义 `AtlasAnimator` 按帧名播放。
- 不建议为每个帧创建一个 `.tres` 资源；2000+ 帧会很难维护。运行时按需创建 `AtlasTexture` 并缓存即可。

### 7.4 音频

- Godot 4 直接支持 `.ogg`（`AudioStreamOggVorbis`）和 `.mp3`；优先 OGG。
- 音乐用 `AudioStreamPlayer`，循环播放；音效用 `AudioStreamPlayer` 池。
- 文件名里的 `[master_25-08]` 等是原版混音标记，加载时不需要改文件名，直接引用即可（但路径里有 `[` `]`，在代码里用字符串没问题）。
- 音量/循环点需要自己设置；`sounds.lua` 里可能有分组/音量设置，后续解析。

### 7.5 字体

- 把需要的字体复制到 `assets/fonts/`，Godot 导入为 `FontFile`。
- 中文用 `Sun Yun He Xuan Li Ti.ttf`，英文标题用 `ObelixPro.ttf`。
- 字体授权和美术一样：本地开发可以，公开分发要替换或确认授权。

### 7.6 分辨率

- 原版背景是 1980×1080，UI 图集按 2048 设计。
- 建议 Godot 项目基准分辨率 1920×1080，`canvas_items` 拉伸模式 + `keep` 宽高比。
- 图集按原始像素使用，缩放时用线性过滤（这些是高清手绘风，不是像素画）。

---

## 8. 缺口与下一步

### 8.1 资源包里没有、必须手工补齐

| 缺口 | 影响 | 建议 |
|---|---|---|
| 关卡路径/建塔点/出生点 | 无法直接摆第一关 | 在背景图上手工标注，导出 JSON |
| 波次表 | 无法复刻节奏 | 观察原版第一关或查资料，先做近似 |
| 敌人/塔数值 | 无法平衡 | 先定义简化数值，后续调 |
| 动画语义（idle/walk/attack/death） | 无法直接播放 | 解包后按帧序 + 原版观察标注 |
| UI 布局坐标/锚点 | 界面会歪 | 用截图作为参考，手工摆 |
| 图集 trim 偏移 | 角色会偏移 | 已解出 `offset_x/offset_y` + `source_w/source_h` |
| 音频逻辑名映射 | 找不到具体敌人语音 | 解析 `sounds.lua`/`groups.lua` |
| 存档格式 | 主菜单存档槽无法工作 | 自己设计 JSON 存档 |
| 难度/升级数据 | 模式/商店无法完整 | 先做普通难度，后续补 |

### 8.2 第一版（MVP）建议只做这些

**流程**：
1. Splash（Ironhide Logo）
2. 主菜单（3 个存档槽）
3. 世界地图 / 关卡选择（只显示第一章前几关）
4. 难度选择（先只做 Normal）
5. 加载界面
6. 第一关战斗
7. 胜利/失败/暂停

**资源**：
- 菜单：`screen_splash`、`screen_slots`、`view_options`、`screen_credits`
- 地图：`screen_map-1..4`、`screen_map_animations-1..5`
- 第一关：`go_stage01_bg`、`go_enemies_elven_woods`、`go_towers`、`gui_common`、`gui_tutorial`、`gui_notifications_common`、`loading_elven_woods`、`loading_common`
- 字体：`ObelixPro` + `Sun Yun He Xuan Li Ti` + `DroidSans`
- 音频：主菜单/地图/第一章音乐 + UI 音效 + 基础塔/敌人音效

**暂不做**：
- 成就、图鉴、英雄房间、宝石商店、内购
- 其他章节
- 完整升级树/多难度
- 剧情漫画（可跳过）
- 地图上的英雄/成就/商店按钮

### 8.3 下一步可执行事项

1. 在 `_assets/` 放 `.gdignore`，在 `.gitignore` 加 `_assets/` 和 `assets/atlas|audio|fonts/`。
2. 写图集解包工具：解析 LuaJIT 2.0 字节码 → `data/atlas/<atlas>.json`。
3. 先解 `go_stage01`、`go_enemies_elven_woods`、`go_towers`、`gui_common`、`screen_slots`、`screen_map` 六个图集，生成帧预览图/联系表。
4. 用预览图确认：
   - 第一关敌人动画段（idle/walk/attack/death）
   - 四类塔的 1/2/3 级精灵组
   - HUD 图标编号对应关系
   - 主菜单按钮/存档槽帧
   - 地图 stage_thumbs 编号
5. 在背景图上标注第一关路径/建塔点/出生点，导出 `data/levels/stage01.json`。
6. 再进入正式架构设计（场景、状态机、数据驱动、存档、音频管理）。

---

## 9. 版权与仓库约束

- 原版美术、音频、字体、字符串均归 **Ironhide Game Studio** 所有。
- 本仓库是 MIT；MIT 只覆盖你自己写的代码，**不覆盖 `_assets` 里的原版资源**。
- 本地开发/学习可以保留 `_assets`，但：
  - 不要 `git add _assets`；
  - 不要随 Release 分发原版 PNG/OGG/字体；
  - 公开仓库/演示版应替换为自绘占位图、CC0 音效、开源字体。
- 建议在 `_assets/README.local.md`（不提交）写清楚来源和“仅本地研究使用”。

---

## 10. 附：快速索引

| 想找什么 | 去哪里 |
|---|---|
| 主菜单背景/按钮/存档 | `screen_slots-1.png`、`screen_slots-2.png` |
| 世界地图/关卡节点 | `screen_map-1..4.png`、`screen_map_animations-1..5.png` |
| 选项界面 | `view_options-1.png` |
| 制作人员 | `screen_credits-1.png` |
| 加载界面 | `loading_elven_woods-1.png`、`loading_common-1.png` |
| 战斗 HUD/塔菜单/胜利失败 | `gui_common-1.png`、`gui_common-2.png` |
| 教程/通知 | `gui_tutorial-1/2.png`、`gui_notifications_common-1.png`、`gui_notifications_bg-*` |
| 第一关背景 | `go_stage01_bg-1.png` |
| 第一关敌人 | `go_enemies_elven_woods-1.png` |
| 塔/弹道/特效 | `go_towers-1/2/3.png` |
| 地面贴花/阴影 | `go_decals-1.png` |
| 第一章场景小动物 | `go_stages_elven_woods-1.png` |
| 字体 | `_assets/all-desktop/fonts/` |
| 中文文本 | `strings/zh-Hans.lua`（需解码） |
| 音乐/音效 | `_assets/kr3-desktop/sounds/files/` |

---

> 本报告是“资源调查”，不是最终实现方案。下一步应先做图集解包 + 第一关资源核对，再确定 Godot 场景/目录架构。
