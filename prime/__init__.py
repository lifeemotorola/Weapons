"""Kali Forge Prime — an advanced security operations platform for Kali Linux.

Prime goes beyond single-shot tools: it is engagement-centric.

* **Engagements** — each workspace carries a scope (hosts, CIDRs, URLs,
  wildcards, exclusions) and every action is checked against that scope.
* **Auto-Recon Pipeline** — an asyncio orchestrator that chains DNS, subdomain
  enumeration, port scanning, TLS inspection and HTTP analysis across targets,
  producing structured assets and automatic findings.
* **Asset Graph** — hosts, ports, services, web endpoints and certificates in
  one explorable view.
* **Findings** — a triage board (severity, status, evidence, remediation).
* **Deep Scanner** — high-concurrency asyncio scanner with banner fingerprinting.
* **Connection Monitor** — live view of active sockets and listening services.
* **Crypto Lab** — JWT decoding, hashing, XOR/encoding analysis, entropy.
* **Reports** — client-ready HTML / Markdown / JSON reports generated from the
  workspace in one click.
"""

__version__ = "1.0.0"
__app_name__ = "Kali Forge Prime"
