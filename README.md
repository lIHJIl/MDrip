# MDrip 💧 `v1.0.3`

<p align="center">
  <img src="assets/social_preview.png" alt="MDrip Social Preview" width="100%" />
</p>

> **The token-optimizing desktop utility that converts bloated documents (Word, PDF, Excel, PowerPoint) into clean, high-density Markdown for LLMs & AI Coding Agents.**

<p align="center">
  <a href="https://github.com"><img src="https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?logo=windows&logoColor=white" alt="Platform: Windows" /></a>
  <a href="https://python.org"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-teal.svg" alt="License: MIT" /></a>
  <a href="https://github.com/microsoft/markitdown"><img src="https://img.shields.io/badge/Powered%20By-Microsoft%20MarkItDown-5AD6C4" alt="Powered By Microsoft MarkItDown" /></a>
  <img src="https://img.shields.io/badge/Token%20Savings-Up%20to%2085%25-brightgreen" alt="Token Savings: Up to 85%" />
  <img src="https://img.shields.io/badge/Privacy-100%25%20Offline-blue" alt="100% Offline" />
</p>

---

## 💡 Why MDrip? The "LLM Format Tax"

When you upload raw **DOCX**, **PDF**, **PPTX**, or **XLSX** files to models like **Claude 3.5**, **ChatGPT (GPT-4o)**, **Gemini 1.5**, or coding agents like **Cursor**, **Windsurf**, and **GitHub Copilot**, you are paying a heavy **"Format Tax"**:

1. **PDF Vision Overhead (1,500–3,000 tokens/page):**  
   Modern LLMs process uploaded PDFs through multimodal vision pipelines, rendering each page as an image. A 20-page PDF report with just 3,500 words of text can consume **30,000 to 60,000 tokens**! In Markdown, that exact same content is only **~4,500 tokens** — an **85% to 90% reduction**.
2. **XML & Style Bloat (DOCX & PPTX):**  
   Office files contain thousands of lines of hidden XML schemas (`w:p`, `w:rPr`, font mappings, revision GUIDs, style tables). When models ingest these raw containers, up to **35%–50% of the tokens** are wasted on non-semantic noise.
3. **Attention Degradation ("Lost in the Middle"):**  
   Transformer attention heads are diluted by formatting tags, layout instructions, and repetitive headers/footers. Clean Markdown structures data with `# Headings`, `* Lists`, and `| Tables |`, preserving semantic hierarchy without confusing the model.
4. **Coding Agent Blindspots (Cursor / Windsurf / Copilot / Antigravity):**  
   AI coding assistants cannot natively index or `@mention` binary `.docx` or `.pptx` files. Converting PRDs, design documents, and API specs into Markdown makes them instantly indexable across your repository.

---

### 📊 Benchmark: Raw File vs. MDrip Markdown

| Document Type | Raw File Token Usage | MDrip (`.md`) Token Usage | Token Savings | AI Quality Impact |
|---|---|---|---|---|
| **20-Page PDF Report** | **~42,000 tokens** *(Vision OCR)* | **~4,800 tokens** | **88.5% SAVED** | Eliminates visual hallucinations; instant ingestion |
| **15-Page Word Spec (`.docx`)** | **~11,200 tokens** *(Raw/Extracted XML)* | **~6,100 tokens** | **45.5% SAVED** | Sharp attention on business logic & constraints |
| **25-Slide Deck (`.pptx`)** | **~8,500 tokens** *(Layout tags)* | **~2,800 tokens** | **67.0% SAVED** | Pure content outline without coordinate clutter |
| **Data Sheet (`.csv` / `.xlsx`)** | **~6,400 tokens** *(Raw text/binary)* | **~2,900 tokens** *(GFM Table)* | **54.6% SAVED** | Aligns data with 2D tabular attention mechanisms |

> 💰 **Cost & Speed:** Cutting 80%+ of prompt tokens directly slashes API costs, accelerates generation latency, and prevents long documents from overflowing the context window.

---

## ✨ Features

- 🎨 **Material UI & Windows Accent Theme:** Resizable CustomTkinter interface with Light, Dark, and System modes, dynamic Windows DWM accent colors, and synced titlebar styling.
- ✨ **Material Particle Effects & Smooth Motion:** Ambient floating particles, accent-colored drop & celebration bursts, eased progress bar, and a top-bar `✨` motion toggle.
- ⚡ **Instant Fast-Path Engine:**
  - **CSV & TSV:** Formats into clean GitHub Flavored Markdown (GFM) tables in **< 15 ms**.
  - **Source Code & Config:** (`.py`, `.js`, `.ts`, `.html`, `.css`, `.json`, `.yaml`, `.xml`, `.sql`, etc.) wrapped into syntax-highlighted code fences in **< 3 ms**.
  - **Plain Text / Notes:** Read and output instantaneously.
- 🧠 **Pre-Warmed Engine Singleton:** Powered by [Microsoft MarkItDown](https://github.com/microsoft/markitdown). Heavy ONNX models initialize silently in the background, making startup instant (< 0.5s) and eliminating conversion reload delays.
- 🗂️ **Expandable Batch Queue:** Drop multiple files or entire folders for recursive conversion with per-file status, progress bar, error report pill, and custom output folder mirroring.
- 📋 **One-Click Copy & Token Savings:** Copy converted Markdown to the clipboard (`Copy MD`) and view estimated token savings (`⚡ -XX% tokens`) right in the status bar.
- 📂 **One-Click Explorer Access:** Click the success status link to open Windows Explorer with the converted `.md` file or output folder selected automatically.
- 🔋 **Zero Idle Footprint:** Adaptive FPS pauses animations completely when unfocused, minimized, or toggled off (0.0% background CPU).
- 🔒 **100% Offline & Private:** Zero API keys, zero cloud uploads. Your confidential documents never leave your machine.
- 📦 **Standalone Portable Executable:** Runs on Windows 10 and 11 without needing Python or external runtimes.

---

## 📄 Supported Formats

| Category | Extensions | Markdown Output |
|---|---|---|
| **Word Documents** | `.docx`, `.doc` | Structured headings, bold/italic, lists, tables |
| **PDF Documents** | `.pdf` | Structured text hierarchy, clean tables, no OCR noise |
| **Spreadsheets** | `.xlsx`, `.xls` | Markdown data tables |
| **Presentations** | `.pptx`, `.ppt` | Slide-by-slide text hierarchy and speaker notes |
| **Tabular Files** | `.csv`, `.tsv` | High-density GitHub Flavored Markdown tables |
| **Source Code** | `.py`, `.js`, `.ts`, `.html`, `.css`, `.json`, `.yaml`, `.xml`, `.sql`, `.sh`, `.ps1`, etc. | Fenced code blocks with language syntax tags |
| **Plain Text / Logs** | `.txt`, `.log`, `.md` | Clean, standardized Markdown |

---

## 🚀 Quick Start (No Python Required)

1. Head to the **[Releases](../../releases)** page and download **`MDrip.exe`**.
2. Double-click **`MDrip.exe`** to launch (no installation needed).
3. Drag any document onto the drop card (or click to browse).
4. Click **Convert to Markdown**.
5. Click the green link in the status bar to jump directly to your new `.md` file in Windows Explorer!

> [!TIP]
> **Windows Defender SmartScreen Notice:**  
> Because MDrip is a newly released, free open-source executable without a paid commercial certificate, Windows SmartScreen may show an unrecognized app notice on first launch. Simply click **"More info"** ➔ **"Run anyway"**.

---

## 🛠️ Build from Source

### Prerequisites
- Windows 10 or 11
- Python 3.10+

### Setup Commands

```powershell
# 1. Clone the repository
git clone https://github.com/<your-username>/MDrip.git
cd MDrip

# 2. Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Generate the UI assets (pre-built assets already included)
python assets/generate_assets.py

# 5. Run MDrip in development mode
python app.py

# 6. Run automated tests
python -m unittest discover -s tests -v

# 7. Build the standalone executable
pyinstaller --clean --noconfirm MDrip.spec
```

The compiled standalone binary will be output to `dist/MDrip.exe`.

---

## 🤝 Contributing

**Contributions are warmly welcome!** Whether you want to optimize token reduction, add new file parsers, improve conversion fidelity, or refine the UI, we'd love your help.

### Planned Roadmap & Good First Issues

- [x] **Multi-File Batch Queue:** Drop an entire folder or multiple documents to convert in a batch.
- [x] **One-Click "Copy to Clipboard":** Copy Markdown directly to clipboard without opening the file.
- [x] **Dark Mode & Material UI Theme:** Resizable CustomTkinter Material UI with Light/Dark/System modes and dynamic Windows accent colors.
- [x] **Custom Output Directory:** Configure a custom destination folder instead of saving next to the source.
- [x] **Token Savings Counter:** In-app badge showing estimated tokens saved for each converted file.
- [ ] **CLI & Windows Context Menu:** Headless `MDrip.exe <file>` support and an optional Explorer right-click `"Convert to Markdown"` action.
- [x] **Batch Error Report:** Clickable summary listing which files failed and why when a batch has partial errors.
- [ ] **LLM Token-Optimization Post-Processing:** Optional cleanup to strip redundant blank lines, collapse repeated PDF headers/footers, or split large outputs into token-capped chunks.
- [ ] **In-App Markdown Preview (`Ctrl+P`):** Lightweight toggleable preview pane to inspect tables and headings before copying.
- [ ] **Clipboard Paste (`Ctrl+V`) & URL Support:** Paste copied HTML/rich text or drop `.url` links to convert web snippets directly to Markdown.
- [ ] **Watch Folder Mode:** Optional background watch on an inbox folder to auto-convert newly added documents.

### How to Contribute

1. **Fork** the repository on GitHub.
2. **Create a branch** for your feature or fix:
   ```bash
   git checkout -b feature/awesome-feature
   ```
3. **Commit** your changes:
   ```bash
   git commit -m "feat: Add one-click copy to clipboard"
   ```
4. **Push** to your fork:
   ```bash
   git push origin feature/awesome-feature
   ```
5. **Open a Pull Request** with a description of what you improved.

If you encounter any bugs or have ideas, please [open an issue](../../issues)!

---

## 📁 Repository Structure

```
MDrip/
├── app.py                  # Main GUI (CustomTkinter Material UI + Particles + Batch Queue + Fast-Path)
├── assets/
│   ├── generate_assets.py  # Pillow code-driven vector/pixel asset generator
│   ├── background.png      # Frosted glass background canvas with drop card
│   ├── icon_idle.png       # Pixel-art sequence: Document -> Arrow -> MD badge
│   ├── file_card.png       # Frosted glass card for selected file state
│   ├── icon_doc.png        # Document pixel sprite
│   ├── icon_check.png      # Success checkmark sprite
│   ├── icon_warn.png       # Alert sprite
│   ├── btn_*.png           # Pill buttons (disabled, enabled, hover, pressed, done)
│   ├── social_preview.png  # 1280x640 OpenGraph repository banner
│   └── app_icon.ico        # Multi-size Windows application icon
├── MDrip.spec              # PyInstaller build configuration
├── requirements.txt        # Project dependencies (markitdown[all], etc.)
├── test_files/             # Sample test files (.docx, .pdf, .xlsx, .pptx, .csv, .txt)
├── tests/                  # Automated unit & MarkItDown integration tests
├── rebuild.bat             # One-click test + clean PyInstaller rebuild script
├── LICENSE                 # MIT License
├── context.md              # AI agent project context & architecture overview
└── README.md               # Documentation & Token Research
```

---

## 📄 License

This project is licensed under the [MIT License](LICENSE) — free for personal and commercial use.

---

## 💖 Acknowledgments

- [Microsoft MarkItDown](https://github.com/microsoft/markitdown) — Core document conversion engine.
- [tkinterdnd2](https://github.com/pmgagne/tkinterdnd2) — Native drag-and-drop bindings.
- [Pillow (PIL)](https://python-pillow.org/) — Anti-aliased graphics and sprite generation.
- [PyInstaller](https://pyinstaller.org/) — Standalone executable compilation.
