"""Built-in analyzer pages — powered by pure Python, no external tools needed."""

from __future__ import annotations

from typing import List, Optional

from PyQt5.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout

from ..core import netutil
from ..theme import Palette
from ..core.netutil import COMMON_PORTS
from ..ui.widgets import (
    Card, checkbox_grid, form_grid, make_checkbox, make_combo, make_input,
    make_label, make_spin,
)
from .base import ToolPage


# ---------------------------------------------------------------------------
# Port scan (built-in)
# ---------------------------------------------------------------------------

class BuiltinScanPage(ToolPage):
    page_icon = "scan"

    def __init__(self, parent=None) -> None:
        super().__init__(
            "scan",
            "Port Scanner",
            "Built-in TCP connect scan with optional banner grabbing — no nmap required.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Target & ports", "Resolve a hostname or IP, then probe the selected TCP ports concurrently.", "scan", Palette.ACCENT)
        grid = form_grid()

        self.target_input = make_input("example.com or 192.168.1.10")
        grid.addWidget(make_label("Target"), 0, 0)
        grid.addWidget(self.target_input, 0, 1)

        self.port_mode = make_combo(["Common ports (top 24)", "Custom port list", "All ports 1-1024"])
        grid.addWidget(make_label("Port selection"), 1, 0)
        grid.addWidget(self.port_mode, 1, 1)

        self.custom_ports = make_input("e.g. 22,80,443,8000-8100", "")
        self.custom_ports.setEnabled(False)
        grid.addWidget(make_label("Custom ports"), 2, 0)
        grid.addWidget(self.custom_ports, 2, 1)

        card.body.addLayout(grid)

        card.body.addWidget(make_label("Common ports to include"))
        holder, port_grid = checkbox_grid(4)
        self.port_checks = []
        for index, (name, port) in enumerate(COMMON_PORTS):
            box = make_checkbox(f"{port} {name}", checked=port in (21, 22, 23, 25, 53, 80, 110, 143, 443, 3306, 3389, 8080, 8443))
            box.setProperty("port", port)
            port_grid.addWidget(box, index // 4, index % 4)
            self.port_checks.append(box)
        card.body.addWidget(holder)

        opts = QHBoxLayout()
        opts.setSpacing(18)
        self.timeout_spin = make_spin(1, 50, 6)  # tenths of a second
        self.workers_spin = make_spin(10, 500, 200, 10)
        self.banner_check = make_checkbox("Grab service banners", True)
        opts.addWidget(make_label("Timeout (×0.1s)"))
        opts.addWidget(self.timeout_spin)
        opts.addSpacing(10)
        opts.addWidget(make_label("Threads"))
        opts.addWidget(self.workers_spin)
        opts.addStretch(1)
        opts.addWidget(self.banner_check)
        card.body.addLayout(opts)

        self.add_action_row(card, "▶  START SCAN")
        self.add_form_card(card)

        self.register_preview_fields(self.target_input, self.port_mode, self.custom_ports)
        self.port_mode.currentIndexChanged.connect(self._toggle_custom)

    def _toggle_custom(self, index: int) -> None:
        self.custom_ports.setEnabled(index == 1)

    def _collect_ports(self) -> Optional[List[int]]:
        mode = self.port_mode.currentIndex()
        if mode == 0:
            ports = [b.property("port") for b in self.port_checks if b.isChecked()]
            return sorted(set(ports))
        if mode == 2:
            return list(range(1, 1025))
        raw = self.custom_ports.text().strip()
        if not raw:
            return []
        ports: List[int] = []
        for token in raw.replace(" ", ",").split(","):
            token = token.strip()
            if not token:
                continue
            if "-" in token:
                start, _, end = token.partition("-")
                try:
                    a, b = int(start), int(end)
                    if a > b:
                        a, b = b, a
                    ports.extend(range(max(1, a), min(65535, b) + 1))
                except ValueError:
                    continue
            else:
                try:
                    ports.append(int(token))
                except ValueError:
                    continue
        return sorted({p for p in ports if 0 < p < 65536})

    def start_run(self) -> None:
        if self.is_running():
            return
        self.clear_invalidations()
        target = self.target_input.text().strip()
        if not target:
            self.mark_invalid(self.target_input, "Enter a target host name or IP address.")
            return
        ports = self._collect_ports()
        if not ports:
            if self.port_mode.currentIndex() == 1:
                self.mark_invalid(self.custom_ports, "Enter at least one port (e.g. 22,80,443 or 8000-8100).")
            else:
                self.console.warn("Select at least one port to scan.")
            return
        if len(ports) > 4096:
            self.console.warn("Too many ports selected (limit 4096). Narrow the range.")
            return
        self.run_builtin(
            netutil.scan_ports,
            target=target,
            ports=ports,
            timeout=self.timeout_spin.value() / 10.0,
            max_workers=self.workers_spin.value(),
            grab_banners=self.banner_check.isChecked(),
        )

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.header.set_badge("BUILT-IN", "builtin")


# ---------------------------------------------------------------------------
# DNS lookup (built-in)
# ---------------------------------------------------------------------------

class DnsPage(ToolPage):
    page_icon = "dns"
    page_accent = Palette.BLUE

    def __init__(self, parent=None) -> None:
        super().__init__(
            "dns",
            "DNS Lookup",
            "Query A, AAAA, MX, NS, TXT, CNAME and SOA records directly over UDP — works without dig.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Resolver", "Leave the server blank to use the first nameserver in /etc/resolv.conf.", "dns", Palette.BLUE)
        grid = form_grid()

        self.domain_input = make_input("example.com")
        grid.addWidget(make_label("Domain"), 0, 0)
        grid.addWidget(self.domain_input, 0, 1)

        self.server_input = make_input("blank = system resolver, or 1.1.1.1 / 8.8.8.8")
        grid.addWidget(make_label("DNS server"), 1, 0)
        grid.addWidget(self.server_input, 1, 1)
        card.body.addLayout(grid)

        card.body.addWidget(make_label("Record types"))
        holder, rec_grid = checkbox_grid(4)
        self.record_checks = []
        defaults = {"A", "AAAA", "MX", "NS", "TXT"}
        for index, rtype in enumerate(netutil.RECORD_TYPES):
            box = make_checkbox(rtype, rtype in defaults)
            rec_grid.addWidget(box, index // 4, index % 4)
            self.record_checks.append(box)
        card.body.addWidget(holder)

        self.add_action_row(card, "▶  LOOKUP")
        self.add_form_card(card)
        self.register_preview_fields(self.domain_input, self.server_input)

    def start_run(self) -> None:
        if self.is_running():
            return
        self.clear_invalidations()
        domain = self.domain_input.text().strip()
        if not domain:
            self.mark_invalid(self.domain_input, "Enter a domain name to resolve.")
            return
        server = self.server_input.text().strip()
        if server:
            import ipaddress

            try:
                ipaddress.ip_address(server)
            except ValueError:
                self.mark_invalid(self.server_input, "DNS server must be an IP address (e.g. 1.1.1.1).")
                return
        types = [b.text() for b in self.record_checks if b.isChecked()]
        if not types:
            self.console.warn("Select at least one record type.")
            return
        self.run_builtin(netutil.resolve_dns, domain=domain, record_types=types, server=server)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.header.set_badge("BUILT-IN", "builtin")


# ---------------------------------------------------------------------------
# TLS inspector (built-in)
# ---------------------------------------------------------------------------

class TlsPage(ToolPage):
    page_icon = "tls"
    page_accent = Palette.MAGENTA

    def __init__(self, parent=None) -> None:
        super().__init__(
            "tls",
            "TLS Certificate Inspector",
            "Connect over TLS, validate the chain and display certificate metadata and SHA-256 fingerprint.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Endpoint", "The server certificate is verified against the system trust store.", "tls", Palette.MAGENTA)
        grid = form_grid()

        self.host_input = make_input("example.com")
        grid.addWidget(make_label("Host"), 0, 0)
        grid.addWidget(self.host_input, 0, 1)

        self.port_spin = make_spin(1, 65535, 443)
        grid.addWidget(make_label("Port"), 1, 0)
        grid.addWidget(self.port_spin, 1, 1)
        card.body.addLayout(grid)

        self.add_action_row(card, "▶  INSPECT")
        self.add_form_card(card)
        self.register_preview_fields(self.host_input, self.port_spin)

    def start_run(self) -> None:
        if self.is_running():
            return
        self.clear_invalidations()
        host = self.host_input.text().strip()
        if not host:
            self.mark_invalid(self.host_input, "Enter a host name to inspect.")
            return
        self.run_builtin(netutil.inspect_tls, host=host, port=self.port_spin.value())

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.header.set_badge("BUILT-IN", "builtin")


# ---------------------------------------------------------------------------
# HTTP header audit (built-in)
# ---------------------------------------------------------------------------

class HeadersPage(ToolPage):
    page_icon = "headers"
    page_accent = Palette.AMBER

    def __init__(self, parent=None) -> None:
        super().__init__(
            "headers",
            "HTTP Security Headers",
            "Fetch a URL and grade its security response headers (HSTS, CSP, X-Frame-Options, …).",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("URL", "Use https:// whenever possible; self-signed or broken certificates are reported clearly.", "headers", Palette.AMBER)
        grid = form_grid()
        self.url_input = make_input("https://example.com")
        grid.addWidget(make_label("URL"), 0, 0)
        grid.addWidget(self.url_input, 0, 1)
        card.body.addLayout(grid)

        self.add_action_row(card, "▶  AUDIT")
        self.add_form_card(card)
        self.register_preview_fields(self.url_input)

    def start_run(self) -> None:
        if self.is_running():
            return
        self.clear_invalidations()
        url = self.url_input.text().strip()
        if not url:
            self.mark_invalid(self.url_input, "Enter a URL to audit.")
            return
        self.run_builtin(netutil.audit_headers, url=url)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.header.set_badge("BUILT-IN", "builtin")


# ---------------------------------------------------------------------------
# Subdomain enumeration (built-in)
# ---------------------------------------------------------------------------

class SubdomainsPage(ToolPage):
    page_icon = "subdomains"
    page_accent = Palette.CYAN

    def __init__(self, parent=None) -> None:
        super().__init__(
            "subdomains",
            "Subdomain Enumeration",
            "Resolve a curated wordlist of common subdomain labels against a base domain.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Domain", "DNS-only enumeration — passive and lightweight. Use Amass/Subfinder for deeper coverage.", "subdomains", Palette.CYAN)
        grid = form_grid()

        self.domain_input = make_input("example.com")
        grid.addWidget(make_label("Base domain"), 0, 0)
        grid.addWidget(self.domain_input, 0, 1)

        self.wordlist_input = make_input(f"{len(netutil.SUBDOMAIN_WORDLIST)} common labels (leave blank for default)")
        grid.addWidget(make_label("Custom wordlist"), 1, 0)
        grid.addWidget(self.wordlist_input, 1, 1)

        self.workers_spin = make_spin(4, 128, 40)
        grid.addWidget(make_label("Threads"), 2, 0)
        grid.addWidget(self.workers_spin, 2, 1)
        card.body.addLayout(grid)

        self.show_all = make_checkbox("Show negative results too", False)
        card.body.addWidget(self.show_all)

        self.add_action_row(card, "▶  ENUMERATE")
        self.add_form_card(card)
        self.register_preview_fields(self.domain_input, self.wordlist_input, self.workers_spin)

    def _parse_wordlist(self) -> Optional[List[str]]:
        raw = self.wordlist_input.text().strip()
        if not raw:
            return None
        tokens = [t.strip() for t in raw.replace("\n", ",").replace(" ", ",").split(",") if t.strip()]
        return tokens or None

    def start_run(self) -> None:
        if self.is_running():
            return
        self.clear_invalidations()
        domain = self.domain_input.text().strip()
        if not domain:
            self.mark_invalid(self.domain_input, "Enter the base domain (e.g. example.com).")
            return
        words = self._parse_wordlist()
        if words is not None and len(words) > 5000:
            self.console.warn("Wordlist too large (limit 5000 labels).")
            return
        self.run_builtin(
            netutil.enumerate_subdomains,
            domain=domain,
            wordlist=words,
            max_workers=self.workers_spin.value(),
            show_all=self.show_all.isChecked(),
        )

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.header.set_badge("BUILT-IN", "builtin")
