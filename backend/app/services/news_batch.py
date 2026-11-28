"""Tóm tắt tin theo lô (V2B4 · E9, worker `summarize-news`).

Luồng: chọn tin chưa có kết quả trong cửa sổ `as_of`, gửi một lô với `custom_id = news-<id>`, rồi ghép kết quả
THEO `custom_id` (không theo thứ tự trả về). Mỗi kết quả qua cùng chốt chặn G1 (khuyến nghị) và G2 (số và ngày phải
có trong tin nguồn). Tin đã có `summary_status` (ok hoặc rejected) thì bỏ qua, nên chạy lại cùng `as_of` không gửi
lại và không ghi trùng.

Ở V2B4 chỉ có `StubBatchClient` (tất định, không gọi mạng). Bản SDK Anthropic của lô chưa được bật; worker từ chối
khi `IPRM_AI_PROVIDER` khác `stub`. Mã lô có thể đổi, khóa ghép luôn là `custom_id`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import NewsItem
from app.services import ai_guard
from app.services.assistant import NEWS_ALLOWED_SOURCES, NEWS_SUMMARY_MAX, NEWS_TITLE_MAX

WINDOW_DAYS = 7
BATCH_LIMIT = 50
PROMPT_VERSION = "news-v1"
_NEWS_TAG = re.compile(r"<news>(.*?)</news>", re.DOTALL)


@dataclass(frozen=True)
class BatchResult:
    custom_id: str
    status: str  # succeeded | errored | expired | canceled
    text: str | None = None


class BatchClient(Protocol):
    def submit(self, requests: list[tuple[str, str]]) -> str: ...

    def results(self, batch_id: str) -> list[BatchResult]: ...


class StubBatchClient:
    """Lô giả lập tất định. Trả kết quả theo thứ tự NGƯỢC để kiểm việc ghép theo custom_id."""

    def __init__(self) -> None:
        self._batches: dict[str, list[tuple[str, str]]] = {}

    def submit(self, requests: list[tuple[str, str]]) -> str:
        batch_id = f"msgbatch_stub_{len(self._batches) + 1:04d}"
        self._batches[batch_id] = list(requests)
        return batch_id

    def results(self, batch_id: str) -> list[BatchResult]:
        out: list[BatchResult] = []
        for custom_id, prompt in reversed(self._batches[batch_id]):
            match = _NEWS_TAG.search(prompt)
            body = match.group(1) if match else ""
            first_sentence = body.split(". ")[0].strip()[: ai_guard.STATEMENT_MAX_CHARS]
            payload = {"headline": "Tin liên quan.", "statements": [{"text": first_sentence, "fact_ids": []}]}
            out.append(BatchResult(custom_id=custom_id, status="succeeded", text=json.dumps(payload, ensure_ascii=False)))
        return out


def get_batch_client(ai_provider: str) -> BatchClient:
    if ai_provider != "stub":
        raise ValueError("Lô tóm tắt tin chỉ có bản stub trong V2B4; đặt IPRM_AI_PROVIDER=stub.")
    return StubBatchClient()


def _prompt(row: NewsItem) -> str:
    """Nội dung tin đã làm sạch, đặt trong thẻ. Không đưa dữ liệu danh mục hay khoá vào lô."""
    title = ai_guard.sanitize_news_text(row.title, max_chars=NEWS_TITLE_MAX)
    excerpt = ai_guard.sanitize_news_text(row.body_excerpt, max_chars=NEWS_SUMMARY_MAX)
    source_text = f"{title}. {excerpt}".strip()
    return f"Tóm tắt một câu, chỉ mô tả, không khuyến nghị. Phiên bản {PROMPT_VERSION}.\n<news>{source_text}</news>"


def _accept(raw: str | None, row: NewsItem) -> str | None:
    """Trả câu tóm tắt nếu qua G1/G2 và đúng schema; ngược lại None (rejected)."""
    if not raw:
        return None
    try:
        parsed: Any = json.loads(raw)
    except json.JSONDecodeError:
        return None
    statements = parsed.get("statements") if isinstance(parsed, dict) else None
    if not isinstance(statements, list) or len(statements) != 1 or not isinstance(statements[0], dict):
        return None
    text = statements[0].get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > ai_guard.STATEMENT_MAX_CHARS:
        return None
    if ai_guard.has_recommendation(text):
        return None
    title = ai_guard.sanitize_news_text(row.title, max_chars=NEWS_TITLE_MAX)
    excerpt = ai_guard.sanitize_news_text(row.body_excerpt, max_chars=NEWS_SUMMARY_MAX)
    source_numbers = set(ai_guard.numbers_in(f"{title} {excerpt}"))
    if any(number not in source_numbers for number in ai_guard.numbers_in(text)):
        return None
    allowed_dates = {row.published_at.date().isoformat()}
    if any(day not in allowed_dates for day in ai_guard.dates_in(text)):
        return None
    return text.strip()


def summarize_news(db: Session, *, as_of: date, client: BatchClient, now: datetime) -> dict[str, Any]:
    start = datetime.combine(as_of - timedelta(days=WINDOW_DAYS), time.min, tzinfo=timezone.utc)
    end = datetime.combine(as_of + timedelta(days=1), time.min, tzinfo=timezone.utc)
    rows = db.scalars(
        select(NewsItem)
        .where(
            NewsItem.summary_status.is_(None),
            NewsItem.source.in_(sorted(NEWS_ALLOWED_SOURCES)),
            NewsItem.published_at >= start,
            NewsItem.published_at < end,
        )
        .order_by(NewsItem.id)
        .limit(BATCH_LIMIT)
    ).all()
    counts: dict[str, Any] = {
        "as_of": as_of.isoformat(),
        "batch_id": None,
        "submitted": len(rows),
        "ok": 0,
        "rejected": 0,
        "errored": 0,
        "missing": 0,
        "unknown_custom_id": 0,
    }
    if not rows:
        return counts
    batch_id = client.submit([(f"news-{row.id}", _prompt(row)) for row in rows])
    counts["batch_id"] = batch_id
    expected = {f"news-{row.id}": row for row in rows}
    by_id: dict[str, BatchResult] = {}
    for result in client.results(batch_id):
        if result.custom_id not in expected:
            counts["unknown_custom_id"] += 1
            continue
        by_id[result.custom_id] = result
    for custom_id, row in expected.items():
        result = by_id.get(custom_id)
        if result is None:
            counts["missing"] += 1
            continue
        if result.status != "succeeded":
            counts["errored"] += 1
            continue
        summary = _accept(result.text, row)
        row.summary_batch_id = batch_id
        row.summary_at = now
        if summary is None:
            row.summary_status = "rejected"
            row.summary_text = None
            counts["rejected"] += 1
        else:
            row.summary_status = "ok"
            row.summary_text = summary
            counts["ok"] += 1
    db.commit()
    return counts
