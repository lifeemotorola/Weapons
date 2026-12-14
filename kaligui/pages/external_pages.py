"""External tool pages — wrappers that build safe argv lists for Kali binaries."""

from __future__ import annotations

import re
from typing import List, Optional

from PyQt5.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout

from ..core import catalog
from ..theme import Palette
from ..ui.widgets import (
    Card, checkbox_grid, form_grid, make_checkbox, make_combo, make_input,
    make_label, make_spin,
)
from .base import ExternalToolPage

#: Simple, deliberately permissive hostname / IP validator.
_HOST_RE = re.compile(r"^[A-Za-z0-9_.:\-\[\]]+$")
_URL_RE = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)


def _looks_like_host(value: str) -> bool:
    value = value.strip()
    if not value or len(value) > 253:
        return False
    if " " in value or "/" in value and "://" not in value:
        return False
    return bool(_HOST_RE.match(value))


def _looks_like_url(value: str) -> bool:
    return bool(_URL_RE.match(value.strip()))


# ---------------------------------------------------------------------------
# Nmap
# ---------------------------------------------------------------------------

class NmapPage(ExternalToolPage):
    binary = ("nmap",)
    install_hint = "sudo apt update && sudo apt install -y nmap"
    needs_root = True

    SCAN_TYPES = [
        ("SYN stealth scan (-sS)", ["-sS"]),
        ("TCP connect scan (-sT)", ["-sT"]),
        ("UDP scan (-sU)", ["-sU"]),
        ("Ping scan only (-sn)", ["-sn"]),
        ("Service/version detection (-sV)", ["-sV"]),
        ("OS detection (-O)", ["-O"]),
        ("Aggressive (-A)", ["-A"]),
    ]

    page_icon = "nmap"
    page_accent = Palette.RED

    def __init__(self, parent=None) -> None:
        super().__init__(
            "nmap",
            "Nmap",
            "Network discovery, port scanning and service/OS fingerprinting — the classic Kali scanner.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Target & scan type", "Choose the target, the scan technique and any port range or NSE scripts.", "nmap", Palette.RED)
        grid = form_grid()

        self.target_input = make_input("scanme.nmap.org, 192.168.1.0/24 or 10.0.0.5")
        grid.addWidget(make_label("Target"), 0, 0)
        grid.addWidget(self.target_input, 0, 1)

        self.scan_combo = make_combo([label for label, _ in self.SCAN_TYPES])
        grid.addWidget(make_label("Scan type"), 1, 0)
        grid.addWidget(self.scan_combo, 1, 1)

        self.ports_input = make_input("e.g. 22,80,443 or 1-1024 (blank = nmap default)")
        grid.addWidget(make_label("Ports (-p)"), 2, 0)
        grid.addWidget(self.ports_input, 2, 1)

        self.top_ports_spin = make_spin(0, 65535, 0)
        self.top_ports_spin.setSpecialValueText("off")
        grid.addWidget(make_label("Top ports (--top-ports)"), 3, 0)
        grid.addWidget(self.top_ports_spin, 3, 1)

        self.scripts_input = make_input("NSE scripts, e.g. default or vuln,safe")
        grid.addWidget(make_label("Scripts (--script)"), 4, 0)
        grid.addWidget(self.scripts_input, 4, 1)

        self.timing_combo = make_combo(["T4 (aggressive, default)", "T3 (normal)", "T5 (insane)", "T2 (polite)", "T1 (sneaky)", "T0 (paranoid)"])
        grid.addWidget(make_label("Timing (-T)"), 5, 0)
        grid.addWidget(self.timing_combo, 5, 1)

        self.outfile_input = make_input("blank = do not write a report file")
        grid.addWidget(make_label("Save output (-oN)"), 6, 0)
        grid.addWidget(self.outfile_input, 6, 1)
        card.body.addLayout(grid)

        options = QHBoxLayout()
        options.setSpacing(18)
        self.opt_pn = make_checkbox("Skip host discovery (-Pn)", True)
        self.opt_nodns = make_checkbox("No DNS resolution (-n)", False)
        self.opt_open = make_checkbox("Only open ports (--open)", True)
        self.opt_verbose = make_checkbox("Verbose (-v)", True)
        for box in (self.opt_pn, self.opt_nodns, self.opt_open, self.opt_verbose):
            options.addWidget(box)
        options.addStretch(1)
        card.body.addLayout(options)

        self.extra_input = make_input("any additional nmap arguments")
        card.body.addWidget(make_label("Extra arguments"))
        card.body.addWidget(self.extra_input)

        self.add_command_preview(card)
        self.add_action_row(card, "▶  RUN NMAP")
        self.add_form_card(card)

        self.register_preview_fields(
            self.target_input, self.scan_combo, self.ports_input, self.top_ports_spin,
            self.scripts_input, self.timing_combo, self.outfile_input, self.extra_input,
            self.opt_pn, self.opt_nodns, self.opt_open, self.opt_verbose,
        )

    def _timing_flag(self) -> str:
        match = re.match(r"T(\d)", self.timing_combo.currentText())
        return f"-T{match.group(1)}" if match else "-T4"

    def build_argv(self) -> Optional[List[str]]:
        target = self.target_input.text().strip()
        if not target:
            return None  # type: ignore[return-value]
        argv: List[str] = ["nmap"]
        argv.extend(self.SCAN_TYPES[self.scan_combo.currentIndex()][1])
        if self.opt_pn.isChecked():
            argv.append("-Pn")
        if self.opt_nodns.isChecked():
            argv.append("-n")
        if self.opt_open.isChecked():
            argv.append("--open")
        if self.opt_verbose.isChecked():
            argv.append("-v")
        ports = self.ports_input.text().strip()
        if ports:
            argv.extend(["-p", ports])
        elif self.top_ports_spin.value() > 0:
            argv.extend(["--top-ports", str(self.top_ports_spin.value())])
        scripts = self.scripts_input.text().strip()
        if scripts:
            argv.extend(["--script", scripts])
        argv.append(self._timing_flag())
        outfile = self.outfile_input.text().strip()
        if outfile:
            argv.extend(["-oN", outfile])
        argv.extend(self.extra_args(self.extra_input.text()))
        argv.append(target)
        return argv

    def validate(self) -> bool:
        target = self.target_input.text().strip()
        if not target:
            self.mark_invalid(self.target_input, "Enter at least one target host, IP or CIDR range.")
            return False
        if not _looks_like_host(target):
            self.mark_invalid(self.target_input, "Target looks invalid — use a hostname, IP or CIDR (no spaces).")
            return False
        ports = self.ports_input.text().strip()
        if ports and not re.fullmatch(r"[0-9,\-:\[\]U:]+", ports.replace(" ", "")):
            self.mark_invalid(self.ports_input, "Ports must look like 22,80,443 or 1-1024.")
            return False
        return True


# ---------------------------------------------------------------------------
# Whois
# ---------------------------------------------------------------------------

class WhoisPage(ExternalToolPage):
    binary = ("whois",)
    install_hint = "sudo apt update && sudo apt install -y whois"

    page_icon = "whois"
    page_accent = Palette.BLUE

    def __init__(self, parent=None) -> None:
        super().__init__(
            "whois",
            "Whois",
            "Query domain registration and IP allocation records from WHOIS servers.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Lookup", "Enter a domain (example.com) or an IP address (8.8.8.8).", "whois", Palette.BLUE)
        grid = form_grid()

        self.target_input = make_input("example.com or 8.8.8.8")
        grid.addWidget(make_label("Domain / IP"), 0, 0)
        grid.addWidget(self.target_input, 0, 1)

        self.server_input = make_input("blank = automatic (whois server chosen by IANA)")
        grid.addWidget(make_label("Server (-h)"), 1, 0)
        grid.addWidget(self.server_input, 1, 1)
        card.body.addLayout(grid)

        self.extra_input = make_input("additional whois flags")
        card.body.addWidget(make_label("Extra arguments"))
        card.body.addWidget(self.extra_input)

        self.add_command_preview(card)
        self.add_action_row(card, "▶  LOOKUP")
        self.add_form_card(card)

        self.register_preview_fields(self.target_input, self.server_input, self.extra_input)
        self.target_input.returnPressed.connect(self.start_run)

    def build_argv(self) -> Optional[List[str]]:
        target = self.target_input.text().strip()
        if not target:
            return None  # type: ignore[return-value]
        argv = ["whois"]
        server = self.server_input.text().strip()
        if server:
            argv.extend(["-h", server])
        argv.extend(self.extra_args(self.extra_input.text()))
        argv.append(target)
        return argv

    def validate(self) -> bool:
        target = self.target_input.text().strip()
        if not target:
            self.mark_invalid(self.target_input, "Enter a domain or IP address to look up.")
            return False
        if not _looks_like_host(target):
            self.mark_invalid(self.target_input, "Enter a valid domain or IP address (no spaces).")
            return False
        return True


# ---------------------------------------------------------------------------
# theHarvester
# ---------------------------------------------------------------------------

class TheHarvesterPage(ExternalToolPage):
    binary = ("theHarvester", "theharvester")
    install_hint = "sudo apt update && sudo apt install -y theharvester"

    SOURCES = ["all", "bing", "crtsh", "dnsdumpster", "duckduckgo", "hackertarget",
               "otx", "rapiddns", "urlscan", "yahoo", "baidu"]

    page_icon = "theharvester"
    page_accent = Palette.MAGENTA

    def __init__(self, parent=None) -> None:
        super().__init__(
            "theharvester",
            "theHarvester",
            "OSINT: gather emails, subdomains and hosts for a domain from public sources.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Collection", "Some sources need API keys — 'crtsh' and 'duckduckgo' work without any.", "theharvester", Palette.MAGENTA)
        grid = form_grid()

        self.domain_input = make_input("example.com")
        grid.addWidget(make_label("Domain (-d)"), 0, 0)
        grid.addWidget(self.domain_input, 0, 1)

        self.source_combo = make_combo(self.SOURCES)
        grid.addWidget(make_label("Source (-b)"), 1, 0)
        grid.addWidget(self.source_combo, 1, 1)

        self.limit_spin = make_spin(10, 5000, 500, 50)
        grid.addWidget(make_label("Result limit (-l)"), 2, 0)
        grid.addWidget(self.limit_spin, 2, 1)
        card.body.addLayout(grid)

        self.extra_input = make_input("e.g. -f report.html  (additional arguments)")
        card.body.addWidget(make_label("Extra arguments"))
        card.body.addWidget(self.extra_input)

        self.add_command_preview(card)
        self.add_action_row(card, "▶  HARVEST")
        self.add_form_card(card)
        self.register_preview_fields(self.domain_input, self.source_combo, self.limit_spin, self.extra_input)

    def build_argv(self) -> Optional[List[str]]:
        domain = self.domain_input.text().strip()
        if not domain:
            return None  # type: ignore[return-value]
        argv = [
            self.executable(), "-d", domain,
            "-b", self.source_combo.currentText(),
            "-l", str(self.limit_spin.value()),
        ]
        argv.extend(self.extra_args(self.extra_input.text()))
        return argv

    def validate(self) -> bool:
        domain = self.domain_input.text().strip()
        if not domain:
            self.mark_invalid(self.domain_input, "Enter the target domain (e.g. example.com).")
            return False
        if not _looks_like_host(domain):
            self.mark_invalid(self.domain_input, "Enter a valid domain name (no spaces or scheme).")
            return False
        return True


# ---------------------------------------------------------------------------
# Gobuster
# ---------------------------------------------------------------------------

class GobusterPage(ExternalToolPage):
    binary = ("gobuster",)
    install_hint = "sudo apt update && sudo apt install -y gobuster"

    WORDLISTS = [
        "/usr/share/wordlists/dirb/common.txt",
        "/usr/share/wordlists/dirbuster/directory-list-2.3-small.txt",
        "/usr/share/wordlists/dirbuster/directory-list-2.3-medium.txt",
        "/usr/share/seclists/Discovery/Web-Content/common.txt",
        "/usr/share/seclists/Discovery/DNS/subdomains-top1million-5000.txt",
    ]

    page_icon = "gobuster"
    page_accent = Palette.AMBER

    def __init__(self, parent=None) -> None:
        super().__init__(
            "gobuster",
            "Gobuster",
            "Brute-force directories, files, DNS records or virtual hosts with a wordlist.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Target", "Use a full URL for 'dir'/'fuzz' modes, and a bare domain for 'dns' mode.", "gobuster", Palette.AMBER)
        grid = form_grid()

        self.mode_combo = make_combo(["dir — directories & files", "dns — subdomains", "fuzz — FUZZ replacement", "vhost — virtual hosts"])
        self.mode_combo.currentIndexChanged.connect(self._mode_changed)
        grid.addWidget(make_label("Mode"), 0, 0)
        grid.addWidget(self.mode_combo, 0, 1)

        self.target_input = make_input("https://example.com")
        grid.addWidget(make_label("Target"), 1, 0)
        grid.addWidget(self.target_input, 1, 1)

        self.wordlist_combo = make_combo(self.WORDLISTS)
        self.wordlist_combo.setEditable(True)
        grid.addWidget(make_label("Wordlist (-w)"), 2, 0)
        grid.addWidget(self.wordlist_combo, 2, 1)

        self.extensions_input = make_input("e.g. php,html,txt,js (blank = none)")
        grid.addWidget(make_label("Extensions (-x)"), 3, 0)
        grid.addWidget(self.extensions_input, 3, 1)

        self.threads_spin = make_spin(1, 200, 20)
        grid.addWidget(make_label("Threads (-t)"), 4, 0)
        grid.addWidget(self.threads_spin, 4, 1)
        card.body.addLayout(grid)

        opts = QHBoxLayout()
        opts.setSpacing(18)
        self.opt_insecure = make_checkbox("Skip TLS verification (-k)", True)
        self.opt_quiet = make_checkbox("Quiet banner (-q)", False)
        self.opt_nostatus = make_checkbox("Hide status codes (--no-status)", False)
        for box in (self.opt_insecure, self.opt_quiet, self.opt_nostatus):
            opts.addWidget(box)
        opts.addStretch(1)
        card.body.addLayout(opts)

        self.extra_input = make_input("additional gobuster flags")
        card.body.addWidget(make_label("Extra arguments"))
        card.body.addWidget(self.extra_input)

        self.add_command_preview(card)
        self.add_action_row(card, "▶  START GOBUSTER")
        self.add_form_card(card)

        self.register_preview_fields(
            self.mode_combo, self.target_input, self.wordlist_combo, self.extensions_input,
            self.threads_spin, self.opt_insecure, self.opt_quiet, self.opt_nostatus, self.extra_input,
        )

    def _mode_changed(self, index: int) -> None:
        placeholders = [
            "https://example.com",
            "example.com",
            "https://example.com/FUZZ",
            "https://example.com",
        ]
        self.target_input.setPlaceholderText(placeholders[index])
        # DNS mode uses -d and its own wordlist conventions.
        self.extensions_input.setEnabled(index == 0)

    def build_argv(self) -> Optional[List[str]]:
        target = self.target_input.text().strip()
        wordlist = self.wordlist_combo.currentText().strip()
        if not target or not wordlist:
            return None  # type: ignore[return-value]
        mode = ["dir", "dns", "fuzz", "vhost"][self.mode_combo.currentIndex()]
        argv = ["gobuster", mode]
        if mode == "dns":
            argv.extend(["-d", target])
        else:
            argv.extend(["-u", target])
        argv.extend(["-w", wordlist, "-t", str(self.threads_spin.value())])
        ext = self.extensions_input.text().strip()
        if ext and mode == "dir":
            argv.extend(["-x", ext])
        if self.opt_insecure.isChecked():
            argv.append("-k")
        if self.opt_quiet.isChecked():
            argv.append("-q")
        if self.opt_nostatus.isChecked():
            argv.append("--no-status")
        argv.extend(self.extra_args(self.extra_input.text()))
        return argv

    def validate(self) -> bool:
        target = self.target_input.text().strip()
        wordlist = self.wordlist_combo.currentText().strip()
        if not target:
            self.mark_invalid(self.target_input, "Enter the target URL or domain.")
            return False
        mode_idx = self.mode_combo.currentIndex()
        if mode_idx != 1 and not _looks_like_url(target):
            self.mark_invalid(self.target_input, "This mode expects a full URL, e.g. https://example.com.")
            return False
        if not wordlist:
            field = self.wordlist_combo.lineEdit() if hasattr(self.wordlist_combo, "lineEdit") else None
            if field is not None:
                self.mark_invalid(field, "Enter or choose a wordlist path.")
            else:
                self.console.error("Enter or choose a wordlist path.")
            return False
        return True

    def refresh_preview(self, *_args) -> None:
        super().refresh_preview(*_args)
        wl_field = self.wordlist_combo.lineEdit() if hasattr(self.wordlist_combo, "lineEdit") else None


# ---------------------------------------------------------------------------
# Nikto
# ---------------------------------------------------------------------------

class NiktoPage(ExternalToolPage):
    binary = ("nikto",)
    install_hint = "sudo apt update && sudo apt install -y nikto"

    page_icon = "nikto"
    page_accent = Palette.GREEN

    def __init__(self, parent=None) -> None:
        super().__init__(
            "nikto",
            "Nikto",
            "Web server vulnerability and misconfiguration scanner.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Target", "Point Nikto at a host or full URL. Scans can take several minutes.", "nikto", Palette.GREEN)
        grid = form_grid()

        self.host_input = make_input("https://example.com or example.com")
        grid.addWidget(make_label("Host (-h)"), 0, 0)
        grid.addWidget(self.host_input, 0, 1)

        self.port_spin = make_spin(0, 65535, 0)
        self.port_spin.setSpecialValueText("default")
        grid.addWidget(make_label("Port (-p)"), 1, 0)
        grid.addWidget(self.port_spin, 1, 1)

        self.tuning_input = make_input("e.g. 123 (blank = default tuning)")
        grid.addWidget(make_label("Tuning (-Tuning)"), 2, 0)
        grid.addWidget(self.tuning_input, 2, 1)
        card.body.addLayout(grid)

        opts = QHBoxLayout()
        opts.setSpacing(18)
        self.opt_ssl = make_checkbox("Force SSL (-ssl)", False)
        self.opt_nolookup = make_checkbox("No DNS lookup (-nossl)", False)
        opts.addWidget(self.opt_ssl)
        opts.addWidget(self.opt_nolookup)
        opts.addStretch(1)
        card.body.addLayout(opts)

        self.extra_input = make_input("additional nikto flags")
        card.body.addWidget(make_label("Extra arguments"))
        card.body.addWidget(self.extra_input)

        self.add_command_preview(card)
        self.add_action_row(card, "▶  RUN NIKTO")
        self.add_form_card(card)
        self.register_preview_fields(
            self.host_input, self.port_spin, self.tuning_input,
            self.opt_ssl, self.opt_nolookup, self.extra_input,
        )

    def build_argv(self) -> Optional[List[str]]:
        host = self.host_input.text().strip()
        if not host:
            return None  # type: ignore[return-value]
        argv = ["nikto", "-h", host]
        if self.port_spin.value() > 0:
            argv.extend(["-p", str(self.port_spin.value())])
        tuning = self.tuning_input.text().strip()
        if tuning:
            argv.extend(["-Tuning", tuning])
        if self.opt_ssl.isChecked():
            argv.append("-ssl")
        argv.extend(self.extra_args(self.extra_input.text()))
        return argv

    def validate(self) -> bool:
        host = self.host_input.text().strip()
        if not host:
            self.mark_invalid(self.host_input, "Enter a host or URL for Nikto to scan.")
            return False
        if " " in host:
            self.mark_invalid(self.host_input, "Host must not contain spaces.")
            return False
        return True


# ---------------------------------------------------------------------------
# SQLMap
# ---------------------------------------------------------------------------

class SqlmapPage(ExternalToolPage):
    binary = ("sqlmap",)
    install_hint = "sudo apt update && sudo apt install -y sqlmap"

    page_icon = "sqlmap"
    page_accent = Palette.CYAN

    def __init__(self, parent=None) -> None:
        super().__init__(
            "sqlmap",
            "SQLMap",
            "Automatic SQL-injection detection and exploitation — test only applications you are authorised to assess.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Target URL", "SQLMap sends active payloads. Prefer --batch and low level/risk on first passes.", "sqlmap", Palette.CYAN)
        grid = form_grid()

        self.url_input = make_input("http://testphp.vulnweb.com/artists.php?artist=1")
        grid.addWidget(make_label("URL (-u)"), 0, 0)
        grid.addWidget(self.url_input, 0, 1)

        self.level_spin = make_spin(1, 5, 1)
        grid.addWidget(make_label("Level (--level)"), 1, 0)
        grid.addWidget(self.level_spin, 1, 1)

        self.risk_spin = make_spin(1, 3, 1)
        grid.addWidget(make_label("Risk (--risk)"), 2, 0)
        grid.addWidget(self.risk_spin, 2, 1)

        self.dbms_combo = make_combo(["Auto-detect", "mysql", "mssql", "postgresql", "oracle", "sqlite"])
        grid.addWidget(make_label("DBMS (--dbms)"), 3, 0)
        grid.addWidget(self.dbms_combo, 3, 1)

        self.data_input = make_input("POST body, e.g. username=admin&password=test")
        grid.addWidget(make_label("POST data (--data)"), 4, 0)
        grid.addWidget(self.data_input, 4, 1)

        self.cookie_input = make_input("e.g. PHPSESSID=abc123")
        grid.addWidget(make_label("Cookie (--cookie)"), 5, 0)
        grid.addWidget(self.cookie_input, 5, 1)
        card.body.addLayout(grid)

        opts = QHBoxLayout()
        opts.setSpacing(18)
        self.opt_batch = make_checkbox("Non-interactive (--batch)", True)
        self.opt_dbs = make_checkbox("List databases (--dbs)", False)
        self.opt_tables = make_checkbox("List tables (--tables)", False)
        self.opt_dump = make_checkbox("Dump data (--dump)", False)
        for box in (self.opt_batch, self.opt_dbs, self.opt_tables, self.opt_dump):
            opts.addWidget(box)
        opts.addStretch(1)
        card.body.addLayout(opts)

        self.extra_input = make_input("additional sqlmap flags")
        card.body.addWidget(make_label("Extra arguments"))
        card.body.addWidget(self.extra_input)

        self.add_command_preview(card)
        self.add_action_row(card, "▶  RUN SQLMAP")
        self.add_form_card(card)
        self.register_preview_fields(
            self.url_input, self.level_spin, self.risk_spin, self.dbms_combo,
            self.data_input, self.cookie_input, self.opt_batch, self.opt_dbs,
            self.opt_tables, self.opt_dump, self.extra_input,
        )

    def build_argv(self) -> Optional[List[str]]:
        url = self.url_input.text().strip()
        if not url:
            return None  # type: ignore[return-value]
        argv = ["sqlmap", "-u", url]
        if self.opt_batch.isChecked():
            argv.append("--batch")
        argv.extend(["--level", str(self.level_spin.value()), "--risk", str(self.risk_spin.value())])
        dbms = self.dbms_combo.currentText()
        if dbms != "Auto-detect":
            argv.extend(["--dbms", dbms])
        data = self.data_input.text().strip()
        if data:
            argv.extend(["--data", data])
        cookie = self.cookie_input.text().strip()
        if cookie:
            argv.extend(["--cookie", cookie])
        if self.opt_dbs.isChecked():
            argv.append("--dbs")
        if self.opt_tables.isChecked():
            argv.append("--tables")
        if self.opt_dump.isChecked():
            argv.append("--dump")
        argv.extend(self.extra_args(self.extra_input.text()))
        return argv

    def validate(self) -> bool:
        url = self.url_input.text().strip()
        if not url:
            self.mark_invalid(self.url_input, "Enter the target URL to test.")
            return False
        if not _looks_like_url(url):
            self.mark_invalid(self.url_input, "Enter a full URL including http:// or https://.")
            return False
        return True


# ---------------------------------------------------------------------------
# Hydra
# ---------------------------------------------------------------------------

class HydraPage(ExternalToolPage):
    binary = ("hydra",)
    install_hint = "sudo apt update && sudo apt install -y hydra"
    needs_root = True

    SERVICES = ["ssh", "ftp", "rdp", "smb", "mysql", "vnc", "telnet", "smtp", "pop3", "imap",
                "http-get", "http-post-form"]

    page_icon = "hydra"
    page_accent = Palette.PURPLE

    def __init__(self, parent=None) -> None:
        super().__init__(
            "hydra",
            "Hydra",
            "Online login brute-force auditor for SSH, FTP, RDP, web forms and more.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Target & service", "Hydra needs either a username or a username list, plus a password or password list.", "hydra", Palette.PURPLE)
        grid = form_grid()

        self.target_input = make_input("192.168.1.50")
        grid.addWidget(make_label("Target"), 0, 0)
        grid.addWidget(self.target_input, 0, 1)

        self.service_combo = make_combo(self.SERVICES)
        grid.addWidget(make_label("Service"), 1, 0)
        grid.addWidget(self.service_combo, 1, 1)

        self.port_spin = make_spin(0, 65535, 0)
        self.port_spin.setSpecialValueText("default")
        grid.addWidget(make_label("Port (-s)"), 2, 0)
        grid.addWidget(self.port_spin, 2, 1)

        self.user_input = make_input("single username (-l)")
        grid.addWidget(make_label("Username"), 3, 0)
        grid.addWidget(self.user_input, 3, 1)

        self.userlist_input = make_input("path to username list (-L, overrides username)")
        grid.addWidget(make_label("Username list"), 4, 0)
        grid.addWidget(self.userlist_input, 4, 1)

        self.pass_input = make_input("single password (-p)")
        grid.addWidget(make_label("Password"), 5, 0)
        grid.addWidget(self.pass_input, 5, 1)

        self.passlist_input = make_input("e.g. /usr/share/wordlists/rockyou.txt (-P)")
        grid.addWidget(make_label("Password list"), 6, 0)
        grid.addWidget(self.passlist_input, 6, 1)

        self.tasks_spin = make_spin(1, 64, 4)
        grid.addWidget(make_label("Parallel tasks (-t)"), 7, 0)
        grid.addWidget(self.tasks_spin, 7, 1)
        card.body.addLayout(grid)

        opts = QHBoxLayout()
        opts.setSpacing(18)
        self.opt_found = make_checkbox("Stop on first success (-f)", True)
        self.opt_verbose = make_checkbox("Verbose (-V)", False)
        opts.addWidget(self.opt_found)
        opts.addWidget(self.opt_verbose)
        opts.addStretch(1)
        card.body.addLayout(opts)

        self.extra_input = make_input("additional hydra flags or module options")
        card.body.addWidget(make_label("Extra arguments"))
        card.body.addWidget(self.extra_input)

        self.add_command_preview(card)
        self.add_action_row(card, "▶  RUN HYDRA")
        self.add_form_card(card)
        self.register_preview_fields(
            self.target_input, self.service_combo, self.port_spin, self.user_input,
            self.userlist_input, self.pass_input, self.passlist_input, self.tasks_spin,
            self.opt_found, self.opt_verbose, self.extra_input,
        )

    def build_argv(self) -> Optional[List[str]]:
        target = self.target_input.text().strip()
        if not target:
            return None  # type: ignore[return-value]
        argv = ["hydra"]
        user = self.user_input.text().strip()
        userlist = self.userlist_input.text().strip()
        if userlist:
            argv.extend(["-L", userlist])
        elif user:
            argv.extend(["-l", user])
        else:
            return None  # type: ignore[return-value]
        password = self.pass_input.text()
        passlist = self.passlist_input.text().strip()
        if passlist:
            argv.extend(["-P", passlist])
        elif password:
            argv.extend(["-p", password])
        else:
            return None  # type: ignore[return-value]
        if self.port_spin.value() > 0:
            argv.extend(["-s", str(self.port_spin.value())])
        argv.extend(["-t", str(self.tasks_spin.value())])
        if self.opt_found.isChecked():
            argv.append("-f")
        if self.opt_verbose.isChecked():
            argv.append("-V")
        argv.append(self.service_combo.currentText())
        argv.extend(self.extra_args(self.extra_input.text()))
        argv.append(target)
        return argv

    def validate(self) -> bool:
        ok = True
        if not self.target_input.text().strip():
            self.mark_invalid(self.target_input, "Enter the target host or IP.")
            ok = False
        if not self.user_input.text().strip() and not self.userlist_input.text().strip():
            self.mark_invalid(self.user_input, "Provide a username or a username list path.")
            ok = False
        if not self.pass_input.text() and not self.passlist_input.text().strip():
            self.mark_invalid(self.pass_input, "Provide a password or a password list path.")
            ok = False
        return ok


# ---------------------------------------------------------------------------
# Hashcat
# ---------------------------------------------------------------------------

class HashcatPage(ExternalToolPage):
    binary = ("hashcat",)
    install_hint = "sudo apt update && sudo apt install -y hashcat"
    needs_root = True

    HASH_MODES = [
        ("0 — MD5", "0"),
        ("100 — SHA1", "100"),
        ("1400 — SHA-256", "1400"),
        ("1700 — SHA-512", "1700"),
        ("1000 — NTLM", "1000"),
        ("1800 — sha512crypt ($6$)", "1800"),
        ("500 — md5crypt ($1$)", "500"),
        ("22000 — WPA-PBKDF2-PMKID+EAPOL", "22000"),
        ("3200 — bcrypt ($2*$)", "3200"),
    ]
    ATTACK_MODES = [
        ("0 — Straight (dictionary)", "0"),
        ("1 — Combination", "1"),
        ("3 — Brute-force / mask", "3"),
        ("6 — Hybrid wordlist + mask", "6"),
    ]

    page_icon = "hashcat"
    page_accent = Palette.ACCENT

    def __init__(self, parent=None) -> None:
        super().__init__(
            "hashcat",
            "Hashcat",
            "GPU/CPU-accelerated password hash recovery — run on hashes you are authorised to test.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Hash & mode", "Paste a single hash here, or supply a hash file path. Hashcat typically needs root for device access.", "hashcat", Palette.ACCENT)
        grid = form_grid()

        self.hash_input = make_input("e.g. 5d41402abc4b2a76b9719d911017c592")
        grid.addWidget(make_label("Hash value"), 0, 0)
        grid.addWidget(self.hash_input, 0, 1)

        self.hashfile_input = make_input("or path to a hash file")
        grid.addWidget(make_label("Hash file"), 1, 0)
        grid.addWidget(self.hashfile_input, 1, 1)

        self.mode_combo = make_combo([label for label, _ in self.HASH_MODES])
        grid.addWidget(make_label("Hash type (-m)"), 2, 0)
        grid.addWidget(self.mode_combo, 2, 1)

        self.attack_combo = make_combo([label for label, _ in self.ATTACK_MODES])
        self.attack_combo.currentIndexChanged.connect(self._attack_changed)
        grid.addWidget(make_label("Attack mode (-a)"), 3, 0)
        grid.addWidget(self.attack_combo, 3, 1)

        self.wordlist_input = make_input("/usr/share/wordlists/rockyou.txt")
        self.wordlist_input.setText("/usr/share/wordlists/rockyou.txt")
        grid.addWidget(make_label("Wordlist"), 4, 0)
        grid.addWidget(self.wordlist_input, 4, 1)

        self.mask_input = make_input("?a?a?a?a?a?a (mask for attack mode 3/6)")
        grid.addWidget(make_label("Mask"), 5, 0)
        grid.addWidget(self.mask_input, 5, 1)
        card.body.addLayout(grid)

        self.extra_input = make_input("e.g. -w 3 --force (additional arguments)")
        card.body.addWidget(make_label("Extra arguments"))
        card.body.addWidget(self.extra_input)

        self.add_command_preview(card)
        self.add_action_row(card, "▶  RUN HASHCAT")
        self.add_form_card(card)
        self.register_preview_fields(
            self.hash_input, self.hashfile_input, self.mode_combo, self.attack_combo,
            self.wordlist_input, self.mask_input, self.extra_input,
        )

    def _attack_changed(self, index: int) -> None:
        mode = "0"
        if 0 <= index < len(self.ATTACK_MODES):
            mode = self.ATTACK_MODES[index][1]
        needs_wordlist = mode in ("0", "1", "6")
        needs_mask = mode in ("3", "6")
        self.wordlist_input.setEnabled(needs_wordlist)
        self.mask_input.setEnabled(needs_mask)

    def build_argv(self) -> Optional[List[str]]:
        target_hash = self.hashfile_input.text().strip() or self.hash_input.text().strip()
        if not target_hash:
            return None  # type: ignore[return-value]
        mode = self.HASH_MODES[self.mode_combo.currentIndex()][1]
        attack = self.ATTACK_MODES[self.attack_combo.currentIndex()][1]
        argv = ["hashcat", "-m", mode, "-a", attack, target_hash]
        if attack in ("0", "1", "6"):
            wordlist = self.wordlist_input.text().strip()
            if wordlist:
                argv.append(wordlist)
        if attack in ("3", "6"):
            mask = self.mask_input.text().strip()
            if mask:
                argv.append(mask)
        argv.extend(self.extra_args(self.extra_input.text()))
        return argv

    def validate(self) -> bool:
        target_hash = self.hashfile_input.text().strip() or self.hash_input.text().strip()
        if not target_hash:
            self.mark_invalid(self.hash_input, "Paste a hash value or enter a hash file path.")
            return False
        attack = self.ATTACK_MODES[self.attack_combo.currentIndex()][1]
        if attack in ("0", "1", "6") and not self.wordlist_input.text().strip():
            self.mark_invalid(self.wordlist_input, "This attack mode needs a wordlist path.")
            return False
        if attack in ("3", "6") and not self.mask_input.text().strip():
            self.mark_invalid(self.mask_input, "This attack mode needs a mask (e.g. ?a?a?a?a?a?a).")
            return False
        return True


# ---------------------------------------------------------------------------
# WPScan
# ---------------------------------------------------------------------------

class WpscanPage(ExternalToolPage):
    binary = ("wpscan",)
    install_hint = "sudo apt update && sudo apt install -y wpscan"

    ENUMERATIONS = [
        ("Vulnerable plugins, themes & users (vp,vt,u)", "vp,vt,u"),
        ("Users only (u)", "u"),
        ("Vulnerable plugins (vp)", "vp"),
        ("Vulnerable themes (vt)", "vt"),
        ("All plugins (ap)", "ap"),
        ("All themes (at)", "at"),
        ("None", ""),
    ]

    page_icon = "wpscan"
    page_accent = Palette.BLUE

    def __init__(self, parent=None) -> None:
        super().__init__(
            "wpscan",
            "WPScan",
            "WordPress vulnerability, plugin and user enumeration scanner.",
            parent,
        )
        self._build()
        self.finish_form()

    def _build(self) -> None:
        card = Card("Target site", "WPScan benefits from a free API token for vulnerability data — paste one if you have it.", "wpscan", Palette.BLUE)
        grid = form_grid()

        self.url_input = make_input("https://example.com")
        grid.addWidget(make_label("URL (--url)"), 0, 0)
        grid.addWidget(self.url_input, 0, 1)

        self.enum_combo = make_combo([label for label, _ in self.ENUMERATIONS])
        grid.addWidget(make_label("Enumerate"), 1, 0)
        grid.addWidget(self.enum_combo, 1, 1)

        self.token_input = make_input("WPScan API token (optional)")
        grid.addWidget(make_label("API token"), 2, 0)
        grid.addWidget(self.token_input, 2, 1)
        card.body.addLayout(grid)

        opts = QHBoxLayout()
        opts.setSpacing(18)
        self.opt_anon = make_checkbox("Random user-agent (--random-user-agent)", True)
        self.opt_nossl = make_checkbox("Disable TLS checks (--disable-tls-checks)", False)
        opts.addWidget(self.opt_anon)
        opts.addWidget(self.opt_nossl)
        opts.addStretch(1)
        card.body.addLayout(opts)

        self.extra_input = make_input("additional wpscan flags")
        card.body.addWidget(make_label("Extra arguments"))
        card.body.addWidget(self.extra_input)

        self.add_command_preview(card)
        self.add_action_row(card, "▶  RUN WPSCAN")
        self.add_form_card(card)
        self.register_preview_fields(
            self.url_input, self.enum_combo, self.token_input, self.opt_anon,
            self.opt_nossl, self.extra_input,
        )

    def build_argv(self) -> Optional[List[str]]:
        url = self.url_input.text().strip()
        if not url:
            return None  # type: ignore[return-value]
        argv = ["wpscan", "--url", url]
        enum_value = self.ENUMERATIONS[self.enum_combo.currentIndex()][1]
        if enum_value:
            argv.extend(["--enumerate", enum_value])
        if self.opt_anon.isChecked():
            argv.append("--random-user-agent")
        if self.opt_nossl.isChecked():
            argv.append("--disable-tls-checks")
        token = self.token_input.text().strip()
        if token:
            argv.extend(["--api-token", token])
        argv.extend(self.extra_args(self.extra_input.text()))
        return argv

    def validate(self) -> bool:
        url = self.url_input.text().strip()
        if not url:
            self.mark_invalid(self.url_input, "Enter the WordPress site URL.")
            return False
        if not _looks_like_url(url):
            self.mark_invalid(self.url_input, "Enter a full URL including http:// or https://.")
            return False
        return True
