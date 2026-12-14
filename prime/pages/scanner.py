"""Deep Scanner — high-concurrency asyncio port scan with banner fingerprinting."""

from __future__ import annotations

from typing import List, Optional, Tuple

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)
from PyQt5.QtWidgets import QHeaderView

from kaligui.ui.widgets import Card, Console, make_button, make_combo, make_input

from ..core.engine import (
    AsyncEngine, RISKY_SERVICES, TOP_PORTS, deep_scan, fingerprint_banner,
    port_list_from_spec, resolve_host,
)
from ..state import _strip_scheme
from ..theme import Palette
from ..ui.widgets import Bus, InfoBanner, Page, glyph_label, show_toast, tint


class ScannerEngine(AsyncEngine):
    """AsyncEngine that skips cancelling the current future.

    The scanner reports fine-grained progress through its own callback; the
    Cancel button flips a flag and resets the UI, letting the in-flight
    gather finish quietly instead of aborting it with CancelledError.
    """

    def cancel(self) -> None:  # noqa: D401
        return None


class ScannerPage(Page):
    key = "scanner"
    page_title = "Deep Scanner"
    page_icon = "scan"
    page_accent = Palette.BLUE

    def build(self) -> None:
        self.set_subtitle(
            "High-concurrency TCP connect scan against a single authorized host. "
            "Open ports are fingerprinted and merged into the asset inventory with optional findings."
        )
        self._engine: Optional[AsyncEngine] = None
        self._running = False
        self._cancel = False
        self._open: List[Tuple[int, str]] = []

        self.bus = self.bus or Bus()
        self.bus.log_line.connect(self._append_log)
        self.bus.generic_done.connect(self._on_done)
        self.bus.generic_failed.connect(self._on_failed)

        # ---- target card ---------------------------------------------------
        card = Card("Target", hint="Resolve and scan one host. Only in-scope, authorized targets are accepted.",
                    icon_name="scan", accent=Palette.BLUE)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)

        grid.addWidget(self._lbl("Host"), 0, 0)
        self.host_input = make_input("example.com or 10.0.0.5")
        self.host_input.textChanged.connect(self._refresh_gate)
        grid.addWidget(self.host_input, 0, 1)

        grid.addWidget(self._lbl("Port set"), 1, 0)
        self.port_mode = make_combo(["Top ports (41)", "Custom list", "1-1024", "1-65535 (slow)"])
        self.port_mode.currentIndexChanged.connect(self._mode_changed)
        grid.addWidget(self.port_mode, 1, 1)

        grid.addWidget(self._lbl("Custom ports"), 2, 0)
        self.custom_ports = make_input("e.g. 22,80,443,8000-8010")
        self.custom_ports.setEnabled(False)
        grid.addWidget(self.custom_ports, 2, 1)

        grid.addWidget(self._lbl("Concurrency"), 3, 0)
        self.concurrency_combo = make_combo(["100 probes", "200 probes", "400 probes", "800 probes"], 1)
        grid.addWidget(self.concurrency_combo, 3, 1)

        grid.addWidget(self._lbl("Timeout"), 4, 0)
        self.timeout_combo = make_combo(["0.4 s", "0.8 s", "1.2 s"], 1)
        grid.addWidget(self.timeout_combo, 4, 1)

        card.body.addLayout(grid)

        cb_row = QHBoxLayout()
        cb_row.setSpacing(18)
        self.cb_banner = QCheckBox("Grab service banners")
        self.cb_banner.setChecked(True)
        self.cb_store = QCheckBox("Merge results into the workspace assets")
        self.cb_store.setChecked(True)
        self.cb_findings = QCheckBox("Create findings for risky services")
        self.cb_findings.setChecked(True)
        for cb in (self.cb_banner, self.cb_store, self.cb_findings):
            cb_row.addWidget(cb)
        cb_row.addStretch(1)
        card.body.addLayout(cb_row)

        self.gate_banner = InfoBanner("", "warn", "shield", "OPEN ENGAGEMENTS")
        self.gate_banner.action_clicked.connect(self._go)
        card.body.addWidget(self.gate_banner)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        card.body.addWidget(self.progress)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.run_btn = make_button("START SCAN", "primaryButton", "play", "#03131a", 15)
        self.run_btn.clicked.connect(self.start)
        self.cancel_btn = make_button("CANCEL", "dangerButton", "stop", Palette.RED, 14)
        self.cancel_btn.clicked.connect(self.cancel)
        self.cancel_btn.setEnabled(False)
        btn_row.addWidget(self.run_btn)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addStretch(1)
        self.status_label = QLabel("Idle.")
        self.status_label.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px; font-family: monospace;")
        btn_row.addWidget(self.status_label)
        card.body.addLayout(btn_row)
        self.body.addWidget(card)

        # ---- results + console ---------------------------------------------
        main = QHBoxLayout()
        main.setSpacing(14)

        res_card = Card("Open Ports", hint="Fingerprinted services from the last run.", icon_name="list", accent=Palette.GREEN)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["PORT", "SERVICE", "BANNER", "RISK"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setMinimumHeight(240)
        self.table.setShowGrid(False)
        res_card.body.addWidget(self.table, 1)
        self.res_summary = QLabel("No scan yet.")
        self.res_summary.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 11px; font-family: monospace;")
        res_card.body.addWidget(self.res_summary)
        main.addWidget(res_card, 3)

        con_card = Card("Console", hint="Scan output.", icon_name="terminal", accent=Palette.ACCENT_2)
        self.console = Console()
        self.console.setMinimumWidth(300)
        con_card.body.addWidget(self.console, 1)
        main.addWidget(con_card, 2)

        holder = QWidget()
        holder.setLayout(main)
        self.body.addWidget(holder, 1)
        self.body.addStretch(1)

        self._refresh_gate()

    @staticmethod
    def _lbl(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px;")
        return label

    def _go(self) -> None:
        main = self.window()
        if hasattr(main, "navigate"):
            main.navigate("engagements")

    def refresh(self) -> None:
        self._refresh_gate()

    def _mode_changed(self, index: int) -> None:
        self.custom_ports.setEnabled(index == 1)

    def _refresh_gate(self) -> None:
        state = self.state
        target = self.host_input.text().strip() if hasattr(self, "host_input") else ""
        if not target:
            problem = None
            if state.scope.is_empty():
                problem = "No scope defined. Open the Engagements page to declare authorized targets first."
            elif not state.authorized:
                problem = "Authorization is not confirmed. Tick the checkbox on the Engagements page."
            if problem:
                self.gate_banner.set_tone("warn", "shield")
                self.gate_banner.set_text(problem)
                self.gate_banner.show()
            else:
                self.gate_banner.hide()
            if not self._running:
                self.run_btn.setEnabled(bool(target))
            return
        host = _strip_scheme(target).split("/")[0].split(":")[0]
        problem = state.scope_problem(host)
        if problem:
            self.gate_banner.set_tone("warn", "shield")
            self.gate_banner.set_text(problem)
            self.gate_banner.show()
            if not self._running:
                self.run_btn.setEnabled(False)
        else:
            self.gate_banner.set_tone("ok", "check")
            self.gate_banner.set_text(f"'{host}' is within the authorized scope.")
            self.gate_banner.show()
            if not self._running:
                self.run_btn.setEnabled(True)

    def _ports(self) -> List[int]:
        mode = self.port_mode.currentIndex()
        if mode == 0:
            return list(TOP_PORTS)
        if mode == 2:
            return list(range(1, 1025))
        if mode == 3:
            return list(range(1, 65536))
        return port_list_from_spec(self.custom_ports.text())

    def start(self) -> None:
        if self._running:
            return
        target = self.host_input.text().strip()
        if not target:
            return
        host = _strip_scheme(target).split("/")[0].split(":")[0]
        problem = self.state.scope_problem(host)
        if problem:
            show_toast(self, problem, "error")
            return
        ports = self._ports()
        if not ports:
            show_toast(self, "Enter at least one valid port", "warn")
            return
        concurrency = [100, 200, 400, 800][self.concurrency_combo.currentIndex()]
        timeout = [0.4, 0.8, 1.2][self.timeout_combo.currentIndex()]
        self._running = True
        self._cancel = False
        self._open = []
        self.table.setRowCount(0)
        self.progress.setValue(0)
        self.run_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.status_label.setText(f"Scanning {host} · {len(ports)} ports…")
        self.status_label.setStyleSheet(f"color: {Palette.ACCENT}; font-size: 12px; font-family: monospace;")
        self.console.write_output(f"\x1b[36m[·] Deep scan · {host} · {len(ports)} ports · concurrency {concurrency}\x1b[0m\n")
        self.bus.log_line.emit(f"Resolving {host}…\n")

        ip_holder = {"ip": ""}

        async def _job():
            ip = await resolve_host(host)
            ip_holder["ip"] = ip or ""
            self.bus.log_line.emit(f"  {host} → {ip or 'unresolved (scanning by name)'}\n")

            def _progress(done: int, total: int, open_count: int) -> None:
                pct = int(done / max(1, total) * 100)
                self.bus.generic_done.emit("progress", (pct, open_count))

            result = await deep_scan(
                host, ports, timeout=timeout, concurrency=concurrency,
                progress=_progress, grab_banner=self.cb_banner.isChecked(),
            )
            return result

        self._engine = ScannerEngine()
        self._engine_ip = ip_holder
        self._engine.submit(
            _job(),
            on_done=lambda res: self.bus.generic_done.emit("scan", res),
            on_error=lambda exc: self.bus.generic_failed.emit("scan", f"{type(exc).__name__}: {exc}"),
        )

    def _append_log(self, text: str) -> None:
        self.console.write_output(text)

    def _on_done(self, kind: str, payload) -> None:
        if kind == "progress":
            pct, open_count = payload
            self.progress.setValue(min(99, int(pct)))
            self.status_label.setText(f"Scanning… {pct}% · {open_count} open so far")
            return
        # scan complete
        self._running = False
        self.run_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress.setValue(100)
        host = _strip_scheme(self.host_input.text().strip()).split("/")[0].split(":")[0]
        self._open = list(payload)
        self._render_results(host, self._open)
        self.status_label.setText(f"Done — {len(self._open)} open port(s) on {host}.")
        self.status_label.setStyleSheet(f"color: {Palette.GREEN}; font-size: 12px; font-family: monospace;")
        if self._engine is not None:
            self._engine.shutdown()
            self._engine = None

    def _on_failed(self, kind: str, message: str) -> None:
        self._running = False
        self.run_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.status_label.setText(f"Failed: {message}")
        self.status_label.setStyleSheet(f"color: {Palette.RED}; font-size: 12px; font-family: monospace;")
        self.console.write_output(f"\x1b[31m[!] {message}\x1b[0m\n")
        if self._engine is not None:
            self._engine.shutdown()
            self._engine = None

    def _render_results(self, host: str, open_results: List[Tuple[int, str]]) -> None:
        risky = {"critical": 0, "high": 0, "medium": 0}
        self.table.setRowCount(len(open_results))
        for row, (port, banner) in enumerate(open_results):
            service = ""
            risk_text = "—"
            risk_color = Palette.TEXT_MUTE
            if port in RISKY_SERVICES:
                svc, severity, _reason = RISKY_SERVICES[port]
                service = svc
                risk_text = (severity or "").upper()
                risk_color = Palette.SEVERITY.get(severity or "info", Palette.TEXT_MUTE)
                if severity in risky:
                    risky[severity] += 1
            elif banner:
                service = fingerprint_banner(banner)
            port_item = QTableWidgetItem(str(port))
            port_item.setForeground(Qt.white)
            svc_item = QTableWidgetItem(service or "—")
            svc_item.setForeground(Palette.ACCENT if service else Palette.TEXT_MUTE)
            ban_item = QTableWidgetItem(banner[:120] if banner else "—")
            ban_item.setForeground(Palette.TEXT_DIM)
            risk_item = QTableWidgetItem(risk_text)
            risk_item.setForeground(Qt.red if risk_text == "CRITICAL" else Palette.TEXT_DIM)
            for col, item in enumerate((port_item, svc_item, ban_item, risk_item)):
                self.table.setItem(row, col, item)
            self.console.write_output(
                f"  \x1b[32m{port:>5} open\x1b[0m" + (f"  {service}" if service else "")
                + (f"  \x1b[90m{banner[:60]}\x1b[0m" if banner else "") + "\n"
            )

        ports = [p for p, _ in open_results]
        self.res_summary.setText(
            f"{len(ports)} open: " + (", ".join(str(p) for p in ports[:24]) + ("…" if len(ports) > 24 else "") if ports else "none")
        )

        if self.cb_store.isChecked() and open_results:
            banners = {str(p): b for p, b in open_results if b}
            self.state.add_ports(host, ports, banners=banners, ip=getattr(self, "_engine_ip", {}).get("ip", ""))
            self.bus.log_line.emit(f"\x1b[32m[✓] {len(ports)} port(s) merged into assets for {host}\x1b[0m\n")
        if self.cb_findings.isChecked():
            added = 0
            for port, _banner in open_results:
                if port not in RISKY_SERVICES:
                    continue
                svc, severity, reason = RISKY_SERVICES[port]
                if not severity:
                    continue
                title = f"Risky service exposed: {svc} (port {port})"
                if not self.state.finding_exists(title, host):
                    self.state.add_finding(
                        title=title, severity=severity, target=host, kind="risky-service",
                        evidence=f"{host}:{port} {svc} — {reason}",
                    )
                    added += 1
            if added:
                self.console.write_output(f"\x1b[33m[!] {added} new finding(s) created from risky services\x1b[0m\n")

    def cancel(self) -> None:
        if not self._running:
            return
        self._cancel = True
        if self._engine is not None:
            self._engine.cancel()
        self.status_label.setText("Cancelling…")
        from PyQt5.QtCore import QTimer

        QTimer.singleShot(800, self._force_cancel)

    def _force_cancel(self) -> None:
        if self._running:
            self._running = False
            self.run_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.status_label.setText("Cancelled.")
            self.status_label.setStyleSheet(f"color: {Palette.AMBER}; font-size: 12px; font-family: monospace;")
            if self._engine is not None:
                self._engine.shutdown()
                self._engine = None
            self._refresh_gate()
