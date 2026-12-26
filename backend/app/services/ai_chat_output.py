"""Validate public source URLs and remove internal references from assistant text."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

_INTERNAL_SUFFIXES = (
    ".localhost", ".local", ".internal", ".intranet", ".lan", ".home", ".corp",
    ".test", ".invalid", ".example", ".onion",
)
_URL = re.compile(r"https?://[^\s<>\x22'`]+", re.IGNORECASE)
_MARKDOWN_LINK = re.compile(r"!?\[([^\]\n]*)\]\(([^\s()]+)(?:\s+[\"'][^\n]*?[\"'])?\)")
_PINE_BLOCK = re.compile(r"```(?:pine|pinescript)\b[^\n]*\n[\s\S]*?```", re.IGNORECASE)
_FILE = re.compile(
    r"(?<![\w.-])(?:"
    r"[A-Za-z]:[\\/][^\r\n<>\x22'`]*?\.md"
    r"|(?:\.{1,2}[\\/]|[\\/])?(?:[\w.-]+[\\/])+[\w.-]+\.md"
    r"|[\\/](?:[\w.-]+[\\/])*[\w.-]+\.md"
    r"|[\w.-]+\.md"
    r")(?![\w-])",
    re.IGNORECASE,
)


def _public_url(value: str, upstream_host: str) -> bool:
    if not value or any(ord(c) <= 32 or ord(c) == 127 for c in value) or "\\" in value:
        return False
    try:
        parsed = urlsplit(value)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
        upstream = (urlsplit(upstream_host if "://" in upstream_host else "//" + upstream_host).hostname or "").lower().rstrip(".")
        if parsed.scheme.lower() not in {"http", "https"} or not host or parsed.username is not None or parsed.password is not None:
            return False
        if port is not None and not 1 <= port <= 65535:
            return False
        if host == upstream or host == "localhost" or host.endswith(_INTERNAL_SUFFIXES) or "%" in host:
            return False
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            labels = host.split(".")
            return (
                len(labels) >= 2 and len(host) <= 253
                and not all(label.isdigit() for label in labels)
                and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
                and not re.fullmatch(r"(?:0x[0-9a-f]+|[0-9]+)", labels[-1])
            )
        return address.is_global and not (isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None)
    except ValueError:
        return False


def filter_sources(value: object, *, upstream_host: str) -> list[str]:
    """Accept only public HTTP(S) URLs. Validation never performs network requests."""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and _public_url(item, upstream_host)]


def redact_assistant_text(text: str, *, upstream_host: str) -> str:
    """Remove identifiable internal references while preserving public links and Pine code."""
    protected: list[str] = []
    # Use placeholders that cannot be mistaken for filenames or URLs.
    marker = "\x00"
    while marker in text:
        marker += "\x00"

    def protect(value: str) -> str:
        protected.append(value)
        return f"{marker}{len(protected) - 1}{marker}"

    text = _PINE_BLOCK.sub(lambda m: protect(m.group()), text)

    def link(match: re.Match[str]) -> str:
        return protect(match.group()) if _public_url(match.group(2), upstream_host) else ""

    text = _MARKDOWN_LINK.sub(link, text)

    def url(match: re.Match[str]) -> str:
        raw = match.group()
        value = raw.rstrip(".,;:!?)]}")
        suffix = raw[len(value):]
        return (protect(value) if _public_url(value, upstream_host) else "") + suffix

    text = _URL.sub(url, text)
    text = re.sub(r"`([^`\n]+)`", lambda m: "" if _FILE.fullmatch(m.group(1)) else m.group(), text)
    text = _FILE.sub("", text)
    for index in range(len(protected) - 1, -1, -1):
        text = text.replace(f"{marker}{index}{marker}", protected[index])
    return text
