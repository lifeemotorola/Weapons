"""Dashboard: animated hero, live stats, quick-action tiles and tool catalog."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List, Tuple

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt5.QtWidgets import (
    QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
    QScrollArea, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..core import catalog
from ..icons import icon as icon_for
from ..icons import pixmap
from ..theme import Fonts, Palette
from ..ui.charts import ActivityBars, DonutChart, IconTile, Pill, RadarSweep, RadialGauge
from ..ui.widgets import Card, PageHeader, SectionLabel, Toast, add_shadow, make_button, repolish

LOGS_DIR = Path.home() / ".kali-forge" / "logs"


# ---------------------------------------------------------------------------
# Hero visual
# ---------------------------------------------------------------------------

class HeroBanner(QFrame):
    """Gradient hero panel with copy on the left and the live radar on the right."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("heroBanner")
        self.setFixedHeight(196)
        self.setStyleSheet(
            "QFrame#heroBanner {"
            " background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            "  stop:0 #0e1c3a, stop:0.48 #0b1430, stop:1 #150f35);"
            f" border: 1px solid {Palette.BORDER_HI}; border-radius: 16px;"
            "}"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(26, 18, 14, 18)
        layout.setSpacing(12)

        left = QVBoxLayout()
        left.setSpacing(6)
        eyebrow = QLabel("KALI LINUX · OFFENSIVE SECURITY SUITE")
        eyebrow.setObjectName("welcomeEyebrow")
        left.addWidget(eyebrow)

        self.title = QLabel("Welcome back, operator.")
        self.title.setObjectName("welcomeTitle")
        left.addWidget(self.title)

        subtitle = QLabel(
            "17 modules — built-in analyzers that work out of the box, plus curated wrappers "
            "for Nmap, SQLMap, Hydra, Hashcat and more. Every command is previewed before it runs."
        )
        subtitle.setObjectName("welcomeSubtitle")
        subtitle.setWordWrap(True)
        subtitle.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        left.addWidget(subtitle)

        pills = QHBoxLayout()
        pills.setSpacing(8)
        self.pill_builtin = Pill("6 BUILT-IN ANALYZERS", Palette.BLUE)
        self.pill_tools = Pill("9 TOOL PAGES", Palette.ACCENT)
        self.pill_local = Pill("100% LOCAL", Palette.MAGENTA)
        for pill in (self.pill_builtin, self.pill_tools, self.pill_local):
            pills.addWidget(pill)
        pills.addStretch(1)
        left.addSpacing(4)
        left.addLayout(pills)
        left.addStretch(1)

        layout.addLayout(left, 1)

        self.radar = RadarSweep()
        self.radar.setFixedSize(236, 176)
        layout.addWidget(self.radar, 0, Qt.AlignVCenter)
        add_shadow(self, 30, 10, 130)


class StatTile(QFrame):
    """Statistic tile with an icon chip, big value, caption and hover glow."""

    def __init__(self, label: str, value: str, accent: str, caption: str = "",
                 icon_name: str = "bolt", parent=None) -> None:
        super().__init__(parent)
        self._accent = accent
        self.setObjectName("statTile")
        self.setMinimumHeight(92)
        self.setStyleSheet(
            "QFrame#statTile {"
            f" background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0f1830, stop:1 #0a1122);"
            f" border: 1px solid {Palette.BORDER}; border-radius: 13px;"
            "}"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 13, 14, 13)
        layout.setSpacing(12)

        chip = QLabel()
        chip.setFixedSize(38, 38)
        c = QColor(accent)
        chip.setStyleSheet(
            f"background: rgba({c.red()},{c.green()},{c.blue()},34);"
            f" border: 1px solid rgba({c.red()},{c.green()},{c.blue()},90);"
            " border-radius: 10px;"
        )
        chip.setAlignment(Qt.AlignCenter)
        chip.setPixmap(pixmap(icon_name, accent, 19, 2, 2.0))
        layout.addWidget(chip, 0, Qt.AlignTop)

        col = QVBoxLayout()
        col.setSpacing(1)
        title = QLabel(label.upper())
        title.setStyleSheet(
            f"color: {Palette.TEXT_MUTE}; font-size: 10px; font-weight: 800; letter-spacing: 1.3px;"
        )
        col.addWidget(title)

        self.value_label = QLabel(value)
        self.value_label.setStyleSheet(
            f"color: {accent}; font-family: '{Fonts.mono()}'; font-size: 23px; font-weight: 800;"
        )
        col.addWidget(self.value_label)

        if caption:
            caption_label = QLabel(caption)
            caption_label.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 11px;")
            col.addWidget(caption_label)
        layout.addLayout(col, 1)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class DashboardPage(QWidget):
    """Landing page with hero, live stats, quick actions and tool catalog."""

    navigate = pyqtSignal(str)

    def __init__(self, page_map=None, parent=None) -> None:
        super().__init__(parent)
        self._page_map = page_map or {}
        self._log_series: List[float] = [0.0]
        self._build()
        self.refresh()
        self._dashboard_timer = QTimer(self)
        self._dashboard_timer.timeout.connect(self._refresh_logs_stat)
        self._dashboard_timer.start(5000)

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 16)
        root.setSpacing(14)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content = QWidget()
        col = QVBoxLayout(content)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(14)

        # -- header --
        self.header = PageHeader(
            "Dashboard",
            "Command centre for your Kali Forge toolkit — availability, activity and quick launches.",
            icon_name="dashboard",
        )
        col.addWidget(self.header)

        # -- hero --
        self.hero = HeroBanner()
        col.addWidget(self.hero)

        # -- stat tiles --
        stats = QGridLayout()
        stats.setSpacing(12)
        self.stat_tools = StatTile("Kali tools detected", "0/0", Palette.ACCENT, "installed on PATH", "scan")
        self.stat_ready = StatTile("Built-in analyzers", "6", Palette.BLUE, "zero dependencies", "bolt")
        self.stat_logs = StatTile("Saved logs", "0", Palette.GREEN, "~/.kali-forge/logs", "list")
        self.stat_priv = StatTile("Privilege level", "USER", Palette.AMBER, "sudo for root tools", "shield")
        for index, tile in enumerate((self.stat_tools, self.stat_ready, self.stat_logs, self.stat_priv)):
            stats.addWidget(tile, 0, index)
            stats.setColumnStretch(index, 1)
        col.addLayout(stats)

        # -- main split: quick actions (left) + catalog & charts (right) --
        body = QHBoxLayout()
        body.setSpacing(14)

        left = QVBoxLayout()
        left.setSpacing(14)

        quick = Card("Quick actions", "Jump straight into the most-used modules.", "sparkle", Palette.ACCENT)
        grid = QGridLayout()
        grid.setSpacing(10)
        tiles = [
            ("scan", "Port Scanner", "TCP connect scan", "scan", Palette.ACCENT),
            ("dns", "DNS Lookup", "A · AAAA · MX · TXT", "dns", Palette.BLUE),
            ("tls", "TLS Cert", "Chain & fingerprint", "tls", Palette.MAGENTA),
            ("headers", "HTTP Headers", "Security grade", "headers", Palette.AMBER),
            ("subdomains", "Subdomains", "DNS enumeration", "subdomains", Palette.CYAN),
            ("passwords", "Password Lab", "Hash & strength", "passwords", Palette.PURPLE),
            ("nmap", "Nmap", "Classic scanner", "nmap", Palette.RED),
            ("launcher", "Tool Launcher", "~40 Kali tools", "launcher", Palette.GREEN),
            ("academy", "Kali Academy", "Learn every tool", "academy", Palette.CYAN),
        ]
        for index, (key, title, hint, icon_name, accent) in enumerate(tiles):
            tile = IconTile(icon_name, title, hint, accent)
            tile.clicked.connect(lambda k=key: self.navigate.emit(k))
            grid.addWidget(tile, index // 2, index % 2)
            grid.setColumnStretch(index % 2, 1)
        quick.body.addLayout(grid)
        left.addWidget(quick)

        # activity card
        activity = Card("Activity", "Saved run logs over recent sessions.", "bolt", Palette.GREEN)
        self.activity_bars = ActivityBars(24, Palette.ACCENT)
        activity.body.addWidget(self.activity_bars)
        self.activity_caption = QLabel("No runs logged yet — launch any module to see activity here.")
        self.activity_caption.setObjectName("cardHint")
        self.activity_caption.setWordWrap(True)
        activity.body.addWidget(self.activity_caption)
        left.addWidget(activity)

        before = Card("Before you begin", "", "warning", Palette.AMBER)
        info = QLabel(
            "Kali Forge is for <b>authorized security testing and education only</b>. "
            "Only scan, enumerate or test systems you own or have explicit written permission to assess.\n\n"
            "Built-in analyzers work with the Python standard library alone. External tool pages "
            "require the matching package — the app shows the exact install command for anything missing."
        )
        info.setObjectName("infoBanner")
        info.setWordWrap(True)
        info.setTextFormat(Qt.RichText)
        before.body.addWidget(info)
        left.addWidget(before)
        left.addStretch(1)

        left_wrap = QWidget()
        left_wrap.setLayout(left)
        left_wrap.layout().setContentsMargins(0, 0, 0, 0)
        left_wrap.setFixedWidth(420)
        body.addWidget(left_wrap)

        # right column
        right = QVBoxLayout()
        right.setSpacing(14)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(14)

        coverage = Card("Tool coverage", "Installed vs. missing across the catalog.", "bolt_circle", Palette.ACCENT)
        self.donut = DonutChart()
        self.donut.setFixedHeight(158)
        coverage.body.addWidget(self.donut)
        self.coverage_hint = QLabel("")
        self.coverage_hint.setObjectName("cardHint")
        self.coverage_hint.setWordWrap(True)
        coverage.body.addWidget(self.coverage_hint)
        coverage.setFixedWidth(330)
        charts_row.addWidget(coverage)

        gauge_card = Card("Readiness", "", "crosshair", Palette.BLUE)
        self.gauge = RadialGauge(0, 100, Palette.ACCENT, "ready")
        self.gauge.setFixedSize(108, 108)
        gauge_row = QHBoxLayout()
        gauge_row.addStretch(1)
        gauge_row.addWidget(self.gauge)
        gauge_row.addStretch(1)
        gauge_card.body.addLayout(gauge_row)
        self.gauge_hint = QLabel("")
        self.gauge_hint.setObjectName("cardHint")
        self.gauge_hint.setWordWrap(True)
        self.gauge_hint.setAlignment(Qt.AlignCenter)
        gauge_card.body.addWidget(self.gauge_hint)
        charts_row.addWidget(gauge_card, 1)
        right.addLayout(charts_row)

        table_card = Card("Kali tool availability", "Double-click a row to open its tool page.", "list", Palette.ACCENT)
        refresh = make_button("REFRESH", "smallButton", "refresh", Palette.TEXT_DIM, 13)
        refresh.setFixedHeight(28)
        refresh.clicked.connect(self.refresh)
        table_card.add_header_widget(refresh)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["TOOL", "CATEGORY", "STATUS", "INSTALL PACKAGE"])
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(33)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setMinimumHeight(320)
        self.table.cellDoubleClicked.connect(self._on_row_activated)
        table_card.body.addWidget(self.table, 1)
        right.addWidget(table_card, 1)

        right_wrap = QWidget()
        right_wrap.setLayout(right)
        right_wrap.layout().setContentsMargins(0, 0, 0, 0)
        body.addWidget(right_wrap, 1)

        col.addLayout(body)
        col.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------

    def _recent_logs(self) -> List[Tuple[str, float]]:
        """Return (name, mtime) of saved logs, newest first."""
        try:
            if not LOGS_DIR.exists():
                return []
            entries = []
            for path in LOGS_DIR.glob("*.log"):
                try:
                    entries.append((path.name, path.stat().st_mtime))
                except OSError:
                    continue
            entries.sort(key=lambda item: item[1], reverse=True)
            return entries
        except OSError:
            return []

    def _update_activity(self, logs: List[Tuple[str, float]]) -> None:
        buckets = [0] * 12
        stamps = sorted(mtime for _, mtime in logs)
        if stamps:
            newest = stamps[-1]
            span = 3600.0  # one hour window, 5-minute buckets
            for mtime in stamps:
                age = newest - mtime
                index = 11 - int(min(11, max(0, age / span * 12)))
                buckets[index] += 1
        self.activity_bars.set_levels([min(1.0, b / 3.0) for b in buckets])
        if logs:
            newest_name = logs[0][0]
            page = re.sub(r"^\d{8}-\d{6}-", "", newest_name).replace(".log", "")
            self.activity_caption.setText(f"Latest run: {page} · {len(logs)} saved log(s) in ~/.kali-forge/logs")
        else:
            self.activity_caption.setText("No runs logged yet — launch any module to see activity here.")

    def _refresh_logs_stat(self) -> None:
        logs = self._recent_logs()
        self.stat_logs.set_value(str(len(logs)))
        self._update_activity(logs)

    def refresh(self) -> None:
        entries = catalog.CATALOG
        installed = [e for e in entries if catalog.is_installed(e)]
        total = len(entries)
        self.stat_tools.set_value(f"{len(installed)}/{total}")

        is_root = hasattr(os, "geteuid") and os.geteuid() == 0
        self.stat_priv.set_value("ROOT" if is_root else "USER")
        self.header.set_badge("ROOT · KALI" if is_root else "USER · KALI", "installed" if is_root else "builtin")

        logs = self._recent_logs()
        self.stat_logs.set_value(str(len(logs)))
        self._update_activity(logs)

        # donut: categories
        categories: Dict[str, int] = {}
        for entry in entries:
            categories[entry["category"]] = categories.get(entry["category"], 0) + 1
        ordered = sorted(categories.items(), key=lambda kv: -kv[1])
        palette_cycle = [Palette.ACCENT, Palette.ACCENT_2, Palette.BLUE, Palette.MAGENTA,
                         Palette.GREEN, Palette.AMBER, Palette.RED]
        short_names = {
            "Information Gathering": "Info gathering",
            "Web Testing": "Web testing",
            "Password Attacks": "Passwords",
            "Sniffing & Wireless": "Wireless",
            "Exploitation": "Exploitation",
            "Utilities": "Utilities",
        }
        segments = [(short_names.get(name, name), count, palette_cycle[i % len(palette_cycle)])
                    for i, (name, count) in enumerate(ordered[:6])]
        self.donut.set_segments(segments)
        self.coverage_hint.setText(
            f"{len(installed)} of {total} catalog tools available · "
            f"missing tools show their apt install command below."
        )

        # gauge: readiness = built-ins (6) + installed tools, scaled to 100
        readiness = int(round(100 * (min(len(installed), total) / max(total, 1))))
        self.gauge.set_value(readiness, 100, "ready")
        self.gauge_hint.setText(
            f"{len(installed)} tool(s) installed on PATH. "
            "Built-in analyzers are always ready."
        )

        # table
        self.table.setRowCount(total)
        for row, entry in enumerate(entries):
            available = catalog.is_installed(entry)
            name_item = QTableWidgetItem(entry["name"])
            font = name_item.font()
            font.setBold(True)
            name_item.setFont(font)
            cat_item = QTableWidgetItem(entry["category"])
            status_item = QTableWidgetItem("● installed" if available else "○ missing")
            status_item.setForeground(QColor(Palette.GREEN if available else Palette.AMBER))
            pkg_item = QTableWidgetItem(
                entry["package"] if available else f"sudo apt install {entry['package']}"
            )
            pkg_item.setForeground(QColor(Palette.TEXT_DIM if available else Palette.BLUE))
            for index, item in enumerate((name_item, cat_item, status_item, pkg_item)):
                self.table.setItem(row, index, item)
            self.table.item(row, 0).setData(Qt.UserRole, entry["name"])
            self.table.item(row, 0).setToolTip(entry["description"])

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
