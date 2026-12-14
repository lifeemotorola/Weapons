# Kali Forge Prime

**Prime** is the advanced, engagement-centric sibling of [Kali Forge](README-KALI-FORGE.md).
Where Kali Forge wraps individual tools, Prime runs a whole **assessment**:

> Define an authorized scope → run an orchestrated recon pipeline → collect assets →
> triage findings with automatic recommendations → export a client-ready report.

Every active action is gated by the engagement's scope: Prime refuses to send traffic
anywhere that is not explicitly in scope *and* authorized.

![Prime dashboard](docs/screenshots/prime/dashboard.png)

## What makes it more advanced than Kali Forge

| Area | Prime |
|---|---|
| **Engagement workspaces** | Name, client, include/exclude scope rules (hosts, URLs, `*.wildcards`, CIDR), authorization checkbox, scope checker, persisted to `~/.kali-forge-prime/state.json` |
| **Scope guard** | `State.is_in_scope()` / `scope_problem()` checked before every scan and re-checked at every pipeline stage |
| **Auto-Recon Pipeline** | One click chains DNS → subdomain discovery → deep port scan → TLS inspection → HTTP header analysis → exposed-path probing → automatic findings |
| **Deep Scanner** | High-concurrency asyncio TCP connect scan with banner grabbing, service fingerprinting and live progress |
| **Asset Inventory** | Hosts with IP, ports, banners, URLs, TLS certificate details and linked findings |
| **Findings Triage** | Severity + status board, severity breakdown donut, filters, inline evidence/recommendation editing, automatic remediation advice per finding type, manual findings |
| **Attack Surface Map** | Custom-painted hub-and-spoke graph of assets sized by risk |
| **Connection Monitor** | Live `/proc/net` (or psutil) snapshot of sockets, listeners, states, suspicious ports |
| **Crypto Lab** | JWT decoder (with observations), hash toolkit, hash identifier, encoding detector, single-byte XOR cracker, entropy meter |
| **Report Studio** | Client-ready **HTML** (print-friendly), **Markdown** and **JSON** reports with executive summary, severity breakdown, findings, evidence, recommendations and asset inventory |
| **Visuals** | 9 new vector glyphs, hexagon-prism brand mark, animated radar/score ring, severity bars, sparklines, toasts, `Ctrl+K` command palette, `Ctrl+1..9` page jump |

## Screenshots

| | |
|---|---|
| ![Engagements](docs/screenshots/prime/engagements.png) **Engagements & scope** | ![Pipeline](docs/screenshots/prime/pipeline.png) **Auto-Recon Pipeline** |
| ![Scanner](docs/screenshots/prime/scanner.png) **Deep Scanner** | ![Assets](docs/screenshots/prime/assets.png) **Asset Inventory** |
| ![Findings](docs/screenshots/prime/findings.png) **Findings Triage** | ![Monitor](docs/screenshots/prime/monitor.png) **Connection Monitor** |
| ![Crypto](docs/screenshots/prime/crypto.png) **Crypto Lab** | ![Reports](docs/screenshots/prime/reports.png) **Report Studio** |

## Quick start (Kali Linux)

```bash
sudo apt update && sudo apt install -y python3-pyqt5
./kali-forge-prime
```

or:

```bash
python3 -m prime
./kali-forge-prime --page pipeline
```

## Typical workflow

1. **Engagements** — enter the engagement name/client, add in-scope targets (one per
   line: `example.com`, `*.example.com`, `10.0.0.0/24`, …), add exclusions, tick
   *"I have written authorization…"*, save. Use the **Scope Checker** to confirm
   whether a host would be allowed.
2. **Auto-Recon Pipeline** — pick a port set (blank = built-in top 41 ports) and run.
   Watch the console stream, stage tracker advance, and run summary populate.
3. **Asset Inventory** — click any host to inspect ports, banners, URLs, TLS data and
   its findings.
4. **Findings Triage** — sort by severity, adjust status (open / triaged / fixed /
   accepted), edit evidence and recommendations, or add manual findings.
5. **Report Studio** — choose HTML, Markdown or JSON, preview, copy or save to
   `~/.kali-forge-prime/reports/`.
6. **Crypto Lab / Connection Monitor** — supporting analysis tools, offline and
   read-only.

## Scope & safety model

- No scope + no authorization ⇒ **every active scan is blocked** (buttons disabled,
  warnings shown, `scope_problem()` explains why).
- Exclusions always win over includes.
- The pipeline re-checks every host (including subdomains discovered mid-run and SANs
  from certificates) before touching it, and reports how many items were skipped as
  out-of-scope.
- Crypto Lab and Report Studio are entirely offline / read-only.
- Reports are for authorized testing only — verify findings before remediation.

## Code layout

```
prime/
  __init__.py          version + docstring
  __main__.py          python3 -m prime
  app.py               MainWindow: top bar, sidebar, page stack, command palette
  theme.py             Prime palette, fonts, runtime QSS assets, stylesheet
  icons.py             9 new vector glyphs + hexagon-prism logo (shares kaligui.icon engine)
  state.py             Scope matching, Asset, Finding, State (persistence)
  report.py            HTML / Markdown / JSON report generators
  core/
    engine.py          AsyncEngine, deep_scan, TLS/HTTP probes, run_pipeline, monitor_snapshot
    crypto_lab.py      JWT decode, hashing, hash ID, encoding detection, XOR, entropy
  ui/
    widgets.py         Bus (thread hop), StatChip, InfoBanner, Toast, PrimeTopBar, NavSidebar, Page
    charts.py          ScoreRing, SeverityBars, Sparkline, AssetGraph, DonutStat
  pages/
    dashboard.py        operations dashboard
    engagements.py      workspace + scope editor + scope checker
    pipeline.py         Auto-Recon Pipeline runner
    scanner.py          Deep Scanner
    assets.py           Asset Inventory
    findings.py         Findings Triage
    monitor.py          Connection Monitor
    crypto.py           Crypto Lab
    reports.py          Report Studio
tests/test_prime.py    26 tests (pure-Python + headless Qt smoke)
```

## Tests

```bash
python3 tests/test_prime.py
python3 tests/test_kaligui.py
```

Prime tests isolate `HOME` to a temp directory and force the Qt offscreen platform
when no display is present.

## Standalone dependencies

Prime reuses the shared pure-Python analyzers and icon engine from `kaligui/`
(`kaligui.core.netutil`, `kaligui.icons`, `kaligui.ui.widgets`), so keep both
packages in the same checkout.

## Files written at runtime

| Path | Purpose |
|---|---|
| `~/.kali-forge-prime/state.json` | Engagement workspace (atomic write) |
| `~/.kali-forge-prime/reports/` | Saved reports |
| `~/.cache/kali-forge-prime/v1-*.png` | Runtime-drawn QSS assets |

---

Use only against systems you own or are explicitly authorized to test.
