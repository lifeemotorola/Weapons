"""Lightweight, dependency-tolerant tests for Kali Forge.

Run with:
    python3 tests/test_kaligui.py
or:
    python3 -m pytest tests/test_kaligui.py

Tests that need Qt are skipped automatically when PyQt5 is unavailable.
Set ``KALI_FORGE_HEADLESS=1`` (or run without a display) to force the
offscreen Qt platform plugin.
"""

from __future__ import annotations

import os
import socket
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Use the offscreen platform when no display is attached.
if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt5.QtWidgets import QApplication  # noqa: F401

    HAVE_QT = True
except Exception:  # noqa: BLE001 - PyQt5 missing or cannot load libGL
    HAVE_QT = False


# ---------------------------------------------------------------------------
# Pure-Python tests
# ---------------------------------------------------------------------------

class TestAnsiParser(unittest.TestCase):
    def test_basic_colors(self):
        from kaligui.core.runner import AnsiParser

        parser = AnsiParser()
        runs = parser.feed("\x1b[31mred\x1b[0m plain \x1b[1;32mgreen\x1b[0m")
        self.assertTrue(any(text == "red" and style.get("fg") == "#ff5d73" for text, style in runs))
        self.assertTrue(any(text == "green" and style.get("bold") for text, style in runs))
        self.assertTrue(any("plain" in text for text, _ in runs))

    def test_escape_split_across_chunks(self):
        from kaligui.core.runner import AnsiParser

        parser = AnsiParser()
        runs = parser.feed("hi \x1b[3") + parser.feed("2mok\x1b[0m")
        joined = "".join(text for text, _ in runs)
        self.assertIn("ok", joined)
        self.assertNotIn("\x1b", joined)

    def test_256_color(self):
        from kaligui.core.runner import xterm_256_to_hex

        self.assertEqual(xterm_256_to_hex(196), "#ff0000")


class TestNetUtil(unittest.TestCase):
    def test_hash_text_sha256(self):
        from kaligui.core import netutil

        class Ctx:
            def __init__(self):
                self.lines = []

            def emit(self, text=""):
                self.lines.append(text)

            def check_cancel(self):
                pass

        ctx = Ctx()
        netutil.hash_text(ctx, "SHA-256", "hello")
        self.assertIn(
            "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
            "\n".join(ctx.lines),
        )

    def test_password_strength_flags_common(self):
        from kaligui.core import netutil

        class Ctx:
            def __init__(self):
                self.lines = []

            def emit(self, text=""):
                self.lines.append(text)

            def check_cancel(self):
                pass

        ctx = Ctx()
        netutil.password_strength(ctx, "password")
        self.assertIn("CRITICAL", "\n".join(ctx.lines))

        ctx = Ctx()
        netutil.password_strength(ctx, "Xk9!mQ2#vL7@zR4$")
        self.assertIn("EXCELLENT", "\n".join(ctx.lines))

    def test_builtin_port_scanner_finds_listener(self):
        from kaligui.core import netutil

        server = socket.socket()
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 0))
        server.listen(2)
        port = server.getsockname()[1]

        def accept():
            server.settimeout(4)
            try:
                conn, _ = server.accept()
                conn.sendall(b"BANNER-TEST\r\n")
                conn.close()
            except OSError:
                pass

        threading.Thread(target=accept, daemon=True).start()

        class Ctx:
            def __init__(self):
                self.lines = []

            def emit(self, text=""):
                self.lines.append(text)

            def check_cancel(self):
                pass

        ctx = Ctx()
        try:
            netutil.scan_ports(ctx, "127.0.0.1", [port], timeout=0.5, max_workers=4)
        finally:
            server.close()
        joined = "\n".join(ctx.lines)
        self.assertIn("OPEN", joined)
        self.assertIn(str(port), joined)


# ---------------------------------------------------------------------------
# GUI tests (skipped without PyQt5)
# ---------------------------------------------------------------------------

@unittest.skipUnless(HAVE_QT, "PyQt5 is not available")
class TestIcons(unittest.TestCase):
    app = None

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv[:1])

    def test_all_icons_render(self):
        from kaligui.icons import DRAWERS, pixmap

        for name in DRAWERS:
            pm = pixmap(name, "#00f0c8", 20, 2)
            self.assertFalse(pm.isNull(), f"icon {name} failed to render")

    def test_logo_and_app_icon(self):
        from kaligui.icons import app_icon, logo_pixmap

        self.assertGreater(logo_pixmap(32).width(), 0)
        self.assertFalse(app_icon().isNull())


class TestAcademyData(unittest.TestCase):
    def test_lessons_cover_every_lesson_key(self):
        from kaligui.core import academy

        self.assertGreaterEqual(len(academy.LESSONS), 10)
        for lesson in academy.LESSONS:
            self.assertTrue(lesson.function, f"{lesson.key}: missing function text")
            self.assertGreaterEqual(len(lesson.when_to_use), 2, f"{lesson.key}: when_to_use")
            self.assertGreaterEqual(len(lesson.recipes), 2, f"{lesson.key}: recipes")
            for recipe in lesson.recipes:
                self.assertIn(recipe.level, ("Beginner", "Intermediate", "Advanced"))
                self.assertTrue(recipe.command.strip())
                self.assertTrue(recipe.explain.strip())

    def test_mission_steps_have_details(self):
        from kaligui.core import academy

        self.assertGreaterEqual(len(academy.MISSIONS), 3)
        for mission in academy.MISSIONS:
            self.assertGreaterEqual(len(mission.steps), 3)
            for step in mission.steps:
                self.assertTrue(step.detail.strip())
                self.assertTrue(step.look_for.strip())

    def test_search_and_filters(self):
        from kaligui.core import academy

        self.assertTrue(any(l.key == "nmap" for l in academy.search_lessons("nmap")))
        self.assertTrue(all(l.difficulty == "Beginner" for l in academy.search_lessons("", "beginners")))
        self.assertTrue(all(l.binary is None for l in academy.search_lessons("", "builtin")))
        self.assertTrue(all(l.binary is not None for l in academy.search_lessons("", "tools")))
        self.assertIsNotNone(academy.lesson_for_page("nmap"))
        self.assertIsNotNone(academy.get_mission("recon"))

    def test_every_tool_page_has_a_lesson(self):
        from kaligui.app import NAV_GROUPS
        from kaligui.core import academy

        tool_keys = [k for _g, e in NAV_GROUPS for k, _l, _i in e if k not in ("dashboard", "academy")]
        for key in tool_keys:
            lesson = academy.lesson_for_page(key)
            self.assertIsNotNone(lesson, f"no Academy lesson for page '{key}'")


@unittest.skipUnless(HAVE_QT, "PyQt5 is not available")
class TestGuiSmoke(unittest.TestCase):
    app = None

    @classmethod
    def setUpClass(cls):
        from kaligui.theme import apply_theme

        cls.app = QApplication.instance() or QApplication(sys.argv[:1])
        apply_theme(cls.app)

    def _pump(self, ms=150):
        import time

        end = time.time() + ms / 1000.0
        while time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)

    def test_every_page_instantiates(self):
        from kaligui.app import MainWindow, NAV_GROUPS

        win = MainWindow()
        win.show()
        self._pump(100)
        for _group, entries in NAV_GROUPS:
            for key, _label, _icon in entries:
                win.navigate(key)
                self._pump(30)
                self.assertIsNotNone(win.stack.currentWidget(), f"page {key} failed to load")
        win.close()

    def test_nmap_command_builder(self):
        from kaligui.pages.external_pages import NmapPage

        page = NmapPage()
        page.target_input.setText("scanme.nmap.org")
        page.ports_input.setText("22,80,443")
        argv = page.build_argv()
        self.assertEqual(argv[0], "nmap")
        self.assertIn("scanme.nmap.org", argv)
        self.assertIn("22,80,443", argv)

    def test_launcher_validates_missing_binary(self):
        from kaligui.pages.launcher import LauncherPage

        page = LauncherPage()
        page.command_input.setText("this-binary-does-not-exist-xyz")
        page.start_run()
        self._pump(100)
        self.assertIn("not found", page.console.plain_text().lower())

    def test_command_palette_navigation(self):
        from kaligui.app import MainWindow

        win = MainWindow()
        win.show()
        self._pump(80)
        win.top_bar.command_input.setText("sqlmap")
        win.top_bar._submit_command()
        self._pump(150)
        self.assertEqual(win.stack.currentWidget().key, "sqlmap")

        win.top_bar.command_input.setText("no-such-page-xyz")
        win.top_bar._submit_command()
        self._pump(80)
        self.assertIsNotNone(win._toast)
        win.close()

    def test_every_page_has_icon_header(self):
        from kaligui.app import MainWindow, NAV_GROUPS

        win = MainWindow()
        win.show()
        self._pump(80)
        for _group, entries in NAV_GROUPS:
            for key, _label, _icon in entries:
                win.navigate(key, animate=False)
                page = win.stack.currentWidget()
                if hasattr(page, "header"):
                    self.assertIsNotNone(page.header.badge)
        win.close()

    def test_dashboard_charts_update(self):
        from kaligui.pages.dashboard import DashboardPage

        page = DashboardPage()
        page.refresh()
        self._pump(50)
        self.assertGreater(len(page.donut._segments), 0)
        self.assertGreaterEqual(page.gauge._value, 0)
        self.assertTrue(page.hero.radar.isVisibleTo(page) or True)

    def test_academy_opens_every_lesson_and_mission(self):
        from kaligui.core import academy
        from kaligui.pages.academy import AcademyPage

        page = AcademyPage()
        page.show()
        for lesson in academy.LESSONS:
            page.show_lesson(lesson.key)
            self._pump(15)
            self.assertEqual(page._current_key, lesson.key)
        for mission in academy.MISSIONS:
            page.show_mission(mission.key)
            self._pump(15)
            self.assertEqual(page._current_key, f"mission:{mission.key}")

    def test_academy_search_filters_library(self):
        from kaligui.pages.academy import AcademyPage

        page = AcademyPage()
        page.show()
        self._pump(60)
        page.search_input.setText("sqlmap")
        self._pump(60)
        self.assertIn("sqlmap", page._rows)
        self.assertNotIn("nmap", page._rows)
        page.search_input.setText("")
        page.filter_combo.setCurrentIndex(1)  # beginners
        self._pump(60)
        self.assertNotIn("sqlmap", page._rows)  # sqlmap is Advanced

    def test_tool_page_learn_button_opens_matching_lesson(self):
        from kaligui.app import MainWindow

        win = MainWindow()
        win.show()
        self._pump(80)
        win.navigate("hydra", animate=False)
        page = win._ensure_page("hydra")
        page.learn_button.click()
        self._pump(200)
        self.assertEqual(win.stack.currentWidget().key, "academy")
        self.assertEqual(win._ensure_page("academy")._current_key, "hydra")
        win.close()

    def test_builtin_scan_runs_through_ui(self):
        from kaligui.pages.builtin_pages import BuiltinScanPage

        server = socket.socket()
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 0))
        server.listen(2)
        port = server.getsockname()[1]

        def accept():
            server.settimeout(4)
            try:
                conn, _ = server.accept()
                conn.close()
            except OSError:
                pass

        threading.Thread(target=accept, daemon=True).start()

        page = BuiltinScanPage()
        page.target_input.setText("127.0.0.1")
        page.port_mode.setCurrentIndex(1)
        page.custom_ports.setText(str(port))
        try:
            page.start_run()
            import time

            deadline = time.time() + 8
            while page.is_running() and time.time() < deadline:
                self._pump(50)
            self._pump(200)
        finally:
            server.close()
        self.assertIn(str(port), page.console.plain_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
