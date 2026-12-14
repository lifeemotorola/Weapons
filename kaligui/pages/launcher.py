"""Generic tool launcher: search the catalog, inspect install hints and run any binary."""

from __future__ import annotations

import shutil
from typing import List, Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..core import catalog
from ..theme import Palette
from ..ui.widgets import Card, CommandPreview, PageHeader, SectionLabel, make_button, make_input, make_label
from .base import ExternalToolPage


class LauncherPage(ExternalToolPage):
    """Launch any catalogued Kali tool (or a custom binary) with arguments."""

    page_icon = "launcher"
    page_accent = Palette.GREEN

    binary = ("sh",)  # availability handled manually; the launcher runs the chosen binary
    install_hint = ""

    def __init__(self, parent=None) -> None:
        super().__init__(
            "launcher",
            "Tool Launcher",
            "Search the Kali tool catalog, check availability, see install commands and launch any binary.",
            parent,
        )
        self._entries = list(catalog.CATALOG)
        self._selected_entry: Optional[dict] = None
        self._build()
        self.finish_form()
        self.populate_table("")
        self.header.set_badge("CATALOG", "builtin")

    def _build(self) -> None:
        # -- catalog card --
        catalog_card = Card("Kali tool catalog", "Select a tool to fill in the launcher below. Double-click to launch it.", "list", Palette.GREEN)
        self.search_input = make_input("Filter by name, category or description…")
        self.search_input.textChanged.connect(self.populate_table)
        catalog_card.body.addWidget(self.search_input)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["TOOL", "CATEGORY", "STATUS", "PACKAGE"])
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(30)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setMinimumHeight(220)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.cellDoubleClicked.connect(lambda *_: self.start_run())
        catalog_card.body.addWidget(self.table, 1)

        # -- launcher card --
        launch_card = Card("Launch", "Pick a catalog tool or type any binary name directly. Arguments are passed through.", "play", Palette.ACCENT)
        self.selected_label = QLabel("No tool selected — type a command below.")
        self.selected_label.setObjectName("cardHint")
        launch_card.body.addWidget(self.selected_label)

        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(make_label("Command"))
        self.command_input = make_input("e.g. nmap -sV -p- 10.0.0.5   (or just 'nmap' and fill arguments below)")
        self.command_input.textChanged.connect(self._command_changed)
        row.addWidget(self.command_input, 1)
        launch_card.body.addLayout(row)

        args_row = QHBoxLayout()
        args_row.setSpacing(10)
        args_row.addWidget(make_label("Arguments"))
        self.args_input = make_input("arguments passed to the selected tool")
        self.args_input.textChanged.connect(self.refresh_preview)
        args_row.addWidget(self.args_input, 1)
        launch_card.body.addLayout(args_row)

        launch_card.body.addWidget(SectionLabel("COMMAND PREVIEW"))
        self.preview = CommandPreview()
        launch_card.body.addWidget(self.preview)

        self.install_label = QLabel("")
        self.install_label.setObjectName("infoBanner")
        self.install_label.setWordWrap(True)
        self.install_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.install_label.setVisible(False)
        launch_card.body.addWidget(self.install_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.install_button = make_button("COPY INSTALL CMD", "ghostButton", "copy", Palette.TEXT_DIM, 14)
        self.install_button.clicked.connect(self._copy_install)
        self.install_button.setVisible(False)
        buttons.addWidget(self.install_button)
        buttons.addStretch(1)
        self.run_button = make_button("LAUNCH", "primaryButton", "play", "#03131a", 14)
        self.run_button.setMinimumWidth(150)
        self.run_button.clicked.connect(self.start_run)
        buttons.addWidget(self.run_button)
        self.stop_button = make_button("STOP", "dangerButton", "stop", Palette.RED, 13)
        self.stop_button.clicked.connect(self.stop_run)
        self.stop_button.setEnabled(False)
        buttons.addWidget(self.stop_button)
        launch_card.body.addLayout(buttons)

        self.add_form_card(catalog_card)
        self.add_form_card(launch_card)

        self._install_cmd = ""
        self.refresh_preview()

    # ------------------------------------------------------------------

    def populate_table(self, needle: str = "") -> None:
        needle = (needle or "").strip().lower()
        rows = []
        for entry in self._entries:
            haystack = " ".join([
                entry["name"], entry["category"], entry["package"], entry["description"],
            ]).lower()
            if not needle or needle in haystack:
                rows.append(entry)

        self.table.setRowCount(len(rows))
        for r, entry in enumerate(rows):
            available = catalog.is_installed(entry)
            name_item = QTableWidgetItem(entry["name"])
            name_item.setData(Qt.UserRole, entry["name"])
            font = name_item.font()
            font.setBold(True)
            name_item.setFont(font)
            cat_item = QTableWidgetItem(entry["category"])
            status_item = QTableWidgetItem("● installed" if available else "○ missing")
            status_item.setForeground(QColor(Palette.GREEN if available else Palette.AMBER))
            pkg_item = QTableWidgetItem(entry["package"])
            pkg_item.setForeground(QColor(Palette.TEXT_DIM))
            for col, item in enumerate((name_item, cat_item, status_item, pkg_item)):
                self.table.setItem(r, col, item)
            self.table.item(r, 0).setToolTip(entry["description"])

    def _selection_changed(self) -> None:
        items = self.table.selectedItems()
        if not items:
            return
        row = items[0].row()
        name_item = self.table.item(row, 0)
        if name_item is None:
            return
        name = name_item.data(Qt.UserRole)
        entry = next((e for e in self._entries if e["name"] == name), None)
        if entry is None:
            return
        self._selected_entry = entry
        exe = catalog.which_any(entry["binaries"])
        binary_name = entry["binaries"][0]
        self.command_input.blockSignals(True)
        self.command_input.setText(f"{binary_name} {self.args_input.text()}".strip())
        self.command_input.blockSignals(False)
        self.selected_label.setText(
            f"<b>{entry['name']}</b> — {entry['description']} "
            f"<span style='color:{Palette.TEXT_MUTE}'>· binary: {exe or binary_name}</span>"
        )
        if not exe:
            self._install_cmd = catalog.install_command(entry)
            self.install_label.setText(
                f"<b>{binary_name}</b> is not installed. Install it with:<br>"
                f"<code style='color:{Palette.ACCENT}'>{self._install_cmd}</code>"
            )
            self.install_label.setVisible(True)
            self.install_button.setVisible(True)
        else:
            self.install_label.setVisible(False)
            self.install_button.setVisible(False)
        self.refresh_preview()

    def _command_changed(self, text: str) -> None:
        # Keep the args field and command field reasonably in sync when typing
        # a bare binary name followed by arguments.
        parts = text.strip().split(None, 1)
        if parts and self._selected_entry is not None:
            binary_candidates = tuple(self._selected_entry["binaries"])
            if parts[0] in binary_candidates:
                rest = parts[1] if len(parts) > 1 else ""
                if rest != self.args_input.text():
                    self.args_input.blockSignals(True)
                    self.args_input.setText(rest)
                    self.args_input.blockSignals(False)
        self.refresh_preview()

    def _copy_install(self) -> None:
        if not self._install_cmd:
            return
        QApplication.clipboard().setText(self._install_cmd)
        self.install_button.setText("COPIED ✓")
        from PyQt5.QtCore import QTimer

        QTimer.singleShot(1200, lambda: self.install_button.setText("COPY INSTALL CMD"))

    # ------------------------------------------------------------------
    # Command assembly
    # ------------------------------------------------------------------

    def build_argv(self) -> Optional[List[str]]:
        command = self.command_input.text().strip()
        if not command:
            return None  # type: ignore[return-value]
        # If user typed just a binary in the command field and args separately.
        try:
            parts = __import__("shlex").split(command)
        except ValueError:
            parts = command.split()
        if len(parts) == 1 and self.args_input.text().strip():
            parts.extend(self.extra_args(self.args_input.text()))
        return parts

    def refresh_preview(self, *_args) -> None:
        argv = self.build_argv()
        self.preview.set_command(f"$ {' '.join(argv)}" if argv else "")

    def is_available(self) -> bool:
        return True

    def start_run(self) -> None:
        if self.is_running():
            return
        command = self.command_input.text().strip()
        if not command:
            self.console.warn("Enter a command or choose a tool from the catalog.")
            return
        try:
            import shlex

            argv = shlex.split(command)
        except ValueError as exc:
            self.console.error(f"Could not parse command: {exc}")
            return
        if len(argv) == 1 and self.args_input.text().strip():
            argv.extend(self.extra_args(self.args_input.text()))
        binary = argv[0]
        # Only allow launching binaries that exist (no implicit shell).
        if shutil.which(binary) is None:
            self.console.clear_output()
            self.console.rule("LAUNCHER · missing binary")
            self.console.error(f"\x1b[1;37m{binary}\x1b[0m was not found on PATH.")
            if self._selected_entry and not catalog.is_installed(self._selected_entry):
                self.console.info(f"Install with: {catalog.install_command(self._selected_entry)}")
            self.header.set_badge("NOT FOUND", "missing")
            return
        self._last_exit = None
        self._begin_run(argv)
        self.runner.start(argv)
