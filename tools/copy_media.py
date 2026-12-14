#!/usr/bin/env python3
"""Copy the MVP audio/font files from _assets into assets/.

Only the files this project actually uses are copied; copying the whole
sounds directory (590 files, 63MB) would slow down Godot's import for no
benefit.

Usage:
  python tools/copy_media.py            # copy MVP set
  python tools/copy_media.py --list     # show what would be copied
  python tools/copy_media.py --all-audio  # copy every ogg (not recommended)
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_AUDIO = ROOT / "_assets" / "kr3-desktop" / "sounds" / "files"
RAW_FONTS = ROOT / "_assets" / "all-desktop" / "fonts"
OUT_AUDIO = ROOT / "assets" / "audio"
OUT_FONTS = ROOT / "assets" / "fonts"

MUSIC = [
    "kro_bgmusic_maintheme[master_25-08].ogg",
    "kre_bgmusic_map[master_25-08].ogg",
    "kro_bgmusic_t1_prebattle1_[master_25-08].ogg",
    "kro_bgmusic_t1_battle1_v4[master_03-11].ogg",
    "kro_bgmusic_t1_battle2[master_25-08].ogg",
    "kro_bgmusic_victory[master_03-11].ogg",
    "kro_bgmusic_creditos[master].ogg",
]

AMBIENCE = [
    "kro_sfx_ambience_branchesandfaery1.ogg",
    "kro_sfx_ambience_branchesandfaery2.ogg",
    "kre_sfx_ambience_singlebirdandstream.ogg",
    "kro_sfx_ambience_winds[op1].ogg",
]

UI = [
    "Sound_GUIButtonCommon.ogg",
    "Sound_GUIBuyUpgrade.ogg",
    "Sound_GUIMouseOverTowerIcon.ogg",
    "Sound_GUIOpenTowerMenu.ogg",
    "Sound_TowerBuilding.ogg",
    "Sound_TowerSell.ogg",
    "Sound_TowerOpenDoor.ogg",
    "Sound_RallyPointPlaced.ogg",
    "Sound_SpellSelect.ogg",
    "Sound_SpellRefresh.ogg",
    "Sound_WaveIncoming.ogg",
    "Sound_NextWaveReady.ogg",
    "Sound_WinStars.ogg",
    "Sound_AchievementWin.ogg",
    "Sound_NotificationOpen.ogg",
    "Sound_NotificationClose.ogg",
    "Sound_NotificationPaperOver.ogg",
    "Sound_NotificationSecondLevel.ogg",
    "Sound_QuestCompleted.ogg",
    "Sound_QuestFailed.ogg",
    "Sound_LooseLife.ogg",
    "Sound_Coins.ogg",
    "Sound_MapRoad.ogg",
    "Sound_MapNewFlag.ogg",
    "GUITransitionOpen.ogg",
    "GUITransitionClose.ogg",
]

COMBAT = [
    "Sound_ArrowRelease2.ogg",
    "Sound_ArrowRelease3.ogg",
    "Sound_ArrowHit2.ogg",
    "Sound_ArrowHit3.ogg",
    "Sound_MageShot.ogg",
    "Sound_Bomb1.ogg",
    "Sound_SoldiersFighting-01.ogg",
    "Sound_SoldiersFighting-02.ogg",
    "Sound_SoldiersFighting-03.ogg",
    "Sound_SoldiersFighting-04.ogg",
    "Sound_SoldiersFighting-05.ogg",
    "Sound_EnemyGoblinDead.ogg",
    "Sound_EnemyOrcDead.ogg",
    "Sound_EnemyBigDead.ogg",
    "Sound_EnemyPuffDead.ogg",
    "Sound_WolfAttack.ogg",
    "Sound_SpiderAttack2.ogg",
    "Barrack_Taunt[2]-01c.ogg",
    "kre_sfx_hyena_death.ogg",
    "kre_sfx_hyena_howl[op1_singrowl].ogg",
    "kr3_sfx_basicbarracks_fight.ogg",
]

FONTS = [
    "ObelixPro.ttf",
    "Sun Yun He Xuan Li Ti.ttf",
    "DroidSans.ttf",
    "DroidSansBold.ttf",
    "Comic Book Italic.ttf",
]


def copy_list(names: list[str], src_dir: Path, dst_dir: Path, missing: list[str]) -> int:
    dst_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for name in names:
        src = src_dir / name
        if not src.is_file():
            missing.append(name)
            continue
        dst = dst_dir / name
        if dst.is_file() and dst.stat().st_size == src.stat().st_size:
            continue
        shutil.copy2(src, dst)
        copied += 1
    return copied


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="only print the file list")
    parser.add_argument("--all-audio", action="store_true", help="copy every .ogg in sounds/files")
    args = parser.parse_args()

    if args.all_audio:
        audio = sorted(p.name for p in RAW_AUDIO.glob("*.ogg"))
    else:
        audio = MUSIC + AMBIENCE + UI + COMBAT

    if args.list:
        print(f"audio -> {OUT_AUDIO.relative_to(ROOT)} ({len(audio)} files)")
        for name in audio:
            print(f"  {name}")
        print(f"fonts -> {OUT_FONTS.relative_to(ROOT)} ({len(FONTS)} files)")
        for name in FONTS:
            print(f"  {name}")
        return 0

    missing: list[str] = []
    audio_copied = copy_list(audio, RAW_AUDIO, OUT_AUDIO, missing)
    font_copied = copy_list(FONTS, RAW_FONTS, OUT_FONTS, missing)

    print(f"audio: {audio_copied} copied, {len(audio) - len([m for m in missing if m in audio])} up to date "
          f"-> {OUT_AUDIO.relative_to(ROOT)}")
    print(f"fonts: {font_copied} copied -> {OUT_FONTS.relative_to(ROOT)}")
    if missing:
        print("MISSING (check the exact filename in _assets):", file=sys.stderr)
        for name in missing:
            print(f"  {name}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
