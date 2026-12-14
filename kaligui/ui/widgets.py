"""Reusable widget layer for Kali Forge.

Provides the styled primitives every page is assembled from: cards, badges,
the ANSI-aware console, the command preview, form helpers, and the navigation
chrome (top bar with command palette + sidebar with vector icons).
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Sequence, Tuple

from PyQt5.QtCore import QEvent, QPoint, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QGraphicsDropShadowEffect, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QScrollArea,
    QSizePolicy, QSpinBox, QVBoxLayout, QWidget,
)

from ..core.runner import AnsiParser
from ..icons import icon as icon_for
from ..icons import pixmap
from ..theme import Fonts, Palette


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def repolish(widget: QWidget) -> None:
    """Re-evaluate stylesheet rules after a dynamic property changed."""
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


def hline() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background: {Palette.BORDER};")
    return line


def add_shadow(widget: QWidget, blur: int = 26, y: int = 8, alpha: int = 120) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, y)
    effect.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(effect)


# ---------------------------------------------------------------------------
# Badges & headings
# ---------------------------------------------------------------------------

class Badge(QLabel):
    """Small pill-shaped status indicator."""

    def __init__(self, text: str = "", tone: str = "stopped", parent=None) -> None:
        super().__init__(text, parent)
        self.setObjectName("badge")
        self.setProperty("tone", tone)
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

    def set_state(self, text: str, tone: str) -> None:
        self.setText(text)
        self.setProperty("tone", tone)
        repolish(self)


class PageHeader(QWidget):
    """Icon chip + title + subtitle + status badge shown atop every page."""

    def __init__(self, title: str, subtitle: str, icon_name: str = "dashboard",
                 accent: str = Palette.ACCENT, parent=None) -> None:
        super().__init__(parent)
        self._accent = accent
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        # icon chip
        chip = QLabel()
        chip.setFixedSize(46, 46)
        c = QColor(accent)
        chip.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            f" stop:0 rgba({c.red()},{c.green()},{c.blue()},58),"
            f" stop:1 rgba({c.red()},{c.green()},{c.blue()},14));"
            f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},120);"
            " border-radius: 13px;"
        )
        chip.setAlignment(Qt.AlignCenter)
        chip.setPixmap(pixmap(icon_name, accent, 24, 2, 1.9))
        outer.addWidget(chip, 0, Qt.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("pageHeader")
        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("pageSubtitle")
        subtitle_label.setWordWrap(True)
        text_col.addWidget(title_label)
        text_col.addWidget(subtitle_label)

        outer.addLayout(text_col, 1)
        self.badge = Badge("")
        outer.addWidget(self.badge, 0, Qt.AlignTop)

    def set_badge(self, text: str, tone: str) -> None:
        self.badge.set_state(text, tone)


class SectionLabel(QLabel):
    def __init__(self, text: str, parent=None) -> None:
        super().__init__(text.upper(), parent)
        self.setObjectName("sectionLabel")


# ---------------------------------------------------------------------------
# Card
# ---------------------------------------------------------------------------

class Card(QFrame):
    """Rounded gradient surface with an optional heading and hint."""

    def __init__(self, title: str = "", hint: str = "", icon_name: str = "",
                 accent: str = Palette.ACCENT, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(18, 16, 18, 18)
        self._outer.setSpacing(12)

        if title:
            header = QHBoxLayout()
            header.setSpacing(10)
            if icon_name:
                glyph = QLabel()
                glyph.setFixedSize(28, 28)
                c = QColor(accent)
                glyph.setStyleSheet(
                    f"background: rgba({c.red()},{c.green()},{c.blue()},30);"
                    "border-radius: 8px;"
                )
                glyph.setAlignment(Qt.AlignCenter)
                glyph.setPixmap(pixmap(icon_name, accent, 16, 2, 2.0))
                header.addWidget(glyph)
            title_label = QLabel(title)
            title_label.setObjectName("cardTitle")
            header.addWidget(title_label)
            header.addStretch(1)
            self._outer.addLayout(header)
        if hint:
            hint_label = QLabel(hint)
            hint_label.setObjectName("cardHint")
            hint_label.setWordWrap(True)
            self._outer.addWidget(hint_label)

        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        self._outer.addLayout(self.body)

    def add_header_widget(self, widget: QWidget) -> None:
        first = self._outer.itemAt(0)
        if first is not None and first.layout() is not None:
            first.layout().addWidget(widget)


# ---------------------------------------------------------------------------
# Console
# ---------------------------------------------------------------------------

class Console(QPlainTextEdit):
    """Read-only ANSI-coloured output console."""

    MAX_BLOCKS = 24000

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("console")
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.setMaximumBlockCount(self.MAX_BLOCKS)
        self.setFont(Fonts.mono_font(10))
        self._parser = AnsiParser()
        self._plain = []
        self._pending_raw = ""

    def write_output(self, text: str) -> None:
        """Append streamed text, interpreting ANSI escapes."""
        self._pending_raw += text
        while "\n" in self._pending_raw:
            line, self._pending_raw = self._pending_raw.split("\n", 1)
            self._plain.append(line)

        bar = self.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - 4

        runs = self._parser.feed(text)
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        for chunk, style in runs:
            fmt = QTextCharFormat()
            if "fg" in style:
                fmt.setForeground(QColor(style["fg"]))
            if style.get("bold"):
                fmt.setFontWeight(QFont.Bold)
            cursor.insertText(chunk, fmt)
        if at_bottom:
            bar.setValue(bar.maximum())
        self.setTextCursor(cursor)

    def write_line(self, text: str = "") -> None:
        self.write_output(text + "\n")

    def info(self, message: str) -> None:
        self.write_output(f"\x1b[90m[·] {message}\x1b[0m\n")

    def success(self, message: str) -> None:
        self.write_output(f"\x1b[32m[✓] {message}\x1b[0m\n")

    def warn(self, message: str) -> None:
        self.write_output(f"\x1b[33m[!] {message}\x1b[0m\n")

    def error(self, message: str) -> None:
        self.write_output(f"\x1b[31m[✗] {message}\x1b[0m\n")

    def rule(self, label: str = "") -> None:
        if label:
            line = f"── {label} " + "─" * max(4, 76 - len(label))
        else:
            line = "─" * 80
        self.write_output(f"\x1b[36m{line}\x1b[0m\n")

    def clear_output(self) -> None:
        self.clear()
        self._parser.reset()
        self._plain.clear()
        self._pending_raw = ""

    def plain_text(self) -> str:
        """Console content with ANSI escapes stripped (for copy/logs)."""
        text = "\n".join(self._plain)
        if self._pending_raw:
            text += ("\n" if text else "") + self._pending_raw
        text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)
        text = re.sub(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)", "", text)
        return text.replace("\x1b", "")


# ---------------------------------------------------------------------------
# Command preview
# ---------------------------------------------------------------------------

class CommandPreview(QFrame):
    """Monospace command bar with an icon copy button."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("commandPreview")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 8, 8)
        layout.setSpacing(10)

        prompt = pixmap("terminal", Palette.ACCENT_DIM, 16, 2, 2.0)
        icon_label = QLabel()
        icon_label.setPixmap(prompt)
        icon_label.setFixedSize(16, 16)
        layout.addWidget(icon_label, 0, Qt.AlignTop)

        self._label = QLabel("")
        self._label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._label.setWordWrap(True)
        self._label.setFont(Fonts.mono_font(10))
        layout.addWidget(self._label, 1)

        self._copy = QPushButton("COPY")
        self._copy.setObjectName("smallButton")
        self._copy.setCursor(Qt.PointingHandCursor)
        self._copy.setFixedHeight(26)
        self._copy.setIcon(icon_for("copy", Palette.TEXT_DIM, 14))
        self._copy.clicked.connect(self._copy_to_clipboard)
        layout.addWidget(self._copy, 0, Qt.AlignTop)
        self._command = ""

    def set_command(self, command: str) -> None:
        self._command = command
        if command:
            self._label.setText(command)
            self._label.setStyleSheet(f"color: {Palette.ACCENT};")
            self._copy.setEnabled(True)
        else:
            self._label.setText("Fill in the fields above to build the command…")
            self._label.setStyleSheet(f"color: {Palette.TEXT_MUTE};")
            self._copy.setEnabled(False)

    def _copy_to_clipboard(self) -> None:
        if not self._command:
            return
        from PyQt5.QtWidgets import QApplication

        QApplication.clipboard().setText(self._command)
        self._copy.setText("COPIED")
        QTimer.singleShot(1100, lambda: self._copy.setText("COPY"))


# ---------------------------------------------------------------------------
# Form helpers
# ---------------------------------------------------------------------------

def make_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px;")
    return label


def make_input(placeholder: str = "", text: str = "") -> QLineEdit:
    field = QLineEdit()
    field.setPlaceholderText(placeholder)
    field.setText(text)
    field.setClearButtonEnabled(True)
    return field


def make_combo(items: Sequence[str], current: int = 0) -> QComboBox:
    combo = QComboBox()
    combo.addItems(list(items))
    if 0 <= current < len(items):
        combo.setCurrentIndex(current)
    combo.setCursor(Qt.PointingHandCursor)
    return combo


def make_spin(minimum: int, maximum: int, value: int, step: int = 1) -> QSpinBox:
    spin = QSpinBox()
    spin.setRange(minimum, maximum)
    spin.setValue(value)
    spin.setSingleStep(step)
    return spin


def make_checkbox(text: str, checked: bool = False) -> QCheckBox:
    box = QCheckBox(text)
    box.setChecked(checked)
    box.setCursor(Qt.PointingHandCursor)
    return box


def make_button(text: str, kind: str = "ghostButton", icon_name: str = "",
                icon_color: str = "", icon_size: int = 16) -> QPushButton:
    """Create a styled button with an optional vector icon."""
    button = QPushButton(text)
    button.setObjectName(kind)
    button.setCursor(Qt.PointingHandCursor)
    if icon_name:
        if not icon_color:
            icon_color = "#03131a" if kind == "primaryButton" else (
                Palette.RED if kind == "dangerButton" else Palette.TEXT_DIM
            )
        button.setIcon(icon_for(icon_name, icon_color, icon_size, Palette.ACCENT, 2.0))
        button.setIconSize(QSize(icon_size, icon_size))
    return button


def form_grid() -> QGridLayout:
    grid = QGridLayout()
    grid.setHorizontalSpacing(14)
    grid.setVerticalSpacing(10)
    grid.setColumnStretch(1, 1)
    return grid


def checkbox_grid(columns: int = 4) -> Tuple[QWidget, QGridLayout]:
    holder = QWidget()
    grid = QGridLayout(holder)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(18)
    grid.setVerticalSpacing(6)
    return holder, grid


# ---------------------------------------------------------------------------
# Toast notifications
# ---------------------------------------------------------------------------

class Toast(QLabel):
    """Transient notification pill anchored to a parent widget."""

    def __init__(self, parent: QWidget, text: str, tone: str = "info", duration_ms: int = 2600) -> None:
        super().__init__(text, parent)
        self.setObjectName("toast")
        colors = {
            "info": Palette.ACCENT,
            "success": Palette.GREEN,
            "warn": Palette.AMBER,
            "error": Palette.RED,
        }
        color = colors.get(tone, Palette.ACCENT)
        c = QColor(color)
        self.setStyleSheet(
            "background: #101a30;"
            f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},150);"
            " border-radius: 10px; padding: 10px 18px;"
            f" color: {color}; font-size: 12px; font-weight: 700;"
        )
        self.setAlignment(Qt.AlignCenter)
        self.adjustSize()
        add_shadow(self, 34, 10, 180)
        self._reposition()
        parent.installEventFilter(self)
        self.show()
        self.raise_()
        QTimer.singleShot(duration_ms, self._fade_out)

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.move(max(12, (parent.width() - self.width()) // 2), parent.height() - self.height() - 26)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Resize:
            self._reposition()
        return False

    def _fade_out(self) -> None:
        try:
            self.deleteLater()
        except RuntimeError:
            pass


# ---------------------------------------------------------------------------
# Top bar
# ---------------------------------------------------------------------------

class TopBar(QWidget):
    """In-app title bar with brand, command bar and live chips."""

    command_submitted = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("titleBar")
        self.setFixedHeight(68)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 0, 18, 0)
        layout.setSpacing(14)

        from .charts import BrandLogo

        layout.addWidget(BrandLogo(38))
        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        title = QLabel("KALI FORGE")
        title.setObjectName("brandTitle")
        subtitle = QLabel("OFFENSIVE SECURITY TOOLKIT")
        subtitle.setObjectName("brandSub")
        brand_col.addWidget(title)
        brand_col.addWidget(subtitle)
        layout.addLayout(brand_col)

        layout.addStretch(1)

        # command bar: framed search field with inline search icon + Ctrl K chip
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
        self.command_input.setPlaceholderText("Jump to a tool…")
        self.command_input.setFixedWidth(170)
        self.command_input.setAttribute(Qt.WA_MacShowFocusRect, False)
        self.command_input.installEventFilter(self)
        self.command_input.returnPressed.connect(self._submit_command)
        bar_row.addWidget(self.command_input)
        kbd = QLabel("Ctrl K")
        kbd.setObjectName("commandKbd")
        kbd.setAlignment(Qt.AlignCenter)
        bar_row.addWidget(kbd)
        layout.addWidget(bar)

        self.tool_chip = QLabel("TOOLS —")
        self.tool_chip.setObjectName("statChip")
        layout.addWidget(self.tool_chip, 0, Qt.AlignVCenter)

        self.env_chip = QLabel("USER")
        self.env_chip.setObjectName("statChip")
        layout.addWidget(self.env_chip, 0, Qt.AlignVCenter)

        self.clock_chip = QLabel("--:--:--")
        self.clock_chip.setObjectName("statChip")
        layout.addWidget(self.clock_chip, 0, Qt.AlignVCenter)

        for chip in (self.tool_chip, self.env_chip, self.clock_chip):
            chip.setFixedHeight(28)
            chip.setAlignment(Qt.AlignCenter)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if obj is self.command_input and event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Escape:
                self.command_input.clear()
                self.command_input.clearFocus()
                return True
        return False

    def _submit_command(self) -> None:
        text = self.command_input.text().strip()
        if text:
            self.command_submitted.emit(text)
            self.command_input.clear()

    def _tick(self) -> None:
        now = datetime.now()
        self.clock_chip.setText(now.strftime("%H:%M:%S"))

    def set_tool_count(self, installed: int, total: int) -> None:
        self.tool_chip.setText(f"TOOLS {installed}/{total}")

    def set_root(self, is_root: bool) -> None:
        self.env_chip.setText("ROOT" if is_root else "USER")
        colour = Palette.AMBER if is_root else Palette.BLUE
        c = QColor(colour)
        self.env_chip.setStyleSheet(
            f"background: rgba({c.red()},{c.green()},{c.blue()},26);"
            f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},130);"
            " border-radius: 13px; padding: 3px 12px;"
            f" color: {colour}; font-family: 'monospace'; font-size: 11px; font-weight: 700;"
        )


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

class Sidebar(QWidget):
    """Vertical navigation rail grouped by category, with vector icons."""

    navigate = pyqtSignal(str)

    def __init__(self, groups: Sequence[Tuple[str, Sequence[Tuple[str, str, str]]]], parent=None) -> None:
        """*groups* is a list of ``(group_title, [(key, label, icon_name), ...])``."""
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(228)
        self._buttons = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 12, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        holder = QWidget()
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
                button.clicked.connect(lambda _checked=False, k=key: self.navigate.emit(k))
                col.addWidget(button)
                self._buttons[key] = button

        col.addStretch(1)
        scroll.setWidget(holder)
        outer.addWidget(scroll, 1)

        footer = QLabel("v2.1 · authorize before you scan")
        footer.setObjectName("sidebarFooter")
        footer.setAlignment(Qt.AlignCenter)
        footer.setWordWrap(True)
        outer.addWidget(footer)

    def select(self, key: str) -> None:
        button = self._buttons.get(key)
        if button is not None:
            button.setChecked(True)
