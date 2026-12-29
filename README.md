<div align="center">

# Arabic Game Localizer

**Full Arabic localization for games that were never built to support Arabic.**

**English** · [العربية](README.ar.md)

</div>

---

## What is this?

Many games ship without Arabic: there is no Arabic font, the text engine cannot join Arabic letters, it cannot write right-to-left, and there is no Arabic entry in the language menu.

**Arabic Game Localizer** is a toolkit that adds complete Arabic support to such a game **from the outside**: menus, settings, subtitles, dialogue, mission text, item names and notifications. It shows them with proper Arabic letters, correct letter joining and right-to-left order.

It does this **without modifying the game's executable** and **without touching the original languages**. English and every other language stay byte-for-byte identical and remain selectable.

> This repository contains the original Arabic Game Localizer tools and a separate settings-only mod. It does not include any game files, game text, fonts from any game, or translated game content. Use the localization tools only with your own legitimately obtained copy of the game.

---

## The approach

| Problem | Solution |
|---|---|
| No Arabic language slot | Arabic is hosted in an existing language slot that Arabic-speaking players do not need. All other languages stay untouched. |
| Engine cannot join Arabic letters | Text is **pre-shaped**: each letter gets its initial, medial, final or isolated form before it reaches the game. |
| Engine writes left-to-right only | Text is converted to **visual right-to-left order**. In-game formatting codes (variables, colors, bold, line breaks) are kept at their correct positions. |
| No Arabic glyphs in the font | Arabic letter shapes are generated from a standard Windows font and **injected into the game's vector fonts**. This includes 210 combined two-letter glyphs to save space. |
| Data files cannot change size | Every compressed block is rebuilt to **exactly its original size**, byte for byte. If a table is full, a careful fallback ladder keeps the text readable. |
| Hundreds of thousands of lines | Translation uses a **local AI model** (runs on your PC, no paid API) with a game-localization style guide. Hand-made glossaries cover menus and settings. Automatic checks reject any translation that breaks in-game codes. |
| Language menu does not switch | A tiny plugin maps an Arabic Windows language setting to the Arabic slot. |
| Sharing with other players | A small installer asks only for the game folder. It verifies the exact game version, backs up first, installs, verifies again, and can uninstall in one click. |

---

## Results so far

Measured on the title the toolkit was developed and tested on:

| Item | Result |
|---|---|
| Text entries in the game | 323,916 |
| Shown in Arabic | **304,533 (≈ 94%)** |
| Other languages changed | **0** (verified identical, byte for byte) |
| Installer package size | ≈ 13 MB |
| In-game test | Menus, settings, dialogue subtitles and missions display in Arabic |

**Not yet covered:**
- About 4,900 lines of background chatter whose translation does not fit the fixed space of their table. These are shown as a blank line, never an empty one, so scripted conversations keep working.
- Some names that stay in English by design, such as brands.
- Text that was never translated in the host language slot.

**Second text pack (story and mission dialogue):** the game keeps most story dialogue in a separate pack with its own 13 language archives. If only the main pack is translated, story subtitles show up blank or as `?` because the host slot there is still in the host language, whose glyphs were replaced. `tools/story/` handles this pack: it reuses the main-pack translations (≈ 40,000 lines) and translates the rest (≈ 233,000 sentence pieces) with the local model, then rebuilds the archive in place at exactly the same size.

The archive's index is encrypted, so no stream can grow; the 2.2 MB of padding between streams cannot be used. When a table's Arabic does not fit, `story_shorten.py` asks the local model for concise subtitle-style rewrites (about 34% shorter), piece by piece so timing codes like `~sl:0:1.9~` are kept, and `story_mp.py` rebuilds with them on all CPU cores (about 3 minutes instead of 18).

Story pack result: of 253,811 text entries, **234,566 (≈ 92%) are shown in Arabic**, 3,082 stay in English, and about 11,800 lines that still do not fit are shown blank (plus about 4,400 that are empty in the original game).

---

## Lessons learned

- The game's file reader requests **exactly** the original compressed size. Even 16 bytes of rounding crashes the game.
- Some text keys repeat across different tables. English-to-Arabic pairing must be done **per table**.
- Arabic in this encoding compresses 20–35% worse than the host language, so the real limit is compressed size, not character count.
- **Shorter is not always safer.** Aggressively shortened variants made subtitles disappear in testing. The release build uses the version confirmed in-game.
- The set of combined glyphs must stay **fixed between releases**. Every font change must be tested in the game before release.

---

## Repository layout

| Path | Purpose |
|---|---|
| `tools/arenc.py` | **Arabic engine:** shaping, right-to-left ordering, formatting codes, line wrapping, combined glyphs |
| `tools/common.py` | Settings (environment variables) and stream helpers |
| `tools/strtab.py`, `tools/resources.py` | Reading the game's text tables |
| `tools/gfxfont.py`, `tools/buildfont.py` | Reading vector fonts, converting TrueType outlines, injecting Arabic glyphs |
| `tools/pack.py` | Re-laying out strings and exact-size compression |
| `tools/build.py` | Building the Arabic text and font data, with the fallback ladder |
| `tools/llm_mt.py`, `llm_shorten*.py` | Translation and concise rewrites with a local AI model (Ollama) |
| `tools/mt.py`, `translate_*.py` | Backup machine translation (Argos / CTranslate2) |
| `tools/final_main.py`, `final_build_head.py` | Full pipeline: per-table pairing, quality checks, build |
| `tools/verify_final.py` | Verification: other languages identical, codes intact, counts |
| `tools/make_patch.py` | Creates the small installer package (changed regions + SHA-256 hashes) |
| `tools/selftest.py` | Read-only self-test of the tools on a real data file |
| `tools/analysis/` | Diagnostics (build comparison, table capacity, missing glyphs, …) |
| `tools/story/` | Second text pack (story dialogue): build, verify, in-place install with backup and restore, resumable local-model translation, unattended pipeline |
| `installer/patcher_v2.ps1` | Installer that patches several files and regions, each checked by SHA-256, with uninstall |
| `locale_plugin/` | Language plugin (C) |
| `installer/` | Player installer / uninstaller (PowerShell + .bat) |

---

## For developers

**Requirements:**
- Windows and Python 3.11+.
- `pip install zopfli arabic-reshaper fonttools`.
- Optional: [Ollama](https://ollama.com) with `aya-expanse:8b`.
- Optional: Argos Translate.

```powershell
$env:AGL_WORKSPACE = "D:\agl-work"                     # working folder
$env:AGL_ORIGINAL  = "D:\agl-work\original\data.rpf"   # untouched copy of your own game file
python tools\selftest.py $env:AGL_ORIGINAL             # check the tools can read it
python tools\llm_mt.py                                 # local AI translation (long)
python tools\final_main.py                             # build
python tools\verify_final.py                           # verify
$env:AGL_PATCHED = "D:\agl-work\build\data.rpf.final"
python tools\make_patch.py "D:\agl-work\release"       # installer package
```

Copy `installer\patcher.ps1` into `release\data\` and the two `.bat` files into `release\`.

## For players

1. Close the game.
2. Run `Install_Arabic.bat` and paste your game folder path.
3. The installer checks the version, makes a backup, installs and verifies.
4. To remove the translation, run `Uninstall_Arabic.bat`.

---

## Goals

- [x] Arabic shaping and right-to-left display in an engine without Arabic support
- [x] Arabic glyphs injected into the game fonts
- [x] Exact-size repacking with zero changes to other languages
- [x] Local AI translation pipeline with quality checks
- [x] One-click installer with backup and uninstall
- [ ] Fit the remaining background lines (better compression or smarter shortening)
- [ ] Human review pass for key story dialogue
- [ ] Generic configuration so the toolkit can target other titles and engines
- [ ] Simple graphical installer

---

## Status and limitations

- Offsets and sizes are set for one specific version of the data file (`common.py`, `build.py`). Other versions need new values.
- Some tool files were rebuilt after the original workspace was lost. Reading, re-layout and exact-size compression are tested (`selftest.py`). The full pipeline needs an original data file to run end to end.
- Any change to the font or the combined-glyph set must be tested in the game before release.

## Separate mod

This repository also hosts the separate **Vivid6** graphics-settings mod page and package: [Vivid6](mods/Vivid6/README.md).

## Legal

- This project is an independent, non-commercial fan localization toolkit. It is not affiliated with, endorsed by or connected to any game developer or publisher.
- No game files, game text, fonts or other copyrighted game material are included or distributed here. All product names belong to their respective owners.
- Use the tools only with a copy of a game you legally own, and follow the game's terms of use.

© 2026 the project author. All rights reserved. See [LICENSE](LICENSE).
