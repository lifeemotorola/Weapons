"""Catalog of well-known Kali Linux tools.

Used by the dashboard, the tool launcher and availability badges. Each entry
lists the executable(s) to look for, the Debian/Kali package that provides it
and a short description.
"""

from __future__ import annotations

import shutil
from typing import Dict, List, Sequence, Union

# name, binaries, category, package, description
CATALOG: List[Dict[str, Union[str, Sequence[str]]]] = [
    # -- information gathering -------------------------------------------
    {"name": "Nmap", "binaries": ("nmap",), "category": "Information Gathering",
     "package": "nmap",
     "description": "Network discovery, port scanning and service/OS fingerprinting."},
    {"name": "Masscan", "binaries": ("masscan",), "category": "Information Gathering",
     "package": "masscan",
     "description": "Asynchronous, very fast internet-scale port scanner."},
    {"name": "RustScan", "binaries": ("rustscan",), "category": "Information Gathering",
     "package": "rustscan",
     "description": "Fast port scanner that can hand results to Nmap."},
    {"name": "Whois", "binaries": ("whois",), "category": "Information Gathering",
     "package": "whois",
     "description": "Query domain registration and IP allocation records."},
    {"name": "Dig", "binaries": ("dig",), "category": "Information Gathering",
     "package": "dnsutils",
     "description": "Flexible DNS lookup utility (A, MX, NS, TXT, ...)."},
    {"name": "Host", "binaries": ("host",), "category": "Information Gathering",
     "package": "dnsutils",
     "description": "Simple DNS lookup and reverse-resolution tool."},
    {"name": "DNSRecon", "binaries": ("dnsrecon",), "category": "Information Gathering",
     "package": "dnsrecon",
     "description": "DNS enumeration, zone transfer and brute-force checks."},
    {"name": "theHarvester", "binaries": ("theHarvester",), "category": "Information Gathering",
     "package": "theharvester",
     "description": "OSINT emails, subdomains and hosts from public sources."},
    {"name": "Amass", "binaries": ("amass",), "category": "Information Gathering",
     "package": "amass",
     "description": "In-depth attack-surface and subdomain enumeration."},
    {"name": "Subfinder", "binaries": ("subfinder",), "category": "Information Gathering",
     "package": "subfinder",
     "description": "Passive subdomain discovery from many data sources."},
    {"name": "HTTPX", "binaries": ("httpx", "httpx-toolkit"), "category": "Information Gathering",
     "package": "httpx-toolkit",
     "description": "Fast HTTP probing toolkit (status, titles, tech)."},
    {"name": "Recon-ng", "binaries": ("recon-ng",), "category": "Information Gathering",
     "package": "recon-ng",
     "description": "Modular OSINT reconnaissance framework."},

    # -- web testing -------------------------------------------------------
    {"name": "WhatWeb", "binaries": ("whatweb",), "category": "Web Testing",
     "package": "whatweb",
     "description": "Identify web technologies, CMS and frameworks."},
    {"name": "Nikto", "binaries": ("nikto",), "category": "Web Testing",
     "package": "nikto",
     "description": "Web server vulnerability and misconfiguration scanner."},
    {"name": "Gobuster", "binaries": ("gobuster",), "category": "Web Testing",
     "package": "gobuster",
     "description": "Directory, file, DNS and virtual-host brute forcing."},
    {"name": "FFUF", "binaries": ("ffuf",), "category": "Web Testing",
     "package": "ffuf",
     "description": "Fast web fuzzer for directories, params and vhosts."},
    {"name": "Dirb", "binaries": ("dirb",), "category": "Web Testing",
     "package": "dirb",
     "description": "Classic web content scanner with wordlists."},
    {"name": "WPScan", "binaries": ("wpscan",), "category": "Web Testing",
     "package": "wpscan",
     "description": "WordPress vulnerability and user enumeration scanner."},
    {"name": "SQLMap", "binaries": ("sqlmap",), "category": "Web Testing",
     "package": "sqlmap",
     "description": "Automatic SQL injection detection and exploitation."},
    {"name": "Wfuzz", "binaries": ("wfuzz",), "category": "Web Testing",
     "package": "wfuzz",
     "description": "Web application fuzzing framework."},

    # -- password attacks / cracking --------------------------------------
    {"name": "Hydra", "binaries": ("hydra",), "category": "Password Attacks",
     "package": "hydra",
     "description": "Online login brute-force auditing tool."},
    {"name": "John the Ripper", "binaries": ("john",), "category": "Password Attacks",
     "package": "john",
     "description": "Offline password hash cracker."},
    {"name": "Hashcat", "binaries": ("hashcat",), "category": "Password Attacks",
     "package": "hashcat",
     "description": "GPU-accelerated password hash recovery."},
    {"name": "Medusa", "binaries": ("medusa",), "category": "Password Attacks",
     "package": "medusa",
     "description": "Parallel, modular login brute-force auditor."},

    # -- exploitation & post ------------------------------------------------
    {"name": "Metasploit", "binaries": ("msfconsole",), "category": "Exploitation",
     "package": "metasploit-framework",
     "description": "Exploitation framework (interactive console)."},
    {"name": "Searchsploit", "binaries": ("searchsploit",), "category": "Exploitation",
     "package": "exploitdb",
     "description": "Search the local Exploit-DB archive."},
    {"name": "Netcat", "binaries": ("nc", "ncat", "netcat"), "category": "Exploitation",
     "package": "netcat-traditional",
     "description": "Swiss-army knife for TCP/UDP connections."},
    {"name": "Socat", "binaries": ("socat",), "category": "Exploitation",
     "package": "socat",
     "description": "Multipurpose bidirectional data relay."},
    {"name": "Responder", "binaries": ("responder",), "category": "Exploitation",
     "package": "responder",
     "description": "LLMNR/NBT-NS/mDNS poisoner for credential capture."},
    {"name": "Enum4linux", "binaries": ("enum4linux",), "category": "Exploitation",
     "package": "enum4linux",
     "description": "Windows/Samba host enumeration."},
    {"name": "SMBClient", "binaries": ("smbclient",), "category": "Exploitation",
     "package": "smbclient",
     "description": "Access SMB/CIFS shares from the command line."},

    # -- sniffing & wireless -------------------------------------------------
    {"name": "Wireshark", "binaries": ("wireshark",), "category": "Sniffing & Wireless",
     "package": "wireshark",
     "description": "Graphical network protocol analyser."},
    {"name": "Tcpdump", "binaries": ("tcpdump",), "category": "Sniffing & Wireless",
     "package": "tcpdump",
     "description": "Command-line packet capture and analysis."},
    {"name": "Aircrack-ng", "binaries": ("aircrack-ng",), "category": "Sniffing & Wireless",
     "package": "aircrack-ng",
     "description": "Wi-Fi security auditing suite."},
    {"name": "Bettercap", "binaries": ("bettercap",), "category": "Sniffing & Wireless",
     "package": "bettercap",
     "description": "Swiss-army knife for network attacks and monitoring."},

    # -- utilities -----------------------------------------------------------
    {"name": "Curl", "binaries": ("curl",), "category": "Utilities",
     "package": "curl",
     "description": "Transfer data with URLs (HTTP, FTP, ...)."},
    {"name": "OpenSSL", "binaries": ("openssl",), "category": "Utilities",
     "package": "openssl",
     "description": "TLS toolkit: certificates, ciphers, s_client."},
    {"name": "Traceroute", "binaries": ("traceroute",), "category": "Utilities",
     "package": "traceroute",
     "description": "Trace the network path to a host."},
    {"name": "Git", "binaries": ("git",), "category": "Utilities",
     "package": "git",
     "description": "Version control system."},
]


def which_any(binaries: Sequence[str]) -> str:
    """Return the first executable found on PATH, or an empty string."""
    for name in binaries:
        path = shutil.which(name)
        if path:
            return path
    return ""


def is_installed(entry: Dict) -> bool:
    return bool(which_any(entry["binaries"]))


def installed_count() -> int:
    return sum(1 for entry in CATALOG if is_installed(entry))


def entry_for(name: str) -> Dict:
    for entry in CATALOG:
        if entry["name"].lower() == name.lower():
            return entry
    raise KeyError(name)


def install_command(entry: Dict) -> str:
    return f"sudo apt update && sudo apt install -y {entry['package']}"
