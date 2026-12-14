"""Dark "obsidian" theme for Kali Forge.

Everything visual lives here: palette, Qt stylesheet and small helpers used by
the widget layer. Keeping it in one place means the look can be re-skinned
without touching functional code.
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

    BG = "#070b14"          # window background (near-black navy)
    BG_DEEP = "#04070d"     # console background
    SURFACE = "#0d1424"     # cards / panels
    SURFACE_2 = "#111a2e"   # elevated controls
    SURFACE_3 = "#18233d"   # hover / selected
    BORDER = "#1f2d4a"      # hairline borders
    BORDER_HI = "#2b3f69"

    TEXT = "#e6edf7"
    TEXT_DIM = "#8fa3c4"
    TEXT_MUTE = "#5f7396"

    ACCENT = "#00f0c8"      # primary teal
    ACCENT_DIM = "#00a38a"
    ACCENT_2 = "#7c5cff"    # violet secondary
    BLUE = "#4da3ff"
    GREEN = "#39d98a"
    AMBER = "#ffb454"
    RED = "#ff5d73"
    MAGENTA = "#ff4fa3"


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
# Runtime-drawn assets (checkmark / chevron)
# ---------------------------------------------------------------------------

def _asset_dir() -> Path:
    """Directory for tiny generated glyph PNGs referenced from QSS."""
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
    """A dark checkmark drawn on transparent background (for checked boxes)."""
    pix = QPixmap(16, 16)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor("#04141b"))
    pen.setWidthF(2.4)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.drawLine(4, 8, 7, 11)
    painter.drawLine(7, 11, 12, 5)
    painter.end()
    pix.save(str(path), "PNG")


def _draw_chevron(path: Path) -> None:
    """A small downward chevron for combo boxes."""
    pix = QPixmap(12, 8)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(Palette.TEXT_DIM))
    pen.setWidthF(1.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.drawLine(2, 2, 6, 6)
    painter.drawLine(6, 6, 10, 2)
    painter.end()
    pix.save(str(path), "PNG")


def _draw_triangle(path: Path, pointing_up: bool) -> None:
    """Small filled triangle for spin box arrows."""
    pix = QPixmap(8, 6)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(Palette.TEXT_DIM))
    if pointing_up:
        points = QPolygon([QPoint(0, 5), QPoint(4, 0), QPoint(7, 5)])
    else:
        points = QPolygon([QPoint(0, 0), QPoint(4, 5), QPoint(7, 0)])
    painter.drawPolygon(points)
    painter.end()
    pix.save(str(path), "PNG")


def _ensure_assets() -> tuple:
    """Create the glyph PNGs once and return (check, chevron, up, down)."""
    directory = _asset_dir()
    check = directory / "check.png"
    chevron = directory / "chevron.png"
    up = directory / "arrow_up.png"
    down = directory / "arrow_down.png"
    try:
        if not check.exists():
            _draw_check(check)
        if not chevron.exists():
            _draw_chevron(chevron)
        if not up.exists():
            _draw_triangle(up, True)
        if not down.exists():
            _draw_triangle(down, False)
    except Exception:  # noqa: BLE001 - assets are cosmetic; never block startup
        return "", "", "", ""
    return check.as_posix(), chevron.as_posix(), up.as_posix(), down.as_posix()


# ---------------------------------------------------------------------------
# Qt stylesheet
# ---------------------------------------------------------------------------

def build_stylesheet() -> str:
    p = Palette
    mono = Fonts.mono()
    ui = Fonts.ui()
    check_path, chevron_path, up_path, down_path = _ensure_assets()
    check_rule = f"image: url({check_path});" if check_path else ""
    chevron_rule = f"image: url({chevron_path});" if chevron_path else ""
    up_rule = f"image: url({up_path});" if up_path else ""
    down_rule = f"image: url({down_path});" if down_path else ""
    return f"""
* {{
    outline: none;
}}

QWidget {{
    background: transparent;
    color: {p.TEXT};
    font-family: "{ui}";
    font-size: 13px;
}}

QMainWindow, #root {{
    background: {p.BG};
}}

/* ---------- Title bar ---------- */
#titleBar {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #0a1020, stop:0.55 #0c1326, stop:1 #0a1224);
    border-bottom: 1px solid {p.BORDER};
}}
#brandMark {{
    color: {p.ACCENT};
    font-size: 20px;
}}
#brandTitle {{
    color: {p.TEXT};
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 1px;
}}
#brandSub {{
    color: {p.TEXT_MUTE};
    font-size: 11px;
    letter-spacing: 0.5px;
}}
#statChip {{
    background: {p.SURFACE};
    border: 1px solid {p.BORDER};
    border-radius: 11px;
    padding: 3px 10px;
    color: {p.TEXT_DIM};
    font-family: "{mono}";
    font-size: 11px;
}}
#windowButton {{
    background: transparent;
    border: none;
    border-radius: 6px;
    color: {p.TEXT_DIM};
    font-size: 14px;
    padding: 4px 10px;
}}
#windowButton:hover {{
    background: {p.SURFACE_3};
    color: {p.TEXT};
}}
#windowButtonClose:hover {{
    background: {p.RED};
    color: #ffffff;
}}

/* ---------- Sidebar ---------- */
#sidebar {{
    background: {p.SURFACE};
    border-right: 1px solid {p.BORDER};
}}
#sidebarTitle {{
    color: {p.TEXT_MUTE};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.5px;
    padding: 4px 14px;
}}
QPushButton#navButton {{
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 0;
    color: {p.TEXT_DIM};
    text-align: left;
    padding: 10px 14px 10px 13px;
    font-size: 13px;
    font-weight: 500;
}}
QPushButton#navButton:hover {{
    background: {p.SURFACE_2};
    color: {p.TEXT};
}}
QPushButton#navButton:checked {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 rgba(0, 240, 200, 0.16), stop:1 rgba(0, 240, 200, 0.02));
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
    background: {p.BG};
}}
#pageHeader {{
    color: {p.TEXT};
    font-size: 21px;
    font-weight: 700;
    letter-spacing: 0.3px;
}}
#pageSubtitle {{
    color: {p.TEXT_DIM};
    font-size: 13px;
}}
#badge {{
    border-radius: 10px;
    padding: 3px 11px;
    font-family: "{mono}";
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.6px;
}}
#badge[tone="installed"] {{
    background: rgba(57, 217, 138, 0.14);
    color: {p.GREEN};
    border: 1px solid rgba(57, 217, 138, 0.35);
}}
#badge[tone="missing"] {{
    background: rgba(255, 180, 84, 0.12);
    color: {p.AMBER};
    border: 1px solid rgba(255, 180, 84, 0.35);
}}
#badge[tone="builtin"] {{
    background: rgba(77, 163, 255, 0.13);
    color: {p.BLUE};
    border: 1px solid rgba(77, 163, 255, 0.35);
}}
#badge[tone="stopped"] {{
    background: rgba(143, 163, 196, 0.10);
    color: {p.TEXT_DIM};
    border: 1px solid {p.BORDER_HI};
}}
#badge[tone="running"] {{
    background: rgba(0, 240, 200, 0.14);
    color: {p.ACCENT};
    border: 1px solid rgba(0, 240, 200, 0.45);
}}

/* ---------- Cards ---------- */
QFrame#card {{
    background: {p.SURFACE};
    border: 1px solid {p.BORDER};
    border-radius: 12px;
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
    font-weight: 700;
    letter-spacing: 1.3px;
}}

/* ---------- Inputs ---------- */
QLineEdit, QPlainTextEdit, QSpinBox, QComboBox {{
    background: {p.BG_DEEP};
    border: 1px solid {p.BORDER};
    border-radius: 7px;
    padding: 7px 10px;
    color: {p.TEXT};
    selection-background-color: rgba(0, 240, 200, 0.35);
    selection-color: #ffffff;
    font-family: "{mono}";
    font-size: 12px;
}}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border: 1px solid {p.ACCENT_DIM};
    background: #050a12;
}}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{
    color: {p.TEXT_MUTE};
    border-color: {p.BORDER};
}}
QLineEdit[invalid="true"] {{
    border: 1px solid {p.RED};
    background: rgba(255, 93, 115, 0.07);
}}
QComboBox {{
    padding-right: 26px;
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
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
    border-radius: 6px;
    color: {p.TEXT};
    selection-background-color: rgba(0, 240, 200, 0.20);
    selection-color: {p.ACCENT};
    outline: none;
    padding: 4px;
}}
QSpinBox {{
    padding-right: 18px;
    min-height: 20px;
}}
QSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 18px;
    border-left: 1px solid {p.BORDER};
    border-top-right-radius: 6px;
    background: {p.SURFACE_2};
}}
QSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 18px;
    border-left: 1px solid {p.BORDER};
    border-bottom-right-radius: 6px;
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
    spacing: 8px;
    padding: 2px 0;
    font-size: 12px;
}}
QCheckBox:hover {{
    color: {p.TEXT};
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid {p.BORDER_HI};
    background: {p.BG_DEEP};
}}
QCheckBox::indicator:hover {{
    border-color: {p.ACCENT_DIM};
}}
QCheckBox::indicator:checked {{
    background: {p.ACCENT};
    border-color: {p.ACCENT};
    {check_rule}
}}

/* ---------- Buttons ---------- */
QPushButton#primaryButton {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {p.ACCENT}, stop:1 #26c9ff);
    color: #03131a;
    border: none;
    border-radius: 8px;
    padding: 11px 22px;
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 0.6px;
}}
QPushButton#primaryButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #3cffe1, stop:1 #5cd6ff);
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
    border-radius: 8px;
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
    border: 1px solid rgba(255, 93, 115, 0.45);
    border-radius: 8px;
    padding: 9px 16px;
    font-size: 12px;
    font-weight: 700;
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
    background: {p.BG_DEEP};
    border: 1px solid {p.BORDER};
    border-radius: 9px;
    padding: 10px 12px;
    color: {p.ACCENT};
    font-family: "{mono}";
    font-size: 12px;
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
    border-radius: 10px;
    padding: 10px 12px;
    color: #cfe3ff;
    font-family: "{mono}";
    font-size: 12px;
    line-height: 1.35;
}}
#consoleHeader {{
    color: {p.TEXT_MUTE};
    font-family: "{mono}";
    font-size: 11px;
}}

/* ---------- Scrollbars ---------- */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {p.BORDER_HI};
    border-radius: 4px;
    min-height: 30px;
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
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {p.BORDER_HI};
    border-radius: 4px;
    min-width: 30px;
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
    alternate-background-color: {p.SURFACE_2};
    border: 1px solid {p.BORDER};
    border-radius: 9px;
    gridline-color: {p.BORDER};
    color: {p.TEXT};
    font-family: "{mono}";
    font-size: 12px;
}}
QHeaderView::section {{
    background: {p.SURFACE_2};
    color: {p.TEXT_DIM};
    border: none;
    border-bottom: 1px solid {p.BORDER};
    padding: 8px 10px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.8px;
}}
QTableWidget::item {{
    padding: 6px 8px;
}}
QTableWidget::item:selected {{
    background: rgba(0, 240, 200, 0.15);
    color: {p.ACCENT};
}}

/* ---------- Misc ---------- */
#toast {{
    background: {p.SURFACE_2};
    border: 1px solid {p.BORDER_HI};
    border-radius: 8px;
    padding: 10px 14px;
    color: {p.TEXT};
    font-size: 12px;
}}
#infoBanner {{
    background: rgba(124, 92, 255, 0.10);
    border: 1px solid rgba(124, 92, 255, 0.35);
    border-radius: 9px;
    padding: 10px 14px;
    color: #cfc6ff;
    font-size: 12px;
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
