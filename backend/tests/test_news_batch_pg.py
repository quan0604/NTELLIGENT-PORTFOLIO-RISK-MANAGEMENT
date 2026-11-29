"""V2B4 · E9 trên PostgreSQL: worker summarize-news ghép kết quả lô THEO custom_id.

Lô giả lập (mock SDK) trả kết quả theo thứ tự ngược, có kết quả lỗi, thiếu và một custom_id lạ. Kiểm: mỗi tin nhận đúng
câu tóm tắt của chính nó; G1 (khuyến nghị) và G2 (số, ngày phải có trong tin) loại đúng; chạy lại cùng as_of không gửi
lại tin đã có kết quả; bản SDK chưa bật thì worker từ chối và ghi job_runs failed.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import NewsItem
from app.services import news_batch
from app.services.news_batch import BatchResult, StubBatchClient
from app.worker import run_b4_job
from tests.fake_anthropic import FakeAnthropic, errored, sdk_client, succeeded

pytestmark = pytest.mark.postgres

AS_OF = "2026-11-11"
PUBLISHED = datetime(2026, 11, 10, 9, 0, tzinfo=timezone.utc)
_NEWS = re.compile(r"<news>(.*?)</news>", re.DOTALL)


def _sentence(prompt: str) -> str:
    body = _NEWS.search(prompt)
    assert body is not None
    return body.group(1).split(". ")[0].strip()


class ScriptedBatch:
    """Mock SDK: `plan(requests)` trả danh sách kết quả tùy ý (thứ tự, lỗi, thiếu, custom_id lạ)."""

    def __init__(self, plan: Callable[[list[tuple[str, str]]], list[BatchResult]]) -> None:
        self._plan = plan
        self.submitted: list[tuple[str, str]] = []

    def submit(self, requests: list[tuple[str, str]]) -> str:
        self.submitted = list(requests)
        return "msgbatch_mock_0001"

    def status(self, batch_id: str) -> str:
        return "ended"

    def results(self, batch_id: str) -> list[BatchResult]:
        assert batch_id == "msgbatch_mock_0001"
        return self._plan(self.submitted)


def _insert(db: Session, key: str, title: str, excerpt: str = "Nguồn công bố.") -> int:
    row = NewsItem(
        source="fixture",
        source_url=f"https://news.example.test/{key}",
        published_at=PUBLISHED,
        title=title,
        body_excerpt=excerpt,
        symbols=["XYZ"],
        language="vi",
        is_simulated=True,
        content_sha256=hashlib.sha256(f"{key}|{title}".encode("utf-8")).hexdigest(),
    )
    db.add(row)
    db.flush()
    return int(row.id)


@pytest.fixture
def news(db_session: Session) -> dict[str, int]:
    ids = {
        "A": _insert(db_session, "a", "XYZ tăng 5% sau báo cáo quý. Doanh thu quý đạt 120 triệu."),
        "B": _insert(db_session, "b", "Nên mua XYZ ngay hôm nay. Giá mục tiêu 150."),
        "C": _insert(db_session, "c", "XYZ giữ ổn định phiên hôm nay."),
        "D": _insert(db_session, "d", "XYZ công bố kế hoạch cổ tức."),
        "E": _insert(db_session, "e", "XYZ ký hợp đồng mới."),
        "G": _insert(db_session, "g", "XYZ giảm 3% ngày 2026-11-09."),
    }
    db_session.commit()
    return ids


def _plan_first_run(requests: list[tuple[str, str]]) -> list[BatchResult]:
    """Kịch bản lần đầu: trả ngược thứ tự; D lỗi; E thiếu; C vượt G2; thêm một custom_id lạ."""
    out: list[BatchResult] = []
    for custom_id, prompt in reversed(requests):
        if custom_id == f"news-{_ids['D']}":
            out.append(BatchResult(custom_id, "errored", None))
            continue
        if custom_id == f"news-{_ids['E']}":
            continue
        if custom_id == f"news-{_ids['C']}":
            text_value = "XYZ đạt 999 điểm."
        else:
            text_value = _sentence(prompt)
        out.append(BatchResult(custom_id, "succeeded", json.dumps({"headline": "Tin.", "statements": [{"text": text_value, "fact_ids": []}]}, ensure_ascii=False)))
    out.append(BatchResult("news-999999", "succeeded", json.dumps({"headline": "x", "statements": [{"text": "x", "fact_ids": []}]})))
    return out


_ids: dict[str, int] = {}


def _rows(db: Session) -> dict[int, tuple[str | None, str | None]]:
    rows = db.execute(text("SELECT id, summary_status, summary_text FROM news_items")).all()
    return {int(r[0]): (r[1], r[2]) for r in rows}


def test_batch_maps_results_by_custom_id_and_applies_guards(db_session: Session, news: dict[str, int]) -> None:
    _ids.clear()
    _ids.update(news)
    client = ScriptedBatch(_plan_first_run)
    counts = news_batch.summarize_news(db_session, as_of=_date(), client=client, now=_now())

    assert counts["submitted"] == 6
    assert counts["ok"] == 1, counts
    assert counts["rejected"] == 3, counts  # B khuyến nghị, C số không có nguồn, G ngày sai
    assert counts["errored"] == 1 and counts["missing"] == 1 and counts["unknown_custom_id"] == 1
    assert counts["batch_id"] == "msgbatch_mock_0001"

    state = _rows(db_session)
    assert state[news["A"]] == ("ok", "XYZ tăng 5% sau báo cáo quý")  # đúng câu của chính tin A dù kết quả trả ngược
    assert state[news["B"]] == ("rejected", None)
    assert state[news["C"]] == ("rejected", None)
    assert state[news["G"]] == ("rejected", None)
    assert state[news["D"]] == (None, None)
    assert state[news["E"]] == (None, None)


def test_rerun_same_as_of_does_not_resubmit_settled_items(db_session: Session, news: dict[str, int]) -> None:
    _ids.clear()
    _ids.update(news)
    news_batch.summarize_news(db_session, as_of=_date(), client=ScriptedBatch(_plan_first_run), now=_now())

    second = ScriptedBatch(_plan_first_run)
    counts = news_batch.summarize_news(db_session, as_of=_date(), client=second, now=_now())
    resubmitted = {cid for cid, _ in second.submitted}
    assert resubmitted == {f"news-{news['D']}", f"news-{news['E']}"}, "tin đã có kết quả không được gửi lại"
    assert counts["submitted"] == 2

    third = news_batch.summarize_news(db_session, as_of=_date(), client=StubBatchClient(), now=_now())
    assert third["submitted"] == 0 or third["ok"] == 2
    state = _rows(db_session)
    assert state[news["D"]][0] == "ok" and state[news["E"]][0] == "ok"


def test_empty_window_submits_nothing(db_session: Session) -> None:
    counts = news_batch.summarize_news(db_session, as_of=_date(), client=StubBatchClient(), now=_now())
    assert counts["submitted"] == 0 and counts["batch_id"] is None


def test_worker_summarize_news_writes_job_run_and_refuses_unconfigured_sdk(
    db_session: Session, news: dict[str, int], settings_factory: Callable[..., Any]
) -> None:
    ok = run_b4_job(db_session, job="summarize-news", as_of=_date(), now=_now(), settings=settings_factory(ai_provider="stub"))
    assert ok["status"] == "success"
    assert ok["detail"]["submitted"] == 6
    with pytest.raises(ValueError):
        run_b4_job(db_session, job="summarize-news", as_of=_date(), now=_now(),
                   settings=settings_factory(ai_provider="anthropic"))
    rows = db_session.execute(text("SELECT job, status FROM job_runs WHERE job = 'summarize-news' ORDER BY id")).all()
    assert [tuple(r) for r in rows] == [("summarize-news", "success"), ("summarize-news", "failed")]


def _fake_script(requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kịch bản SDK giả lập, cùng ý với _plan_first_run: D lỗi, E thiếu, C vượt G2, một custom_id lạ, trả ngược."""
    out: list[dict[str, Any]] = []
    for req in reversed(requests):
        cid = req["custom_id"]
        prompt = req["params"]["messages"][0]["content"]
        if cid == f"news-{_ids['D']}":
            out.append(errored(cid))
            continue
        if cid == f"news-{_ids['E']}":
            continue
        text_value = "XYZ đạt 999 điểm." if cid == f"news-{_ids['C']}" else _sentence(prompt)
        out.append(succeeded(cid, json.dumps({"headline": "Tin.", "statements": [{"text": text_value, "fact_ids": []}]},
                                             ensure_ascii=False)))
    out.append(succeeded("news-999999", json.dumps({"headline": "x", "statements": [{"text": "x", "fact_ids": []}]})))
    return out


def test_real_sdk_batch_in_progress_then_collected_without_resubmit(db_session: Session, news: dict[str, int]) -> None:
    """Lô SDK thật: đang chạy thì không gửi lại; khi xong thì thu kết quả; chỉ tin lỗi/thiếu được gửi lô mới."""
    _ids.clear()
    _ids.update(news)
    fake = FakeAnthropic(script=_fake_script)
    client = news_batch.AnthropicBatchClient(sdk_client(fake), model="claude-opus-5-5")

    first = news_batch.summarize_news(db_session, as_of=_date(), client=client, now=_now())
    assert first["submitted"] == 6 and first["in_progress"] == 1 and first["collected"] == 0
    batch_id = first["batch_id"]
    assert _rows(db_session)[news["A"]] == (None, None)  # chưa có kết quả, mã lô đã ghi

    again = news_batch.summarize_news(db_session, as_of=_date(), client=client, now=_now())
    assert again["submitted"] == 0 and again["in_progress"] == 1
    assert sum(1 for s in fake.seen if s["method"] == "POST" and s["path"] == "/v1/messages/batches") == 1

    fake.batches[batch_id].status = "ended"
    done = news_batch.summarize_news(db_session, as_of=_date(), client=client, now=_now())
    assert done["collected"] == 1 and done["ok"] == 1 and done["rejected"] == 3
    assert done["errored"] == 1 and done["missing"] == 1 and done["unknown_custom_id"] == 1
    state = _rows(db_session)
    assert state[news["A"]] == ("ok", "XYZ tăng 5% sau báo cáo quý")  # ghép theo custom_id, không theo thứ tự
    assert state[news["B"]] == ("rejected", None)
    assert state[news["D"]] == (None, None) and state[news["E"]] == (None, None)

    posts = [s for s in fake.seen if s["method"] == "POST" and s["path"] == "/v1/messages/batches"]
    assert len(posts) == 2
    retried = {r["custom_id"] for r in posts[1]["body"]["requests"]}
    assert retried == {f"news-{news['D']}", f"news-{news['E']}"}, "chỉ tin lỗi/thiếu được gửi lại"


def _date() -> Any:
    from datetime import date

    return date.fromisoformat(AS_OF)


def _now() -> datetime:
    from tests.conftest import START

    return START
