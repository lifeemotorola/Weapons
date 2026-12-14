# Kali Forge — a real GUI toolkit for Kali Linux

Kali Forge is a native desktop application (PyQt5) that brings common Kali Linux
security utilities into one dark, modern graphical interface. Version 2.0 adds a
full vector icon system, an animated dashboard (live radar sweep, coverage donut,
readiness gauge), a `Ctrl+K` command palette, icon action tiles and page transitions. It combines:

- **Six built-in analyzers** that need nothing but the Python standard library —
  they work immediately, even on a fresh Kali install before any tools are added.
- **Nine dedicated tool pages** for the classics: Nmap, Whois, theHarvester,
  Gobuster, Nikto, SQLMap, Hydra, Hashcat and WPScan — each with forms, a live
  command preview you can copy, real-time coloured output, and logging.
- **A Tool Launcher** with a searchable catalog of ~40 Kali tools: see what is
  installed, copy the exact `apt install` command for anything missing, and run
  any binary with arguments.
- **Kali Academy** — a built-in learning centre that explains every tool like a
  mentor: what it does, when to use it, how it works, step-by-step recipes with
  explanations, pro tips, pitfalls, legal notes, safe practice targets and
  guided missions with tickable checklists.

> ⚠️ **Authorized testing only.** Use Kali Forge exclusively against systems you
> own or have explicit written permission to assess. Unauthorized scanning or
> exploitation is illegal in most jurisdictions.

---

## Features

| Area | What you get |
|------|--------------|
| **Built-in analyzers** | Port scanner (TCP connect + banner grabbing), DNS lookup (A/AAAA/MX/NS/TXT/CNAME/SOA over UDP), TLS certificate inspector, HTTP security header grader, subdomain enumeration, password & hash lab |
| **Kali tool pages** | Nmap, Whois, theHarvester, Gobuster, Nikto, SQLMap, Hydra, Hashcat, WPScan |
| **Command preview** | Every external page shows the exact argv it will run, with a one-click **Copy** button |
| **Live output** | Full ANSI colour rendering in the console, streamed as the process runs |
| **Run control** | Start / Stop (terminates gracefully, then kills), exit code and duration reported |
| **Logging** | Each run is saved to `~/.kali-forge/logs/<timestamp>-<page>.log`; also export manually |
| **Dependency awareness** | A status badge shows READY / NOT INSTALLED and the exact `sudo apt install` command when a tool is missing |
| **Safety rails** | Input validation, argv-list execution (no shell interpolation), explicit "authorized use" notices |
| **Kali Academy** | Mentor-style lessons for all 18 tools (function · when to use · how it works · 3–5 explained recipes · tips · pitfalls · legal notes) plus 4 guided missions with progress checklists and a "Learn" button on every tool page |
| **Polished UI** | 39 hand-drawn vector icons (no image assets), animated radar hero, donut/gauge/activity charts, icon tiles, toasts, fade transitions, `Ctrl+K` command palette, custom gradient logo + app icon |

### Kali Academy — learn as you go

Open **Kali Academy** from the sidebar (or press `LEARN` on any tool page) and you get:

- **What it does** — a plain-English explanation of the tool's purpose
- **When to use it** — the scenarios where this is the right tool
- **How it works** — the underlying mechanism, so you understand *why* the command works
- **How to use it — step by step** — Beginner → Advanced command recipes, each with a
  working **Copy** button and an explanation of every flag
- **Try it live** — a safe, legal demo target you can run immediately
- **Pro tips / Watch out** — practical advice and common pitfalls
- **Works well with** — clickable links to complementary tools
- **Safe practice targets** and legal guidance

**Guided missions** chain tools into real workflows (recon a domain, map a web server,
audit passwords, crack a training web app) with a numbered walkthrough, "look for"
hints and a tickable checklist that tracks your progress. The right-hand guide can be
searched and filtered (All / Beginners / Kali tools / Built-in analyzers / Intermediate /
Advanced).

### Built-in analyzers (no external dependencies)

1. **Port Scanner** — concurrent TCP connect scan with optional banner grabbing;
   choose common ports, a custom list/range, or 1–1024. Threads and timeout are tunable.
2. **DNS Lookup** — resolves A, AAAA, MX, NS, TXT, CNAME and SOA records directly
   over UDP against the system resolver or any server you name (e.g. `1.1.1.1`).
3. **TLS Certificate Inspector** — validates the chain, prints subject/issuer,
   validity dates, SANs and the SHA-256 fingerprint.
4. **HTTP Security Headers** — fetches a URL and grades HSTS, CSP, X-Frame-Options,
   etc., producing a letter grade.
5. **Subdomain Enumeration** — probes a curated list of common labels via DNS.
6. **Password & Hash Lab** — compute SHA-256/SHA-512/SHA-1/MD5/SHA3/BLAKE2b digests,
   and analyse password strength (entropy + pattern checks) entirely offline.

### Kali tool pages (require the matching package)

Each page builds an argv list and runs the binary via `QProcess`:

- **Nmap** — scan types (SYN/connect/UDP/ping/version/OS/aggressive), ports, top-ports,
  NSE scripts, timing templates, report output, extra flags.
- **Whois** — domain/IP lookups, optional server.
- **theHarvester** — source selection, result limit, extra arguments.
- **Gobuster** — dir / dns / fuzz / vhost modes, wordlist picker, extensions, threads.
- **Nikto** — host, port, tuning, SSL option.
- **SQLMap** — URL, level/risk, DBMS, POST data, cookies, `--dbs/--tables/--dump`.
- **Hydra** — service, target, user/userlist, pass/passlist, port, tasks.
- **Hashcat** — hash value or file, hash mode, attack mode, wordlist/mask.
- **WPScan** — URL, enumeration set, API token, TLS options.
- **Tool Launcher** — search the catalog, see install commands, launch any binary.

---

## Installation on Kali Linux

### 1. Install PyQt5

On Kali, the system package is the simplest route:

```bash
sudo apt update
sudo apt install -y python3-pyqt5
```

Alternatively, with pip:

```bash
pip install PyQt5
```

### 2. Get Kali Forge

Clone this repository (or copy the `kaligui/` folder and `kali-forge` launcher):

```bash
git clone https://github.com/lifeemotorola/Weapons.git
cd Weapons
```

### 3. Run it

```bash
./kali-forge
# or
python3 -m kaligui
# jump straight to a page:
./kali-forge --page nmap
```

If the window does not appear on Wayland, the app automatically falls back to
XWayland (`xcb`). You can also force it: `QT_QPA_PLATFORM=xcb ./kali-forge`.

### 4. Optional: desktop entry

Install the provided `.desktop` file so Kali Forge appears in your application menu:

```bash
install -Dm644 kali-forge.desktop ~/.local/share/applications/kali-forge.desktop
```

Or install the package (adds a `kali-forge` command on PATH):

```bash
pip install --user .
kali-forge
```

### 5. Optional: install the Kali tools you plan to use

The app shows the exact command per tool, but as a batch:

```bash
sudo apt install -y nmap whois dnsutils theharvester gobuster nikto \
    sqlmap hydra hashcat wpscan
```

Wordlists used as defaults (e.g. for Gobuster) come from `wordlists` and
`seclists`:

```bash
sudo apt install -y wordlists seclists
```

---

## Usage

1. Pick a page from the left sidebar (or a quick action on the Dashboard).
2. Fill in the form. On external-tool pages the **command preview** updates live —
   press **Copy** to reuse it in a terminal.
3. Press **Run** (or **Launch**). Output streams into the console with colours.
4. **Stop** cancels gracefully. **Copy / Save Log / Clear** act on the output.
5. Every completed run is logged to `~/.kali-forge/logs/`.

Keyboard shortcuts: `Ctrl+1…9` jump to the first nine pages, `Ctrl+K` (or `Ctrl+P`)
focuses the **command palette** — type a page name or keyword (e.g. `hash`, `sqlmap`,
`ports`, `certs`, `learn`) and press Enter to jump straight there.

Every tool page has a **LEARN** button in its header that opens the matching Kali
Academy lesson; lessons in turn have an **OPEN TOOL PAGE** button to jump back and
try the command.

---

## Screenshots

| Dashboard | Kali Academy |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Kali Academy](docs/screenshots/academy.png) |

| Guided mission | Port scanner (live output) |
|---|---|
| ![Academy mission](docs/screenshots/academy-mission.png) | ![Port scanner](docs/screenshots/port-scanner.png) |

| Nmap page | Tool launcher |
|---|---|
| ![Nmap](docs/screenshots/nmap.png) | ![Launcher](docs/screenshots/launcher.png) |

More in [`docs/screenshots/`](docs/screenshots/): DNS lookup, HTTP headers, password lab.

---

## Architecture / project layout

```
kaligui/
├── __init__.py
├── __main__.py            # python -m kaligui
├── app.py                 # MainWindow, command palette, transitions, bootstrap
├── theme.py               # palette, fonts, QSS, runtime glyph assets
├── icons.py               # programmatic vector icon engine (39 icons + logo)
├── core/
│   ├── runner.py          # AnsiParser, ProcessRunner (QProcess), BuiltinRunner
│   ├── netutil.py         # built-in analyzers (pure stdlib)
│   ├── catalog.py         # catalog of Kali tools + availability checks
│   └── academy.py         # Kali Academy knowledge base (lessons + missions)
├── ui/
│   ├── widgets.py         # Card, Badge, Console, CommandPreview, TopBar, Sidebar, Toast
│   └── charts.py          # RadarSweep, RadialGauge, DonutChart, ActivityBars, IconTile
└── pages/
    ├── base.py            # ToolPage / ExternalToolPage shared chrome & runners
    ├── academy.py         # Kali Academy: searchable lessons, missions, progress
    ├── dashboard.py       # animated hero, stats, donut/gauge charts, activity, catalog
    ├── builtin_pages.py   # 6 built-in analyzer pages
    ├── password_page.py   # hash + strength lab
    ├── external_pages.py  # Nmap, Whois, theHarvester, Gobuster, Nikto, SQLMap, Hydra, Hashcat, WPScan
    └── launcher.py        # Tool Launcher
kali-forge                 # executable launcher script
kali-forge.desktop         # optional desktop menu entry
pyproject.toml             # packaging (console script: kali-forge)
requirements-kali-forge.txt
tests/test_kaligui.py      # unit + GUI smoke tests
```

### Design notes

- **Icons are vector code, not bitmaps.** `kaligui/icons.py` draws every glyph
  on a 24×24 grid at 2× DPR with QPainter, so icons stay sharp at any scale and
  re-tint per state (dim → accent when a navigation item is active). The app
  window icon is generated the same way.
- **Charts are custom-painted.** The radar sweep (conical gradient + animated
  blips), coverage donut, readiness gauge and activity bars are lightweight
  QWidget subclasses — no charting dependency.
- **No shell interpolation.** External commands are executed with `QProcess`
  using an explicit argv list, and user-supplied "extra arguments" are split with
  `shlex`, so what you see in the preview is what runs — with no shell injection.
- **Merged stdout/stderr** is streamed through an incremental ANSI parser, so
  colours render correctly even when escape sequences split across chunks.
- **Built-in analyzers run on a worker thread** so the UI stays responsive and
  scans can be cancelled mid-flight.
- **Logs store ANSI-stripped text** so they read cleanly in any editor.

---

## Testing

```bash
python3 tests/test_kaligui.py
```

Pure-Python tests cover the ANSI parser, hashing, password analysis and the port
scanner. GUI smoke tests instantiate every page and exercise the command builders,
the launcher, and a built-in scan; they are skipped automatically if PyQt5 is not
importable. In a headless environment set `QT_QPA_PLATFORM=offscreen`.

---

## License

Provided as-is for educational and authorized security testing. Respect the laws
and the terms of service of any system you interact with.
