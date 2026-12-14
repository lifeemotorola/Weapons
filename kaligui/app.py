"""Main window and application bootstrap for Kali Forge."""

from __future__ import annotations

import os
import sys
from typing import Dict, Optional

from PyQt5.QtCore import QEasingCurve, Qt, QTimer, QPropertyAnimation
from PyQt5.QtWidgets import (
    QApplication, QGraphicsOpacityEffect, QHBoxLayout, QMainWindow,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import __app_name__, __version__
from .core import catalog
from .icons import app_icon
from .pages.academy import AcademyPage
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
from .ui.widgets import Sidebar, Toast, TopBar

NAV_GROUPS = [
    ("Overview", [
        ("dashboard", "Dashboard", "dashboard"),
        ("academy", "Kali Academy", "academy"),
    ]),
    ("Built-in analyzers", [
        ("scan", "Port Scanner", "scan"),
        ("dns", "DNS Lookup", "dns"),
        ("tls", "TLS Certificate", "tls"),
        ("headers", "HTTP Headers", "headers"),
        ("subdomains", "Subdomains", "subdomains"),
        ("passwords", "Password Lab", "passwords"),
    ]),
    ("Kali tools", [
        ("nmap", "Nmap", "nmap"),
        ("whois", "Whois", "whois"),
        ("theharvester", "theHarvester", "theharvester"),
        ("gobuster", "Gobuster", "gobuster"),
        ("nikto", "Nikto", "nikto"),
        ("sqlmap", "SQLMap", "sqlmap"),
        ("hydra", "Hydra", "hydra"),
        ("hashcat", "Hashcat", "hashcat"),
        ("wpscan", "WPScan", "wpscan"),
    ]),
    ("More", [
        ("launcher", "Tool Launcher", "launcher"),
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

#: Page metadata for the command palette: key -> (title, icon, search tokens)
PAGE_META = {
    "dashboard": ("Dashboard", "dashboard", "home overview start"),
    "academy": ("Kali Academy", "academy", "learn guide tutorial howto explain mentor lessons missions"),
    "scan": ("Port Scanner", "scan", "ports tcp scan nmap banner"),
    "dns": ("DNS Lookup", "dns", "resolve domain records mx txt"),
    "tls": ("TLS Certificate", "tls", "ssl cert https fingerprint"),
    "headers": ("HTTP Security Headers", "headers", "web audit grade csp hsts"),
    "subdomains": ("Subdomain Enumeration", "subdomains", "dns brute labels"),
    "passwords": ("Password & Hash Lab", "passwords", "hash md5 sha strength entropy"),
    "nmap": ("Nmap", "nmap", "port scan service os fingerprint"),
    "whois": ("Whois", "whois", "domain registration ip"),
    "theharvester": ("theHarvester", "theharvester", "osint email subdomain"),
    "gobuster": ("Gobuster", "gobuster", "dir brute force wordlist fuzz vhost"),
    "nikto": ("Nikto", "nikto", "web vulnerability scanner"),
    "sqlmap": ("SQLMap", "sqlmap", "sql injection database"),
    "hydra": ("Hydra", "hydra", "brute force login ssh ftp rdp"),
    "hashcat": ("Hashcat", "hashcat", "crack gpu hash password"),
    "wpscan": ("WPScan", "wpscan", "wordpress plugin theme vulnerability"),
    "launcher": ("Tool Launcher", "launcher", "catalog run binary command"),
}


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{__app_name__} — Offensive Security Toolkit")
        self.setWindowIcon(app_icon())
        self.resize(1360, 880)
        self.setMinimumSize(1080, 700)

        self._pages: Dict[str, QWidget] = {}
        self._anim: Optional[QPropertyAnimation] = None
        self._toast: Optional[Toast] = None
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
        self.top_bar.command_submitted.connect(self._handle_command)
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

        self._factories = {
            "dashboard": lambda: DashboardPage(page_map=TOOL_PAGE_MAP),
            "academy": lambda: AcademyPage(),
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

        dashboard = self._ensure_page("dashboard")
        if hasattr(dashboard, "navigate"):
            dashboard.navigate.connect(self.navigate)

        # Lesson -> tool page navigation from the Academy.
        self._academy_wired = False

        self._refresh_top_bar()

    def _ensure_page(self, key: str) -> QWidget:
        if key not in self._pages:
            factory = self._factories.get(key)
            if factory is None:
                raise KeyError(key)
            page = factory()
            self._pages[key] = page
            self.stack.addWidget(page)
            if hasattr(page, "navigate"):
                page.navigate.connect(self.navigate)
            if hasattr(page, "learn_requested"):
                page.learn_requested.connect(self._on_learn_requested)
        return self._pages[key]

    def _on_learn_requested(self, page_key: str) -> None:
        from .core import academy as academy_data

        lesson = academy_data.lesson_for_page(page_key)
        self.open_lesson(lesson.key if lesson else page_key)

    # ------------------------------------------------------------------

    def open_lesson(self, lesson_key: str) -> None:
        """Navigate to the Academy and open a specific lesson."""
        academy_page = self._ensure_page("academy")
        self.navigate("academy")
        if hasattr(academy_page, "show_lesson"):
            academy_page.show_lesson(lesson_key)

    def navigate(self, key: str, animate: bool = True) -> None:
        if key not in self._factories:
            return
        previous = self.stack.currentWidget()
        page = self._ensure_page(key)
        self.stack.setCurrentWidget(page)
        self.sidebar.select(key)
        self._refresh_top_bar()
        if animate and previous is not page:
            self._animate_in(page)

    def _animate_in(self, page: QWidget) -> None:
        """Short fade + slide-in for page transitions."""
        try:
            if self._anim is not None:
                self._anim.stop()
            effect = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(effect)
            effect.setOpacity(0.0)
            anim = QPropertyAnimation(effect, b"opacity", self)
            anim.setDuration(210)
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
        # Keep the command bar from grabbing initial focus at launch.
        QTimer.singleShot(0, self.stack.setFocus)

    def _refresh_top_bar(self) -> None:
        entries = catalog.CATALOG
        self.top_bar.set_tool_count(catalog.installed_count(), len(entries))
        self.top_bar.set_root(hasattr(os, "geteuid") and os.geteuid() == 0)

    # ------------------------------------------------------------------
    # Command palette
    # ------------------------------------------------------------------

    def _handle_command(self, text: str) -> None:
        query = text.strip().lower()
        if not query:
            return
        candidates = []
        for key, (title, icon_name, tokens) in PAGE_META.items():
            haystack = f"{title} {key} {tokens}".lower()
            if query in haystack:
                # rank exact / prefix matches first
                score = 0 if title.lower().startswith(query) else (1 if query in title.lower() else 2)
                candidates.append((score, title, key))
        if not candidates:
            self.show_toast(f"No page matches “{text}”", "warn")
            return
        candidates.sort()
        self.navigate(candidates[0][2])

    # ------------------------------------------------------------------
    # Toasts & shortcuts
    # ------------------------------------------------------------------

    def show_toast(self, message: str, tone: str = "info") -> None:
        if self._toast is not None:
            try:
                self._toast.deleteLater()
            except RuntimeError:
                pass
        self._toast = Toast(self, message, tone)

    def _install_shortcuts(self) -> None:
        from PyQt5.QtWidgets import QShortcut
        from PyQt5.QtGui import QKeySequence

        order = [key for _group, entries in NAV_GROUPS for key, _label, _icon in entries]
        for index, key in enumerate(order[:9], start=1):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index}"), self)
            shortcut.activated.connect(lambda k=key: self.navigate(k))

        search = QShortcut(QKeySequence("Ctrl+K"), self)
        search.activated.connect(self._focus_command_bar)

        palette = QShortcut(QKeySequence("Ctrl+P"), self)
        palette.activated.connect(self._focus_command_bar)

    def _focus_command_bar(self) -> None:
        self.top_bar.command_input.setFocus()
        self.top_bar.command_input.selectAll()

    def closeEvent(self, event) -> None:  # noqa: N802
        for page in self._pages.values():
            if hasattr(page, "runner") and page.runner.is_running():
                page.runner.stop()
            if hasattr(page, "builtin") and page.builtin.is_running():
                page.builtin.stop()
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
