"""Main window and application bootstrap for Kali Forge."""

from __future__ import annotations

import os
import sys
from typing import Dict, Optional

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PyQt5.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget,
)

from . import __app_name__, __version__
from .core import catalog
from .pages.builtin_pages import (
    BuiltinScanPage, DnsPage, HeadersPage, SubdomainsPage, TlsPage,
)
from .pages.dashboard import DashboardPage
from .pages.external_pages import (
    GobusterPage, HashcatPage, HydraPage, NmapPage, SqlmapPage,
    TheHarvesterPage, WhoisPage, WpscanPage, NiktoPage,
)
from .pages.launcher import LauncherPage
from .pages.password_page import PasswordPage
from .theme import Palette, apply_theme
from .ui.widgets import Sidebar, TopBar

NAV_GROUPS = [
    ("Overview", [
        ("dashboard", "Dashboard", "◈"),
    ]),
    ("Built-in analyzers", [
        ("scan", "Port Scanner", "◉"),
        ("dns", "DNS Lookup", "◎"),
        ("tls", "TLS Certificate", "◆"),
        ("headers", "HTTP Headers", "⬡"),
        ("subdomains", "Subdomains", "⬢"),
        ("passwords", "Password Lab", "✦"),
    ]),
    ("Kali tools", [
        ("nmap", "Nmap", "▸"),
        ("whois", "Whois", "▸"),
        ("theharvester", "theHarvester", "▸"),
        ("gobuster", "Gobuster", "▸"),
        ("nikto", "Nikto", "▸"),
        ("sqlmap", "SQLMap", "▸"),
        ("hydra", "Hydra", "▸"),
        ("hashcat", "Hashcat", "▸"),
        ("wpscan", "WPScan", "▸"),
    ]),
    ("More", [
        ("launcher", "Tool Launcher", "▶"),
    ]),
]

#: Which page a catalog tool maps to when double-clicked on the dashboard.
TOOL_PAGE_MAP = {
    "nmap": "nmap",
    "whois": "whois",
    "theharvester": "theharvester",
    "gobuster": "gobuster",
    "nikto": "nikto",
    "sqlmap": "sqlmap",
    "hydra": "hydra",
    "hashcat": "hashcat",
    "wpscan": "wpscan",
}


def _make_app_icon() -> QIcon:
    """Draw a simple diamond brand icon in memory (no asset files needed)."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor(Palette.ACCENT))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(6, 6, 52, 52, 14, 14)
    painter.setBrush(QColor("#03131a"))
    font = QFont("DejaVu Sans", 26, QFont.Bold)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "◈")
    painter.end()
    return QIcon(pixmap)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{__app_name__} — Offensive Security Toolkit")
        self.setWindowIcon(_make_app_icon())
        self.resize(1320, 860)
        self.setMinimumSize(1024, 680)

        self._pages: Dict[str, QWidget] = {}
        self._build()
        self._install_shortcuts()
        self.navigate("dashboard")

    # ------------------------------------------------------------------

    def _build(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)

        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.top_bar = TopBar()
        outer.addWidget(self.top_bar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.sidebar = Sidebar(NAV_GROUPS)
        self.sidebar.navigate.connect(self.navigate)
        body.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        self.stack.setObjectName("contentArea")
        body.addWidget(self.stack, 1)

        body_wrap = QWidget()
        body_wrap.setLayout(body)
        body_wrap.layout().setContentsMargins(0, 0, 0, 0)
        outer.addWidget(body_wrap, 1)

        # Register pages lazily via a factory map.
        self._factories = {
            "dashboard": lambda: DashboardPage(page_map=TOOL_PAGE_MAP),
            "scan": lambda: BuiltinScanPage(),
            "dns": lambda: DnsPage(),
            "tls": lambda: TlsPage(),
            "headers": lambda: HeadersPage(),
            "subdomains": lambda: SubdomainsPage(),
            "passwords": lambda: PasswordPage(),
            "nmap": lambda: NmapPage(),
            "whois": lambda: WhoisPage(),
            "theharvester": lambda: TheHarvesterPage(),
            "gobuster": lambda: GobusterPage(),
            "nikto": lambda: NiktoPage(),
            "sqlmap": lambda: SqlmapPage(),
            "hydra": lambda: HydraPage(),
            "hashcat": lambda: HashcatPage(),
            "wpscan": lambda: WpscanPage(),
            "launcher": lambda: LauncherPage(),
        }

        # Wire the dashboard navigation signal when the page is created.
        dashboard = self._ensure_page("dashboard")
        if hasattr(dashboard, "navigate"):
            dashboard.navigate.connect(self.navigate)

        self._refresh_top_bar()

    def _ensure_page(self, key: str) -> QWidget:
        if key not in self._pages:
            factory = self._factories.get(key)
            if factory is None:
                raise KeyError(key)
            page = factory()
            self._pages[key] = page
            self.stack.addWidget(page)
        return self._pages[key]

    # ------------------------------------------------------------------

    def navigate(self, key: str) -> None:
        if key not in self._factories:
            return
        page = self._ensure_page(key)
        self.stack.setCurrentWidget(page)
        self.sidebar.select(key)
        self._refresh_top_bar()

    def _refresh_top_bar(self) -> None:
        entries = catalog.CATALOG
        self.top_bar.set_tool_count(catalog.installed_count(), len(entries))
        self.top_bar.set_root(hasattr(os, "geteuid") and os.geteuid() == 0)

    def _install_shortcuts(self) -> None:
        from PyQt5.QtWidgets import QShortcut
        from PyQt5.QtGui import QKeySequence

        order = [key for _group, entries in NAV_GROUPS for key, _label, _icon in entries]
        # Ctrl+1..9 jump to the first nine pages.
        for index, key in enumerate(order[:9], start=1):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index}"), self)
            shortcut.activated.connect(lambda k=key: self.navigate(k))

        search = QShortcut(QKeySequence("Ctrl+K"), self)
        search.activated.connect(self._focus_search)

    def _focus_search(self) -> None:
        page = self.stack.currentWidget()
        if page is not None and hasattr(page, "search_input"):
            page.search_input.setFocus()
            page.search_input.selectAll()

    def closeEvent(self, event) -> None:  # noqa: N802
        # Stop any running processes cleanly before exiting.
        for page in self._pages.values():
            if hasattr(page, "runner") and page.runner.is_running():
                page.runner.stop()
            if hasattr(page, "builtin") and page.builtin.is_running():
                page.builtin.stop()
        super().closeEvent(event)


def main(argv: Optional[list] = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    # Wayland on Kali can be flaky for Qt5 apps; XWayland (xcb) is the safer default.
    if os.environ.get("WAYLAND_DISPLAY") and "QT_QPA_PLATFORM" not in os.environ:
        os.environ["QT_QPA_PLATFORM"] = "xcb"

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("KaliForge")

    apply_theme(app)

    window = MainWindow()
    window.show()

    # Optional start page: `kali-forge --page nmap`
    if "--page" in argv:
        try:
            target = argv[argv.index("--page") + 1]
            QTimer.singleShot(0, lambda: window.navigate(target))
        except IndexError:
            pass

    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
