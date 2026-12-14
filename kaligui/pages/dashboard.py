"""Dashboard: toolkit overview, availability table and quick actions."""

from __future__ import annotations

import os
import platform
import shutil
from pathlib import Path

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..core import catalog
from ..theme import Fonts, Palette
from ..ui.widgets import Card, PageHeader, SectionLabel, make_button

LOGS_DIR = Path.home() / ".kali-forge" / "logs"


class StatCard(QFrame):
    """Compact numeric statistic tile."""

    def __init__(self, label: str, value: str, accent: str, caption: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 13, 16, 13)
        layout.setSpacing(2)

        title = QLabel(label.upper())
        title.setStyleSheet(
            f"color: {Palette.TEXT_MUTE}; font-size: 10px; font-weight: 700; letter-spacing: 1.2px;"
        )
        layout.addWidget(title)

        self.value_label = QLabel(value)
        self.value_label.setStyleSheet(
            f"color: {accent}; font-family: '{Fonts.mono()}'; font-size: 24px; font-weight: 700;"
        )
        layout.addWidget(self.value_label)

        if caption:
            caption_label = QLabel(caption)
            caption_label.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 11px;")
            layout.addWidget(caption_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class DashboardPage(QWidget):
    """Landing page with environment summary and tool availability."""

    navigate = pyqtSignal(str)

    def __init__(self, page_map=None, parent=None) -> None:
        super().__init__(parent)
        self._page_map = page_map or {}
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(14)

        self.header = PageHeader(
            "Dashboard",
            "Overview of your Kali Forge toolkit, installed utilities and recent activity.",
        )
        root.addWidget(self.header)

        # -- stat tiles --
        stats_row = QGridLayout()
        stats_row.setSpacing(12)
        self.stat_tools = StatCard("Kali tools detected", "0", Palette.ACCENT, "on PATH")
        self.stat_ready = StatCard("Built-in analyzers", "6", Palette.BLUE, "no dependencies")
        self.stat_logs = StatCard("Saved logs", "0", Palette.GREEN, "~/.kali-forge/logs")
        self.stat_priv = StatCard("Privilege", "USER", Palette.AMBER, "run sudo for root tools")
        for i, card in enumerate((self.stat_tools, self.stat_ready, self.stat_logs, self.stat_priv)):
            stats_row.addWidget(card, 0, i)
            stats_row.setColumnStretch(i, 1)
        root.addLayout(stats_row)

        # -- body: quick actions + availability table --
        body = QHBoxLayout()
        body.setSpacing(14)

        # left column: quick actions
        left = QVBoxLayout()
        left.setSpacing(14)

        quick = Card("Quick actions", "Jump straight into the most-used modules.")
        grid = QGridLayout()
        grid.setSpacing(8)
        actions = [
            ("Port Scanner", "◉", "scan"),
            ("DNS Lookup", "◎", "dns"),
            ("TLS Certificate", "◆", "tls"),
            ("HTTP Headers", "⬡", "headers"),
            ("Subdomains", "⬢", "subdomains"),
            ("Password Lab", "✦", "passwords"),
            ("Nmap Scan", "▸", "nmap"),
            ("Tool Launcher", "▶", "launcher"),
        ]
        for index, (label, icon, key) in enumerate(actions):
            button = make_button(label, "ghostButton", icon)
            button.setMinimumHeight(40)
            button.setStyleSheet("text-align: left; padding-left: 14px;")
            button.clicked.connect(lambda _=False, k=key: self.navigate.emit(k))
            grid.addWidget(button, index // 2, index % 2)
            grid.setColumnStretch(index % 2, 1)
        quick.body.addLayout(grid)
        left.addWidget(quick)

        about = Card("Before you begin", "")
        info = QLabel(
            "Kali Forge is for <b>authorized security testing and education only</b>. "
            "Only scan, enumerate or test systems you own or have explicit written "
            "permission to assess. Unauthorized use is illegal in most jurisdictions.\n\n"
            "The built-in analyzers work out of the box with the Python standard library. "
            "External pages (Nmap, Nikto, SQLMap, …) require the matching Kali package — "
            "the app shows the exact install command for anything missing."
        )
        info.setObjectName("infoBanner")
        info.setWordWrap(True)
        info.setTextFormat(Qt.RichText)
        about.body.addWidget(info)
        left.addWidget(about)
        left.addStretch(1)

        left_wrap = QWidget()
        left_wrap.setLayout(left)
        left_wrap.setFixedWidth(400)
        left_wrap.layout().setContentsMargins(0, 0, 0, 0)
        body.addWidget(left_wrap)

        # right column: availability table
        table_card = Card("Kali tool availability")
        table_card.add_header_widget(self._make_refresh_button())
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["TOOL", "CATEGORY", "STATUS", "INSTALL PACKAGE"])
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(32)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setMinimumHeight(420)
        self.table.cellDoubleClicked.connect(self._on_row_activated)
        table_card.body.addWidget(self.table, 1)
        body.addWidget(table_card, 1)

        body_wrap = QWidget()
        body_wrap.setLayout(body)
        body_wrap.layout().setContentsMargins(0, 0, 0, 0)
        root.addWidget(body_wrap, 1)

    def _make_refresh_button(self):
        button = make_button("REFRESH", "smallButton", "↻")
        button.setFixedHeight(26)
        button.clicked.connect(self.refresh)
        return button

    # ------------------------------------------------------------------

    def refresh(self) -> None:
        entries = catalog.CATALOG
        installed = [e for e in entries if catalog.is_installed(e)]
        self.stat_tools.set_value(f"{len(installed)}/{len(entries)}")
        self.stat_priv.set_value("ROOT" if hasattr(os, "geteuid") and os.geteuid() == 0 else "USER")
        try:
            log_count = len(list(LOGS_DIR.glob("*.log"))) if LOGS_DIR.exists() else 0
        except OSError:
            log_count = 0
        self.stat_logs.set_value(str(log_count))
        self.stat_ready.set_value("6")

        is_root = hasattr(os, "geteuid") and os.geteuid() == 0
        self.header.set_badge("ROOT · KALI" if is_root else "USER · KALI", "installed" if is_root else "builtin")

        self.table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            available = catalog.is_installed(entry)
            name_item = QTableWidgetItem(entry["name"])
            cat_item = QTableWidgetItem(entry["category"])
            status_text = "● installed" if available else "○ missing"
            status_item = QTableWidgetItem(status_text)
            status_item.setForeground(QColor(Palette.GREEN if available else Palette.AMBER))
            pkg_item = QTableWidgetItem(
                entry["package"] if available else f"sudo apt install {entry['package']}"
            )
            pkg_item.setForeground(QColor(Palette.TEXT_DIM if available else Palette.BLUE))
            for col, item in enumerate((name_item, cat_item, status_item, pkg_item)):
                if col == 0:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self.table.setItem(row, col, item)
            self.table.item(row, 0).setData(Qt.UserRole, entry["name"])

    def _on_row_activated(self, row: int, _column: int) -> None:
        item = self.table.item(row, 0)
        if item is None:
            return
        name = item.data(Qt.UserRole) or item.text()
        key = self._page_map.get(str(name).lower())
        if key:
            self.navigate.emit(key)

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        self.refresh()
