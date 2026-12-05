"""Seed demo v2 (cli seed-demo-v2) trên PostgreSQL: ABC/XSTC cho FX-4, nhóm lớp theo ngày tương đối,
quy tắc cảnh báo email, tin mô phỏng, và chạy lại không đổi số dòng hay ID. Dữ liệu mô phỏng.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import sessionmaker

from app import cli
from app.db.models import AlertRule, Asset, NewsItem, PaperGroup, Portfolio, Transaction, User
from tests.conftest import PASSWORD_A, START
from tests.helpers import csrf_headers, register_and_login

pytestmark = pytest.mark.postgres

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "app" / "market_data" / "data"
FIXTURE_CSV = BACKEND_DIR.parent / "docs" / "tv3" / "v2" / "fixtures" / "fx4_import.csv"
EMAIL = "demo.v2.seed@example.com"
VN_NAME = "Danh mục VN mẫu 2026"
GROUP_NAME = "Nhóm lớp V2B5 2026"
EXPECTED_ERRORS = [
    (26, "non_trading_session"),
    (27, "unknown_symbol"),
    (28, "insufficient_quantity"),
    (29, "invalid_quantity"),
    (30, "duplicate_external_id"),
]


@pytest.fixture
def seeded(pg_schema, new_client: Callable[..., TestClient], monkeypatch) -> SimpleNamespace:  # type: ignore[no-untyped-def]
    engine, _schema = pg_schema
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(cli, "session_factory_for", lambda _url: factory)
    monkeypatch.setattr(cli, "get_settings", lambda: SimpleNamespace(require_database_url=lambda: "fixture"))
    assert cli.seed_assets(DATA_DIR / "asset_catalog.json") == 0
    assert cli.import_prices(str(DATA_DIR / "price_history_demo.csv"), simulated=True) == 0
    client = new_client()
    token = register_and_login(client, EMAIL, PASSWORD_A)
    return SimpleNamespace(factory=factory, client=client, token=token)


def _seed_once() -> None:
    assert cli.seed_markets(now_override=START) == 0
    assert cli.main(["seed-demo-v2", "--email", EMAIL]) == 0


def _snapshot(factory: sessionmaker) -> dict:  # type: ignore[type-arg]
    with factory() as db:
        user = db.scalar(select(User).where(User.email == EMAIL))
        assert user is not None
        return {
            "portfolio_ids": sorted(str(i) for i in db.scalars(select(Portfolio.id))),
            "transactions": db.scalar(select(func.count()).select_from(Transaction)),
            "paper_group_ids": sorted(str(i) for i in db.scalars(select(PaperGroup.id))),
            "alert_rules": db.scalar(select(func.count()).select_from(AlertRule)),
            "assets": db.scalar(select(func.count()).select_from(Asset)),
            "news_items": db.scalar(select(func.count()).select_from(NewsItem)),
            "admin_password_hash": user.password_hash,
        }


def test_abc_asset_on_xstc_is_added_once(seeded: SimpleNamespace) -> None:
    _seed_once()
    _seed_once()
    with seeded.factory() as db:
        rows = db.scalars(select(Asset).where(Asset.symbol == "ABC")).all()
        assert len(rows) == 1, f"ABC phải có đúng 1 dòng, thực tế {len(rows)}"
        abc = rows[0]
        assert (abc.exchange, abc.currency, abc.lot_size, abc.asset_type, abc.is_active) == (
            "XSTC", "VND", 100, "stock", True,
        )


def test_fx4_preview_on_demo_vnd_portfolio_gives_25_ok_and_5_errors(seeded: SimpleNamespace) -> None:
    _seed_once()
    with seeded.factory() as db:
        pid = str(db.scalar(select(Portfolio.id).where(Portfolio.name == VN_NAME)))
        template_id = int(db.execute(text("SELECT id FROM import_templates WHERE code = 'IPRM_STANDARD'")).scalar_one())
        tx_before = db.scalar(select(func.count()).select_from(Transaction))
    response = seeded.client.post(
        f"/api/v1/portfolios/{pid}/imports",
        files={"file": ("fx4_import.csv", FIXTURE_CSV.read_bytes(), "text/csv")},
        data={"template_id": str(template_id)},
        headers=csrf_headers(seeded.token),
    )
    assert response.status_code == 202, response.text
    batch = response.json()
    assert (batch["rows_total"], batch["rows_ok"], batch["rows_error"]) == (30, 25, 5)
    assert [(item["row"], item["code"]) for item in batch["errors"]] == EXPECTED_ERRORS
    with seeded.factory() as db:
        assert db.scalar(select(func.count()).select_from(Transaction)) == tx_before


def test_paper_group_window_is_relative_to_clock_and_keeps_id(seeded: SimpleNamespace) -> None:
    _seed_once()
    today = datetime.now(UTC).date()
    with seeded.factory() as db:
        group = db.scalar(select(PaperGroup).where(PaperGroup.name == GROUP_NAME))
        assert group is not None
        group_id = group.id
        assert group.start_date < today, f"start_date {group.start_date} phải trước hôm nay {today}"
        assert group.end_date >= today + timedelta(days=60), f"end_date {group.end_date} phải cách hôm nay ≥ 60 ngày"

    # Chạy lại: không tạo nhóm mới, giữ ID; cửa sổ vẫn hợp lệ.
    _seed_once()
    with seeded.factory() as db:
        assert db.scalars(select(PaperGroup).where(PaperGroup.name == GROUP_NAME)).all()[0].id == group_id
        assert db.scalar(select(func.count()).select_from(PaperGroup).where(PaperGroup.name == GROUP_NAME)) == 1

    # Nhóm cũ còn ngày cố định (2026-11-30): lần chạy sau phải đưa về cửa sổ tương đối, vẫn giữ ID.
    with seeded.factory() as db:
        db.execute(
            text("UPDATE paper_groups SET start_date = :s, end_date = :e WHERE id = :id"),
            {"s": date(2026, 10, 12), "e": date(2026, 11, 30), "id": group_id},
        )
        db.commit()
    _seed_once()
    today = datetime.now(UTC).date()
    with seeded.factory() as db:
        group = db.get(PaperGroup, group_id)
        assert group is not None
        assert group.start_date < today
        assert group.end_date >= today + timedelta(days=60)


def test_email_alert_rule_is_added_once_and_follows_service_rules(seeded: SimpleNamespace) -> None:
    _seed_once()
    _seed_once()
    with seeded.factory() as db:
        user = db.scalar(select(User).where(User.email == EMAIL))
        msa_id = db.scalar(select(Asset.id).where(Asset.symbol == "MSA"))
        rules = [
            r for r in db.scalars(select(AlertRule).where(AlertRule.user_id == user.id)).all()
            if list(r.channels) == ["email"]
        ]
        assert len(rules) == 1, f"quy tắc kênh email phải có đúng 1 dòng, thực tế {len(rules)}"
        rule = rules[0]
        assert rule.kind == "price_change"
        assert rule.asset_id == msa_id
        assert rule.portfolio_id is None
        assert rule.is_active is True


def test_simulated_news_items_are_added_once(seeded: SimpleNamespace) -> None:
    _seed_once()
    _seed_once()
    with seeded.factory() as db:
        items = db.scalars(select(NewsItem)).all()
        assert len(items) == 3, f"phải có 3 tin mô phỏng, thực tế {len(items)}"
        assert all(item.is_simulated is True for item in items)


def test_second_run_keeps_counts_ids_and_admin_hash(seeded: SimpleNamespace) -> None:
    _seed_once()
    first = _snapshot(seeded.factory)
    _seed_once()
    second = _snapshot(seeded.factory)
    assert second == first


def test_seeded_price_change_rules_respect_the_service_scope_and_fix_legacy_rows(seeded: SimpleNamespace) -> None:
    """price_change chỉ nhận asset_id (services/alerts). Dòng seed cũ còn portfolio_id thì được đưa về đúng phạm vi,
    giữ nguyên ID."""
    _seed_once()
    with seeded.factory() as db:
        rule = db.scalar(select(AlertRule).where(AlertRule.kind == "price_change", AlertRule.channels == ["in_app"]))
        assert rule is not None and rule.portfolio_id is None and rule.asset_id is not None
        rule_id = rule.id
        # Dựng lại đúng dòng do bản seed cũ ghi.
        rule.portfolio_id = db.scalar(select(Portfolio.id).where(Portfolio.name == VN_NAME))
        db.commit()

    _seed_once()

    with seeded.factory() as db:
        rules = db.scalars(select(AlertRule).where(AlertRule.kind == "price_change")).all()
        assert all(item.portfolio_id is None for item in rules)
        assert rule_id in {item.id for item in rules} and len(rules) == 2
