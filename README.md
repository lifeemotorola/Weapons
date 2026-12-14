# Weapons
Those Are my tools

## Kali Forge — real GUI toolkit for Kali Linux

[`kaligui/`](kaligui/) is a native PyQt5 desktop application that wraps Kali Linux
utilities in one dark, modern GUI with live output, command previews and logging.

- **Built-in analyzers (no dependencies):** port scanner, DNS lookup, TLS
  certificate inspector, HTTP security header grader, subdomain enumeration,
  password & hash lab.
- **Kali tool pages:** Nmap, Whois, theHarvester, Gobuster, Nikto, SQLMap,
  Hydra, Hashcat, WPScan.
- **Tool Launcher:** searchable catalog of ~40 tools with install hints.
- **Kali Academy:** mentor-style guides for every tool — what it does, when to
  use it, step-by-step recipes with explanations, tips, pitfalls and guided
  missions with progress checklists.
- **v2 interface:** 39 vector icons, animated radar dashboard with donut/gauge
  charts, icon action tiles, `Ctrl+K` command palette, toasts and page transitions.

### Quick start (Kali Linux)

```bash
sudo apt update && sudo apt install -y python3-pyqt5
./kali-forge
```

See [`README-KALI-FORGE.md`](README-KALI-FORGE.md) for full documentation,
screenshots in [`docs/screenshots/`](docs/screenshots/), and tests in
[`tests/test_kaligui.py`](tests/test_kaligui.py).


## Kali Forge Prime — advanced security operations platform

[`prime/`](prime/) is the next step beyond single-shot tools: an **engagement-centric**
PyQt5 platform where every action is scope-gated.

- **Engagement workspace** — authorized scope (hosts, wildcards, URLs, CIDR, exclusions)
  and a mandatory authorization confirmation; every scan is checked against it.
- **Auto-Recon Pipeline** — one run chains DNS → subdomain discovery → deep port scan →
  TLS inspection → HTTP header analysis → exposed-path probing → automatic findings.
- **Deep Scanner** — high-concurrency asyncio port scan with banner fingerprinting.
- **Asset Inventory & Attack Surface Map** — hosts, ports, services, URLs, TLS and findings.
- **Findings Triage** — severity/status board with automatic remediation recommendations.
- **Connection Monitor**, **Crypto Lab** (JWT, hashes, encodings, XOR, entropy) and
  **Report Studio** (client-ready HTML / Markdown / JSON reports).
- **Prime visuals** — new vector glyphs, hexagon brand mark, animated score ring,
  severity bars, sparklines and toasts.

### Quick start (Prime)

```bash
./kali-forge-prime            # or: python3 -m prime
./kali-forge-prime --page pipeline
```

See [`README-PRIME.md`](README-PRIME.md) for the workflow, scope model and code layout,
screenshots in [`docs/screenshots/prime/`](docs/screenshots/prime/) and tests in
[`tests/test_prime.py`](tests/test_prime.py).

> Use only against systems you own or are explicitly authorized to test.
