[English](README.md) | [中文](README.zh-CN.md)

# OpenRush

A personal project that recreates the splash screen, main menu, level selection and the first level (Gray Ravens) of Kingdom Rush Origins with Godot 4. The goal is to make it playable first, then bring it closer to the original step by step.

Current status: asset preparation and the development guide are done. The game itself has not been written yet; it is implemented step by step (M1–M9) following the [development guide](docs/development-guide.md) (in Chinese).

## Notice

This is an unofficial, non-commercial fan project made for learning purposes. It is not affiliated with, endorsed by or sponsored by Ironhide Game Studio, the developer of Kingdom Rush Origins. The project does not distribute any of the game's assets.

## Requirements

- [Godot 4.8](https://godotengine.org/download)
- Python 3
- [7-Zip](https://www.7-zip.org/)
- **A copy of Kingdom Rush Origins (Steam desktop version)**. The project's images, audio and fonts all come from this game, and the repository does not include them.

## Getting started

### 1. Get the assets

1. Find the Steam installation folder: Steam → Library → right-click the game → Manage → Browse local files.
2. Open `Kingdom Rush Origins.exe` in that folder with 7-Zip (right-click → 7-Zip → Open archive).
3. Extract the `all-desktop` and `kr3-desktop` folders from the archive into the project's `_assets/` folder, so that the layout looks like this:

   ```text
   OpenRush/
   └─ _assets/
      ├─ all-desktop/
      └─ kr3-desktop/
   ```

4. Run this from the project root:

   ```bash
   py -3 tools/setup_assets.py
   ```

   On systems where the `py` launcher is not available, use `python3 tools/setup_assets.py` instead.

   The script copies the 30 atlas pages, 58 audio files and 5 fonts that the project needs into `assets/`. If anything is missing, it lists the exact files.

The committed data was generated from game version 6.4.46. Other versions may lay out the atlases differently; the script prints a warning if an atlas page has a different size than the data records.

### 2. Open the project

1. Open `project.godot` with Godot 4.8 and wait for the assets to be imported.
2. In Project Settings → Display → Window, set the size to 1920×1080 and the stretch aspect to `keep` (the project file currently says `expand` and needs to be changed).
3. Then start with M1 in the [development guide](docs/development-guide.md). There is no runnable main scene in the project yet.

## What is in the repository

| Folder | Contents | Contains original game assets? |
|---|---|---|
| `data/` | Atlas frame coordinates, animation groups, strings, level and tower data | No (data generated from the original files) |
| `docs/` | Development guide, asset survey, save format notes | The mock-ups under `docs/images/` are composed from original game art |
| `tools/` | Asset and data processing scripts | No |
| `assets/` | Images, audio and fonts read by Godot | Yes. Not committed; copied from `_assets/` by the script |
| `_assets/` | Raw files unpacked from the game | Yes. Not committed |

The frame coordinates, animation groups and strings under `data/` are already committed, so running the project does not require regenerating them. To change that data, install the extra tools described in [tools/README.md](tools/README.md) (in Chinese).

## License

The code and tool scripts in this project are licensed under the MIT License, see [LICENSE](LICENSE). That license covers only the code written for this project; it does not cover the game assets or the data extracted from the game.

Kingdom Rush Origins, including its art, music and text, is copyrighted by Ironhide Game Studio. This project does not distribute or include those assets; you need to buy the game yourself to use it. The data and images under `data/` and `docs/` that were extracted or generated from the game likewise belong to the original copyright holder and are not covered by the MIT License.
