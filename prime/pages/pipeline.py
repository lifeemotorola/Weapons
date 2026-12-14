"""Auto-Recon Pipeline — the one-click orchestrated assessment."""

from __future__ import annotations

from typing import List, Optional

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout, QWidget,
)

from kaligui.ui.widgets import Card, Console, make_button, make_input

from ..core.engine import (
    AsyncEngine, PipelineResult, TOP_PORTS, port_list_from_spec, run_pipeline,
)
from ..theme import Palette
from ..ui.widgets import Bus, InfoBanner, Page, glyph_label, show_toast, tint


STAGES = [
    ("dns", "DNS Resolution", "Resolve every in-scope target"),
    ("subdomains", "Subdomain Discovery", "Resolve common labels under each domain"),
    ("scan", "Deep Port Scan", "High-concurrency TCP connect + banner grab"),
    ("tls", "TLS Inspection", "Certificate validity, expiry, protocol"),
    ("headers", "HTTP Analysis", "Security headers, banners, stack disclosure"),
    ("gobuster", "Path Probing", "Probe common + sensitive web paths"),
    ("findings", "Findings Triage", "Auto-create findings and recommendations"),
]


class StageRow(QFrame):
    """One pipeline stage with a state dot, label and description."""

    def __init__(self, icon_name: str, title: str, desc: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("stageRow")
        self._color = Palette.TEXT_MUTE
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(11)
        self.icon_chip = QLabel()
        self.icon_chip.setFixedSize(30, 30)
        self.icon_chip.setAlignment(Qt.AlignCenter)
        self._icon_name = icon_name
        lay.addWidget(self.icon_chip)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.title = QLabel(title)
        self.title.setStyleSheet(f"color: {Palette.TEXT}; font-size: 12px; font-weight: 700;")
        self.desc = QLabel(desc)
        self.desc.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 10px;")
        col.addWidget(self.title)
        col.addWidget(self.desc)
        lay.addLayout(col, 1)
        self.state_label = QLabel("PENDING")
        self.state_label.setStyleSheet(
            f"color: {Palette.TEXT_MUTE}; font-family: monospace; font-size: 9px; font-weight: 800; letter-spacing: 1px;"
        )
        lay.addWidget(self.state_label, 0, Qt.AlignVCenter)
        self.set_state("pending")

    def set_state(self, state: str) -> None:
        colors = {
            "pending": Palette.TEXT_MUTE, "running": Palette.ACCENT,
            "done": Palette.GREEN, "skipped": Palette.TEXT_MUTE, "error": Palette.RED,
        }
        labels = {"pending": "PENDING", "running": "RUNNING", "done": "DONE", "skipped": "SKIPPED", "error": "ERROR"}
        from ..icons import pixmap

        color = colors.get(state, Palette.TEXT_MUTE)
        self._color = color
        self.state_label.setText(labels.get(state, state.upper()))
        self.state_label.setStyleSheet(
            f"color: {color}; font-family: monospace; font-size: 9px; font-weight: 800; letter-spacing: 1px;"
        )
        self.icon_chip.setStyleSheet(f"background: {tint(color, 30)}; border-radius: 9px;")
        self.icon_chip.setPixmap(pixmap(self._icon_name, color, 16, 2, 2.0))
        self.setStyleSheet(
            f"QFrame#stageRow {{ background: {Palette.BG_DEEP}; border: 1px solid {Palette.BORDER};"
            f" border-left: 3px solid {color}; border-radius: 9px; }}"
        )


class PipelinePage(Page):
    key = "pipeline"
    page_title = "Auto-Recon Pipeline"
    page_icon = "pipeline"
    page_accent = Palette.ACCENT

    def build(self) -> None:
        self.set_subtitle(
            "One run chains DNS, subdomain discovery, deep port scanning, TLS inspection, HTTP analysis "
            "and path probing across every authorized target — producing assets and findings as it goes."
        )
        self._engine: Optional[AsyncEngine] = None
        self._running = False
        self._cancel = False

        self.bus = self.bus or Bus()
        self.bus.log_line.connect(self._append_log)
        self.bus.pipeline_done.connect(self._on_done)
        self.bus.pipeline_failed.connect(self._on_failed)

        # ---- control card --------------------------------------------------
        ctrl = Card("Launch", hint="Scope is re-checked at every stage. Targets come from the Engagement workspace.",
                    icon_name="rocket", accent=Palette.ACCENT)
        opts = QGridLayout()
        opts.setHorizontalSpacing(16)
        opts.setVerticalSpacing(8)
        opts.setColumnStretch(1, 1)

        opts.addWidget(self._lbl("Port set"), 0, 0)
        self.port_spec = make_input("leave blank for the built-in top-port set", "")
        self.port_spec.setToolTip("Examples: 22,80,443 or 8000-8010 or 1-1024")
        opts.addWidget(self.port_spec, 0, 1)

        opts.addWidget(self._lbl("Scan profile"), 1, 0)
        from kaligui.ui.widgets import make_combo

        self.timeout_combo = make_combo(["Fast (0.5 s connect timeout)", "Balanced (0.8 s)", "Patient (1.5 s)"], 1)
        opts.addWidget(self.timeout_combo, 1, 1)

        ctrl.body.addLayout(opts)

        self.cb_sub = QCheckBox("Subdomain discovery")
        self.cb_sub.setChecked(True)
        self.cb_tls = QCheckBox("TLS inspection")
        self.cb_tls.setChecked(True)
        self.cb_web = QCheckBox("HTTP analysis")
        self.cb_web.setChecked(True)
        self.cb_paths = QCheckBox("Path probing")
        self.cb_paths.setChecked(True)
        cb_row = QHBoxLayout()
        cb_row.setSpacing(18)
        for cb in (self.cb_sub, self.cb_tls, self.cb_web, self.cb_paths):
            cb_row.addWidget(cb)
        cb_row.addStretch(1)
        ctrl.body.addLayout(cb_row)

        self.scope_banner = InfoBanner("", "warn", "shield", "OPEN ENGAGEMENTS")
        self.scope_banner.action_clicked.connect(lambda: self._go("engagements"))
        ctrl.body.addWidget(self.scope_banner)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(10)
        ctrl.body.addWidget(self.progress)

        self.status_label = QLabel("Idle — ready to run.")
        self.status_label.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px; font-family: monospace;")
        ctrl.body.addWidget(self.status_label)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.run_btn = make_button("RUN PIPELINE", "primaryButton", "play", "#03131a", 15)
        self.run_btn.clicked.connect(self.start)
        self.cancel_btn = make_button("CANCEL", "dangerButton", "stop", Palette.RED, 14)
        self.cancel_btn.clicked.connect(self.cancel)
        self.cancel_btn.setEnabled(False)
        clear_btn = make_button("CLEAR LOG", "ghostButton", "trash", Palette.TEXT_DIM, 14)
        clear_btn.clicked.connect(lambda: self.console.clear_output())
        btn_row.addWidget(self.run_btn)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(clear_btn)
        btn_row.addStretch(1)
        ctrl.body.addLayout(btn_row)

        self.body.addWidget(ctrl)

        # ---- main split: stages + console ---------------------------------
        main = QHBoxLayout()
        main.setSpacing(14)

        stage_card = Card("Stages", hint="Live progress through each phase.", icon_name="flow", accent=Palette.ACCENT_2)
        self.stage_rows: List[StageRow] = []
        for icon_name, title, desc in STAGES:
            row = StageRow(icon_name, title, desc)
            self.stage_rows.append(row)
            stage_card.body.addWidget(row)
        stage_card.body.addStretch(1)
        stage_card.setMinimumWidth(310)
        main.addWidget(stage_card, 1)

        console_card = Card("Pipeline Console", hint="Streaming output from the asyncio engine.", icon_name="terminal",
                            accent=Palette.BLUE)
        self.console = Console()
        self.console.setMinimumHeight(380)
        console_card.body.addWidget(self.console, 1)
        main.addWidget(console_card, 2)

        main_holder = QWidget()
        main_holder.setLayout(main)
        self.body.addWidget(main_holder, 1)

        # ---- summary card --------------------------------------------------
        self.summary_card = Card("Run Summary", hint="Results from the latest pipeline execution.",
                                 icon_name="report", accent=Palette.GREEN)
        self.summary_box = QHBoxLayout()
        self.summary_box.setSpacing(12)
        self._summary_labels = {}
        for key, icon_name, caption, color in (
            ("hosts", "dns", "Hosts resolved", Palette.BLUE),
            ("scanned", "scan", "Hosts scanned", Palette.ACCENT),
            ("ports", "bolt", "Open ports", Palette.AMBER),
            ("findings", "findings", "New findings", Palette.RED),
            ("skipped", "shield", "Out-of-scope skipped", Palette.TEXT_DIM),
        ):
            tile = QFrame()
            tile.setStyleSheet(
                f"QFrame {{ background: {Palette.SURFACE_2}; border: 1px solid {Palette.BORDER}; border-radius: 10px; }}"
            )
            tl = QHBoxLayout(tile)
            tl.setContentsMargins(11, 9, 11, 9)
            tl.setSpacing(9)
            tl.addWidget(glyph_label(icon_name, color, 15, 28, 8, 30))
            col = QVBoxLayout()
            col.setSpacing(0)
            val = QLabel("—")
            val.setStyleSheet(f"color: {color}; font-size: 17px; font-weight: 800; background: transparent; border: none;")
            cap = QLabel(caption.upper())
            cap.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 8px; font-weight: 800; letter-spacing: 1px; background: transparent; border: none;")
            col.addWidget(val)
            col.addWidget(cap)
            tl.addLayout(col, 1)
            self._summary_labels[key] = val
            self.summary_box.addWidget(tile, 1)
        self.summary_card.body.addLayout(self.summary_box)
        self.body.addWidget(self.summary_card)

        self.body.addStretch(1)
        self._refresh_banner()

    @staticmethod
    def _lbl(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px;")
        return label

    def _go(self, key: str) -> None:
        main = self.window()
        if hasattr(main, "navigate"):
            main.navigate(key)

    # ------------------------------------------------------------------

    def refresh(self) -> None:
        self._refresh_banner()

    def _refresh_banner(self) -> None:
        state = self.state
        problem = None
        if state.scope.is_empty():
            problem = "No scope defined. Add targets and confirm authorization on the Engagements page before running."
        elif not state.authorized:
            problem = "Authorization is not confirmed. Tick the authorization checkbox on the Engagements page to enable scanning."
        if problem:
            self.scope_banner.set_tone("warn", "shield")
            self.scope_banner.set_text(problem)
            self.scope_banner.show()
            if not self._running:
                self.run_btn.setEnabled(False)
        else:
            self.scope_banner.set_tone("ok", "check")
            self.scope_banner.set_text(
                f"Authorized · {len(state.scope.include)} in-scope target(s): "
                + ", ".join(state.scope.include[:4]) + ("…" if len(state.scope.include) > 4 else "")
            )
            self.scope_banner.show()
            if not self._running:
                self.run_btn.setEnabled(True)

    def start(self) -> None:
        if self._running:
            return
        state = self.state
        problem = state.scope_problem(state.scope.include[0]) if state.scope.include else state.scope_problem("x")
        if state.scope.is_empty() or not state.authorized:
            show_toast(self, problem or "Scope is not authorized", "error")
            return
        if problem is not None and state.scope.is_empty():
            show_toast(self, problem, "error")
            return

        spec = self.port_spec.text().strip()
        ports = port_list_from_spec(spec) if spec else list(TOP_PORTS)
        if not ports:
            show_toast(self, "Port specification is invalid", "warn")
            return
        self._running = True
        self._cancel = False
        self.run_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress.setValue(0)
        self.status_label.setText("Running…")
        self.status_label.setStyleSheet(f"color: {Palette.ACCENT}; font-size: 12px; font-family: monospace;")
        for row in self.stage_rows:
            row.set_state("pending")
        if not self.cb_tls.isChecked():
            self.stage_rows[3].set_state("skipped")
        if not self.cb_web.isChecked():
            self.stage_rows[4].set_state("skipped")
            self.stage_rows[5].set_state("skipped")
        if not self.cb_paths.isChecked():
            self.stage_rows[5].set_state("skipped")
        if not self.cb_sub.isChecked():
            self.stage_rows[1].set_state("skipped")

        self._engine = AsyncEngine()
        emit_fn = self._emit_log
        cancel_fn = lambda: self._cancel

        coro = run_pipeline(
            state, emit_fn, cancel_fn,
            discover_subdomains=self.cb_sub.isChecked(),
            ports=ports,
            inspect_web=self.cb_web.isChecked(),
            probe_paths=self.cb_paths.isChecked() and self.cb_web.isChecked(),
            scan_timeout=[0.5, 0.8, 1.5][self.timeout_combo.currentIndex()],
        )
        self._engine.submit(coro, on_done=self._done_cb, on_error=self._error_cb)

    def _emit_log(self, text: str) -> None:
        # Called from the asyncio thread → hop to GUI via queued signal.
        self.bus.log_line.emit(text)

    def _done_cb(self, result) -> None:
        self.bus.pipeline_done.emit(result)

    def _error_cb(self, exc: BaseException) -> None:
        self.bus.pipeline_failed.emit(f"{type(exc).__name__}: {exc}")

    def _append_log(self, text: str) -> None:
        self.console.write_output(text)
        self._track_stage(text)

    def _track_stage(self, text: str) -> None:
        import re as _re

        plain = _re.sub(r"\x1b\[[0-9;]*m", "", text)
        mapping = [
            ("Stage 1 · Resolved", 0, "done"),
            ("Stage 1 ·", 1, "running"),
            ("subdomain(", 1, "running"),
            ("Stage 2 · Port scanning", 2, "running"),
            ("Stage 2 ·", 1, "done"),
            ("TLS:", 3, "running"),
            ("headers missing", 4, "running"),
            ("HTTP ", 4, "running"),
            ("found /", 5, "running"),
            ("Pipeline complete", 6, "done"),
        ]
        for needle, idx, state in mapping:
            if needle in plain and 0 <= idx < len(self.stage_rows):
                if self.stage_rows[idx].state_label.text() != "SKIPPED":
                    if state == "done" or self.stage_rows[idx].state_label.text() != "DONE":
                        self.stage_rows[idx].set_state(state)
                # advance the progress bar as stages progress
                self.progress.setValue(max(self.progress.value(), int((idx + 1) / len(self.stage_rows) * 100)))

    def _on_done(self, result: PipelineResult) -> None:
        self._running = False
        self.run_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress.setValue(100)
        for row in self.stage_rows:
            if row.state_label.text() in ("RUNNING", "PENDING"):
                row.set_state("done")
        self._summary_labels["hosts"].setText(str(result.hosts_found))
        self._summary_labels["scanned"].setText(str(result.hosts_scanned))
        self._summary_labels["ports"].setText(str(result.ports_open))
        self._summary_labels["findings"].setText(str(result.findings_added))
        self._summary_labels["skipped"].setText(str(result.skipped_out_of_scope))
        self.status_label.setText(
            f"Complete in {result.duration:.1f}s — {result.hosts_scanned} host(s) scanned, "
            f"{result.ports_open} open port(s), {result.findings_added} new finding(s)."
        )
        self.status_label.setStyleSheet(f"color: {Palette.GREEN}; font-size: 12px; font-family: monospace;")
        show_toast(self, f"Pipeline complete — {result.findings_added} new finding(s)", "success")
        if self._engine is not None:
            self._engine.shutdown()
            self._engine = None
        self._refresh_banner()

    def _on_failed(self, message: str) -> None:
        self._running = False
        self.run_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.status_label.setText(f"Failed: {message}")
        self.status_label.setStyleSheet(f"color: {Palette.RED}; font-size: 12px; font-family: monospace;")
        self._append_log(f"\x1b[31m[!] Pipeline error: {message}\x1b[0m\n")
        for row in self.stage_rows:
            if row.state_label.text() == "RUNNING":
                row.set_state("error")
        if self._engine is not None:
            self._engine.shutdown()
            self._engine = None
        show_toast(self, "Pipeline failed — see console", "error")

    def cancel(self) -> None:
        if not self._running:
            return
        self._cancel = True
        if self._engine is not None:
            self._engine.cancel()
        self.status_label.setText("Cancelling…")
        # run_pipeline checks is_cancelled() between operations; force a UI reset shortly after
        QTimer.singleShot(1200, self._force_reset_if_stuck)

    def _force_reset_if_stuck(self) -> None:
        if self._running:
            self._running = False
            self.run_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.status_label.setText("Cancelled by user.")
            self.status_label.setStyleSheet(f"color: {Palette.AMBER}; font-size: 12px; font-family: monospace;")
            for row in self.stage_rows:
                if row.state_label.text() == "RUNNING":
                    row.set_state("skipped")
            if self._engine is not None:
                self._engine.shutdown()
                self._engine = None
            self._refresh_banner()
