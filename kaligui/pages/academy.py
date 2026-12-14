"""Kali Academy — learn what each tool does, when to use it and how to run it.

Layout: a searchable library rail on the left (guided missions + every tool
lesson) and a scrollable guide on the right that reads like a mentor walking
you through the tool: what it does, when to use it, how it works, step-by-step
recipes with explanations, pro tips, pitfalls and safe practice targets.

Guided missions chain tools into realistic workflows with an interactive
checklist so you can tick off steps as you go.
"""

from __future__ import annotations

import shutil
from typing import Dict, List, Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QScrollArea, QSizePolicy, QSplitter, QVBoxLayout, QWidget,
)

from ..core import academy
from ..core.academy import Lesson, Mission
from ..icons import icon as icon_for
from ..icons import pixmap
from ..theme import Fonts, Palette
from ..ui.widgets import (
    Card, PageHeader, Toast, add_shadow, make_button, make_combo, make_input,
    make_label, repolish,
)

LEVEL_COLORS = {
    "Beginner": Palette.GREEN,
    "Intermediate": Palette.AMBER,
    "Advanced": Palette.RED,
}
DIFFICULTY_ICONS = {"Beginner": "check", "Intermediate": "bolt", "Advanced": "rocket"}


def _pill(text: str, color: str) -> QLabel:
    """Small coloured tag."""
    c = QColor(color)
    label = QLabel(text)
    label.setStyleSheet(
        f"color: {color}; background: rgba({c.red()},{c.green()},{c.blue()},26);"
        f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},110);"
        " border-radius: 9px; padding: 2px 9px; font-size: 9px;"
        " font-weight: 800; letter-spacing: 0.8px;"
    )
    label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return label


def _hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("cardHint")
    label.setWordWrap(True)
    return label


def _body(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 13px; line-height: 150%;")
    return label


def _bullets(items: List[str], icon_name: str = "chevron_right", color: str = Palette.ACCENT) -> QWidget:
    holder = QWidget()
    col = QVBoxLayout(holder)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(7)
    for item in items:
        row = QHBoxLayout()
        row.setSpacing(9)
        glyph = QLabel()
        glyph.setFixedSize(14, 14)
        glyph.setPixmap(pixmap(icon_name, color, 12, 2, 2.2))
        glyph.setAlignment(Qt.AlignTop)
        row.addWidget(glyph, 0, Qt.AlignTop)
        text = QLabel(item)
        text.setWordWrap(True)
        text.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 13px;")
        row.addWidget(text, 1)
        col.addLayout(row)
    return holder


class CopyableCommand(QFrame):
    """Monospace command box with a working copy button."""

    def __init__(self, command: str, accent: str = Palette.ACCENT, parent=None) -> None:
        super().__init__(parent)
        self._command = command
        self.setObjectName("cmdBox")
        self.setStyleSheet(
            f"QFrame#cmdBox {{ background: {Palette.BG_DEEP}; border: 1px solid {Palette.BORDER};"
            " border-radius: 8px; }"
            "QFrame#cmdBox QLabel { background: transparent; border: none; }"
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 8, 8, 8)
        row.setSpacing(8)

        prompt = QLabel()
        prompt.setPixmap(pixmap("terminal", accent, 14, 2, 2.0))
        prompt.setFixedSize(14, 14)
        row.addWidget(prompt, 0, Qt.AlignTop)

        self.label = QLabel(command)
        self.label.setFont(Fonts.mono_font(10))
        self.label.setStyleSheet(f"color: {accent}; background: transparent; border: none;")
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.label.setWordWrap(True)
        row.addWidget(self.label, 1)

        self.copy_button = make_button("COPY", "smallButton", "copy", Palette.TEXT_DIM, 12)
        self.copy_button.setFixedHeight(26)
        self.copy_button.clicked.connect(self._copy)
        row.addWidget(self.copy_button, 0, Qt.AlignTop)

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._command)
        self.copy_button.setText("COPIED")
        from PyQt5.QtCore import QTimer

        QTimer.singleShot(1100, lambda: self.copy_button.setText("COPY"))


class RecipeRow(QFrame):
    """One step-by-step recipe: level tag, command, explanation."""

    def __init__(self, recipe: academy.Recipe, parent=None) -> None:
        super().__init__(parent)
        color = LEVEL_COLORS.get(recipe.level, Palette.ACCENT)
        self.setObjectName("recipeRow")
        self.setStyleSheet(
            f"QFrame#recipeRow {{ background: rgba(17, 26, 48, 0.55); border: 1px solid {Palette.BORDER};"
            " border-radius: 10px; }"
            "QFrame#recipeRow QLabel { background: transparent; border: none; }"
        )
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 10, 12, 12)
        col.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(_pill(recipe.level.upper(), color))
        top.addStretch(1)
        col.addLayout(top)

        col.addWidget(CopyableCommand(recipe.command, Palette.ACCENT))

        explain = QLabel(recipe.explain)
        explain.setWordWrap(True)
        explain.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px;")
        col.addWidget(explain)


def _elide(text: str, width: int, font=None) -> str:
    """Elide *text* to fit *width* pixels with an ellipsis."""
    from PyQt5.QtGui import QFontMetrics

    metrics = QFontMetrics(font or Fonts.ui_font(10))
    return metrics.elidedText(text, Qt.ElideRight, max(40, width))


class LessonRow(QFrame):
    """Clickable row in the Academy library."""

    clicked = pyqtSignal(str)

    def __init__(self, item_key: str, title: str, subtitle: str, icon_name: str,
                 accent: str, tag: str = "", is_mission: bool = False, parent=None) -> None:
        super().__init__(parent)
        self._key = item_key
        self._accent = accent
        self._selected = False
        self._hover = False
        self._tag = tag
        self.setObjectName("academyRow")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(56)
        self.setAttribute(Qt.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._paint_style()

        row = QHBoxLayout(self)
        row.setContentsMargins(12, 8, 10, 8)
        row.setSpacing(10)

        chip = QLabel()
        chip.setFixedSize(34, 34)
        c = QColor(accent)
        chip.setStyleSheet(
            f"background: rgba({c.red()},{c.green()},{c.blue()},34);"
            f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},90); border-radius: 9px;"
        )
        chip.setAlignment(Qt.AlignCenter)
        chip.setPixmap(pixmap(icon_name, accent, 17, 2, 2.0))
        row.addWidget(chip, 0, Qt.AlignVCenter)

        col = QVBoxLayout()
        col.setSpacing(1)
        self.title = QLabel(_elide(title, 226, Fonts.ui_font(10)))
        self.title.setStyleSheet(f"color: {Palette.TEXT}; font-size: 12px; font-weight: 700;")
        self.title.setToolTip(title)
        col.addWidget(self.title)
        full_subtitle = f"{tag} · {subtitle}" if tag else subtitle
        self.subtitle = QLabel(_elide(full_subtitle, 226, Fonts.ui_font(8)))
        self.subtitle.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 10px;")
        self.subtitle.setWordWrap(False)
        self.subtitle.setToolTip(full_subtitle)
        col.addWidget(self.subtitle)
        row.addLayout(col, 1)

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self._paint_style()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self._paint_style()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self._paint_style()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit(self._key)

    def _paint_style(self) -> None:
        base = "QFrame#academyRow QLabel { background: transparent; border: none; }"
        if self._selected:
            c = QColor(self._accent)
            self.setStyleSheet(
                f"QFrame#academyRow {{ background: rgba({c.red()},{c.green()},{c.blue()},24);"
                f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},130); border-radius: 10px; }}"
                + base
            )
        elif self._hover:
            self.setStyleSheet(
                f"QFrame#academyRow {{ background: {Palette.SURFACE_2}; border: 1px solid {Palette.BORDER_HI};"
                " border-radius: 10px; }" + base
            )
        else:
            self.setStyleSheet(
                f"QFrame#academyRow {{ background: transparent; border: 1px solid transparent;"
                " border-radius: 10px; }" + base
            )


class MissionStepCard(QFrame):
    """One numbered step in a guided mission with a done checkbox."""

    toggled = pyqtSignal(str, bool)
    open_page = pyqtSignal(str)
    copy_command = pyqtSignal(str)

    def __init__(self, index: int, step: academy.MissionStep, accent: str, done: bool = False, parent=None) -> None:
        super().__init__(parent)
        self._index = index
        self._accent = accent
        self.setObjectName("stepCard")
        self.setStyleSheet(
            f"QFrame#stepCard {{ background: rgba(17, 26, 48, 0.55); border: 1px solid {Palette.BORDER};"
            " border-radius: 11px; }"
            "QFrame#stepCard QLabel { background: transparent; border: none; }"
        )
        col = QVBoxLayout(self)
        col.setContentsMargins(14, 12, 14, 12)
        col.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)
        num = QLabel(str(index + 1))
        num.setObjectName("stepNum")
        num.setFixedSize(26, 26)
        c = QColor(accent)
        num.setStyleSheet(
            f"QLabel#stepNum {{ background: rgba({c.red()},{c.green()},{c.blue()},40); color: {accent};"
            " border-radius: 13px; font-size: 12px; font-weight: 800; }"
        )
        num.setAlignment(Qt.AlignCenter)
        top.addWidget(num, 0, Qt.AlignTop)

        title = QLabel(step.title)
        title.setStyleSheet(f"color: {Palette.TEXT}; font-size: 13px; font-weight: 700;")
        title.setWordWrap(True)
        top.addWidget(title, 1)

        self.done_box = QCheckBox("Done")
        self.done_box.setChecked(done)
        self.done_box.setCursor(Qt.PointingHandCursor)
        self.done_box.toggled.connect(lambda checked: self.toggled.emit(str(self._index), checked))
        top.addWidget(self.done_box, 0, Qt.AlignTop)
        col.addLayout(top)

        detail = QLabel(step.detail)
        detail.setWordWrap(True)
        detail.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px;")
        col.addWidget(detail)

        look_row = QHBoxLayout()
        look_row.setSpacing(7)
        look_icon = QLabel()
        look_icon.setFixedSize(14, 14)
        look_icon.setPixmap(pixmap("search", Palette.BLUE, 12, 2, 2.2))
        look_icon.setAlignment(Qt.AlignVCenter)
        look_row.addWidget(look_icon, 0, Qt.AlignTop)
        look = QLabel(f"<b>Look for:</b> {step.look_for}")
        look.setWordWrap(True)
        look.setStyleSheet(f"color: {Palette.BLUE}; font-size: 12px;")
        look_row.addWidget(look, 1)
        col.addLayout(look_row)

        if step.command:
            col.addWidget(CopyableCommand(step.command, Palette.ACCENT))

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        if step.page_key:
            open_btn = make_button("OPEN TOOL PAGE", "ghostButton", "play", Palette.TEXT_DIM, 12)
            open_btn.setFixedHeight(30)
            open_btn.clicked.connect(lambda: self.open_page.emit(step.page_key))
            buttons.addWidget(open_btn)
        if step.command:
            copy_btn = make_button("COPY COMMAND", "ghostButton", "copy", Palette.TEXT_DIM, 12)
            copy_btn.setFixedHeight(30)
            copy_btn.clicked.connect(lambda: self.copy_command.emit(step.command))
            buttons.addWidget(copy_btn)
        buttons.addStretch(1)
        if buttons.count():
            col.addLayout(buttons)


class AcademyPage(QWidget):
    """Searchable tool guides + guided missions, written like a mentor."""

    key = "academy"
    page_title = "Kali Academy"

    navigate = pyqtSignal(str)
    open_guide = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._current_key: Optional[str] = None
        self._rows: Dict[str, LessonRow] = {}
        self._mission_progress: Dict[str, Dict[str, bool]] = {}
        self._toast: Optional[Toast] = None
        self._build()
        self._populate_library()
        # Open the first lesson so the page is never empty.
        self.show_lesson("nmap")

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 16)
        root.setSpacing(14)

        self.header = PageHeader(
            "Kali Academy",
            "Every tool explained like a mentor: what it does, when to use it and a step-by-step walkthrough.",
            icon_name="academy",
            accent=Palette.ACCENT,
        )
        self.header.set_badge("LEARN", "builtin")
        root.addWidget(self.header)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(2)

        # ----- left rail: search + library -----
        rail = QWidget()
        rail_col = QVBoxLayout(rail)
        rail_col.setContentsMargins(0, 0, 6, 0)
        rail_col.setSpacing(10)

        self.search_input = make_input("Search tools, e.g. 'nmap', 'injection', 'passwords'…")
        self.search_input.textChanged.connect(self._populate_library)
        rail_col.addWidget(self.search_input)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)
        self.filter_combo = make_combo(
            ["All lessons", "For beginners", "Kali tools", "Built-in analyzers", "Intermediate", "Advanced"]
        )
        self.filter_combo.currentIndexChanged.connect(self._populate_library)
        filter_row.addWidget(self.filter_combo, 1)
        rail_col.addLayout(filter_row)

        rail_scroll = QScrollArea()
        rail_scroll.setWidgetResizable(True)
        rail_scroll.setFrameShape(QFrame.NoFrame)
        rail_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.library_host = QWidget()
        self.library_layout = QVBoxLayout(self.library_host)
        self.library_layout.setContentsMargins(0, 0, 6, 0)
        self.library_layout.setSpacing(4)
        self.library_layout.addStretch(1)
        rail_scroll.setWidget(self.library_host)
        rail_col.addWidget(rail_scroll, 1)

        rail.setMinimumWidth(300)
        rail.setMaximumWidth(360)
        splitter.addWidget(rail)

        # ----- right: guide content -----
        self.content_scroll = QScrollArea()
        self.content_scroll.setWidgetResizable(True)
        self.content_scroll.setFrameShape(QFrame.NoFrame)
        self.content_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.content_host = QWidget()
        self.content_layout = QVBoxLayout(self.content_host)
        self.content_layout.setContentsMargins(14, 0, 10, 8)
        self.content_layout.setSpacing(14)
        self.content_layout.addStretch(1)
        self.content_scroll.setWidget(self.content_host)
        splitter.addWidget(self.content_scroll)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([320, 900])

        root.addWidget(splitter, 1)

    # ------------------------------------------------------------------
    # Library
    # ------------------------------------------------------------------

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _filter_mode(self) -> str:
        return ["all", "beginners", "tools", "builtin", "intermediate", "advanced"][
            self.filter_combo.currentIndex()
        ]

    def _populate_library(self, *_args) -> None:
        self._clear_layout(self.library_layout)
        self._rows = {}
        query = self.search_input.text().strip()
        mode = self._filter_mode()

        # missions matching the query and the difficulty filter
        q = query.lower()
        allowed = {
            "all": {"Beginner", "Intermediate", "Advanced"},
            "beginners": {"Beginner"},
            "tools": {"Beginner", "Intermediate", "Advanced"},
            "builtin": {"Beginner", "Intermediate", "Advanced"},
            "intermediate": {"Beginner", "Intermediate"},
            "advanced": {"Beginner", "Intermediate", "Advanced"},
        }.get(mode, {"Beginner", "Intermediate", "Advanced"})
        missions = [
            m for m in academy.MISSIONS
            if m.difficulty in allowed
            and (not q or q in f"{m.title} {m.goal} {' '.join(m.tools)} {m.difficulty}".lower())
        ]

        if missions:
            header = QLabel("GUIDED MISSIONS")
            header.setObjectName("sectionLabel")
            self.library_layout.addWidget(header)
            for mission in missions:
                row = LessonRow(
                    f"mission:{mission.key}", mission.title,
                    f"{mission.difficulty} · {mission.duration} · {len(mission.steps)} steps",
                    mission.icon, mission.accent, "",
                )
                row.clicked.connect(self._on_row_clicked)
                self.library_layout.addWidget(row)
                self._rows[f"mission:{mission.key}"] = row
            self.library_layout.addSpacing(6)

        lessons = academy.search_lessons(query, mode)

        header = QLabel("TOOL LIBRARY")
        header.setObjectName("sectionLabel")
        self.library_layout.addWidget(header)

        if not lessons:
            empty = QLabel("No lessons match your search. Try 'nmap', 'web', 'passwords' or clear the search.")
            empty.setWordWrap(True)
            empty.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 12px; padding: 10px 2px;")
            self.library_layout.addWidget(empty)
        for lesson in lessons:
            row = LessonRow(
                lesson.key, lesson.name, lesson.tagline, lesson.icon, lesson.accent,
                lesson.difficulty,
            )
            row.clicked.connect(self._on_row_clicked)
            self.library_layout.addWidget(row)
            self._rows[lesson.key] = row

        self.library_layout.addStretch(1)
        # re-apply selection highlight
        for key, row in self._rows.items():
            row.set_selected(key == self._current_key)

    def _on_row_clicked(self, item_key: str) -> None:
        if item_key.startswith("mission:"):
            self.show_mission(item_key.split(":", 1)[1])
        else:
            self.show_lesson(item_key)

    def _select_row(self, item_key: str) -> None:
        self._current_key = item_key
        for key, row in self._rows.items():
            row.set_selected(key == item_key)

    # ------------------------------------------------------------------
    # Toast helper
    # ------------------------------------------------------------------

    def _notify(self, message: str, tone: str = "info") -> None:
        if self._toast is not None:
            try:
                self._toast.deleteLater()
            except RuntimeError:
                pass
        self._toast = Toast(self, message, tone)

    # ------------------------------------------------------------------
    # Lesson view
    # ------------------------------------------------------------------

    def _clear_content(self) -> None:
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _scroll_top(self) -> None:
        from PyQt5.QtCore import QTimer

        QTimer.singleShot(0, lambda: self.content_scroll.verticalScrollBar().setValue(0))

    def _installed(self, lesson: Lesson) -> Optional[bool]:
        if lesson.binary is None:
            return True
        return shutil.which(lesson.binary) is not None

    def show_lesson(self, key: str) -> None:
        lesson = academy.get_lesson(key)
        if lesson is None:
            return
        self._clear_content()
        self._select_row(key)

        accent = lesson.accent

        # ---- hero card ----
        hero = Card()
        hero.setStyleSheet(
            f"QFrame#card {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            f" stop:0 #101c38, stop:0.55 #0c1428, stop:1 #150f35);"
            f" border: 1px solid {Palette.BORDER_HI}; border-radius: 14px; }}"
        )
        top = QHBoxLayout()
        top.setSpacing(14)

        chip = QLabel()
        chip.setFixedSize(52, 52)
        c = QColor(accent)
        chip.setStyleSheet(
            f"background: rgba({c.red()},{c.green()},{c.blue()},40);"
            f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},120); border-radius: 14px;"
        )
        chip.setAlignment(Qt.AlignCenter)
        chip.setPixmap(pixmap(lesson.icon, accent, 26, 2, 2.0))
        top.addWidget(chip, 0, Qt.AlignTop)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title = QLabel(lesson.name)
        title.setStyleSheet(f"color: {Palette.TEXT}; font-size: 23px; font-weight: 800;")
        title_col.addWidget(title)
        tagline = QLabel(lesson.tagline)
        tagline.setWordWrap(True)
        tagline.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 13px;")
        title_col.addWidget(tagline)

        tags = QHBoxLayout()
        tags.setSpacing(8)
        tags.addWidget(_pill(lesson.category.upper(), accent))
        tags.addWidget(_pill(lesson.difficulty.upper(), LEVEL_COLORS[lesson.difficulty]))
        installed = self._installed(lesson)
        if lesson.binary is not None:
            if installed:
                tags.addWidget(_pill("INSTALLED", Palette.GREEN))
            else:
                tags.addWidget(_pill("NOT INSTALLED", Palette.AMBER))
        else:
            tags.addWidget(_pill("BUILT-IN · NO DEPENDENCIES", Palette.BLUE))
        tags.addStretch(1)
        title_col.addSpacing(4)
        title_col.addLayout(tags)
        top.addLayout(title_col, 1)

        if lesson.page_key and lesson.page_key != "academy":
            open_btn = make_button("OPEN TOOL PAGE", "primaryButton", "play", "#03131a", 14)
            open_btn.setFixedHeight(38)
            open_btn.clicked.connect(lambda: self.navigate.emit(lesson.page_key))
            top.addWidget(open_btn, 0, Qt.AlignTop)

        hero.body.addLayout(top)

        if installed is False and lesson.binary:
            # installation hint (from catalog where possible)
            from ..core import catalog

            pkg = None
            for entry in catalog.CATALOG:
                if entry["name"].lower() == lesson.name.lower() or lesson.binary in entry["binaries"]:
                    pkg = entry["package"]
                    break
            hint_text = f"<b>{lesson.binary}</b> is not installed yet. Install it with:"
            inst = QLabel(hint_text)
            inst.setObjectName("infoBanner")
            inst.setWordWrap(True)
            hero.body.addWidget(inst)
            if pkg:
                cmd = CopyableCommand(f"sudo apt update && sudo apt install -y {pkg}", Palette.AMBER)
                hero.body.addWidget(cmd)

        self.content_layout.addWidget(hero)

        # ---- what it does ----
        what = Card("What it does", "", "bulb", accent)
        what.body.addWidget(_body(lesson.function))
        self.content_layout.addWidget(what)

        # ---- when to use it ----
        when = Card("When to use it", "", "target", accent)
        when.body.addWidget(_bullets(lesson.when_to_use))
        self.content_layout.addWidget(when)

        # ---- how it works ----
        how = Card("How it works", "", "academy", accent)
        how.body.addWidget(_body(lesson.how_it_works))
        self.content_layout.addWidget(how)

        # ---- step-by-step ----
        steps = Card("How to use it — step by step", "Start at the top and work down; each command explains what it does.", "play", accent)
        for recipe in lesson.recipes:
            steps.body.addWidget(RecipeRow(recipe))
        self.content_layout.addWidget(steps)

        # ---- demo command (safe to run) ----
        if lesson.demo_command or lesson.demo_target:
            demo = Card("Try it live", "A safe, legal demo you can run from this app right now.", "bolt_circle", Palette.GREEN)
            if lesson.demo_command:
                demo.body.addWidget(CopyableCommand(lesson.demo_command, Palette.ACCENT))
                note = "Run this from a terminal, or open the tool page above and use the matching fields."
            else:
                note = (f"Open the tool page, enter <b>{lesson.demo_target}</b> as the target and press Run. "
                        "It is a public service intended for testing.")
            demo.body.addWidget(_hint(note))
            self.content_layout.addWidget(demo)

        # ---- tips & pitfalls side by side ----
        two = QHBoxLayout()
        two.setSpacing(14)
        if lesson.tips:
            tips = Card("Pro tips", "", "sparkle", Palette.GREEN)
            tips.body.addWidget(_bullets(lesson.tips, "check", Palette.GREEN))
            two.addWidget(tips, 1)
        if lesson.pitfalls:
            watch = Card("Watch out", "", "warning", Palette.AMBER)
            watch.body.addWidget(_bullets(lesson.pitfalls, "warning", Palette.AMBER))
            two.addWidget(watch, 1)
        if two.count():
            wrap = QWidget()
            wrap.setLayout(two)
            wrap.layout().setContentsMargins(0, 0, 0, 0)
            self.content_layout.addWidget(wrap)

        # ---- pairs with ----
        if lesson.pairs_with:
            pairs = Card("Works well with", "Tools that naturally follow or complement this one.", "list", accent)
            row = QHBoxLayout()
            row.setSpacing(8)
            for name in lesson.pairs_with:
                key = name.split(" ")[0].lower()
                related = academy.get_lesson(key)
                label = related.name if related is not None else name[:1].upper() + name[1:]
                btn = make_button(label, "ghostButton")
                btn.setFixedHeight(32)
                if related is not None:
                    btn.clicked.connect(lambda _=False, k=key: self.show_lesson(k))
                else:
                    btn.setEnabled(False)
                    btn.setToolTip(name)
                row.addWidget(btn)
            row.addStretch(1)
            pairs.body.addLayout(row)
            self.content_layout.addWidget(pairs)

        # ---- safe targets ----
        if lesson.safe_targets:
            safe = Card("Safe practice targets", "Public services built for testing — or your own lab.", "shield", Palette.BLUE)
            safe.body.addWidget(_bullets(lesson.safe_targets, "dot", Palette.BLUE))
            self.content_layout.addWidget(safe)

        self.content_layout.addStretch(1)
        self._scroll_top()

    # ------------------------------------------------------------------
    # Mission view
    # ------------------------------------------------------------------

    def show_mission(self, mission_key: str) -> None:
        mission = academy.get_mission(mission_key)
        if mission is None:
            return
        self._clear_content()
        self._select_row(f"mission:{mission_key}")
        progress = self._mission_progress.setdefault(mission_key, {})
        accent = mission.accent

        # ---- hero ----
        hero = Card()
        hero.setStyleSheet(
            f"QFrame#card {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            f" stop:0 #101c38, stop:0.55 #0c1428, stop:1 #150f35);"
            f" border: 1px solid {Palette.BORDER_HI}; border-radius: 14px; }}"
        )
        top = QHBoxLayout()
        top.setSpacing(14)
        chip = QLabel()
        chip.setFixedSize(52, 52)
        c = QColor(accent)
        chip.setStyleSheet(
            f"background: rgba({c.red()},{c.green()},{c.blue()},40);"
            f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},120); border-radius: 14px;"
        )
        chip.setAlignment(Qt.AlignCenter)
        chip.setPixmap(pixmap(mission.icon, accent, 26, 2, 2.0))
        top.addWidget(chip, 0, Qt.AlignTop)

        col = QVBoxLayout()
        col.setSpacing(3)
        eyebrow = QLabel("GUIDED MISSION")
        eyebrow.setStyleSheet(f"color: {accent}; font-size: 10px; font-weight: 800; letter-spacing: 2px;")
        col.addWidget(eyebrow)
        title = QLabel(mission.title)
        title.setStyleSheet(f"color: {Palette.TEXT}; font-size: 22px; font-weight: 800;")
        title.setWordWrap(True)
        col.addWidget(title)
        goal = QLabel(mission.goal)
        goal.setWordWrap(True)
        goal.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 13px;")
        col.addWidget(goal)

        tags = QHBoxLayout()
        tags.setSpacing(8)
        tags.addWidget(_pill(mission.difficulty.upper(), LEVEL_COLORS.get(mission.difficulty, accent)))
        tags.addWidget(_pill(mission.duration.upper(), Palette.TEXT_DIM))
        tags.addWidget(_pill(f"{len(mission.steps)} STEPS", Palette.BLUE))
        tags.addStretch(1)
        col.addSpacing(4)
        col.addLayout(tags)
        top.addLayout(col, 1)

        self.progress_label = _pill("0% DONE", accent)
        top.addWidget(self.progress_label, 0, Qt.AlignTop)
        hero.body.addLayout(top)
        self.content_layout.addWidget(hero)

        # ---- tools used ----
        tools_card = Card("Tools used in this mission", "Click a tool to read its guide first.", "list", accent)
        tool_row = QHBoxLayout()
        tool_row.setSpacing(8)
        for tool_key in mission.tools:
            lesson = academy.get_lesson(tool_key)
            label = lesson.name if lesson else tool_key.title()
            btn = make_button(label, "ghostButton")
            btn.setFixedHeight(32)
            if lesson:
                btn.clicked.connect(lambda _=False, k=tool_key: self.show_lesson(k))
            else:
                btn.setEnabled(False)
            tool_row.addWidget(btn)
        tool_row.addStretch(1)
        tools_card.body.addLayout(tool_row)
        self.content_layout.addWidget(tools_card)

        # ---- steps ----
        steps_card = Card("Walkthrough", "Tick each step as you complete it — your progress is remembered for this session.", "play", accent)
        for index, step in enumerate(mission.steps):
            card = MissionStepCard(index, step, accent, done=progress.get(str(index), False))
            card.toggled.connect(lambda i, checked, mk=mission_key: self._on_step_toggled(mk, i, checked))
            card.open_page.connect(self.navigate.emit)
            card.copy_command.connect(self._copy_command)
            steps_card.body.addWidget(card)
        self.content_layout.addWidget(steps_card)

        # ---- real world + legal ----
        real = Card("Why this matters in the real world", "", "bulb", accent)
        real.body.addWidget(_body(mission.real_world))
        self.content_layout.addWidget(real)

        legal = Card("Stay legal", "", "shield", Palette.RED)
        legal.body.addWidget(_body(mission.legal_note))
        self.content_layout.addWidget(legal)

        self._update_progress(mission_key)
        self.content_layout.addStretch(1)
        self._scroll_top()

    def _on_step_toggled(self, mission_key: str, step_index: str, checked: bool) -> None:
        progress = self._mission_progress.setdefault(mission_key, {})
        progress[step_index] = checked
        self._update_progress(mission_key)

    def _update_progress(self, mission_key: str) -> None:
        mission = academy.get_mission(mission_key)
        if mission is None or not hasattr(self, "progress_label"):
            return
        progress = self._mission_progress.get(mission_key, {})
        done = sum(1 for step in range(len(mission.steps)) if progress.get(str(step)))
        pct = int(round(100 * done / max(1, len(mission.steps))))
        try:
            self.progress_label.setText(f"{pct}% DONE")
        except RuntimeError:
            pass

    def _copy_command(self, command: str) -> None:
        QApplication.clipboard().setText(command)
        self._notify("Command copied to clipboard", "success")

    # ------------------------------------------------------------------
    # Entry points
    # ------------------------------------------------------------------

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
