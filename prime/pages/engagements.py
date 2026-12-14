"""Engagement workspace and authorized-scope management."""

from __future__ import annotations

from typing import List

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QVBoxLayout, QWidget,
)

from kaligui.ui.widgets import Card, make_button, make_input

from ..state import Scope, _strip_scheme, matches_entry
from ..theme import Palette
from ..ui.widgets import InfoBanner, Page, glyph_label, show_toast, tint


class ScopePreview(QFrame):
    """Live preview of the parsed include/exclude rules."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setStyleSheet(
            f"QFrame {{ background: {Palette.BG_DEEP}; border: 1px solid {Palette.BORDER}; border-radius: 10px; }}"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(6)
        self.title = QLabel("SCOPE PREVIEW")
        self.title.setStyleSheet(
            f"color: {Palette.TEXT_MUTE}; font-size: 9px; font-weight: 800; letter-spacing: 1.3px;"
            " background: transparent; border: none;"
        )
        lay.addWidget(self.title)
        self.include_box = QHBoxLayout()
        self.include_box.setSpacing(6)
        self.exclude_box = QHBoxLayout()
        self.exclude_box.setSpacing(6)
        lay.addLayout(self.include_box)
        lay.addLayout(self.exclude_box)

    def _clear(self, box) -> None:
        while box.count():
            item = box.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _pill(self, text: str, color: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(
            f"color: {color}; background: {tint(color, 26)};"
            f" border: 1px solid {tint(color, 130)}; border-radius: 10px;"
            " padding: 3px 10px; font-family: monospace; font-size: 11px; font-weight: 600;"
        )
        return lbl

    def update_preview(self, include: List[str], exclude: List[str]) -> None:
        self._clear(self.include_box)
        self._clear(self.exclude_box)
        if not include:
            hint = QLabel("No include rules — scanning is disabled until a target is added.")
            hint.setStyleSheet(f"color: {Palette.AMBER}; font-size: 11px; background: transparent; border: none;")
            self.include_box.addWidget(hint)
        else:
            tag = QLabel("INCLUDE")
            tag.setStyleSheet(
                f"color: {Palette.GREEN}; font-size: 9px; font-weight: 800; letter-spacing: 1px;"
                " background: transparent; border: none;"
            )
            self.include_box.addWidget(tag, 0, Qt.AlignVCenter)
            for rule in include[:8]:
                self.include_box.addWidget(self._pill(rule, Palette.GREEN))
            if len(include) > 8:
                more = QLabel(f"+{len(include) - 8}")
                more.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 11px; background: transparent; border: none;")
                self.include_box.addWidget(more)
            self.include_box.addStretch(1)
        self.exclude_box.setEnabled(bool(exclude))
        if exclude:
            tag = QLabel("EXCLUDE")
            tag.setStyleSheet(
                f"color: {Palette.RED}; font-size: 9px; font-weight: 800; letter-spacing: 1px;"
                " background: transparent; border: none;"
            )
            self.exclude_box.addWidget(tag, 0, Qt.AlignVCenter)
            for rule in exclude[:8]:
                self.exclude_box.addWidget(self._pill(rule, Palette.RED))
            if len(exclude) > 8:
                more = QLabel(f"+{len(exclude) - 8}")
                more.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 11px; background: transparent; border: none;")
                self.exclude_box.addWidget(more)
            self.exclude_box.addStretch(1)


def _rgb(hex_color: str) -> str:
    from PyQt5.QtGui import QColor

    c = QColor(hex_color)
    return f"{c.red()},{c.green()},{c.blue()}"


class EngagementsPage(Page):
    key = "engagements"
    page_title = "Engagement Workspace"
    page_icon = "engagement"
    page_accent = Palette.ACCENT_2

    scope_changed = pyqtSignal()

    def build(self) -> None:
        self.set_subtitle(
            "Name the engagement, define what you are authorized to test, and confirm authorization. "
            "Prime refuses to send traffic anywhere outside this scope."
        )

        # ---- workspace details + authorization -----------------------------
        row = QHBoxLayout()
        row.setSpacing(14)

        ws_card = Card("Workspace Details", hint="Shown in the report header and top bar.",
                       icon_name="engagement", accent=Palette.ACCENT_2)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)
        grid.addWidget(self._label("Engagement name"), 0, 0)
        self.name_input = make_input("e.g. Acme Q1 external assessment", "")
        grid.addWidget(self.name_input, 0, 1)
        grid.addWidget(self._label("Client"), 1, 0)
        self.client_input = make_input("e.g. Acme Corporation", "")
        grid.addWidget(self.client_input, 1, 1)
        ws_card.body.addLayout(grid)

        auth_box = QFrame()
        auth_box.setStyleSheet(
            f"QFrame {{ background: rgba(57, 217, 138, 0.06); border: 1px solid rgba(57, 217, 138, 0.35);"
            " border-radius: 10px; }"
        )
        auth_lay = QHBoxLayout(auth_box)
        auth_lay.setContentsMargins(12, 10, 12, 10)
        auth_lay.setSpacing(10)
        auth_icon = QLabel()
        auth_icon.setPixmap(glyph_label("shield", Palette.GREEN, 16, 26, 7, 30).pixmap())
        auth_lay.addWidget(auth_icon)
        self.auth_check = QCheckBox("I have written authorization to test every target in the scope below")
        self.auth_check.setStyleSheet(
            f"QCheckBox {{ color: {Palette.TEXT}; font-size: 12px; font-weight: 600; background: transparent; }}"
        )
        auth_lay.addWidget(self.auth_check, 1)
        ws_card.body.addWidget(auth_box)

        ws_card.body.addStretch(1)
        save_btn = make_button("SAVE WORKSPACE", "primaryButton", "save", "#03131a", 14)
        save_btn.clicked.connect(self._save)
        reset_btn = make_button("RESET WORKSPACE", "dangerButton", "trash", Palette.RED, 14)
        reset_btn.clicked.connect(self._reset)
        btn_row = QHBoxLayout()
        btn_row.addWidget(save_btn)
        btn_row.addWidget(reset_btn)
        btn_row.addStretch(1)
        ws_card.body.addLayout(btn_row)
        row.addWidget(ws_card, 1)

        # ---- scope card -----------------------------------------------------
        scope_card = Card("Authorized Scope", hint="One rule per line or comma-separated. Supports hosts, URLs, wildcards (*.example.com), exclusions and IPv4 CIDR ranges.",
                          icon_name="target", accent=Palette.GREEN)
        scope_grid = QHBoxLayout()
        scope_grid.setSpacing(12)

        inc_col = QVBoxLayout()
        inc_col.setSpacing(5)
        inc_lbl = QLabel("INCLUDE — authorized targets")
        inc_lbl.setStyleSheet(
            f"color: {Palette.GREEN}; font-size: 10px; font-weight: 800; letter-spacing: 1px;"
        )
        inc_col.addWidget(inc_lbl)
        self.include_edit = QPlainTextEdit()
        self.include_edit.setPlaceholderText("example.com\n*.example.com\n192.168.56.0/24\nhttps://portal.example.com")
        self.include_edit.setMinimumHeight(140)
        inc_col.addWidget(self.include_edit)
        scope_grid.addLayout(inc_col, 1)

        exc_col = QVBoxLayout()
        exc_col.setSpacing(5)
        exc_lbl = QLabel("EXCLUDE — never touched")
        exc_lbl.setStyleSheet(f"color: {Palette.RED}; font-size: 10px; font-weight: 800; letter-spacing: 1px;")
        exc_col.addWidget(exc_lbl)
        self.exclude_edit = QPlainTextEdit()
        self.exclude_edit.setPlaceholderText("dev.example.com\n10.0.0.5\ntest.example.com")
        self.exclude_edit.setMinimumHeight(140)
        exc_col.addWidget(self.exclude_edit)
        scope_grid.addLayout(exc_col, 1)

        scope_card.body.addLayout(scope_grid)

        self.preview = ScopePreview()
        scope_card.body.addWidget(self.preview)

        self.scope_message = InfoBanner("", "info", "shield")
        self.scope_message.hide()
        scope_card.body.addWidget(self.scope_message)

        row.addWidget(scope_card, 2)
        row_holder = QWidget()
        row_holder.setLayout(row)
        self.body.addWidget(row_holder)

        # ---- tester helper ------------------------------------------------
        test_card = Card("Scope Checker", hint="Verify quickly whether a host would be allowed before pointing the pipeline at it.",
                         icon_name="check", accent=Palette.BLUE)
        test_row = QHBoxLayout()
        test_row.setSpacing(10)
        self.test_input = make_input("host or URL to test…")
        self.test_input.returnPressed.connect(self._test_target)
        test_btn = make_button("CHECK", "ghostButton", "check", Palette.TEXT_DIM, 14)
        test_btn.clicked.connect(self._test_target)
        test_row.addWidget(self.test_input, 1)
        test_row.addWidget(test_btn)
        test_card.body.addLayout(test_row)
        self.test_result = QLabel("")
        self.test_result.setWordWrap(True)
        self.test_result.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px;")
        test_card.body.addWidget(self.test_result)
        self.body.addWidget(test_card)

        self.body.addStretch(1)

        # seed from state
        self._load_from_state()
        self.include_edit.textChanged.connect(self._preview_changed)
        self.exclude_edit.textChanged.connect(self._preview_changed)
        self.auth_check.toggled.connect(self._preview_changed)

    @staticmethod
    def _label(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px;")
        return label

    # ------------------------------------------------------------------

    def _load_from_state(self) -> None:
        self.name_input.setText(self.state.name)
        self.client_input.setText(self.state.client)
        self.include_edit.setPlainText("\n".join(self.state.scope.include))
        self.exclude_edit.setPlainText("\n".join(self.state.scope.exclude))
        self.auth_check.setChecked(bool(self.state.authorized))
        self._preview_changed()

    def refresh(self) -> None:
        if self.include_edit.toPlainText() != "\n".join(self.state.scope.include):
            self._load_from_state()

    @staticmethod
    def parse_rules(text: str) -> List[str]:
        rules: List[str] = []
        for chunk in text.replace(",", "\n").replace(";", "\n").splitlines():
            rule = _strip_scheme(chunk)
            if rule and rule not in rules:
                rules.append(rule)
        return rules

    def _preview_changed(self) -> None:
        include = self.parse_rules(self.include_edit.toPlainText())
        exclude = self.parse_rules(self.exclude_edit.toPlainText())
        self.preview.update_preview(include, exclude)
        authorized = self.auth_check.isChecked()
        if not include:
            self.scope_message.set_tone("warn", "warning")
            self.scope_message.set_text("Add at least one in-scope target to enable active scanning.")
            self.scope_message.show()
        elif not authorized:
            self.scope_message.set_tone("warn", "shield")
            self.scope_message.set_text("Scope defined, but authorization is not confirmed — all active scans remain blocked.")
            self.scope_message.show()
        else:
            self.scope_message.set_tone("ok", "check")
            self.scope_message.set_text(
                f"Ready — {len(include)} in-scope rule(s) and {len(exclude)} exclusion(s) active. "
                "Safe to proceed with scanning."
            )
            self.scope_message.show()

    def _save(self) -> None:
        include = self.parse_rules(self.include_edit.toPlainText())
        exclude = self.parse_rules(self.exclude_edit.toPlainText())
        self.state.name = self.name_input.text().strip() or "My engagement"
        self.state.client = self.client_input.text().strip()
        self.state.scope = Scope(include=include, exclude=exclude)
        self.state.authorized = self.auth_check.isChecked()
        self.state.save()
        self.state.changed.emit()
        self.scope_changed.emit()
        show_toast(self, "Workspace saved — scope rules are now enforced", "success")

    def _reset(self) -> None:
        self.state.reset()
        self._load_from_state()
        show_toast(self, "Workspace cleared", "warn")

    def _test_target(self) -> None:
        target = self.test_input.text().strip()
        if not target:
            return
        # evaluate against the *edited* rules, not just the saved ones
        draft = Scope(
            include=self.parse_rules(self.include_edit.toPlainText()),
            exclude=self.parse_rules(self.exclude_edit.toPlainText()),
        )
        cleaned = _strip_scheme(target)
        problem = None
        if draft.is_empty():
            problem = "No targets defined in include list."
        elif not self.auth_check.isChecked():
            problem = "Authorization checkbox is not ticked."
        elif any(matches_entry(cleaned, rule) for rule in draft.exclude):
            problem = f"'{cleaned}' matches an exclusion rule."
        elif not draft.is_allowed(cleaned):
            problem = f"'{cleaned}' is outside the include list."
        if problem:
            self.test_result.setText(f"BLOCKED · {problem}")
            self.test_result.setStyleSheet(f"color: {Palette.RED}; font-size: 12px; font-weight: 600;")
        else:
            self.test_result.setText(f"ALLOWED · '{cleaned}' falls within the authorized scope.")
            self.test_result.setStyleSheet(f"color: {Palette.GREEN}; font-size: 12px; font-weight: 600;")
