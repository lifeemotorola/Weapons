"""Password & hash laboratory — all local, no external tools."""

from __future__ import annotations

from typing import List, Optional

from PyQt5.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

from ..core import netutil
from ..theme import Palette
from ..ui.widgets import (
    Card, PageHeader, SectionLabel, form_grid, make_button, make_checkbox,
    make_combo, make_input, make_label, make_spin,
)
from .base import ToolPage

ALGORITHMS = ["SHA-256", "SHA-512", "SHA-1", "MD5", "SHA3-256", "SHA3-512", "BLAKE2b"]


class PasswordPage(ToolPage):
    """Two built-in utilities: hash a value and analyse password strength."""

    page_icon = "passwords"
    page_accent = Palette.PURPLE

    def __init__(self, parent=None) -> None:
        super().__init__(
            "passwords",
            "Password & Hash Lab",
            "Hash arbitrary text and analyse password strength — entirely offline on your machine.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        # -- hash card --
        hash_card = Card("Hash a value", "Compute a cryptographic digest of any text using Python's hashlib.", "bolt", Palette.ACCENT)
        hash_card.add_header_widget(self._badge_widget("LOCAL ONLY"))

        grid = form_grid()
        self.hash_input = make_input("Text to hash")
        grid.addWidget(make_label("Input text"), 0, 0)
        grid.addWidget(self.hash_input, 0, 1)

        self.algo_combo = make_combo(ALGORITHMS)
        grid.addWidget(make_label("Algorithm"), 1, 0)
        grid.addWidget(self.algo_combo, 1, 1)
        hash_card.body.addLayout(grid)

        row = QHBoxLayout()
        row.addStretch(1)
        self.hash_button = make_button("HASH TEXT", "primaryButton", "bolt", "#03131a", 14)
        self.hash_button.clicked.connect(self._run_hash)
        row.addWidget(self.hash_button)
        hash_card.body.addLayout(row)
        self.add_form_card(hash_card)

        # -- strength card --
        strength_card = Card(
            "Password strength analysis",
            "Estimates entropy from length and character classes, then flags common passwords and patterns.",
            "shield", Palette.MAGENTA,
        )
        strength_card.add_header_widget(self._badge_widget("NEVER LEAVES THIS MACHINE"))

        self.password_input = make_input("Type a password to evaluate")
        self.password_input.setEchoMode(self.password_input.EchoMode.Password)
        strength_card.body.addWidget(make_label("Password"))
        strength_card.body.addWidget(self.password_input)

        show_row = QHBoxLayout()
        self.show_password = make_checkbox("Show password", False)
        self.show_password.stateChanged.connect(self._toggle_echo)
        show_row.addWidget(self.show_password)
        show_row.addStretch(1)
        strength_card.body.addLayout(show_row)

        row2 = QHBoxLayout()
        row2.addStretch(1)
        self.strength_button = make_button("ANALYSE", "primaryButton", "shield", "#03131a", 14)
        self.strength_button.clicked.connect(self._run_strength)
        row2.addWidget(self.strength_button)
        strength_card.body.addLayout(row2)
        self.add_form_card(strength_card)

        self.password_input.returnPressed.connect(self._run_strength)
        self.hash_input.returnPressed.connect(self._run_hash)

    def _badge_widget(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet(
            "color: #4da3ff; border: 1px solid rgba(77,163,255,0.4); border-radius: 9px;"
            " padding: 2px 9px; font-size: 9px; font-weight: 700; letter-spacing: 0.8px;"
        )
        return label

    def _toggle_echo(self, state: int) -> None:
        self.password_input.setEchoMode(
            self.password_input.EchoMode.Normal if state else self.password_input.EchoMode.Password
        )

    def _run_hash(self) -> None:
        if self.is_running():
            return
        self.clear_invalidations()
        text = self.hash_input.text()
        if not text:
            self.mark_invalid(self.hash_input, "Enter some text to hash.")
            return
        self.run_builtin(netutil.hash_text, algorithm=self.algo_combo.currentText(), text=text)

    def _run_strength(self) -> None:
        if self.is_running():
            return
        self.clear_invalidations()
        password = self.password_input.text()
        if not password:
            self.mark_invalid(self.password_input, "Type a password to analyse.")
            return
        self.run_builtin(netutil.password_strength, password=password)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.header.set_badge("BUILT-IN", "builtin")
