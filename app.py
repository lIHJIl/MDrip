"""
MDrip — Convert any file to Markdown.

Backend: Microsoft MarkItDown + Instant Fast-Path Engine.
UI: Material UI-inspired CustomTkinter interface with dynamic Windows accent color,
    Light/Dark/System theme switching, and an expandable scrollable batch queue.
"""

import os
import re
import sys
import csv
import json
import math
import time
import random
import winreg
import threading
import subprocess
import ctypes
from ctypes import wintypes

import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from tkinterdnd2 import TkinterDnD, DND_FILES

# ── DPI Awareness ────────────────────────────────────────────────────────────
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

APP_NAME = "MDrip"
APP_VERSION = "1.0.3"

# ── Material Surface Tokens (Light, Dark) ────────────────────────────────────
MAT = {
    "bg_window": ("#F4F6F9", "#111418"),
    "bg_card": ("#FFFFFF", "#1B2028"),
    "bg_elevated": ("#EEF2F6", "#232A34"),
    "bg_hover": ("#E5EBF1", "#2C3542"),
    "border": ("#D6DEE8", "#2E3744"),
    "text_primary": ("#111827", "#F3F4F6"),
    "text_secondary": ("#5B6778", "#9CA3AF"),
    "status_bg": ("#EAEFF5", "#161B22"),
    "success": ("#15803D", "#4ADE80"),
    "success_bg": ("#DCFCE7", "#143322"),
    "error": ("#DC2626", "#F87171"),
    "error_bg": ("#FEE2E2", "#3B181A"),
}

# ── Fast-Path File Extensions ────────────────────────────────────────────────
FAST_TEXT_EXTS = {".txt", ".log", ".md"}

FAST_CODE_EXTS = {
    ".py": "python", ".js": "javascript", ".jsx": "jsx", ".ts": "typescript", ".tsx": "tsx",
    ".html": "html", ".htm": "html", ".css": "css", ".json": "json", ".xml": "xml",
    ".yaml": "yaml", ".yml": "yaml", ".sql": "sql", ".sh": "bash", ".bash": "bash",
    ".bat": "bat", ".cmd": "bat", ".ps1": "powershell",
    ".c": "c", ".cpp": "cpp", ".h": "c", ".hpp": "cpp", ".cs": "csharp",
    ".java": "java", ".go": "go", ".rs": "rust",
    ".ini": "ini", ".cfg": "ini", ".conf": "ini", ".toml": "toml", ".env": "env"
}

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", ".idea", ".vscode"}
CONVERTED_MD_RE = re.compile(r"_converted\d*\.md$", re.IGNORECASE)
MAX_VISIBLE_QUEUE_ROWS = 100


def asset_path(name: str) -> str:
    """Returns absolute path to an asset, compatible with PyInstaller bundles."""
    if getattr(sys, "_MEIPASS", None):
        base = os.path.join(sys._MEIPASS, "assets")
    else:
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
    return os.path.join(base, name)


def get_windows_accent_color(default: str = "#0D9488") -> str:
    """Reads the Windows user accent color from the registry (ABGR -> #RRGGBB)."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\DWM") as key:
            for value_name in ("AccentColor", "ColorizationColor"):
                try:
                    val, _ = winreg.QueryValueEx(key, value_name)
                    if isinstance(val, int):
                        if value_name == "AccentColor":
                            r = val & 0xFF
                            g = (val >> 8) & 0xFF
                            b = (val >> 16) & 0xFF
                        else:
                            r = (val >> 16) & 0xFF
                            g = (val >> 8) & 0xFF
                            b = val & 0xFF
                        return f"#{r:02X}{g:02X}{b:02X}"
                except OSError:
                    continue
    except Exception:
        pass
    return default


def _adjust_color(hex_color: str, factor: float) -> str:
    """Adjusts a #RRGGBB color brightness by factor (<1 darker, >1 lighter)."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    r = max(0, min(255, int(r * factor)))
    g = max(0, min(255, int(g * factor)))
    b = max(0, min(255, int(b * factor)))
    return f"#{r:02X}{g:02X}{b:02X}"


def _contrast_text(hex_color: str) -> str:
    """Returns '#FFFFFF' or '#111827' for accessible contrast on hex_color."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return "#111827" if luminance > 0.6 else "#FFFFFF"


def _lerp_color(fg_hex: str, bg_hex: str, t: float) -> str:
    """Linearly interpolates between fg_hex (t=1.0) and bg_hex (t=0.0)."""
    t = max(0.0, min(1.0, t))
    f = fg_hex.lstrip("#")
    b = bg_hex.lstrip("#")
    r = int(int(b[0:2], 16) + (int(f[0:2], 16) - int(b[0:2], 16)) * t)
    g = int(int(b[2:4], 16) + (int(f[2:4], 16) - int(b[2:4], 16)) * t)
    bl = int(int(b[4:6], 16) + (int(f[4:6], 16) - int(b[4:6], 16)) * t)
    return f"#{r:02X}{g:02X}{bl:02X}"


def set_titlebar_dark(root, is_dark: bool):
    """Syncs Windows 10/11 titlebar immersive dark mode with the active theme."""
    try:
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        if not hwnd:
            hwnd = root.winfo_id()
        DwmSetWindowAttribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
        DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        DwmSetWindowAttribute.restype = ctypes.HRESULT

        val = ctypes.c_int(1 if is_dark else 0)
        for attr in (20, 19):
            try:
                DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
            except Exception:
                pass
    except Exception:
        pass


def format_file_size(size_bytes: int) -> str:
    """Formats file size into human-readable B, KB, MB, or GB."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"


def truncate_middle(text: str, max_chars: int = 34) -> str:
    """Truncates long text in the middle with '...'."""
    if len(text) <= max_chars:
        return text
    keep = (max_chars - 3) // 2
    return text[:keep] + "..." + text[-keep:]


def get_config_path() -> str:
    """Returns path to user config.json under %APPDATA%\\MDrip."""
    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(appdata, "MDrip", "config.json")


def load_config() -> dict:
    """Loads persisted user settings, returning defaults on error."""
    cfg_path = get_config_path()
    try:
        if os.path.isfile(cfg_path):
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def save_config(data: dict):
    """Persists user settings to %APPDATA%\\MDrip\\config.json."""
    cfg_path = get_config_path()
    try:
        os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def collect_input_files(paths: list[str]) -> list[tuple[str, str | None]]:
    """
    Expands dropped/selected files and folders into deduplicated (file_path, base_input_dir) pairs.
    Folders are walked recursively while skipping hidden/build directories and generated *_converted.md files.
    """
    collected = []
    seen = set()

    def _add(file_path: str, base_dir: str | None):
        norm = os.path.normpath(file_path)
        key = os.path.normcase(os.path.abspath(norm))
        if key not in seen and os.path.isfile(norm):
            seen.add(key)
            collected.append((norm, base_dir))

    for raw in paths:
        norm = os.path.normpath(raw)
        if os.path.isfile(norm):
            _add(norm, None)
        elif os.path.isdir(norm):
            for root, dirs, files in os.walk(norm):
                dirs[:] = [
                    d for d in sorted(dirs)
                    if not d.startswith(".") and d.lower() not in SKIP_DIRS
                ]
                for fname in sorted(files):
                    if fname.startswith(".") or CONVERTED_MD_RE.search(fname):
                        continue
                    _add(os.path.join(root, fname), norm)

    return collected


def estimate_token_savings(source_path: str, md_text: str) -> tuple[int, int]:
    """
    Estimates (raw_tokens, md_tokens) offline without external tokenizers.
    Uses char/4 for Markdown and a format-aware baseline for the source file.
    """
    md_tokens = max(1, len(md_text) // 4)
    try:
        size_bytes = os.path.getsize(source_path)
    except Exception:
        size_bytes = len(md_text)

    ext = os.path.splitext(source_path)[1].lower()
    if ext == ".pdf":
        raw_tokens = max(md_tokens, min(max(md_tokens, size_bytes // 4), int(md_tokens * 6.5)))
    elif ext in (".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls"):
        raw_tokens = max(md_tokens, min(max(md_tokens, size_bytes // 3), int(md_tokens * 2.2)))
    else:
        raw_tokens = max(md_tokens, size_bytes // 4)

    return raw_tokens, md_tokens


def unique_md_path(source_path: str, output_root: str | None = None, base_input_dir: str | None = None) -> str:
    """
    Generates a unique destination .md path.
    If output_root is set, writes there (mirroring relative folder structure when base_input_dir is provided).
    Otherwise writes next to source_path.
    """
    if output_root:
        if base_input_dir:
            rel_dir = os.path.relpath(os.path.dirname(source_path), base_input_dir)
            folder = output_root if rel_dir == "." else os.path.join(output_root, rel_dir)
        else:
            folder = output_root
        os.makedirs(folder, exist_ok=True)
    else:
        folder = os.path.dirname(source_path)

    base, ext = os.path.splitext(os.path.basename(source_path))

    if ext.lower() == ".md":
        candidate = os.path.join(folder, f"{base}_converted.md")
        if not os.path.exists(candidate):
            return candidate
        n = 2
        while True:
            candidate = os.path.join(folder, f"{base}_converted{n}.md")
            if not os.path.exists(candidate):
                return candidate
            n += 1

    candidate = os.path.join(folder, f"{base}.md")
    if not os.path.exists(candidate):
        return candidate
    candidate = os.path.join(folder, f"{base}_converted.md")
    if not os.path.exists(candidate):
        return candidate
    n = 2
    while True:
        candidate = os.path.join(folder, f"{base}_converted{n}.md")
        if not os.path.exists(candidate):
            return candidate
        n += 1


# ── Fast-Path Converter ──────────────────────────────────────────────────────

def _read_text_with_fallback(filepath: str) -> str:
    """Reads text trying strict UTF-8 variants before falling back to lossy latin-1."""
    for enc, err_mode in (("utf-8-sig", "strict"), ("utf-8", "strict"), ("latin-1", "replace")):
        try:
            with open(filepath, "r", encoding=enc, errors=err_mode) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    with open(filepath, "r", encoding="latin-1", errors="replace") as f:
        return f.read()


def csv_to_markdown_table(filepath: str, delimiter: str = ",") -> str:
    """Converts CSV/TSV data into a clean GitHub Flavored Markdown table."""
    rows = []
    for enc, err_mode in (("utf-8-sig", "strict"), ("utf-8", "strict"), ("latin-1", "replace")):
        try:
            rows = []
            with open(filepath, "r", encoding=enc, errors=err_mode) as f:
                reader = csv.reader(f, delimiter=delimiter)
                for row in reader:
                    rows.append([cell.strip().replace("\n", " ").replace("|", "\\|") for cell in row])
            break
        except UnicodeDecodeError:
            continue
        except Exception:
            break

    if not rows:
        return ""

    num_cols = max(len(r) for r in rows)
    if num_cols == 0:
        return ""

    for r in rows:
        if len(r) < num_cols:
            r.extend([""] * (num_cols - len(r)))

    header = rows[0]
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * num_cols) + " |",
    ]
    for r in rows[1:]:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines) + "\n"


def try_fast_convert(filepath: str):
    """
    Attempts instant conversion for text, code, and CSV.
    Returns markdown string if handled, or None to route to MarkItDown engine.
    """
    _, ext = os.path.splitext(filepath)
    ext_lower = ext.lower()

    if ext_lower in (".csv", ".tsv"):
        sep = "\t" if ext_lower == ".tsv" else ","
        try:
            res = csv_to_markdown_table(filepath, delimiter=sep)
            if res:
                return res
        except Exception:
            return None

    if ext_lower in FAST_CODE_EXTS:
        lang = FAST_CODE_EXTS[ext_lower]
        try:
            content = _read_text_with_fallback(filepath)
            return f"```{lang}\n{content}\n```\n"
        except Exception:
            return None

    if ext_lower in FAST_TEXT_EXTS:
        try:
            return _read_text_with_fallback(filepath)
        except Exception:
            return None

    return None


class ParticleEngine:
    """Renders Material geometric ambient and burst particles onto a tk.Canvas."""

    def __init__(self, canvas: tk.Canvas, accent_color: str):
        self.canvas = canvas
        self.accent_color = accent_color
        self.accent_light = _adjust_color(accent_color, 1.35)
        self.bg_hex = "#FFFFFF"
        self.ambient: list[dict] = []
        self.bursts: list[dict] = []

    def set_bg(self, bg_hex: str):
        self.bg_hex = bg_hex
        self.canvas.configure(bg=bg_hex)

    def clear(self):
        self.canvas.delete("all")
        self.ambient.clear()
        self.bursts.clear()

    def _spawn_ambient(self, count: int = 14):
        w = max(self.canvas.winfo_width(), 400)
        h = max(self.canvas.winfo_height(), 200)
        palette = (self.accent_color, self.accent_light, "#94A3B8")
        shapes = ("circle", "diamond", "sparkle")
        while len(self.ambient) < count:
            self.ambient.append({
                "x": random.uniform(16, w - 16),
                "y": random.uniform(16, h - 16),
                "vy": -random.uniform(0.25, 0.65),
                "phase": random.uniform(0, math.tau),
                "size": random.uniform(2.5, 5.0),
                "shape": random.choice(shapes),
                "color": random.choice(palette),
                "alpha": random.uniform(0.18, 0.38),
                "id": None,
            })

    def spawn_burst(self, colors: list[str], count: int = 24):
        w = max(self.canvas.winfo_width(), 400)
        h = max(self.canvas.winfo_height(), 120)
        cx, cy = w * 0.5, h * 0.5
        shapes = ("circle", "diamond", "sparkle")
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(2.2, 6.8)
            self.bursts.append({
                "x": cx + random.uniform(-24, 24),
                "y": cy + random.uniform(-10, 10),
                "vx": math.cos(angle) * speed,
                "vy": math.sin(angle) * speed - random.uniform(1.0, 2.8),
                "size": random.uniform(3.0, 6.0),
                "shape": random.choice(shapes),
                "color": random.choice(colors),
                "life": 1.0,
                "decay": random.uniform(0.025, 0.045),
                "id": None,
            })

    def _draw_shape(self, item_id, shape: str, x: float, y: float, s: float, fill: str):
        if shape == "circle":
            coords = (x - s, y - s, x + s, y + s)
            if item_id is None:
                return self.canvas.create_oval(*coords, fill=fill, outline="")
            self.canvas.coords(item_id, *coords)
        elif shape == "diamond":
            coords = (x, y - s, x + s, y, x, y + s, x - s, y)
            if item_id is None:
                return self.canvas.create_polygon(*coords, fill=fill, outline="")
            self.canvas.coords(item_id, *coords)
        else:  # 4-point sparkle
            inner = s * 0.35
            coords = (
                x, y - s, x + inner, y - inner,
                x + s, y, x + inner, y + inner,
                x, y + s, x - inner, y + inner,
                x - s, y, x - inner, y - inner,
            )
            if item_id is None:
                return self.canvas.create_polygon(*coords, fill=fill, outline="")
            self.canvas.coords(item_id, *coords)
        self.canvas.itemconfig(item_id, fill=fill)
        return item_id

    def step(self, show_ambient: bool) -> bool:
        """Advances particle physics by one tick. Returns True if high-FPS bursts are active."""
        w = max(self.canvas.winfo_width(), 400)
        h = max(self.canvas.winfo_height(), 120)

        if show_ambient:
            self._spawn_ambient()
            for p in self.ambient:
                p["y"] += p["vy"]
                p["phase"] += 0.06
                px = p["x"] + math.sin(p["phase"]) * 8.0
                if p["y"] < -10:
                    p["y"] = h + 10
                    p["x"] = random.uniform(16, w - 16)
                fill = _lerp_color(p["color"], self.bg_hex, p["alpha"])
                p["id"] = self._draw_shape(p["id"], p["shape"], px, p["y"], p["size"], fill)
        elif self.ambient:
            for p in self.ambient:
                if p["id"] is not None:
                    self.canvas.delete(p["id"])
            self.ambient.clear()

        alive = []
        for p in self.bursts:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vx"] *= 0.96
            p["vy"] = p["vy"] * 0.96 + 0.16
            p["life"] -= p["decay"]
            in_bounds = (-20 <= p["x"] <= w + 20) and (-20 <= p["y"] <= h + 20)
            if p["life"] > 0.05 and in_bounds:
                fill = _lerp_color(p["color"], self.bg_hex, p["life"])
                p["id"] = self._draw_shape(p["id"], p["shape"], p["x"], p["y"], p["size"] * p["life"], fill)
                alive.append(p)
            elif p["id"] is not None:
                self.canvas.delete(p["id"])
        self.bursts = alive

        return bool(self.bursts)


class ToolTip:
    """Lightweight hover tooltip for widgets."""
    def __init__(self, widget, text_provider):
        self.widget = widget
        self.text_provider = text_provider
        self.tip_window = None
        self.widget.bind("<Enter>", self.show_tip, add="+")
        self.widget.bind("<Leave>", self.hide_tip, add="+")
        self.widget.bind("<Destroy>", self.hide_tip, add="+")

    def show_tip(self, event=None):
        text = self.text_provider()
        if not text or self.tip_window:
            return
        x, y = self.widget.winfo_pointerxy()
        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x + 12}+{y + 16}")
        label = tk.Label(
            tw, text=text, justify="left",
            background="#1E293B", foreground="#F8FAFC",
            relief="solid", borderwidth=0,
            font=("Segoe UI", 8), padx=8, pady=4,
        )
        label.pack()

    def hide_tip(self, event=None):
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None


class AppWindow(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self):
        self._config = load_config()
        self.theme_mode = self._config.get("theme_mode", "System")
        if self.theme_mode not in ("System", "Light", "Dark"):
            self.theme_mode = "System"
        ctk.set_appearance_mode(self.theme_mode)

        super().__init__()
        self.TkdndVersion = TkinterDnD._require(self)

        saved_out = self._config.get("output_dir")
        self.output_dir = saved_out if (saved_out and os.path.isdir(saved_out)) else None

        self.motion_enabled = bool(self._config.get("motion_enabled", True))
        self._is_focused = True
        self._is_mapped = True
        self._is_dragging = False
        self._pulse_phase = 0.0
        self._target_progress = 0.0
        self._display_progress = 0.0
        self._anim_after_id = None

        self.accent_color = get_windows_accent_color()
        self.accent_hover = _adjust_color(self.accent_color, 0.85)
        self.accent_fg = _contrast_text(self.accent_color)

        self.selected_files: list[tuple[str, str | None]] = []
        self._queue_rows: list[dict] = []
        self._selection_id = 0
        self.last_saved_path: str | None = None
        self.last_markdown_text: str | None = None
        self.last_token_stats: tuple[int, int] | None = None
        self.last_batch_errors: list[tuple[str, str]] = []
        self._copy_reset_after_id = None
        self.is_converting = False
        self.btn_mode = "disabled"

        self._engine = None
        self._engine_loading = False

        # Configure window
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry("700x460")
        self.minsize(600, 400)
        self.resizable(True, True)
        self.configure(fg_color=MAT["bg_window"])

        icon_p = asset_path("app_icon.ico")
        if os.path.exists(icon_p):
            self.iconbitmap(icon_p)

        self.after(50, self._sync_titlebar)
        self._build_ui()
        self._setup_dnd()
        self._setup_anim_bindings()
        self._sync_particle_bg()
        self._schedule_anim(25)

        self.after(350, lambda: threading.Thread(target=self._prewarm_engine, daemon=True).start())

    def _sync_titlebar(self):
        is_dark = ctk.get_appearance_mode().lower() == "dark"
        set_titlebar_dark(self, is_dark)
        self._sync_particle_bg()

    def _sync_particle_bg(self):
        if hasattr(self, "particles"):
            is_dark = ctk.get_appearance_mode().lower() == "dark"
            bg_hex = MAT["bg_card"][1] if is_dark else MAT["bg_card"][0]
            self.particles.set_bg(bg_hex)

    def _prewarm_engine(self):
        """Pre-warms the MarkItDown engine singleton silently in background thread."""
        self._engine_loading = True
        try:
            from markitdown import MarkItDown
            self._engine = MarkItDown()
        except Exception as exc:
            print("Engine pre-warming warning:", exc)
        finally:
            self._engine_loading = False

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ── Row 0: Top App Bar ──
        self.top_bar = ctk.CTkFrame(self, fg_color="transparent")
        self.top_bar.grid(row=0, column=0, sticky="ew", padx=20, pady=(14, 6))
        self.top_bar.grid_columnconfigure(1, weight=1)

        title_wrap = ctk.CTkFrame(self.top_bar, fg_color="transparent")
        title_wrap.grid(row=0, column=0, sticky="w")

        self.title_label = ctk.CTkLabel(
            title_wrap, text=APP_NAME, font=ctk.CTkFont("Segoe UI", 20, "bold"),
            text_color=MAT["text_primary"]
        )
        self.title_label.pack(side="left")

        self.version_pill = ctk.CTkLabel(
            title_wrap, text=f"v{APP_VERSION}", font=ctk.CTkFont("Segoe UI", 11, "bold"),
            fg_color=MAT["bg_elevated"], text_color=self.accent_color,
            corner_radius=10, padx=8, pady=2
        )
        self.version_pill.pack(side="left", padx=(8, 0), pady=(2, 0))

        top_controls = ctk.CTkFrame(self.top_bar, fg_color="transparent")
        top_controls.grid(row=0, column=2, sticky="e")

        self.motion_btn = ctk.CTkButton(
            top_controls, text=self._format_motion_label(),
            font=ctk.CTkFont("Segoe UI", 12), height=30, width=42, corner_radius=15,
            fg_color=MAT["bg_elevated"], hover_color=MAT["bg_hover"],
            text_color=self.accent_color if self.motion_enabled else MAT["text_secondary"],
            command=self._toggle_motion
        )
        self.motion_btn.pack(side="left", padx=(0, 6))
        self.motion_tooltip = ToolTip(self.motion_btn, lambda: "Animations & Particles: On" if self.motion_enabled else "Animations & Particles: Off")

        self.theme_btn = ctk.CTkButton(
            top_controls, text=self._format_theme_label(),
            font=ctk.CTkFont("Segoe UI", 12), height=30, width=96, corner_radius=15,
            fg_color=MAT["bg_elevated"], hover_color=MAT["bg_hover"],
            text_color=MAT["text_primary"], command=self._cycle_theme
        )
        self.theme_btn.pack(side="left")

        # ── Row 1: Main Content (Drop Zone + Expandable Batch Queue) ──
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.grid(row=1, column=0, sticky="nsew", padx=20, pady=6)
        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(0, weight=1)

        # Material Drop Zone Card
        self.drop_card = ctk.CTkFrame(
            self.content_frame, fg_color=MAT["bg_card"],
            border_color=MAT["border"], border_width=2, corner_radius=16, cursor="hand2"
        )
        self.drop_card.grid(row=0, column=0, sticky="nsew")
        self.drop_card.grid_columnconfigure(0, weight=1)
        self.drop_card.grid_rowconfigure(0, weight=1)

        self.particle_canvas = tk.Canvas(
            self.drop_card, highlightthickness=0, borderwidth=0, cursor="hand2"
        )
        self.particle_canvas.place(relx=0.5, rely=0.5, relwidth=0.96, relheight=0.90, anchor="center")
        self.particles = ParticleEngine(self.particle_canvas, self.accent_color)

        self.drop_inner = ctk.CTkFrame(self.drop_card, fg_color="transparent", cursor="hand2")
        self.drop_inner.place(relx=0.5, rely=0.5, anchor="center")
        self.drop_inner.lift()

        self.drop_icon_label = ctk.CTkLabel(
            self.drop_inner, text="📄  →  MD",
            font=ctk.CTkFont("Segoe UI", 22, "bold"), text_color=self.accent_color, cursor="hand2"
        )
        self.drop_icon_label.pack(pady=(0, 6))

        self.drop_main_label = ctk.CTkLabel(
            self.drop_inner, text="Drop files or folders here — or click to browse",
            font=ctk.CTkFont("Segoe UI", 15, "bold"), text_color=MAT["text_primary"], cursor="hand2"
        )
        self.drop_main_label.pack()

        self.drop_sub_label = ctk.CTkLabel(
            self.drop_inner, text="PDF, Word, Excel, PowerPoint, CSV, Code & Text  →  clean Markdown",
            font=ctk.CTkFont("Segoe UI", 12), text_color=MAT["text_secondary"], cursor="hand2"
        )
        self.drop_sub_label.pack(pady=(4, 0))

        for w in (self.drop_card, self.particle_canvas, self.drop_inner, self.drop_icon_label, self.drop_main_label, self.drop_sub_label):
            w.bind("<Button-1>", lambda e: self._browse() if not self.is_converting else None)

        # Expandable Scrollable Queue Container (initially hidden)
        self.queue_container = ctk.CTkFrame(
            self.content_frame, fg_color=MAT["bg_card"],
            border_color=MAT["border"], border_width=1, corner_radius=14
        )
        self.queue_container.grid_columnconfigure(0, weight=1)
        self.queue_container.grid_rowconfigure(1, weight=1)

        self.queue_header = ctk.CTkFrame(self.queue_container, fg_color="transparent")
        self.queue_header.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        self.queue_header.grid_columnconfigure(0, weight=1)

        self.queue_summary_label = ctk.CTkLabel(
            self.queue_header, text="0 files", font=ctk.CTkFont("Segoe UI", 13, "bold"),
            text_color=MAT["text_primary"]
        )
        self.queue_summary_label.grid(row=0, column=0, sticky="w")

        self.clear_all_btn = ctk.CTkButton(
            self.queue_header, text="Clear all", font=ctk.CTkFont("Segoe UI", 12),
            height=26, width=74, corner_radius=13,
            fg_color=MAT["bg_elevated"], hover_color=MAT["bg_hover"],
            text_color=MAT["text_secondary"], command=self._clear_files
        )
        self.clear_all_btn.grid(row=0, column=1, sticky="e")

        self.queue_scroll = ctk.CTkScrollableFrame(
            self.queue_container, fg_color="transparent", corner_radius=8
        )
        self.queue_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.queue_scroll.grid_columnconfigure(1, weight=1)

        # ── Row 2: Action Row + Progress Bar ──
        self.action_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.action_frame.grid(row=2, column=0, sticky="ew", padx=20, pady=(6, 10))
        self.action_frame.grid_columnconfigure(0, weight=1)

        self.progress_bar = ctk.CTkProgressBar(
            self.action_frame, height=6, corner_radius=3,
            progress_color=self.accent_color, fg_color=MAT["bg_elevated"]
        )
        self.progress_bar.set(0)

        self.btn_row = ctk.CTkFrame(self.action_frame, fg_color="transparent")
        self.btn_row.grid(row=1, column=0)

        self.convert_btn = ctk.CTkButton(
            self.btn_row, text="Convert to Markdown",
            font=ctk.CTkFont("Segoe UI", 14, "bold"),
            height=40, width=220, corner_radius=20,
            fg_color=self.accent_color, hover_color=self.accent_hover,
            text_color=self.accent_fg, state="disabled",
            command=self._on_main_btn_click
        )
        self.convert_btn.pack(side="left")

        self.copy_btn = ctk.CTkButton(
            self.btn_row, text="Copy MD",
            font=ctk.CTkFont("Segoe UI", 13, "bold"),
            height=40, width=106, corner_radius=20,
            fg_color=MAT["bg_elevated"], hover_color=MAT["bg_hover"],
            text_color=self.accent_color, border_width=1.5, border_color=self.accent_color,
            command=self._copy_to_clipboard
        )

        # ── Row 3: Bottom Status Bar ──
        self.status_bar = ctk.CTkFrame(self, fg_color=MAT["status_bg"], height=34, corner_radius=0)
        self.status_bar.grid(row=3, column=0, sticky="ew")
        self.status_bar.grid_propagate(False)

        self.status_dot = ctk.CTkLabel(
            self.status_bar, text="●", font=ctk.CTkFont("Segoe UI", 10),
            text_color=MAT["text_secondary"]
        )
        self.status_dot.pack(side="left", padx=(14, 6))

        self.status_label = ctk.CTkLabel(
            self.status_bar, text="Ready", font=ctk.CTkFont("Segoe UI", 12),
            text_color=MAT["text_secondary"]
        )
        self.status_label.pack(side="left")
        self.status_tooltip = ToolTip(self.status_label, self._get_status_tooltip_text)

        self.out_dir_btn = ctk.CTkButton(
            self.status_bar, text=self._format_out_dir_label(),
            font=ctk.CTkFont("Segoe UI", 11), height=24, width=90, corner_radius=12,
            fg_color=MAT["bg_elevated"], hover_color=MAT["bg_hover"],
            text_color=MAT["text_primary"], command=self._choose_output_dir
        )
        self.out_dir_btn.pack(side="right", padx=(4, 12), pady=5)
        self.out_dir_btn.bind("<Button-3>", lambda e: self._reset_output_dir())
        self.out_dir_tooltip = ToolTip(self.out_dir_btn, self._get_out_dir_tooltip_text)

        self.token_badge = ctk.CTkLabel(
            self.status_bar, text="", font=ctk.CTkFont("Segoe UI", 11, "bold"),
            fg_color=MAT["success_bg"], text_color=MAT["success"],
            corner_radius=10, padx=8, pady=2
        )
        self.token_tooltip = ToolTip(self.token_badge, self._get_token_tooltip_text)

        self.err_badge = ctk.CTkButton(
            self.status_bar, text="", font=ctk.CTkFont("Segoe UI", 11, "bold"),
            height=24, width=80, corner_radius=12,
            fg_color=MAT["error_bg"], hover_color=MAT["bg_hover"],
            text_color=MAT["error"], command=self._show_batch_errors
        )

    def _setup_dnd(self):
        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<DropEnter>>", self._on_drag_enter)
        self.dnd_bind("<<DropLeave>>", self._on_drag_leave)
        self.dnd_bind("<<Drop>>", self._on_drop)

    def _setup_anim_bindings(self):
        self.bind("<FocusIn>", lambda e: self._on_focus_change(True))
        self.bind("<FocusOut>", lambda e: self._on_focus_change(False))
        self.bind("<Map>", lambda e: self._on_map_change(True))
        self.bind("<Unmap>", lambda e: self._on_map_change(False))

    def _on_focus_change(self, focused: bool):
        self._is_focused = focused
        if focused:
            if self.theme_mode == "System":
                self._sync_titlebar()
            if self.motion_enabled:
                self._schedule_anim(25)

    def _on_map_change(self, mapped: bool):
        self._is_mapped = mapped
        if mapped and self.motion_enabled:
            self._schedule_anim(25)

    def _format_motion_label(self) -> str:
        return "✨" if self.motion_enabled else "✨✕"

    def _toggle_motion(self):
        self.motion_enabled = not self.motion_enabled
        self.motion_btn.configure(
            text=self._format_motion_label(),
            text_color=self.accent_color if self.motion_enabled else MAT["text_secondary"]
        )
        self._config["motion_enabled"] = self.motion_enabled
        save_config(self._config)
        if not self.motion_enabled:
            self.particles.clear()
        else:
            self._schedule_anim(25)

    def _schedule_anim(self, delay_ms: int):
        if self._anim_after_id is not None:
            self.after_cancel(self._anim_after_id)
        self._anim_after_id = self.after(delay_ms, self._anim_tick)

    def _anim_tick(self):
        self._anim_after_id = None
        if not self.motion_enabled or not self._is_mapped or not self._is_focused:
            return

        # Smooth progress bar easing
        easing_active = False
        if self.is_converting and abs(self._target_progress - self._display_progress) > 0.004:
            self._display_progress += (self._target_progress - self._display_progress) * 0.25
            self.progress_bar.set(self._display_progress)
            easing_active = True

        # Drag-over border pulse
        if self._is_dragging:
            self._pulse_phase += 0.22
            factor = 0.85 + 0.15 * math.sin(self._pulse_phase)
            self.drop_card.configure(border_color=_adjust_color(self.accent_color, factor))

        show_ambient = not self.selected_files
        burst_active = self.particles.step(show_ambient=show_ambient)

        if burst_active or easing_active or self._is_dragging:
            self._schedule_anim(25)   # ~40 FPS
        elif show_ambient:
            self._schedule_anim(40)   # ~25 FPS gentle ambient drift

    # ── Theme Switching ──
    def _format_theme_label(self) -> str:
        icons = {"System": "🌗 Auto", "Light": "☀ Light", "Dark": "🌙 Dark"}
        return icons.get(self.theme_mode, "🌗 Auto")

    def _cycle_theme(self):
        order = ("System", "Light", "Dark")
        self.theme_mode = order[(order.index(self.theme_mode) + 1) % len(order)]
        ctk.set_appearance_mode(self.theme_mode)
        self.theme_btn.configure(text=self._format_theme_label())
        self._config["theme_mode"] = self.theme_mode
        save_config(self._config)
        self.after(40, self._sync_titlebar)

    # ── Layout Mode Switching ──
    def _show_idle_layout(self):
        self.queue_container.grid_forget()
        self.content_frame.grid_rowconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(1, weight=0)
        self.drop_card.grid(row=0, column=0, sticky="nsew")
        self.drop_icon_label.pack(pady=(0, 6))
        self.drop_sub_label.pack(pady=(4, 0))
        self.drop_main_label.configure(text="Drop files or folders here — or click to browse")
        self.progress_bar.grid_forget()

    def _show_queue_layout(self):
        self.content_frame.grid_rowconfigure(0, weight=0)
        self.content_frame.grid_rowconfigure(1, weight=1)
        self.drop_card.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.drop_card.configure(height=54)
        self.drop_icon_label.pack_forget()
        self.drop_sub_label.pack_forget()
        self.drop_main_label.configure(text="+ Drop more files/folders or click to replace")
        self.queue_container.grid(row=1, column=0, sticky="nsew")

    def _render_queue_rows(self):
        for child in self.queue_scroll.winfo_children():
            child.destroy()
        self._queue_rows.clear()

        visible_files = self.selected_files[:MAX_VISIBLE_QUEUE_ROWS]
        for idx, (path, _) in enumerate(visible_files):
            row_frame = ctk.CTkFrame(
                self.queue_scroll, fg_color=MAT["bg_elevated"], corner_radius=10, height=40
            )
            row_frame.grid(row=idx, column=0, columnspan=4, sticky="ew", padx=4, pady=3)
            row_frame.grid_columnconfigure(1, weight=1)

            filename = os.path.basename(path)
            ext = os.path.splitext(filename)[1].lstrip(".").upper() or "FILE"
            if len(ext) > 4:
                ext = ext[:4]

            badge = ctk.CTkLabel(
                row_frame, text=ext, font=ctk.CTkFont("Segoe UI", 10, "bold"),
                fg_color=self.accent_color, text_color=self.accent_fg,
                corner_radius=6, width=44, height=22
            )
            badge.grid(row=0, column=0, padx=(8, 8), pady=8)

            name_lbl = ctk.CTkLabel(
                row_frame, text=truncate_middle(filename, 42),
                font=ctk.CTkFont("Segoe UI", 12, "bold"),
                text_color=MAT["text_primary"], anchor="w"
            )
            name_lbl.grid(row=0, column=1, sticky="ew")

            size_lbl = ctk.CTkLabel(
                row_frame, text="...", font=ctk.CTkFont("Segoe UI", 11),
                text_color=MAT["text_secondary"], width=68, anchor="e"
            )
            size_lbl.grid(row=0, column=2, padx=(6, 8))

            status_lbl = ctk.CTkLabel(
                row_frame, text="Queued", font=ctk.CTkFont("Segoe UI", 11),
                text_color=MAT["text_secondary"], width=84, anchor="e"
            )
            status_lbl.grid(row=0, column=3, padx=(0, 6))

            rm_btn = ctk.CTkButton(
                row_frame, text="✕", font=ctk.CTkFont("Segoe UI", 11, "bold"),
                width=26, height=26, corner_radius=13,
                fg_color="transparent", hover_color=MAT["bg_hover"],
                text_color=MAT["text_secondary"],
                command=lambda i=idx: self._remove_at(i)
            )
            rm_btn.grid(row=0, column=4, padx=(0, 6))

            self._queue_rows.append({
                "size_lbl": size_lbl,
                "status_lbl": status_lbl,
                "rm_btn": rm_btn,
            })

        overflow = len(self.selected_files) - len(visible_files)
        if overflow > 0:
            more_lbl = ctk.CTkLabel(
                self.queue_scroll, text=f"... and {overflow} more files queued",
                font=ctk.CTkFont("Segoe UI", 11, slant="italic"),
                text_color=MAT["text_secondary"]
            )
            more_lbl.grid(row=len(visible_files), column=0, columnspan=4, pady=6)

    # ── Status & Pills ──
    def _set_status(self, text: str, mode: str = "ready", link_path: str | None = None):
        self.last_saved_path = link_path
        self.status_label.unbind("<Button-1>")

        if mode == "ready":
            self.status_dot.configure(text="●", text_color=MAT["text_secondary"])
            self.status_label.configure(text=text, text_color=MAT["text_secondary"], cursor="")
        elif mode == "working":
            self.status_dot.configure(text="●", text_color=self.accent_color)
            self.status_label.configure(text=text, text_color=self.accent_color, cursor="")
        elif mode == "success":
            self.status_dot.configure(text="✓", text_color=MAT["success"])
            self.status_label.configure(text=text, text_color=self.accent_color, cursor="hand2" if link_path else "")
            if link_path:
                self.status_label.bind("<Button-1>", lambda e: self._open_in_explorer(link_path))
        elif mode == "error":
            self.status_dot.configure(text="⚠", text_color=MAT["error"])
            self.status_label.configure(text=text, text_color=MAT["error"], cursor="")

    def _get_status_tooltip_text(self) -> str:
        if self.last_saved_path:
            action = "Open output folder" if os.path.isdir(self.last_saved_path) else "Reveal in Explorer"
            return f"Click to {action}:\n{self.last_saved_path}"
        if len(self.selected_files) == 1:
            return self.selected_files[0][0]
        if len(self.selected_files) > 1:
            return f"{len(self.selected_files)} files queued for conversion"
        return ""

    def _open_in_explorer(self, file_path: str):
        try:
            norm = os.path.normpath(file_path)
            if os.path.isdir(norm):
                os.startfile(norm)
            else:
                subprocess.Popen(["explorer", "/select,", norm])
        except Exception:
            try:
                target = file_path if os.path.isdir(file_path) else os.path.dirname(file_path)
                os.startfile(target)
            except Exception:
                pass

    def _format_out_dir_label(self) -> str:
        if not self.output_dir:
            return "📁 Source"
        name = os.path.basename(self.output_dir.rstrip("\\/")) or self.output_dir
        return f"📁 {truncate_middle(name, 14)}"

    def _choose_output_dir(self):
        if self.is_converting:
            return
        chosen = filedialog.askdirectory(
            title="Select custom output folder",
            initialdir=self.output_dir or os.path.expanduser("~")
        )
        if chosen:
            self.output_dir = os.path.normpath(chosen)
            self._config["output_dir"] = self.output_dir
            save_config(self._config)
            self.out_dir_btn.configure(text=self._format_out_dir_label())

    def _reset_output_dir(self):
        if self.is_converting or not self.output_dir:
            return
        self.output_dir = None
        self._config.pop("output_dir", None)
        save_config(self._config)
        self.out_dir_btn.configure(text=self._format_out_dir_label())

    def _get_out_dir_tooltip_text(self) -> str:
        if self.output_dir:
            return f"Output folder: {self.output_dir}\nClick to change • Right-click to reset"
        return "Output folder: Same as source file\nClick to set custom folder"

    def _update_token_badge(self, raw_tokens: int, md_tokens: int):
        self.last_token_stats = (raw_tokens, md_tokens)
        pct = max(0, round((1 - md_tokens / raw_tokens) * 100)) if raw_tokens > 0 else 0
        text = f"⚡ -{pct}% tokens" if pct > 0 else f"⚡ {md_tokens:,} tok"
        self.token_badge.configure(text=text)
        self.token_badge.pack(side="right", padx=(4, 2), pady=5, before=self.out_dir_btn)

    def _hide_token_badge(self):
        self.last_token_stats = None
        self.token_badge.pack_forget()

    def _get_token_tooltip_text(self) -> str:
        if not self.last_token_stats:
            return ""
        raw_tok, md_tok = self.last_token_stats
        saved = max(0, raw_tok - md_tok)
        return f"Estimated tokens: ~{raw_tok:,} raw → ~{md_tok:,} MD\nSaved ~{saved:,} tokens"

    def _show_err_badge(self, errors: list[tuple[str, str]]):
        self.last_batch_errors = errors
        self.err_badge.configure(text=f"⚠ {len(errors)} failed")
        self.err_badge.pack(side="right", padx=(4, 2), pady=5, before=self.out_dir_btn)

    def _hide_err_badge(self):
        self.last_batch_errors = []
        self.err_badge.pack_forget()

    def _show_batch_errors(self):
        if not self.last_batch_errors:
            return
        lines = [f"• {os.path.basename(p)}: {err}" for p, err in self.last_batch_errors[:15]]
        if len(self.last_batch_errors) > 15:
            lines.append(f"... and {len(self.last_batch_errors) - 15} more.")
        messagebox.showwarning("Batch Conversion Errors", "\n".join(lines))

    # ── Copy Button ──
    def _show_copy_button(self):
        self.copy_btn.configure(text="Copy MD", text_color=self.accent_color)
        self.copy_btn.pack(side="left", padx=(10, 0))

    def _hide_copy_button(self):
        if self._copy_reset_after_id:
            self.after_cancel(self._copy_reset_after_id)
            self._copy_reset_after_id = None
        self.copy_btn.pack_forget()

    def _copy_to_clipboard(self):
        if not self.last_markdown_text:
            return
        self.clipboard_clear()
        self.clipboard_append(self.last_markdown_text)
        self.update_idletasks()
        self.copy_btn.configure(text="Copied!", text_color=MAT["success"])
        if self._copy_reset_after_id:
            self.after_cancel(self._copy_reset_after_id)
        self._copy_reset_after_id = self.after(
            1500, lambda: self.copy_btn.configure(text="Copy MD", text_color=self.accent_color)
        )

    # ── Drag and Drop Handlers ──
    def _on_drag_enter(self, event):
        if self.is_converting:
            return
        self._is_dragging = True
        self.drop_card.configure(border_color=self.accent_color)
        if not self.selected_files:
            self.drop_main_label.configure(text="Release to add files or folders")
        if self.motion_enabled:
            self._schedule_anim(25)

    def _on_drag_leave(self, event):
        self._is_dragging = False
        self.drop_card.configure(border_color=MAT["border"])
        if not self.selected_files:
            self.drop_main_label.configure(text="Drop files or folders here — or click to browse")

    def _on_drop(self, event):
        if self.is_converting:
            return
        self._on_drag_leave(None)
        paths = self.tk.splitlist(event.data)
        if paths:
            self._set_files(list(paths))

    # ── File Selection & Queue Management ──
    def _browse(self):
        paths = filedialog.askopenfilenames(title="Select file(s) to convert")
        if paths:
            self._set_files(list(paths))

    def _remove_at(self, idx: int):
        if self.is_converting or not (0 <= idx < len(self.selected_files)):
            return
        self.selected_files.pop(idx)
        if not self.selected_files:
            self._clear_files()
            return
        self._selection_id += 1
        sel_id = self._selection_id
        self._hide_copy_button()
        self._hide_token_badge()
        self._hide_err_badge()
        self._set_btn_mode("enabled")
        self._render_queue_rows()
        self.queue_summary_label.configure(text=f"{len(self.selected_files)} file(s) queued")
        self._set_status(f"Queued {len(self.selected_files)} file(s)", "ready")
        threading.Thread(target=self._async_fetch_sizes, args=([p for p, _ in self.selected_files], sel_id), daemon=True).start()

    def _clear_files(self):
        if self.is_converting:
            return
        self._selection_id += 1
        self.selected_files = []
        self.last_markdown_text = None
        self._hide_copy_button()
        self._hide_token_badge()
        self._hide_err_badge()
        self._show_idle_layout()
        self._set_btn_mode("disabled")
        self._set_status("Ready", "ready")
        if self.motion_enabled:
            self._schedule_anim(40)

    def _set_files(self, paths: list[str]):
        collected = collect_input_files(paths)
        if not collected:
            self._set_status("No valid files found in selection.", "error")
            return

        self._selection_id += 1
        sel_id = self._selection_id
        self.selected_files = collected
        self.last_markdown_text = None
        self._hide_copy_button()
        self._hide_token_badge()
        self._hide_err_badge()
        self.progress_bar.grid_forget()

        self._show_queue_layout()
        self._render_queue_rows()
        count = len(collected)
        self.queue_summary_label.configure(text=f"{count} file{'s' if count != 1 else ''} queued")
        self._set_btn_mode("enabled")
        self._set_status(f"Selected: {os.path.basename(collected[0][0])}" if count == 1 else f"Queued {count} files", "ready")

        if self.motion_enabled:
            self.particles.spawn_burst([self.accent_color, _adjust_color(self.accent_color, 1.3)], count=20)
            self._schedule_anim(25)

        threading.Thread(target=self._async_fetch_sizes, args=([p for p, _ in collected], sel_id), daemon=True).start()

    def _async_fetch_sizes(self, file_paths: list[str], selection_id: int):
        sizes = []
        total_bytes = 0
        for p in file_paths:
            try:
                sz = os.path.getsize(p)
                total_bytes += sz
                sizes.append(format_file_size(sz))
            except Exception:
                sizes.append("—")
        self.after(0, self._apply_sizes, sizes, format_file_size(total_bytes), selection_id)

    def _apply_sizes(self, sizes: list[str], total_str: str, selection_id: int):
        if selection_id != self._selection_id or self.is_converting:
            return
        for row, sz in zip(self._queue_rows, sizes):
            row["size_lbl"].configure(text=sz)
        count = len(sizes)
        self.queue_summary_label.configure(text=f"{count} file{'s' if count != 1 else ''} • {total_str}")

    # ── Button State & Conversion ──
    def _set_btn_mode(self, mode: str):
        self.btn_mode = mode
        if mode == "disabled":
            self.convert_btn.configure(text="Convert to Markdown", state="disabled")
        elif mode == "enabled":
            self.convert_btn.configure(text="Convert to Markdown", state="normal")
        elif mode == "converting":
            self.convert_btn.configure(text="Converting...", state="disabled")
        elif mode == "done":
            self.convert_btn.configure(text="Convert another", state="normal")

    def _on_main_btn_click(self):
        if self.btn_mode == "done":
            self._clear_files()
        elif self.btn_mode == "enabled":
            self._start_conversion()

    def _start_conversion(self):
        if not self.selected_files or self.is_converting:
            return

        self.is_converting = True
        self.last_markdown_text = None
        self._hide_copy_button()
        self._hide_token_badge()
        self._hide_err_badge()
        self._set_btn_mode("converting")
        self.clear_all_btn.configure(state="disabled")
        for row in self._queue_rows:
            row["rm_btn"].configure(state="disabled")
            row["status_lbl"].configure(text="Pending", text_color=MAT["text_secondary"])

        self._target_progress = 0.0
        self._display_progress = 0.0
        self.progress_bar.set(0)
        self.progress_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        total = len(self.selected_files)
        self._set_status("Converting to Markdown..." if total == 1 else f"Converting 1/{total}...", "working")
        threading.Thread(target=self._convert_task, daemon=True).start()

    def _convert_single_file(self, src_path: str, base_dir: str | None) -> tuple[str, str]:
        out_path = unique_md_path(src_path, output_root=self.output_dir, base_input_dir=base_dir)
        fast_result = try_fast_convert(src_path)
        if fast_result is not None:
            md_text = fast_result
        else:
            if self._engine is None:
                while self._engine_loading and self._engine is None:
                    time.sleep(0.05)
                if self._engine is None:
                    from markitdown import MarkItDown
                    self._engine = MarkItDown()
            md_text = self._engine.convert(src_path).text_content

        with open(out_path, "w", encoding="utf-8") as f:
            f.write(md_text)
        return out_path, md_text

    def _convert_task(self):
        queue = list(self.selected_files)
        total = len(queue)
        succeeded_paths = []
        failed = []
        total_raw_tok = 0
        total_md_tok = 0
        last_md_text = None
        last_progress_emit = 0.0

        for idx, (src_path, base_dir) in enumerate(queue, start=1):
            now = time.monotonic()
            if idx == 1 or idx == total or (now - last_progress_emit) >= 0.075:
                last_progress_emit = now
                self.after(0, self._on_item_start, idx - 1, total, os.path.basename(src_path))
            try:
                out_path, md_text = self._convert_single_file(src_path, base_dir)
                succeeded_paths.append(out_path)
                last_md_text = md_text
                raw_tok, md_tok = estimate_token_savings(src_path, md_text)
                total_raw_tok += raw_tok
                total_md_tok += md_tok
                self.after(0, self._on_item_done, idx - 1, total, True)
            except Exception as exc:
                failed.append((src_path, str(exc)))
                self.after(0, self._on_item_done, idx - 1, total, False)

        self.after(0, self._on_conversion_complete, succeeded_paths, failed, last_md_text, total_raw_tok, total_md_tok)

    def _on_item_start(self, row_idx: int, total: int, filename: str):
        if row_idx < len(self._queue_rows):
            self._queue_rows[row_idx]["status_lbl"].configure(text="Converting...", text_color=self.accent_color)
        if total > 1:
            self._set_status(f"Converting {row_idx + 1}/{total}: {truncate_middle(filename, 26)}", "working")

    def _on_item_done(self, row_idx: int, total: int, ok: bool):
        if row_idx < len(self._queue_rows):
            if ok:
                self._queue_rows[row_idx]["status_lbl"].configure(text="✓ Done", text_color=MAT["success"])
            else:
                self._queue_rows[row_idx]["status_lbl"].configure(text="✕ Failed", text_color=MAT["error"])
        self._target_progress = (row_idx + 1) / total
        if self.motion_enabled:
            self._schedule_anim(25)
        else:
            self._display_progress = self._target_progress
            self.progress_bar.set(self._display_progress)

    def _on_conversion_complete(
        self, succeeded_paths: list[str], failed: list[tuple[str, str]],
        last_md_text: str | None, raw_tok: int, md_tok: int
    ):
        self.is_converting = False
        self._display_progress = 1.0
        self.progress_bar.set(1.0)
        self.clear_all_btn.configure(state="normal")
        for row in self._queue_rows:
            row["rm_btn"].configure(state="normal")

        total = len(succeeded_paths) + len(failed)
        ok_count = len(succeeded_paths)
        fail_count = len(failed)

        if ok_count > 0 and self.motion_enabled:
            is_dark = ctk.get_appearance_mode().lower() == "dark"
            green = MAT["success"][1] if is_dark else MAT["success"][0]
            self.particles.spawn_burst([self.accent_color, _adjust_color(self.accent_color, 1.3), green], count=32)
            self._schedule_anim(25)

        if total == 1 and ok_count == 1:
            self.last_markdown_text = last_md_text
            out_path = succeeded_paths[0]
            self._set_btn_mode("done")
            self._show_copy_button()
            self._set_status(f"Saved: {truncate_middle(os.path.basename(out_path), 36)}", "success", link_path=out_path)
            self._update_token_badge(raw_tok, md_tok)
            return

        if ok_count == 0:
            self._set_btn_mode("enabled")
            self._set_status(f"Conversion failed (0/{total} converted)", "error")
            first_err = failed[0][1] if failed else "Unknown error"
            messagebox.showerror("Conversion Failed", first_err)
            return

        open_target = self.output_dir or os.path.dirname(succeeded_paths[0])
        self._set_btn_mode("done")
        if fail_count == 0:
            self._set_status(f"Saved {ok_count} files", "success", link_path=open_target)
        else:
            self._set_status(f"{ok_count}/{total} converted ({fail_count} failed)", "success", link_path=open_target)
            self._show_err_badge(failed)
        self._update_token_badge(raw_tok, md_tok)


if __name__ == "__main__":
    app = AppWindow()
    app.mainloop()
