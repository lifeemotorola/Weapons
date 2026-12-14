"""Reusable widget layer for Kali Forge.

Provides the styled primitives every page is assembled from: cards, badges,
the ANSI-aware console, the command preview, form helpers and the navigation
chrome (top bar + sidebar).
"""

from __future__ import annotations

import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QSize
from PyQt5.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSpinBox,
    QVBoxLayout, QWidget,
)

from ..core.runner import AnsiParser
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
    """Title + subtitle + status badge shown at the top of every page."""

    def __init__(self, title: str, subtitle: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("pageHeaderBox")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        text_col = QVBoxLayout()
        text_col.setSpacing(3)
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
    """Rounded surface with an optional heading and hint."""

    def __init__(self, title: str = "", hint: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(18, 16, 18, 18)
        self._outer.setSpacing(12)

        if title:
            header = QHBoxLayout()
            header.setSpacing(10)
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
        """Place a widget on the right side of the card heading row."""
        # The heading row is the first layout item when a title was given.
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
        self._plain: List[str] = []          # raw text for log export
        self._pending_raw = ""

    # -- output --------------------------------------------------------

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

    # -- lifecycle -----------------------------------------------------

    def clear_output(self) -> None:
        self.clear()
        self._parser.reset()
        self._plain.clear()
        self._pending_raw = ""

    def plain_text(self) -> str:
        """Console content with ANSI escape sequences stripped (for copy/logs)."""
        import re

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
    """Monospace command bar with a copy button."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("commandPreview")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 8, 8)
        layout.setSpacing(8)

        self._label = QLabel("")
        self._label.setObjectName("commandPreviewText")
        self._label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._label.setWordWrap(True)
        self._label.setFont(Fonts.mono_font(10))
        layout.addWidget(self._label, 1)

        self._copy = QPushButton("COPY")
        self._copy.setObjectName("smallButton")
        self._copy.setCursor(Qt.PointingHandCursor)
        self._copy.setFixedHeight(26)
        self._copy.clicked.connect(self._copy_to_clipboard)
        layout.addWidget(self._copy, 0, Qt.AlignTop)
        self._command = ""

    def set_command(self, command: str) -> None:
        self._command = command
        if command:
            self._label.setText(command)
            self._label.setStyleSheet("")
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


def make_button(text: str, kind: str = "ghostButton", icon: str = "") -> QPushButton:
    button = QPushButton(f"{icon}  {text}".strip() if icon else text)
    button.setObjectName(kind)
    button.setCursor(Qt.PointingHandCursor)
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
# Top bar
# ---------------------------------------------------------------------------

class TopBar(QWidget):
    """In-app title bar with brand, live chips and clock."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("titleBar")
        self.setFixedHeight(64)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 0, 18, 0)
        layout.setSpacing(12)

        mark = QLabel("◈")
        mark.setObjectName("brandMark")
        layout.addWidget(mark)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        title = QLabel("KALI FORGE")
        title.setObjectName("brandTitle")
        subtitle = QLabel("Offensive security toolkit · Kali Linux")
        subtitle.setObjectName("brandSub")
        brand_col.addWidget(title)
        brand_col.addWidget(subtitle)
        layout.addLayout(brand_col)

        layout.addStretch(1)

        self.tool_chip = QLabel("TOOLS —")
        self.tool_chip.setObjectName("statChip")
        layout.addWidget(self.tool_chip, 0, Qt.AlignVCenter)

        self.env_chip = QLabel("ROOT —")
        self.env_chip.setObjectName("statChip")
        layout.addWidget(self.env_chip, 0, Qt.AlignVCenter)

        self.clock_chip = QLabel("--:--:--")
        self.clock_chip.setObjectName("statChip")
        layout.addWidget(self.clock_chip, 0, Qt.AlignVCenter)
        for chip in (self.tool_chip, self.env_chip, self.clock_chip):
            chip.setFixedHeight(26)
            chip.setAlignment(Qt.AlignCenter)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def _tick(self) -> None:
        now = datetime.now()
        self.clock_chip.setText(now.strftime("%H:%M:%S") + " UTC" if time.tzname[0] == "UTC" else now.strftime("%H:%M:%S"))

    def set_tool_count(self, installed: int, total: int) -> None:
        self.tool_chip.setText(f"TOOLS {installed}/{total}")

    def set_root(self, is_root: bool) -> None:
        self.env_chip.setText("ROOT" if is_root else "USER")
        colour = Palette.AMBER if is_root else Palette.BLUE
        self.env_chip.setStyleSheet(
            f"background: {Palette.SURFACE}; border: 1px solid {colour}; border-radius: 11px;"
            f" padding: 3px 10px; color: {colour}; font-family: 'monospace'; font-size: 11px;"
        )


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

class Sidebar(QWidget):
    """Vertical navigation rail grouped by category."""

    navigate = pyqtSignal(str)

    def __init__(self, groups: Sequence[Tuple[str, Sequence[Tuple[str, str, str]]]], parent=None) -> None:
        """*groups* is a list of ``(group_title, [(key, label, icon), ...])``."""
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(214)
        self._buttons = {}
        self._group_of = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 14, 0, 0)
        outer.setSpacing(0)

        nav_title = QLabel("NAVIGATION")
        nav_title.setObjectName("sidebarTitle")
        outer.addWidget(nav_title)
        outer.addSpacing(4)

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
            label.setObjectName("sidebarTitle")
            label.setStyleSheet(
                f"color: {Palette.TEXT_MUTE}; font-size: 9px; font-weight: 700;"
                " letter-spacing: 1.4px; padding: 12px 14px 4px 14px; background: transparent;"
            )
            col.addWidget(label)
            for key, text, icon in entries:
                button = QPushButton(f"{icon}   {text}")
                button.setObjectName("navButton")
                button.setCheckable(True)
                button.setAutoExclusive(True)
                button.setCursor(Qt.PointingHandCursor)
                button.clicked.connect(lambda _checked=False, k=key: self.navigate.emit(k))
                col.addWidget(button)
                self._buttons[key] = button
                self._group_of[key] = group_title

        col.addStretch(1)
        scroll.setWidget(holder)
        outer.addWidget(scroll, 1)

        footer = QLabel("v1.0.0 · authorize before you scan")
        footer.setObjectName("sidebarFooter")
        footer.setAlignment(Qt.AlignCenter)
        footer.setWordWrap(True)
        outer.addWidget(footer)

    def select(self, key: str) -> None:
        button = self._buttons.get(key)
        if button is not None:
            button.setChecked(True)
