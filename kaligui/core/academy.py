"""Kali Academy knowledge base.

Structured, mentor-style lessons for every tool in Kali Forge:

* what the tool does (function)
* when to reach for it (scenarios, keywords)
* how to use it — beginner, intermediate and advanced command recipes, each
  with a plain-English explanation of what the command does
* tips, pitfalls, safe practice targets and a demo-safe command

Also includes guides for the built-in analyzers and a set of guided
"missions" that chain tools into a realistic workflow.

All example targets are public, legal practice ranges (scanme.nmap.org,
example.com, testphp.vulnweb.com, …) or RFC 1918 lab addresses.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Recipe:
    """One command example with an explanation."""

    level: str          # "Beginner" | "Intermediate" | "Advanced"
    command: str
    explain: str


@dataclass
class Lesson:
    """Everything the Academy shows about a single tool."""

    key: str
    name: str
    tagline: str
    icon: str
    accent: str
    category: str
    difficulty: str                 # "Beginner" | "Intermediate" | "Advanced"
    page_key: Optional[str]         # page to open in the tool launcher, if any
    binary: Optional[str]           # binary checked for installation
    function: str
    when_to_use: List[str]
    how_it_works: str
    recipes: List[Recipe]
    tips: List[str] = field(default_factory=list)
    pitfalls: List[str] = field(default_factory=list)
    pairs_with: List[str] = field(default_factory=list)
    safe_targets: List[str] = field(default_factory=list)
    demo_command: Optional[str] = None   # safe to actually run as a live demo
    demo_target: Optional[str] = None

    @property
    def keywords(self) -> str:
        return " ".join([
            self.key, self.name, self.tagline, self.category, self.difficulty,
            self.function, " ".join(self.when_to_use), " ".join(self.tips),
        ]).lower()


@dataclass
class MissionStep:
    title: str
    detail: str
    look_for: str
    page_key: Optional[str] = None
    command: Optional[str] = None


@dataclass
class Mission:
    key: str
    title: str
    goal: str
    difficulty: str
    duration: str
    accent: str
    icon: str
    tools: List[str]
    steps: List[MissionStep]
    real_world: str
    legal_note: str


# ---------------------------------------------------------------------------
# Tool lessons
# ---------------------------------------------------------------------------

LESSONS: List[Lesson] = [
    # ---------------- Nmap ----------------
    Lesson(
        key="nmap", name="Nmap", tagline="The network mapper — discover hosts, ports and services",
        icon="nmap", accent="#ff5d73", category="Information Gathering", difficulty="Beginner",
        page_key="nmap", binary="nmap",
        function=(
            "Nmap (Network Mapper) answers three questions about a network: which hosts are alive, "
            "which TCP/UDP ports they have open, and what services and versions are listening behind "
            "those ports. Its NSE scripting engine can go further and check for specific "
            "vulnerabilities, misconfigurations and default credentials."
        ),
        when_to_use=[
            "At the very start of any assessment — you need to know what is exposed before you can test anything.",
            "You have an IP, CIDR range or hostname and want a map of open ports and services.",
            "You want to confirm whether a service is reachable through a firewall (filtered vs closed).",
            "You need service versions to look up known vulnerabilities or choose an exploit.",
        ],
        how_it_works=(
            "Nmap sends crafted probe packets and interprets the replies. The default SYN scan sends "
            "a TCP SYN; a SYN-ACK means the port is open, RST means closed, and no answer usually "
            "means filtered by a firewall. `-sV` sends application probes to fingerprint the "
            "service and version; `-sC`/`--script` runs NSE Lua scripts."
        ),
        recipes=[
            Recipe("Beginner", "nmap scanme.nmap.org",
                   "A default scan of the top 1,000 TCP ports. Start here to see which ports respond at all."),
            Recipe("Beginner", "nmap -sV -Pn scanme.nmap.org",
                   "-sV identifies service versions; -Pn skips the ping check so hosts that block ICMP are still scanned."),
            Recipe("Intermediate", "nmap -sC -sV -p 22,80,443 10.10.10.5",
                   "-sC runs the default NSE scripts alongside version detection, limited to three chosen ports — faster and quieter."),
            Recipe("Intermediate", "nmap -p- --min-rate 1000 10.10.10.5",
                   "Scan all 65,535 TCP ports at a faster packet rate. Use after a quick scan shows a filtered host."),
            Recipe("Advanced", "nmap -sU --top-ports 20 10.10.10.5",
                   "UDP scan of the 20 most common UDP ports (DNS, SNMP, NTP…). Slow, so keep the port list small."),
            Recipe("Advanced", "nmap -oA lab-initial --script vuln 10.10.10.5",
                   "-oA saves normal, XML and grepable output together; --script vuln runs NSE vulnerability checks."),
        ],
        tips=[
            "Save every scan with -oA name so you can diff results later and feed them to other tools.",
            "--open hides closed/filtered ports, keeping the output focused on what matters.",
            "Use -T4 on fast local networks, -T2/-T3 when a firewall might flag aggressive timing.",
            "A 'filtered' port is often more interesting than an open one — something is deliberately blocking it.",
        ],
        pitfalls=[
            "Aggressive scans (-T5, -A, --script vuln) can crash fragile services — never use them on production without approval.",
            "UDP scans are slow and lossy; missing a UDP port does not prove it is closed.",
            "SYN scans (-sS) and OS detection (-O) need root; without it Nmap falls back or warns.",
        ],
        pairs_with=["gobuster", "nikto", "sqlmap"],
        safe_targets=["scanme.nmap.org", "10.10.10.0/24 (your own lab)"],
        demo_target="scanme.nmap.org",
    ),

    # ---------------- Whois ----------------
    Lesson(
        key="whois", name="Whois", tagline="Who owns this domain or IP?",
        icon="whois", accent="#4da3ff", category="Information Gathering", difficulty="Beginner",
        page_key="whois", binary="whois",
        function=(
            "Whois queries the public registration databases for a domain name or IP address. "
            "It returns the registrar, registration and expiry dates, name servers, registrant "
            "contact data (often redacted for privacy) and the organisation that owns an IP range."
        ),
        when_to_use=[
            "First step of any external reconnaissance: understand who you are dealing with.",
            "You need the authoritative name servers to target DNS enumeration correctly.",
            "You want registration dates to spot newly-created or soon-expiring domains.",
            "You are checking whether a client's domain registration is about to expire (common in authorized audits).",
        ],
        how_it_works=(
            "Whois is a simple text protocol on TCP port 43. The client asks the TLD registry who is "
            "responsible for the domain, the registry points to the registrar's whois server, and "
            "the registrar returns the registration record."
        ),
        recipes=[
            Recipe("Beginner", "whois example.com",
                   "Standard lookup against the correct registry server for the domain's TLD."),
            Recipe("Beginner", "whois 8.8.8.8",
                   "Looking up an IP shows the organisation (ASN) that owns the address range."),
            Recipe("Intermediate", "whois -h whois.arin.net 8.8.8.8",
                   "-h forces a specific whois server — useful when you want the regional registry (ARIN, RIPE, APNIC) directly."),
            Recipe("Intermediate", "whois example.com | grep -Ei 'registrar|creation|expiry|name server'",
                   "Filter the long output down to the fields that matter in a report."),
        ],
        tips=[
            "Note the name servers — they are the target for DNS enumeration (dig, dnsrecon, subdomains).",
            "Registrant details are usually redacted for GDPR; the registrar and dates are still reliable.",
            "For subdomains or IPs, whois tells you which hosting provider runs the target — useful for scope.",
        ],
        pitfalls=[
            "Whois data can be stale or privacy-protected; do not treat it as ground truth for ownership.",
            "Some TLDs have rate-limited or unusual whois servers; a timeout is not proof the domain is unregistered.",
        ],
        pairs_with=["dns", "theharvester", "subdomains"],
        safe_targets=["example.com", "8.8.8.8"],
        demo_target="example.com",
    ),

    # ---------------- theHarvester ----------------
    Lesson(
        key="theharvester", name="theHarvester", tagline="OSINT emails and subdomains from public sources",
        icon="theharvester", accent="#ff4fa3", category="Information Gathering", difficulty="Intermediate",
        page_key="theharvester", binary="theHarvester",
        function=(
            "theHarvester collects open-source intelligence about a domain: employee email addresses, "
            "subdomains and hostnames. It queries search engines, certificate transparency logs and "
            "other public data sources — it never touches the target directly."
        ),
        when_to_use=[
            "You are building the attack surface for an authorized phishing-awareness test or OSINT report.",
            "You want a passive subdomain list without sending packets to the target.",
            "You need to discover employee email patterns (first.last@domain) for social-engineering scope discussions.",
            "Before active enumeration, to know which hosts are likely to exist.",
        ],
        how_it_works=(
            "theHarvester sends search queries to the chosen sources (bing, crtsh, duckduckgo, otx, …) "
            "and scrapes email addresses, hostnames and subdomains from the results. Sources that "
            "require API keys (e.g. some search engines) need configuration; 'crtsh' and "
            "'duckduckgo' work without keys."
        ),
        recipes=[
            Recipe("Beginner", "theHarvester -d example.com -b crtsh -l 200",
                   "-d is the domain, -b the data source, -l the result limit. crtsh uses certificate transparency logs."),
            Recipe("Beginner", "theHarvester -d example.com -b duckduckgo -l 300",
                   "DuckDuckGo source needs no API key; a good second source to cross-check findings."),
            Recipe("Intermediate", "theHarvester -d example.com -b all -l 500 -f harvest.html",
                   "-b all tries every configured source; -f writes an HTML report you can hand to a client."),
            Recipe("Advanced", "theHarvester -d example.com -b bing -l 500 -v",
                   "-v is verbose, showing each source query — useful when a source returns nothing."),
        ],
        tips=[
            "Run two or three different sources and merge the results — each source sees a different slice of the internet.",
            "Certificate transparency (crtsh) often reveals internal-sounding hostnames (vpn., staging., git.).",
            "Confirm harvested subdomains with the built-in DNS lookup before reporting them.",
        ],
        pitfalls=[
            "Missing API keys silently give empty results for some sources — check verbose output.",
            "Results are public data, so they can be outdated or wrong; verify before acting.",
            "Never use harvested emails to send unsolicited messages — that is spam and likely illegal.",
        ],
        pairs_with=["subdomains", "dns", "whois"],
        safe_targets=["example.com", "your own domain"],
        demo_target="example.com",
    ),

    # ---------------- Gobuster ----------------
    Lesson(
        key="gobuster", name="Gobuster", tagline="Brute-force hidden directories, files and subdomains",
        icon="gobuster", accent="#ffb454", category="Web Testing", difficulty="Intermediate",
        page_key="gobuster", binary="gobuster",
        function=(
            "Gobuster takes a wordlist (e.g. common.txt, 50,000+ entries) and requests each entry "
            "against a target, showing the ones that exist. In dir mode it finds hidden paths and "
            "files on a web server; in dns mode it finds subdomains; in vhost mode it finds virtual "
            "hosts; in fuzz mode it replaces a FUZZ keyword anywhere in the URL."
        ),
        when_to_use=[
            "After Nmap shows a web server on 80/443 and you need to map its content.",
            "You are looking for admin panels, backup files, API endpoints or forgotten pages.",
            "You have a wordlist and want fast, concurrent HTTP requests with status-code filtering.",
            "During CTF or lab exercises to discover unlinked content.",
        ],
        how_it_works=(
            "For each word in the list, Gobuster sends an HTTP request (GET by default) and compares "
            "the response status code and length against a baseline. Pages that do not look like the "
            "404 response are reported. In DNS mode it resolves each word as a subdomain instead of "
            "making HTTP requests."
        ),
        recipes=[
            Recipe("Beginner", "gobuster dir -u https://example.com -w /usr/share/wordlists/dirb/common.txt",
                   "Find directories and files on a website using the classic common.txt wordlist."),
            Recipe("Beginner", "gobuster dns -d example.com -w /usr/share/wordlists/seclists/Discovery/DNS/subdomains-top1million-5000.txt",
                   "DNS subdomain brute force — resolves each label as a subdomain instead of making HTTP requests."),
            Recipe("Intermediate", "gobuster dir -u https://example.com -w /usr/share/wordlists/dirb/common.txt -x php,html,txt -t 40 -k",
                   "-x also tries those extensions, -t uses 40 threads, -k skips TLS certificate verification."),
            Recipe("Advanced", "gobuster dir -u https://example.com -w /usr/share/seclists/Discovery/Web-Content/common.txt -s '200,204,301,302,307,401,403' --no-status -q",
                   "Only report these status codes and hide the status column — cleaner output for reports."),
            Recipe("Intermediate", "gobuster vhost -u https://example.com -w /usr/share/wordlists/seclists/Discovery/DNS/subdomains-top1million-5000.txt",
                   "Virtual-host discovery: tests whether different Host: headers return a different site."),
        ],
        tips=[
            "Start with a small wordlist (common.txt) then escalate to bigger ones — quick wins first.",
            "Add -x php,html,txt,js,bak when hunting for source files or backups.",
            "A 403 often means the path exists but is forbidden — worth noting in a report.",
            "Check /robots.txt and /sitemap.xml manually before brute-forcing.",
        ],
        pitfalls=[
            "Huge wordlists against production sites will trigger rate limits or WAF blocks — throttle with -t and delays.",
            "Gobuster does not detect content — always confirm findings by visiting them.",
            "Without -k, self-signed or expired certificates make every request fail.",
        ],
        pairs_with=["nmap", "nikto", "wpscan"],
        safe_targets=["testphp.vulnweb.com", "your own lab (DVWA, OWASP Juice Shop)"],
        demo_command="gobuster dir -u https://example.com -w /usr/share/wordlists/dirb/common.txt -t 10 -k",
    ),

    # ---------------- Nikto ----------------
    Lesson(
        key="nikto", name="Nikto", tagline="Fast web server vulnerability and misconfiguration scanner",
        icon="nikto", accent="#39d98a", category="Web Testing", difficulty="Beginner",
        page_key="nikto", binary="nikto",
        function=(
            "Nikto probes a web server with thousands of tests for dangerous files, outdated server "
            "versions, missing security headers, exposed backup files, default installs and known "
            "vulnerabilities. It is a misconfiguration scanner, not an exploitation tool."
        ),
        when_to_use=[
            "You have found an HTTP/HTTPS service with Nmap and want a quick configuration check.",
            "You want to spot missing security headers, exposed .git/.env files or default pages.",
            "Before a deeper manual review — it gives a broad, fast map of obvious issues.",
            "On an authorized web server that you are allowed to probe actively.",
        ],
        how_it_works=(
            "Nikto sends a large series of HTTP requests with known signatures and compares "
            "responses: each item in its database describes a path, header or behaviour and the "
            "matching response. Findings are informational — they still need manual confirmation."
        ),
        recipes=[
            Recipe("Beginner", "nikto -h https://example.com",
                   "Straightforward scan of a host — starts with ~6,500 checks against the HTTP service."),
            Recipe("Beginner", "nikto -h https://example.com -Tuning 123",
                   "Tuning selects test categories (1=interesting files, 2=misconfig, 3=information disclosure)."),
            Recipe("Intermediate", "nikto -h https://example.com -p 8443 -ssl -o nikto.html -Format html",
                   "Scan a non-standard HTTPS port and save an HTML report."),
            Recipe("Advanced", "nikto -h https://example.com -Tuning 456789 -maxtime 300",
                   "More test categories with a 5-minute cap — keeps long scans manageable."),
        ],
        tips=[
            "Nikto is loud: it sends thousands of requests. Use -maxtime or tuning to keep scans short.",
            "Treat every finding as a lead, not a conclusion — verify by hand (often with curl).",
            "The HTML report (-o report.html -Format html) is handy for client deliverables.",
        ],
        pitfalls=[
            "Never point Nikto at a production site without written authorization — it can be disruptive.",
            "False positives are common; check the response manually before reporting.",
            "Nikto does not crawl JavaScript-heavy apps well — pair with manual browser testing.",
        ],
        pairs_with=["nmap", "gobuster", "headers"],
        safe_targets=["testphp.vulnweb.com", "your own lab"],
        demo_command="nikto -h https://example.com -maxtime 60",
    ),

    # ---------------- SQLMap ----------------
    Lesson(
        key="sqlmap", name="SQLMap", tagline="Automatic SQL-injection detection and exploitation",
        icon="sqlmap", accent="#22d3ee", category="Web Testing", difficulty="Advanced",
        page_key="sqlmap", binary="sqlmap",
        function=(
            "SQLMap automates the detection and exploitation of SQL injection flaws. Given a URL with "
            "a parameter, it fingerprints the database, finds injectable parameters, and can list "
            "databases, tables and dump data — or demonstrate that an injection exists without "
            "extracting anything."
        ),
        when_to_use=[
            "A manual test suggests a parameter is injectable and you want to confirm depth and impact.",
            "You are authorized to assess a web application and need to demonstrate a real finding.",
            "In labs/CTFs to learn how SQL injection works end to end.",
            "You want a repeatable, evidence-producing proof for a penetration testing report.",
        ],
        how_it_works=(
            "SQLMap injects SQL syntax and boolean/time/error payloads into the parameter and "
            "compares responses to detect a difference. Once it finds an injection point it can "
            "escalate to extraction (-dbs, --tables, --dump), file read/write (--file-read) or a "
            "shell (--os-shell) — features that should only be used with explicit authorization."
        ),
        recipes=[
            Recipe("Beginner", "sqlmap -u 'http://testphp.vulnweb.com/artists.php?artist=1' --batch",
                   "--batch answers all prompts with defaults so the scan runs unattended."),
            Recipe("Intermediate", "sqlmap -u 'http://testphp.vulnweb.com/artists.php?artist=1' --level 3 --risk 2 --batch",
                   "--level 3 tests more injection points (headers, cookies) and --risk 2 uses more aggressive payloads."),
            Recipe("Intermediate", "sqlmap -u 'http://site/item.php?id=1' --cookie 'session=abc' --dbs --batch",
                   "Authenticated testing: pass a session cookie so SQLMap tests the logged-in view."),
            Recipe("Advanced", "sqlmap -u 'http://site/item.php?id=1' --form --data 'user=a&pass=b' --tables --batch",
                   "Test a login form via POST: --data sets the body and --tables lists tables in the current database."),
            Recipe("Advanced", "sqlmap -u 'http://site/item.php?id=1' --dump -T users --batch",
                   "Dump the rows of the `users` table — only for authorized engagements where data extraction is in scope."),
        ],
        tips=[
            "Start with --level 1 --risk 1 to see if a parameter is injectable before escalating.",
            "Use --batch always, and save sessions (the default) so you can resume.",
            "The --dbs → --tables → --columns → --dump ladder is the classic workflow.",
            "Record the exact request in your report so the finding is reproducible.",
        ],
        pitfalls=[
            "SQLMap sends damaging payloads; running it against a site you do not own can take it offline and is illegal.",
            "Auto-detection finds the easy wins — manual review is still required for logic flaws.",
            "--os-shell and --file-write can compromise a host; only with explicit written scope.",
        ],
        pairs_with=["nmap", "gobuster", "burpsuite (manual)"],
        safe_targets=["testphp.vulnweb.com", "OWASP DVWA / Juice Shop lab"],
        demo_command="sqlmap -u 'http://testphp.vulnweb.com/artists.php?artist=1' --batch --level 1 --risk 1 --threads 2",
    ),

    # ---------------- Hydra ----------------
    Lesson(
        key="hydra", name="Hydra", tagline="Online password auditing for logins and services",
        icon="hydra", accent="#a855f7", category="Password Attacks", difficulty="Intermediate",
        page_key="hydra", binary="hydra",
        function=(
            "Hydra tries username/password combinations against live login services — SSH, FTP, "
            "RDP, SMB, MySQL, web forms, and more. It is an *online* brute-force tool: every attempt "
            "is a real login, so it is slow and noisy compared to offline cracking with Hashcat."
        ),
        when_to_use=[
            "During an authorized internal assessment you have a short list of likely credentials and need to confirm weak passwords.",
            "You are checking whether default credentials (admin/admin, root/toor) work on a lab service.",
            "You need to demonstrate password policy weaknesses on a test system.",
            "In CTF/lab boxes where you have found usernames and a password list.",
        ],
        how_it_works=(
            "Hydra opens many concurrent connections to a service and replays a login request for "
            "each username/password pair from your lists. For web forms (http-post-form) you must "
            "specify the form URL, the POST body pattern and a failure string that appears on a "
            "failed login."
        ),
        recipes=[
            Recipe("Beginner", "hydra -l admin -P /usr/share/wordlists/rockyou.txt ssh://10.10.10.5",
                   "-l is a single username, -P is a password list. Only test SSH hosts you own."),
            Recipe("Intermediate", "hydra -L users.txt -P /usr/share/wordlists/rockyou.txt -t 4 -f 10.10.10.5 ftp",
                   "-L is a list of usernames, -t 4 limits to 4 parallel tasks, -f stops at the first valid credential."),
            Recipe("Advanced", "hydra -l admin -P pass.txt 10.10.10.5 http-post-form '/login:user=^USER^&pass=^PASS^:F=Invalid credentials'",
                   "Web form attack: ^USER^/^PASS^ are replaced in the POST body, and F=Invalid credentials marks a failed login."),
            Recipe("Intermediate", "hydra -l admin -P pass.txt -s 2222 ssh://10.10.10.5",
                   "-s overrides the service port (SSH on 2222 here)."),
        ],
        tips=[
            "Always try a tiny list first (top 20 passwords); most weak accounts fall quickly.",
            "Use -f to stop on first success and avoid account lockouts.",
            "A web form needs a failure indicator — confirm it manually first (open devtools, look at the response).",
            "Check for account lockout policies before running any list on a real host.",
        ],
        pitfalls=[
            "Brute-forcing accounts you do not own is illegal and noisy — logs will record your IP and user agents.",
            "Too many threads (-t) will lock accounts, crash weak services or trigger IDS/IPS.",
            "Hydra does not solve CAPTCHAs, 2FA or modern JavaScript-only logins.",
        ],
        pairs_with=["hashcat", "nmap", "passwords"],
        safe_targets=["your own lab VM (e.g. Metasploitable)", "DVWA login"],
    ),

    # ---------------- Hashcat ----------------
    Lesson(
        key="hashcat", name="Hashcat", tagline="Offline, GPU-accelerated password hash cracking",
        icon="hashcat", accent="#00f0c8", category="Password Attacks", difficulty="Advanced",
        page_key="hashcat", binary="hashcat",
        function=(
            "Hashcat recovers plaintext passwords from hashes (MD5, SHA-*, NTLM, bcrypt, WPA, …) by "
            "testing guesses locally against the hash. Because it runs offline on your GPU it can "
            "try billions of candidates per second — no login attempt ever reaches the target."
        ),
        when_to_use=[
            "You have captured or been given password hashes (e.g. from a lab dump or authorized test) and need to show password strength.",
            "You need to verify whether a hash matches a known password format.",
            "During authorized password-policy audits, after obtaining hashes legitimately.",
            "CTF challenges that hand you hashes to crack.",
        ],
        how_it_works=(
            "You tell Hashcat two things: the hash type (-m) and the attack mode (-a). In dictionary "
            "mode (0) it hashes each word from a wordlist and compares. Mask mode (3) enumerates "
            "character sets (?a = all printable ASCII). Rules, combinator and hybrid modes mutate "
            "dictionaries. The correct guess is printed with --show."
        ),
        recipes=[
            Recipe("Beginner", "hashcat -m 0 -a 0 5f4dcc3b5aa765d61d8327deb882cf99 /usr/share/wordlists/rockyou.txt",
                   "-m 0 = MD5, -a 0 = dictionary attack. Put the hash in a file instead of the command line in real use."),
            Recipe("Intermediate", "hashcat -m 1000 -a 0 ntlm.txt /usr/share/wordlists/rockyou.txt -O -w 3",
                   "-m 1000 = NTLM hashes, -O enables optimised kernels, -w 3 sets workload to high."),
            Recipe("Intermediate", "hashcat -m 0 -a 3 hash.txt ?a?a?a?a?a?a",
                   "Mask attack: try every 6-character printable ASCII combination (slow but exhaustive for short passwords)."),
            Recipe("Advanced", "hashcat -m 0 -a 0 hash.txt rockyou.txt -r /usr/share/hashcat/rules/best64.rule",
                   "Apply mangling rules (capitalisation, appending digits) to each dictionary word."),
            Recipe("Advanced", "hashcat -m 0 -a 0 hash.txt rockyou.txt --show",
                   "--show prints already-cracked hashes instead of starting a new run."),
        ],
        tips=[
            "Match the -m number to the hash type exactly — a wrong mode silently finds nothing.",
            "Try --show first: you may already have cracked it in an earlier run.",
            "Hashcat typically needs root and GPU drivers; --force overrides desktop-driver warnings at your own risk.",
            "The built-in Password Lab can identify simple hashes by their length (32 hex = MD5, 40 = SHA1, 64 = SHA256).",
        ],
        pitfalls=[
            "Cracking hashes you have no right to possess is a crime in many places.",
            "bcrypt, scrypt and Argon2 are deliberately slow — dictionary attacks may be impractical.",
            "Running on a laptop can heat it up; use -w 2 or --limit-temp on constrained hardware.",
        ],
        pairs_with=["hydra", "passwords"],
        safe_targets=["CTF hashes", "hashes from your own lab"],
    ),

    # ---------------- WPScan ----------------
    Lesson(
        key="wpscan", name="WPScan", tagline="WordPress-specific vulnerability enumeration",
        icon="wpscan", accent="#4da3ff", category="Web Testing", difficulty="Intermediate",
        page_key="wpscan", binary="wpscan",
        function=(
            "WPScan inspects a WordPress site: it identifies the WordPress version, lists installed "
            "plugins and themes, enumerates users, and cross-references the WordPress vulnerability "
            "database to show known CVEs. A free API token unlocks the vulnerability data."
        ),
        when_to_use=[
            "You have identified a site running WordPress (e.g. Gobuster/WhatWeb shows /wp-login.php).",
            "You are doing an authorized WordPress assessment and need a quick inventory of plugins, themes and users.",
            "A client wants to know if their WordPress stack has outdated, vulnerable components.",
            "You need usernames for a later (authorized) password-policy discussion.",
        ],
        how_it_works=(
            "WPScan fetches the site, parses signatures from HTML/CSS/JS and feeds to guess versions, "
            "checks known plugin and theme paths, enumerates authors via the WordPress REST API, and "
            "looks up each version against its vulnerability database (with API token)."
        ),
        recipes=[
            Recipe("Beginner", "wpscan --url https://example.com",
                   "Basic scan: version detection plus default checks."),
            Recipe("Intermediate", "wpscan --url https://example.com --enumerate vp,vt,u --random-user-agent",
                   "Enumerate vulnerable plugins (vp), vulnerable themes (vt) and users (u), with a random user-agent."),
            Recipe("Intermediate", "wpscan --url https://example.com --enumerate ap,at --api-token YOUR_TOKEN",
                   "Enumerate all plugins and themes; the API token improves vulnerability matching."),
            Recipe("Advanced", "wpscan --url https://example.com --enumerate u --passwords pass.txt",
                   "Password auditing against discovered users — only with authorization and lockout awareness."),
        ],
        tips=[
            "User enumeration via /wp-json/wp/v2/users often works even when the login page is hidden.",
            "A free API token from wpscan.com is required for accurate vulnerability data.",
            "Note the plugin versions — a version is only 'vulnerable' if it matches the CVE range.",
            "Pair with Gobuster to discover backups like wp-config.php.bak and old plugin folders.",
        ],
        pitfalls=[
            "WPScan is noisy and triggers WAFs — rate-limit with --max-threads 5 on real sites.",
            "Do not run --passwords on production without written permission and a lockout plan.",
            "Plugin 'found' does not mean 'vulnerable' — verify the version against the CVE.",
        ],
        pairs_with=["gobuster", "nikto", "sqlmap"],
        safe_targets=["your own WordPress lab", "test WordPress instances you control"],
    ),

    # ---------------- Built-in: Port Scanner ----------------
    Lesson(
        key="scan", name="Built-in Port Scanner", tagline="TCP connect scan with banner grabbing — no install needed",
        icon="scan", accent="#00f0c8", category="Built-in analyzer", difficulty="Beginner",
        page_key="scan", binary=None,
        function=(
            "A built-in TCP connect scanner. It resolves the target, connects to each selected port "
            "with a short timeout and, when a port is open, reads up to 256 bytes of the service "
            "banner (e.g. 'SSH-2.0-OpenSSH_9.6p1'). Results show open/closed/filtered counts."
        ),
        when_to_use=[
            "You are on a fresh Kali install without nmap and need a quick port overview.",
            "You want to check a few specific ports on a host you own.",
            "You need to verify a single service is reachable (e.g. is 443 open through the firewall?).",
            "As a gentle, low-noise scan when Nmap scripts would be overkill.",
        ],
        how_it_works=(
            "Each port is probed with a full TCP three-way handshake (connect()). If the connection "
            "succeeds the port is open and the scanner tries to read a banner; if the connection is "
            "refused it is closed; if the attempt times out it is counted as filtered."
        ),
        recipes=[
            Recipe("Beginner", "Enter 127.0.0.1 (your own machine) and scan the common ports",
                   "The safest possible first scan — your own loopback interface. Anything listening locally shows up."),
            Recipe("Intermediate", "Choose 'Custom port list' and enter 22,80,443,8080,8443",
                   "Probe exactly the web/SSH ports you care about, quickly."),
            Recipe("Advanced", "Select 'All ports 1-1024' with 200 threads and a 0.6s timeout",
                   "Full well-known-port sweep; keep worker count moderate to avoid overwhelming a small host."),
        ],
        tips=[
            "Use banner grabbing to identify SSH/HTTP/SMTP services without extra tools.",
            "Scanning 127.0.0.1 first is a good way to see what your own Kali box exposes.",
            "The scan is logged to ~/.kali-forge/logs just like every other run.",
        ],
        pitfalls=[
            "A 'filtered' result can simply mean a slow host — raise the timeout and retry.",
            "Only port 1-1024 or the selected common ports are scanned — stealth (SYN) and UDP scans need Nmap.",
        ],
        pairs_with=["nmap", "tls", "headers"],
        safe_targets=["127.0.0.1", "hosts on your own LAN"],
        demo_target="127.0.0.1",
    ),

    # ---------------- Built-in: DNS ----------------
    Lesson(
        key="dns", name="Built-in DNS Lookup", tagline="Query A, AAAA, MX, NS, TXT, CNAME and SOA directly",
        icon="dns", accent="#4da3ff", category="Built-in analyzer", difficulty="Beginner",
        page_key="dns", binary=None,
        function=(
            "Sends real DNS queries over UDP to the system resolver (from /etc/resolv.conf) or a "
            "server you choose (1.1.1.1, 8.8.8.8, …) and prints the answers for each record type: "
            "A/AAAA (IPs), MX (mail servers), NS (name servers), TXT (SPF/DKIM/verification), "
            "CNAME (aliases) and SOA (zone authority)."
        ),
        when_to_use=[
            "You need to map a domain's DNS records before active testing.",
            "You want to check the SPF/DMARC TXT records of a client's domain.",
            "You are confirming a subdomain exists before adding it to a report.",
            "You need to compare answers from two resolvers (e.g. 1.1.1.1 vs the system resolver).",
        ],
        how_it_works=(
            "The analyzer builds a minimal DNS packet for each requested record type, sends it to "
            "the chosen server on port 53 and parses the response (compression pointers included). "
            "NXDOMAIN and empty answers are shown clearly."
        ),
        recipes=[
            Recipe("Beginner", "Domain: example.com — keep the default record types",
                   "A quick profile of the domain's addresses, mail and name servers."),
            Recipe("Intermediate", "Server: 1.1.1.1 — then try 8.8.8.8",
                   "Comparing resolvers can reveal split-horizon DNS or a poisoned local resolver."),
            Recipe("Advanced", "Query TXT only for a domain you own",
                   "TXTs reveal SPF (v=spf1), DMARC (_dmarc), and third-party verifications."),
        ],
        tips=[
            "If the domain has no NS answer, try the registrar's name servers from the Whois output.",
            "TXT results often include useful third-party services (Google, Microsoft, SendGrid).",
            "IPv6 (AAAA) records are often forgotten — include them in scope.",
        ],
        pitfalls=[
            "The system resolver may cache stale answers — query 1.1.1.1 for a second opinion.",
            "No records is not the same as no host — try subdomains with the Subdomains page.",
        ],
        pairs_with=["subdomains", "whois", "theharvester"],
        safe_targets=["example.com", "your own domain"],
        demo_target="example.com",
    ),

    # ---------------- Built-in: TLS ----------------
    Lesson(
        key="tls", name="Built-in TLS Inspector", tagline="Validate a certificate chain and read its metadata",
        icon="tls", accent="#ff4fa3", category="Built-in analyzer", difficulty="Beginner",
        page_key="tls", binary=None,
        function=(
            "Connects to host:port over TLS, verifies the certificate against the system trust "
            "store, and prints protocol version, cipher, subject, issuer, validity dates, Subject "
            "Alternative Names and the SHA-256 fingerprint."
        ),
        when_to_use=[
            "You need to confirm a service serves a valid, unexpired certificate for the right hostname.",
            "A user reports a browser warning and you want authoritative certificate details.",
            "You are checking whether a certificate's SANs reveal additional hostnames (scope discovery).",
            "You need the certificate fingerprint to verify an internal service.",
        ],
        how_it_works=(
            "The inspector performs a TLS handshake with certificate verification enabled and reads "
            "the peer certificate and negotiated parameters. If the chain is untrusted, expired or "
            "for the wrong name, it reports the exact verification failure."
        ),
        recipes=[
            Recipe("Beginner", "Host: example.com, Port: 443",
                   "Standard web certificate inspection."),
            Recipe("Intermediate", "Host: mail.example.com, Port: 993",
                   "IMAPS uses TLS too — inspect mail, LDAPS (636) or RDP (3389) the same way."),
            Recipe("Advanced", "Compare cert expiry with the HTTP headers score",
                   "An expired cert plus missing HSTS is a strong, specific report finding."),
        ],
        tips=[
            "Subject Alternative Names (SANs) often reveal internal or forgotten hostnames.",
            "Note the exact expiry date in reports — 'expires in 6 days' is actionable for a client.",
            "A verification failure message tells you which of expiry / hostname / trust failed.",
        ],
        pitfalls=[
            "The inspector verifies the chain, so self-signed internal services show a failure — that is expected, not a tool bug.",
        ],
        pairs_with=["headers", "nmap", "scan"],
        safe_targets=["example.com:443", "any HTTPS site you own"],
        demo_target="example.com",
    ),

    # ---------------- Built-in: HTTP headers ----------------
    Lesson(
        key="headers", name="Built-in HTTP Header Grader", tagline="Grade a site's security response headers",
        icon="headers", accent="#ffb454", category="Built-in analyzer", difficulty="Beginner",
        page_key="headers", binary=None,
        function=(
            "Fetches a URL and grades the presence of modern security headers: HSTS, "
            "Content-Security-Policy, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, "
            "Permissions-Policy, Cross-Origin-Opener-Policy and X-XSS-Protection. Produces a "
            "letter grade (A–F) and flags information leaks like X-Powered-By."
        ),
        when_to_use=[
            "Quick, non-intrusive web hardening check for a client's site.",
            "You need an evidence-backed finding for a report ('CSP missing', 'no HSTS').",
            "You are comparing a target before and after a remediation.",
            "You found an HTTP service with Nmap and want to understand its posture before deeper testing.",
        ],
        how_it_works=(
            "A single HTTPS GET is sent; the response headers are matched case-insensitively "
            "against the recommended list, scored and graded. Server and X-Powered-By headers are "
            "also reported when they leak stack information."
        ),
        recipes=[
            Recipe("Beginner", "URL: https://example.com",
                   "Grade the main site — the report shows which headers are present and which are missing."),
            Recipe("Intermediate", "URL: http://example.com",
                   "Check the HTTP-only endpoint: if it works, the site is missing HTTPS enforcement (no HSTS)."),
            Recipe("Advanced", "Compare example.com and app.example.com",
                   "Per-subdomain header grades often reveal the forgotten admin or staging app."),
        ],
        tips=[
            "HSTS and CSP carry the biggest weight — push those first in remediation advice.",
            "An 'X-Powered-By: PHP/7.2' leak is worth noting even if the header is not in the recommended set.",
            "Run it against the login page too — headers can differ from the homepage.",
        ],
        pitfalls=[
            "Some headers (CSP) can be present but overly permissive — the grade cannot judge policy quality.",
            "Sites that block non-browser user agents may return 403 — use the exact URL that works in a browser.",
        ],
        pairs_with=["tls", "gobuster", "nikto"],
        safe_targets=["example.com", "https://github.com"],
        demo_target="https://example.com",
    ),

    # ---------------- Built-in: Subdomains ----------------
    Lesson(
        key="subdomains", name="Built-in Subdomain Enumeration", tagline="Resolve common labels against a base domain",
        icon="subdomains", accent="#22d3ee", category="Built-in analyzer", difficulty="Beginner",
        page_key="subdomains", binary=None,
        function=(
            "Takes a base domain (example.com) and resolves a curated wordlist of ~90 common "
            "labels (www, mail, api, vpn, staging, admin, git, …) using DNS. Every label that "
            "resolves is listed with its IP address."
        ),
        when_to_use=[
            "You need a fast, passive-ish list of a domain's hosts without installing Amass or Subfinder.",
            "You have a small custom wordlist (e.g. from theHarvester output) to verify.",
            "You want to discover staging/admin surfaces that are easy to overlook.",
            "In a lab or CTF where time matters and you want instant results.",
        ],
        how_it_works=(
            "Each candidate label is resolved with the system resolver in a thread pool. Hits are "
            "printed as they land; misses are optionally shown too. No traffic is sent to the "
            "resolved hosts — only DNS queries leave your machine."
        ),
        recipes=[
            Recipe("Beginner", "Base domain: example.com — use the built-in wordlist",
                   "Fast first pass using ~90 common labels."),
            Recipe("Intermediate", "Custom wordlist: dev,staging,api,vpn,git,admin,jira",
                   "Paste a comma-separated list — great for targeting a specific organisation's naming habits."),
            Recipe("Advanced", "Raise threads to 80 and tick 'Show negative results'",
                   "See every label tested (proves coverage) while scanning faster."),
        ],
        tips=[
            "Verify interesting hits with the DNS Lookup page for MX/TXT context.",
            "Try the wordlist from theHarvester results — cert-transparency names often resolve.",
            "Wildcard DNS domains return an IP for every label; compare IPs to spot wildcard answers.",
        ],
        pitfalls=[
            "DNS-only: it cannot find subdomains that share an IP or exist only in a private zone.",
            "For deep coverage use Amass/Subfinder from the Tool Launcher.",
        ],
        pairs_with=["dns", "theharvester", "tls"],
        safe_targets=["example.com", "your own domain"],
        demo_target="example.com",
    ),

    # ---------------- Built-in: Password Lab ----------------
    Lesson(
        key="passwords", name="Built-in Password & Hash Lab", tagline="Hash text and analyse password strength — offline",
        icon="passwords", accent="#a855f7", category="Built-in analyzer", difficulty="Beginner",
        page_key="passwords", binary=None,
        function=(
            "Two offline utilities. Hash: compute SHA-256/SHA-512/SHA-1/MD5/SHA3/BLAKE2b digests "
            "of any text. Strength: estimate entropy from length and character classes, check "
            "against a common-password list, detect obvious sequences/repeats, and give a verdict."
        ),
        when_to_use=[
            "You need a quick hash of a string (e.g. check an integrity value or a CTF hash).",
            "You want to explain to a client why 'P@ssw0rd1' is weak — the analysis shows the exact reasons.",
            "You are teaching password hygiene and need a live, local demonstration.",
            "You need to identify a hash type by its length before using Hashcat.",
        ],
        how_it_works=(
            "Hashing uses Python's hashlib. Strength analysis computes entropy = length × "
            "log2(charset size), checks against ~20 common passwords and detects sequences "
            "(1234, abcd, qwerty) and repeated-character patterns, then grades WEAK → EXCELLENT."
        ),
        recipes=[
            Recipe("Beginner", "Hash: type 'hello' with SHA-256",
                   "The result should be 2cf24dba…9824 — a quick way to verify the tool works."),
            Recipe("Beginner", "Strength: analyse 'password'",
                   "Shows CRITICAL with the reason: appears in common password lists."),
            Recipe("Intermediate", "Strength: analyse a passphrase like 'correct horse battery staple'",
                   "Long passphrases score EXCELLENT on entropy — demonstrating length beats complexity."),
        ],
        tips=[
            "Try comparing 'P@ssw0rd' with a random 16-character string — the verdict tells the story.",
            "32 hex chars = MD5, 40 = SHA1, 64 = SHA256, 96 = SHA512 — use this to pick the Hashcat -m mode.",
            "The whole lab runs locally; nothing is sent anywhere.",
        ],
        pitfalls=[
            "Entropy assumes random characters — human patterns reduce real-world strength even when entropy looks high.",
            "Never paste real production passwords into any tool, including this one.",
        ],
        pairs_with=["hashcat", "hydra"],
        safe_targets=["any test string"],
    ),
    # ---------------- Tool Launcher ----------------
    Lesson(
        key="launcher", name="Tool Launcher", tagline="Find any Kali tool, see if it is installed and run it",
        icon="launcher", accent="#39d98a", category="Platform", difficulty="Beginner",
        page_key="launcher", binary=None,
        function=(
            "The Tool Launcher is the catalog and universal command runner inside Kali Forge. It lists "
            "~40 well-known Kali tools with category, availability (installed or missing) and the "
            "Debian package name. Selecting a tool fills the command box; double-clicking launches it. "
            "You can also type any binary name and arguments directly to run it through the same "
            "streaming console with logging."
        ),
        when_to_use=[
            "You need a tool that does not have its own dedicated page (e.g. ffuf, amass, subfinder, tcpdump).",
            "You want to check whether something is installed and get its exact apt install command.",
            "You want to run a one-off command with the same logging and ANSI-coloured output as the other pages.",
            "You are exploring what Kali offers — browse the catalog by category or search by keyword.",
        ],
        how_it_works=(
            "The launcher searches the built-in catalog (name, description, category, package), checks "
            "PATH with shutil.which, and runs your command as an argv list with QProcess (never through "
            "a shell). Output streams into the console; every run is saved to ~/.kali-forge/logs."
        ),
        recipes=[
            Recipe("Beginner", "Search 'http' in the catalog and open HTTPX",
                   "Type in the filter box, select the tool, and click LAUNCH (or double-click the row)."),
            Recipe("Intermediate", "Command: curl -I https://example.com",
                   "Run any binary with arguments. The command preview shows exactly what will execute."),
            Recipe("Advanced", "Select an uninstalled tool and click COPY INSTALL CMD",
                   "Get the exact 'sudo apt install -y <package>' command for whatever is missing."),
        ],
        tips=[
            "Search matches name, category, package and description — try 'wireless' or 'injection'.",
            "Installed tools show a green dot; missing ones show amber with the package name.",
            "The launcher only runs binaries that exist on PATH — no hidden shell fallback.",
        ],
        pitfalls=[
            "Arbitrary commands run with your privileges — be careful pasting commands from untrusted sources.",
            "The catalog is a curated starting point, not every tool Kali ships.",
        ],
        pairs_with=["nmap", "gobuster", "sqlmap"],
        safe_targets=["any tool you have installed"],
    ),
]

# ---------------------------------------------------------------------------
# Guided missions
# ---------------------------------------------------------------------------

MISSIONS: List[Mission] = [
    Mission(
        key="recon", title="Recon a domain from zero",
        goal="Go from a bare domain name to a mapped attack surface using four tools — the standard first hour of any external assessment.",
        difficulty="Beginner", duration="~15 min", accent="#4da3ff", icon="search",
        tools=["whois", "dns", "subdomains", "headers"],
        steps=[
            MissionStep("Whois — who owns it?", "Open Whois and look up the domain. Note the registrar, creation/expiry dates and the name servers.",
                        "Registrar, creation date, name servers", "whois", "whois example.com"),
            MissionStep("DNS — what does it point to?", "Open DNS Lookup for the same domain. Request A, AAAA, MX, NS and TXT records.",
                        "A/AAAA addresses, MX mail hosts, NS servers, SPF text records", "dns",
                        None),
            MissionStep("Subdomains — what else exists?", "Open Subdomains and enumerate with the default wordlist, then try a custom list (dev, staging, api, vpn).",
                        "Any hostname that resolves to an IP", "subdomains", None),
            MissionStep("HTTP headers — how hardened is it?", "Open HTTP Headers and grade the main URL and the login subdomain, if you found one.",
                        "Grade, missing HSTS/CSP, X-Powered-By leaks", "headers",
                        None),
        ],
        real_world="In a client engagement this is the scope-confirmation pass: you now know the domain's infrastructure and can agree the in-scope hosts before any active scanning.",
        legal_note="Whois, DNS, certificate transparency and HTTP header checks are public/passive for a domain you have been asked to assess. Get authorization before active scanning (Nmap, Gobuster).",
    ),
    Mission(
        key="webserver", title="Map a web server like a pro",
        goal="From 'there is a web server on port 443' to a list of open paths, exposed files and obvious misconfigurations.",
        difficulty="Intermediate", duration="~25 min", accent="#ffb454", icon="gobuster",
        tools=["nmap", "gobuster", "nikto", "headers"],
        steps=[
            MissionStep("Nmap — confirm the web service", "Run an Nmap service scan on the target (or the built-in Port Scanner for a quick check).",
                        "Version banner on 80/443/8080, TLS/HTTP confirmation", "nmap", None),
            MissionStep("Gobuster — discover hidden content", "Run Gobuster in dir mode with common.txt and extensions php,html,txt,js. Then try vhost mode.",
                        "200/301/302/403 paths, admin panels, uploads, backups", "gobuster", None),
            MissionStep("Nikto — check for obvious misconfigurations", "Run Nikto with a time cap and tuning 123. Confirm each finding manually with curl or a browser.",
                        "Dangerous files, outdated server, missing headers", "nikto", None),
            MissionStep("Headers — grade hardening", "Grade the site's security headers and record missing CSP/HSTS.",
                        "Grade, missing headers, stack leaks", "headers", None),
        ],
        real_world="This mirrors a standard web application penetration test kickoff: enumerate content, check configuration, verify by hand, and write findings with evidence.",
        legal_note="Active scanning (Nmap, Gobuster, Nikto) against a real site requires written authorization. Practice on testphp.vulnweb.com or your own lab (DVWA, Juice Shop).",
    ),
    Mission(
        key="password", title="Audit weak passwords safely",
        goal="Understand the difference between online brute force and offline cracking, and produce a password-policy finding.",
        difficulty="Intermediate", duration="~20 min", accent="#a855f7", icon="hydra",
        tools=["passwords", "hydra", "hashcat"],
        steps=[
            MissionStep("Password Lab — what makes a password weak?", "Analyse 'password', 'P@ssw0rd1' and a long random passphrase. Compare the verdicts and reasons.",
                        "Entropy values, common-list hit, verdicts", "passwords", None),
            MissionStep("Hydra — online attempts (lab only)", "Against your own lab VM, try a tiny username/password list on a service (e.g. SSH on Metasploitable). Use -f and low threads.",
                        "Whether default credentials succeed; lockout behaviour", "hydra", None),
            MissionStep("Hashcat — offline cracking (CTF/lab)", "Take a hash from your lab or a CTF, identify the mode (32 hex = -m 0 MD5, 64 hex = -m 1400 SHA-256, 1000 NTLM), and run dictionary mode.",
                        "Cracked password, time taken, why slower for bcrypt", "hashcat", None),
        ],
        real_world="Password audits normally end in policy advice: minimum length, MFA, banning common passwords, and detecting online brute force with lockouts and monitoring.",
        legal_note="Hydra sends real login attempts — only use it on systems you own or have written permission to test. Hashcat is offline and legal on hashes you legitimately possess (e.g. from your own lab or a CTF).",
    ),
    Mission(
        key="ctf-web", title="Crack a deliberately vulnerable web app",
        goal="A structured walkthrough of a classic training target (DVWA / Juice Shop / testphp.vulnweb.com) from enumeration to injection testing.",
        difficulty="Advanced", duration="~40 min", accent="#ff5d73", icon="rocket",
        tools=["nmap", "gobuster", "sqlmap", "passwords"],
        steps=[
            MissionStep("Inventory the target", "Port scan the lab target and confirm the web service and any additional ports.",
                        "Open ports, framework banner (e.g. Apache/PHP version)", "scan", None),
            MissionStep("Find the attack surface", "Gobuster dir mode with common.txt and extensions. Look for /login, /admin, /uploads, /api.",
                        "Hidden directories, login pages, backup files", "gobuster", None),
            MissionStep("Test an injection point", "On testphp.vulnweb.com, run SQLMap with --batch and low level/risk against the artist parameter. Confirm it reports an injectable parameter.",
                        "Injection type (boolean-based, error-based), DBMS", "sqlmap",
                        "sqlmap -u 'http://testphp.vulnweb.com/artists.php?artist=1' --batch --level 1 --risk 1"),
            MissionStep("Try the credentials you found", "If SQLMap or the app reveals users, test the top-10 password list against the login form (lab only).",
                        "Whether default/weak credentials work, lockout messages", "hydra", None),
            MissionStep("Explain the weakness", "Use the Password Lab to show why the discovered password is weak and what policy would prevent it.",
                        "Entropy, verdict, remediation advice", "passwords", None),
        ],
        real_world="CTF-style labs are the safest way to practise the full loop — enumerate, discover, exploit with care, and explain the root cause.",
        legal_note="Only run SQLMap and Hydra against training targets explicitly designed for it (DVWA, Juice Shop, testphp.vulnweb.com) or systems you own. These actions against real sites without permission are illegal.",
    ),
]


# ---------------------------------------------------------------------------
# Lookup helpers
# ---------------------------------------------------------------------------

LESSON_BY_KEY: Dict[str, Lesson] = {lesson.key: lesson for lesson in LESSONS}


def get_lesson(key: str) -> Optional[Lesson]:
    return LESSON_BY_KEY.get(key)


def get_mission(key: str) -> Optional[Mission]:
    for mission in MISSIONS:
        if mission.key == key:
            return mission
    return None


def search_lessons(query: str, only: str = "all") -> List[Lesson]:
    """Filter lessons by free text and an optional filter.

    ``only`` is one of: ``all``, ``beginners``, ``tools``, ``builtin``,
    ``intermediate``, ``advanced``.
    """
    q = (query or "").strip().lower()
    results = []
    for lesson in LESSONS:
        if only == "beginners" and lesson.difficulty != "Beginner":
            continue
        if only == "intermediate" and lesson.difficulty != "Intermediate":
            continue
        if only == "advanced" and lesson.difficulty != "Advanced":
            continue
        if only == "tools" and lesson.binary is None:
            continue
        if only == "builtin" and lesson.binary is not None:
            continue
        if q and q not in lesson.keywords:
            continue
        results.append(lesson)
    return results


def lesson_for_page(page_key: str) -> Optional[Lesson]:
    for lesson in LESSONS:
        if lesson.page_key == page_key:
            return lesson
    return None
