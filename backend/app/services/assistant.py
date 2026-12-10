"""Trợ lý AI (V2B4 · E9): facts pack, nhà cung cấp, hạn mức, cache theo facts_sha256, phản hồi và tin.

Luồng `summarize` (đúng thứ tự, mỗi bước trả đúng mã lỗi):
1. Bật trợ lý (403 assistant_disabled) và quyền sở hữu (404) đã kiểm ở route.
2. Dựng facts pack từ CÙNG dịch vụ phân tích, không gửi PII, băm thành facts_sha256.
3. Cache: có bản ok/filtered cùng khóa (danh mục, kind, facts_sha256, prompt_version) thì trả luôn, không tốn hạn mức.
4. Hạn mức: đặt chỗ trong một lệnh SQL nguyên tử; vượt ngưỡng thì 429 ai_quota_exceeded.
5. Gọi nhà cung cấp; lỗi, từ chối hoặc hết thời gian thì 503 ai_unavailable.
6. Schema, G1, G2; lỗi thì thử lại đúng MỘT lần với ghi chú; vẫn lỗi thì 422 ai_output_rejected (không lưu).
7. Gắn facts, data_gaps và câu miễn trừ cố định do backend viết, rồi lưu cache.
"""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Protocol

import anthropic
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError
from app.db.models import AiSummary, AiUsage, Asset, Benchmark, NewsItem, Portfolio, Transaction
from app.services import ai_guard, benchmark
from app.services.reports import allocation_dict, performance_dict, risk_dict, valuation_dict

logger = logging.getLogger("app.assistant")

PROMPT_VERSION = "v2"
FACTS_VERSION = "1"
MAX_HOLDINGS_SYMBOLS = 30
MAX_FACTS = 60
DISCLAIMER = (
    "Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, "
    "không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. "
    "Hãy kiểm tra lại trước khi ra quyết định."
)
NEWS_ALLOWED_SOURCES = frozenset({"fixture", "demo-news"})
NEWS_MAX_ITEMS = 10
NEWS_TITLE_MAX = 200
NEWS_SUMMARY_MAX = 280
RETRY_NOTE = (
    "Lần trước vi phạm quy định: chỉ mô tả số liệu đã cho, không khuyến nghị mua bán giữ, "
    "mọi số phải lấy từ facts và ghi đúng fact_ids của câu đó. Trả lại đúng schema JSON."
)
SYSTEM_PROMPT = (
    "Bạn viết tóm tắt danh mục bằng tiếng Việt. Chỉ mô tả số liệu trong facts. Không khuyến nghị, không đề xuất "
    "mua, bán, giữ, không dự báo giá. Mỗi câu phải kèm fact_ids; mọi số phải lấy từ facts. Trả về JSON đúng schema: "
    '{"headline": str, "statements": [{"text": str, "fact_ids": [str]}], "data_gaps": [{"text": str}]}.'
)

_LABELS = {
    "nav": "NAV cuối kỳ",
    "cash": "Tiền mặt",
    "positions_value": "Giá trị vị thế",
    "realized_pnl": "Lãi/lỗ đã thực hiện lũy kế",
    "unrealized_pnl": "Lãi/lỗ chưa thực hiện",
    "twr": "TWR từ đầu danh mục",
    "net_cash_flow": "Dòng tiền ròng",
    "volatility": "Biến động",
    "sharpe": "Sharpe",
    "max_drawdown": "Mức sụt giảm tối đa",
    "top_weight": "Tỷ trọng lớn nhất",
    "benchmark_excess": "Chênh lệch lợi suất so với chỉ số",
    "fx_gain": "Lãi tỷ giá chưa thực hiện",
    "missing_prices": "Số mã thiếu giá",
}


class ProviderError(Exception):
    """Nhà cung cấp không dùng được (lỗi mạng, hết thời gian, thiếu khóa, từ chối)."""


@dataclass
class ProviderResult:
    output: Any
    stop_reason: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


class Provider(Protocol):
    model: str
    # True: nhận payload đã bỏ tên mã (mặc định khi thiếu thuộc tính). Chỉ stub nội bộ nhận payload đầy đủ.
    redact_identifiers: bool

    def generate(self, payload: dict[str, Any], *, note: str | None) -> ProviderResult: ...


class StubProvider:
    """Nhà cung cấp giả lập, tất định: viết một câu cho mỗi fact theo mẫu. Không gọi mạng."""

    model = "stub"
    # Stub không gửi dữ liệu ra ngoài nên nhận đúng payload nội bộ (FX-8 và nhãn mã của stub không đổi).
    redact_identifiers = False

    def generate(self, payload: dict[str, Any], *, note: str | None) -> ProviderResult:
        statements: list[dict[str, Any]] = []
        priority = {"nav": 0, "twr": 1, "top_weight": 2}
        for fact in sorted(payload["facts"], key=lambda item: priority.get(item["id"], 3)):
            if fact["value"] is None:
                continue
            fid = fact["id"]
            if fid == "positions_count":
                text_value = f"Danh mục có {fact['value']} vị thế."
            elif fid.startswith("alloc_"):
                text_value = f"Mã {fact['label']} chiếm {fact['value']}% danh mục."
            else:
                suffix = "%" if fact["unit"] == "%" else ""
                unit = {"percent_point": " điểm phần trăm", "count": ""}.get(
                    fact["unit"], f" {fact['unit']}" if fact["unit"] not in ("", "%") else "",
                )
                text_value = f"{_LABELS.get(fid, fid)} là {fact['value']}{suffix}{unit}."
            statements.append({"text": text_value, "fact_ids": [fid]})
        gaps = [{"text": gap} for gap in payload["data_gaps"]]
        output = {
            "headline": f"Tóm tắt danh mục tại ngày {payload['as_of']}.",
            "statements": statements[: ai_guard.STATEMENTS_MAX],
            "data_gaps": gaps[: ai_guard.DATA_GAPS_MAX],
        }
        return ProviderResult(output=output, stop_reason="end_turn", model=self.model)


class AnthropicProvider:
    """Nhà cung cấp Anthropic qua SDK `anthropic` chính thức (Messages API). Khóa chỉ đọc phía server.

    `client` cho phép tiêm đối tượng SDK (kiểm thử bằng transport giả); không truyền thì tạo `anthropic.Anthropic`.
    """

    # Nhà cung cấp ngoài: payload không có tên mã (xem FactsPack.provider_payload).
    redact_identifiers = True

    def __init__(self, *, api_key: str, model: str, client: Any | None = None) -> None:
        self._api_key = api_key
        self.model = model
        self._client = client

    def _sdk(self) -> Any:
        if self._client is None:
            self._client = anthropic.Anthropic(api_key=self._api_key, max_retries=2, timeout=60.0)
        return self._client

    def generate(self, payload: dict[str, Any], *, note: str | None) -> ProviderResult:
        if not self._api_key and self._client is None:
            raise ProviderError("missing_key")
        user = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        if note:
            user = f"{user}\n\n{note}"
        try:
            message = self._sdk().messages.create(
                model=self.model,
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user}],
            )
        except Exception as exc:  # noqa: BLE001 - mọi lỗi SDK (mạng, hết thời gian, từ chối) thành ProviderError
            raise ProviderError(type(exc).__name__) from None
        content = "".join(block.text for block in message.content if block.type == "text")
        try:
            parsed: Any = json.loads(content)
        except json.JSONDecodeError:
            parsed = None
        return ProviderResult(
            output=parsed,
            stop_reason=str(message.stop_reason or ""),
            model=self.model,
            input_tokens=int(message.usage.input_tokens or 0),
            output_tokens=int(message.usage.output_tokens or 0),
        )


def get_provider(settings: Settings) -> Provider:
    if settings.ai_provider == "stub":
        return StubProvider()
    if settings.ai_provider == "anthropic":
        return AnthropicProvider(api_key=settings.anthropic_api_key.get_secret_value(), model=settings.ai_model)
    raise ApiError(503, "ai_unavailable", "Dịch vụ AI tạm thời không sẵn sàng.")


@dataclass
class FactsPack:
    as_of: date
    facts: list[dict[str, Any]] = field(default_factory=list)
    data_gaps: list[str] = field(default_factory=list)
    is_simulated: bool = False

    def facts_by_id(self) -> dict[str, dict[str, Any]]:
        return {fact["id"]: fact for fact in self.facts}

    base_currency: str = "USD"
    period: str = "ALL"
    holdings_symbols: list[str] = field(default_factory=list)
    # Tổng hợp theo loại tài sản (không có tên mã): [{"asset_type", "positions", "weight"}]. Chỉ đi vào payload nhà cung cấp.
    asset_groups: list[dict[str, Any]] = field(default_factory=list)

    def provider_payload(self) -> dict[str, Any]:
        """Payload gửi nhà cung cấp thật: bỏ mọi trường mang tên mã (label, symbol, detail, holdings_symbols).

        Id fact giữ nguyên để model dẫn fact_ids đúng. Payload nội bộ (`payload`) không đổi, nên băm và stub không đổi.
        """
        payload = self.payload()
        payload.pop("holdings_symbols", None)
        payload["facts"] = [
            {key: value for key, value in fact.items() if key not in _IDENTIFIER_KEYS} for fact in payload["facts"]
        ]
        payload["asset_groups"] = list(self.asset_groups)
        return payload

    def payload(self) -> dict[str, Any]:
        return {
            "facts_version": FACTS_VERSION,
            "portfolio_label": "Danh mục A",
            "base_currency": self.base_currency,
            "as_of": self.as_of.isoformat(),
            "period": self.period,
            "facts": sorted(self.facts, key=lambda fact: fact["id"]),
            "data_gaps": self.data_gaps,
            "holdings_symbols": self.holdings_symbols,
            "holdings_symbols_count": len(self.holdings_symbols),
            "is_simulated": self.is_simulated,
        }

    def digest(self, period: str | None) -> str:
        canonical = json.dumps(
            {**self.payload(), "period": period or self.period},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# Khóa của fact mang tên mã hoặc chi tiết theo mã: không đi vào payload nhà cung cấp thật.
_IDENTIFIER_KEYS = frozenset({"label", "symbol", "detail"})


# Ngưỡng số vị thế tối thiểu của một nhóm loại tài sản gửi nhà cung cấp AI. Nhóm dưới ngưỡng bị gộp vào "khac";
# nếu "khac" vẫn dưới ngưỡng thì bỏ tỷ trọng. Nhóm 1-2 mã với tỷ trọng là định danh gần như trực tiếp.
ASSET_GROUP_MIN_POSITIONS = 3


def asset_groups(items: list[dict[str, Any]], asset_types: dict[str, str]) -> list[dict[str, Any]]:
    """Tổng hợp tỷ trọng theo loại tài sản. Không có tên mã trong kết quả; mã không có loại vào nhóm "khac".

    Nhóm có ít hơn ASSET_GROUP_MIN_POSITIONS vị thế được gộp vào "khac". Nhóm "khac" có dưới ngưỡng thì không có
    trường "weight" (chỉ còn số lượng), để một mã đứng riêng không lộ tỷ trọng.
    """
    totals: dict[str, list[Any]] = {}
    for item in items:
        value = item.get("weight", {}).get("value")
        if value is None:
            continue
        kind = asset_types.get(item.get("label", ""), "khac")
        entry = totals.setdefault(kind, [0, Decimal(0)])
        entry[0] += 1
        entry[1] += Decimal(str(value))
    small = [kind for kind, (count, _) in totals.items() if kind != "khac" and count < ASSET_GROUP_MIN_POSITIONS]
    for kind in small:
        count, weight = totals.pop(kind)
        merged = totals.setdefault("khac", [0, Decimal(0)])
        merged[0] += count
        merged[1] += weight
    out: list[dict[str, Any]] = []
    for kind, (count, weight) in sorted(totals.items()):
        group: dict[str, Any] = {"asset_type": kind, "positions": count}
        if count >= ASSET_GROUP_MIN_POSITIONS:
            group["weight"] = str(weight.quantize(Decimal("0.01"), ROUND_HALF_UP))
        out.append(group)
    return out


def build_pack(db: Session, portfolio: Portfolio, as_of: date, period: str | None, now: datetime) -> FactsPack:
    """Dựng gói từ các phép tính API, giữ lý do khi một dữ kiện không có giá trị."""
    val = valuation_dict(db, portfolio, as_of, now)
    resolved = date.fromisoformat(val["as_of"])
    base = val.get("base_currency") or val.get("currency") or "USD"
    source = val.get("price_source") or "IPRM"
    pack = FactsPack(
        as_of=resolved, base_currency=base, is_simulated=bool(val.get("is_simulated")),
    )

    def add(
        fid: str, value: str | None, unit: str, *, status: str | None = None,
        reason: str | None = None, label: str | None = None, gap: str | None = None, **details: Any,
    ) -> None:
        entry: dict[str, Any] = {
            "id": fid, "value": value, "unit": unit, "source": source, "as_of": resolved.isoformat(),
            "status": "ok" if value is not None else status or "no_data", **details,
        }
        if label is not None:
            entry["label"] = label
        if value is None:
            entry["reason"] = reason or "value_unavailable"
            # Tỷ trọng từng mã dùng chung một câu, không nêu tên mã: data_gaps đi vào payload nhà cung cấp thật.
            label_text = "tỷ trọng từng mã" if fid.startswith("alloc_") else _LABELS.get(fid, fid)
            message = gap or f"Chưa có số liệu {label_text} tại ngày chốt."
            if message not in pack.data_gaps:
                pack.data_gaps.append(message)
        pack.facts.append(entry)

    for fid in ("nav", "positions_value", "realized_pnl", "unrealized_pnl"):
        add(fid, val.get(fid), base, status=val.get("data_status"), reason=val.get("data_reason"))
    if "cash_total_base" in val and val["cash_total_base"] is None:
        # Danh mục đa tiền: tổng quy đổi chỉ thiếu khi một đồng tiền còn số dư không có tỷ giá, kể cả khi
        # trạng thái định giá chung đang báo thiếu giá.
        add("cash", None, base, status="missing_fx", reason="missing_fx",
            gap=f"Chưa có số liệu {_LABELS['cash']} tại ngày chốt: thiếu tỷ giá.")
    else:
        # Danh mục đa tiền dùng tổng quy đổi; danh mục USD v1 giữ trường cash.
        cash_key = "cash_total_base" if "cash_total_base" in val else "cash"
        add("cash", val.get(cash_key), base, status=val.get("data_status"), reason=val.get("data_reason"))

    perf = performance_dict(db, portfolio, resolved, now, period=period)
    pack.period = perf["period"]["type"]
    twr = perf["twr"]
    add("twr", twr["value"], "%", status=twr["status"], reason=twr["reason"], observations=twr["observations"])
    add("net_cash_flow", perf.get("net_cash_flow_total"), base)

    risk = risk_dict(db, portfolio, resolved, now, period=period)
    for fid, unit in (("volatility", "%"), ("sharpe", ""), ("max_drawdown", "%")):
        metric = risk["metrics"][fid]
        add(fid, metric["value"], unit, status=metric["status"], reason=metric["reason"],
            observations=metric["observations"])

    alloc = allocation_dict(db, portfolio, "symbol", resolved, now)
    items = alloc.get("items", [])
    add("positions_count", str(len(items)), "vị thế")
    holdings = items[:MAX_HOLDINGS_SYMBOLS]
    pack.holdings_symbols = list(dict.fromkeys(item["label"] for item in holdings))
    # Loại tài sản theo mã, chỉ để tổng hợp cho nhà cung cấp thật (toàn bộ vị thế, không chỉ 30 mã đầu).
    labels = list(dict.fromkeys(item["label"] for item in items))
    asset_types = dict(db.execute(select(Asset.symbol, Asset.asset_type).where(Asset.symbol.in_(labels))).all())
    pack.asset_groups = asset_groups(items, asset_types)
    for index, item in enumerate(holdings):
        add(f"alloc_{index}_weight", item["weight"]["value"], "%", label=item["label"],
            status=alloc.get("data_status"), reason=alloc.get("data_reason"))
    largest = holdings[0] if holdings else None
    add("top_weight", largest["weight"]["value"] if largest else None, "%",
        status=alloc.get("data_status") if alloc.get("data_status") != "ok" else "undefined",
        reason=alloc.get("data_reason") or ("non_positive_nav" if largest else "no_positions"),
        **({"symbol": largest["label"]} if largest else {}))

    position_fx = val.get("unrealized_fx_gain_base")
    cash_fx = val.get("cash_fx_gain_base")
    fx_total = None
    if position_fx is not None and cash_fx is not None:
        fx_total = str(Decimal(position_fx) + Decimal(cash_fx))
    add("fx_gain", fx_total, base, status=val.get("data_status") if val.get("data_status") != "ok" else "no_data",
        reason=val.get("data_reason") or "cash_fx_gain_unavailable")

    missing = val.get("missing_prices", [])
    details = [f"{item['symbol']} {item['date']}" for item in missing]
    add("missing_prices", str(val.get("missing_prices_total", len(missing))), "count", detail=details[:20])
    code = benchmark.DEFAULT_CODE_BY_BASE[base]
    if db.scalar(select(Benchmark.id).where(Benchmark.code == code)) is None:
        add("benchmark_excess", None, "percent_point", reason="benchmark_unavailable")
    else:
        comp = benchmark.benchmark_analytics(db, portfolio=portfolio, code=code, period=period,
                                             as_of=resolved.isoformat(), now=now)
        excess = comp["excess_return"]
        excess_pp = None if excess is None else str(
            (Decimal(excess) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        )
        add("benchmark_excess", excess_pp, "percent_point", status=comp["status"], reason=comp["reason"],
            observations=comp["observations"])
    pack.facts = pack.facts[:MAX_FACTS]
    return pack


def _reserve_call(db: Session, *, user_id: uuid.UUID, day: date, limit: int) -> bool:
    """Đặt chỗ một lượt gọi trong một lệnh nguyên tử. False khi đã đạt hạn mức."""
    row = db.execute(
        text(
            "INSERT INTO ai_usage (user_id, usage_date, calls, input_tokens, output_tokens)"
            " VALUES (:u, :d, 1, 0, 0)"
            " ON CONFLICT (user_id, usage_date) DO UPDATE SET calls = ai_usage.calls + 1"
            " WHERE ai_usage.calls < :limit"
            " RETURNING calls"
        ),
        {"u": user_id, "d": day, "limit": limit},
    ).first()
    db.commit()
    return row is not None


def _add_tokens(db: Session, *, user_id: uuid.UUID, day: date, input_tokens: int, output_tokens: int) -> None:
    db.execute(
        text(
            "UPDATE ai_usage SET input_tokens = input_tokens + :i, output_tokens = output_tokens + :o"
            " WHERE user_id = :u AND usage_date = :d"
        ),
        {"i": input_tokens, "o": output_tokens, "u": user_id, "d": day},
    )
    db.commit()


def usage_for(db: Session, *, user_id: uuid.UUID, day: date, limit: int) -> dict[str, Any]:
    used = db.scalar(select(AiUsage.calls).where(AiUsage.user_id == user_id, AiUsage.usage_date == day)) or 0
    return {"usage_date": day, "used": int(used), "limit": limit, "remaining": max(0, limit - int(used))}


def _find_cached(db: Session, *, portfolio_id: uuid.UUID, digest: str) -> AiSummary | None:
    return db.scalar(
        select(AiSummary).where(
            AiSummary.portfolio_id == portfolio_id,
            AiSummary.kind == "portfolio",
            AiSummary.facts_sha256 == digest,
            AiSummary.prompt_version == PROMPT_VERSION,
        )
    )


def _attempt(
    provider: Provider, pack: FactsPack, *, note: str | None
) -> tuple[ai_guard.ProviderOutput, ai_guard.GuardReport, ProviderResult] | None:
    """Một lượt gọi model và kiểm tra. None khi không đạt (để thử lại hoặc 422)."""
    # Mặc định là nhà cung cấp ngoài (không khai báo thì vẫn bỏ tên mã); chỉ stub nội bộ được nhận payload đầy đủ.
    body = pack.payload() if getattr(provider, "redact_identifiers", True) is False else pack.provider_payload()
    try:
        result = provider.generate(body, note=note)
    except ProviderError:
        raise ApiError(503, "ai_unavailable", "Dịch vụ AI tạm thời không sẵn sàng.") from None
    if result.stop_reason == "refusal":
        raise ApiError(503, "ai_unavailable", "Dịch vụ AI tạm thời không sẵn sàng.")
    parsed = ai_guard.parse_provider_output(result.output)
    if parsed is None:
        return None
    report = ai_guard.apply_guards(parsed, facts=pack.facts_by_id(), as_of=pack.as_of)
    if not report.headline_ok:
        return None
    if parsed.statements and not report.kept:
        return None
    return parsed, report, result


def summarize(
    db: Session,
    *,
    portfolio: Portfolio,
    user_id: uuid.UUID,
    as_of: date | None,
    period: str | None,
    provider: Provider,
    daily_limit: int,
    now: datetime,
) -> tuple[AiSummary, bool]:
    """Trả (bản tóm tắt, cached). Ném ApiError với mã của hợp đồng khi không tạo được."""
    day = now.date()
    target = as_of or day
    pack = build_pack(db, portfolio, target, period, now)
    digest = pack.digest(period)

    cached = _find_cached(db, portfolio_id=portfolio.id, digest=digest)
    stale: AiSummary | None = None
    if cached is not None:
        if not ai_guard.stored_output_blocked(cached.output):
            return cached, True
        # Bản lưu cũ còn nội dung bị chặn (trước khi siết G3): không trả lại. Tạo lại và ghi đè đúng dòng này,
        # vì khóa cache (portfolio, kind, facts_sha256, prompt_version) là duy nhất.
        stale = cached

    if not _reserve_call(db, user_id=user_id, day=day, limit=daily_limit):
        raise ApiError(429, "ai_quota_exceeded", "Bạn đã dùng hết lượt trợ lý AI trong ngày.")

    outcome = _attempt(provider, pack, note=None)
    if outcome is None:
        outcome = _attempt(provider, pack, note=RETRY_NOTE)
    if outcome is None:
        raise ApiError(422, "ai_output_rejected", "Trợ lý không tạo được nội dung đạt kiểm tra.")
    parsed, report, result = outcome

    values = {fact["id"]: fact["value"] for fact in pack.facts if fact["value"] is not None}
    statements = [
        {"text": ai_guard.format_vi_numbers(item["text"], values), "fact_ids": item["fact_ids"]}
        for item in report.kept
    ]
    # Mỗi khoảng trống hiện một lần: model (và stub) thường nhắc lại khoảng trống backend đã ghi.
    unique_gaps = dict.fromkeys([*pack.data_gaps, *(item["text"] for item in report.gaps_kept)])
    gaps = [{"text": gap} for gap in unique_gaps]
    # Khoảng trống của model bị loại (G1/G2/G3) cũng là nội dung đã bị lọc, nên trạng thái lưu phải là filtered.
    gaps_dropped = len(parsed.data_gaps) > len(report.gaps_kept)
    filtered = (
        report.blocked_recommendation > 0
        or report.blocked_unsourced > 0
        or report.blocked_instruction > 0
        or report.blocked_no_fact > 0
        or report.blocked_intent > 0
        or report.blocked_intent_uncertain > 0
        or gaps_dropped
    )
    output = {
        "headline": parsed.headline,
        "statements": statements,
        "facts": [
            {"id": f["id"], "value": f["value"], "unit": f["unit"], "source": f["source"], "as_of": f["as_of"],
             **({"label": f["label"]} if "label" in f else {})}
            for f in pack.facts if f["value"] is not None
        ],
        "data_gaps": gaps,
        "is_simulated": pack.is_simulated,
    }
    if stale is not None:
        row = stale
        row.as_of = target
        row.model = result.model
        row.output = output
        row.guard_status = "filtered" if filtered else "ok"
        row.input_tokens = result.input_tokens
        row.output_tokens = result.output_tokens
        row.created_by = user_id
        row.created_at = now
        # Nội dung đã đổi, nên phản hồi cũ không còn áp dụng.
        row.feedback_rating = None
        row.feedback_reason = None
        row.feedback_at = None
        db.commit()
        _add_tokens(db, user_id=user_id, day=day, input_tokens=result.input_tokens, output_tokens=result.output_tokens)
        return row, False
    row = AiSummary(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        kind="portfolio",
        as_of=target,
        facts_sha256=digest,
        model=result.model,
        prompt_version=PROMPT_VERSION,
        output=output,
        guard_status="filtered" if filtered else "ok",
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        created_by=user_id,
        created_at=now,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        # Hai yêu cầu cùng khóa chạy đồng thời: bản đã lưu thắng, không ghi trùng.
        db.rollback()
        existing = _find_cached(db, portfolio_id=portfolio.id, digest=digest)
        if existing is None:
            raise ApiError(503, "ai_unavailable", "Dịch vụ AI tạm thời không sẵn sàng.") from None
        return existing, True
    _add_tokens(db, user_id=user_id, day=day, input_tokens=result.input_tokens, output_tokens=result.output_tokens)
    return row, False


def record_feedback(
    db: Session, *, user_id: uuid.UUID, summary_id: str, rating: str, reason: str | None, now: datetime
) -> AiSummary:
    try:
        sid = uuid.UUID(summary_id)
    except ValueError:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.",
                       details=[{"field": "summary_id", "code": "invalid_format",
                                 "message": "Mã tóm tắt không đúng định dạng."}]) from None
    row = db.scalar(
        select(AiSummary)
        .join(Portfolio, Portfolio.id == AiSummary.portfolio_id)
        .where(AiSummary.id == sid, Portfolio.user_id == user_id)
    )
    if row is None:
        raise ApiError(404, "not_found", "Không tìm thấy tóm tắt.")
    row.feedback_rating = rating
    row.feedback_reason = reason
    row.feedback_at = now
    db.commit()
    return row


def held_symbols(db: Session, *, portfolio: Portfolio, as_of: date) -> list[str]:
    rows = db.execute(
        select(Asset.symbol, Transaction.type, Transaction.quantity)
        .join(Asset, Asset.id == Transaction.asset_id)
        .where(Transaction.portfolio_id == portfolio.id, Transaction.trade_date <= as_of)
    ).all()
    qty: dict[str, Decimal] = {}
    for symbol, kind, quantity in rows:
        if quantity is None:
            continue
        sign = Decimal(1) if kind == "buy" else Decimal(-1) if kind == "sell" else Decimal(0)
        qty[symbol] = qty.get(symbol, Decimal(0)) + sign * quantity
    return sorted(symbol for symbol, total in qty.items() if total > 0)


def news_for(db: Session, *, portfolio: Portfolio, as_of: date, days: int) -> list[dict[str, Any]]:
    symbols = held_symbols(db, portfolio=portfolio, as_of=as_of)
    if not symbols:
        return []
    start = datetime.combine(as_of - timedelta(days=days), datetime.min.time(), tzinfo=timezone.utc)
    end = datetime.combine(as_of + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
    rows = db.scalars(
        select(NewsItem)
        .where(
            NewsItem.symbols.overlap(symbols),
            NewsItem.published_at >= start,
            NewsItem.published_at < end,
            # Tin bị G1/G2 loại (rejected) không bao giờ được trả, kể cả khi đã chiếm chỗ trong giới hạn truy vấn.
            NewsItem.summary_status.is_distinct_from("rejected"),
        )
        .order_by(NewsItem.published_at.desc(), NewsItem.id)
        .limit(NEWS_MAX_ITEMS * 3)
    ).all()
    out: list[dict[str, Any]] = []
    for row in rows:
        if row.source not in NEWS_ALLOWED_SOURCES:
            continue
        if not row.source_url or not row.source_url.startswith("https://"):
            continue
        title = ai_guard.sanitize_news_text(row.title, max_chars=NEWS_TITLE_MAX)
        excerpt = ai_guard.sanitize_news_text(row.body_excerpt, max_chars=NEWS_SUMMARY_MAX)
        # Tin có chỉ dẫn tiêm lệnh trong tiêu đề hoặc trích đoạn không được hiển thị, kể cả khi lưu trước khi siết G3.
        if ai_guard.news_source_blocked(title, excerpt):
            continue
        # `summary` chỉ là câu đã qua G1/G2/G3 (summary_status = ok). Tin chưa xử lý trả chuỗi rỗng, không dùng đoạn trích.
        verified = row.summary_text if row.summary_status == "ok" and row.summary_text else ""
        if verified and ai_guard.news_summary_blocked(verified):
            continue
        out.append(
            {
                "title": title,
                "summary": verified,
                "symbols": [s for s in row.symbols if s in symbols],
                "source": row.source,
                "source_url": row.source_url,
                "published_at": row.published_at.isoformat(),
                "is_simulated": bool(row.is_simulated),
            }
        )
        if len(out) >= NEWS_MAX_ITEMS:
            break
    return out


