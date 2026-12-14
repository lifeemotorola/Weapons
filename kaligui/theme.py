"""Dark "obsidian-neon" theme for Kali Forge.

Everything visual lives here: palette, typography, the Qt stylesheet and the
small runtime-drawn glyph assets (checkmark, chevrons) referenced from QSS.
Keeping it in one place means the whole app can be re-skinned from one file.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QPainter, QPalette, QPen, QPixmap, QPolygon
from PyQt5.QtWidgets import QApplication


# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

class Palette:
    """Named colours, kept as plain hex strings for QSS interpolation."""

    BG = "#060a15"          # window background (near-black navy)
    BG_DEEP = "#03060f"     # console background
    SURFACE = "#0c1324"     # cards / panels
    SURFACE_2 = "#111a30"   # elevated controls
    SURFACE_3 = "#192547"   # hover / selected
    BORDER = "#1d2b4c"      # hairline borders
    BORDER_HI = "#2d436f"

    TEXT = "#eaf1ff"
    TEXT_DIM = "#93a6c9"
    TEXT_MUTE = "#5f7399"

    ACCENT = "#00f0c8"      # primary teal-cyan
    ACCENT_DIM = "#00a38a"
    ACCENT_2 = "#7c5cff"    # violet secondary
    BLUE = "#4da3ff"
    GREEN = "#39d98a"
    AMBER = "#ffb454"
    RED = "#ff5d73"
    MAGENTA = "#ff4fa3"
    CYAN = "#22d3ee"
    PURPLE = "#a855f7"


# ---------------------------------------------------------------------------
# Typography
# ---------------------------------------------------------------------------

MONO_FAMILIES = (
    "JetBrains Mono", "Fira Code", "Cascadia Mono", "DejaVu Sans Mono",
    "Liberation Mono", "Ubuntu Mono", "Consolas", "monospace",
)
UI_FAMILIES = (
    "Inter", "Segoe UI", "Ubuntu", "Cantarell", "Noto Sans",
    "DejaVu Sans", "Sans Serif",
)


def _pick_family(candidates, fallback="monospace"):
    """Return the first installed family from *candidates*."""
    available = set(QFontDatabase().families())
    for family in candidates:
        if family in available:
            return family
    return fallback


class Fonts:
    """Lazily resolved font families (requires a QApplication)."""

    _mono = None
    _ui = None

    @classmethod
    def mono(cls) -> str:
        if cls._mono is None:
            cls._mono = _pick_family(MONO_FAMILIES, "monospace")
        return cls._mono

    @classmethod
    def ui(cls) -> str:
        if cls._ui is None:
            cls._ui = _pick_family(UI_FAMILIES, "sans-serif")
        return cls._ui

    @classmethod
    def mono_font(cls, size: int = 10, weight: int = QFont.Normal) -> QFont:
        font = QFont(cls.mono(), size)
        font.setStyleHint(QFont.Monospace)
        font.setWeight(weight)
        return font

    @classmethod
    def ui_font(cls, size: int = 10, weight: int = QFont.Normal) -> QFont:
        font = QFont(cls.ui(), size)
        font.setWeight(weight)
        return font


# ---------------------------------------------------------------------------
# Runtime-drawn assets
# ---------------------------------------------------------------------------

def _asset_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    candidates = [Path(base) / "kali-forge", Path(tempfile.gettempdir()) / "kali-forge-assets"]
    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return candidate
        except OSError:
            continue
    return Path(tempfile.gettempdir())


def _draw_check(path: Path) -> None:
    pix = QPixmap(32, 32)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor("#04141b"))
    pen.setWidthF(4.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.drawLine(8, 16, 13, 21)
    p.drawLine(13, 21, 24, 10)
    p.end()
    pix.save(str(path), "PNG")


def _draw_chevron(path: Path, color: str = Palette.TEXT_DIM, down: bool = True) -> None:
    pix = QPixmap(24, 16)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidthF(3.0)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    if down:
        p.drawLine(4, 4, 12, 12)
        p.drawLine(12, 12, 20, 4)
    else:
        p.drawLine(4, 12, 12, 4)
        p.drawLine(12, 4, 20, 12)
    p.end()
    pix.save(str(path), "PNG")


def _draw_triangle(path: Path, pointing_up: bool) -> None:
    pix = QPixmap(16, 12)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(Palette.TEXT_DIM))
    if pointing_up:
        p.drawPolygon(QPolygon([QPoint(1, 10), QPoint(8, 1), QPoint(15, 10)]))
    else:
        p.drawPolygon(QPolygon([QPoint(1, 2), QPoint(8, 11), QPoint(15, 2)]))
    p.end()
    pix.save(str(path), "PNG")


def _ensure_assets() -> dict:
    directory = _asset_dir()
    files = {
        "check": directory / "v2-check.png",
        "chevron": directory / "v2-chevron.png",
        "chevron_up": directory / "v2-chevron_up.png",
        "up": directory / "v2-arrow_up.png",
        "down": directory / "v2-arrow_down.png",
    }
    try:
        if not files["check"].exists():
            _draw_check(files["check"])
        if not files["chevron"].exists():
            _draw_chevron(files["chevron"], Palette.TEXT_DIM, True)
        if not files["chevron_up"].exists():
            _draw_chevron(files["chevron_up"], Palette.TEXT_DIM, False)
        if not files["up"].exists():
            _draw_triangle(files["up"], True)
        if not files["down"].exists():
            _draw_triangle(files["down"], False)
    except Exception:  # noqa: BLE001 - cosmetic only, never block startup
        return {k: "" for k in files}
    return {k: v.as_posix() for k, v in files.items()}


# ---------------------------------------------------------------------------
# Qt stylesheet
# ---------------------------------------------------------------------------

def build_stylesheet() -> str:
    p = Palette
    mono = Fonts.mono()
    ui = Fonts.ui()
    a = _ensure_assets()
    check_rule = f"image: url({a['check']});" if a["check"] else ""
    chevron_rule = f"image: url({a['chevron']});" if a["chevron"] else ""
    chevron_up_rule = f"image: url({a['chevron_up']});" if a["chevron_up"] else ""
    up_rule = f"image: url({a['up']});" if a["up"] else ""
    down_rule = f"image: url({a['down']});" if a["down"] else ""

    return f"""
* {{ outline: none; }}

QWidget {{
    background: transparent;
    color: {p.TEXT};
    font-family: "{ui}";
    font-size: 13px;
}}

QMainWindow, #root {{
    background: {p.BG};
}}

/* ---------- Top bar ---------- */
#titleBar {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #0b1226, stop:0.45 #0a1022, stop:1 #0b1329);
    border-bottom: 1px solid {p.BORDER};
}}
#brandTitle {{
    color: {p.TEXT};
    font-size: 18px;
    font-weight: 800;
    letter-spacing: 3px;
}}
#brandSub {{
    color: {p.TEXT_MUTE};
    font-size: 10px;
    letter-spacing: 1.1px;
    font-weight: 600;
}}
#statChip {{
    background: rgba(17, 26, 48, 0.85);
    border: 1px solid {p.BORDER_HI};
    border-radius: 13px;
    padding: 3px 12px;
    color: {p.TEXT_DIM};
    font-family: "{mono}";
    font-size: 11px;
    font-weight: 600;
}}
#commandKbd {{
    background: {p.SURFACE_2};
    border: 1px solid {p.BORDER_HI};
    border-radius: 5px;
    color: {p.TEXT_MUTE};
    font-family: "{mono}";
    font-size: 10px;
    padding: 2px 6px;
}}

/* ---------- Sidebar ---------- */
#sidebar {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #0c1428, stop:1 #090f1f);
    border-right: 1px solid {p.BORDER};
}}
#sidebarGroup {{
    color: {p.TEXT_MUTE};
    font-size: 9px;
    font-weight: 800;
    letter-spacing: 1.6px;
    padding: 11px 16px 4px 16px;
    background: transparent;
}}
QPushButton#navButton {{
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 0;
    color: {p.TEXT_DIM};
    text-align: left;
    padding: 7px 14px 7px 15px;
    font-size: 12px;
    font-weight: 500;
}}
QPushButton#navButton:hover {{
    background: rgba(25, 37, 71, 0.65);
    color: {p.TEXT};
}}
QPushButton#navButton:checked {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 rgba(0, 240, 200, 0.20), stop:0.6 rgba(0, 240, 200, 0.05), stop:1 transparent);
    border-left: 3px solid {p.ACCENT};
    color: {p.ACCENT};
    font-weight: 700;
}}
#sidebarFooter {{
    color: {p.TEXT_MUTE};
    font-size: 10px;
    padding: 10px 14px;
    border-top: 1px solid {p.BORDER};
}}

/* ---------- Content area ---------- */
#contentArea {{
    background: qradialgradient(cx:0.85, cy:0.02, radius:1.1, fx:0.85, fy:0.02,
        stop:0 rgba(124, 92, 255, 0.10), stop:0.45 rgba(6, 10, 21, 0), stop:1 rgba(6, 10, 21, 0)),
        {p.BG};
}}
#pageHeader {{
    color: {p.TEXT};
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 0.4px;
}}
#pageSubtitle {{
    color: {p.TEXT_DIM};
    font-size: 13px;
}}
#badge {{
    border-radius: 11px;
    padding: 4px 12px;
    font-family: "{mono}";
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.8px;
}}
#badge[tone="installed"] {{
    background: rgba(57, 217, 138, 0.14);
    color: {p.GREEN};
    border: 1px solid rgba(57, 217, 138, 0.45);
}}
#badge[tone="missing"] {{
    background: rgba(255, 180, 84, 0.12);
    color: {p.AMBER};
    border: 1px solid rgba(255, 180, 84, 0.45);
}}
#badge[tone="builtin"] {{
    background: rgba(77, 163, 255, 0.14);
    color: {p.BLUE};
    border: 1px solid rgba(77, 163, 255, 0.45);
}}
#badge[tone="stopped"] {{
    background: rgba(143, 163, 196, 0.10);
    color: {p.TEXT_DIM};
    border: 1px solid {p.BORDER_HI};
}}
#badge[tone="running"] {{
    background: rgba(0, 240, 200, 0.16);
    color: {p.ACCENT};
    border: 1px solid rgba(0, 240, 200, 0.55);
}}

/* ---------- Cards ---------- */
QFrame#card {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #0e1629, stop:1 #0a1122);
    border: 1px solid {p.BORDER};
    border-radius: 14px;
}}
QFrame#card:hover {{
    border: 1px solid {p.BORDER_HI};
}}
QFrame#card QLabel#cardTitle {{
    color: {p.TEXT};
    font-size: 14px;
    font-weight: 700;
}}
QFrame#card QLabel#cardHint {{
    color: {p.TEXT_MUTE};
    font-size: 12px;
}}
#sectionLabel {{
    color: {p.TEXT_MUTE};
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 1.5px;
}}

/* ---------- Inputs ---------- */
QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {{
    background: {p.BG_DEEP};
    border: 1px solid {p.BORDER};
    border-radius: 8px;
    padding: 8px 11px;
    color: {p.TEXT};
    selection-background-color: rgba(0, 240, 200, 0.35);
    selection-color: #ffffff;
    font-family: "{mono}";
    font-size: 12px;
}}
QLineEdit:hover, QPlainTextEdit:hover, QSpinBox:hover, QComboBox:hover {{
    border: 1px solid {p.BORDER_HI};
}}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border: 1px solid {p.ACCENT_DIM};
    background: #050a14;
}}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{
    color: {p.TEXT_MUTE};
    border-color: {p.BORDER};
}}
QLineEdit[invalid="true"] {{
    border: 1px solid {p.RED};
    background: rgba(255, 93, 115, 0.08);
}}
QComboBox {{
    padding-right: 28px;
}}
QComboBox::drop-down {{
    border: none;
    width: 26px;
}}
QComboBox::down-arrow {{
    {chevron_rule}
    width: 12px;
    height: 8px;
    margin-right: 8px;
}}
QComboBox QAbstractItemView {{
    background: {p.SURFACE_2};
    border: 1px solid {p.BORDER_HI};
    border-radius: 8px;
    color: {p.TEXT};
    selection-background-color: rgba(0, 240, 200, 0.22);
    selection-color: {p.ACCENT};
    outline: none;
    padding: 4px;
}}
QSpinBox {{
    padding-right: 20px;
    min-height: 20px;
}}
QSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 18px;
    border-left: 1px solid {p.BORDER};
    border-top-right-radius: 7px;
    background: {p.SURFACE_2};
}}
QSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 18px;
    border-left: 1px solid {p.BORDER};
    border-bottom-right-radius: 7px;
    background: {p.SURFACE_2};
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
    background: {p.SURFACE_3};
}}
QSpinBox::up-arrow {{
    {up_rule}
    width: 8px;
    height: 6px;
}}
QSpinBox::down-arrow {{
    {down_rule}
    width: 8px;
    height: 6px;
}}

/* ---------- Checkboxes ---------- */
QCheckBox {{
    color: {p.TEXT_DIM};
    spacing: 9px;
    padding: 2px 0;
    font-size: 12px;
}}
QCheckBox:hover {{
    color: {p.TEXT};
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 5px;
    border: 1px solid {p.BORDER_HI};
    background: {p.BG_DEEP};
}}
QCheckBox::indicator:hover {{
    border-color: {p.ACCENT_DIM};
}}
QCheckBox::indicator:checked {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2ef2d4, stop:1 #14b8d8);
    border-color: {p.ACCENT};
    {check_rule}
}}

/* ---------- Buttons ---------- */
QPushButton#primaryButton {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00f0c8, stop:1 #22b8ff);
    color: #03131a;
    border: none;
    border-radius: 9px;
    padding: 11px 24px;
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 0.7px;
}}
QPushButton#primaryButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #47ffe4, stop:1 #63ccff);
}}
QPushButton#primaryButton:pressed {{
    background: {p.ACCENT_DIM};
}}
QPushButton#primaryButton:disabled {{
    background: {p.SURFACE_3};
    color: {p.TEXT_MUTE};
}}
QPushButton#ghostButton {{
    background: {p.SURFACE_2};
    color: {p.TEXT_DIM};
    border: 1px solid {p.BORDER_HI};
    border-radius: 9px;
    padding: 9px 16px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#ghostButton:hover {{
    background: {p.SURFACE_3};
    color: {p.TEXT};
    border-color: {p.ACCENT_DIM};
}}
QPushButton#ghostButton:disabled {{
    color: {p.TEXT_MUTE};
    border-color: {p.BORDER};
}}
QPushButton#dangerButton {{
    background: rgba(255, 93, 115, 0.12);
    color: {p.RED};
    border: 1px solid rgba(255, 93, 115, 0.5);
    border-radius: 9px;
    padding: 9px 18px;
    font-size: 12px;
    font-weight: 800;
}}
QPushButton#dangerButton:hover {{
    background: {p.RED};
    color: #ffffff;
}}
QPushButton#dangerButton:disabled {{
    background: {p.SURFACE_2};
    color: {p.TEXT_MUTE};
    border-color: {p.BORDER};
}}
QPushButton#smallButton {{
    background: {p.SURFACE_2};
    color: {p.TEXT_DIM};
    border: 1px solid {p.BORDER};
    border-radius: 6px;
    padding: 5px 10px;
    font-family: "{mono}";
    font-size: 11px;
}}
QPushButton#smallButton:hover {{
    color: {p.ACCENT};
    border-color: {p.ACCENT_DIM};
}}

/* ---------- Command preview ---------- */
#commandPreview {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #040a14, stop:1 #06101c);
    border: 1px solid {p.BORDER_HI};
    border-radius: 10px;
    padding: 10px 12px;
}}
#commandPreview QLabel {{
    font-family: "{mono}";
    font-size: 12px;
    color: {p.ACCENT};
}}

/* ---------- Console ---------- */
QPlainTextEdit#console {{
    background: {p.BG_DEEP};
    border: 1px solid {p.BORDER};
    border-radius: 11px;
    padding: 10px 12px;
    color: #d3e4ff;
    font-family: "{mono}";
    font-size: 12px;
}}
#consoleFrame {{
    background: {p.BG_DEEP};
    border: 1px solid {p.BORDER};
    border-radius: 11px;
}}
#consoleHeader {{
    color: {p.TEXT_MUTE};
    font-family: "{mono}";
    font-size: 11px;
}}

/* ---------- Scrollbars ---------- */
QScrollBar:vertical {{
    background: transparent;
    width: 11px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {p.BORDER_HI};
    border-radius: 4px;
    min-height: 34px;
}}
QScrollBar::handle:vertical:hover {{
    background: {p.ACCENT_DIM};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 11px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {p.BORDER_HI};
    border-radius: 4px;
    min-width: 34px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {p.ACCENT_DIM};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

/* ---------- Scroll area ---------- */
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}

/* ---------- Tables ---------- */
QTableWidget {{
    background: {p.SURFACE};
    alternate-background-color: #0e1830;
    border: 1px solid {p.BORDER};
    border-radius: 10px;
    gridline-color: {p.BORDER};
    color: {p.TEXT};
    font-family: "{mono}";
    font-size: 12px;
    selection-background-color: rgba(0, 240, 200, 0.14);
}}
QHeaderView::section {{
    background: {p.SURFACE_2};
    color: {p.TEXT_DIM};
    border: none;
    border-bottom: 1px solid {p.BORDER};
    padding: 9px 10px;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 1.0px;
}}
QTableWidget::item {{
    padding: 6px 8px;
}}
QTableWidget::item:selected {{
    background: rgba(0, 240, 200, 0.16);
    color: {p.ACCENT};
}}

/* ---------- Misc ---------- */
#toast {{
    background: {p.SURFACE_2};
    border: 1px solid {p.BORDER_HI};
    border-radius: 10px;
    padding: 10px 16px;
    color: {p.TEXT};
    font-size: 12px;
    font-weight: 600;
}}
#infoBanner {{
    background: rgba(124, 92, 255, 0.10);
    border: 1px solid rgba(124, 92, 255, 0.40);
    border-radius: 10px;
    padding: 11px 14px;
    color: #d3cbff;
    font-size: 12px;
}}
#welcomeTitle {{
    color: {p.TEXT};
    font-size: 26px;
    font-weight: 800;
    letter-spacing: 0.5px;
}}
#welcomeSubtitle {{
    color: {p.TEXT_DIM};
    font-size: 13px;
}}
#welcomeEyebrow {{
    color: {p.ACCENT};
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 2.2px;
}}
QToolTip {{
    background: {p.SURFACE_2};
    color: {p.TEXT};
    border: 1px solid {p.BORDER_HI};
    padding: 5px 8px;
    font-size: 11px;
}}
QMessageBox {{
    background: {p.SURFACE};
}}
QMessageBox QLabel {{
    color: {p.TEXT};
}}
QSplitter::handle {{
    background: {p.BORDER};
}}
QSplitter::handle:horizontal {{
    width: 1px;
}}
QMenu {{
    background: {p.SURFACE_2};
    border: 1px solid {p.BORDER_HI};
    border-radius: 8px;
    padding: 6px;
    color: {p.TEXT};
}}
QMenu::item {{
    padding: 7px 18px;
    border-radius: 5px;
}}
QMenu::item:selected {{
    background: rgba(0, 240, 200, 0.18);
    color: {p.ACCENT};
}}
"""


def apply_theme(app: QApplication) -> None:
    """Apply palette, base fonts and stylesheet to *app*."""
    app.setStyle("Fusion")

    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(Palette.BG))
    pal.setColor(QPalette.WindowText, QColor(Palette.TEXT))
    pal.setColor(QPalette.Base, QColor(Palette.BG_DEEP))
    pal.setColor(QPalette.AlternateBase, QColor(Palette.SURFACE_2))
    pal.setColor(QPalette.Text, QColor(Palette.TEXT))
    pal.setColor(QPalette.Button, QColor(Palette.SURFACE_2))
    pal.setColor(QPalette.ButtonText, QColor(Palette.TEXT))
    pal.setColor(QPalette.Highlight, QColor(Palette.ACCENT))
    pal.setColor(QPalette.HighlightedText, QColor("#03131a"))
    pal.setColor(QPalette.ToolTipBase, QColor(Palette.SURFACE_2))
    pal.setColor(QPalette.ToolTipText, QColor(Palette.TEXT))
    pal.setColor(QPalette.PlaceholderText, QColor(Palette.TEXT_MUTE))
    app.setPalette(pal)

    app.setFont(Fonts.ui_font(10))
    app.setStyleSheet(build_stylesheet())
