"""Main window and application bootstrap for Kali Forge Prime."""

from __future__ import annotations

import os
import sys
from typing import Dict, Optional

from PyQt5.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PyQt5.QtWidgets import (
    QApplication, QGraphicsOpacityEffect, QHBoxLayout, QMainWindow,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import __app_name__, __version__
from .icons import app_icon
from .pages.assets import AssetsPage
from .pages.crypto import CryptoPage
from .pages.dashboard import DashboardPage
from .pages.engagements import EngagementsPage
from .pages.findings import FindingsPage
from .pages.monitor import MonitorPage
from .pages.pipeline import PipelinePage
from .pages.reports import ReportsPage
from .pages.scanner import ScannerPage
from .state import State
from .theme import Palette, apply_theme
from .ui.widgets import Bus, NavSidebar, PrimeTopBar, show_toast

NAV_GROUPS = [
    ("Command", [
        ("dashboard", "Dashboard", "dashboard"),
        ("engagements", "Engagements", "engagement"),
    ]),
    ("Operations", [
        ("pipeline", "Auto-Recon Pipeline", "pipeline"),
        ("scanner", "Deep Scanner", "scan"),
    ]),
    ("Intelligence", [
        ("assets", "Asset Inventory", "graph"),
        ("findings", "Findings Triage", "findings"),
        ("monitor", "Connection Monitor", "monitor"),
    ]),
    ("Utilities", [
        ("crypto", "Crypto Lab", "crypto"),
        ("reports", "Report Studio", "report"),
    ]),
]

PAGE_META = {
    "dashboard": ("Dashboard", "dashboard", "home overview start score"),
    "engagements": ("Engagements", "engagement", "scope authorization workspace target rules"),
    "pipeline": ("Auto-Recon Pipeline", "pipeline", "recon auto scan dns ports tls http run orchestrator"),
    "scanner": ("Deep Scanner", "scan", "ports deep scan banner asyncio connect"),
    "assets": ("Asset Inventory", "graph", "hosts assets services urls tls inventory"),
    "findings": ("Findings Triage", "findings", "vulnerabilities severity status board triage remediation"),
    "monitor": ("Connection Monitor", "monitor", "sockets connections listening network live"),
    "crypto": ("Crypto Lab", "crypto", "jwt hash entropy xor base64 encode decode"),
    "reports": ("Report Studio", "report", "report export html markdown json client deliverable"),
}


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{__app_name__} — Security Operations Platform")
        self.setWindowIcon(app_icon())
        self.resize(1420, 920)
        self.setMinimumSize(1120, 720)

        self.state = State(self)
        self.bus = Bus(self)
        self._pages: Dict[str, QWidget] = {}
        self._anim: Optional[QPropertyAnimation] = None

        self._build()
        self._install_shortcuts()
        self.state.changed.connect(self._on_state_changed)
        self.state.log.connect(self._on_state_log)
        self._refresh_chrome()
        self.navigate("dashboard")

    # ------------------------------------------------------------------

    def _build(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)

        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.top_bar = PrimeTopBar()
        self.top_bar.command_submitted.connect(self._handle_command)
        outer.addWidget(self.top_bar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.sidebar = NavSidebar(NAV_GROUPS)
        self.sidebar.navigate.connect(self.navigate)
        body.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        self.stack.setObjectName("contentArea")
        body.addWidget(self.stack, 1)

        body_wrap = QWidget()
        body_wrap.setLayout(body)
        outer.addWidget(body_wrap, 1)

        self._factories = {
            "dashboard": lambda: DashboardPage(self.state, self.bus),
            "engagements": lambda: EngagementsPage(self.state, self.bus),
            "pipeline": lambda: PipelinePage(self.state, self.bus),
            "scanner": lambda: ScannerPage(self.state, self.bus),
            "assets": lambda: AssetsPage(self.state, self.bus),
            "findings": lambda: FindingsPage(self.state, self.bus),
            "monitor": lambda: MonitorPage(self.state, self.bus),
            "crypto": lambda: CryptoPage(self.state, self.bus),
            "reports": lambda: ReportsPage(self.state, self.bus),
        }

        dashboard = self._ensure_page("dashboard")
        if hasattr(dashboard, "navigate"):
            dashboard.navigate.connect(self.navigate)

    def _ensure_page(self, key: str) -> QWidget:
        if key not in self._pages:
            factory = self._factories.get(key)
            if factory is None:
                raise KeyError(key)
            page = factory()
            self._pages[key] = page
            self.stack.addWidget(page)
            if hasattr(page, "navigate") and not isinstance(page, DashboardPage):
                page.navigate.connect(self.navigate)
        return self._pages[key]

    # ------------------------------------------------------------------

    def navigate(self, key: str, animate: bool = True) -> None:
        if key not in self._factories:
            return
        previous = self.stack.currentWidget()
        page = self._ensure_page(key)
        self.stack.setCurrentWidget(page)
        self.sidebar.select(key)
        self._refresh_chrome()
        if animate and previous is not page:
            self._animate_in(page)

    def _animate_in(self, page: QWidget) -> None:
        try:
            if self._anim is not None:
                self._anim.stop()
            effect = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(effect)
            effect.setOpacity(0.0)
            anim = QPropertyAnimation(effect, b"opacity", self)
            anim.setDuration(200)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.finished.connect(lambda p=page: p.setGraphicsEffect(None))
            anim.start(QPropertyAnimation.DeleteWhenStopped)
            self._anim = anim
        except Exception:  # noqa: BLE001 - animation is cosmetic
            page.setGraphicsEffect(None)

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        QTimer.singleShot(0, self.stack.setFocus)

    # ------------------------------------------------------------------

    def _on_state_changed(self) -> None:
        self._refresh_chrome()

    def _on_state_log(self, text: str) -> None:
        pass

    def _refresh_chrome(self) -> None:
        self.top_bar.refresh(self.state)
        # sidebar badge counts
        findings_count = len(self.state.findings)
        assets_count = len(self.state.assets)
        for key, count, color in (
            ("findings", findings_count, Palette.AMBER),
            ("assets", assets_count, Palette.BLUE),
        ):
            btn = self.sidebar.button(key)
            if btn is not None and count:
                base = btn.text().split("  ·  ")[0]
                btn.setText(f"{base}  ·  {count}")
            elif btn is not None:
                btn.setText(btn.text().split("  ·  ")[0])

    # ------------------------------------------------------------------
    # Command palette
    # ------------------------------------------------------------------

    def _handle_command(self, text: str) -> None:
        query = text.strip().lower()
        if not query:
            return
        if query in ("run", "run pipeline", "recon", "start"):
            self.navigate("pipeline")
            page = self._pages.get("pipeline")
            if page is not None and hasattr(page, "start") and page.run_btn.isEnabled():
                page.start()
            return
        candidates = []
        for key, (title, icon_name, tokens) in PAGE_META.items():
            haystack = f"{title} {key} {tokens}".lower()
            if query in haystack:
                score = 0 if title.lower().startswith(query) else (1 if query in title.lower() else 2)
                candidates.append((score, title, key))
        if not candidates:
            self.show_toast(f"No page matches “{text}”", "warn")
            return
        candidates.sort()
        self.navigate(candidates[0][2])

    # ------------------------------------------------------------------

    def show_toast(self, message: str, tone: str = "info") -> None:
        show_toast(self, message, tone)

    def _install_shortcuts(self) -> None:
        from PyQt5.QtGui import QKeySequence
        from PyQt5.QtWidgets import QShortcut

        order = [key for _group, entries in NAV_GROUPS for key, _label, _icon in entries]
        for index, key in enumerate(order[:9], start=1):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index}"), self)
            shortcut.activated.connect(lambda k=key: self.navigate(k))

        for sequence in ("Ctrl+K", "Ctrl+P"):
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(self._focus_command_bar)

    def _focus_command_bar(self) -> None:
        self.top_bar.command_input.setFocus()
        self.top_bar.command_input.selectAll()

    def closeEvent(self, event) -> None:  # noqa: N802
        for page in self._pages.values():
            engine = getattr(page, "_engine", None)
            if engine is not None:
                try:
                    engine.shutdown()
                except Exception:  # noqa: BLE001
                    pass
        try:
            self.state.save()
        except Exception:  # noqa: BLE001
            pass
        super().closeEvent(event)


def main(argv: Optional[list] = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if os.environ.get("WAYLAND_DISPLAY") and "QT_QPA_PLATFORM" not in os.environ:
        os.environ["QT_QPA_PLATFORM"] = "xcb"

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("KaliForge")
    app.setWindowIcon(app_icon())

    apply_theme(app)

    window = MainWindow()
    window.show()

    if "--page" in argv:
        try:
            target = argv[argv.index("--page") + 1]
            QTimer.singleShot(0, lambda: window.navigate(target))
        except IndexError:
            pass

    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
