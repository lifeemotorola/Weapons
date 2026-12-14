"""Tests for Kali Forge Prime.

Run with:
    python3 tests/test_prime.py
or:
    python3 -m pytest tests/test_prime.py

Qt tests are skipped automatically when PyQt5 is unavailable. Set
``PRIME_HEADLESS=1`` to force the offscreen platform plugin.
"""

from __future__ import annotations

import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) or os.environ.get("PRIME_HEADLESS"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Isolate the state file so tests never touch a real workspace.
_TMP_HOME = tempfile.mkdtemp(prefix="prime-test-home-")
os.environ["HOME"] = _TMP_HOME

try:
    from PyQt5.QtWidgets import QApplication  # noqa: F401

    HAVE_QT = True
except Exception:  # noqa: BLE001 - PyQt5 missing
    HAVE_QT = False


# ---------------------------------------------------------------------------
# Scope & state
# ---------------------------------------------------------------------------

class TestScopeMatching(unittest.TestCase):
    def test_matches_exact_host_and_scheme(self):
        from prime.state import matches_entry

        self.assertTrue(matches_entry("example.com", "example.com"))
        self.assertTrue(matches_entry("https://example.com/path", "example.com"))
        self.assertTrue(matches_entry("EXAMPLE.COM", "example.com"))

    def test_wildcard_and_bare_domain_cover_subdomains(self):
        from prime.state import matches_entry

        self.assertTrue(matches_entry("api.example.com", "*.example.com"))
        self.assertTrue(matches_entry("example.com", "*.example.com"))
        self.assertTrue(matches_entry("deep.sub.example.com", "example.com"))
        self.assertFalse(matches_entry("example.org", "*.example.com"))

    def test_cidr_containment(self):
        from prime.state import matches_entry

        self.assertTrue(matches_entry("10.0.0.5", "10.0.0.0/24"))
        self.assertFalse(matches_entry("10.0.1.5", "10.0.0.0/24"))
        self.assertFalse(matches_entry("not-an-ip.example", "10.0.0.0/24"))

    def test_suffix_entry(self):
        from prime.state import matches_entry

        self.assertTrue(matches_entry("a.example.net", ".example.net"))
        self.assertTrue(matches_entry("example.net", ".example.net"))


class TestState(unittest.TestCase):
    def test_scope_gate_requires_scope_and_authorization(self):
        if not HAVE_QT:
            self.skipTest("PyQt5 not available")
        from prime.state import Scope, State

        state = State()
        state.reset()
        self.assertFalse(state.is_in_scope("example.com"))
        state.scope = Scope(include=["example.com"])
        self.assertFalse(state.is_in_scope("example.com"))  # not yet authorized
        state.authorized = True
        self.assertTrue(state.is_in_scope("example.com"))
        self.assertTrue(state.is_in_scope("api.example.com"))
        self.assertFalse(state.is_in_scope("evil.org"))
        state.scope.exclude = ["dev.example.com"]
        self.assertFalse(state.is_in_scope("dev.example.com"))
        self.assertIsNotNone(state.scope_problem("dev.example.com"))
        self.assertIsNone(state.scope_problem("api.example.com"))
        state.reset()

    def test_findings_get_recommendation_and_persist(self):
        if not HAVE_QT:
            self.skipTest("PyQt5 not available")
        from prime.state import State

        state = State()
        state.reset()
        finding = state.add_finding("Test finding", "high", "example.com", "missing-hsts", "evidence")
        self.assertTrue(finding.recommendation)
        self.assertEqual(finding.status, "open")
        self.assertTrue(state.finding_exists("Test finding", "example.com"))
        state.update_finding(finding.id, status="triaged")
        self.assertEqual(state.findings[0].status, "triaged")
        counts = state.severity_counts()
        self.assertEqual(counts["high"], 1)
        state.delete_finding(finding.id)
        self.assertEqual(state.findings, [])
        state.reset()

    def test_assets_merge_ports_and_banners(self):
        if not HAVE_QT:
            self.skipTest("PyQt5 not available")
        from prime.state import State

        state = State()
        state.reset()
        state.add_ports("host.example", [443, 80], banners={"443": "nginx"}, ip="1.2.3.4")
        state.add_ports("host.example", [80, 22], banners={"22": "SSH-2.0"})
        asset = state.assets["host.example"]
        self.assertEqual(asset.ports, [22, 80, 443])
        self.assertEqual(asset.ip, "1.2.3.4")
        self.assertEqual(asset.services["22"], "SSH-2.0")
        self.assertEqual(asset.services["443"], "nginx")
        state.reset()


# ---------------------------------------------------------------------------
# Crypto lab
# ---------------------------------------------------------------------------

class TestCryptoLab(unittest.TestCase):
    SAMPLE_JWT = (
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
        "eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0IjoxNTE2MjM5MDIyfQ."
        "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    )

    def test_decode_jwt(self):
        from prime.core.crypto_lab import decode_jwt

        result = decode_jwt(self.SAMPLE_JWT)
        self.assertIsNone(result["error"])
        self.assertEqual(result["header"]["alg"], "HS256")
        self.assertEqual(result["payload"]["sub"], "1234567890")
        self.assertIsInstance(result["signature"], str)

    def test_decode_jwt_rejects_garbage(self):
        from prime.core.crypto_lab import decode_jwt

        self.assertIsNotNone(decode_jwt("not-a-jwt")["error"])

    def test_decode_jwt_flags_alg_none(self):
        from prime.core.crypto_lab import decode_jwt

        token = "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiJ4In0."
        result = decode_jwt(token)
        self.assertTrue(any("none" in note for note in result["notes"]))

    def test_hash_text_matches_hashlib(self):
        import hashlib

        from prime.core.crypto_lab import hash_text

        for algo in ("md5", "sha1", "sha256", "sha512"):
            self.assertEqual(hash_text(algo, "hello"), getattr(hashlib, algo)(b"hello").hexdigest())

    def test_identify_hash(self):
        from prime.core.crypto_lab import analyze_hash

        md5 = analyze_hash("5d41402abc4b2a76b9719d911017c592")
        self.assertIn("MD5", md5["likely"])
        sha256 = analyze_hash("2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824")
        self.assertIn("SHA-256", sha256["likely"])
        crypt = analyze_hash("$6$saltsalt$" + "a" * 86)
        self.assertIn("SHA-512", crypt["likely"])

    def test_shannon_entropy(self):
        from prime.core.crypto_lab import shannon_entropy

        self.assertEqual(shannon_entropy(""), 0.0)
        self.assertAlmostEqual(shannon_entropy("aaaaaaaa"), 0.0)
        self.assertAlmostEqual(shannon_entropy("ab"), 1.0)
        self.assertGreater(shannon_entropy("Xy9#kQ2!mZ7@"), 3.0)

    def test_identify_encoding_base64_hex_url(self):
        from prime.core.crypto_lab import identify_encoding

        b64 = identify_encoding("aGVsbG8gd29ybGQ=")
        self.assertTrue(any(name == "Base64" and "hello world" in value for name, value in b64))
        hexed = identify_encoding("68656c6c6f")
        self.assertTrue(any(name == "Hex" and "hello" in value for name, value in hexed))
        url = identify_encoding("hello%20world%21")
        self.assertTrue(any(name == "URL encoding" and "hello world!" in value for name, value in url))

    def test_single_byte_xor_recovery(self):
        from prime.core.crypto_lab import xor_detect

        plain = b"the flag is hidden in the text and with a secret {x}"
        encoded = bytes(b ^ 0x42 for b in plain)
        key, out = xor_detect(encoded)
        self.assertEqual(key, 0x42)
        self.assertEqual(out, plain)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class TestReports(unittest.TestCase):
    def _seed(self):
        if not HAVE_QT:
            self.skipTest("PyQt5 not available")
        from prime.state import Scope, State

        state = State()
        state.reset()
        state.name = "Unit Test Engagement"
        state.client = "ACME"
        state.authorized = True
        state.scope = Scope(include=["example.com"], exclude=["dev.example.com"])
        state.add_ports("example.com", [80, 443], banners={"443": "nginx"}, ip="93.184.216.34")
        state.add_finding("Missing security header: Strict-Transport-Security", "medium", "example.com",
                          "missing-hsts", "no HSTS")
        return state

    def test_markdown_and_json_and_html_contain_findings(self):
        from prime import report

        state = self._seed()
        md = report.generate_markdown(state)
        self.assertIn("Unit Test Engagement", md)
        self.assertIn("Missing security header", md)
        self.assertIn("example.com", md)

        import json

        payload = json.loads(report.generate_json(state))
        self.assertEqual(payload["report"]["client"], "ACME")
        self.assertEqual(len(payload["findings"]), 1)
        self.assertEqual(len(payload["assets"]), 1)

        html = report.generate_html(state)
        self.assertIn("<!DOCTYPE html>", html)
        self.assertIn("Missing security header", html)
        self.assertIn("ACME", html)
        state.reset()

    def test_risk_score_weighting(self):
        from prime.report import risk_score

        self.assertEqual(risk_score({"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 5}), 0)
        self.assertEqual(risk_score({"critical": 1, "high": 0, "medium": 0, "low": 0, "info": 0}), 25)
        self.assertEqual(risk_score({"critical": 10, "high": 0, "medium": 0, "low": 0, "info": 0}), 100)


# ---------------------------------------------------------------------------
# Engine helpers
# ---------------------------------------------------------------------------

class TestEngineHelpers(unittest.TestCase):
    def test_port_list_from_spec(self):
        from prime.core.engine import port_list_from_spec

        self.assertEqual(port_list_from_spec("22,80,443"), [22, 80, 443])
        self.assertEqual(port_list_from_spec("8000-8003"), [8000, 8001, 8002, 8003])
        self.assertEqual(port_list_from_spec("80, 8000-8002, 80"), [80, 8000, 8001, 8002])
        self.assertEqual(port_list_from_spec("garbage"), [])

    def test_fingerprint_banner(self):
        from prime.core.engine import fingerprint_banner

        self.assertEqual(fingerprint_banner("SSH-2.0-OpenSSH_8.9p1"), "SSH")
        self.assertEqual(fingerprint_banner("HTTP/1.1 200 OK"), "HTTP")
        self.assertEqual(fingerprint_banner("+OK Dovecot"), "")

    def test_monitor_snapshot_returns_rows(self):
        from prime.core.engine import monitor_snapshot

        rows, error = monitor_snapshot()
        if error is None:
            self.assertIsInstance(rows, list)
        else:
            self.skipTest(f"no monitor backend: {error}")


# ---------------------------------------------------------------------------
# Qt GUI smoke
# ---------------------------------------------------------------------------

@unittest.skipUnless(HAVE_QT, "PyQt5 not available")
class TestPrimeGui(unittest.TestCase):
    app = None

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        from prime.theme import apply_theme

        apply_theme(cls.app)

    def _pump(self, ms: int = 30) -> None:
        deadline = time.time() + ms / 1000.0
        while time.time() < deadline:
            self.app.processEvents()
            time.sleep(0.005)

    def test_every_page_instantiates_and_navigates(self):
        from prime.app import MainWindow, NAV_GROUPS

        win = MainWindow()
        win.resize(1280, 820)
        win.show()
        self._pump(40)
        keys = [k for _g, entries in NAV_GROUPS for k, _l, _i in entries]
        for key in keys:
            win.navigate(key, animate=False)
            self._pump(20)
            self.assertEqual(win.stack.currentWidget().key, key)
        win.close()
        win.state.reset()

    def test_headers_stats_and_exposure_update_from_state(self):
        from prime.app import MainWindow
        from prime.state import Scope

        win = MainWindow()
        win.state.reset()
        win.state.name = "Smoke"
        win.state.scope = Scope(include=["example.com"])
        win.state.authorized = True
        win.state.add_ports("example.com", [443], ip="1.2.3.4")
        win.state.add_finding("Smoke finding", "critical", "example.com", "risky-service", "ev")
        win.show()
        self._pump(60)
        dash = win._pages["dashboard"]
        self.assertEqual(dash.ring._score, 25)
        self.assertEqual(dash.m_assets.value.text(), "1")
        self.assertIn("1 FINDING", win.top_bar.find_chip.text())
        page = win._ensure_page("findings")
        win.navigate("findings", animate=False)
        self._pump(40)
        self.assertEqual(len(page._visible_findings()), 1)
        win.close()
        win.state.reset()

    def test_scope_gate_blocks_pipeline_start(self):
        from prime.app import MainWindow

        win = MainWindow()
        win.state.reset()
        win.show()
        self._pump(40)
        win.navigate("pipeline", animate=False)
        page = win._ensure_page("pipeline")
        self._pump(30)
        self.assertFalse(page.run_btn.isEnabled())
        page.start()
        self._pump(30)
        self.assertFalse(page._running)
        win.close()

    def test_pipeline_runs_against_local_http_server(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer

        from prime.app import MainWindow
        from prime.state import Scope

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                body = b"<html><head><title>Prime Test</title></head></html>"
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):  # noqa: D401
                pass

        try:
            server = HTTPServer(("127.0.0.1", 8080), Handler)
        except OSError:
            self.skipTest("port 8080 unavailable")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            win = MainWindow()
            win.state.reset()
            win.state.scope = Scope(include=["127.0.0.1"])
            win.state.authorized = True
            win.state.save()
            win.state.changed.emit()
            win.show()
            self._pump(40)
            win.navigate("pipeline", animate=False)
            page = win._ensure_page("pipeline")
            self._pump(30)
            self.assertTrue(page.run_btn.isEnabled())
            page.port_spec.setText("8080,18081")
            page.cb_sub.setChecked(False)
            page.start()
            deadline = time.time() + 25
            while page._running and time.time() < deadline:
                self._pump(40)
            self._pump(200)
            self.assertFalse(page._running)
            self.assertIn("127.0.0.1", win.state.assets)
            self.assertIn(8080, win.state.assets["127.0.0.1"].ports)
            self.assertGreaterEqual(len(win.state.findings), 1)
            self.assertEqual(page._summary_labels["hosts"].text(), "1")
            win.close()
            win.state.reset()
        finally:
            server.shutdown()
            server.server_close()

    def test_crypto_lab_decodes_jwt_through_ui(self):
        from prime.app import MainWindow

        win = MainWindow()
        win.show()
        self._pump(30)
        win.navigate("crypto", animate=False)
        page = win._ensure_page("crypto")
        self._pump(20)
        page._load_jwt_sample()
        self._pump(20)
        self.assertIn("HS256", page.jwt_header.toPlainText())
        self.assertIn("John Doe", page.jwt_payload.toPlainText())
        win.close()

    def test_reports_page_generates_all_formats(self):
        from prime.app import MainWindow

        win = MainWindow()
        win.state.reset()
        win.state.add_finding("Report finding", "high", "example.com", "missing-csp", "ev")
        win.show()
        self._pump(30)
        win.navigate("reports", animate=False)
        page = win._ensure_page("reports")
        self._pump(30)
        page.format_combo.setCurrentIndex(0)
        self.assertIn("<!DOCTYPE html>", page.preview.toPlainText())
        page.format_combo.setCurrentIndex(1)
        self._pump(10)
        self.assertIn("# Security Assessment Report", page.preview.toPlainText())
        page.format_combo.setCurrentIndex(2)
        self._pump(10)
        self.assertIn('"findings"', page.preview.toPlainText())
        win.close()
        win.state.reset()


if __name__ == "__main__":
    unittest.main(verbosity=2)
