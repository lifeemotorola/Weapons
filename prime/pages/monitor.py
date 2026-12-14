"""Connection Monitor — live view of this machine's sockets and listeners."""

from __future__ import annotations

from typing import Dict, List, Optional

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from kaligui.ui.widgets import Card, make_button, make_combo, make_input

from ..core.engine import monitor_snapshot
from ..theme import Palette
from ..ui.widgets import Page, glyph_label, show_toast

STATE_COLORS = {
    "ESTABLISHED": Palette.GREEN,
    "LISTEN": Palette.ACCENT,
    "TIME_WAIT": Palette.TEXT_MUTE,
    "CLOSE_WAIT": Palette.AMBER,
    "SYN_SENT": Palette.BLUE,
    "SYN_RECV": Palette.BLUE,
    "FIN_WAIT1": Palette.AMBER,
    "FIN_WAIT2": Palette.AMBER,
    "LAST_ACK": Palette.AMBER,
    "CLOSING": Palette.AMBER,
    "CLOSE": Palette.TEXT_MUTE,
}


class MiniStat(QFrame):
    def __init__(self, icon_name: str, caption: str, color: str, parent=None) -> None:
        super().__init__(parent)
        self.setStyleSheet(
            f"QFrame {{ background: {Palette.SURFACE_2}; border: 1px solid {Palette.BORDER}; border-radius: 10px; }}"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 9, 12, 9)
        lay.setSpacing(10)
        lay.addWidget(glyph_label(icon_name, color, 16, 30, 8, 32))
        col = QVBoxLayout()
        col.setSpacing(0)
        self.value = QLabel("0")
        self.value.setStyleSheet(f"color: {color}; font-size: 19px; font-weight: 800; background: transparent; border: none;")
        cap = QLabel(caption.upper())
        cap.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 8px; font-weight: 800; letter-spacing: 1.1px; background: transparent; border: none;")
        col.addWidget(self.value)
        col.addWidget(cap)
        lay.addLayout(col, 1)


class MonitorPage(Page):
    key = "monitor"
    page_title = "Connection Monitor"
    page_icon = "monitor"
    page_accent = Palette.CYAN

    def build(self) -> None:
        self.set_subtitle(
            "Live snapshot of TCP and UDP sockets on this machine — active connections and listening ports. "
            "Useful to confirm what the pipeline or your tools connected to."
        )
        self._rows: List[dict] = []
        self._error: Optional[str] = None
        self._auto = True
        self._filter = ""
        self._state_filter = "all"

        # ---- stat tiles -----------------------------------------------------
        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.s_total = MiniStat("monitor", "Total sockets", Palette.CYAN)
        self.s_estab = MiniStat("check", "Established", Palette.GREEN)
        self.s_listen = MiniStat("target", "Listening", Palette.ACCENT)
        self.s_remote = MiniStat("dns", "Unique peers", Palette.ACCENT_2)
        self.s_susp = MiniStat("warning", "Suspicious ports", Palette.RED)
        for s in (self.s_total, self.s_estab, self.s_listen, self.s_remote, self.s_susp):
            stats.addWidget(s, 1)
        stats_holder = QWidget()
        stats_holder.setLayout(stats)
        self.body.addWidget(stats_holder)

        # ---- controls -------------------------------------------------------
        ctrl = Card("Controls", icon_name="refresh", accent=Palette.CYAN)
        row = QHBoxLayout()
        row.setSpacing(9)
        self.search_input = make_input("filter by address, port or state…")
        self.search_input.textChanged.connect(self._on_filter_text)
        self.state_combo = make_combo(["All states", "ESTABLISHED", "LISTEN", "TIME_WAIT", "CLOSE_WAIT", "SYN_SENT"], 0)
        self.state_combo.currentIndexChanged.connect(self._on_state_filter)
        self.state_combo.setFixedWidth(150)
        self.auto_btn = make_button("AUTO-REFRESH: ON", "ghostButton", "clock", Palette.GREEN, 14)
        self.auto_btn.setCheckable(True)
        self.auto_btn.setChecked(True)
        self.auto_btn.clicked.connect(self._toggle_auto)
        refresh_btn = make_button("REFRESH", "ghostButton", "refresh", Palette.TEXT_DIM, 14)
        refresh_btn.clicked.connect(self.refresh_data)
        row.addWidget(self.search_input, 1)
        row.addWidget(self.state_combo)
        row.addWidget(self.auto_btn)
        row.addWidget(refresh_btn)
        ctrl.body.addLayout(row)
        self.source_label = QLabel("")
        self.source_label.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 11px; font-family: monospace;")
        ctrl.body.addWidget(self.source_label)
        self.body.addWidget(ctrl)

        # ---- table ----------------------------------------------------------
        table_card = Card("Sockets", hint="Local and remote endpoints with socket state.", icon_name="list",
                          accent=Palette.CYAN)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["PROTO", "LOCAL ADDRESS", "REMOTE ADDRESS", "STATE", "PID"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setMinimumHeight(360)
        table_card.body.addWidget(self.table, 1)
        self.body.addWidget(table_card, 1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh_data)
        self._timer.setInterval(2000)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.refresh_data()
        if self._auto:
            self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._timer.stop()

    # ------------------------------------------------------------------

    def refresh(self) -> None:
        if not self.isVisible():
            return
        self.refresh_data()

    def _toggle_auto(self) -> None:
        self._auto = self.auto_btn.isChecked()
        self.auto_btn.setText(f"AUTO-REFRESH: {'ON' if self._auto else 'OFF'}")
        if self._auto:
            self._timer.start()
        else:
            self._timer.stop()

    def _on_filter_text(self, text: str) -> None:
        self._filter = text.strip().lower()
        self._render_table()

    def _on_state_filter(self) -> None:
        idx = self.state_combo.currentIndex()
        self._state_filter = "all" if idx == 0 else self.state_combo.currentText()
        self._render_table()

    def refresh_data(self) -> None:
        rows, error = monitor_snapshot()
        self._rows = rows
        self._error = error
        self._update_stats()
        self._render_table()

    def _update_stats(self) -> None:
        rows = self._rows
        established = sum(1 for r in rows if r.get("state") == "ESTABLISHED")
        listening = sum(1 for r in rows if r.get("state") == "LISTEN")
        peers = set()
        suspicious = 0
        for r in rows:
            remote = r.get("remote", "")
            if remote and remote != "*":
                peers.add(remote)
                port_str = remote.rsplit(":", 1)[-1]
                try:
                    if int(port_str) in (4444, 1337, 31337, 6667, 6666, 5555, 9001):
                        suspicious += 1
                except ValueError:
                    pass
            local = r.get("local", "")
            try:
                if r.get("state") == "LISTEN" and int(local.rsplit(":", 1)[-1]) in (4444, 1337, 31337):
                    suspicious += 1
            except (ValueError, IndexError):
                pass
        self.s_total.value.setText(str(len(rows)))
        self.s_estab.value.setText(str(established))
        self.s_listen.value.setText(str(listening))
        self.s_remote.value.setText(str(len(peers)))
        self.s_susp.value.setText(str(suspicious))
        if self._error:
            self.source_label.setText(f"Source: unavailable — {self._error}")
        else:
            active = [r for r in rows if r.get("state") != "LISTEN"]
            self.source_label.setText(
                f"Source: /proc/net · {len(rows)} sockets · {len(active)} active · refreshed live every 2 s"
            )

    def _visible_rows(self) -> List[dict]:
        rows = self._rows
        if self._state_filter != "all":
            rows = [r for r in rows if r.get("state") == self._state_filter]
        if self._filter:
            q = self._filter
            rows = [
                r for r in rows
                if q in r.get("local", "").lower() or q in r.get("remote", "").lower()
                or q in r.get("state", "").lower() or q in r.get("proto", "").lower()
            ]
        rows.sort(key=lambda r: (r.get("state") != "LISTEN", r.get("proto", ""), r.get("local", "")))
        return rows

    def _render_table(self) -> None:
        rows = self._visible_rows()
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            state = r.get("state", "")
            color = STATE_COLORS.get(state, Palette.TEXT_DIM)
            proto = r.get("proto", "")
            from PyQt5.QtGui import QColor

            i0 = QTableWidgetItem(proto.upper())
            i0.setForeground(QColor(Palette.TEXT_MUTE))
            i1 = QTableWidgetItem(r.get("local", ""))
            i1.setForeground(QColor(Palette.ACCENT if state == "LISTEN" else Palette.TEXT))
            remote = r.get("remote", "*")
            i2 = QTableWidgetItem(remote)
            i2.setForeground(QColor(Palette.TEXT_DIM if remote != "*" else Palette.TEXT_MUTE))
            i3 = QTableWidgetItem(state)
            i3.setForeground(QColor(color))
            i4 = QTableWidgetItem(str(r.get("pid", "") or "—"))
            i4.setForeground(QColor(Palette.TEXT_MUTE))
            for col, item in enumerate((i0, i1, i2, i3, i4)):
                self.table.setItem(i, col, item)
