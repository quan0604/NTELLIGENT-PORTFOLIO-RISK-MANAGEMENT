"""Tóm tắt tin theo lô (V2B4 · E9, worker `summarize-news`).

Luồng hai pha, chạy lại an toàn:
1. Thu kết quả các lô còn dở: tin đã gắn `summary_batch_id` mà chưa có `summary_status`. Lô chưa `ended` thì bỏ qua
   (không gửi lại). Lô đã `ended` thì ghép kết quả THEO `custom_id` (không theo thứ tự trả về); mỗi kết quả qua G1
   (khuyến nghị) và G2 (số và ngày phải có trong tin nguồn). Tin thiếu hoặc lỗi thì xóa `summary_batch_id` để lần chạy
   sau gửi lại.
2. Gửi lô mới cho tin chưa có kết quả và chưa thuộc lô nào, rồi thu ngay nếu lô đã xong (bản stub luôn xong).

Tin có `summary_status` (ok hoặc rejected) không gửi lại. Mã lô được ghi vào DB trước khi chờ, nên lần chạy sau không
gửi trùng khi lô vẫn đang xử lý.

Bản SDK: `AnthropicBatchClient` dùng SDK `anthropic` chính thức (Message Batches: `messages.batches.create / retrieve /
results`). Cấu hình `IPRM_AI_PROVIDER=anthropic` cần khóa phía server; thiếu khóa thì worker từ chối (ValueError).
Khóa ghép luôn là `custom_id` = `news-<id>`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import NewsItem
from app.services import ai_guard
from app.services.assistant import NEWS_ALLOWED_SOURCES, NEWS_SUMMARY_MAX, NEWS_TITLE_MAX

WINDOW_DAYS = 7
BATCH_LIMIT = 50
PROMPT_VERSION = "news-v1"
BATCH_MAX_TOKENS = 256
ENDED = "ended"
_NEWS_TAG = re.compile(r"<news>(.*?)</news>", re.DOTALL)


@dataclass(frozen=True)
class BatchResult:
    custom_id: str
    status: str  # succeeded | errored | canceled | expired
    text: str | None = None


class BatchClient(Protocol):
    def submit(self, requests: list[tuple[str, str]]) -> str: ...

    def status(self, batch_id: str) -> str: ...

    def results(self, batch_id: str) -> list[BatchResult]: ...


class StubBatchClient:
    """Lô giả lập tất định, xong ngay khi gửi. Trả kết quả theo thứ tự NGƯỢC để kiểm việc ghép theo custom_id."""

    def __init__(self) -> None:
        self._batches: dict[str, list[tuple[str, str]]] = {}

    def submit(self, requests: list[tuple[str, str]]) -> str:
        batch_id = f"msgbatch_stub_{len(self._batches) + 1:04d}"
        self._batches[batch_id] = list(requests)
        return batch_id

    def status(self, batch_id: str) -> str:
        return ENDED

    def results(self, batch_id: str) -> list[BatchResult]:
        # Lô lạ (không còn trong bộ nhớ của tiến trình): không có kết quả, tin được gửi lại ở lần chạy sau.
        out: list[BatchResult] = []
        for custom_id, prompt in reversed(self._batches.get(batch_id, [])):
            match = _NEWS_TAG.search(prompt)
            body = match.group(1) if match else ""
            first_sentence = body.split(". ")[0].strip()[: ai_guard.STATEMENT_MAX_CHARS]
            payload = {"headline": "Tin liên quan.", "statements": [{"text": first_sentence, "fact_ids": []}]}
            out.append(BatchResult(custom_id=custom_id, status="succeeded", text=json.dumps(payload, ensure_ascii=False)))
        return out


class AnthropicBatchClient:
    """Adapter Message Batches qua SDK `anthropic` chính thức. `client` là đối tượng `anthropic.Anthropic`."""

    def __init__(self, client: Any, *, model: str) -> None:
        self._client = client
        self._model = model

    def submit(self, requests: list[tuple[str, str]]) -> str:
        payload = [
            {
                "custom_id": custom_id,
                "params": {
                    "model": self._model,
                    "max_tokens": BATCH_MAX_TOKENS,
                    "messages": [{"role": "user", "content": prompt}],
                },
            }
            for custom_id, prompt in requests
        ]
        batch = self._client.messages.batches.create(requests=payload)
        return str(batch.id)

    def status(self, batch_id: str) -> str:
        batch = self._client.messages.batches.retrieve(batch_id)
        return str(batch.processing_status)

    def results(self, batch_id: str) -> list[BatchResult]:
        out: list[BatchResult] = []
        for item in self._client.messages.batches.results(batch_id):
            result = item.result
            if result.type == "succeeded":
                text_value = "".join(block.text for block in result.message.content if block.type == "text")
                out.append(BatchResult(custom_id=item.custom_id, status="succeeded", text=text_value))
            else:
                out.append(BatchResult(custom_id=item.custom_id, status=str(result.type), text=None))
        return out


def get_batch_client(settings: Settings) -> BatchClient:
    if settings.ai_provider == "stub":
        return StubBatchClient()
    if settings.ai_provider != "anthropic":
        raise ValueError("IPRM_AI_PROVIDER phải là stub hoặc anthropic.")
    key = settings.anthropic_api_key.get_secret_value()
    if not key:
        raise ValueError("Thiếu khóa Anthropic phía server; không chạy lô tóm tắt tin.")
    import anthropic

    sdk = anthropic.Anthropic(api_key=key, max_retries=2, timeout=60.0)
    return AnthropicBatchClient(sdk, model=settings.ai_model)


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
    title = ai_guard.sanitize_news_text(row.title, max_chars=NEWS_TITLE_MAX)
    excerpt = ai_guard.sanitize_news_text(row.body_excerpt, max_chars=NEWS_SUMMARY_MAX)
    # G3 hai phía: câu tóm tắt không được làm theo chỉ dẫn, và tin có chỉ dẫn tiêm lệnh trong nguồn thì không có
    # tóm tắt đã duyệt (rejected), kể cả khi câu trả về trông sạch.
    if ai_guard.news_summary_blocked(text):
        return None
    if ai_guard.news_source_blocked(title, excerpt):
        return None
    source_numbers = set(ai_guard.numbers_in(f"{title} {excerpt}"))
    if any(number not in source_numbers for number in ai_guard.numbers_in(text)):
        return None
    allowed_dates = {row.published_at.date().isoformat()}
    if any(day not in allowed_dates for day in ai_guard.dates_in(text)):
        return None
    return text.strip()


def _empty_counts(as_of: date) -> dict[str, Any]:
    return {
        "as_of": as_of.isoformat(),
        "batch_id": None,
        "submitted": 0,
        "in_progress": 0,
        "collected": 0,
        "ok": 0,
        "rejected": 0,
        "errored": 0,
        "missing": 0,
        "unknown_custom_id": 0,
        "swept": 0,
    }


def _sweep_stored(db: Session, now: datetime, counts: dict[str, Any]) -> None:
    """Tin đã duyệt trước khi siết G3 mà nay có chỉ dẫn trong nguồn hoặc tóm tắt: chuyển thành rejected, xóa tóm tắt.

    Chạy mỗi lần worker tóm tắt tin, nên kết quả cũ không còn là tóm tắt đã duyệt. API đã lọc cùng tiêu chí khi đọc.
    """
    rows = db.scalars(select(NewsItem).where(NewsItem.summary_status == "ok")).all()
    for row in rows:
        title = ai_guard.sanitize_news_text(row.title, max_chars=NEWS_TITLE_MAX)
        excerpt = ai_guard.sanitize_news_text(row.body_excerpt, max_chars=NEWS_SUMMARY_MAX)
        blocked = ai_guard.news_source_blocked(title, excerpt) or (
            bool(row.summary_text) and ai_guard.news_summary_blocked(row.summary_text or "")
        )
        if blocked:
            row.summary_status = "rejected"
            row.summary_text = None
            row.summary_at = now
            counts["swept"] += 1
    if counts["swept"]:
        db.commit()


def _collect(db: Session, client: BatchClient, batch_id: str, now: datetime, counts: dict[str, Any]) -> None:
    if client.status(batch_id) != ENDED:
        counts["in_progress"] += 1
        return
    rows = db.scalars(
        select(NewsItem)
        .where(NewsItem.summary_batch_id == batch_id, NewsItem.summary_status.is_(None))
        .order_by(NewsItem.id)
    ).all()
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
            row.summary_batch_id = None  # gửi lại ở lần chạy sau
            continue
        if result.status != "succeeded":
            counts["errored"] += 1
            row.summary_batch_id = None
            continue
        summary = _accept(result.text, row)
        row.summary_at = now
        if summary is None:
            row.summary_status = "rejected"
            row.summary_text = None
            counts["rejected"] += 1
        else:
            row.summary_status = "ok"
            row.summary_text = summary
            counts["ok"] += 1
    counts["collected"] += 1
    db.commit()


def summarize_news(db: Session, *, as_of: date, client: BatchClient, now: datetime) -> dict[str, Any]:
    counts = _empty_counts(as_of)
    _sweep_stored(db, now, counts)
    inflight = db.scalars(
        select(NewsItem.summary_batch_id)
        .where(NewsItem.summary_status.is_(None), NewsItem.summary_batch_id.is_not(None))
        .distinct()
        .order_by(NewsItem.summary_batch_id)
    ).all()
    for batch_id in inflight:
        _collect(db, client, str(batch_id), now, counts)

    start = datetime.combine(as_of - timedelta(days=WINDOW_DAYS), time.min, tzinfo=timezone.utc)
    end = datetime.combine(as_of + timedelta(days=1), time.min, tzinfo=timezone.utc)
    rows = db.scalars(
        select(NewsItem)
        .where(
            NewsItem.summary_status.is_(None),
            NewsItem.summary_batch_id.is_(None),
            NewsItem.source.in_(sorted(NEWS_ALLOWED_SOURCES)),
            NewsItem.published_at >= start,
            NewsItem.published_at < end,
        )
        .order_by(NewsItem.id)
        .limit(BATCH_LIMIT)
    ).all()
    if not rows:
        return counts
    batch_id = client.submit([(f"news-{row.id}", _prompt(row)) for row in rows])
    counts["batch_id"] = batch_id
    counts["submitted"] = len(rows)
    for row in rows:
        row.summary_batch_id = batch_id
    db.commit()  # ghi mã lô trước khi chờ, để lần chạy sau thu kết quả thay vì gửi lại
    _collect(db, client, batch_id, now, counts)
    return counts
