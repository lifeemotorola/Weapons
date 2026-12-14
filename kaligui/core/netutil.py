"""Built-in, dependency-free network analyzers.

These power the "Built-in" pages and require nothing beyond the Python standard
library, so the toolkit remains useful even on a minimal Kali install before
external tools are installed. External binaries (nmap, whois, dig...) remain
available on their own pages and via the Tool Launcher.
"""

from __future__ import annotations

import concurrent.futures as futures
import ipaddress
import re
import socket
import ssl
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple

C = "\x1b[36m"
G = "\x1b[32m"
Y = "\x1b[33m"
R = "\x1b[31m"
B = "\x1b[34m"
M = "\x1b[35m"
W = "\x1b[1;37m"
DIM = "\x1b[2m"
RST = "\x1b[0m"

#: Well-known ports scanned by the built-in port scanner (name, port).
COMMON_PORTS: List[Tuple[str, int]] = [
    ("ftp", 21), ("ssh", 22), ("telnet", 23), ("smtp", 25), ("domain", 53),
    ("http", 80), ("pop3", 110), ("rpcbind", 111), ("imap", 143),
    ("snmp", 161), ("ldap", 389), ("https", 443), ("smb", 445),
    ("mssql", 1433), ("mysql", 3306), ("rdp", 3389), ("postgres", 5432),
    ("vnc", 5900), ("http-alt", 8080), ("https-alt", 8443), ("redis", 6379),
    ("mongodb", 27017), ("elasticsearch", 9200), ("docker", 2375),
]

#: Service guess by port for banner lines.
PORT_LABELS = {port: name for name, port in COMMON_PORTS}


def banner(ctx, title: str) -> None:
    """Print a consistent section banner."""
    ctx.emit("")
    ctx.emit(f"{C}┌─[ {W}{title} {C}]{'─' * max(4, 58 - len(title))}{RST}")
    ctx.emit("")


def kv(ctx, key: str, value: str) -> None:
    ctx.emit(f"  {M}{key:<16}{RST} {value}")


# ---------------------------------------------------------------------------
# Port scanner
# ---------------------------------------------------------------------------

def scan_ports(
    ctx,
    target: str,
    ports: Sequence[int],
    timeout: float = 0.6,
    max_workers: int = 200,
    grab_banners: bool = True,
) -> None:
    """Concurrent TCP connect scan with optional banner grabbing."""
    banner(ctx, f"TCP CONNECT SCAN · {target}")

    cleaned = target.strip()
    if not cleaned:
        ctx.emit(f"{R}[!] No target supplied.{RST}")
        return

    # Resolve hostnames to an address, keep the original label.
    try:
        ip = socket.gethostbyname(cleaned)
    except socket.gaierror as exc:
        ctx.emit(f"{R}[!] Could not resolve '{cleaned}': {exc}{RST}")
        return
    try:
        reverse = socket.gethostbyaddr(ip)[0]
    except (socket.herror, socket.gaierror, OSError):
        reverse = ""

    ctx.emit(f"  {DIM}Started {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}{RST}")
    ctx.emit(f"  {DIM}Host     {W}{cleaned} {DIM}({ip}){RST}")
    if reverse and reverse != cleaned:
        ctx.emit(f"  {DIM}PTR      {W}{reverse}{RST}")

    port_list = sorted({int(p) for p in ports if 0 < int(p) < 65536})
    if not port_list:
        ctx.emit(f"{R}[!] No valid ports selected.{RST}")
        return
    ctx.emit(f"  {DIM}Ports    {W}{len(port_list)}{RST}   {DIM}Timeout {timeout:.2f}s{RST}")
    ctx.emit("")

    def probe(port: int) -> Tuple[int, str, Optional[str]]:
        """Return (port, state, banner_or_None)."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            result = sock.connect_ex((ip, port))
            if result != 0:
                return port, "closed", None
            # Connected → try to read a service banner (non-fatal).
            service = None
            if grab_banners:
                try:
                    sock.settimeout(0.4)
                    data = sock.recv(256)
                    if data:
                        service = data.decode("latin-1", errors="replace").strip().replace("\r", " ").replace("\n", " ")
                        service = re.sub(r"\s{2,}", " ", service)[:90]
                except (socket.timeout, OSError):
                    service = None
            return port, "open", service
        except (socket.timeout, ConnectionRefusedError, OSError):
            return port, "filtered", None
        finally:
            try:
                sock.close()
            except OSError:
                pass

    open_ports: List[Tuple[int, Optional[str]]] = []
    closed = filtered = 0
    done = 0

    try:
        with futures.ThreadPoolExecutor(max_workers=min(max_workers, len(port_list))) as pool:
            pending = {pool.submit(probe, p) for p in port_list}
            for fut in futures.as_completed(pending):
                done += 1
                ctx.check_cancel()
                port, state, service = fut.result()
                if state == "open":
                    open_ports.append((port, service))
                    label = PORT_LABELS.get(port, "unknown")
                    line = f"  {G}● OPEN{RST}   {W}{port:<6}{RST} {C}{label:<14}{RST}"
                    if service:
                        line += f" {DIM}│{RST} {service}"
                    ctx.emit(line)
                elif state == "filtered":
                    filtered += 1
                else:
                    closed += 1
                if done % 25 == 0:
                    ctx.emit(f"  {DIM}… {done}/{len(port_list)} probed ({len(open_ports)} open){RST}")
    except InterruptedError:
        ctx.emit(f"\n{Y}[!] Scan cancelled by user.{RST}")
        return

    ctx.emit("")
    ctx.emit(f"{C}── Summary {'─' * 50}{RST}")
    ctx.emit(f"  {G}open {len(open_ports)}{RST}   {R}closed {closed}{RST}   {Y}filtered {filtered}{RST}   {DIM}of {len(port_list)} ports{RST}")
    if open_ports:
        listed = ", ".join(str(p) for p, _ in sorted(open_ports))
        ctx.emit(f"  {DIM}open ports: {W}{listed}{RST}")
    else:
        ctx.emit(f"  {Y}No open ports found. The host may be down or firewalled.{RST}")


# ---------------------------------------------------------------------------
# DNS resolver
# ---------------------------------------------------------------------------

RECORD_TYPES = ("A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA")


def _dns_query_udp(name: str, qtype: str, server: str, timeout: float = 3.0) -> Tuple[int, bytes]:
    """Minimal DNS query over UDP; returns (rcode, raw_response)."""
    import random
    import struct

    type_map = {"A": 1, "NS": 2, "CNAME": 5, "SOA": 6, "TXT": 16, "AAAA": 28, "MX": 15}
    qtype_num = type_map[qtype]
    tid = random.randint(0, 0xFFFF)
    # Header: id, flags (RD=1), qdcount=1
    header = struct.pack("!HHHHHH", tid, 0x0100, 1, 0, 0, 0)
    qname = b"".join(
        bytes([len(label)]) + label.encode("idna") if label else b"\x00"
        for label in name.rstrip(".").split(".")
    ) + b"\x00"
    question = qname + struct.pack("!HH", qtype_num, 1)
    packet = header + question

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(timeout)
    try:
        sock.sendto(packet, (server, 53))
        data, _ = sock.recvfrom(4096)
    finally:
        sock.close()

    resp_tid, flags = struct.unpack("!HH", data[:4])
    if resp_tid != tid:
        raise OSError("Mismatched DNS transaction id")
    rcode = flags & 0x000F
    return rcode, data


def _parse_dns_name(data: bytes, offset: int) -> Tuple[str, int]:
    """Parse a (possibly compressed) DNS name; returns (name, next_offset)."""
    labels: List[str] = []
    jumped = False
    end_offset = offset
    safety = 0
    while True:
        safety += 1
        if safety > 128:
            break
        length = data[offset]
        if length == 0:
            offset += 1
            break
        if length & 0xC0 == 0xC0:  # pointer
            pointer = ((length & 0x3F) << 8) | data[offset + 1]
            if not jumped:
                end_offset = offset + 2
                jumped = True
            offset = pointer
            continue
        offset += 1
        labels.append(data[offset:offset + length].decode("ascii", errors="replace"))
        offset += length
    return ".".join(labels), (end_offset if jumped else offset)


def _decode_rdata(data: bytes, rtype: int, rdlength: int, rdata_offset: int, full: bytes) -> str:
    if rtype == 1 and rdlength == 4:  # A
        return ".".join(str(b) for b in full[rdata_offset:rdata_offset + 4])
    if rtype == 28 and rdlength == 16:  # AAAA
        raw = full[rdata_offset:rdata_offset + 16]
        return str(ipaddress.IPv6Address(raw))
    if rtype in (2, 5):  # NS, CNAME
        return _parse_dns_name(full, rdata_offset)[0]
    if rtype == 15:  # MX
        pref = int.from_bytes(full[rdata_offset:rdata_offset + 2], "big")
        exchange = _parse_dns_name(full, rdata_offset + 2)[0]
        return f"{pref} {exchange}"
    if rtype == 16:  # TXT
        parts = []
        pos = rdata_offset
        end = rdata_offset + rdlength
        while pos < end:
            ln = full[pos]
            pos += 1
            parts.append(full[pos:pos + ln].decode("utf-8", errors="replace"))
            pos += ln
        return "".join(parts)
    if rtype == 6:  # SOA
        mname, pos = _parse_dns_name(full, rdata_offset)
        rname, pos = _parse_dns_name(full, pos)
        serial = int.from_bytes(full[pos:pos + 4], "big")
        return f"{mname} {rname} serial={serial}"
    return full[rdata_offset:rdata_offset + rdlength].hex()


def parse_dns_response(data: bytes) -> Dict[str, List[str]]:
    """Parse a raw DNS response into ``{record_type: [values]}``."""
    import struct

    type_names = {1: "A", 2: "NS", 5: "CNAME", 6: "SOA", 15: "MX", 16: "TXT", 28: "AAAA"}
    _, flags, qdcount, ancount, _, _ = struct.unpack("!HHHHHH", data[:12])
    offset = 12
    for _ in range(qdcount):
        _, offset = _parse_dns_name(data, offset)
        offset += 4
    records: Dict[str, List[str]] = {}
    for _ in range(ancount):
        _, offset = _parse_dns_name(data, offset)
        if offset + 10 > len(data):
            break
        rtype, _rclass, _ttl, rdlength = struct.unpack("!HHIH", data[offset:offset + 10])
        rdata_offset = offset + 10
        name = type_names.get(rtype, str(rtype))
        value = _decode_rdata(data, rtype, rdlength, rdata_offset, data)
        records.setdefault(name, []).append(value)
        offset = rdata_offset + rdlength
    return records


def resolve_dns(ctx, domain: str, record_types: Sequence[str], server: str = "") -> None:
    """Resolve several record types for *domain* using the given or system server."""
    banner(ctx, f"DNS LOOKUP · {domain}")
    domain = domain.strip().rstrip(".")
    if not domain:
        ctx.emit(f"{R}[!] No domain supplied.{RST}")
        return

    if not server:
        server = _system_resolver()
    ctx.emit(f"  {DIM}Domain   {W}{domain}{RST}")
    ctx.emit(f"  {DIM}Server   {W}{server or 'system default'}{RST}")
    ctx.emit("")

    if not server:
        # Fall back to the system resolver via getaddrinfo for A/AAAA only.
        try:
            infos = socket.getaddrinfo(domain, None, proto=socket.IPPROTO_TCP)
            seen = set()
            for family, *_rest, sockaddr in infos:
                addr = sockaddr[0]
                if addr in seen:
                    continue
                seen.add(addr)
                kind = "AAAA" if family == socket.AF_INET6 else "A"
                ctx.emit(f"  {G}{kind:<6}{RST} {addr}")
        except socket.gaierror as exc:
            ctx.emit(f"{R}[!] Resolution failed: {exc}{RST}")
        return

    for rtype in record_types:
        try:
            ctx.check_cancel()
            rcode, data = _dns_query_udp(domain, rtype, server)
        except (socket.timeout, OSError) as exc:
            ctx.emit(f"  {R}{rtype:<6}{RST} {DIM}error: {exc}{RST}")
            continue
        if rcode == 3:  # NXDOMAIN
            ctx.emit(f"  {Y}{rtype:<6}{RST} {DIM}NXDOMAIN{RST}")
            continue
        if rcode != 0:
            ctx.emit(f"  {R}{rtype:<6}{RST} {DIM}query failed (rcode {rcode}){RST}")
            continue
        records = parse_dns_response(data)
        answers = records.get(rtype) or []
        if not answers:
            ctx.emit(f"  {DIM}{rtype:<6} — no records{RST}")
        else:
            for idx, value in enumerate(answers):
                label = f"{rtype:<6}" if idx == 0 else " " * 6
                ctx.emit(f"  {G}{label}{RST} {value}")


def _system_resolver() -> str:
    """Best-effort read of the first nameserver from /etc/resolv.conf."""
    try:
        with open("/etc/resolv.conf", "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if line.strip().startswith("nameserver"):
                    parts = line.split()
                    if len(parts) >= 2 and re.match(r"^[0-9a-fA-F:.]+$", parts[1]):
                        return parts[1]
    except OSError:
        pass
    return ""


# ---------------------------------------------------------------------------
# TLS certificate inspector
# ---------------------------------------------------------------------------

def inspect_tls(ctx, host: str, port: int = 443, timeout: float = 6.0) -> None:
    """Retrieve and describe a host's TLS certificate chain."""
    banner(ctx, f"TLS CERTIFICATE · {host}:{port}")
    host = host.strip()
    if not host:
        ctx.emit(f"{R}[!] No host supplied.{RST}")
        return

    def get_cert(server_hostname: str):
        context = ssl.create_default_context()
        raw_sock = socket.create_connection((host, int(port)), timeout=timeout)
        try:
            tls_sock = context.wrap_socket(raw_sock, server_hostname=server_hostname)
        except Exception:
            raw_sock.close()
            raise
        try:
            der = tls_sock.getpeercert(binary_form=True)
            cert = tls_sock.getpeercert()
            cipher = tls_sock.cipher()
            version = tls_sock.version()
            return der, cert, cipher, version
        finally:
            tls_sock.close()

    try:
        ctx.check_cancel()
        der, cert, cipher, version = get_cert(host)
    except ssl.SSLCertVerificationError as exc:
        ctx.emit(f"{R}[!] Certificate verification failed: {exc}{RST}")
        ctx.emit(f"  {DIM}This can indicate an expired, self-signed or mismatched certificate.{RST}")
        return
    except (socket.gaierror, socket.timeout, OSError, ssl.SSLError) as exc:
        ctx.emit(f"{R}[!] Could not connect to {host}:{port} — {exc}{RST}")
        return

    import hashlib

    ctx.emit(f"  {DIM}Protocol {W}{version}{RST}   {DIM}Cipher {W}{cipher[0] if cipher else 'n/a'}{RST}")
    ctx.emit("")

    subject = cert.get("subject", ())
    issuer = cert.get("issuer", ())
    for label, fields in (("Subject", subject), ("Issuer", issuer)):
        for rdn in fields:
            for key, value in rdn:
                kv(ctx, f"{label} {key}", value)
        ctx.emit("")

    not_before = cert.get("notBefore")
    not_after = cert.get("notAfter")

    def parse_time(value: Optional[str]) -> Optional[datetime]:
        if not value:
            return None
        try:
            return datetime.strptime(value, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
        except ValueError:
            return None

    nb, na = parse_time(not_before), parse_time(not_after)
    now = datetime.now(timezone.utc)
    if nb and na:
        days_left = (na - now).days
        status = f"{G}valid{RST}" if now <= na and now >= nb else f"{R}expired / not yet valid{RST}"
        ctx.emit(f"  {M}{'Valid from':<16}{RST} {nb.strftime('%Y-%m-%d %H:%M UTC')}")
        ctx.emit(f"  {M}{'Valid until':<16}{RST} {na.strftime('%Y-%m-%d %H:%M UTC')}  {DIM}({days_left} days remaining){RST}")
        ctx.emit(f"  {M}{'Status':<16}{RST} {status}")
        ctx.emit("")

    sans = cert.get("subjectAltName", ())
    if sans:
        ctx.emit(f"  {M}{'Subject Alt Names'}{RST}")
        for kind, name in sans:
            ctx.emit(f"    {C}{kind}{RST}  {name}")
        ctx.emit("")

    fingerprint = hashlib.sha256(der).hexdigest().upper()
    padded = ":".join(fingerprint[i:i + 2] for i in range(0, len(fingerprint), 2))
    ctx.emit(f"  {M}{'SHA-256':<16}{RST} {padded}")
    ctx.emit(f"  {M}{'Serial':<16}{RST} {cert.get('serialNumber', 'n/a')}")


# ---------------------------------------------------------------------------
# HTTP security header audit
# ---------------------------------------------------------------------------

SECURITY_HEADERS = [
    ("Strict-Transport-Security", "Enforces HTTPS (HSTS)", True),
    ("Content-Security-Policy", "Mitigates XSS / injection", True),
    ("X-Content-Type-Options", "Stops MIME sniffing", False),
    ("X-Frame-Options", "Clickjacking protection", False),
    ("Referrer-Policy", "Limits referrer leakage", False),
    ("Permissions-Policy", "Restricts browser features", False),
    ("Cross-Origin-Opener-Policy", "Process isolation", False),
    ("X-XSS-Protection", "Legacy XSS filter", False),
]


def audit_headers(ctx, url: str, timeout: float = 8.0) -> None:
    """Fetch a URL and grade its HTTP security headers."""
    banner(ctx, f"HTTP SECURITY HEADERS · {url}")
    url = url.strip()
    if not url:
        ctx.emit(f"{R}[!] No URL supplied.{RST}")
        return
    if "://" not in url:
        url = "https://" + url

    request = urllib.request.Request(
        url,
        method="GET",
        headers={
            "User-Agent": "Mozilla/5.0 (KaliForge Security Audit)",
            "Accept": "*/*",
        },
    )
    context = ssl.create_default_context()
    try:
        ctx.check_cancel()
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            status = response.status
            headers = {k.lower(): v for k, v in response.headers.items()}
            reason = response.reason
    except urllib.error.HTTPError as exc:
        status = exc.code
        headers = {k.lower(): v for k, v in exc.headers.items()}
        reason = exc.reason
    except ssl.SSLError as exc:
        ctx.emit(f"{R}[!] TLS error: {exc}{RST}")
        ctx.emit(f"  {DIM}Try the http:// scheme if the site does not support HTTPS.{RST}")
        return
    except (urllib.error.URLError, socket.timeout, OSError) as exc:
        ctx.emit(f"{R}[!] Request failed: {exc}{RST}")
        return

    ctx.emit(f"  {DIM}Status   {W}{status} {reason}{RST}")
    ctx.emit(f"  {DIM}Server   {W}{headers.get('server', 'not disclosed')}{RST}")
    ctx.emit("")

    present = 0
    for header, purpose, high in SECURITY_HEADERS:
        value = headers.get(header.lower())
        if value:
            present += 1
            shown = value if len(value) <= 80 else value[:77] + "…"
            ctx.emit(f"  {G}✓ {header:<30}{RST} {shown}")
        else:
            mark = f"{R}✗" if high else f"{Y}✗"
            ctx.emit(f"  {mark} {header:<30}{RST} {DIM}missing — {purpose}{RST}")

    ctx.emit("")
    total = len(SECURITY_HEADERS)
    score = int(round(100 * present / total))
    if score >= 80:
        grade, colour = "A", G
    elif score >= 60:
        grade, colour = "B", G
    elif score >= 40:
        grade, colour = "C", Y
    elif score >= 20:
        grade, colour = "D", Y
    else:
        grade, colour = "F", R
    ctx.emit(f"  {C}── Score {'─' * 46}{RST}")
    ctx.emit(f"  {colour}Grade {grade}{RST}   {present}/{total} recommended headers present  {DIM}({score}%){RST}")

    leaked = [h for h in ("x-powered-by", "server") if h in headers]
    if leaked and any(k in headers for k in ("x-powered-by",)):
        ctx.emit(f"  {Y}Note:{RST} the response discloses stack details via {', '.join(leaked)}.")


# ---------------------------------------------------------------------------
# Subdomain enumeration
# ---------------------------------------------------------------------------

SUBDOMAIN_WORDLIST = [
    "www", "mail", "webmail", "smtp", "pop", "imap", "ns1", "ns2", "dns", "vpn",
    "ftp", "ssh", "dev", "staging", "test", "api", "app", "portal", "admin",
    "cpanel", "whm", "autodiscover", "cdn", "static", "assets", "img", "blog",
    "shop", "store", "m", "mobile", "beta", "demo", "docs", "git", "gitlab",
    "jenkins", "ci", "status", "monitor", "grafana", "prometheus", "kibana",
    "elastic", "db", "mysql", "postgres", "redis", "intranet", "internal",
    "remote", "vdi", "citrix", "owa", "exchange", "gitlab", "jira", "confluence",
    "meet", "chat", "cloud", "s3", "backup", "old", "new", "staging2", "qa",
    "uat", "prod", "prod2", "web", "web1", "web2", "mx", "mx1", "mx2", "relay",
    "proxy", "socks", "gateway", "gw", "firewall", "fw", "router", "switch",
    "ldap", "ad", "dc", "dc1", "adfs", "sso", "auth", "login", "id", "identity",
]


def enumerate_subdomains(ctx, domain: str, wordlist: Optional[Sequence[str]] = None,
                        max_workers: int = 40, show_all: bool = False) -> None:
    """Resolve common subdomain labels via DNS; prints hits as they land."""
    banner(ctx, f"SUBDOMAIN ENUMERATION · {domain}")
    domain = domain.strip().lower().rstrip(".")
    if not domain:
        ctx.emit(f"{R}[!] No domain supplied.{RST}")
        return
    words = list(wordlist) if wordlist else list(SUBDOMAIN_WORDLIST)
    words = sorted({w.strip().lower() for w in words if w.strip()})

    ctx.emit(f"  {DIM}Base     {W}{domain}{RST}")
    ctx.emit(f"  {DIM}Words    {W}{len(words)}{RST}   {DIM}Threads {max_workers}{RST}")
    ctx.emit("")

    found: List[Tuple[str, str]] = []
    tested = 0

    def probe(label: str) -> Tuple[str, Optional[str]]:
        host = f"{label}.{domain}"
        try:
            ip = socket.gethostbyname(host)
            return host, ip
        except (socket.gaierror, socket.herror, UnicodeError, OSError):
            return host, None

    try:
        with futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            pending = {pool.submit(probe, w) for w in words}
            for fut in futures.as_completed(pending):
                ctx.check_cancel()
                tested += 1
                host, ip = fut.result()
                if ip:
                    found.append((host, ip))
                    ctx.emit(f"  {G}●{RST} {W}{host:<44}{RST} {C}{ip}{RST}")
                elif show_all:
                    ctx.emit(f"  {DIM}○ {host}{RST}")
    except InterruptedError:
        ctx.emit(f"\n{Y}[!] Enumeration cancelled.{RST}")
        return

    ctx.emit("")
    ctx.emit(f"  {C}── Summary {'─' * 46}{RST}")
    ctx.emit(f"  {G}{len(found)}{RST} subdomain(s) resolved out of {tested} tested.")
    if found:
        ctx.emit(f"  {DIM}{RST}")


# ---------------------------------------------------------------------------
# Password & hash tooling (local only)
# ---------------------------------------------------------------------------

def hash_text(ctx, algorithm: str, text: str, encode: str = "utf-8") -> None:
    """Compute a cryptographic hash of *text*."""
    import hashlib

    banner(ctx, f"HASH · {algorithm}")
    if not text:
        ctx.emit(f"{R}[!] Nothing to hash.{RST}")
        return
    algo = algorithm.lower().replace("-", "").replace("_", "")
    aliases = {"sha1": "sha1", "sha256": "sha256", "sha512": "sha512",
               "md5": "md5", "sha3": "sha3_256", "sha3256": "sha3_256",
               "sha3512": "sha3_512", "blake2": "blake2b", "blake2b": "blake2b"}
    name = aliases.get(algo, "sha256")
    digest = hashlib.new(name, text.encode(encode, errors="replace")).hexdigest()
    ctx.emit(f"  {DIM}Algorithm {W}{name}{RST}")
    ctx.emit(f"  {M}{'Digest':<12}{RST} {G}{digest}{RST}")


def password_strength(ctx, password: str) -> None:
    """Local password-strength analysis (entropy + pattern checks)."""
    import math
    import string

    banner(ctx, "PASSWORD STRENGTH ANALYSIS")
    if not password:
        ctx.emit(f"{R}[!] No password supplied.{RST}")
        return

    length = len(password)
    pool = 0
    has_lower = any(c in string.ascii_lowercase for c in password)
    has_upper = any(c in string.ascii_uppercase for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_symbol = any(c in string.punctuation or c == " " for c in password)
    has_non_ascii = any(ord(c) > 127 for c in password)

    if has_lower:
        pool += 26
    if has_upper:
        pool += 26
    if has_digit:
        pool += 10
    if has_symbol:
        pool += 33
    if has_non_ascii:
        pool += 100
    entropy = length * math.log2(max(pool, 1))

    common = {
        "password", "123456", "qwerty", "admin", "letmein", "welcome",
        "monkey", "dragon", "abc123", "iloveyou", "111111", "12345678",
        "123456789", "sunshine", "princess", "football", "kali", "root",
        "toor", "changeme", "passw0rd", "p@ssw0rd",
    }
    lowered = password.lower()
    is_common = lowered in common
    has_sequence = any(seq in lowered for seq in ("1234", "abcd", "qwerty", "asdf", "zxcv"))
    repeated = len(set(password)) <= max(1, length // 3)

    checks = [
        ("Length ≥ 12", length >= 12),
        ("Lowercase letters", has_lower),
        ("Uppercase letters", has_upper),
        ("Digits", has_digit),
        ("Symbols", has_symbol),
        ("Not a common password", not is_common),
        ("No obvious sequences", not has_sequence),
        ("Not mostly repeated characters", not repeated),
    ]
    for label, ok in checks:
        mark = f"{G}✓" if ok else f"{R}✗"
        ctx.emit(f"  {mark} {label}")

    ctx.emit("")
    ctx.emit(f"  {M}{'Length':<12}{RST} {length}")
    ctx.emit(f"  {M}{'Charset':<12}{RST} {pool} possible characters")
    ctx.emit(f"  {M}{'Entropy':<12}{RST} {entropy:.1f} bits")

    if is_common:
        verdict, colour = "CRITICAL — appears in common password lists", R
    elif entropy < 30:
        verdict, colour = "WEAK — trivially crackable", R
    elif entropy < 50:
        verdict, colour = "FAIR — vulnerable to offline cracking", Y
    elif entropy < 75:
        verdict, colour = "STRONG", G
    else:
        verdict, colour = "EXCELLENT", G
    ctx.emit(f"  {M}{'Verdict':<12}{RST} {colour}{verdict}{RST}")
    ctx.emit("")
    ctx.emit(f"  {DIM}Note: entropy assumes random characters; human-chosen patterns reduce real strength.{RST}")
