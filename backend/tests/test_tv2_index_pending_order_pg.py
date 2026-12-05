"""V2S-F2 · lệnh giấy đang chờ trỏ tới chỉ số tham chiếu không được khớp thành giao dịch.

Lệnh loại này có thể đã đặt trước bản chặn lúc đặt lệnh (seed-markets đã tạo tài sản chỉ số). Khi khớp lệnh, nó bị
từ chối với reject_reason=unknown_asset; lệnh cổ phiếu trong cùng lượt vẫn khớp. Dữ liệu mô phỏng.
"""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.services import paper_trading
from tests.conftest import FakeClock
from tests.test_tv2_index_not_tradable_pg import _post, world  # noqa: F401

pytestmark = pytest.mark.postgres

MATCH_DAY = date(2026, 11, 18)


def test_pending_order_on_an_index_is_rejected_at_matching(world: dict[str, Any], clock: FakeClock) -> None:
    group = _post(
        world,
        "/api/v1/paper-groups",
        {"name": "Lớp lệnh chờ", "start_cash": "100000000", "currency": "VND", "start_date": "2026-11-02", "end_date": "2026-12-31"},
    )
    assert group.status_code == 201, group.text
    path = f"/api/v1/portfolios/{group.json()['portfolio_id']}/paper-orders"
    orders = []
    for _ in range(2):
        placed = _post(world, path, {"asset_id": str(world["ids"]["vn_stock"]), "side": "buy", "quantity": "100"})
        assert placed.status_code == 201, placed.text
        orders.append(int(placed.json()["id"]))
    db = world["db"]
    # Lệnh đầu được trỏ sang chỉ số: đúng trạng thái của lệnh đặt trước khi có bản chặn.
    db.execute(text("update paper_orders set asset_id = :a where id = :o"), {"a": world["ids"]["vn_index"], "o": orders[0]})
    for asset in (world["ids"]["vn_index"], world["ids"]["vn_stock"]):
        for day in (date(2026, 11, 16), date(2026, 11, 17)):
            db.execute(
                text(
                    "insert into price_history (asset_id, session_date, close, source, is_simulated, currency)"
                    " values (:a, :d, 1000, 'fixture', true, 'VND') on conflict do nothing"
                ),
                {"a": asset, "d": day},
            )
    db.commit()
    clock.now = datetime.combine(MATCH_DAY, time(18, 0), tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))

    summary = paper_trading.match_pending_orders(db, as_of=MATCH_DAY, now=clock.now)

    db.rollback()
    states = db.execute(text("select status, reject_reason, transaction_id is null from paper_orders order by id")).all()
    assert [tuple(row) for row in states] == [("rejected", "unknown_asset", True), ("filled", None, False)]
    traded = db.execute(
        text("select a.asset_type from transactions t join assets a on a.id = t.asset_id where t.type = 'buy'")
    ).scalars().all()
    assert traded == ["stock"]
    assert (summary["pending_seen"], summary["filled"], summary["rejected"], summary["still_pending"]) == (2, 1, 1, 0)

    again = paper_trading.match_pending_orders(db, as_of=MATCH_DAY, now=clock.now)
    assert (again["pending_seen"], again["filled"], again["rejected"]) == (0, 0, 0)
