# 存档格式（对齐原版）

原版存档在：

```text
%APPDATA%\kingdom_rush_origins\
  global.lua       # 首次启动时间
  settings.lua     # 画面/音量/语言
  slot_1.lua       # 存档槽 1
```

这些是**明文 Lua**（`local obj1 = {...}; return obj1`），不是字节码，可以直接读。下面的结构是从本机真实存档 `slot_1.lua`（版本 `kr3-desktop-6.4.46`）提取的。

## slot_N.lua 真实结构

```lua
{
  version_string = "kr3-desktop-6.4.46",
  difficulty = 3,                    -- 难度：1/2/3
  gems = 566,                        -- 宝石（内购货币）
  achievement_counters = { ["GNOLLBUSTER"] = 1762, ... },
  achievements = { ["GARDEN_SONG"] = true, ... },
  bag = {},                          -- 道具
  heroes = {
    selected = "hero_elves_archer",
    status = {
      hero_elves_archer = { xp = 16274, skills = { multishot = 1, ... } },
      ...
    }
  },
  levels = {                         -- ★ 关卡进度
    [1] = { stars = 3, [1] = 3 },    -- [1] 是模式：1=战役, stars=星数
    [2] = { stars = 3, [1] = 3 },
    [3] = { stars = 3, [1] = 3 },
    [4] = { stars = 2, [1] = 3 },
    [5] = { stars = 3, [1] = 3 },
    [6] = {}                         -- 存在但未通关
  },
  seen = {                           -- ★ 已解锁内容（教程/塔/敌人/提示）
    TUTORIAL_1 = true, TUTORIAL_2 = true, TUTORIAL_3 = true,
    tower_build_archer = true, tower_build_barrack = true,
    tower_build_mage = true, tower_build_rock_thrower = true,
    tower_archer_1 = true, tower_archer_2 = true, tower_archer_3 = true,
    enemy_gnoll_gnawer = true, enemy_hyena = true, enemy_ettin = true,
    POWER_THUNDERBOLT = true, POWER_REINFORCEMENT = true, ...
  },
  upgrades = {                       -- 全局升级商店等级
    archers = 2, barracks = 2, mages = 2,
    rocks = 2, reinforcements = 1, thunder = 0
  }
}
```

### 从真实存档得到的 3 个结论

1. **`levels` 的键是关卡序号（1..22）**，不是 `stage01` 这种字符串。
2. **`seen` 记录的是"已解锁/已出现"**，塔和敌人都是用 `tower_*` / `enemy_*` 小写键；所以 UI 提示、图鉴解锁可以直接复用这个字段。
3. **四个塔的键是 `archer / barrack / mage / rock_thrower`**，不是 `artillery`。这和字符串表里的 `TOWER_ROCK_THROWER_*` 一致。

## 我们的存档格式（第一版）

第一版只做战役模式，所以比原版简单，但**键名对齐原版**，将来扩展不用改结构：

```json
{
  "version": 1,
  "version_string": "openrush-0.1",
  "slot": 1,
  "difficulty": 2,
  "gems": 0,
  "levels": {
    "1": { "campaign": 3, "heroic": 0, "iron": 0 }
  },
  "seen": {
    "TUTORIAL_1": true,
    "tower_build_archer": true,
    "enemy_gnoll_gnawer": true
  },
  "upgrades": {
    "archers": 0, "barracks": 0, "mages": 0, "rocks": 0,
    "reinforcements": 0, "thunder": 0
  },
  "created_at": "2026-01-01T00:00:00",
  "updated_at": "2026-01-01T00:00:00"
}
```

差异说明：

| 原版 | 第一版 | 原因 |
|---|---|---|
| `levels[n][1] = stars` | `levels["n"].campaign` | 用字符串键更易读；只做战役 |
| `heroes` / `achievements` / `bag` | 不存 | 第一版不做这些系统 |
| `gems` | 保留但恒为 0 | 结构对齐，后续接商店 |

`SaveManager` 实现见 `docs/development-guide.md` 的 3.8 节；键名按本文，不要用旧的 `stages` 字段。

## settings.lua 真实结构

```lua
{
  fps = 60, fullscreen = false, highdpi = false,
  width = 3840, height = 2160,       -- 注意：这是 4K，不是 1080p
  msaa = 0, vsync = false, pause_on_switch = false,
  locale = "zh-Hans",
  texture_size = "fullhd",           -- 对应 images/fullhd
  volume_fx = 1, volume_music = 0.5,
  large_pointer = false
}
```

我们的设置文件（`user://settings.json`）只需要：

```json
{
  "music": 0.5,
  "sfx": 1.0,
  "locale": "zh-Hans",
  "fullscreen": false,
  "vsync": false
}
```

> 原版支持 4K 和 `texture_size` 切换（fullhd / ipad）。我们只用 fullhd，所以不存 `texture_size`。
