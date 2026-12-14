"""Report export — client-ready HTML, Markdown and JSON from the workspace."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QVBoxLayout, QWidget,
)

from kaligui.ui.widgets import Card, make_button, make_combo

from .. import report
from ..theme import Palette
from ..ui.widgets import InfoBanner, Page, glyph_label, show_toast

REPORT_DIR = Path.home() / ".kali-forge-prime" / "reports"


class ReportsPage(Page):
    key = "reports"
    page_title = "Report Studio"
    page_icon = "report"
    page_accent = Palette.GREEN

    def build(self) -> None:
        self.set_subtitle(
            "Generate a client-ready assessment report from the workspace: executive summary, "
            "severity breakdown, findings with evidence and recommendations, and the full asset inventory."
        )
        self._format = "html"

        # ---- readiness banner ---------------------------------------------
        self.ready_banner = InfoBanner("", "info", "report")
        self.body.addWidget(self.ready_banner)

        # ---- summary of what's in the report ------------------------------
        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.stat_labels = {}
        for key, icon_name, caption, color in (
            ("findings", "findings", "Findings", Palette.AMBER),
            ("assets", "graph", "Assets", Palette.BLUE),
            ("ports", "scan", "Open ports", Palette.ACCENT),
            ("score", "shield", "Exposure score", Palette.RED),
        ):
            tile = QFrame()
            tile.setStyleSheet(
                f"QFrame {{ background: {Palette.SURFACE_2}; border: 1px solid {Palette.BORDER}; border-radius: 10px; }}"
            )
            tl = QHBoxLayout(tile)
            tl.setContentsMargins(12, 9, 12, 9)
            tl.setSpacing(10)
            tl.addWidget(glyph_label(icon_name, color, 16, 30, 8, 32))
            col = QVBoxLayout()
            col.setSpacing(0)
            val = QLabel("0")
            val.setStyleSheet(f"color: {color}; font-size: 18px; font-weight: 800; background: transparent; border: none;")
            cap = QLabel(caption.upper())
            cap.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 8px; font-weight: 800; letter-spacing: 1.1px; background: transparent; border: none;")
            col.addWidget(val)
            col.addWidget(cap)
            tl.addLayout(col, 1)
            self.stat_labels[key] = val
            stats.addWidget(tile, 1)
        stats_holder = QWidget()
        stats_holder.setLayout(stats)
        self.body.addWidget(stats_holder)

        # ---- controls -----------------------------------------------------
        ctrl = Card("Export", hint="Choose a format, preview it inline, then save to disk or copy to clipboard.",
                    icon_name="save", accent=Palette.GREEN)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.format_combo = make_combo(["HTML (print-ready report)", "Markdown (notes / wiki)", "JSON (machine-readable)"], 0)
        self.format_combo.setFixedWidth(260)
        self.format_combo.currentIndexChanged.connect(self._format_changed)
        gen_btn = make_button("GENERATE PREVIEW", "ghostButton", "report", Palette.TEXT_DIM, 14)
        gen_btn.clicked.connect(self._generate_preview)
        save_btn = make_button("SAVE REPORT", "primaryButton", "save", "#03131a", 14)
        save_btn.clicked.connect(self._save)
        copy_btn = make_button("COPY", "ghostButton", "copy", Palette.TEXT_DIM, 14)
        copy_btn.clicked.connect(self._copy)
        row.addWidget(QLabel("Format"))
        row.addWidget(self.format_combo)
        row.addStretch(1)
        row.addWidget(gen_btn)
        row.addWidget(copy_btn)
        row.addWidget(save_btn)
        ctrl.body.addLayout(row)
        self.path_label = QLabel(f"Reports are saved under {REPORT_DIR}")
        self.path_label.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 11px; font-family: monospace;")
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        ctrl.body.addWidget(self.path_label)
        self.body.addWidget(ctrl)

        # ---- preview ------------------------------------------------------
        prev_card = Card("Preview", hint="Live preview of the generated document.", icon_name="search", accent=Palette.ACCENT)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setMinimumHeight(360)
        self.preview.setStyleSheet(
            f"QPlainTextEdit {{ background: {Palette.BG_DEEP}; border: 1px solid {Palette.BORDER};"
            " border-radius: 10px; padding: 10px; font-family: monospace; font-size: 11px;"
            f" color: {Palette.TEXT_DIM}; }}"
        )
        prev_card.body.addWidget(self.preview, 1)
        self.body.addWidget(prev_card, 1)
        self.body.addStretch(1)
        self._last_report: Optional[str] = None

    # ------------------------------------------------------------------

    def refresh(self) -> None:
        summary = report._summary(self.state)
        self.stat_labels["findings"].setText(str(summary["findings"]))
        self.stat_labels["assets"].setText(str(summary["assets"]))
        self.stat_labels["ports"].setText(str(summary["ports"]))
        self.stat_labels["score"].setText(f"{summary['risk_score']}/100")
        score = summary["risk_score"]
        score_color = Palette.RED if score >= 70 else Palette.AMBER if score >= 40 else Palette.GREEN
        self.stat_labels["score"].setStyleSheet(
            f"color: {score_color}; font-size: 18px; font-weight: 800; background: transparent; border: none;"
        )
        if summary["findings"] == 0 and summary["assets"] == 0:
            self.ready_banner.set_tone("warn", "warning")
            self.ready_banner.set_text("The workspace is empty. Run the pipeline first so the report has content.")
            self.ready_banner.show()
        else:
            self.ready_banner.set_tone("ok", "report")
            self.ready_banner.set_text(
                f"Ready to export · {summary['findings']} finding(s) across {summary['assets']} asset(s), "
                f"exposure score {summary['risk_score']}/100."
            )
            self.ready_banner.show()
        self._generate_preview()

    def _format_changed(self, index: int) -> None:
        self._format = ["html", "markdown", "json"][index]
        self._generate_preview()

    def _current_text(self) -> str:
        if self._format == "html":
            return report.generate_html(self.state)
        if self._format == "markdown":
            return report.generate_markdown(self.state)
        return report.generate_json(self.state)

    def _generate_preview(self) -> None:
        text = self._current_text()
        self._last_report = text
        # HTML preview: show source up to a sane cap to keep it snappy
        if self._format == "html":
            self.preview.setPlainText(text)
        else:
            self.preview.setPlainText(text)

    def _copy(self) -> None:
        if not self._last_report:
            self._generate_preview()
        QApplication.clipboard().setText(self._last_report or "")
        show_toast(self, "Report copied to clipboard", "success")

    def _save(self) -> None:
        text = self._current_text()
        self._last_report = text
        ext = {"html": "html", "markdown": "md", "json": "json"}[self._format]
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in (self.state.name or "report")).strip("-") or "report"
        try:
            REPORT_DIR.mkdir(parents=True, exist_ok=True)
            target = REPORT_DIR / f"{safe}.{ext}"
            target.write_text(text, encoding="utf-8")
            self.path_label.setText(f"Saved → {target}")
            show_toast(self, f"{self._format.upper()} report saved", "success")
        except OSError as exc:
            show_toast(self, f"Could not save: {exc}", "error")
