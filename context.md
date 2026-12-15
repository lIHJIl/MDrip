# MDrip — AI Agent Project Context

> **Purpose:** Windows desktop utility that converts documents (Word, PDF, Excel, PowerPoint, CSV/TSV, source code, plain text) into clean Markdown offline to reduce LLM token overhead.

## Tech Stack & Dependencies
- **Version:** `1.0.1`
- **Language / Runtime:** Python 3.14.11 (supports Python 3.10+, Windows 10/11 target)
- **GUI:** `tkinter` + `tkinterdnd2` (native drag-and-drop) + `Pillow` (pre-rendered UI sprites) + Windows DWM (`ctypes.windll.dwmapi`) for custom titlebar colors
- **Conversion Engine:** `markitdown[all]` (Microsoft MarkItDown with PDF/Office converters) + `magika` + `onnxruntime`, bypassed by a custom fast-path for text, code, and CSV/TSV
- **Packaging:** PyInstaller 6.22.3 (`MDrip.spec`) → single-file windowed executable (`dist/MDrip.exe`, `console=False`, UPX enabled, ~116.9 MB)
- **Dependencies (`requirements.txt`):** `markitdown[all]`, `magika`, `onnxruntime`, `Pillow`, `tkinterdnd2` (currently unpinned)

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
├── build/                     # PyInstaller intermediate build artifacts (includes MDrip/ and older MarkItDownApp/, Mdify/, MDfy/ dirs)
├── dist/
│   └── MDrip.exe              # Compiled standalone Windows executable (~116.9 MB)
└── venv/                      # Local Python virtual environment
```

---

## Architecture (`app.py`)

The entire application lives in `app.py` with one main window class: `AppWindow(TkinterDnD.Tk)`.

### 1. Configuration & Helpers (`app.py`)
- **`CONFIG` (`DZ`, `BTN`, `CPY`, `CLR`, `FNT`, `TIM`):** Fixed 650×360 window (`resizable(False, False)`), 28px bottom status bar, drop-zone coordinates `(95, 36, 555, 204)`, main button `(225, 224, 200×42)`, Copy MD pill `(438, 227, 94×36)`, mint-aqua color palette, Segoe UI fonts, and adaptive FPS timings.
- **`load_config()` / `save_config()`:** Persists user preferences (such as `output_dir`) in `%APPDATA%\MDrip\config.json`.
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

### 3. Canvas UI & Adaptive Animation Loop (`app.py`)
- **Canvas-based UI:** Drop-zone graphics, marching-ants rounded border (`border_id`), idle sprites, selected-file card (`file_card.png` + extension/BATCH badge + middle-truncated name or file count + async total size + `✕` clear button), pill button states (`disabled`, `enabled`, `hover`, `pressed`, `converting`, `done`), and the `Copy MD` pill (`copy_btn_bg`/`copy_btn_text`, shown only after single-file success).
- **Status Bar:** `tk.Frame` at the bottom with status icon/dot, clickable status link on success (`explorer /select,"<path>"` for files or `os.startfile` for folders), an offline Token Savings badge (`⚡ -XX% tokens`), a clickable `⚠ N failed` error summary pill (`_show_batch_errors`) on partial batch failures, and a clickable Output Folder pill (`📁 Source` or custom folder name; right-click to reset).
- **Concurrency & Encoding Safety:** `_on_drop` and `_on_drag_enter` ignore drops while `is_converting` is `True`; `_async_fetch_file_size` uses `_selection_id` to prevent stale size updates; `_read_text_with_fallback` and `csv_to_markdown_table` try strict UTF-8 variants before `latin-1` fallback; batch progress updates are throttled (`75 ms`).
- **Adaptive FPS (`_on_tick`):**
  - Active/converting/shaking: `35 ms` (~28 FPS)
  - Focused & idle: `70 ms` (~14 FPS)
  - Unfocused: `250 ms` (~4 FPS)
  - Minimized (`<Unmap>` / `<Map>`): animation loop pauses completely (`_anim_running = False`).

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
