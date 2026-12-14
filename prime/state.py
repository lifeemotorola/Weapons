"""Workspace state for Kali Forge Prime.

Everything the platform learns lives in a :class:`Workspace`:

* **scope** — the hosts/CIDRs/URLs/wildcards a test is authorized to touch,
  plus exclusions. :func:`State.is_in_scope` is the single gate every active
  scanner must pass through.
* **assets** — hosts, ports, services, HTTP endpoints and TLS certificates
  discovered while scanning.
* **findings** — issues worth reporting, with severity, status, evidence,
  remediation and automatic recommendations keyed by finding type.
* **logs** — the session console in plain text (also written to disk).

State is a QObject so any page can connect to ``changed`` and refresh.
It is persisted to ``~/.kali-forge-prime/state.json`` (atomic write).
"""

from __future__ import annotations

import ipaddress
import json
import os
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt5.QtCore import QObject, pyqtSignal

STATE_DIR = Path.home() / ".kali-forge-prime"
STATE_FILE = STATE_DIR / "state.json"


# ---------------------------------------------------------------------------
# Scope matching
# ---------------------------------------------------------------------------

def _strip_scheme(value: str) -> str:
    value = value.strip().lower()
    for prefix in ("http://", "https://", "ftp://"):
        if value.startswith(prefix):
            value = value[len(prefix):]
    if "/" in value and "://" not in value:
        # A URL path is not part of a host target — keep the authority only,
        # unless this looks like a CIDR (which contains '/' too).
        head, _, tail = value.partition("/")
        if tail.replace(".", "").isdigit() or "," in tail or ":" in tail:
            return value
        return head
    return value.rstrip("/")


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def matches_entry(target: str, entry: str) -> bool:
    """True if *target* falls under the scope *entry*.

    Entries may be: exact host/IP, ``*.domain`` wildcard, ``.domain`` suffix,
    CIDR (``10.0.0.0/24``), or a URL (its host is used).
    """
    target = _strip_scheme(target)
    entry = _strip_scheme(entry)
    if not target or not entry:
        return False
    # Strip any path/port from the target for host matching, keep for exact URL match.
    target_host = target.split("/")[0].split(":")[0]
    entry_host = entry.split("/")[0].split(":")[0]

    if target == entry or target_host == entry_host:
        return True

    # CIDR containment (both IPs, or resolve target if it's a name is out of scope here)
    if "/" in entry:
        try:
            network = ipaddress.ip_network(entry, strict=False)
            try:
                return ipaddress.ip_address(target_host) in network
            except ValueError:
                return False
        except ValueError:
            pass

    # Wildcards and suffix matching
    if entry.startswith("*."):
        suffix = entry[1:]  # '.example.com'
        return target_host.endswith(suffix) or target_host == entry[2:]
    if entry.startswith("."):
        return target_host.endswith(entry) or target_host == entry[1:]
    # hostname: allow subdomains of a bare domain entry
    if not _is_ip(entry_host) and target_host.endswith("." + entry_host):
        return True
    return False


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class Scope:
    include: List[str] = field(default_factory=list)
    exclude: List[str] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not self.include

    def is_allowed(self, target: str) -> bool:
        if not self.include:
            return False
        if any(matches_entry(target, rule) for rule in self.exclude):
            return False
        return any(matches_entry(target, rule) for rule in self.include)

    def to_dict(self) -> dict:
        return {"include": list(self.include), "exclude": list(self.exclude)}

    @staticmethod
    def from_dict(data: dict) -> "Scope":
        return Scope(include=list(data.get("include", [])), exclude=list(data.get("exclude", [])))


@dataclass
class Asset:
    """A discovered host, with its ports, web and TLS records."""

    host: str
    ip: str = ""
    ports: List[int] = field(default_factory=list)
    services: Dict[str, str] = field(default_factory=dict)      # "port" -> banner/service
    urls: List[str] = field(default_factory=list)
    tls: Dict[str, str] = field(default_factory=dict)
    source: str = "pipeline"
    first_seen: float = field(default_factory=lambda: time.time())
    last_seen: float = field(default_factory=lambda: time.time())

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(data: dict) -> "Asset":
        return Asset(
            host=data.get("host", ""), ip=data.get("ip", ""),
            ports=list(data.get("ports", [])),
            services=dict(data.get("services", {})),
            urls=list(data.get("urls", [])),
            tls=dict(data.get("tls", {})),
            source=data.get("source", "pipeline"),
            first_seen=float(data.get("first_seen", time.time())),
            last_seen=float(data.get("last_seen", time.time())),
        )


# Automatic recommendations keyed by finding type.
RECOMMENDATIONS: Dict[str, str] = {
    "open-port": "Confirm this service is required and reachable only from trusted networks; close or firewall it otherwise.",
    "risky-service": "Replace or filter this legacy/insecure service (Telnet, FTP, SNMPv1, RDP) behind a VPN or jump host, and enforce MFA.",
    "tls-invalid": "Fix the certificate chain (renew if expired, reissue for the correct hostname) and enable automated renewal.",
    "tls-expiring": "Renew the certificate before it expires and automate renewal (e.g. ACME).",
    "weak-tls-protocol": "Disable TLS 1.0/1.1 and legacy ciphers; require TLS 1.2+ with modern cipher suites.",
    "missing-hsts": "Add Strict-Transport-Security with a long max-age and includeSubDomains.",
    "missing-csp": "Define a Content-Security-Policy that restricts script and frame sources.",
    "missing-header": "Add the missing security header reported above.",
    "server-banner": "Suppress version banners (Server, X-Powered-By) and keep the stack patched.",
    "exposed-path": "Confirm the exposed path is intentional; if not, remove it or restrict access (auth/IP allowlist).",
    "subdomain": "Inventory this host: verify ownership, patch its stack, and include it in the scope of regular testing.",
    "sensitive-file": "Remove the exposed file from the web root immediately and rotate any secrets it contained.",
    "k8s-api": "Do not expose the Kubernetes API publicly; require authentication and network policy.",
    "redis-open": "Bind Redis to localhost or firewall it and require authentication.",
    "db-open": "Never expose the database port publicly; restrict to application hosts and require strong auth.",
    "docker-api": "Never expose the Docker daemon over TCP without mutual TLS; restrict to localhost.",
}


def recommendation_for(kind: str) -> str:
    return RECOMMENDATIONS.get(kind, "Review the finding and remediate according to your organization's policy.")


@dataclass
class Finding:
    id: str
    title: str
    severity: str = "info"            # critical | high | medium | low | info
    status: str = "open"              # open | triaged | fixed | accepted
    target: str = ""
    kind: str = "info"
    evidence: str = ""
    recommendation: str = ""
    created: float = field(default_factory=lambda: time.time())
    updated: float = field(default_factory=lambda: time.time())

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(data: dict) -> "Finding":
        return Finding(
            id=data.get("id", ""), title=data.get("title", ""),
            severity=data.get("severity", "info"), status=data.get("status", "open"),
            target=data.get("target", ""), kind=data.get("kind", "info"),
            evidence=data.get("evidence", ""),
            recommendation=data.get("recommendation", ""),
            created=float(data.get("created", time.time())),
            updated=float(data.get("updated", time.time())),
        )


# ---------------------------------------------------------------------------
# Workspace
# ---------------------------------------------------------------------------

class State(QObject):
    """Single source of truth for the active workspace."""

    changed = pyqtSignal()
    log = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.workspace_id = "default"
        self.name = "My engagement"
        self.client = ""
        self.authorized = False
        self.scope = Scope()
        self.assets: Dict[str, Asset] = {}
        self.findings: List[Finding] = []
        self.logs: List[str] = []
        self._finding_seq = 0
        self.load()

    # -- scope ---------------------------------------------------------

    def is_in_scope(self, target: str) -> bool:
        """Gate for every active scan: requires an explicit, authorized scope."""
        if self.scope.is_empty():
            return False
        if not self.authorized:
            return False
        return self.scope.is_allowed(target)

    def scope_problem(self, target: str) -> Optional[str]:
        """Explain *why* a target is not allowed, or None if allowed."""
        if self.scope.is_empty():
            return "No scope defined. Add target(s) on the Engagements page first."
        if not self.authorized:
            return "Authorization is not confirmed. Tick 'I have written authorization' on the Engagements page."
        if any(matches_entry(target, rule) for rule in self.scope.exclude):
            return f"'{target}' matches an exclusion rule and is out of scope."
        if not self.scope.is_allowed(target):
            return f"'{target}' is outside the defined scope."
        return None

    # -- assets --------------------------------------------------------

    def get_asset(self, host: str) -> Asset:
        key = _strip_scheme(host).split("/")[0].lower()
        asset = self.assets.get(key)
        if asset is None:
            asset = Asset(host=key)
            self.assets[key] = asset
        return asset

    def add_ports(self, host: str, ports: List[int], banners: Optional[Dict[str, str]] = None,
                  ip: str = "") -> Asset:
        asset = self.get_asset(host)
        if ip:
            asset.ip = ip
        existing = set(asset.ports)
        for port in ports:
            if port not in existing:
                asset.ports.append(port)
                existing.add(port)
        asset.ports.sort()
        if banners:
            for port, banner in banners.items():
                if banner:
                    asset.services[str(port)] = banner
        asset.last_seen = time.time()
        self.save()
        self.changed.emit()
        return asset

    def add_signals_to_asset(self, host: str, signals: List[str]) -> None:
        asset = self.get_asset(host)
        for sig in signals:
            if sig and sig not in asset.services.get("signals", ""):
                asset.services["signals"] = (asset.services.get("signals", "") + " | " + sig).strip(" |")
        self.changed.emit()

    # -- findings ------------------------------------------------------

    def _next_id(self) -> str:
        self._finding_seq += 1
        return f"F-{self._finding_seq:04d}"

    def add_finding(self, title: str, severity: str = "info", target: str = "",
                    kind: str = "info", evidence: str = "",
                    recommendation: Optional[str] = None) -> Finding:
        finding = Finding(
            id=self._next_id(), title=title, severity=severity, target=target,
            kind=kind, evidence=evidence,
            recommendation=recommendation if recommendation is not None else recommendation_for(kind),
        )
        self.findings.append(finding)
        self.save()
        self.changed.emit()
        return finding

    def finding_exists(self, title: str, target: str) -> bool:
        return any(f.title == title and f.target == target for f in self.findings)

    def update_finding(self, finding_id: str, **fields) -> None:
        for finding in self.findings:
            if finding.id == finding_id:
                for key, value in fields.items():
                    if hasattr(finding, key):
                        setattr(finding, key, value)
                finding.updated = time.time()
                break
        self.save()
        self.changed.emit()

    def delete_finding(self, finding_id: str) -> None:
        self.findings = [f for f in self.findings if f.id != finding_id]
        self.save()
        self.changed.emit()

    def severity_counts(self) -> Dict[str, int]:
        counts = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
        for finding in self.findings:
            if finding.severity in counts:
                counts[finding.severity] += 1
        return counts

    def status_counts(self) -> Dict[str, int]:
        counts = {"open": 0, "triaged": 0, "fixed": 0, "accepted": 0}
        for finding in self.findings:
            counts[finding.status] = counts.get(finding.status, 0) + 1
        return counts

    # -- logging -------------------------------------------------------

    def add_log(self, text: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        for line in text.rstrip("\n").split("\n"):
            self.logs.append(f"[{stamp}] {line}")
        self.log.emit(text)

    # -- persistence ---------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "version": 1,
            "workspace_id": self.workspace_id,
            "name": self.name,
            "client": self.client,
            "authorized": self.authorized,
            "scope": self.scope.to_dict(),
            "assets": {k: v.to_dict() for k, v in self.assets.items()},
            "findings": [f.to_dict() for f in self.findings],
            "finding_seq": self._finding_seq,
            "updated": datetime.now(timezone.utc).isoformat(),
        }

    def save(self) -> bool:
        try:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = STATE_FILE.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
            os.replace(tmp, STATE_FILE)
            return True
        except OSError:
            return False

    def load(self) -> None:
        if not STATE_FILE.exists():
            return
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        self.workspace_id = data.get("workspace_id", "default")
        self.name = data.get("name", "My engagement")
        self.client = data.get("client", "")
        self.authorized = bool(data.get("authorized", False))
        self.scope = Scope.from_dict(data.get("scope", {}))
        self.assets = {k: Asset.from_dict(v) for k, v in data.get("assets", {}).items()}
        self.findings = [Finding.from_dict(f) for f in data.get("findings", [])]
        self._finding_seq = int(data.get("finding_seq", len(self.findings)))

    def reset(self) -> None:
        self.workspace_id = "default"
        self.name = "My engagement"
        self.client = ""
        self.authorized = False
        self.scope = Scope()
        self.assets = {}
        self.findings = []
        self._finding_seq = 0
        self.save()
        self.changed.emit()


def scope_summary(scope: Scope) -> str:
    included = ", ".join(scope.include[:3]) if scope.include else "no targets"
    if len(scope.include) > 3:
        included += f" +{len(scope.include) - 3}"
    return included


def asset_summary_text(asset: Asset) -> str:
    parts = []
    if asset.ports:
        parts.append(f"{len(asset.ports)} port(s)")
    parts.extend(asset.urls[:2])
    return " · ".join(parts) if parts else "no details yet"
