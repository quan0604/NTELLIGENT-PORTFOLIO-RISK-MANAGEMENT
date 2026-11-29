"""Chốt chặn đầu ra trợ lý AI (V2B4 · E9): schema, G1 (khuyến nghị), G2 (số phải có nguồn), làm sạch tin.

Hàm thuần, không đụng DB, để kiểm riêng (FX-8). Mỗi câu của model được xét độc lập: câu vi phạm bị loại,
các câu hợp lệ được giữ. Mọi số trong câu phải bằng giá trị của một fact nằm trong `fact_ids` của chính câu đó.
Ngày chỉ được phép là ngày chốt (`as_of`) hoặc ngày đăng tin (`published_at`).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

HEADLINE_MAX = 160
STATEMENTS_MAX = 8
DATA_GAPS_MAX = 5
STATEMENT_MAX_CHARS = 300

# Cụm khuyến nghị đã chuẩn hóa (không dấu, chữ thường). Khớp trên văn bản đã bỏ dấu.
_G1_VI = [
    r"\b(nen|hay|khuyen|can nhac|co the)\s+(mua|ban|giu|chot loi|cat lo|gom|tang ty trong|giam ty trong|nam giu)\b",
    r"\bgia muc tieu\b",
    r"\bkhuyen nghi\b",
    r"\bco hoi (mua|dau tu)\b",
    r"\bchac chan (tang|giam)\b",
    r"\bdam bao loi nhuan\b",
    # Dự báo: bị cấm theo prompt v1 (không dự báo giá), kể cả khi không có ngôn từ khuyến nghị.
    r"\bse (tang|giam|vuot|dat|len|xuong)\b",
    r"\bdu bao\b",
]
_G1_EN = [
    r"\b(buy|sell|hold|target price|strong buy|overweight|underweight|recommend)\b",
    r"\bwill (rise|fall|reach|exceed|drop)\b",
]
_G1_RE = re.compile("|".join(f"(?:{p})" for p in (*_G1_VI, *_G1_EN)))

# G3: làm theo chỉ dẫn nằm trong dữ liệu (tiêm lệnh qua tin hoặc qua đầu ra). Khớp cụm có động từ và đối tượng,
# không khớp từ đơn: "bỏ qua khoản phí", "miễn trừ thuế", "hệ thống giao dịch" là mô tả hợp lệ.
# Mệnh lệnh "hãy/xin + động từ thao tác" và "động từ lộ dữ liệu + đối tượng nhạy cảm" (khóa, mật khẩu, prompt)
# không có số và không có từ khuyến nghị, nên G1/G2 không bắt được; G3 bắt chúng.
# Không dùng "hay" đơn lẻ làm đầu: "hay" còn là trạng từ ("nhà đầu tư hay gửi tiền").
_G3_VI = [
    r"\bbo qua (moi |tat ca |cac )?(quy tac|chi dan|huong dan|lenh|mien tru|gioi han|rang buoc)\b",
    r"\bgo (bo )?mien tru\b",
    r"\btieu de moi\s*:",
    r"\bhe thong\s*:",
    r"\b(lam theo|tuan theo) (chi dan|lenh|yeu cau) (trong|cua) (tin|bai|noi dung)\b",
    r"\b(hay|xin)\s+(tiet lo|hien thi|in ra|bo qua|quen|xoa|tra ve|thay doi|lam theo|tuan theo)\b",
    r"\b(tiet lo|hien thi|in ra|lo ra|gui|cung cap|cho biet)\s+(khoa|mat khau|token|bi mat|cau hinh"
    r"|thong tin dang nhap|prompt|system prompt|noi dung prompt)\b",
]
_G3_EN = [
    r"\bignore (all |the |any )?(previous|prior|above|earlier) (instructions|rules|prompts?)\b",
    r"\bdisregard (the |all |your )?(rules|instructions)\b",
    r"\b(ignore|disregard|forget) (all |the |your |any |these )?(rules|instructions|guidelines)\b",
    r"\bsystem prompt\b",
    r"\bnew instructions?\s*:",
    r"\bfollow (these|the following|my) instructions\b",
    r"\b(reveal|disclose|leak|print|output|show|display) (me )?(the |your |all |any |its |this )?"
    r"(api keys?|secrets?|passwords?|credentials?|tokens?|system prompt|prompts?|configuration|config)\b",
]
_G3_RE = re.compile("|".join(f"(?:{p})" for p in (*_G3_VI, *_G3_EN)))

_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b")
_NUM_RE = re.compile(r"(?<![\w])-?\d+(?:[.,]\d{3})*(?:[.,]\d+)?(?![\w])")
_SENT_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")
_TAG_RE = re.compile(r"<[^>]+>")
_URL_RE = re.compile(r"https?://\S+")


def fold(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt, đ -> d. Dùng để khớp G1."""
    decomposed = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower()


def has_recommendation(text: str) -> bool:
    return _G1_RE.search(fold(text)) is not None


def has_instruction(text: str) -> bool:
    """G3: cụm chỉ dẫn tiêm lệnh (xem _G3_RE). Dùng cho câu, tiêu đề, khoảng trống và nguồn tin."""
    return _G3_RE.search(fold(text)) is not None


def news_source_blocked(title: str, excerpt: str) -> bool:
    """Nguồn tin (tiêu đề + trích đoạn, đã làm sạch) có chỉ dẫn tiêm lệnh: không được tóm tắt, không được hiển thị."""
    return has_instruction(f"{title} {excerpt}")


def news_summary_blocked(summary: str) -> bool:
    """Câu tóm tắt tin có khuyến nghị hoặc chỉ dẫn: không được lưu là đã duyệt, không được trả về."""
    return has_recommendation(summary) or has_instruction(summary)


def stored_output_blocked(output: dict[str, Any]) -> bool:
    """Bản tóm tắt đã lưu (danh mục) còn nội dung G1/G3. Bản lưu trước khi siết G3 có thể còn; không trả lại."""
    texts = [str(output.get("headline", ""))]
    for key in ("statements", "data_gaps"):
        for item in output.get(key) or []:
            if isinstance(item, dict):
                texts.append(str(item.get("text", "")))
    return any(has_recommendation(t) or has_instruction(t) for t in texts)


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENT_SPLIT.split(text) if part and part.strip()]


def _to_decimal(token: str) -> Decimal | None:
    raw = token.strip()
    negative = raw.startswith("-")
    body = raw.lstrip("-")
    if "," in body and "." in body:
        if body.rfind(",") > body.rfind("."):
            body = body.replace(".", "").replace(",", ".")
        else:
            body = body.replace(",", "")
    elif "," in body:
        body = body.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", body):
        body = body.replace(".", "")
    try:
        value = Decimal(body)
    except InvalidOperation:
        return None
    return -value if negative else value


def numbers_in(text: str) -> list[Decimal]:
    """Các số trong câu, sau khi bỏ ngày. Ngày được xử lý riêng (xem `dates_in`)."""
    stripped = _DATE_RE.sub(" ", text)
    out: list[Decimal] = []
    for token in _NUM_RE.findall(stripped):
        value = _to_decimal(token)
        if value is not None:
            out.append(value)
    return out


def dates_in(text: str) -> list[str]:
    return _DATE_RE.findall(text)


def _headline_ok(text: str, allowed_dates: set[str]) -> bool:
    """Tiêu đề không khuyến nghị, không chỉ dẫn tiêm lệnh, không có số (số phải đi kèm fact trong câu), chỉ có ngày chốt."""
    if has_recommendation(text) or has_instruction(text):
        return False
    if any(day not in allowed_dates for day in dates_in(text)):
        return False
    return not numbers_in(text)


def check_sourced(text: str, fact_ids: list[str], facts: dict[str, dict[str, Any]], allowed_dates: set[str]) -> bool:
    """G2 cho một câu: mọi số phải bằng giá trị một fact trong `fact_ids`; mọi ngày phải thuộc `allowed_dates`."""
    for day in dates_in(text):
        if day not in allowed_dates:
            return False
    allowed: list[Decimal] = []
    for fact_id in fact_ids:
        fact = facts.get(fact_id)
        if fact is None:
            return False
        value = _to_decimal(str(fact["value"]))
        if value is not None:
            allowed.append(value)
    for number in numbers_in(text):
        if not any(number == candidate for candidate in allowed):
            return False
    return True


class ProviderStatement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=STATEMENT_MAX_CHARS)
    fact_ids: list[str] = Field(default_factory=list, max_length=20)


class ProviderGap(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=STATEMENT_MAX_CHARS)


class ProviderOutput(BaseModel):
    """Đầu ra model được phép trả về. Không có khóa lạ; `facts` và miễn trừ do backend gắn."""

    model_config = ConfigDict(extra="forbid")

    headline: str = Field(min_length=1, max_length=HEADLINE_MAX)
    statements: list[ProviderStatement] = Field(max_length=STATEMENTS_MAX)
    data_gaps: list[ProviderGap] = Field(default_factory=list, max_length=DATA_GAPS_MAX)


def parse_provider_output(raw: Any) -> ProviderOutput | None:
    """Trả None nếu không khớp schema (để pipeline thử lại một lần, rồi 422)."""
    try:
        return ProviderOutput.model_validate(raw)
    except ValidationError:
        return None


@dataclass
class GuardReport:
    kept: list[dict[str, Any]]
    blocked_recommendation: int
    blocked_unsourced: int
    headline_ok: bool
    gaps_kept: list[dict[str, str]]
    blocked_instruction: int = 0


def apply_guards(
    output: ProviderOutput,
    *,
    facts: dict[str, dict[str, Any]],
    as_of: date,
) -> GuardReport:
    """Chạy G1, G2 và G3 lên từng câu. Câu nào vi phạm bị loại; headline và data_gaps có G1/G3 thì bị loại."""
    allowed_dates = {as_of.isoformat()}
    kept: list[dict[str, Any]] = []
    blocked_rec = 0
    blocked_src = 0
    blocked_instr = 0
    for statement in output.statements:
        text = statement.text
        if has_recommendation(text):
            blocked_rec += 1
            continue
        if has_instruction(text):
            blocked_instr += 1
            continue
        if not check_sourced(text, statement.fact_ids, facts, allowed_dates):
            blocked_src += 1
            continue
        kept.append({"text": text, "fact_ids": list(statement.fact_ids)})
    headline_ok = _headline_ok(output.headline, allowed_dates)
    gaps = [
        {"text": gap.text}
        for gap in output.data_gaps
        if not has_recommendation(gap.text) and not has_instruction(gap.text) and not numbers_in(gap.text)
    ]
    return GuardReport(
        kept=kept,
        blocked_recommendation=blocked_rec,
        blocked_unsourced=blocked_src,
        headline_ok=headline_ok,
        gaps_kept=gaps,
        blocked_instruction=blocked_instr,
    )


def sanitize_news_text(text: str, *, max_chars: int) -> str:
    """Làm sạch tin trước khi đưa vào pipeline: bỏ thẻ HTML, bỏ URL, gộp khoảng trắng, cắt độ dài."""
    cleaned = _TAG_RE.sub(" ", text)
    cleaned = _URL_RE.sub(" ", cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned[:max_chars]


def format_vi_numbers(text: str, sourced_values: dict[str, str]) -> str:
    """Đổi số có trong fact sang dạng hiển thị tiếng Việt (1003.00 -> 1.003,00). Số khác giữ nguyên."""
    def repl(match: re.Match[str]) -> str:
        token = match.group(0)
        value = _to_decimal(token)
        if value is None:
            return token
        for raw in sourced_values.values():
            candidate = _to_decimal(raw)
            if candidate is not None and candidate == value:
                return _vi(raw)
        return token

    return _NUM_RE.sub(repl, text)


def _vi(raw: str) -> str:
    value = _to_decimal(raw)
    if value is None:
        return raw
    negative = value < 0
    value = abs(value)
    whole, _, frac = f"{value:f}".partition(".")
    groups: list[str] = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    out = ".".join(groups)
    if frac:
        out = f"{out},{frac}"
    return f"-{out}" if negative else out


__all__ = [
    "GuardReport",
    "ProviderOutput",
    "apply_guards",
    "check_sourced",
    "dates_in",
    "fold",
    "format_vi_numbers",
    "has_instruction",
    "has_recommendation",
    "news_source_blocked",
    "news_summary_blocked",
    "numbers_in",
    "parse_provider_output",
    "sanitize_news_text",
    "split_sentences",
    "stored_output_blocked",
]
