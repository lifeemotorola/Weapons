"""Operations dashboard — the command centre of the workspace."""

from __future__ import annotations

import time
from typing import List, Tuple

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from kaligui.ui.widgets import Card, make_button

from ..report import risk_score
from ..state import scope_summary
from ..theme import Palette
from ..ui.charts import AssetGraph, ScoreRing, SeverityBars, Sparkline
from ..ui.widgets import (
    InfoBanner, Page, StatChip, glyph_label, severity_pill, tint,
)


class KeyValue(QWidget):
    """Icon + label + value row used in the workspace card."""

    def __init__(self, icon_name: str, label: str, value: str = "—", color: str = Palette.ACCENT, parent=None) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        row.addWidget(glyph_label(icon_name, color, 14, 26, 7, 28))
        text_col = QVBoxLayout()
        text_col.setSpacing(0)
        cap = QLabel(label.upper())
        cap.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 9px; font-weight: 800; letter-spacing: 1.2px;")
        self.value = QLabel(value)
        self.value.setStyleSheet(f"color: {Palette.TEXT}; font-size: 13px; font-weight: 600;")
        self.value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        text_col.addWidget(cap)
        text_col.addWidget(self.value)
        row.addLayout(text_col, 1)

    def set_value(self, value: str, color: str = "") -> None:
        self.value.setText(value)
        if color:
            self.value.setStyleSheet(f"color: {color}; font-size: 13px; font-weight: 600;")


class MetricCard(QFrame):
    """Compact metric tile: icon chip, big number, caption, optional trend."""

    def __init__(self, icon_name: str, caption: str, accent: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self._accent = accent
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(12)
        lay.addWidget(glyph_label(icon_name, accent, 20, 40, 11, 40), 0, Qt.AlignVCenter)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.value = QLabel("0")
        self.value.setStyleSheet(f"color: {Palette.TEXT}; font-size: 22px; font-weight: 800;")
        cap = QLabel(caption.upper())
        cap.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 9px; font-weight: 800; letter-spacing: 1.3px;")
        col.addWidget(self.value)
        col.addWidget(cap)
        lay.addLayout(col, 1)
        self._spark = None

    def set_value(self, text: str, color: str = "") -> None:
        self.value.setText(text)
        if color:
            self.value.setStyleSheet(f"color: {color}; font-size: 22px; font-weight: 800;")


class QuickAction(QPushButton):
    """Large clickable action with icon and description."""

    def __init__(self, icon_name: str, title: str, hint: str, accent: str, parent=None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(54)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setText("")
        self.setStyleSheet(
            f"QPushButton {{ background: {Palette.SURFACE}; border: 1px solid {Palette.BORDER};"
            f" border-radius: 12px; text-align: left; padding: 0; }}"
            f"QPushButton:hover {{ background: {Palette.SURFACE_2}; border-color: {accent}; }}"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(10)
        lay.addWidget(glyph_label(icon_name, accent, 18, 34, 9, 40))
        col = QVBoxLayout()
        col.setSpacing(1)
        t = QLabel(title)
        t.setStyleSheet(f"color: {Palette.TEXT}; font-size: 12px; font-weight: 700; background: transparent;")
        h = QLabel(hint)
        h.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 10px; background: transparent;")
        for lbl in (t, h):
            lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        col.addWidget(t)
        col.addWidget(h)
        lay.addLayout(col, 1)
        lay.setAlignment(Qt.AlignVCenter)


class DashboardPage(Page):
    key = "dashboard"
    page_title = "Operations Dashboard"
    page_icon = "dashboard"
    page_accent = Palette.ACCENT

    navigate = pyqtSignal(str)

    def build(self) -> None:
        self.set_subtitle(self._subtitle())

        # ---- hero row: score ring + workspace card + quick actions --------
        hero = QHBoxLayout()
        hero.setSpacing(14)

        # score card
        score_card = Card("Exposure Score", hint="Weighted by finding severity.",
                          icon_name="shield", accent=Palette.ACCENT)
        score_row = QHBoxLayout()
        score_row.setSpacing(14)
        self.ring = ScoreRing(0)
        self.ring.setFixedSize(204, 204)
        score_row.addWidget(self.ring)
        sev_col = QVBoxLayout()
        sev_col.setSpacing(6)
        self.sev_bars = SeverityBars()
        self.sev_bars.setMinimumWidth(240)
        sev_col.addWidget(self.sev_bars, 1)
        self.priority_note = QLabel("")
        self.priority_note.setWordWrap(True)
        self.priority_note.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 11px;")
        sev_col.addWidget(self.priority_note)
        score_row.addLayout(sev_col, 1)
        score_card.body.addLayout(score_row)
        hero.addWidget(score_card, 3)

        # workspace card
        ws_card = Card("Active Engagement", hint="Scope governs every scan.",
                       icon_name="engagement", accent=Palette.ACCENT_2)
        self.kv_name = KeyValue("engagement", "Engagement", "My engagement", Palette.ACCENT_2)
        self.kv_client = KeyValue("folder", "Client", "—", Palette.BLUE)
        self.kv_scope = KeyValue("target", "Scope", "No scope defined", Palette.AMBER)
        self.kv_auth = KeyValue("shield", "Authorization", "Not confirmed", Palette.RED)
        for kv in (self.kv_name, self.kv_client, self.kv_scope, self.kv_auth):
            ws_card.body.addWidget(kv)
        ws_card.body.addStretch(1)
        ws_btns = QHBoxLayout()
        btn_edit = make_button("EDIT SCOPE", "ghostButton", "engagement", Palette.TEXT_DIM, 14)
        btn_edit.clicked.connect(lambda: self.navigate.emit("engagements"))
        btn_run = make_button("RUN PIPELINE", "primaryButton", "pipeline", "#03131a", 14)
        btn_run.clicked.connect(lambda: self.navigate.emit("pipeline"))
        ws_btns.addWidget(btn_edit)
        ws_btns.addWidget(btn_run)
        ws_btns.addStretch(1)
        ws_card.body.addLayout(ws_btns)
        ws_card.setMinimumWidth(330)
        hero.addWidget(ws_card, 2)
        hero_holder = QWidget()
        hero_holder.setLayout(hero)
        self.body.addWidget(hero_holder)

        # ---- metric tiles ---------------------------------------------------
        metrics = QHBoxLayout()
        metrics.setSpacing(12)
        self.m_assets = MetricCard("graph", "Assets discovered", Palette.BLUE)
        self.m_ports = MetricCard("scan", "Open ports", Palette.ACCENT)
        self.m_findings = MetricCard("findings", "Findings", Palette.AMBER)
        self.m_critical = MetricCard("bolt", "Critical / high", Palette.RED)
        for m in (self.m_assets, self.m_ports, self.m_findings, self.m_critical):
            metrics.addWidget(m, 1)
        metrics_holder = QWidget()
        metrics_holder.setLayout(metrics)
        self.body.addWidget(metrics_holder)

        # ---- lower grid: asset graph + right column ------------------------
        lower = QHBoxLayout()
        lower.setSpacing(14)

        graph_card = Card("Attack Surface Map", hint="Assets radiate from the engagement hub — click a node to inspect.",
                          icon_name="graph", accent=Palette.BLUE)
        self.graph = AssetGraph()
        self.graph.setMinimumHeight(300)
        self.graph.clicked.connect(lambda host: self.navigate.emit("assets"))
        graph_card.body.addWidget(self.graph, 1)
        lower.addWidget(graph_card, 3)

        right_col = QVBoxLayout()
        right_col.setSpacing(14)

        # quick actions
        qa_card = Card("Quick Actions", hint="Jump straight into a workflow.", icon_name="bolt", accent=Palette.AMBER)
        self.qa_grid = QGridLayout()
        self.qa_grid.setSpacing(8)
        self.qa_grid.setContentsMargins(0, 0, 0, 0)
        actions: List[Tuple[str, str, str, str, str]] = [
            ("pipeline", "pipeline", "Auto-Recon", "DNS · ports · TLS · HTTP", Palette.ACCENT),
            ("scanner", "scan", "Deep Scanner", "Async port scan", Palette.BLUE),
            ("findings", "findings", "Triage", "Severity · status", Palette.AMBER),
            ("reports", "report", "Report Studio", "HTML · MD · JSON", Palette.GREEN),
        ]
        for i, (page_key, icon_name, title, hint, accent) in enumerate(actions):
            btn = QuickAction(icon_name, title, hint, accent)
            btn.clicked.connect(lambda _c=False, k=page_key: self.navigate.emit(k))
            self.qa_grid.addWidget(btn, i // 2, i % 2)
            self.qa_grid.setColumnStretch(i % 2, 1)
        qa_card.body.addLayout(self.qa_grid)
        right_col.addWidget(qa_card)

        # recent findings
        recent_card = Card("Top Findings", hint="Highest severity items awaiting attention.",
                           icon_name="warning", accent=Palette.RED)
        self.recent_box = QVBoxLayout()
        self.recent_box.setSpacing(6)
        recent_card.body.addLayout(self.recent_box)
        right_col.addWidget(recent_card)
        right_col.addStretch(1)

        right_holder = QWidget()
        right_holder.setLayout(right_col)
        right_holder.setMinimumWidth(380)
        lower.addWidget(right_holder, 2)

        lower_holder = QWidget()
        lower_holder.setLayout(lower)
        self.body.addWidget(lower_holder)

        # ---- activity sparkline ---------------------------------------------
        act_card = Card("Workspace Growth", hint="Assets and findings accumulated over time.",
                        icon_name="monitor", accent=Palette.ACCENT_2)
        spark_row = QHBoxLayout()
        spark_row.setSpacing(14)
        self.asset_spark = Sparkline([0.0], Palette.BLUE)
        self.finding_spark = Sparkline([0.0], Palette.AMBER)
        self.asset_spark.setMinimumHeight(54)
        self.finding_spark.setMinimumHeight(54)
        a_col = QVBoxLayout()
        a_lbl = QLabel("ASSETS")
        a_lbl.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 9px; font-weight: 800; letter-spacing: 1.2px;")
        self.asset_spark_count = QLabel("0")
        self.asset_spark_count.setStyleSheet(f"color: {Palette.BLUE}; font-size: 16px; font-weight: 800;")
        a_col.addWidget(a_lbl)
        a_col.addWidget(self.asset_spark_count)
        a_col.addWidget(self.asset_spark, 1)
        f_col = QVBoxLayout()
        f_lbl = QLabel("FINDINGS")
        f_lbl.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 9px; font-weight: 800; letter-spacing: 1.2px;")
        self.finding_spark_count = QLabel("0")
        self.finding_spark_count.setStyleSheet(f"color: {Palette.AMBER}; font-size: 16px; font-weight: 800;")
        f_col.addWidget(f_lbl)
        f_col.addWidget(self.finding_spark_count)
        f_col.addWidget(self.finding_spark, 1)
        spark_row.addLayout(a_col, 1)
        spark_row.addLayout(f_col, 1)
        act_card.body.addLayout(spark_row)
        self.body.addWidget(act_card)

        self.body.addStretch(1)

    def _subtitle(self) -> str:
        return "Engagement overview · scope-gated scanning · assets, findings and reports in one place"

    def refresh(self) -> None:
        state = self.state
        counts = state.severity_counts()
        score = risk_score(counts)
        self.ring.set_score(score)
        self.sev_bars.set_counts(counts)

        total = len(state.findings)
        open_n = state.status_counts().get("open", 0)
        if total == 0:
            self.priority_note.setText("No findings yet. Run the Auto-Recon pipeline against an authorized scope target.")
        else:
            worst_sev = next((s for s in ("critical", "high", "medium", "low", "info") if counts[s]), "info")
            self.priority_note.setText(
                f"{open_n} of {total} finding(s) still open. Highest outstanding severity: "
                f"{worst_sev.upper()} ({counts[worst_sev]})."
            )

        # workspace card
        self.kv_name.set_value(state.name or "Untitled engagement")
        self.kv_client.set_value(state.client or "—")
        if state.scope.is_empty():
            self.kv_scope.set_value("No scope defined", Palette.AMBER)
        else:
            excl = f" · {len(state.scope.exclude)} excluded" if state.scope.exclude else ""
            self.kv_scope.set_value(f"{scope_summary(state.scope)}{excl}", Palette.TEXT)
        if state.authorized:
            self.kv_auth.set_value("Confirmed — scanning enabled", Palette.GREEN)
        else:
            self.kv_auth.set_value("Not confirmed — scanning blocked", Palette.RED)

        # metric tiles
        ports_total = sum(len(a.ports) for a in state.assets.values())
        self.m_assets.set_value(str(len(state.assets)), Palette.BLUE)
        self.m_ports.set_value(str(ports_total), Palette.ACCENT)
        self.m_findings.set_value(str(total), Palette.AMBER)
        crit_high = counts["critical"] + counts["high"]
        self.m_critical.set_value(str(crit_high), Palette.RED if crit_high else Palette.GREEN)

        self.graph.set_data(state.assets, state.findings)

        # recent findings
        self._clear_layout(self.recent_box)
        if not state.findings:
            empty = QLabel("No findings recorded yet.")
            empty.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 12px;")
            self.recent_box.addWidget(empty)
        else:
            order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
            top = sorted(state.findings, key=lambda f: (order.get(f.severity, 9), f.title))[:5]
            for f in top:
                self.recent_box.addWidget(self._finding_row(f))

        # growth sparkline from finding + asset timestamps
        self.asset_spark_count.setText(str(len(state.assets)))
        self.finding_spark_count.setText(str(total))
        self.asset_spark.set_values(self._cumulative([a.last_seen for a in state.assets.values()]))
        self.finding_spark.set_values(self._cumulative([f.created for f in state.findings]))

    def _finding_row(self, finding) -> QWidget:
        row = QFrame()
        row.setStyleSheet(
            f"QFrame {{ background: {Palette.SURFACE_2}; border: 1px solid {Palette.BORDER}; border-radius: 9px; }}"
        )
        lay = QHBoxLayout(row)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(10)
        lay.addWidget(severity_pill(finding.severity))
        col = QVBoxLayout()
        col.setSpacing(0)
        title = QLabel(finding.title)
        title.setStyleSheet(f"color: {Palette.TEXT}; font-size: 12px; font-weight: 600; background: transparent; border: none;")
        title.setToolTip(finding.title)
        target = QLabel(finding.target or "—")
        target.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 10px; font-family: monospace; background: transparent; border: none;")
        col.addWidget(title)
        col.addWidget(target)
        lay.addLayout(col, 1)
        return row

    @staticmethod
    def _cumulative(timestamps: List[float], buckets: int = 18) -> List[float]:
        if not timestamps:
            return [0.0] * buckets
        now = time.time()
        earliest = min(timestamps)
        span = max(1.0, now - earliest)
        # widen to at least an hour so a fresh burst of findings still reads as a ramp
        span = max(span, 3600.0)
        series = [0.0] * buckets
        for ts in timestamps:
            pos = int((ts - earliest) / span * (buckets - 1))
            pos = max(0, min(buckets - 1, pos))
            series[pos] += 1.0
        running = 0.0
        out = []
        for v in series:
            running += v
            out.append(running)
        return out
