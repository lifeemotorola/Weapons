"""Asyncio operations engine: deep scanner, auto-recon pipeline, monitor.

Design
------
* :class:`AsyncEngine` owns a background thread running an asyncio event loop.
  Coroutines are submitted with :meth:`AsyncEngine.submit` and can be cancelled
  with :meth:`AsyncEngine.cancel`.
* The **pipeline** (:func:`run_pipeline`) chains DNS discovery, port scanning,
  TLS inspection and HTTP analysis for every in-scope host, writing assets and
  findings into the :class:`prime.state.State` as it goes.
* The **deep scanner** (:func:`deep_scan`) probes hosts with high concurrency
  and optional banner fingerprinting.
* :func:`monitor_snapshot` reads live TCP state from ``/proc`` (or psutil when
  installed) for the Connection Monitor page.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import ipaddress
import os
import re
import socket
import ssl
import struct
import threading
import time
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine, Dict, Iterable, List, Optional, Sequence, Tuple

# Reuse the proven pure-Python analyzers from Kali Forge where helpful.
from kaligui.core import netutil

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TOP_PORTS: List[int] = [
    21, 22, 23, 25, 53, 80, 110, 111, 135, 139, 143, 161, 389, 443, 445, 465,
    587, 636, 993, 995, 1433, 1521, 2049, 2375, 3000, 3306, 3389, 5000, 5432,
    5900, 5984, 6379, 8080, 8000, 8443, 8888, 9000, 9090, 9200, 11211, 27017,
]

#: port -> (service, risk finding severity or None)
RISKY_SERVICES: Dict[int, Tuple[str, Optional[str], str]] = {
    21: ("ftp", "medium", "FTP transmits credentials in cleartext"),
    23: ("telnet", "high", "Telnet transmits credentials and data in cleartext"),
    135: ("msrpc", "medium", "Windows RPC exposed — often harvestable"),
    139: ("netbios-ssn", "medium", "NetBIOS session service exposed"),
    445: ("smb", "high", "SMB exposed — frequent ransomware entry point"),
    1433: ("mssql", "high", "Microsoft SQL Server exposed to the network"),
    2375: ("docker", "critical", "Docker daemon API exposed without TLS (unauthenticated RCE)"),
    3306: ("mysql", "high", "MySQL exposed to the network"),
    3389: ("rdp", "high", "Remote Desktop Protocol exposed — brute-force target"),
    5432: ("postgresql", "high", "PostgreSQL exposed to the network"),
    5900: ("vnc", "high", "VNC exposed — often weak or no authentication"),
    6379: ("redis", "critical", "Redis exposed — often unauthenticated, allows RCE via config"),
    9200: ("elasticsearch", "high", "Elasticsearch exposed — often unauthenticated data access"),
    27017: ("mongodb", "high", "MongoDB exposed — often unauthenticated data access"),
    11211: ("memcached", "medium", "Memcached exposed — amplification and data exposure"),
}

WEB_PATHS = [
    "/robots.txt", "/sitemap.xml", "/.git/HEAD", "/.env", "/.env.bak",
    "/.DS_Store", "/backup.zip", "/backup.sql", "/wp-login.php",
    "/wp-config.php.bak", "/server-status", "/phpinfo.php", "/.htaccess",
    "/config.php", "/admin", "/admin/login", "/api", "/swagger.json",
    "/actuator/health", "/.well-known/security.txt",
]

SENSITIVE_PATHS = {
    "/.git/HEAD": ("Exposed .git repository", "high", "sensitive-file"),
    "/.env": ("Exposed .env file", "critical", "sensitive-file"),
    "/.env.bak": ("Exposed .env backup", "critical", "sensitive-file"),
    "/backup.zip": ("Exposed backup archive", "high", "sensitive-file"),
    "/backup.sql": ("Exposed SQL dump", "high", "sensitive-file"),
    "/wp-config.php.bak": ("Exposed WordPress config backup", "critical", "sensitive-file"),
    "/.htaccess": ("Exposed Apache .htaccess", "medium", "exposed-path"),
    "/config.php": ("Exposed config.php", "high", "sensitive-file"),
    "/phpinfo.php": ("Exposed phpinfo() page", "medium", "exposed-path"),
    "/server-status": ("Exposed Apache server-status", "medium", "exposed-path"),
    "/.DS_Store": ("Exposed .DS_Store (directory listing metadata)", "low", "exposed-path"),
}

SECURITY_HEADERS = [
    ("strict-transport-security", "Strict-Transport-Security", "missing-hsts", True),
    ("content-security-policy", "Content-Security-Policy", "missing-csp", True),
    ("x-content-type-options", "X-Content-Type-Options", "missing-header", False),
    ("x-frame-options", "X-Frame-Options", "missing-header", False),
    ("referrer-policy", "Referrer-Policy", "missing-header", False),
    ("permissions-policy", "Permissions-Policy", "missing-header", False),
]


# ---------------------------------------------------------------------------
# Background asyncio runner
# ---------------------------------------------------------------------------

class AsyncEngine:
    """A dedicated asyncio event loop on a daemon thread."""

    def __init__(self) -> None:
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run, name="prime-asyncio", daemon=True)
        self._thread.start()
        self._current: Optional[concurrent.futures.Future] = None

    def _run(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def submit(self, coro: Coroutine, on_done: Optional[Callable[[Any], None]] = None,
               on_error: Optional[Callable[[BaseException], None]] = None) -> concurrent.futures.Future:
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        self._current = future

        if on_done or on_error:
            def _callback(fut: concurrent.futures.Future) -> None:
                if fut.cancelled():
                    return
                exc = fut.exception()
                if exc is not None:
                    if on_error:
                        on_error(exc)
                elif on_done:
                    on_done(fut.result())

            future.add_done_callback(_callback)
        return future

    def cancel(self) -> None:
        if self._current is not None and not self._current.done():
            self._current.cancel()

    def is_busy(self) -> bool:
        return self._current is not None and not self._current.done()

    def shutdown(self) -> None:
        try:
            self._loop.call_soon_threadsafe(self._loop.stop)
        except RuntimeError:
            pass


# ---------------------------------------------------------------------------
# Low-level async helpers
# ---------------------------------------------------------------------------

async def resolve_host(host: str, timeout: float = 4.0) -> Optional[str]:
    loop = asyncio.get_event_loop()
    try:
        return await asyncio.wait_for(
            loop.run_in_executor(None, socket.gethostbyname, host), timeout
        )
    except (asyncio.TimeoutError, socket.gaierror, OSError):
        return None


async def _probe_port(host: str, port: int, timeout: float, semaphore: asyncio.Semaphore,
                      grab_banner: bool = True) -> Optional[Tuple[int, str]]:
    async with semaphore:
        writer = None
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout
            )
        except (asyncio.TimeoutError, ConnectionRefusedError, OSError, ssl.SSLError):
            return None
        banner = ""
        if grab_banner:
            try:
                data = await asyncio.wait_for(reader.read(256), 0.6)
                if data:
                    banner = data.decode("latin-1", errors="replace").strip()
                    banner = re.sub(r"\s+", " ", banner)[:120]
            except (asyncio.TimeoutError, OSError):
                pass
        try:
            writer.close()
            await asyncio.wait_for(writer.wait_closed(), 0.4)
        except Exception:  # noqa: BLE001
            pass
        return port, banner


async def deep_scan(host: str, ports: Sequence[int], timeout: float = 0.8,
                    concurrency: int = 300, progress: Optional[Callable[[int, int, int], None]] = None,
                    grab_banner: bool = True) -> List[Tuple[int, str]]:
    """High-concurrency asyncio TCP connect scan with banner grabbing.

    *progress(done, total, open_count)* is called as probes finish.
    """
    semaphore = asyncio.Semaphore(concurrency)
    port_list = sorted({int(p) for p in ports if 0 < int(p) < 65536})
    if not port_list:
        return []
    tasks = [asyncio.create_task(_probe_port(host, p, timeout, semaphore, grab_banner)) for p in port_list]
    open_results: List[Tuple[int, str]] = []
    done = 0
    for coro in asyncio.as_completed(tasks):
        result = await coro
        done += 1
        if result is not None:
            open_results.append(result)
        if progress is not None:
            progress(done, len(port_list), len(open_results))
    open_results.sort()
    return open_results


def port_list_from_spec(spec: str) -> List[int]:
    """Parse '22,80,443,8000-8010' into a sorted port list."""
    ports: List[int] = []
    for token in spec.replace(" ", ",").split(","):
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
    return sorted({p for p in ports if 0 < p < 65535})


# ---------------------------------------------------------------------------
# TLS + HTTP analysis
# ---------------------------------------------------------------------------

async def inspect_tls_safe(host: str, port: int = 443, timeout: float = 5.0) -> Optional[dict]:
    """Async wrapper around the Kali Forge TLS inspector. Returns a dict or None."""
    loop = asyncio.get_event_loop()

    def _run() -> Optional[dict]:
        class _Ctx:
            def __init__(self) -> None:
                self.lines: List[str] = []

            def emit(self, text: str = "") -> None:
                self.lines.append(text)

            def check_cancel(self) -> None:
                pass

        ctx = _Ctx()
        try:
            netutil.inspect_tls(ctx, host=host, port=port, timeout=timeout)
        except Exception:  # noqa: BLE001
            return None
        raw = "\n".join(ctx.lines)
        plain = re.sub(r"\x1b\[[0-9;]*m", "", raw)
        info: Dict[str, Any] = {"host": host, "port": port, "valid": "verification failed" not in plain.lower(), "raw": plain}
        proto = re.search(r"Protocol\s+(\S+)", plain)
        if proto:
            info["protocol"] = proto.group(1)
        cipher = re.search(r"Cipher\s+(\S+)", plain)
        if cipher:
            info["cipher"] = cipher.group(1)
        days = re.search(r"\((\-?\d+) days remaining\)", plain)
        if days:
            info["days_left"] = int(days.group(1))
        issuer = re.search(r"Issuer\s+commonName\s+(.+)", plain)
        if issuer:
            info["issuer"] = issuer.group(1).strip()
        subject = re.search(r"Subject\s+commonName\s+(.+)", plain)
        if subject:
            info["subject"] = subject.group(1).strip()
        sans = re.findall(r"(?:DNS|IP Address)\s+(\S+)", plain)
        if sans:
            info["sans"] = sorted(set(sans))
        fp = re.search(r"SHA-256\s+([0-9A-F:]{40,})", plain)
        if fp:
            info["sha256"] = fp.group(1)
        return info

    try:
        return await asyncio.wait_for(loop.run_in_executor(None, _run), timeout + 4)
    except Exception:  # noqa: BLE001
        return None


async def http_probe(url: str, timeout: float = 6.0, user_agent: str = "KaliForgePrime/1.0") -> Optional[dict]:
    """Fetch a URL over plain asyncio streams (no external deps). Returns status/headers/body."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    host = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query

    ssl_ctx = None
    if parsed.scheme == "https":
        ssl_ctx = ssl.create_default_context()
        ssl_ctx.check_hostname = False
        ssl_ctx.verify_mode = ssl.CERT_NONE

    writer = None
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port, ssl=ssl_ctx), timeout
        )
        request = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}\r\n"
            f"User-Agent: {user_agent}\r\n"
            f"Accept: */*\r\n"
            f"Connection: close\r\n\r\n"
        )
        writer.write(request.encode())
        await writer.drain()
        raw = await asyncio.wait_for(reader.read(16000), timeout)
    except (asyncio.TimeoutError, OSError, ssl.SSLError, ValueError):
        return None
    finally:
        if writer is not None:
            try:
                writer.close()
            except Exception:  # noqa: BLE001
                pass

    text = raw.decode("utf-8", errors="replace")
    head, _, body = text.partition("\r\n\r\n")
    lines = head.split("\r\n")
    status = 0
    if lines and lines[0].startswith("HTTP/"):
        parts = lines[0].split()
        if len(parts) >= 2 and parts[1].isdigit():
            status = int(parts[1])
    headers: Dict[str, str] = {}
    for line in lines[1:]:
        if ":" in line:
            key, _, value = line.partition(":")
            headers[key.strip().lower()] = value.strip()
    title = ""
    match = re.search(r"<title[^>]*>(.*?)</title>", body, re.IGNORECASE | re.DOTALL)
    if match:
        title = re.sub(r"\s+", " ", match.group(1)).strip()[:90]
    return {
        "url": url, "status": status, "headers": headers, "title": title,
        "server": headers.get("server", ""), "body": body[:4000],
        "length": len(body),
    }


async def path_probe(base_url: str, paths: Sequence[str], timeout: float = 5.0,
                     concurrency: int = 12) -> List[Tuple[str, int, int]]:
    """Probe web paths concurrently. Returns ``[(path, status, length)]`` for non-404s."""
    semaphore = asyncio.Semaphore(concurrency)
    base = base_url.rstrip("/")

    async def _one(path: str) -> Optional[Tuple[str, int, int]]:
        async with semaphore:
            result = await http_probe(base + path, timeout=timeout)
            if result is None:
                return None
            status = result["status"]
            if status and status not in (404, 400):
                return path, status, result["length"]
            return None

    results = await asyncio.gather(*(_one(p) for p in paths), return_exceptions=True)
    out: List[Tuple[str, int, int]] = []
    for item in results:
        if isinstance(item, tuple):
            out.append(item)
    return out


# ---------------------------------------------------------------------------
# Auto-Recon pipeline
# ---------------------------------------------------------------------------

@dataclass
class PipelineResult:
    hosts_found: int = 0
    hosts_scanned: int = 0
    ports_open: int = 0
    findings_added: int = 0
    skipped_out_of_scope: int = 0
    duration: float = 0.0
    errors: List[str] = field(default_factory=list)


def _emit_line(emit: Callable[[str], None], text: str) -> None:
    emit(text if text.endswith("\n") else text + "\n")


async def run_pipeline(state, emit: Callable[[str], None], is_cancelled: Callable[[], bool],
                       discover_subdomains: bool = True,
                       ports: Optional[Sequence[int]] = None,
                       inspect_web: bool = True,
                       probe_paths: bool = True,
                       scan_timeout: float = 0.8) -> PipelineResult:
    """Full auto-recon across every scope target.

    Stages: resolve → discover subdomains → port scan → TLS/HTTP analysis →
    web path probing → findings. Scope is re-checked at every stage.
    """
    started = time.monotonic()
    result = PipelineResult()
    port_list = list(ports) if ports else list(TOP_PORTS)
    targets = list(state.scope.include)

    def log(text: str, tone: str = "") -> None:
        color = {"ok": "32", "warn": "33", "err": "31", "info": "36", "dim": "90"}.get(tone, "")
        prefix = f"\x1b[{color}m" if color else ""
        suffix = "\x1b[0m" if color else ""
        _emit_line(emit, f"{prefix}{text}{suffix}")

    log(f"Auto-Recon pipeline · {len(targets)} scope target(s) · {len(port_list)} ports", "info")
    log(f"Started {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}", "dim")
    log("")

    # ---- Stage 1: resolve + subdomain discovery ------------------------
    hosts: Dict[str, str] = {}   # host -> ip

    for entry in targets:
        if is_cancelled():
            log("Cancelled by user.", "warn")
            result.duration = time.monotonic() - started
            return result
        host = re.sub(r"^https?://", "", entry.strip().lower()).split("/")[0].split(":")[0]
        if not host:
            continue
        if not state.is_in_scope(host):
            result.skipped_out_of_scope += 1
            log(f"[skip] {host} — {state.scope_problem(host)}", "warn")
            continue
        ip = await resolve_host(host)
        if ip:
            hosts[host] = ip
        else:
            log(f"[warn] {host} did not resolve — skipping", "warn")

    log(f"Stage 1 · Resolved {len(hosts)} base host(s)", "ok")

    # subdomain discovery on domain-like targets
    if discover_subdomains:
        for entry in targets:
            if is_cancelled():
                break
            base_host = re.sub(r"^https?://", "", entry.strip().lower()).split("/")[0].split(":")[0]
            if not base_host or re.fullmatch(r"[0-9.]+", base_host) or base_host in hosts and "/" in base_host:
                continue
            if base_host not in hosts and not any(base_host.endswith(h) for h in hosts):
                # only enumerate domains that are actually in scope targets
                if not state.is_in_scope(base_host):
                    continue
            words = list(dict.fromkeys(netutil.SUBDOMAIN_WORDLIST))
            semaphore = asyncio.Semaphore(60)

            async def _resolve(word: str) -> Optional[Tuple[str, str]]:
                async with semaphore:
                    candidate = f"{word}.{base_host}"
                    ip = await resolve_host(candidate, timeout=2.5)
                    return (candidate, ip) if ip else None

            found = 0
            tasks = [asyncio.create_task(_resolve(w)) for w in words]
            for coro in asyncio.as_completed(tasks):
                if is_cancelled():
                    break
                item = await coro
                if item is None:
                    continue
                candidate, ip = item
                if not state.is_in_scope(candidate):
                    result.skipped_out_of_scope += 1
                    continue
                hosts[candidate] = ip
                found += 1
                log(f"  [+] subdomain {candidate} → {ip}", "ok")
                # record finding-lite? keep as asset only; add subdomain finding for report
                title = "Subdomain discovered"
                if not state.finding_exists(title, candidate):
                    state.add_finding(
                        title=f"Subdomain in scope discovered: {candidate}", severity="info",
                        target=candidate, kind="subdomain",
                        evidence=f"{candidate} resolves to {ip}",
                    )
                    result.findings_added += 1
            log(f"Stage 1 · {base_host}: {found} subdomain(s) discovered", "dim")
            # pause between domains
            await asyncio.sleep(0)

    result.hosts_found = len(hosts)
    log(f"Stage 2 · Port scanning {len(hosts)} host(s)…", "info")
    log("")

    # ---- Stage 2-4: per host scan + analysis ---------------------------
    for index, (host, ip) in enumerate(sorted(hosts.items()), start=1):
        if is_cancelled():
            log("Cancelled by user.", "warn")
            break
        if not state.is_in_scope(host):
            result.skipped_out_of_scope += 1
            continue

        log(f"[{index}/{len(hosts)}] {host}  ({ip})", "info")
        try:
            open_ports = await deep_scan(host, port_list, timeout=scan_timeout, concurrency=200)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            result.errors.append(f"{host}: {exc}")
            log(f"  scan error: {exc}", "err")
            continue

        port_numbers = [p for p, _ in open_ports]
        banners = {str(p): b for p, b in open_ports if b}
        state.add_ports(host, port_numbers, banners=banners, ip=ip)
        result.ports_open += len(port_numbers)
        result.hosts_scanned += 1

        if port_numbers:
            for p, banner in open_ports:
                label = ""
                if p in RISKY_SERVICES:
                    service, severity, reason = RISKY_SERVICES[p]
                    label = f"  [{service}]"
                    if severity:
                        title = f"Risky service exposed: {service} (port {p})"
                        if not state.finding_exists(title, host):
                            state.add_finding(
                                title=title, severity=severity, target=host, kind="risky-service",
                                evidence=f"{host}:{p} {service} — {reason}",
                            )
                            result.findings_added += 1
                log(f"  {p:>5} open{label}" + (f"  {banner[:60]}" if banner else ""), "ok" if p in RISKY_SERVICES else "")
            asset = state.get_asset(host)
            asset.services["signals"] = asset.services.get("signals", "")
        else:
            log("  no open ports in the scanned set", "dim")

        # TLS inspection for TLS ports
        tls_ports = [p for p in port_numbers if p in (443, 8443, 993, 995, 465, 636, 9443)]
        tls_ok = False
        for p in tls_ports:
            if is_cancelled():
                break
            info = await inspect_tls_safe(host, p)
            if not info:
                continue
            tls_ok = True
            asset = state.get_asset(host)
            asset.tls = {k: str(v) for k, v in info.items() if k != "raw"}
            if not info.get("valid", True):
                title = f"Invalid TLS certificate on port {p}"
                if not state.finding_exists(title, host):
                    state.add_finding(title=title, severity="high", target=host, kind="tls-invalid",
                                      evidence=f"Certificate verification failed on {host}:{p}")
                    result.findings_added += 1
                    log(f"  TLS: certificate INVALID on port {p}", "err")
            else:
                days_left = info.get("days_left")
                proto = info.get("protocol", "")
                log(f"  TLS: {proto} valid" + (f", expires in {days_left} d" if days_left is not None else ""), "dim")
                if days_left is not None and days_left < 0:
                    title = f"Expired TLS certificate on port {p}"
                    if not state.finding_exists(title, host):
                        state.add_finding(title=title, severity="high", target=host, kind="tls-invalid",
                                          evidence=f"Certificate expired {-days_left} days ago on {host}:{p}")
                        result.findings_added += 1
                elif days_left is not None and days_left <= 30:
                    title = f"TLS certificate expiring in {days_left} days"
                    if not state.finding_exists(title, host):
                        state.add_finding(title=title, severity="medium", target=host, kind="tls-expiring",
                                          evidence=f"Certificate on {host}:{p} expires in {days_left} days")
                        result.findings_added += 1
                if proto in ("TLSv1", "TLSv1.0", "TLSv1.1"):
                    title = f"Weak TLS protocol {proto} on port {p}"
                    if not state.finding_exists(title, host):
                        state.add_finding(title=title, severity="medium", target=host, kind="weak-tls-protocol",
                                          evidence=f"{host}:{p} negotiated {proto}")
                        result.findings_added += 1
            # cert SANs may reveal more in-scope subdomains
            for san in info.get("sans", [])[:8]:
                san_host = str(san).lower().lstrip("*.")
                if san_host and san_host not in hosts and state.is_in_scope(san_host):
                    hosts[san_host] = ""
                    log(f"  [+] SAN reveals in-scope host {san_host}", "ok")

        # HTTP analysis
        if inspect_web:
            web_ports = [p for p in port_numbers if p in (80, 443, 8000, 8080, 8443, 8888, 3000, 5000, 9000, 9090)]
            for p in web_ports:
                if is_cancelled():
                    break
                scheme = "https" if (p in (443, 8443) or (p not in (80, 8000, 8080, 8888) and tls_ok)) else "http"
                base_url = f"{scheme}://{host}" + ("" if p in (80, 443) else f":{p}")
                result_http = await http_probe(base_url)
                if result_http is None and scheme == "https":
                    base_url = f"http://{host}" + ("" if p == 80 else f":{p}")
                    result_http = await http_probe(base_url)
                if result_http is None:
                    continue
                asset = state.get_asset(host)
                if base_url not in asset.urls:
                    asset.urls.append(base_url)
                status = result_http["status"]
                log(f"  {base_url} → HTTP {status}" + (f"  “{result_http['title']}”" if result_http["title"] else ""), "")
                headers = result_http["headers"]
                # missing security headers
                missing: List[str] = []
                for header_key, display, kind, high in SECURITY_HEADERS:
                    if header_key not in headers:
                        missing.append(display)
                        title = f"Missing security header: {display}"
                        if not state.finding_exists(title, host):
                            state.add_finding(
                                title=title, severity="medium" if high else "low", target=host,
                                kind=kind, evidence=f"{base_url} response has no {display} header",
                            )
                            result.findings_added += 1
                if missing:
                    log(f"  headers missing: {', '.join(missing)}", "warn")
                # stack disclosure
                server = headers.get("server", "")
                powered = headers.get("x-powered-by", "")
                if server or powered:
                    title = "Server stack details disclosed"
                    if not state.finding_exists(title, host):
                        state.add_finding(
                            title=title, severity="low", target=host, kind="server-banner",
                            evidence=f"Server: {server or 'n/a'} · X-Powered-By: {powered or 'n/a'}",
                        )
                        result.findings_added += 1
                    log(f"  banner: Server={server or '-'} X-Powered-By={powered or '-'}", "dim")

                # exposed paths
                if probe_paths:
                    hits = await path_probe(base_url, WEB_PATHS, timeout=4.0, concurrency=10)
                    for path, pstatus, plen in hits:
                        log(f"  found {path} → {pstatus} ({plen} bytes)", "ok" if path in SENSITIVE_PATHS else "")
                        if path in SENSITIVE_PATHS:
                            title_base, severity, kind = SENSITIVE_PATHS[path]
                            title = f"{title_base} ({path})"
                            if not state.finding_exists(title, host):
                                state.add_finding(
                                    title=title, severity=severity, target=host, kind=kind,
                                    evidence=f"{base_url}{path} returned HTTP {pstatus} ({plen} bytes)",
                                )
                                result.findings_added += 1
                        elif path not in ("/robots.txt", "/sitemap.xml", "/.well-known/security.txt"):
                            title = f"Exposed path {path}"
                            if not state.finding_exists(title, host):
                                state.add_finding(
                                    title=title, severity="info", target=host, kind="exposed-path",
                                    evidence=f"{base_url}{path} returned HTTP {pstatus}",
                                )
                                result.findings_added += 1
        await asyncio.sleep(0)

    result.duration = time.monotonic() - started
    state.save()
    state.changed.emit()
    log("")
    log(f"Pipeline complete in {result.duration:.1f}s · hosts {result.hosts_scanned}/{result.hosts_found} "
        f"· open ports {result.ports_open} · new findings {result.findings_added}", "ok")
    if result.skipped_out_of_scope:
        log(f"Skipped {result.skipped_out_of_scope} out-of-scope item(s) — scope guard enforced.", "warn")
    return result


# ---------------------------------------------------------------------------
# Connection monitor
# ---------------------------------------------------------------------------

_TCP_STATES = {
    "01": "ESTABLISHED", "02": "SYN_SENT", "03": "SYN_RECV", "04": "FIN_WAIT1",
    "05": "FIN_WAIT2", "06": "TIME_WAIT", "07": "CLOSE", "08": "CLOSE_WAIT",
    "09": "LAST_ACK", "0A": "LISTEN", "0B": "CLOSING",
}


def _decode_ipv4(hex_addr: str) -> str:
    try:
        return socket.inet_ntoa(struct.pack("<L", int(hex_addr, 16)))
    except (ValueError, OSError):
        return hex_addr


def _decode_ipv6(hex_addr: str) -> str:
    try:
        raw = bytes.fromhex(hex_addr)
        # /proc stores IPv6 as four 32-bit little-endian words
        words = [raw[i:i + 4][::-1] for i in range(0, 16, 4)]
        return str(ipaddress.IPv6Address(b"".join(words)))
    except (ValueError, OSError):
        return hex_addr


def monitor_snapshot() -> Tuple[List[dict], Optional[str]]:
    """Return (connections, error). Uses psutil if available, else /proc on Linux."""
    try:
        import psutil  # type: ignore

        rows = []
        for conn in psutil.net_connections(kind="inet"):
            local = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else ""
            remote = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else ""
            rows.append({
                "proto": "tcp" if conn.type == socket.SOCK_STREAM else "udp",
                "local": local, "remote": remote or "*",
                "state": conn.status, "pid": conn.pid or "",
            })
        return rows, None
    except Exception:  # noqa: BLE001
        pass

    rows: List[dict] = []
    proc = "/proc/net/tcp"
    if not os.path.exists(proc):
        return rows, "Neither psutil nor /proc/net/tcp is available on this system."

    def _read(path: str, is_v6: bool = False) -> None:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as handle:
                next(handle, None)
                for line in handle:
                    parts = line.split()
                    if len(parts) < 4:
                        continue
                    local_hex, local_port_hex = parts[1].split(":")
                    remote_hex, remote_port_hex = parts[2].split(":")
                    state_code = parts[3].upper()
                    if is_v6:
                        local_ip = _decode_ipv6(local_hex)
                        remote_ip = _decode_ipv6(remote_hex)
                    else:
                        local_ip = _decode_ipv4(local_hex)
                        remote_ip = _decode_ipv4(remote_hex)
                    rows.append({
                        "proto": "tcp6" if is_v6 else "tcp",
                        "local": f"{local_ip}:{int(local_port_hex, 16)}",
                        "remote": "*" if remote_hex.strip("0") == "" else f"{remote_ip}:{int(remote_port_hex, 16)}",
                        "state": _TCP_STATES.get(state_code, state_code),
                        "pid": "",
                    })
        except OSError:
            pass

    _read("/proc/net/tcp")
    _read("/proc/net/tcp6", is_v6=True)
    _read("/proc/net/udp")
    return rows, None


# ---------------------------------------------------------------------------
# Misc helpers used by pages
# ---------------------------------------------------------------------------

def fingerprint_banner(banner: str) -> str:
    """Best-effort service naming from a raw banner string."""
    lowered = banner.lower()
    rules = [
        ("ssh", "SSH"), ("http/", "HTTP"), ("smtp", "SMTP"), ("ftp", "FTP"),
        ("mysql", "MySQL"), ("redis", "Redis"), ("mongodb", "MongoDB"),
        ("pop3", "POP3"), ("imap", "IMAP"), ("rdp", "RDP"), ("samba", "Samba"),
    ]
    for needle, label in rules:
        if needle in lowered:
            return label
    return ""


def extract_emails(text: str) -> List[str]:
    return sorted(set(re.findall(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text)))


def parse_http_headers(raw: str) -> Dict[str, str]:
    headers: Dict[str, str] = {}
    for line in raw.replace("\r\n", "\n").split("\n"):
        if ":" in line:
            key, _, value = line.partition(":")
            headers[key.strip().lower()] = value.strip()
    return headers
