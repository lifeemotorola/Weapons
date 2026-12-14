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

> Use only against systems you own or are explicitly authorized to test.
