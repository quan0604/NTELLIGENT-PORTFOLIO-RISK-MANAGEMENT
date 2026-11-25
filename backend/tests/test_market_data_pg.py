"""Nạp giá T06 vào PostgreSQL thật: khóa duy nhất, số đếm, ghi price_sync_runs, rollback lô (T06 + TV2).

Cần DATABASE_URL_TEST. Mỗi ca dùng một schema mới, được tạo bằng alembic upgrade head.
"""

from __future__ import annotations

import json
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Asset, PriceHistory, PriceSyncRun
from app.market_data.calendar import XNYSCalendar, load_demo_calendar
from app.market_data.catalog import DATA_DIR, load_demo_catalog
from app.market_data.service import ensure_catalog_assets, run_csv_import
from app.market_data.sql_repository import (
    SqlPriceHistoryRepository,
    UnknownAssetError,
)
from app.market_data.types import PriceKey, PriceRecord, UpsertCounts
from app.core.clock import get_now

pytestmark = pytest.mark.postgres

Snapshot = dict[tuple[str, date], tuple[Decimal, str, bool, Any]]

BAD_FOUR_PAIRS = (
    PriceKey("AAPL", date(2026, 10, 14)),
    PriceKey("MSFT", date(2026, 10, 15)),
    PriceKey("SPY", date(2026, 10, 16)),
    PriceKey("GLD", date(2026, 10, 19)),
)


def _inputs() -> tuple[dict[str, Any], XNYSCalendar, tuple[PriceKey, ...]]:
    catalog = load_demo_catalog()
    calendar = load_demo_calendar()
    expected = tuple(
        PriceKey(symbol=symbol, session_date=session)
        for symbol in catalog
        for session in sorted(calendar.sessions)
    )
    return catalog, calendar, expected


def _csv(name: str) -> str:
    return (DATA_DIR / name).read_text(encoding="utf-8")


def _snapshot(db: Session) -> Snapshot:
    """Đọc trực tiếp bảng giá, kèm mã, ngày, giá, nguồn, cờ mô phỏng và lượt đã ghi dòng đó."""
    db.expire_all()
    rows = db.execute(
        select(
            Asset.symbol,
            PriceHistory.session_date,
            PriceHistory.close,
            PriceHistory.source,
            PriceHistory.is_simulated,
            PriceHistory.sync_run_id,
        ).join(Asset, Asset.id == PriceHistory.asset_id)
    ).all()
    return {(symbol, day): (close, source, sim, run) for symbol, day, close, source, sim, run in rows}


def _seed_assets(db: Session) -> dict[str, Asset]:
    ensure_catalog_assets(db, load_demo_catalog())
    db.commit()
    return {asset.symbol: asset for asset in db.scalars(select(Asset)).all()}


def _expect_integrity(db: Session, obj: object) -> None:
    db.add(obj)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


# ---------------------------------------------------------------- ba lượt trên DB sạch (đối chiếu bàn giao)


def test_three_runs_on_clean_db_match_handover_counts_and_prices(db_session: Session) -> None:
    catalog, calendar, expected = _inputs()
    assert db_session.scalar(select(PriceHistory.id).limit(1)) is None

    first = run_csv_import(
        db_session,
        csv_text=_csv("price_history_demo.csv"),
        catalog=catalog,
        calendar=calendar,
        is_simulated=True,
        expected_pairs=expected,
    )
    assert first.status == "success"
    assert first.counts == UpsertCounts(inserted=20, updated=0, unchanged=0)
    snap1 = _snapshot(db_session)
    assert len(snap1) == 20
    assert all(run == first.run_id and sim and src == "fixture" for _, src, sim, run in snap1.values())

    second = run_csv_import(
        db_session,
        csv_text=_csv("price_history_demo.csv"),
        catalog=catalog,
        calendar=calendar,
        is_simulated=True,
        expected_pairs=expected,
    )
    assert second.status == "success"
    assert second.counts == UpsertCounts(inserted=0, updated=0, unchanged=20)
    assert _snapshot(db_session) == snap1

    third = run_csv_import(
        db_session,
        csv_text=_csv("price_history_demo_corrected.csv"),
        catalog=catalog,
        calendar=calendar,
        is_simulated=True,
        expected_pairs=expected,
    )
    assert third.status == "success"
    assert third.counts == UpsertCounts(inserted=0, updated=1, unchanged=19)

    snap3 = _snapshot(db_session)
    assert len(snap3) == 20
    changed = {key for key in snap3 if snap3[key] != snap1[key]}
    assert changed == {("AAPL", date(2026, 10, 14))}
    close, source, sim, run = snap3[("AAPL", date(2026, 10, 14))]
    assert (close, source, sim, run) == (Decimal("102.50"), "fixture", True, third.run_id)
    assert snap1[("AAPL", date(2026, 10, 14))][0] == Decimal("102.00")

    runs = db_session.scalars(select(PriceSyncRun).order_by(PriceSyncRun.started_at)).all()
    assert [(r.status, r.records_upserted, r.records_rejected, r.missing) for r in runs] == [
        ("success", 20, 0, []),
        ("success", 0, 0, []),
        ("success", 1, 0, []),
    ]
    assert all(r.trigger == "manual_csv" and r.source == "csv" and r.symbols_requested == 4 for r in runs)
    assert all(r.finished_at is not None and r.last_error is None for r in runs)


# ---------------------------------------------------------------- ca dữ liệu sai và ca thiếu phiên


def test_invalid_rows_run_writes_no_price_and_records_rejections(db_session: Session) -> None:
    catalog, calendar, _ = _inputs()
    report = run_csv_import(
        db_session,
        csv_text=_csv("price_history_demo_invalid_rows.csv"),
        catalog=catalog,
        calendar=calendar,
        is_simulated=True,
        expected_pairs=BAD_FOUR_PAIRS,
    )
    assert report.status == "failed"
    assert report.counts == UpsertCounts()
    assert _snapshot(db_session) == {}

    run = db_session.get(PriceSyncRun, report.run_id)
    assert run is not None and run.status == "failed"
    assert run.records_rejected == 6
    assert run.records_upserted == 0
    assert run.last_error == (
        "Từ chối dòng: non_finite_close x2, non_positive_close x2, not_xnys_session x1, unknown_symbol x1"
    )
    # Importer sắp xếp theo (mã, ngày): AAPL, GLD, MSFT, SPY.
    assert run.missing == [
        {"symbol": "AAPL", "date": "2026-10-14"},
        {"symbol": "GLD", "date": "2026-10-19"},
        {"symbol": "MSFT", "date": "2026-10-15"},
        {"symbol": "SPY", "date": "2026-10-16"},
    ]


def test_missing_session_run_writes_19_and_records_missing_pair(db_session: Session) -> None:
    catalog, calendar, expected = _inputs()
    report = run_csv_import(
        db_session,
        csv_text=_csv("price_history_demo_missing_session.csv"),
        catalog=catalog,
        calendar=calendar,
        is_simulated=True,
        expected_pairs=expected,
    )
    assert report.status == "partial"
    assert report.counts == UpsertCounts(inserted=19, updated=0, unchanged=0)
    assert len(_snapshot(db_session)) == 19
    assert (("GLD", date(2026, 10, 15))) not in _snapshot(db_session)

    run = db_session.get(PriceSyncRun, report.run_id)
    assert run is not None
    assert run.status == "partial"
    assert run.records_upserted == 19
    assert run.records_rejected == 0
    assert run.missing == [{"symbol": "GLD", "date": "2026-10-15"}]
    assert run.last_error is None


# ---------------------------------------------------------------- lỗi ghi giữa lô phải rollback


def test_injected_write_error_mid_batch_rolls_back_whole_batch(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    catalog, calendar, expected = _inputs()
    real_execute = db_session.execute
    state = {"price_writes": 0}

    def flaky_execute(statement: Any, *args: Any, **kwargs: Any) -> Any:
        table = getattr(getattr(statement, "table", None), "name", None)
        if table == "price_history":
            state["price_writes"] += 1
            if state["price_writes"] == 5:
                raise RuntimeError("lỗi giả lập ở dòng thứ 5")
        return real_execute(statement, *args, **kwargs)

    monkeypatch.setattr(db_session, "execute", flaky_execute)
    with pytest.raises(RuntimeError, match="lỗi giả lập"):
        run_csv_import(
            db_session,
            csv_text=_csv("price_history_demo.csv"),
            catalog=catalog,
            calendar=calendar,
            is_simulated=True,
            expected_pairs=expected,
        )
    monkeypatch.undo()

    assert state["price_writes"] == 5
    assert _snapshot(db_session) == {}, "bốn dòng đã ghi trước đó phải bị rollback"
    run = db_session.scalars(select(PriceSyncRun)).one()
    assert run.status == "failed"
    assert run.records_upserted == 0
    assert run.last_error == "Lỗi khi nạp giá: RuntimeError"
    assert run.finished_at is not None


def test_database_numeric_overflow_mid_batch_rolls_back_earlier_rows(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Bộ nhập CSV từ chối 1E+20 trước khi tới DB (out_of_range, xem csv_importer.MAX_CLOSE_VALUE_EXCLUSIVE).
    # Test này kiểm lớp phòng vệ ở DB, nên nới ngưỡng phân tích để dòng vượt numeric(24,8) đi tới DB.
    from app.market_data import csv_importer

    monkeypatch.setattr(csv_importer, "MAX_CLOSE_VALUE_EXCLUSIVE", Decimal("1E30"))
    catalog, calendar, _ = _inputs()
    overflow = (
        "symbol,session_date,close,source\n"
        "AAPL,2026-10-13,100.00,fixture\n"
        "AAPL,2026-10-14,102.00,fixture\n"
        "AAPL,2026-10-15,1E+20,fixture\n"
        "AAPL,2026-10-16,103.00,fixture\n"
    )
    with pytest.raises(DataError):
        run_csv_import(
            db_session,
            csv_text=overflow,
            catalog=catalog,
            calendar=calendar,
            is_simulated=True,
        )
    assert _snapshot(db_session) == {}
    run = db_session.scalars(select(PriceSyncRun)).one()
    assert (run.status, run.last_error) == ("failed", "Lỗi khi nạp giá: DataError")


def test_too_many_decimals_reject_the_row_without_rounding(db_session: Session) -> None:
    """F1: giá có 9 chữ số thập phân bị từ chối theo dòng (không làm tròn, không ghi). Không còn dòng hợp lệ nên failed."""
    catalog, calendar, _ = _inputs()
    text_csv = "symbol,session_date,close,source\nAAPL,2026-10-13,100.123456789,fixture\n"
    report = run_csv_import(
        db_session,
        csv_text=text_csv,
        catalog=catalog,
        calendar=calendar,
        is_simulated=True,
    )
    assert report.status == "failed"
    assert [issue.code for issue in report.rejected_issues] == ["too_many_decimals"]
    assert _snapshot(db_session) == {}
    run = db_session.scalars(select(PriceSyncRun)).one()
    assert (run.status, run.records_rejected, run.last_error) == ("failed", 1, "Từ chối dòng: too_many_decimals x1")


# ---------------------------------------------------------------- ràng buộc của PostgreSQL (không dựa vào Python)


def test_database_enforces_unique_asset_and_session(db_session: Session) -> None:
    assets = _seed_assets(db_session)
    aapl = assets["AAPL"]
    run_id = None
    db_session.add(PriceHistory(asset_id=aapl.id, session_date=date(2026, 10, 13), close=Decimal("1"), source="fixture", is_simulated=True, sync_run_id=run_id, updated_at=get_now()))
    db_session.commit()
    _expect_integrity(
        db_session,
        PriceHistory(asset_id=aapl.id, session_date=date(2026, 10, 13), close=Decimal("2"), source="fixture", is_simulated=True, sync_run_id=run_id, updated_at=get_now()),
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"close": Decimal("0")},
        {"close": Decimal("-1")},
        {"source": "bogus"},
        {"source": "fixture", "is_simulated": False},
    ],
)
def test_database_rejects_bad_price_rows(db_session: Session, overrides: dict[str, Any]) -> None:
    aapl = _seed_assets(db_session)["AAPL"]
    base: dict[str, Any] = {
        "asset_id": aapl.id,
        "session_date": date(2026, 10, 13),
        "close": Decimal("100"),
        "source": "csv",
        "is_simulated": False,
        "sync_run_id": None,
        "updated_at": get_now(),
    }
    base.update(overrides)
    _expect_integrity(db_session, PriceHistory(**base))


def test_database_rejects_unknown_asset_type_and_lowercase_symbol(db_session: Session) -> None:
    _expect_integrity(
        db_session,
        Asset(symbol="XYZ", name="X", asset_type="bond", sector="s", currency="USD", exchange="e", is_active=True),
    )
    _expect_integrity(
        db_session,
        Asset(symbol="xyz", name="X", asset_type="stock", sector="s", currency="USD", exchange="e", is_active=True),
    )


def test_database_rejects_unknown_run_status(db_session: Session) -> None:
    _expect_integrity(
        db_session,
        PriceSyncRun(
            id=uuid.uuid4(),
            trigger="manual_csv",
            source="csv",
            status="done",
            started_at=get_now(),
            symbols_requested=0,
            records_upserted=0,
            records_rejected=0,
            missing=[],
        ),
    )


def test_decimal_prices_round_trip_exactly(db_session: Session) -> None:
    aapl = _seed_assets(db_session)["AAPL"]
    db_session.add(
        PriceHistory(asset_id=aapl.id, session_date=date(2026, 10, 13), close=Decimal("102.50"), source="csv", is_simulated=False, sync_run_id=None, updated_at=get_now())
    )
    db_session.commit()
    db_session.expire_all()
    stored = db_session.scalars(select(PriceHistory)).one()
    assert stored.close == Decimal("102.50")
    assert isinstance(stored.close, Decimal)


# ---------------------------------------------------------------- ánh xạ symbol -> asset_id


def test_unknown_symbol_raises_before_any_write(db_session: Session) -> None:
    _seed_assets(db_session)
    repository = SqlPriceHistoryRepository(db_session, sync_run_id=None, updated_at=get_now())
    with pytest.raises(UnknownAssetError, match="ZZZ"):
        repository.upsert_by_symbol_and_session_date(
            [PriceRecord("AAPL", date(2026, 10, 13), Decimal("100"), "fixture", True), PriceRecord("ZZZ", date(2026, 10, 13), Decimal("10"), "fixture", True)]
        )
    db_session.rollback()
    assert _snapshot(db_session) == {}


def test_repository_counts_insert_update_and_unchanged(db_session: Session) -> None:
    _seed_assets(db_session)
    repository = SqlPriceHistoryRepository(db_session, sync_run_id=None, updated_at=get_now())
    day = date(2026, 10, 13)
    first = repository.upsert_by_symbol_and_session_date(
        [PriceRecord("AAPL", day, Decimal("100.00"), "fixture", True)]
    )
    again = repository.upsert_by_symbol_and_session_date(
        [PriceRecord("AAPL", day, Decimal("100.00"), "fixture", True)]
    )
    changed = repository.upsert_by_symbol_and_session_date(
        [PriceRecord("AAPL", day, Decimal("101.00"), "fixture", True)]
    )
    db_session.commit()
    assert first == UpsertCounts(inserted=1, updated=0, unchanged=0)
    assert again == UpsertCounts(inserted=0, updated=0, unchanged=1)
    assert changed == UpsertCounts(inserted=0, updated=1, unchanged=0)
    assert len(_snapshot(db_session)) == 1


def test_cli_import_prices_runs_against_configured_database(
    pg_schema: tuple[object, str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Lệnh import-prices đọc DATABASE_URL từ cấu hình và trả mã thoát theo trạng thái lượt."""
    from app import cli
    from app.core.config import Settings
    from tests.conftest import PG_URL, TEST_SECRET

    _engine, schema = pg_schema
    # Lệnh CLI không nhận schema riêng, nên đặt search_path trong URL để ghi vào schema của ca test.
    separator = "&" if PG_URL and "?" in PG_URL else "?"
    url = f"{PG_URL}{separator}options=-csearch_path%3D{schema}"
    monkeypatch.setattr(
        "app.cli.get_settings",
        lambda: Settings(_env_file=None, secret_key=TEST_SECRET, database_url=url, cookie_secure=True),
    )
    code = cli.main(["import-prices", "--file", str(DATA_DIR / "price_history_demo.csv"), "--simulated"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "inserted=20" in out and "status=success" in out


# ---------------------------------------------------------------- sector null từ catalog đến PostgreSQL


NULL_SECTOR_ASSET = {
    "symbol": "NOSEC",
    "name": "Công ty không có ngành",
    "asset_type": "stock",
    "sector": None,
    "currency": "USD",
    "exchange": "NASDAQ",
}


def _catalog_with_null_sector(tmp_path: Path) -> dict[str, Any]:
    payload = json.loads((DATA_DIR / "asset_catalog.json").read_text(encoding="utf-8"))
    payload["assets"].append(NULL_SECTOR_ASSET)
    path = tmp_path / "catalog_null_sector.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return load_demo_catalog(path)


def test_catalog_null_sector_is_stored_as_sql_null_not_string(db_session: Session, tmp_path: Path) -> None:
    catalog = _catalog_with_null_sector(tmp_path)
    assert catalog["NOSEC"].sector is None

    ensure_catalog_assets(db_session, catalog)
    db_session.commit()
    row = db_session.execute(text("SELECT sector IS NULL, sector FROM assets WHERE symbol = 'NOSEC'")).one()
    assert row == (True, None), "sector null phải là SQL NULL, không phải chuỗi 'None'"


def test_null_sector_asset_takes_prices_and_demo_sectors_stay(db_session: Session, tmp_path: Path) -> None:
    catalog = _catalog_with_null_sector(tmp_path)
    _, calendar, expected = _inputs()
    report = run_csv_import(
        db_session,
        csv_text=_csv("price_history_demo.csv"),
        catalog=catalog,
        calendar=calendar,
        is_simulated=True,
        expected_pairs=expected,
    )
    assert report.status == "success"
    assert report.counts == UpsertCounts(inserted=20, updated=0, unchanged=0)

    repository = SqlPriceHistoryRepository(db_session, sync_run_id=None, updated_at=get_now())
    counts = repository.upsert_by_symbol_and_session_date(
        [PriceRecord("NOSEC", date(2026, 10, 13), Decimal("10.00"), "fixture", True)]
    )
    db_session.commit()
    assert counts == UpsertCounts(inserted=1, updated=0, unchanged=0)

    sectors = dict(db_session.execute(select(Asset.symbol, Asset.sector)).all())
    assert sectors == {
        "AAPL": "Information Technology",
        "MSFT": "Information Technology",
        "SPY": "Broad Market",
        "GLD": "Gold",
        "NOSEC": None,
    }
    price = db_session.execute(
        text(
            "SELECT p.close FROM price_history p JOIN assets a ON a.id = p.asset_id "
            "WHERE a.symbol = 'NOSEC' AND p.session_date = '2026-10-13'"
        )
    ).scalar_one()
    assert price == Decimal("10.00000000")


# ---------------------------------------------------------------- CHECK currency = 'USD' ở tầng DB


def test_database_stores_usd_asset_with_null_sector(db_session: Session) -> None:
    db_session.add(
        Asset(symbol="USDX", name="Mã USD", asset_type="stock", sector=None, currency="USD", exchange="XNYS", is_active=True)
    )
    db_session.commit()
    db_session.expire_all()
    stored = db_session.execute(text("SELECT currency, sector IS NULL FROM assets WHERE symbol = 'USDX'")).one()
    assert stored == ("USD", True)


def test_database_rejects_non_usd_currency_even_outside_orm(db_session: Session) -> None:
    _seed_assets(db_session)
    with pytest.raises(IntegrityError, match="ck_assets_currency"):
        db_session.execute(
            text(
                "INSERT INTO assets (symbol, name, asset_type, sector, currency, exchange, is_active) "
                "VALUES ('EURX', 'Mã EUR', 'stock', 'Gold', 'EUR', 'XNYS', true)"
            )
        )
    db_session.rollback()
    _expect_integrity(
        db_session,
        Asset(symbol="EURY", name="Mã EUR", asset_type="stock", sector="Gold", currency="EUR", exchange="XNYS", is_active=True),
    )
    assert db_session.scalar(select(Asset.symbol).where(Asset.symbol.in_(["EURX", "EURY"]))) is None


def test_price_import_keeps_seeded_asset_metadata(db_session: Session) -> None:
    # Danh mục seed-assets (T08) có SPY sector NULL, sàn ARCX. Danh mục demo của T06 ghi SPY là
    # "Broad Market", sàn NYSE Arca. Nạp giá không được ghi đè metadata đã có.
    db_session.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, sector, currency, exchange, is_active) "
            "VALUES ('SPY', 'SPDR S&P 500 ETF', 'etf', NULL, 'USD', 'ARCX', true)"
        )
    )
    db_session.commit()
    ensure_catalog_assets(db_session, load_demo_catalog())
    db_session.commit()
    stored = db_session.execute(text("SELECT sector IS NULL, exchange FROM assets WHERE symbol = 'SPY'")).one()
    assert stored == (True, "ARCX")
