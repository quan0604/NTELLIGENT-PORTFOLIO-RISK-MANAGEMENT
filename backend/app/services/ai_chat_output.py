"""Validate public source URLs and remove internal references from assistant text."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

_INTERNAL_SUFFIXES = (
    ".localhost", ".local", ".internal", ".intranet", ".lan", ".home", ".corp",
    ".test", ".invalid", ".example", ".onion",
)
_URL = re.compile(r"https?://(?:(?!https?://)[^\s<>\x22'`])+", re.IGNORECASE)
_FILE_URI = re.compile(r"file://[^\s<>\x22'`]+", re.IGNORECASE)
_MARKDOWN_LINK = re.compile(r"!?\[([^\]\n]*)\]\(([^\s()]+)(?:\s+[\"'][^\n]*?[\"'])?\)")
_CODE_BLOCK = re.compile(r"(```[a-zA-Z0-9_+-]+[^\S\n]*\r?\n)([\s\S]*?)(```)")
_QUOTED_FILE = re.compile(r"""(["'])([\w-]+\.md)\1""", re.IGNORECASE)
_INTERNAL_NAMES = frozenset({"skill.md", "readme.md", "agents.md", "instructions.md", "claude.md"})
_ABS_PATH = re.compile(
    r"(?<![\w:/])(?:[A-Za-z]:[\\/]|/(?!/))"
    r"(?:[\w.-]+(?:[ \t]+[\w.-]+)*[\\/])+"
    r"[\w.-]+(?:[ \t]+[\w.-]+)*?\.[a-zA-Z0-9]{1,10}(?=$|[\s.,;:!?)'\"\x60])"
)
_FILE = re.compile(
    r"(?<![\w.-])(?:"
    r"[A-Za-z]:[\\/][^\r\n<>\x22'`]*?\.md"
    r"|(?:\.{1,2}[\\/]|[\\/])?(?:[\w.-]+[\\/])+[\w.-]+\.md"
    r"|[\\/](?:[\w.-]+[\\/])*[\w.-]+\.md"
    r"|[\w.-]+\.md"
    r")(?![\w-])",
    re.IGNORECASE,
)
_INTERNAL_PATH = re.compile(
    r"(?<![\w:/])(?:[A-Za-z]:[\\/][^\s<>\x22'`]+"
    r"|/(?:srv|home|root|app|etc|var|opt|usr|workspace|workspaces|mnt|tmp|Users)/[^\s<>\x22'`]+"
    r"|/(?:[\w.-]+/)+[\w.-]+"
    r"|(?:\.{1,2}[\\/]|(?:skills|references|internal)[\\/])[\w./\\-]+)",
    re.IGNORECASE,
)


def _public_url(value: str, upstream_host: str) -> bool:
    if not value or any(ord(c) <= 32 or ord(c) == 127 for c in value) or "\\" in value:
        return False
    if re.search(r"https?://", value.split("://", 1)[-1], re.IGNORECASE):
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
        return address.is_global and not address.is_multicast and not (
            isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None
        )
    except ValueError:
        return False


def filter_sources(value: object, *, upstream_host: str) -> list[str]:
    """Accept only public HTTP(S) URLs. Validation never performs network requests."""
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and _public_url(item, upstream_host)]


def redact_assistant_text(text: str, *, upstream_host: str, _code_context: bool = False) -> str:
    """Remove identifiable internal references while preserving public links and Pine code."""
    protected: list[str] = []
    # Use placeholders that cannot be mistaken for filenames or URLs.
    marker = "\x00"
    while marker in text:
        marker += "\x00"

    def protect(value: str) -> str:
        protected.append(value)
        return f"{marker}{len(protected) - 1}{marker}"

    if not _code_context:
        text = _CODE_BLOCK.sub(
            lambda m: protect(m.group(1) + redact_assistant_text(
                m.group(2), upstream_host=upstream_host, _code_context=True
            ) + m.group(3)),
            text,
        )
    else:
        text = _QUOTED_FILE.sub(
            lambda m: protect(m.group()) if m.group(2).lower() not in _INTERNAL_NAMES else m.group(),
            text,
        )

    def link(match: re.Match[str]) -> str:
        if re.fullmatch(r"#[\w-]+", match.group(2)):
            label = redact_assistant_text(match.group(1), upstream_host=upstream_host)
            return match.group().replace(match.group(1), label, 1)
        return protect(match.group()) if _public_url(match.group(2), upstream_host) else ""

    text = _MARKDOWN_LINK.sub(link, text)
    text = _FILE_URI.sub("", text)

    def url(match: re.Match[str]) -> str:
        raw = match.group()
        value = raw.rstrip(".,;:!?")
        while value and value[-1] in ")]}" and value.count(value[-1]) > value.count({")": "(", "]": "[", "}": "{"}[value[-1]]):
            value = value[:-1].rstrip(".,;:!?")
        suffix = raw[len(value):]
        return (protect(value) if _public_url(value, upstream_host) else "") + suffix

    text = _URL.sub(url, text)
    text = re.sub(r"`([^`\n]+)`", lambda m: "" if _FILE.fullmatch(m.group(1)) else m.group(), text)
    text = _ABS_PATH.sub("", text)
    text = _FILE.sub(
        lambda m: m.group() if _code_context and m.group().lower() not in _INTERNAL_NAMES
        and not any(char in m.group() for char in "/\\:") else "",
        text,
    )
    text = _INTERNAL_PATH.sub(lambda m: m.group()[len(m.group().rstrip(".,;:!?)")):], text)
    for index in range(len(protected) - 1, -1, -1):
        text = text.replace(f"{marker}{index}{marker}", protected[index])
    return text


_SAFE_TAIL_CHARS = 64
_REF_TRIGGER = re.compile(r"[:/\\\[\]`]")
_MD_SUFFIX = re.compile(r"\.md(?![\w-])", re.IGNORECASE)
_URL_PREFIX_BACKOFF = re.compile(r"(?:https?|file|[A-Za-z])$", re.IGNORECASE)
_PATH_PREFIX_BACKOFF = re.compile(r"(?:skills|references|internal|\.\.|\.)$", re.IGNORECASE)


def _find_ref_trigger(text: str, *, final: bool) -> tuple[int, int] | None:
    """Return (backoff_start, trigger_pos) for the first real reference trigger, if any."""
    for match in _REF_TRIGGER.finditer(text):
        pos = match.start()
        ch = match.group()
        if ch == ":":
            nxt = text[pos + 1:pos + 2]
            if not nxt:
                if final:
                    continue
                return (max(0, pos - 5), pos)
            if nxt not in "/\\":
                continue
            prefix = text[:pos]
            word = _URL_PREFIX_BACKOFF.search(prefix)
            return (word.start() if word else pos, pos)
        prefix = text[:pos]
        if ch in "/\\":
            word = _PATH_PREFIX_BACKOFF.search(prefix)
            return (word.start() if word else pos, pos)
        if ch == "[":
            return (pos - 1 if prefix.endswith("!") else pos, pos)
        return (pos, pos)
    return None


def _safe_flush_prefix_end(text: str, *, final: bool, code_context: bool = False) -> int:
    """Return index up to which text[:index] holds plain text with no reference candidate."""
    _ = code_context
    found = _find_ref_trigger(text, final=final)
    md = _MD_SUFFIX.search(text)
    if found is None and md is None:
        return len(text) if final else max(0, len(text) - _SAFE_TAIL_CHARS)

    limit = len(text)
    if found is not None:
        limit = min(limit, found[0])
    if md is not None:
        limit = min(limit, max(0, md.start() - _SAFE_TAIL_CHARS))
    return limit


class AssistantDeltaFilter:
    """Buffer incomplete references while releasing ordinary text as it arrives."""

    _MAX_PENDING_BYTES = 1024

    def __init__(self, upstream_host: str):
        self.upstream_host = upstream_host
        self.reset()

    def reset(self) -> None:
        self._pending = ""
        self._code = False
        self._discard = ""

    def feed(self, text: str) -> str:
        self._pending += text
        return self._drain(final=False)

    def finish(self) -> str:
        result = self._drain(final=True)
        self.reset()
        return result

    def _drain(self, *, final: bool) -> str:
        output: list[str] = []
        while self._pending:
            text = self._pending
            if self._discard:
                end = re.search(r"[\s]" if self._discard == "token" else r"[\n)]", text)
                if not end:
                    self._pending = ""
                    break
                self._pending = text[end.start():]
                if self._discard == "delimited" and self._pending.startswith(")"):
                    self._pending = self._pending[1:]
                self._discard = ""
                continue
            if text[0].isspace():
                output.append(text[0])
                self._pending = text[1:]
                continue
            if not final and len(text) < 3 and not text.strip("`"):
                break
            if text.startswith("```"):
                if self._code:
                    output.append("```")
                    self._pending = text[3:]
                    self._code = False
                    continue
                opener = re.match(r"```([a-zA-Z0-9_+-]+)[^\S\n]*\r?\n", text)
                if opener:
                    output.append(opener.group())
                    self._pending = text[opener.end():]
                    self._code = True
                    continue
                if "\n" not in text and not final and len(text.encode("utf-8")) <= self._MAX_PENDING_BYTES:
                    break
            # Markdown links and inline code may contain spaces.
            end: int | None = None
            delimited = False
            if text.startswith(("[", "![")):
                close = text.find("]")
                if close < 0:
                    delimited = True
                elif close + 1 == len(text) and not final:
                    delimited = True
                elif text[close + 1:close + 2] == "(":
                    closing = text.find(")", close + 2)
                    if closing < 0:
                        delimited = True
                    else:
                        end = closing + 1
            elif text.startswith("`") and not text.startswith("```"):
                closing = text.find("`", 1)
                if closing < 0:
                    delimited = True
                else:
                    end = closing + 1
            if end is None and not delimited:
                space = re.search(r"\s", text)
                end = space.start() if space else None
                # Absolute paths can contain spaces in directory names.
                if re.match(r"^[(']*(?:[A-Za-z]:[\\/]|/(?!/))", text) and space and not re.search(
                    r"\.[a-zA-Z0-9]{1,10}[.,;:!?)'`]*$", text[:space.start()], re.IGNORECASE
                ):
                    newline = text.find("\n")
                    end = newline if newline >= 0 else None
                    delimited = end is None
            if delimited and "\n" in text:
                end = text.index("\n")
                delimited = False
            if end is None:
                if len(text.encode("utf-8")) > self._MAX_PENDING_BYTES:
                    split = _safe_flush_prefix_end(text, final=final, code_context=self._code)
                    if split > 0:
                        output.append(text[:split])
                        self._pending = text[split:]
                        continue
                    md = _MD_SUFFIX.search(text)
                    found = _find_ref_trigger(text, final=final)
                    if (
                        not delimited
                        and md is not None
                        and md.end() < len(text)
                        and (found is None or found[0] >= md.end())
                        and len(text[:md.end()].encode("utf-8")) <= self._MAX_PENDING_BYTES
                    ):
                        output.append(redact_assistant_text(text[:md.end()], upstream_host=self.upstream_host, _code_context=self._code))
                        self._pending = text[md.end():]
                        continue
                    self._pending = text
                    self._discard = "delimited" if delimited else "token"
                    continue
                if not final:
                    break
                end = len(text)
            unit = text[:end]
            if len(unit.encode("utf-8")) <= self._MAX_PENDING_BYTES:
                output.append(redact_assistant_text(unit, upstream_host=self.upstream_host, _code_context=self._code))
            else:
                split = _safe_flush_prefix_end(unit, final=True, code_context=self._code)
                if split == len(unit):
                    output.append(unit)
                elif split > 0:
                    output.append(unit[:split])
                    self._pending = text[split:]
                    continue
            self._pending = text[end:]
        return "".join(output)
