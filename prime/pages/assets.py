"""Asset inventory — every host Prime has discovered, with drill-down detail."""

from __future__ import annotations

from typing import List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from kaligui.ui.widgets import Card, make_button, make_input

from ..state import Asset
from ..theme import Palette
from ..ui.widgets import Page, glyph_label, show_toast, tint


class AssetRow(QFrame):
    """Clickable summary row for one asset."""

    def __init__(self, asset: Asset, finding_count: int, selected: bool, on_click, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("assetRow")
        self.setCursor(Qt.PointingHandCursor)
        self._selected = selected
        self._on_click = on_click
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 9, 12, 9)
        lay.setSpacing(11)

        accent = Palette.BLUE if asset.ports else Palette.TEXT_MUTE
        lay.addWidget(glyph_label("target", accent, 17, 34, 9, 34))

        col = QVBoxLayout()
        col.setSpacing(1)
        host = QLabel(asset.host)
        host.setStyleSheet(f"color: {Palette.TEXT}; font-size: 13px; font-weight: 700;")
        meta_bits = []
        if asset.ip:
            meta_bits.append(asset.ip)
        if asset.ports:
            meta_bits.append(f"{len(asset.ports)} port(s)")
        if asset.urls:
            meta_bits.append(f"{len(asset.urls)} URL(s)")
        if asset.tls:
            meta_bits.append("TLS")
        meta = QLabel(" · ".join(meta_bits) or "no details yet")
        meta.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 10px; font-family: monospace;")
        col.addWidget(host)
        col.addWidget(meta)
        lay.addLayout(col, 1)

        if finding_count:
            badge = QLabel(str(finding_count))
            c = Palette.SEVERITY["high"]
            badge.setAlignment(Qt.AlignCenter)
            badge.setFixedSize(24, 22)
            badge.setStyleSheet(
                f"color: {Palette.SEVERITY['high']}; background: rgba(255,122,69,0.16);"
                " border: 1px solid rgba(255,122,69,0.5); border-radius: 10px;"
                " font-size: 10px; font-weight: 800;"
            )
            lay.addWidget(badge)
        elif asset.ports:
            badge = QLabel(str(len(asset.ports)))
            badge.setAlignment(Qt.AlignCenter)
            badge.setFixedSize(24, 22)
            badge.setStyleSheet(
                f"color: {Palette.ACCENT}; background: rgba(0,217,255,0.12);"
                " border: 1px solid rgba(0,217,255,0.45); border-radius: 10px;"
                " font-size: 10px; font-weight: 800;"
            )
            lay.addWidget(badge)

        border = Palette.ACCENT if selected else Palette.BORDER
        bg = Palette.SURFACE_2 if selected else Palette.SURFACE
        self.setStyleSheet(
            f"QFrame#assetRow {{ background: {bg}; border: 1px solid {border}; border-radius: 10px; }}"
            f"QFrame#assetRow:hover {{ border-color: {Palette.BORDER_HI}; }}"
        )

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._on_click()


class AssetsPage(Page):
    key = "assets"
    page_title = "Asset Inventory"
    page_icon = "graph"
    page_accent = Palette.BLUE

    def build(self) -> None:
        self.set_subtitle(
            "Every host Prime has discovered in this engagement, with its ports, service banners, "
            "web endpoints, TLS certificate and related findings."
        )
        self._selected: Optional[str] = None
        self._filter = ""

        split = QHBoxLayout()
        split.setSpacing(14)

        # ---- left list ------------------------------------------------------
        list_card = Card("Hosts", hint="Select a host to inspect.", icon_name="graph", accent=Palette.BLUE)
        self.search = make_input("filter by host, IP, port or service…")
        self.search.textChanged.connect(self._on_filter)
        list_card.body.addWidget(self.search)
        self.list_box = QVBoxLayout()
        self.list_box.setSpacing(6)
        list_card.body.addLayout(self.list_box)
        list_card.body.addStretch(1)
        self.count_label = QLabel("0 hosts")
        self.count_label.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 11px; font-family: monospace;")
        list_card.body.addWidget(self.count_label)
        list_card.setMinimumWidth(320)
        split.addWidget(list_card, 1)

        # ---- right detail ---------------------------------------------------
        self.detail_card = Card("Asset Detail", hint="Select a host on the left for a full breakdown.",
                                icon_name="search", accent=Palette.ACCENT)
        self.detail_layout = QVBoxLayout()
        self.detail_layout.setSpacing(10)
        self.detail_card.body.addLayout(self.detail_layout)
        split.addWidget(self.detail_card, 2)

        holder = QWidget()
        holder.setLayout(split)
        self.body.addWidget(holder)

    # ------------------------------------------------------------------

    def _on_filter(self, text: str) -> None:
        self._filter = text.strip().lower()
        self._render_list()

    def refresh(self) -> None:
        self._render_list()
        if self._selected and self._selected in self.state.assets:
            self._render_detail(self.state.assets[self._selected])
        else:
            self._selected = None
            self._clear_detail()

    def _matching(self) -> List[Asset]:
        assets = sorted(self.state.assets.values(), key=lambda a: a.host)
        if not self._filter:
            return assets
        out = []
        for a in assets:
            hay = " ".join([a.host, a.ip] + [str(p) for p in a.ports] + list(a.services.values()))
            if self._filter in hay.lower():
                out.append(a)
        return out

    def _render_list(self) -> None:
        self._clear_layout(self.list_box)
        assets = self._matching()
        self.count_label.setText(f"{len(assets)} host(s)" + (f" matching '{self._filter}'" if self._filter else ""))
        if not assets:
            empty = QLabel(
                "No assets yet.\nRun the Auto-Recon Pipeline or Deep Scanner to populate the inventory."
                if not self._filter else "No hosts match your filter."
            )
            empty.setWordWrap(True)
            empty.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 12px; padding: 12px 4px;")
            self.list_box.addWidget(empty)
            return
        finding_counts = {}
        for f in self.state.findings:
            if f.target:
                finding_counts[f.target] = finding_counts.get(f.target, 0) + 1
        for asset in assets:
            row = AssetRow(
                asset, finding_counts.get(asset.host, 0), asset.host == self._selected,
                on_click=lambda h=asset.host: self._select(h),
            )
            self.list_box.addWidget(row)

    def _select(self, host: str) -> None:
        self._selected = host
        self._render_list()
        asset = self.state.assets.get(host)
        if asset is not None:
            self._render_detail(asset)

    def _clear_detail(self) -> None:
        self._clear_layout(self.detail_layout)
        hint = QLabel("Select a host on the left to inspect its ports, services, TLS certificate and findings.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 12px; padding: 8px 2px;")
        self.detail_layout.addWidget(hint)
        self.detail_layout.addStretch(1)

    def _section(self, text: str) -> QLabel:
        lbl = QLabel(text.upper())
        lbl.setStyleSheet(
            f"color: {Palette.TEXT_MUTE}; font-size: 9px; font-weight: 800; letter-spacing: 1.4px; margin-top: 4px;"
        )
        return lbl

    def _kv(self, key: str, value: str, mono: bool = False) -> QWidget:
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        k = QLabel(key)
        k.setFixedWidth(150)
        k.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 11px;")
        v = QLabel(value or "—")
        v.setWordWrap(True)
        v.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.setStyleSheet(
            f"color: {Palette.TEXT}; font-size: 12px;" + (" font-family: monospace;" if mono else "")
        )
        lay.addWidget(k, 0, Qt.AlignTop)
        lay.addWidget(v, 1)
        return row

    def _chip_row(self, items: List[str], color: str) -> QWidget:
        holder = QWidget()
        grid = QHBoxLayout(holder)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        for item in items:
            chip = QLabel(item)
            chip.setStyleSheet(
                f"color: {color}; background: {tint(color, 22)};"
                f" border: 1px solid {tint(color, 110)}; border-radius: 9px;"
                " padding: 2px 9px; font-family: monospace; font-size: 11px;"
            )
            grid.addWidget(chip)
        grid.addStretch(1)
        return holder

    def _render_detail(self, asset: Asset) -> None:
        self._clear_layout(self.detail_layout)
        findings = [f for f in self.state.findings if f.target == asset.host]

        # header line
        head = QFrame()
        head.setStyleSheet(
            f"QFrame {{ background: {Palette.SURFACE_2}; border: 1px solid {Palette.BORDER}; border-radius: 11px; }}"
        )
        hl = QHBoxLayout(head)
        hl.setContentsMargins(12, 10, 12, 10)
        hl.setSpacing(11)
        hl.addWidget(glyph_label("target", Palette.BLUE, 18, 36, 9, 40))
        col = QVBoxLayout()
        col.setSpacing(1)
        host = QLabel(asset.host)
        host.setStyleSheet(f"color: {Palette.TEXT}; font-size: 15px; font-weight: 800; background: transparent; border: none;")
        sub_parts = [asset.ip or "unresolved", f"source: {asset.source}", f"{len(asset.ports)} port(s)"]
        sub = QLabel(" · ".join(sub_parts))
        sub.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 11px; font-family: monospace; background: transparent; border: none;")
        col.addWidget(host)
        col.addWidget(sub)
        hl.addLayout(col, 1)
        copy_btn = make_button("COPY", "smallButton", "copy", Palette.TEXT_DIM, 12)
        copy_btn.setFixedHeight(26)
        copy_btn.clicked.connect(lambda: self._copy(asset.host))
        hl.addWidget(copy_btn)
        self.detail_layout.addWidget(head)

        # ports + services
        self.detail_layout.addWidget(self._section("Open ports & services"))
        if asset.ports:
            port_rows = []
            for p in asset.ports:
                banner = asset.services.get(str(p), "")
                label = f"{p}" + (f"  ·  {banner[:88]}" if banner else "")
                port_rows.append((p, label))
            for p, label in port_rows:
                row = QFrame()
                row.setStyleSheet(
                    f"QFrame {{ background: {Palette.BG_DEEP}; border: 1px solid {Palette.BORDER}; border-radius: 8px; }}"
                )
                rl = QHBoxLayout(row)
                rl.setContentsMargins(10, 6, 10, 6)
                rl.setSpacing(10)
                num = QLabel(f"{p:>5}")
                num.setStyleSheet(
                    f"color: {Palette.ACCENT}; font-family: monospace; font-size: 12px; font-weight: 700;"
                    " background: transparent; border: none;"
                )
                num.setFixedWidth(54)
                rl.addWidget(num)
                txt = QLabel(label.split("·", 1)[1].strip() if "·" in label else "open")
                txt.setStyleSheet(f"color: {Palette.TEXT_DIM}; font-size: 11px; font-family: monospace; background: transparent; border: none;")
                txt.setWordWrap(False)
                rl.addWidget(txt, 1)
                self.detail_layout.addWidget(row)
        else:
            self.detail_layout.addWidget(self._muted("No open ports recorded."))

        # URLs
        if asset.urls:
            self.detail_layout.addWidget(self._section("Web endpoints"))
            for url in asset.urls:
                self.detail_layout.addWidget(self._kv("URL", url, mono=True))

        # TLS
        if asset.tls:
            self.detail_layout.addWidget(self._section("TLS certificate"))
            for key in ("subject", "issuer", "protocol", "cipher", "days_left", "valid", "sha256"):
                if key in asset.tls:
                    self.detail_layout.addWidget(self._kv(key.replace("_", " ").title(), str(asset.tls[key]), mono=True))
            sans = asset.tls.get("sans")
            if sans:
                self.detail_layout.addWidget(self._kv("SANs", str(sans)))

        # findings
        self.detail_layout.addWidget(self._section(f"Findings ({len(findings)})"))
        if findings:
            for f in findings:
                row = QFrame()
                c = Palette.SEVERITY.get(f.severity, Palette.TEXT_DIM)
                row.setStyleSheet(
                    f"QFrame {{ background: {Palette.SURFACE_2}; border: 1px solid {Palette.BORDER};"
                    f" border-left: 3px solid {c}; border-radius: 8px; }}"
                )
                rl = QVBoxLayout(row)
                rl.setContentsMargins(10, 7, 10, 7)
                rl.setSpacing(1)
                t = QLabel(f"{f.title}")
                t.setWordWrap(True)
                t.setStyleSheet(f"color: {Palette.TEXT}; font-size: 12px; font-weight: 600; background: transparent; border: none;")
                meta = QLabel(f"{f.severity.upper()} · {f.status}")
                meta.setStyleSheet(f"color: {c}; font-size: 10px; font-family: monospace; background: transparent; border: none;")
                rl.addWidget(t)
                rl.addWidget(meta)
                self.detail_layout.addWidget(row)
        else:
            self.detail_layout.addWidget(self._muted("No findings recorded against this host."))
        self.detail_layout.addStretch(1)

    def _muted(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {Palette.TEXT_MUTE}; font-size: 12px;")
        return lbl

    def _copy(self, text: str) -> None:
        from PyQt5.QtWidgets import QApplication

        QApplication.clipboard().setText(text)
        show_toast(self, "Host copied", "success")

