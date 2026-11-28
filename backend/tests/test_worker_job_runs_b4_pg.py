"""V2B4 · đóng mục B3: worker `match-paper-orders` ghi `job_runs` và chạy lại cùng `as_of` không ghi trùng sổ.

Dùng lại thế giới và đáp án của FX-6 (test_paper_fx6_pg.py): lệnh được khớp đúng số lượng, chạy lại thì không thêm
giao dịch giấy nào; mỗi lượt có một dòng job_runs riêng (success), lượt lỗi ghi failed và ném lại lỗi.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import worker
from app.core.errors import ApiError
from app.db.models import JobRun
from app.services import paper_trading
from tests.test_paper_fx6_pg import ANSWERS, MATCH_DAY, _at, _paper_rows, _place_fixture_orders, world  # noqa: F401

pytestmark = pytest.mark.postgres


def _runs(db: Session) -> list[JobRun]:
    return list(db.scalars(select(JobRun).where(JobRun.job == "match-paper-orders").order_by(JobRun.id)).all())


def _paper_total(db: Session, world: dict[str, Any]) -> int:
    """Số lệnh khớp giấy (buy/sell, nguồn paper) của mọi người tham gia, không tính dòng tiền nạp."""
    return sum(len(_paper_rows(db, person["portfolio_id"])) for person in world["people"].values())


def test_worker_records_job_runs_and_rerun_on_same_as_of_adds_no_paper_rows(
    world: dict[str, Any], db_session: Session
) -> None:
    _place_fixture_orders(world)
    world["clock"].now = _at("2026-11-13", "16:00")
    now = world["clock"].now

    first = worker.run_product_job(db_session, job="match-paper-orders", as_of=MATCH_DAY, now=now)
    total_after_first = _paper_total(db_session, world)
    assert first["status"] == "success"
    assert total_after_first == sum(ANSWERS["filled_counts"].values())

    second = worker.run_product_job(db_session, job="match-paper-orders", as_of=MATCH_DAY, now=now)
    assert second["status"] == "success"
    assert _paper_total(db_session, world) == total_after_first, "chạy lại cùng as_of không được ghi trùng giao dịch"

    runs = _runs(db_session)
    assert [r.status for r in runs] == ["success", "success"]
    assert {r.as_of for r in runs} == {MATCH_DAY if isinstance(MATCH_DAY, date) else date.fromisoformat(MATCH_DAY)}
    assert first["run_id"] != second["run_id"]
    assert all(isinstance(r.detail, dict) for r in runs)


def test_failed_run_is_recorded_as_failed_and_the_error_is_reraised(
    world: dict[str, Any], db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _place_fixture_orders(world)
    world["clock"].now = _at("2026-11-13", "16:00")

    def boom(*_args: Any, **_kwargs: Any) -> None:
        raise ApiError(422, "validation_error", "Dữ liệu không hợp lệ.")

    monkeypatch.setattr(paper_trading, "match_pending_orders", boom)
    with pytest.raises(ApiError):
        worker.run_product_job(db_session, job="match-paper-orders", as_of=MATCH_DAY, now=world["clock"].now)
    runs = _runs(db_session)
    assert [r.status for r in runs] == ["failed"]
    assert runs[0].finished_at is not None
