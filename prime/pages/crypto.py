"""Crypto Lab — JWT decoding, hashing, encoding analysis, entropy."""

from __future__ import annotations

import json
from typing import List

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar,
    QTabWidget, QTextEdit, QVBoxLayout, QWidget,
)

from kaligui.ui.widgets import Card, make_button, make_combo, make_input

from ..core import crypto_lab
from ..theme import Palette
from ..ui.widgets import Page, glyph_label, show_toast, tint


def _mono_box(placeholder: str = "", height: int = 120) -> QPlainTextEdit:
    box = QPlainTextEdit()
    box.setPlaceholderText(placeholder)
    box.setFixedHeight(height)
    box.setStyleSheet("font-family: monospace; font-size: 12px;")
    return box


class ResultBox(QTextEdit):
    """Read-only output box with copy affordance."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setReadOnly(True)
        self.setMinimumHeight(140)
        self.setStyleSheet(
            f"QTextEdit {{ background: {Palette.BG_DEEP}; border: 1px solid {Palette.BORDER};"
            " border-radius: 10px; padding: 10px; font-family: monospace; font-size: 12px;"
            f" color: {Palette.TEXT}; }}"
        )


class CryptoPage(Page):
    key = "crypto"
    page_title = "Crypto Lab"
    page_icon = "crypto"
    page_accent = Palette.ACCENT_2

    def build(self) -> None:
        self.set_subtitle(
            "Decode and inspect tokens, identify hash formats, test encodings and single-byte XOR, "
            "and measure entropy — all offline in-process."
        )

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        from PyQt5.QtGui import QFont

        from ..theme import Fonts

        tabs.tabBar().setFont(Fonts.ui_font(10, QFont.DemiBold))
        tabs.tabBar().setExpanding(False)
        tabs.addTab(self._build_jwt_tab(), "JWT Decoder")
        tabs.addTab(self._build_hash_tab(), "Hash Toolkit")
        tabs.addTab(self._build_encode_tab(), "Encoding / XOR")
        tabs.addTab(self._build_entropy_tab(), "Entropy Meter")
        self.body.addWidget(tabs)

        self.body.addStretch(1)

    # ------------------------------------------------------------------
    # JWT
    # ------------------------------------------------------------------

    def _build_jwt_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(12)

        card = Card("Decode a JSON Web Token", hint="Paste a JWT (with or without a 'Bearer ' prefix). Signatures are decoded but NOT verified.",
                    icon_name="crypto", accent=Palette.ACCENT_2)
        self.jwt_input = _mono_box("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.signature", 92)
        card.body.addWidget(self.jwt_input)

        btn_row = QHBoxLayout()
        decode_btn = make_button("DECODE JWT", "primaryButton", "bolt", "#03131a", 14)
        decode_btn.clicked.connect(self._decode_jwt)
        sample_btn = make_button("LOAD SAMPLE", "ghostButton", "copy", Palette.TEXT_DIM, 14)
        sample_btn.clicked.connect(self._load_jwt_sample)
        btn_row.addWidget(decode_btn)
        btn_row.addWidget(sample_btn)
        btn_row.addStretch(1)
        card.body.addLayout(btn_row)
        lay.addWidget(card)

        out_row = QHBoxLayout()
        out_row.setSpacing(12)

        header_card = Card("Header", icon_name="list", accent=Palette.BLUE)
        self.jwt_header = ResultBox()
        self.jwt_header.setStyleSheet(self.jwt_header.styleSheet().replace("color: #eaf1ff", "color: #4da3ff"))
        header_card.body.addWidget(self.jwt_header)
        out_row.addWidget(header_card, 1)

        payload_card = Card("Payload", icon_name="list", accent=Palette.GREEN)
        self.jwt_payload = ResultBox()
        payload_card.body.addWidget(self.jwt_payload)
        out_row.addWidget(payload_card, 1)

        lay.addLayout(out_row)

        sig_card = Card("Signature & Observations", icon_name="search", accent=Palette.AMBER)
        self.jwt_sig = ResultBox()
        self.jwt_sig.setMinimumHeight(130)
        sig_card.body.addWidget(self.jwt_sig)
        lay.addWidget(sig_card)
        return page

    def _load_jwt_sample(self) -> None:
        self.jwt_input.setPlainText(
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
            "eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyLCJleHAiOjE5OTk5OTk5OTl9."
            "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
        )
        self._decode_jwt()

    def _decode_jwt(self) -> None:
        token = self.jwt_input.toPlainText().strip()
        if not token:
            show_toast(self, "Paste a JWT first", "warn")
            return
        result = crypto_lab.decode_jwt(token)
        if result.get("error"):
            self.jwt_header.setPlainText(result["error"])
            self.jwt_header.setStyleSheet(self.jwt_header.styleSheet().replace("color: #eaf1ff", "color: #ff5d73"))
            self.jwt_payload.clear()
            self.jwt_sig.setPlainText("—")
            return
        self.jwt_header.setPlainText(json.dumps(result["header"], indent=2))
        self.jwt_payload.setPlainText(json.dumps(result["payload"], indent=2))
        lines = ["Signature (hex):", result.get("signature", ""), ""]
        notes = result.get("notes", [])
        if notes:
            lines.append("Observations:")
            lines.extend(f"  • {n}" for n in notes)
        else:
            lines.append("No obvious issues in the decoded claims.")
        self.jwt_sig.setPlainText("\n".join(lines))

    # ------------------------------------------------------------------
    # Hashing
    # ------------------------------------------------------------------

    def _build_hash_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(12)

        card = Card("Hash any text", hint="Pick an algorithm and hash the input. Useful for verifying checksums or generating identifiers.",
                    icon_name="hashcat", accent=Palette.ACCENT)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.hash_input = _mono_box("text to hash…", 92)
        row.addWidget(self.hash_input, 3)
        side = QVBoxLayout()
        side.setSpacing(8)
        self.hash_algo = make_combo([name for name, _ in crypto_lab.HASH_ALGORITHMS], 0)
        side.addWidget(self.hash_algo)
        go_btn = make_button("HASH", "primaryButton", "bolt", "#03131a", 14)
        go_btn.clicked.connect(self._hash_text)
        side.addWidget(go_btn)
        side.addStretch(1)
        row.addLayout(side, 1)
        card.body.addLayout(row)
        self.hash_result = ResultBox()
        self.hash_result.setMinimumHeight(110)
        card.body.addWidget(self.hash_result)
        copy_row = QHBoxLayout()
        copy_btn = make_button("COPY DIGEST", "ghostButton", "copy", Palette.TEXT_DIM, 14)
        copy_btn.clicked.connect(self._copy_digest)
        copy_row.addWidget(copy_btn)
        copy_row.addStretch(1)
        card.body.addLayout(copy_row)
        lay.addWidget(card)
        self._last_digest = ""

        id_card = Card("Identify a hash", hint="Paste a hash to identify its likely algorithm from its format and length, and measure its entropy.",
                       icon_name="search", accent=Palette.AMBER)
        self.hash_identify_input = make_input("paste hash value, e.g. 5d41402abc4b2a76b9719d911017c592")
        id_row = QHBoxLayout()
        id_btn = make_button("IDENTIFY", "primaryButton", "bolt", "#03131a", 14)
        id_btn.clicked.connect(self._identify_hash)
        id_row.addWidget(self.hash_identify_input, 1)
        id_row.addWidget(id_btn)
        id_card.body.addLayout(id_row)
        self.id_output = ResultBox()
        self.id_output.setMinimumHeight(120)
        id_card.body.addWidget(self.id_output)
        lay.addWidget(id_card)
        return page

    def _hash_text(self) -> None:
        text = self.hash_input.toPlainText()
        if not text:
            show_toast(self, "Enter text to hash", "warn")
            return
        name, algo = crypto_lab.HASH_ALGORITHMS[self.hash_algo.currentIndex()]
        digest = crypto_lab.hash_text(algo, text)
        self._last_digest = digest
        self.hash_result.setPlainText(f"{name}\n{digest}")

    def _copy_digest(self) -> None:
        if not self._last_digest:
            return
        QApplication.clipboard().setText(self._last_digest)
        show_toast(self, "Digest copied", "success")

    def _identify_hash(self) -> None:
        value = self.hash_identify_input.text().strip()
        if not value:
            show_toast(self, "Paste a hash to identify", "warn")
            return
        info = crypto_lab.analyze_hash(value)
        if info.get("error"):
            self.id_output.setPlainText(info["error"])
            return
        self.id_output.setPlainText(
            f"Likely algorithm : {info['likely']}\n"
            f"Length           : {info['length']} characters\n"
            f"Hex format       : {'yes' if info['hex'] else 'no'}\n"
            f"Entropy          : {info['entropy']:.2f} bits/char"
        )

    # ------------------------------------------------------------------
    # Encoding
    # ------------------------------------------------------------------

    def _build_encode_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(12)

        card = Card("Identify & decode", hint="Paste a value to try Base64, Base64url, hex, URL encoding, HTML entities and ROT13 — plus a single-byte XOR brute force if hex is detected.",
                    icon_name="bolt", accent=Palette.ACCENT_2)
        self.encode_input = _mono_box("value to inspect…", 100)
        card.body.addWidget(self.encode_input)
        row = QHBoxLayout()
        go_btn = make_button("ANALYSE", "primaryButton", "search", "#03131a", 14)
        go_btn.clicked.connect(self._analyze_encoding)
        row.addWidget(go_btn)
        row.addStretch(1)
        card.body.addLayout(row)
        lay.addWidget(card)

        out_card = Card("Decoded candidates", icon_name="list", accent=Palette.GREEN)
        self.encode_output = ResultBox()
        self.encode_output.setMinimumHeight(220)
        out_card.body.addWidget(self.encode_output)
        lay.addWidget(out_card)
        return page

    def _analyze_encoding(self) -> None:
        value = self.encode_input.toPlainText().strip()
        if not value:
            show_toast(self, "Paste a value first", "warn")
            return
        results = crypto_lab.identify_encoding(value)
        if not results:
            self.encode_output.setPlainText("No common encoding matched this value.")
            return
        blocks = []
        for name, decoded in results:
            blocks.append(f"── {name} ──\n{decoded}")
        self.encode_output.setPlainText("\n\n".join(blocks))

    # ------------------------------------------------------------------
    # Entropy
    # ------------------------------------------------------------------

    def _build_entropy_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(12)

        card = Card("Measure entropy", hint="Shannon entropy in bits per character. High entropy (~4.5+) can suggest encryption, compression or random tokens; low entropy suggests structured text or repetition.",
                    icon_name="graph", accent=Palette.ACCENT)
        self.entropy_input = _mono_box("paste text or data to measure…", 120)
        self.entropy_input.textChanged.connect(self._entropy_changed)
        card.body.addWidget(self.entropy_input)
        lay.addWidget(card)

        out_card = Card("Entropy gauge", icon_name="monitor", accent=Palette.BLUE)
        self.entropy_bar = QProgressBar()
        self.entropy_bar.setRange(0, 100)
        self.entropy_bar.setValue(0)
        self.entropy_bar.setTextVisible(False)
        self.entropy_bar.setFixedHeight(12)
        out_card.body.addWidget(self.entropy_bar)
        self.entropy_value = QLabel("0.00 bits/char")
        self.entropy_value.setStyleSheet(f"color: {Palette.TEXT}; font-size: 20px; font-weight: 800; font-family: monospace;")
        out_card.body.addWidget(self.entropy_value)
        self.entropy_verdict = QLabel("Paste data above to measure its entropy.")
        self.entropy_verdict.setWordWrap(True)
        self.entropy_verdict.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px;")
        out_card.body.addWidget(self.entropy_verdict)
        lay.addWidget(out_card)
        return page

    def _entropy_changed(self) -> None:
        text = self.entropy_input.toPlainText()
        if not text:
            self.entropy_value.setText("0.00 bits/char")
            self.entropy_verdict.setText("Paste data above to measure its entropy.")
            self.entropy_bar.setValue(0)
            self.entropy_value.setStyleSheet(f"color: {Palette.TEXT}; font-size: 20px; font-weight: 800; font-family: monospace;")
            return
        ent = crypto_lab.shannon_entropy(text)
        self.entropy_value.setText(f"{ent:.2f} bits/char")
        frac = min(1.0, ent / 6.0)
        if ent >= 4.5:
            color = Palette.RED
            verdict = "High entropy — likely encrypted, compressed or random data / a random token."
        elif ent >= 3.2:
            color = Palette.AMBER
            verdict = "Medium entropy — mixed text, possibly encoded or a password-like value."
        else:
            color = Palette.GREEN
            verdict = "Low entropy — structured or repetitive text."
        self.entropy_bar.setValue(int(frac * 100))
        self.entropy_value.setStyleSheet(f"color: {color}; font-size: 20px; font-weight: 800; font-family: monospace;")
        self.entropy_verdict.setText(f"{verdict}  ({len(text)} chars, {frac * 100:.0f}% of max)")
        self.entropy_verdict.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 12px;")
