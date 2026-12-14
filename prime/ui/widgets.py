"""Widget layer for Kali Forge Prime.

Extends the shared kaligui primitives with Prime-specific chrome:
  * ``StatChip``       – compact icon + value pill for the top bar
  * ``InfoBanner``     – tinted inline notice with an icon and optional action
  * ``ScopeBanner``    – live scope/authorization status strip
  * ``Toast``          – dark floating notification
  * ``NavSidebar``     – grouped navigation rail with badge counts
  * ``PrimeTopBar``    – brand + command palette + live workspace chips
  * ``Page``           – base class for Prime pages (header + scoped scroll body)
  * ``Bus``            – Qt-signal bridge for engine callbacks into the GUI thread
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from PyQt5.QtCore import QEvent, QObject, QPoint, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QFontMetrics, QTextCharFormat, QTextCursor
from PyQt5.QtWidgets import (
    QApplication, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from kaligui.ui.widgets import Card, Console, PageHeader, SectionLabel, make_button, repolish

from ..icons import icon as icon_for
from ..icons import pixmap
from ..theme import Fonts, Palette


# ---------------------------------------------------------------------------
# Thread bridge
# ---------------------------------------------------------------------------

class Bus(QObject):
    """Queued Qt signals used to hop from engine threads onto the GUI thread."""

    log_line = pyqtSignal(str)
    pipeline_done = pyqtSignal(object)
    pipeline_failed = pyqtSignal(str)
    generic_done = pyqtSignal(str, object)
    generic_failed = pyqtSignal(str, str)


# ---------------------------------------------------------------------------
# Small pieces
# ---------------------------------------------------------------------------

def tint(color: str, alpha: int) -> str:
    c = QColor(color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha})"


def glyph_label(name: str, color: str = Palette.ACCENT, size: int = 16, box: int = 28,
                radius: int = 8, alpha: int = 30) -> QLabel:
    """A small rounded icon chip."""
    label = QLabel()
    label.setFixedSize(box, box)
    label.setAlignment(Qt.AlignCenter)
    label.setStyleSheet(f"background: {tint(color, alpha)}; border-radius: {radius}px;")
    label.setPixmap(pixmap(name, color, size, 2, 2.0))
    return label


class StatChip(QPushButton):
    """Top-bar metric chip with an inline icon."""

    def __init__(self, icon_name: str, text: str = "", color: str = Palette.ACCENT, parent=None) -> None:
        super().__init__(text, parent)
        self._icon = icon_name
        self._color = ""
        self.setObjectName("statChip")
        self.setFixedHeight(28)
        self.setCursor(Qt.ArrowCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setIconSize(QSize(14, 14))
        self.set_value(text, color)

    def _apply_color(self, color: str) -> None:
        c = QColor(color)
        self.setStyleSheet(
            f"QPushButton#statChip {{ background: rgba({c.red()},{c.green()},{c.blue()},22);"
            f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},120);"
            " border-radius: 13px; padding: 3px 12px;"
            f" color: {color}; font-family: '{Fonts.mono()}'; font-size: 11px; font-weight: 700; }}"
            f"QPushButton#statChip:hover {{ border-color: {color}; }}"
        )

    def set_value(self, text: str, color: Optional[str] = None) -> None:
        new_text = "  " + text
        if new_text != self.text():
            self.setText(new_text)
        if color and color != self._color:
            self._color = color
            self._apply_color(color)
            self.setIcon(icon_for(self._icon, color, 14))


class InfoBanner(QFrame):
    """Tinted inline notice with icon, text and optional action button."""

    action_clicked = pyqtSignal()

    def __init__(self, text: str = "", tone: str = "violet", icon_name: str = "warning",
                 action_text: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("infoBanner")
        self._tone = tone
        self._icon_name = icon_name
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(14, 11, 14, 11)
        self._layout.setSpacing(11)
        self._icon = QLabel()
        self._icon.setFixedSize(20, 20)
        self._icon.setAlignment(Qt.AlignCenter)
        self._layout.addWidget(self._icon, 0, Qt.AlignTop)
        self._label = QLabel(text)
        self._label.setWordWrap(True)
        self._label.setStyleSheet("font-size: 12px;")
        self._layout.addWidget(self._label, 1)
        self._action = None
        if action_text:
            self._action = make_button(action_text, "smallButton")
            self._action.setFixedHeight(28)
            self._action.clicked.connect(self.action_clicked.emit)
            self._layout.addWidget(self._action, 0, Qt.AlignVCenter)
        self.set_tone(tone, icon_name)

    def set_tone(self, tone: str, icon_name: Optional[str] = None) -> None:
        palette = {
            "violet": (Palette.ACCENT_2, "#d3cbff", "rgba(124, 92, 255, 0.10)", "rgba(124, 92, 255, 0.40)"),
            "warn": (Palette.AMBER, "#ffe2b8", "rgba(255, 180, 84, 0.10)", "rgba(255, 180, 84, 0.42)"),
            "info": (Palette.BLUE, "#cfe6ff", "rgba(77, 163, 255, 0.10)", "rgba(77, 163, 255, 0.40)"),
            "ok": (Palette.GREEN, "#c4f5dc", "rgba(57, 217, 138, 0.10)", "rgba(57, 217, 138, 0.40)"),
            "bad": (Palette.RED, "#ffd0d8", "rgba(255, 93, 115, 0.10)", "rgba(255, 93, 115, 0.42)"),
        }
        accent, text_color, bg, border = palette.get(tone, palette["info"])
        self._tone = tone
        if icon_name:
            self._icon_name = icon_name
        self._icon.setPixmap(pixmap(self._icon_name, accent, 18, 2, 2.0))
        self.setStyleSheet(
            f"QFrame#infoBanner {{ background: {bg}; border: 1px solid {border}; border-radius: 10px; }}"
            "QFrame#infoBanner QLabel { background: transparent; border: none; }"
        )
        self._label.setStyleSheet(f"color: {text_color}; font-size: 12px; background: transparent;")

    def set_text(self, text: str) -> None:
        self._label.setText(text)

    def set_action_text(self, text: str) -> None:
        if self._action is not None:
            self._action.setText(text)


class Toast(QLabel):
    """Floating notification anchored to the bottom-centre of a parent."""

    def __init__(self, parent: QWidget, text: str, tone: str = "info", duration_ms: int = 2800) -> None:
        super().__init__(text, parent)
        self.setObjectName("toast")
        colors = {"info": Palette.ACCENT, "success": Palette.GREEN, "warn": Palette.AMBER, "error": Palette.RED}
        color = colors.get(tone, Palette.ACCENT)
        c = QColor(color)
        self.setStyleSheet(
            "background: #101a30;"
            f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},160);"
            " border-radius: 10px; padding: 10px 18px;"
            f" color: {color}; font-size: 12px; font-weight: 700;"
        )
        self.setAlignment(Qt.AlignCenter)
        self.adjustSize()
        effect = QGraphicsDropShadowEffect(self)
        effect.setBlurRadius(36)
        effect.setOffset(0, 10)
        effect.setColor(QColor(0, 0, 0, 190))
        self.setGraphicsEffect(effect)
        self._reposition()
        parent.installEventFilter(self)
        self.show()
        self.raise_()
        QTimer.singleShot(duration_ms, self.deleteLater)

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.move(max(12, (parent.width() - self.width()) // 2), parent.height() - self.height() - 26)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Resize:
            self._reposition()
        return False


def show_toast(parent: QWidget, text: str, tone: str = "info") -> None:
    Toast(parent.window() if parent is not None and parent.window() is not None else parent, text, tone)


# ---------------------------------------------------------------------------
# Top bar
# ---------------------------------------------------------------------------

class BrandMark(QWidget):
    def __init__(self, size: int = 40, parent=None) -> None:
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:  # noqa: N802
        from PyQt5.QtGui import QPainter

        from ..icons import logo_pixmap

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(0, 0, logo_pixmap(self._size, 2))
        p.end()


class PrimeTopBar(QWidget):
    """Brand + command palette + live workspace chips."""

    command_submitted = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("titleBar")
        self.setFixedHeight(68)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 0, 18, 0)
        layout.setSpacing(13)

        layout.addWidget(BrandMark(40))
        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        title = QLabel("KALI FORGE")
        title.setObjectName("brandTitle")
        subtitle = QLabel("P R I M E   ·   S E C U R I T Y   O P E R A T I O N S")
        subtitle.setObjectName("brandSub")
        brand_col.addWidget(title)
        brand_col.addWidget(subtitle)
        layout.addLayout(brand_col)

        layout.addStretch(1)

        bar = QFrame()
        bar.setObjectName("commandBox")
        bar.setFixedHeight(34)
        bar.setStyleSheet(
            f"QFrame#commandBox {{ background: {Palette.BG_DEEP};"
            f" border: 1px solid {Palette.BORDER_HI}; border-radius: 9px; }}"
        )
        bar_row = QHBoxLayout(bar)
        bar_row.setContentsMargins(10, 0, 6, 0)
        bar_row.setSpacing(7)
        search_icon = QLabel()
        search_icon.setPixmap(pixmap("search", Palette.TEXT_MUTE, 14, 2, 2.0))
        search_icon.setFixedSize(14, 14)
        bar_row.addWidget(search_icon)
        self.command_input = QLineEdit()
        self.command_input.setObjectName("commandBarInline")
        self.command_input.setStyleSheet(
            "QLineEdit#commandBarInline { background: transparent; border: none;"
            f" padding: 0; color: {Palette.TEXT}; font-family: '{Fonts.mono()}'; font-size: 12px; }}"
        )
        self.command_input.setPlaceholderText("Jump to a page or action…")
        self.command_input.setFixedWidth(240)
        self.command_input.returnPressed.connect(self._submit)
        bar_row.addWidget(self.command_input)
        kbd = QLabel("Ctrl K")
        kbd.setObjectName("commandKbd")
        kbd.setAlignment(Qt.AlignCenter)
        bar_row.addWidget(kbd)
        layout.addWidget(bar)

        self.ws_chip = StatChip("engagement", "NO SCOPE", Palette.TEXT_DIM)
        self.find_chip = StatChip("findings", "0 FINDINGS", Palette.GREEN)
        self.asset_chip = StatChip("graph", "0 ASSETS", Palette.BLUE)
        self.clock_chip = StatChip("clock", "--:--:--", Palette.TEXT_DIM)
        for chip in (self.ws_chip, self.find_chip, self.asset_chip, self.clock_chip):
            layout.addWidget(chip, 0, Qt.AlignVCenter)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def _submit(self) -> None:
        text = self.command_input.text().strip()
        if text:
            self.command_submitted.emit(text)
            self.command_input.clear()

    def _tick(self) -> None:
        from datetime import datetime

        self.clock_chip.setText("  " + datetime.now().strftime("%H:%M:%S"))

    def refresh(self, state) -> None:
        if state.scope.is_empty():
            self.ws_chip.set_value("NO SCOPE", Palette.AMBER)
        elif not state.authorized:
            self.ws_chip.set_value("NOT AUTHORIZED", Palette.AMBER)
        else:
            self.ws_chip.set_value(state.name.upper()[:22], Palette.GREEN)

        counts = state.severity_counts()
        total = len(state.findings)
        worst = "critical" if counts["critical"] else "high" if counts["high"] else (
            "medium" if counts["medium"] else "low" if counts["low"] else None)
        color = Palette.SEVERITY[worst] if worst else Palette.GREEN
        self.find_chip.set_value(f"{total} FINDING{'S' if total != 1 else ''}", color)

        n_assets = len(state.assets)
        self.asset_chip.set_value(f"{n_assets} ASSET{'S' if n_assets != 1 else ''}", Palette.BLUE)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

class NavSidebar(QWidget):
    navigate = pyqtSignal(str)

    def __init__(self, groups: Sequence[Tuple[str, Sequence[Tuple[str, str, str]]]], parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(224)
        self._buttons: Dict[str, QPushButton] = {}
        self._badges: Dict[str, QLabel] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 12, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent;")
        holder = QWidget()
        holder.setStyleSheet("background: transparent;")
        col = QVBoxLayout(holder)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)

        for group_title, entries in groups:
            label = QLabel(group_title.upper())
            label.setObjectName("sidebarGroup")
            col.addWidget(label)
            for key, text, icon_name in entries:
                button = QPushButton(f"  {text}")
                button.setObjectName("navButton")
                button.setCheckable(True)
                button.setAutoExclusive(True)
                button.setCursor(Qt.PointingHandCursor)
                button.setIcon(icon_for(icon_name, Palette.TEXT_DIM, 18, Palette.ACCENT, 1.9))
                button.setIconSize(QSize(18, 18))
                button.setFixedHeight(37)
                button.clicked.connect(lambda _c=False, k=key: self.navigate.emit(k))
                col.addWidget(button)
                self._buttons[key] = button

        col.addStretch(1)
        scroll.setWidget(holder)
        outer.addWidget(scroll, 1)

        footer = QLabel("PRIME v1.0 · scope-gated by design")
        footer.setObjectName("sidebarFooter")
        footer.setAlignment(Qt.AlignCenter)
        footer.setWordWrap(True)
        outer.addWidget(footer)

    def select(self, key: str) -> None:
        button = self._buttons.get(key)
        if button is not None:
            button.setChecked(True)

    def button(self, key: str) -> Optional[QPushButton]:
        return self._buttons.get(key)


# ---------------------------------------------------------------------------
# Page base
# ---------------------------------------------------------------------------

class Page(QWidget):
    """Common chrome for Prime pages: page header + scrollable body."""

    key = "page"
    page_title = "Page"
    page_icon = "dashboard"
    page_accent = Palette.ACCENT

    def __init__(self, state, bus: Optional[Bus] = None, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.bus = bus
        self._built = False

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(14)

        self.header = PageHeader(self.page_title, "", icon_name=self.page_icon, accent=self.page_accent)
        root.addWidget(self.header)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._holder = QWidget()
        self.body = QVBoxLayout(self._holder)
        self.body.setContentsMargins(0, 0, 8, 12)
        self.body.setSpacing(14)
        self._scroll.setWidget(self._holder)
        root.addWidget(self._scroll, 1)

        self.state.changed.connect(self._on_state_changed)
        self._build()

    # subclasses override
    def build(self) -> None:  # pragma: no cover - overridden
        pass

    def refresh(self) -> None:  # pragma: no cover - overridden
        pass

    def _build(self) -> None:
        self._built = True
        self.build()
        self.refresh()

    def _on_state_changed(self) -> None:
        if self._built and (self.isVisible() or not self.window().isVisible()):
            self.refresh()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self._built:
            self.refresh()

    def set_subtitle(self, text: str) -> None:
        self.header.findChild(QLabel, "pageSubtitle").setText(text)

    def clear_body(self) -> None:
        """Remove all widgets from the body (used by pages that re-render rows)."""
        while self.body.count():
            item = self.body.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())
            elif item.spacerItem() is not None:
                pass

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())


def elide(text: str, width: int, font: Optional[QFont] = None) -> str:
    metrics = QFontMetrics(font or Fonts.ui_font(10))
    return metrics.elidedText(text, Qt.ElideRight, max(20, width))


def severity_color(severity: str) -> str:
    return Palette.SEVERITY.get(severity, Palette.TEXT_DIM)


def severity_pill(severity: str, parent=None) -> QLabel:
    color = severity_color(severity)
    c = QColor(color)
    label = QLabel(severity.upper(), parent)
    label.setAlignment(Qt.AlignCenter)
    label.setFixedHeight(22)
    label.setStyleSheet(
        f"color: {color}; background: rgba({c.red()},{c.green()},{c.blue()},30);"
        f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},130);"
        f" border-radius: 10px; padding: 2px 10px; font-size: 10px; font-weight: 800;"
        f" letter-spacing: 0.8px;"
    )
    label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return label


def status_pill(status: str, parent=None) -> QLabel:
    colors = {
        "open": Palette.RED, "triaged": Palette.AMBER, "fixed": Palette.GREEN, "accepted": Palette.BLUE,
    }
    color = colors.get(status, Palette.TEXT_DIM)
    c = QColor(color)
    label = QLabel(status.upper(), parent)
    label.setAlignment(Qt.AlignCenter)
    label.setFixedHeight(22)
    label.setStyleSheet(
        f"color: {color}; background: rgba({c.red()},{c.green()},{c.blue()},22);"
        f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},110);"
        " border-radius: 10px; padding: 2px 10px; font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
    )
    label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return label
