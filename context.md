# MDrip — AI Agent Project Context

> **Purpose:** Windows desktop utility that converts documents (Word, PDF, Excel, PowerPoint, CSV/TSV, source code, plain text) into clean Markdown offline to reduce LLM token overhead.

## Tech Stack & Dependencies
- **Version:** `1.0.2`
- **Language / Runtime:** Python 3.14.11 (supports Python 3.10+, Windows 10/11 target)
- **GUI:** `customtkinter` (`CTk` + Material UI cards + Light/Dark/System themes) + `tkinterdnd2` (`TkinterDnD.DnDWrapper` drag-and-drop) + Windows DWM (`ctypes.windll.dwmapi`) & Registry (`winreg`) for dynamic Windows accent color and titlebar theme sync
- **Conversion Engine:** `markitdown[all]` (Microsoft MarkItDown with PDF/Office converters) + `magika` + `onnxruntime`, bypassed by a custom fast-path for text, code, and CSV/TSV
- **Packaging:** PyInstaller 6.22.3 (`MDrip.spec`) → single-file windowed executable (`dist/MDrip.exe`, `console=False`, UPX enabled)
- **Dependencies (`requirements.txt`):** `markitdown[all]`, `magika`, `onnxruntime`, `Pillow`, `tkinterdnd2`, `customtkinter` (currently unpinned)

---

## Repository Structure & What Does What

```text
MDrip/
├── app.py                     # Entire desktop application (UI, D&D, adaptive loop, fast-path, MarkItDown)
├── MDrip.spec                 # PyInstaller single-file build spec (bundles assets/ + markitdown/magika/tkinterdnd2/onnxruntime)
├── requirements.txt           # Python dependencies
├── README.md                  # User docs, token-savings benchmarks, build instructions, roadmap
├── LICENSE                    # MIT License
├── assets/
│   ├── generate_assets.py     # Pillow script that procedurally generates all UI PNGs and app_icon.ico
│   ├── background.png         # 650x332 frosted mint-aqua glass background with drop-zone card
│   ├── file_card.png          # Frosted glass card shown when a file is selected
│   ├── icon_idle.png          # Pixel-art Document -> Arrow -> MD badge
│   ├── icon_doc.png           # Pixel-art document icon for selected file card
│   ├── icon_check.png         # Status bar success icon
│   ├── icon_warn.png          # Status bar error icon
│   ├── btn_disabled.png       # Pill button: disabled state
│   ├── btn_enabled.png        # Pill button: enabled state
│   ├── btn_hover.png          # Pill button: hover state
│   ├── btn_pressed.png        # Pill button: pressed state
│   ├── btn_converting.png     # Pill button: converting state
│   ├── btn_done.png           # Pill button: done ("Convert another file") state
│   ├── app_icon.ico           # Multi-resolution Windows icon (16..256px)
│   └── social_preview.png     # 1280x640 GitHub/README banner
├── test_files/                # Sample files for manual & automated testing (data.xlsx, notes.pdf, report.docx, sample.csv, sample.txt, slides.pptx)
├── tests/
│   └── test_mdrip.py          # Unit & MarkItDown integration tests (`python -m unittest discover -s tests -v`)
├── rebuild.bat                # One-click test + clean PyInstaller rebuild script
├── build/                     # PyInstaller intermediate build artifacts (includes MDrip/ and older MarkItDownApp/, Mdify/, MDfy/ dirs)
├── dist/
│   └── MDrip.exe              # Compiled standalone Windows executable (~116.9 MB)
└── venv/                      # Local Python virtual environment
```

---

## Architecture (`app.py`)

The entire application lives in `app.py` with one main window class: `AppWindow(ctk.CTk, TkinterDnD.DnDWrapper)`.

### 1. Configuration, Theme & Helpers (`app.py`)
- **`MAT` & Windows Accent (`get_windows_accent_color`):** Material UI Light/Dark surface tokens paired with the user's Windows accent color read from `HKCU\Software\Microsoft\Windows\DWM` (with `#0D9488` fallback).
- **`load_config()` / `save_config()`:** Persists `output_dir` and `theme_mode` (`"System" | "Light" | "Dark"`) in `%APPDATA%\MDrip\config.json`.
- **`set_titlebar_dark(root, is_dark)`:** Syncs Windows 10/11 titlebar immersive dark mode with the active theme.
- **`collect_input_files(paths)`:** Expands dropped/selected files and folders recursively, skipping hidden dirs, `venv`/`.git`/`__pycache__`/`node_modules`, and generated `*_converted*.md` files, returning deduplicated `(file_path, base_input_dir)` pairs.
- **`estimate_token_savings(source_path, md_text)`:** Zero-dependency offline token estimator (`chars / 4` for Markdown vs. format-aware raw baseline).
- **`asset_path(name)`:** Resolves `assets/<name>` cleanly in both source mode and PyInstaller `_MEIPASS` bundles.
- **`set_titlebar_color(root)`:** Uses `dwmapi.DwmSetWindowAttribute` to force light mode and apply soft-mint caption/border colors on Windows 11.
- **`unique_md_path(source_path, output_root=None, base_input_dir=None)`:** Writes `<name>.md` (or `<name>_converted.md`, etc. on collision) either next to `source_path` or inside `output_root` (mirroring relative folder structure when `base_input_dir` is set).

### 2. Conversion Pipeline (`app.py` lines 222–293, 801–858)
Conversion runs on a background daemon thread (`_convert_task`) and dispatches UI updates back to the main thread via `self.after(0, ...)`:
1. **Fast-Path (`try_fast_convert`):**
   - `.csv`, `.tsv` → `csv_to_markdown_table()` (formats GFM pipe tables, escapes `|` and newlines).
   - Code/config extensions (`FAST_CODE_EXTS`: `.py`, `.js`, `.jsx`, `.ts`, `.tsx`, `.html`, `.css`, `.json`, `.xml`, `.yaml`, `.sql`, `.sh`, `.bat`, `.ps1`, `.c`, `.cpp`, `.cs`, `.java`, `.go`, `.rs`, `.ini`, `.toml`, `.env`, etc.) → wrapped in fenced code blocks with language tag.
   - Plain text (`FAST_TEXT_EXTS`: `.txt`, `.log`, `.md`) → read directly with UTF-8/UTF-8-SIG/Latin-1 fallback.
2. **MarkItDown Fallback (`_engine.convert`):**
   - All other formats (`.docx`, `.doc`, `.pdf`, `.xlsx`, `.xls`, `.pptx`, `.ppt`, etc.) route to the `MarkItDown` singleton.
   - **Pre-warming & Singleton:** `AppWindow.__init__` spawns `_prewarm_engine` in a daemon thread to import and instantiate `MarkItDown()` in the background so window startup stays fast.

### 3. Resizable Material UI & Scrollable Batch Queue (`app.py`)
- **Responsive Layout (`700×460`, `minsize 600×400`):** Top bar (title + `v1.0.2` pill + `✨` motion toggle + `🌗 Auto` / `☀ Light` / `🌙 Dark` theme toggle), Material drop-zone card with `ParticleEngine` (`tk.Canvas` ambient drift + drop/celebration bursts), expandable `CTkScrollableFrame` batch queue (per-file extension badge, size, live status, individual `✕` remove button), action row (`Convert to Markdown`, `Copy MD` on single-file success, smoothly eased `CTkProgressBar`), and bottom status bar (`Status` link, `⚠ N failed`, `⚡ -XX% tokens`, `📁 Output Folder`).
- **Adaptive FPS (`_anim_tick`):** ~40 FPS (`25 ms`) during bursts, progress easing, and drag-over border pulse; ~25 FPS (`40 ms`) for idle ambient drift; paused completely when unfocused, minimized, or `motion_enabled` is `False` (persisted in `config.json`).
- **Concurrency & Encoding Safety:** `_on_drop` and `_on_drag_enter` ignore drops while `is_converting` is `True`; `_async_fetch_sizes` uses `_selection_id` to prevent stale size updates; `_read_text_with_fallback` and `csv_to_markdown_table` try strict UTF-8 variants before `latin-1` fallback; batch progress updates are throttled (`75 ms`).

---

## Asset Pipeline (`assets/generate_assets.py`)
- Procedurally renders all PNG sprites and `app_icon.ico` using Pillow (no external image editor required).
- Note: Docstrings/logs in `generate_assets.py` still mention the earlier name `MDfy`.
- Re-run with `python assets/generate_assets.py` whenever changing UI dimensions, colors, or button text.

---

## Build & Development Commands

```powershell
# Setup virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Regenerate UI assets (optional; pre-built assets are committed)
python assets/generate_assets.py

# Run from source
python app.py

# Build standalone executable -> dist/MDrip.exe
pyinstaller --noconfirm MDrip.spec
```

### Build Notes
- `MDrip.spec` uses `collect_all(...)` for `markitdown`, `magika`, `tkinterdnd2`, and `onnxruntime`, excludes unused stdlib test/doc modules (`unittest`, `pydoc`, `test`, `tkinter.test`), and bundles `assets/` as data files.
- `dist/MDrip.exe` is built with `console=False`, `upx=True`, and `codesign_identity=None`.
- Automated test suite: `.\venv\Scripts\python.exe -m unittest discover -s tests -v` (covers helpers and `test_files/`).

---

## Planned & Remaining Features
1. **Dark Mode Glass Theme:** Deep navy & neon cyan theme (currently hardcoded to light mint-aqua + `DWMWA_USE_IMMERSIVE_DARK_MODE = 0`; deferred).
2. **Codebase/Build Hygiene:** Add automated tests for `test_files/`, pin `requirements.txt` versions, and clean up stale `MDfy`/`Mdify`/`MarkItDownApp` references/build folders.
