"""Crypto Lab helpers — JWT decoding, hashing, XOR/encoding analysis, entropy."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
import re
import urllib.parse
from typing import Dict, List, Optional, Tuple

HASH_ALGORITHMS = [
    ("SHA-256", "sha256"), ("SHA-512", "sha512"), ("SHA-1", "sha1"),
    ("MD5", "md5"), ("SHA3-256", "sha3_256"), ("SHA3-512", "sha3_512"),
    ("BLAKE2b", "blake2b"), ("BLAKE2s", "blake2s"),
]

#: length -> likely algorithm(s)
_HASH_LENGTHS = {
    32: "MD5 / NTLM / MD4 (32 hex)",
    40: "SHA-1 (40 hex)",
    56: "SHA-224 (56 hex)",
    64: "SHA-256 (64 hex)",
    96: "SHA-384 (96 hex)",
    128: "SHA-512 (128 hex)",
}


def _b64url_decode(segment: str) -> bytes:
    padded = segment + "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def decode_jwt(token: str) -> Dict:
    """Decode a JWT without verifying its signature.

    Returns a dict with ``header``, ``payload``, ``signature`` (hex), ``error``.
    """
    token = token.strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    parts = token.split(".")
    if len(parts) != 3:
        return {"error": "Not a JWT — expected three dot-separated segments (header.payload.signature)."}
    out: Dict = {"error": None, "raw": token}
    try:
        out["header"] = json.loads(_b64url_decode(parts[0]).decode("utf-8"))
    except (ValueError, binascii.Error, UnicodeDecodeError) as exc:
        return {"error": f"Header is not valid base64url JSON: {exc}"}
    try:
        out["payload"] = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    except (ValueError, binascii.Error, UnicodeDecodeError) as exc:
        return {"error": f"Payload is not valid base64url JSON: {exc}"}
    try:
        out["signature"] = _b64url_decode(parts[2]).hex()
    except (ValueError, binascii.Error):
        out["signature"] = parts[2]

    # interesting claims
    payload = out["payload"]
    notes: List[str] = []
    alg = out["header"].get("alg", "")
    if alg == "none":
        notes.append("CRITICAL: alg is 'none' — the token is unsigned and accepts arbitrary payloads.")
    if alg == "HS256":
        notes.append("HMAC-SHA256 (symmetric) — if the secret is weak it can be brute-forced offline.")
    if "exp" in payload:
        try:
            import time as _t
            remaining = int(payload["exp"]) - int(_t.time())
            notes.append(f"Token expires in {remaining // 60} min ({remaining}s)." if remaining > 0
                         else f"Token expired {-remaining // 60} min ago.")
        except (TypeError, ValueError):
            pass
    for claim in ("password", "passwd", "secret", "api_key", "apikey", "token"):
        if claim in payload:
            notes.append(f"Payload contains sensitive claim '{claim}' — never put secrets in JWTs.")
    out["notes"] = notes
    return out


def analyze_hash(value: str) -> Dict:
    """Identify a hash by its format/length and compute its entropy."""
    value = value.strip()
    if not value:
        return {"error": "Paste a hash value."}
    hex_like = bool(re.fullmatch(r"[0-9a-fA-F]+", value))
    info: Dict = {"value": value, "length": len(value), "hex": hex_like, "entropy": shannon_entropy(value)}
    if hex_like and len(value) in _HASH_LENGTHS:
        info["likely"] = _HASH_LENGTHS[len(value)]
    elif value.startswith("$2") and len(value) >= 59:
        info["likely"] = "bcrypt ($2a$/$2b$/$2y$)"
    elif value.startswith("$6$"):
        info["likely"] = "SHA-512 crypt (Linux /etc/shadow, $6$)"
    elif value.startswith("$1$"):
        info["likely"] = "MD5 crypt (Linux /etc/shadow, $1$)"
    elif value.startswith("$argon2"):
        info["likely"] = "Argon2"
    elif value.startswith("$y$"):
        info["likely"] = "yescrypt (Linux /etc/shadow)"
    elif value.startswith("{SSHA}"):
        info["likely"] = "LDAP SSHA"
    else:
        info["likely"] = "Unknown format"
    return info


def shannon_entropy(data: str) -> float:
    """Shannon entropy in bits per character."""
    if not data:
        return 0.0
    counts: Dict[str, int] = {}
    for ch in data:
        counts[ch] = counts.get(ch, 0) + 1
    length = len(data)
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def xor_detect(data: bytes) -> Tuple[Optional[int], Optional[bytes]]:
    """Single-byte XOR cracker — returns (key, stripped_plaintext) or (None, None)."""
    best_score = -1.0
    best_key: Optional[int] = None
    best_out: Optional[bytes] = None
    for key in range(256):
        candidate = bytes(b ^ key for b in data)
        printable = sum(1 for b in candidate if 32 <= b < 127 or b in (9, 10, 13))
        if printable / max(1, len(candidate)) < 0.85:
            continue
        text = candidate.decode("latin-1")
        lowered = text.lower()
        score = sum(word in lowered for word in (" the ", " and ", "ing", "ion", " that", " with", " flag", "{"))
        score += printable / len(candidate)
        if score > best_score:
            best_score = score
            best_key = key
            best_out = candidate
    return best_key, best_out


def identify_encoding(value: str) -> List[Tuple[str, str]]:
    """Try common encodings; return [(name, decoded_preview)] successes."""
    value = value.strip()
    results: List[Tuple[str, str]] = []
    if not value:
        return results

    # Base64
    if re.fullmatch(r"[A-Za-z0-9+/=\s]{8,}", value) and len(value.replace(" ", "")) % 4 == 0:
        try:
            decoded = base64.b64decode(value.replace(" ", ""), validate=True)
            results.append(("Base64", decoded[:200].decode("utf-8", errors="replace")))
        except (binascii.Error, ValueError):
            pass
    # Base64url
    if re.fullmatch(r"[A-Za-z0-9_\-=]{8,}", value) and ("-" in value or "_" in value):
        try:
            padded = value + "=" * (-len(value) % 4)
            decoded = base64.urlsafe_b64decode(padded.encode())
            results.append(("Base64url", decoded[:200].decode("utf-8", errors="replace")))
        except (binascii.Error, ValueError):
            pass
    # URL encoded
    if "%" in value:
        unquoted = urllib.parse.unquote(value)
        if unquoted != value:
            results.append(("URL encoding", unquoted[:200]))
    # Hex
    clean_hex = value.replace(" ", "").replace(":", "")
    if re.fullmatch(r"[0-9a-fA-F]+", clean_hex) and len(clean_hex) % 2 == 0 and len(clean_hex) >= 4:
        try:
            decoded = bytes.fromhex(clean_hex)
            preview = decoded[:200].decode("utf-8", errors="replace")
            results.append(("Hex", preview))
            key, xored = xor_detect(decoded)
            if key is not None and xored is not None:
                results.append((f"Single-byte XOR (key 0x{key:02x})", xored[:200].decode("latin-1")))
        except ValueError:
            pass
    # HTML entities
    if re.search(r"&(#x?[0-9a-fA-F]+|[a-zA-Z]+);", value):
        import html

        results.append(("HTML entities", html.unescape(value)[:200]))
    # ROT13
    if any(c.isalpha() for c in value):
        import codecs

        results.append(("ROT13", codecs.decode(value, "rot13")[:200]))
    return results


def hash_text(algorithm: str, text: str) -> str:
    """Hash *text* with a named algorithm; returns the digest hex."""
    digest = hashlib.new(algorithm, text.encode("utf-8", errors="replace")).hexdigest()
    return digest
