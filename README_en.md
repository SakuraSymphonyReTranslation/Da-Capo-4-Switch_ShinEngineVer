<div align="center">

# D.C.4 \~Da Capo 4\~ Shin Engine Tool (Switch)

[🇮🇩 Bahasa Indonesia](README.md) · [🇬🇧 English](README_en.md)

![Release](https://img.shields.io/github/v/release/SakuraSymphonyReTranslation/Da-Capo-4-Switch_ShinEngineVer?label=release&color=e05d44)
![Engine](https://img.shields.io/badge/engine-Shin%20Engine%20(Switch)-7c5cdb)
![Game](https://img.shields.io/badge/game-Da%20Capo%204%20(D.C.4)-f08ab8)
![TID](https://img.shields.io/badge/TID-0100D8500EE14000-708090)
![Python](https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Switch%20%7C%20Emulator-555555)
![Docs](https://img.shields.io/badge/docs-ID%20%7C%20EN-4c1)
![License](https://img.shields.io/badge/license-non--commercial-fe7d37)

**A GUI + CLI translation and patch-building toolkit tailored for *Da Capo 4 (D.C.4)* on Nintendo Switch (Shin Engine).**

</div>

---

## Why This Tool?

Unlike *Da Capo 4 Fortunate Departures (D.C.4 FD)* or *Da Capo III Plus Story* (which use **NeXAS Engine**), ***D.C.4* on Nintendo Switch runs on Shin Engine** (Entergram/Circus). Its asset layout works very differently:

| Game Component | Original Location | Format |
| :--- | :--- | :--- |
| **Dialogue, Choices, SaveInfo** | `main.snr` (bytecode) | Exported/injected via `main.csv` |
| **Scenario Mode Titles** | `main.snr` (**Header Section 72**) | 468 Shift-JIS entries *(ignored by stock `shin-tl`!)* |
| **Music / BGM Mode Titles** | `bgmmode.txa` (`title0/1_normal & playing.png`) | **Pre-rendered PNG sprites** `640×2048` (64px per row) |
| **UI Menus & Buttons** | `eventmode.txa`, `bgmmode.txa`, `title.txa`, etc. | `.txa` texture archives |
| **`達成率:` / `Progres:` & System Prompts** | `exefs/main` (`NSO0` ↔ `ELF`) | Hardcoded UTF-8 strings with strict byte limits |

This toolkit unifies all of them in a single bilingual (**Indonesian / English**) PyQt6 GUI and builds a ready-to-install Nintendo Switch mod (`romfs/patch.rom` + `exefs/main`).

---

## Key Features

- **Scenario Mode Title Editor (`main.snr` Section 72):** Edit all 468 Scenario Mode titles via table or CSV. Rebuilds `main.snr` using a patched `shin-tl --header-file` option so all bytecode jump offsets are recalculated safely even when translated titles are longer than the Japanese originals.
- **BGM Title Editor & Sprite Auto-Generator (`bgmmode.txa`):** Edit track titles (`???` + `001`–`042`), preview **Normal (blue `#006B8D`)** & **Playing (orange `#FFA408`)** capsules live, and auto-generate `title0_normal.png`, `title0_playing.png`, `title1_normal.png`, `title1_playing.png` + repack `bgmmode.txa`.
- **Story Script Manager (`main.csv` ↔ `main.snr`):** Export `main.snr` to `main.csv` (automatically includes **UTF-8 BOM** so Microsoft Excel opens Japanese/Indonesian text cleanly without mojibake) and rebuild `main.snr` together with Section 72 & Section 48.
- **UI Texture Manager (`.txa`):** Extract, preview PNGs with transparency checkerboard, and repack `.txa` archives (`eventmode.txa`, `title.txa`, `config.txa`, etc.) using `ShinDataUtil.exe`.
- **ExeFS Patcher (`main` NSO ↔ ELF):** Scan & edit hardcoded UTF-8 strings (`達成率:`, save/load prompts, etc.) with real-time byte-budget validation and built-in `NSO0` packing.
- **1-Click Patch Builder:** Outputs `output_mod/romfs/patch.rom` (`ROM2` / `dc4`) and `output_mod/exefs/main`.
- **`patch.rom` Manager (Extract / Merge / Repack):** Unpack an existing `patch.rom` (e.g. containing custom `movie/` or `.txa`), insert or overwrite files while keeping folder structure intact, clean junk files, and repack cleanly as `ROM2` (`dc4`). *(See [Managing an Existing `patch.rom`](#managing-an-existing-patchrom-extract-mergeoverwrite--clean-repack)).*
- **Portable Paths (Works on Any PC):** Automatically detects relative folders (`dc4-shin-tool/`, `tools/`, parent `romfs/`, and `%APPDATA%\<emu>\dump\0100D8500EE14000\romfs`), plus an **Auto-Detect Paths** button in **Paths Setup**.

---

## Requirements & Setup

1. **Install Python 3.10+** and `PyQt6`:
   ```bash
   pip install -r requirements.txt
   ```
2. **Prepare External CLI Binaries** (place them inside `tools/` or point to them in the **Paths Setup** tab):
   - **`shin-tl.exe`** built from [DCNick3/shin-translation-tools](https://github.com/DCNick3/shin-translation-tools) with [patches/shin-tl-header-file.patch](patches/shin-tl-header-file.patch) applied *(required for `--header-file` Scenario Title rebuilding)*:
     ```bash
     git clone https://github.com/DCNick3/shin-translation-tools.git
     cd shin-translation-tools
     git apply ../patches/shin-tl-header-file.patch
     cargo build --release -p shin-tl
     ```
   - **`ShinDataUtil.exe`** (.NET 8) from [DCNick3/ShinDataUtil](https://github.com/DCNick3/ShinDataUtil) for `.txa` extraction/repacking.
   - **`nx2elf.exe`** (optional, needed only the first time you convert `exefs/main` NSO → `main.elf`).
3. **Prepare your dumped D.C.4 Switch files (`TID: 0100D8500EE14000`):**
   - `romfs/data.rom` (or already-extracted `data_extracted/`).
   - `exefs/main` (if you want to translate `達成率:` / system dialogs).

---

## Complete Workflow (From Raw Dump to Switch Patch)

### Step 1 — Launch & Configure Paths
- Double-click `run_gui.bat` or run `python main.py`.
- Open **Paths Setup** → click **Auto-Detect Paths** (or browse manually to `data_extracted/`, `shin-tl.exe`, `ShinDataUtil.exe`, `exefs/`) → **Save Configuration**.
- If you only have `data.rom`, click **Extract data.rom...** to unpack it into `data_extracted/`.

### Step 2 — Translate Main Story Script
- Open **Story Script (SNR/CSV)** → click **Export main.snr -> CSV (shin-tl)** to create `main.csv`.
- Fill in the `translated` column in `main.csv` without altering `index` or `s`.

### Step 3 — Translate Scenario Mode Titles
- Open **Scenario Mode Titles** → click **Load from main.snr**.
- Translate any of the 468 entries in the **Translation** column and click **Save CSV Changes** (`work/scenario_titles.csv`).

### Step 4 — Translate Music / BGM Titles
- Open **Music / BGM Titles** → click **Load from main.snr**.
- Translate `???` and tracks `001`–`042`, tune font/size/outline while checking the live **Normal / Playing** preview, and click **Generate PNGs & Repack bgmmode.txa**.

### Step 5 — Translate Other UI Textures (`.txa`)
- Open **UI Textures (.txa)** → pick an archive (e.g., `eventmode.txa`, `title.txa`, `config.txa`, `saveload.txa`).
- Click **Extract .txa to Folder** → **Open Folder** → edit the PNG sprites while preserving original image dimensions → click **Repack Folder -> .txa**.

### Step 6 — Patch ExeFS Strings (`Progres:` & System Prompts)
- Open **ExeFS (main ELF/NSO)** → click **Extract main NSO -> ELF** (if `main.elf` is not present yet) → **Scan ELF UI Strings**.
- Edit strings like `達成率:` while keeping **Bytes (Used / Max)** green (within the original UTF-8 byte limit).

### Step 7 — Build `patch.rom` & `exefs/main`
- Open **Patch Builder (ROM & Mod)**:
  - Check **Include main.snr**, **Apply main.csv**, **Apply Scenario Titles (Section 72)**, and **Apply BGM Metadata (Section 48)**.
  - Check the `.txa` archives you modified (e.g., `eventmode`, `bgmmode`, `title`).
  - Check **Also build exefs/main** if you patched ExeFS strings.
- Click **Build patch.rom + Mod Output**.
- Ready-to-use output is generated in `output_mod/`:
  ```text
  output_mod/
  ├── exefs/
  │   └── main
  └── romfs/
      └── patch.rom
  ```

---

## Managing an Existing `patch.rom`: Extract, Merge/Overwrite & Clean Repack

If you already have a finished `patch.rom` (for example containing translated `movie/` cutscenes + UI `.txa`) and want to **extract**, **insert/overwrite** specific files (`main.snr`, `bgmmode.txa`, etc.), and **repack** without breaking its layout:

1. Open **patch.rom Manager (Extract/Merge)**.
2. Click **`...`** next to **`Source .rom:`** and select the `.rom` file you want to unpack *(this field starts empty so you explicitly choose a valid `.rom` file; you can also click **Check ROM Info** first to inspect its ROM version and file count)*.
3. Click **Extract patch.rom -> Workspace**. All files and subfolders are unpacked cleanly into `work/patch_workspace/` and listed in the table.
4. To insert or overwrite files:
   - Click **Merge Built Files (work/)** to overwrite matching `main.snr` / `*.txa` built by this tool while keeping all other files (like `movie/`) untouched.
   - Or click **Insert / Overwrite File...** to pick any external file (e.g. `movie/...`, `picture/...`, `eventmode.txa`). The tool auto-matches the relative path inside `patch_workspace/` (or lets you specify one).
5. Use **Remove Selected** or **Clean Junk Files** if needed, then click **Repack Workspace -> patch.rom**.

### Rules to Keep `patch.rom` Structure Clean & Valid
- **No extra nested root folder:** `main.snr`, `*.txa`, and `movie/` must sit directly at the root of `patch_workspace/` (`patch_workspace/main.snr`), NOT nested inside `patch_workspace/patch_extracted/main.snr`.
- **Always use `dc4` (`ROM2`):** D.C.4 Switch uses `ROM2` (`--rom-version dc4`, producing `Rom2V1_1`; or `rom2-v1-0` for `Rom2V1_0`). Do not use `rom1-v2-1` (PS Vita). Both the Patch Manager and Patch Builder use `dc4` automatically.
- **Exact names & paths matching `data.rom`:** Because `patch.rom` overlays `data.rom`, filenames and subfolders must match the original casing and relative path.
- **Keep workspace free of temp/unpacked folders:** Never leave `*_txa_out/`, `.csv`, `.bak`, or `Thumbs.db` inside `patch_workspace/` before repacking.
- **Overlay only modified files:** You do not need to pack the entire 3.6 GB `data.rom` into `patch.rom`.

---

## Installing the Patch on Nintendo Switch & Emulators

### A. Nintendo Switch (Atmosphère CFW)
1. Copy `output_mod/` contents to your Switch SD card under **Title ID `0100D8500EE14000`**:
   ```text
   sdmc:/atmosphere/contents/0100D8500EE14000/
   ├── exefs/
   │   └── main
   └── romfs/
       └── patch.rom
   ```
2. Launch *D.C.4* normally from the Switch Home Menu.

### B. Switch Emulators (Eden / Ryujinx / Yuzu / Suyu)
- **Eden / Yuzu / Suyu:** Right-click **D.C.4** → **Open Mod Data Location**, create a mod folder (e.g., `DC4_Patch`), copy `exefs/` and `romfs/` inside it, and make sure the mod is enabled in game **Properties**.
- **Ryujinx:** Right-click **D.C.4** → **Open Mods Directory**, create a folder (e.g., `DC4_Patch`), and copy `exefs/` and `romfs/` inside it.

---

## CLI Usage (Optional)

```bash
python main.py export-scenario
python main.py export-bgm
python main.py gen-bgm-png --csv work/bgm_titles.csv --out-dir ../data_extracted/bgmmode_txa_out
python main.py build-snr --story-csv ../data_extracted/main.csv --scenario-csv work/scenario_titles.csv --bgm-csv work/bgm_titles.csv --out work/main.snr
python main.py pack-patch --txa eventmode bgmmode title

# Extract, insert/overwrite a file, inspect info, and repack an existing patch.rom
python main.py extract-rom --rom path/to/patch.rom --out-dir work/patch_workspace
python main.py inject-rom --workspace work/patch_workspace --file work/main.snr
python main.py pack-dir --workspace work/patch_workspace --out output_mod/romfs/patch.rom
python main.py rom-info --rom output_mod/romfs/patch.rom
```

---

## Credits & License
- Powered by [shin-translation-tools](https://github.com/DCNick3/shin-translation-tools) & [ShinDataUtil](https://github.com/DCNick3/ShinDataUtil) by **DCNick3** for Shin Engine format support.
- Intended strictly for **non-commercial fan translation** projects.
