"""Findings triage board — severity, status, evidence, recommendation."""

from __future__ import annotations

from typing import Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from kaligui.ui.widgets import Card, make_button, make_combo, make_input

from ..state import Finding, recommendation_for
from ..theme import Palette
from ..ui.charts import DonutStat
from ..ui.widgets import Page, glyph_label, severity_pill, show_toast, status_pill, tint

SEVERITIES = ["critical", "high", "medium", "low", "info"]
STATUSES = ["open", "triaged", "fixed", "accepted"]


class FindingCard(QFrame):
    """One finding with inline triage controls."""

    def __init__(self, finding: Finding, page: "FindingsPage", parent=None) -> None:
        super().__init__(parent)
        self.finding = finding
        self.page = page
        self.setObjectName("findingCard")
        color = Palette.SEVERITY.get(finding.severity, Palette.TEXT_DIM)
        self.setStyleSheet(
            f"QFrame#findingCard {{ background: {Palette.SURFACE}; border: 1px solid {Palette.BORDER};"
            f" border-left: 4px solid {color}; border-radius: 12px; }}"
            f"QFrame#findingCard:hover {{ border-color: {Palette.BORDER_HI}; }}"
        )
        self._expanded = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 11, 14, 11)
        outer.setSpacing(8)

        # ---- head row -----------------------------------------------------
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(severity_pill(finding.severity))
        col = QVBoxLayout()
        col.setSpacing(1)
        title = QLabel(finding.title)
        title.setWordWrap(True)
        title.setStyleSheet(f"color: {Palette.TEXT}; font-size: 13px; font-weight: 700;")
        meta_bits = [finding.id, finding.target or "no target", f"kind: {finding.kind}"]
        meta = QLabel("  ·  ".join(meta_bits))
        meta.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 10px; font-family: monospace;")
        col.addWidget(title)
        col.addWidget(meta)
        head.addLayout(col, 1)

        self.status_combo = make_combo([s.title() for s in STATUSES])
        self.status_combo.setCurrentIndex(STATUSES.index(finding.status) if finding.status in STATUSES else 0)
        self.status_combo.setFixedWidth(132)
        self.status_combo.setToolTip("Triage status")
        self.status_combo.currentIndexChanged.connect(self._status_changed)
        head.addWidget(self.status_combo, 0, Qt.AlignTop)

        self.sev_combo = make_combo([s.upper() for s in SEVERITIES])
        self.sev_combo.setCurrentIndex(SEVERITIES.index(finding.severity) if finding.severity in SEVERITIES else 4)
        self.sev_combo.setFixedWidth(128)
        self.sev_combo.setToolTip("Adjust severity")
        self.sev_combo.currentIndexChanged.connect(self._severity_changed)
        head.addWidget(self.sev_combo, 0, Qt.AlignTop)

        self.expand_btn = QPushButton("DETAILS")
        self.expand_btn.setObjectName("smallButton")
        self.expand_btn.setCursor(Qt.PointingHandCursor)
        self.expand_btn.setFixedHeight(28)
        self.expand_btn.clicked.connect(self._toggle_expand)
        head.addWidget(self.expand_btn, 0, Qt.AlignTop)

        del_btn = make_button("", "smallButton", "trash", Palette.RED, 13)
        del_btn.setFixedSize(30, 28)
        del_btn.setToolTip("Delete finding")
        del_btn.clicked.connect(self._delete)
        head.addWidget(del_btn, 0, Qt.AlignTop)
        outer.addLayout(head)

        # ---- expandable body ---------------------------------------------
        self.detail = QFrame()
        self.detail.setStyleSheet("QFrame { background: transparent; border: none; }")
        dl = QVBoxLayout(self.detail)
        dl.setContentsMargins(0, 4, 0, 0)
        dl.setSpacing(7)

        dl.addWidget(self._field_label("EVIDENCE"))
        self.evidence_edit = QPlainTextEdit(finding.evidence or "No evidence recorded.")
        self.evidence_edit.setFixedHeight(64)
        self.evidence_edit.setStyleSheet("font-size: 11px;")
        dl.addWidget(self.evidence_edit)

        dl.addWidget(self._field_label("RECOMMENDATION"))
        self.rec_edit = QPlainTextEdit(finding.recommendation or recommendation_for(finding.kind))
        self.rec_edit.setFixedHeight(64)
        self.rec_edit.setStyleSheet("font-size: 11px;")
        dl.addWidget(self.rec_edit)

        save_row = QHBoxLayout()
        save_btn = make_button("SAVE NOTES", "ghostButton", "save", Palette.TEXT_DIM, 13)
        save_btn.setFixedHeight(30)
        save_btn.clicked.connect(self._save_notes)
        save_row.addWidget(save_btn)
        save_row.addStretch(1)
        dl.addLayout(save_row)

        self.detail.hide()
        outer.addWidget(self.detail)

    @staticmethod
    def _field_label(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(
            f"color: {Palette.TEXT_MUTE}; font-size: 9px; font-weight: 800; letter-spacing: 1.3px;"
        )
        return lbl

    def _toggle_expand(self) -> None:
        self._expanded = not self._expanded
        self.detail.setVisible(self._expanded)
        self.expand_btn.setText("HIDE" if self._expanded else "DETAILS")

    def _status_changed(self, index: int) -> None:
        status = STATUSES[index]
        if status != self.finding.status:
            self.page.set_status(self.finding.id, status)

    def _severity_changed(self, index: int) -> None:
        severity = SEVERITIES[index]
        if severity != self.finding.severity:
            self.page.set_severity(self.finding.id, severity)

    def _save_notes(self) -> None:
        self.page.save_notes(self.finding.id, self.evidence_edit.toPlainText(), self.rec_edit.toPlainText())

    def _delete(self) -> None:
        self.page.delete(self.finding.id)


class FindingsPage(Page):
    key = "findings"
    page_title = "Findings Triage"
    page_icon = "findings"
    page_accent = Palette.AMBER

    def build(self) -> None:
        self.set_subtitle(
            "Every automated finding with its severity, triage status, evidence and recommended remediation. "
            "Adjust severity and status, edit notes, and they flow straight into the report."
        )
        self._severity_filter = "all"
        self._status_filter = "all"
        self._source_filter = "all"
        self._search = ""
        self._dirty = True

        # ---- overview strip -------------------------------------------------
        top = QHBoxLayout()
        top.setSpacing(14)

        stat_card = Card("Severity Breakdown", icon_name="findings", accent=Palette.AMBER)
        self.donut = DonutStat([], "FINDINGS")
        self.donut.setFixedSize(150, 150)
        stat_card.body.addWidget(self.donut)
        top.addWidget(stat_card, 0)

        status_card = Card("Triage Status", icon_name="list", accent=Palette.BLUE)
        self.status_rows_box = QVBoxLayout()
        self.status_rows_box.setSpacing(6)
        status_card.body.addLayout(self.status_rows_box)
        status_card.body.addStretch(1)
        top.addWidget(status_card, 1)

        filter_card = Card("Filter", icon_name="search", accent=Palette.ACCENT)
        fgrid = QVBoxLayout()
        fgrid.setSpacing(8)
        self.search_input = make_input("search title, target, evidence…")
        self.search_input.textChanged.connect(self._on_search)
        fgrid.addWidget(self.search_input)
        combo_row = QHBoxLayout()
        combo_row.setSpacing(8)
        self.sev_filter = make_combo(["All severities"] + [s.title() for s in SEVERITIES])
        self.sev_filter.currentIndexChanged.connect(self._on_filters)
        self.status_filter = make_combo(["All statuses"] + [s.title() for s in STATUSES])
        self.status_filter.currentIndexChanged.connect(self._on_filters)
        self.source_filter = make_combo(["All sources", "Automated", "Manual"])
        self.source_filter.currentIndexChanged.connect(self._on_filters)
        combo_row.addWidget(self.sev_filter, 1)
        combo_row.addWidget(self.status_filter, 1)
        combo_row.addWidget(self.source_filter, 1)
        fgrid.addLayout(combo_row)
        filter_card.body.addLayout(fgrid)
        top.addWidget(filter_card, 2)

        top_holder = QWidget()
        top_holder.setLayout(top)
        self.body.addWidget(top_holder)

        # ---- add manual finding -------------------------------------------
        add_card = Card("Add Manual Finding", hint="Record something you observed by hand — it joins the triage board and the report.",
                        icon_name="bolt", accent=Palette.ACCENT_2)
        form = QHBoxLayout()
        form.setSpacing(8)
        self.new_title = make_input("finding title…")
        self.new_target = make_input("target host")
        self.new_target.setFixedWidth(190)
        self.new_sev = make_combo([s.title() for s in SEVERITIES], 2)
        self.new_sev.setFixedWidth(120)
        add_btn = make_button("ADD FINDING", "primaryButton", "bolt", "#03131a", 14)
        add_btn.clicked.connect(self._add_manual)
        form.addWidget(self.new_title, 2)
        form.addWidget(self.new_target, 1)
        form.addWidget(self.new_sev, 0)
        form.addWidget(add_btn, 0)
        add_card.body.addLayout(form)
        self.body.addWidget(add_card)

        # ---- list -----------------------------------------------------------
        self.list_header = QLabel("")
        self.list_header.setStyleSheet(
            f"color: {Palette.TEXT_MUTE}; font-size: 10px; font-weight: 800; letter-spacing: 1.3px;"
        )
        self.body.addWidget(self.list_header)
        self.list_box = QVBoxLayout()
        self.list_box.setSpacing(8)
        self.body.addLayout(self.list_box)
        self.body.addStretch(1)

    # ------------------------------------------------------------------

    def _on_search(self, text: str) -> None:
        self._search = text.strip().lower()
        self._dirty = True
        self._render_list()

    def _on_filters(self) -> None:
        self._severity_filter = self.sev_filter.currentText().lower()
        self._status_filter = self.status_filter.currentText().lower()
        src = self.source_filter.currentText()
        self._source_filter = {"All sources": "all", "Automated": "auto", "Manual": "manual"}.get(src, "all")
        self._dirty = True
        self._render_list()

    def refresh(self) -> None:
        self._render_summary()
        self._render_list()
        self._dirty = False

    def _render_summary(self) -> None:
        counts = self.state.severity_counts()
        self.donut.set_segments(
            [(sev.title(), counts[sev], Palette.SEVERITY[sev]) for sev in SEVERITIES],
            "FINDINGS",
        )
        self._clear_layout(self.status_rows_box)
        status_counts = self.state.status_counts()
        colors = {"open": Palette.RED, "triaged": Palette.AMBER, "fixed": Palette.GREEN, "accepted": Palette.BLUE}
        for status in STATUSES:
            row = QFrame()
            row.setStyleSheet(
                f"QFrame {{ background: {Palette.BG_DEEP}; border: 1px solid {Palette.BORDER}; border-radius: 8px; }}"
            )
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 6, 10, 6)
            rl.setSpacing(9)
            dot = QLabel()
            dot.setFixedSize(10, 10)
            c = colors[status]
            dot.setStyleSheet(f"background: {c}; border-radius: 5px; border: none;")
            rl.addWidget(dot)
            name = QLabel(status.upper())
            name.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 11px; font-weight: 700; background: transparent; border: none;")
            rl.addWidget(name, 1)
            num = QLabel(str(status_counts.get(status, 0)))
            num.setStyleSheet(f"color: {c}; font-family: monospace; font-size: 13px; font-weight: 800; background: transparent; border: none;")
            rl.addWidget(num)
            self.status_rows_box.addWidget(row)

    def _visible_findings(self) -> List[Finding]:
        order = {s: i for i, s in enumerate(SEVERITIES)}
        items = list(self.state.findings)
        if self._severity_filter != "all":
            items = [f for f in items if f.severity == self._severity_filter]
        if self._status_filter != "all":
            items = [f for f in items if f.status == self._status_filter]
        if self._source_filter == "auto":
            items = [f for f in items if f.kind != "manual"]
        elif self._source_filter == "manual":
            items = [f for f in items if f.kind == "manual"]
        if self._search:
            q = self._search
            items = [
                f for f in items
                if q in f.title.lower() or q in f.target.lower() or q in f.evidence.lower() or q in f.kind.lower()
            ]
        items.sort(key=lambda f: (order.get(f.severity, 9), f.status != "open", f.title.lower()))
        return items

    def _render_list(self) -> None:
        self._clear_layout(self.list_box)
        items = self._visible_findings()
        total = len(self.state.findings)
        self.list_header.setText(f"SHOWING {len(items)} OF {total} FINDING(S)")
        if not items:
            empty = QLabel(
                "No findings yet. Run the Auto-Recon Pipeline or Deep Scanner — findings are created automatically."
                if total == 0 else "No findings match the current filters."
            )
            empty.setWordWrap(True)
            empty.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 12px; padding: 16px 4px;")
            self.list_box.addWidget(empty)
            return
        for f in items:
            self.list_box.addWidget(FindingCard(f, self))

    # ---- actions -----------------------------------------------------

    def set_status(self, finding_id: str, status: str) -> None:
        self.state.update_finding(finding_id, status=status)
        show_toast(self, f"{finding_id} → {status}", "info")

    def set_severity(self, finding_id: str, severity: str) -> None:
        self.state.update_finding(finding_id, severity=severity)
        show_toast(self, f"{finding_id} severity → {severity}", "info")

    def save_notes(self, finding_id: str, evidence: str, recommendation: str) -> None:
        self.state.update_finding(finding_id, evidence=evidence.strip(), recommendation=recommendation.strip())
        show_toast(self, f"{finding_id} notes saved", "success")

    def delete(self, finding_id: str) -> None:
        self.state.delete_finding(finding_id)
        show_toast(self, f"{finding_id} deleted", "warn")

    def _add_manual(self) -> None:
        title = self.new_title.text().strip()
        if not title:
            show_toast(self, "Enter a title for the finding", "warn")
            return
        target = self.new_target.text().strip()
        severity = SEVERITIES[self.new_sev.currentIndex()]
        self.state.add_finding(title=title, severity=severity, target=target, kind="manual",
                               evidence="Manually recorded during testing.")
        self.new_title.clear()
        show_toast(self, "Finding added", "success")
