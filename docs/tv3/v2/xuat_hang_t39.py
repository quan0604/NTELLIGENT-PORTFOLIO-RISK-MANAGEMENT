"""Sinh hàng đối chiếu T39 (phần backend) cho FX-1…FX-7: kỳ vọng, engine và API.

- Kỳ vọng: fixtures/answers_v2.json (không đổi).
- Engine: đo trực tiếp bằng sổ đa tiền tệ (app.analytics.multicurrency), không qua HTTP.
- API: dựng một PostgreSQL schema riêng bằng migration thật, nạp dữ liệu của ca, gọi endpoint qua TestClient.
  Cần DATABASE_URL_TEST; thiếu thì mọi ô API ghi chua_do kèm lý do.
- Ô không đo được ghi "chua_do" và "ly_do". Không điền số ước lượng.
- Không đưa khóa đầu vào làm đáp án (id, valuation_date, sequence, date, symbol, type, price).
- Cột ui ghi "cho TV1": đối chiếu UI thuộc TV1 và không đo ở đây.

Chạy từ thư mục repo, bằng venv backend (ví dụ):
  backend/.venv/Scripts/python docs/tv3/v2/xuat_hang_t39.py --package GOI.zip --sha <SHA40> --out hang-doi-chieu.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections.abc import Callable
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[2] / "backend"
sys.path.insert(0, str(BACKEND))

from app.analytics.fx_convert import lookup  # noqa: E402
from app.analytics.multicurrency import Book, Listing, percent_display, twr_between  # noqa: E402
from tests.test_v2_engine_fx import FIXTURES, _events, _prices, _rates, _schedule, _sessions, load  # noqa: E402

UI_CHO_TV1 = "cho TV1"
CHUA_DO = "chua_do"
ANSWERS = json.loads((FIXTURES / "answers_v2.json").read_text(encoding="utf-8"))["cases"]
DEMO_FEES = json.loads((BACKEND / "app" / "market_data" / "data" / "fee_schedules_demo.json").read_text(encoding="utf-8"))
PG_URL = os.environ.get("DATABASE_URL_TEST") or None
EMAIL = "t39.backend@example.com"


class Chua(Exception):
    """Ô không đo được. Thông điệp là lý do ghi vào hàng."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def jsonable(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    return value


def measure(fn: Callable[[], Any]) -> tuple[Any, str | None]:
    try:
        return jsonable(fn()), None
    except Chua as exc:
        return CHUA_DO, exc.reason
    except Exception as exc:  # lỗi đo: ghi loại lỗi, không điền số
        return CHUA_DO, f"lỗi khi đo: {type(exc).__name__}: {str(exc)[:160]}"


ROWS: list[dict[str, Any]] = []


def emit(case: str, check: str, expected: Any, *, numeric: bool, engine: Any, api: Any) -> None:
    """engine/api: hàm đo, hoặc chuỗi lý do khi layer này không đo được (ghi chua_do)."""
    row: dict[str, Any] = {"case": case, "check": check, "expected": jsonable(expected), "numeric": numeric, "ui": UI_CHO_TV1}
    reasons = {}
    for layer, source in (("engine", engine), ("api", api)):
        if isinstance(source, str):
            row[layer], reason = CHUA_DO, source
        else:
            row[layer], reason = measure(source)
        if reason:
            reasons[layer] = reason
    if reasons:
        row["ly_do"] = reasons
    ROWS.append(row)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


# ----------------------------------------------------------------- bộ nhớ đo API theo ca
API: dict[str, dict[str, Any]] = {}
API_ERR: dict[str, str] = {}


def api_get(case: str, name: str) -> Any:
    if case in API_ERR:
        raise Chua(API_ERR[case])
    if name not in API.get(case, {}):
        raise Chua(f"không có số đo API '{name}'")
    value = API[case][name]
    if isinstance(value, dict) and "__http__" in value:  # API trả mã lỗi: ghi mã, không điền số
        raise Chua(f"API trả HTTP {value['__http__']} cho '{name}': {value['__chi_tiet__']}")
    return value


# ----------------------------------------------------------------- dựng PostgreSQL và gọi API
def pg_run(case: str, email: str, seed: Callable[[Any], None], steps: Callable[[Any, str, Any], dict[str, Any]]) -> None:
    from alembic import command
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker

    from app.core.clock import get_now
    from app.core.config import Settings, get_settings
    from app.db.session import get_db
    from app.main import create_app
    from tests.conftest import (
        PASSWORD_A,
        TEST_ORIGIN,
        TEST_SECRET,
        FakeClock,
        _alembic_config,
        create_test_schema,
        drop_test_schema,
        make_schema_engine,
    )
    from tests.helpers import register_and_login

    schema = create_test_schema()
    engine = make_schema_engine(schema)
    try:
        with engine.connect() as conn:
            cfg = _alembic_config()
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
            conn.commit()
        factory = sessionmaker(bind=engine, expire_on_commit=False)
        settings = Settings(
            _env_file=None, secret_key=TEST_SECRET, database_url=PG_URL, cookie_secure=True,
            allowed_origins=TEST_ORIGIN, session_idle_minutes=30, session_absolute_hours=168,
            login_max_attempts=5, login_lock_minutes=15,
        )
        app = create_app()

        def override_db():
            db = factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_settings] = lambda: settings
        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_now] = FakeClock()
        client = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)
        token = register_and_login(client, email, PASSWORD_A)
        db = factory()
        try:
            seed(db)
            API[case] = steps(client, token, db)
        finally:
            db.close()
    finally:
        engine.dispose()
        drop_test_schema(schema)


def _asset(db: Any, symbol: str, currency: str, exchange: str) -> int:
    from sqlalchemy import text

    db.execute(
        text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size) "
            "VALUES (:s, :n, 'stock', :c, :e, true, 1)"
        ),
        {"s": symbol, "n": f"Demo {symbol}", "c": currency, "e": exchange},
    )
    return int(db.execute(text("SELECT id FROM assets WHERE symbol = :s"), {"s": symbol}).scalar_one())


def _price(db: Any, asset_id: int, day: str, close: str) -> None:
    from sqlalchemy import text

    db.execute(
        text("INSERT INTO price_history (asset_id, session_date, close, source, is_simulated) VALUES (:a, :d, :c, 'fixture', true)"),
        {"a": asset_id, "d": date.fromisoformat(day), "c": close},
    )


def _fx(db: Any, day: str, rate: str) -> None:
    from sqlalchemy import text

    db.execute(
        text("INSERT INTO fx_rates (base, quote, rate_date, rate, source, is_simulated) VALUES ('USD', 'VND', :d, :r, 'fixture', true)"),
        {"d": date.fromisoformat(day), "r": rate},
    )


def _xstc_world(db: Any, case_json: dict[str, Any], symbol: str) -> int:
    """XSTC: lịch phiên, biểu phí demo đúng tệp demo của dự án, tài sản và giá theo fixture."""
    from sqlalchemy import text

    for day in case_json["sessions"]:
        db.execute(text("INSERT INTO trading_calendars (calendar_id, session_date, is_half_day) VALUES ('XSTC', :d, false)"),
                   {"d": date.fromisoformat(day)})
    item = next(s for s in DEMO_FEES["schedules"] if s["exchange_mic"] == "XSTC")
    db.execute(
        text(
            "INSERT INTO fee_schedules (exchange_mic, broker_code, buy_fee_rate, sell_fee_rate, min_fee, sell_tax_rate,"
            " effective_from, is_simulated) VALUES ('XSTC', :b, :bf, :sf, :m, :t, :e, true)"
        ),
        {"b": item["broker_code"], "bf": item["buy_fee_rate"], "sf": item["sell_fee_rate"], "m": item["min_fee"],
         "t": item["sell_tax_rate"], "e": date.fromisoformat(item["effective_from"])},
    )
    asset_id = _asset(db, symbol, "VND", "XSTC")
    for event in case_json["prices"]:
        _price(db, asset_id, event["date"], event["close"])
    db.commit()
    return asset_id


def _vnd_portfolio(client: Any, token: str) -> str:
    from tests.helpers import csrf_headers

    created = client.post("/api/v1/portfolios", json={"name": "T39 backend", "base_currency": "VND"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _post(client: Any, pid: str, token: str, body: dict[str, Any]) -> None:
    from tests.helpers import csrf_headers

    response = client.post(f"/api/v1/portfolios/{pid}/transactions", json=body, headers=csrf_headers(token))
    assert response.status_code == 201, response.text


def _get(client: Any, pid: str, path: str) -> Any:
    response = client.get(f"/api/v1/portfolios/{pid}/{path}")
    if response.status_code != 200:
        raise RuntimeError(f"GET {path} trả {response.status_code}")
    return response.json()


def _get_any(client: Any, pid: str, path: str) -> dict[str, Any]:
    """Như _get nhưng không ném lỗi: mã HTTP khác 200 được giữ để hàng ghi đúng mã."""
    response = client.get(f"/api/v1/portfolios/{pid}/{path}")
    if response.status_code != 200:
        return {"__http__": response.status_code, "__chi_tiet__": response.text[:120]}
    return response.json()


def _xstc_steps(case: str, symbol: str, trades: list[dict[str, Any]], asset_id_ref: dict[str, int]) -> Callable[[Any, str, Any], dict[str, Any]]:
    def run(client: Any, token: str, db: Any) -> dict[str, Any]:
        pid = _vnd_portfolio(client, token)
        for step in trades:
            body = dict(step)
            if "asset_id" in body:
                body["asset_id"] = str(asset_id_ref[symbol])
            _post(client, pid, token, body)
        transactions = _get(client, pid, "transactions")["items"]
        return {
            "valuation_1104": _get(client, pid, "valuation?as_of=2026-11-04"),
            "holdings_1103": _get(client, pid, "holdings?as_of=2026-11-03"),
            "holdings_1104": _get(client, pid, "holdings?as_of=2026-11-04"),
            "transactions": transactions,
        }

    return run


# ----------------------------------------------------------------- FX-1
def fx1() -> None:
    case_json = load("fx1_fees_tax.json")
    events = _events(case_json)
    prices = _prices(case_json)
    exp = ANSWERS["FX-1"]
    sessions = {"XSTC": _sessions(case_json, "XSTC")}

    def book_upto(seq: int | None = None) -> Book:
        chosen = events if seq is None else [e for e in events if e.sequence <= seq]
        return Book("VND", {"ABC": Listing("ABC", "XSTC", "VND")}, [_schedule("XSTC", case_json)], _rates(case_json), sessions).replay(chosen)

    full = book_upto()
    buy = next(r for r in full.applied if r.type == "buy")
    sell = next(r for r in full.applied if r.type == "sell")
    after_buy = book_upto(buy.sequence)
    before_sell = book_upto(sell.sequence - 1)
    final_day = date.fromisoformat(max(case_json["sessions"]))
    val = full.valuate(final_day, prices)
    pos = full.position("ABC")

    def eng_released() -> Any:
        return before_sell.position("ABC").cost_basis_listing - pos.cost_basis_listing

    api_buy_fee = lambda: next(t for t in api_get("FX-1", "transactions") if t["type"] == "buy")["fee"]  # noqa: E731
    api_sell_fee = lambda: next(t for t in api_get("FX-1", "transactions") if t["type"] == "sell")["fee"]  # noqa: E731
    holdings_abc = lambda name, day: next(p for p in api_get("FX-1", name)["positions"] if p["symbol"] == "ABC")  # noqa: E731

    emit("FX-1", "buy.gross", exp["buy"]["gross"], numeric=True, engine=lambda: buy.gross,
         api="API không trả tiền gộp theo lệnh")
    emit("FX-1", "buy.fee", exp["buy"]["fee"], numeric=True, engine=lambda: buy.fee, api=api_buy_fee)
    emit("FX-1", "buy.tax", exp["buy"]["tax"], numeric=True, engine=lambda: buy.tax,
         api=lambda: next(t for t in api_get("FX-1", "transactions") if t["type"] == "buy")["tax"])
    emit("FX-1", "buy.cash", exp["buy"]["cash"], numeric=True, engine=lambda: buy.cash_after["VND"],
         api=lambda: api_get("FX-1", "holdings_1103")["cash"])
    emit("FX-1", "buy.cost_basis", exp["buy"]["cost_basis"], numeric=True,
         engine=lambda: after_buy.position("ABC").cost_basis_listing,
         api=lambda: holdings_abc("holdings_1103", None)["cost_basis"])
    emit("FX-1", "buy.quantity_after", exp["buy"]["quantity_after"], numeric=True, engine=lambda: buy.quantity_after,
         api=lambda: holdings_abc("holdings_1103", None)["quantity"])

    emit("FX-1", "sell.gross", exp["sell"]["gross"], numeric=True, engine=lambda: sell.gross,
         api="API không trả tiền gộp theo lệnh")
    emit("FX-1", "sell.fee", exp["sell"]["fee"], numeric=True, engine=lambda: sell.fee, api=api_sell_fee)
    emit("FX-1", "sell.tax", exp["sell"]["tax"], numeric=True, engine=lambda: sell.tax,
         api=lambda: next(t for t in api_get("FX-1", "transactions") if t["type"] == "sell")["tax"])
    emit("FX-1", "sell.net", exp["sell"]["net"], numeric=True, engine=lambda: sell.net,
         api="API không trả tiền thuần theo lệnh")
    emit("FX-1", "sell.cash", exp["sell"]["cash"], numeric=True, engine=lambda: sell.cash_after["VND"],
         api=lambda: api_get("FX-1", "valuation_1104")["cash"])
    emit("FX-1", "sell.cost_basis", exp["sell"]["cost_basis"], numeric=True, engine=lambda: pos.cost_basis_listing,
         api=lambda: holdings_abc("holdings_1104", None)["cost_basis"])
    emit("FX-1", "sell.quantity_after", exp["sell"]["quantity_after"], numeric=True, engine=lambda: sell.quantity_after,
         api=lambda: holdings_abc("holdings_1104", None)["quantity"])
    emit("FX-1", "sell.realized", exp["sell"]["realized"], numeric=True, engine=lambda: sell.realized_base,
         api="API chỉ trả lãi/lỗ đã thực hiện lũy kế, không trả theo từng lệnh")
    emit("FX-1", "sell.released_basis", exp["sell"]["released_basis"], numeric=True, engine=eng_released,
         api="API không trả giá vốn được giải phóng theo lệnh")

    emit("FX-1", "final.average_cost.ABC", exp["final"]["average_cost"]["ABC"], numeric=True,
         engine=lambda: pos.average_cost_listing, api=lambda: holdings_abc("holdings_1104", None)["average_cost"])
    emit("FX-1", "final.cash", exp["final"]["cash"], numeric=True, engine=lambda: full.cash_units()["VND"],
         api=lambda: api_get("FX-1", "valuation_1104")["cash"])
    emit("FX-1", "final.cost_basis.ABC", exp["final"]["cost_basis"]["ABC"], numeric=True,
         engine=lambda: pos.cost_basis_listing, api=lambda: holdings_abc("holdings_1104", None)["cost_basis"])
    emit("FX-1", "final.fee_total", exp["final"]["fee_total"], numeric=True, engine=lambda: full.fees["VND"],
         api=lambda: str(sum(Decimal(t["fee"]) for t in api_get("FX-1", "transactions"))))
    emit("FX-1", "final.last_positions_value", exp["final"]["last_positions_value"], numeric=True,
         engine=lambda: val.positions_value, api=lambda: api_get("FX-1", "valuation_1104")["positions_value"])
    emit("FX-1", "final.nav", exp["final"]["nav"], numeric=True, engine=lambda: val.nav,
         api=lambda: api_get("FX-1", "valuation_1104")["nav"])
    emit("FX-1", "final.positions_value", exp["final"]["positions_value"], numeric=True,
         engine=lambda: val.positions_value, api=lambda: api_get("FX-1", "valuation_1104")["positions_value"])
    emit("FX-1", "final.quantity.ABC", exp["final"]["quantity"]["ABC"], numeric=True, engine=lambda: pos.quantity,
         api=lambda: holdings_abc("holdings_1104", None)["quantity"])
    emit("FX-1", "final.realized_pnl", exp["final"]["realized_pnl"], numeric=True, engine=lambda: full.realized_base,
         api=lambda: api_get("FX-1", "valuation_1104")["realized_pnl"])
    emit("FX-1", "final.tax_total", exp["final"]["tax_total"], numeric=True, engine=lambda: full.taxes["VND"],
         api=lambda: str(sum(Decimal(t["tax"]) for t in api_get("FX-1", "transactions"))))
    emit("FX-1", "final.unrealized_pnl", exp["final"]["unrealized_pnl"], numeric=True, engine=lambda: val.unrealized_total,
         api=lambda: api_get("FX-1", "valuation_1104")["unrealized_pnl"])


def fx1_api_world() -> None:
    case_json = load("fx1_fees_tax.json")
    ref: dict[str, int] = {}

    def seed(db: Any) -> None:
        ref["ABC"] = _xstc_world(db, case_json, "ABC")

    pg_run("FX-1", EMAIL, seed, _xstc_steps("FX-1", "ABC", [
        {"type": "deposit", "trade_date": "2026-11-02", "currency": "VND", "amount": "100000000"},
        {"type": "buy", "trade_date": "2026-11-03", "asset_id": "", "quantity": "1000", "price": "25000"},
        {"type": "sell", "trade_date": "2026-11-04", "asset_id": "", "quantity": "400", "price": "30000"},
    ], ref))


# ----------------------------------------------------------------- FX-2
def fx2() -> None:
    case_json = load("fx2_stock_dividend.json")
    events = _events(case_json)
    prices = _prices(case_json)
    exp = ANSWERS["FX-2"]
    sessions = {"XSTC": _sessions(case_json, "XSTC")}

    def book_upto(seq: int | None = None) -> Book:
        chosen = events if seq is None else [e for e in events if e.sequence <= seq]
        return Book("VND", {"XYZ": Listing("XYZ", "XSTC", "VND")}, [_schedule("XSTC", case_json)], _rates(case_json), sessions).replay(chosen)

    full = book_upto()
    buy = next(r for r in full.applied if r.type == "buy")
    div_row = next(r for r in full.applied if r.type == "stock_dividend")
    sell = next(r for r in full.applied if r.type == "sell")
    after_buy = book_upto(buy.sequence)
    after_div = book_upto(div_row.sequence)
    before_sell = book_upto(sell.sequence - 1)
    final_day = date.fromisoformat(max(case_json["sessions"]))
    val = full.valuate(final_day, prices)
    pos = full.position("XYZ")
    xyz = lambda name: next(p for p in api_get("FX-2", name)["positions"] if p["symbol"] == "XYZ")  # noqa: E731
    chua_state = "API không có trạng thái sau cổ tức riêng: chỉ có số theo ngày, và ngày 11-04 đã gồm cả lệnh bán"

    emit("FX-2", "after_buy.cash", exp["after_buy"]["cash"], numeric=True,
         engine=lambda: after_buy.cash_units()["VND"], api=lambda: api_get("FX-2", "holdings_1103")["cash"])
    emit("FX-2", "after_buy.cost_basis", exp["after_buy"]["cost_basis"], numeric=True,
         engine=lambda: after_buy.position("XYZ").cost_basis_listing, api=lambda: xyz("holdings_1103")["cost_basis"])
    emit("FX-2", "after_buy.quantity_after", exp["after_buy"]["quantity_after"], numeric=True,
         engine=lambda: buy.quantity_after, api=lambda: xyz("holdings_1103")["quantity"])

    emit("FX-2", "after_dividend.cash", exp["after_dividend"]["cash"], numeric=True,
         engine=lambda: after_div.cash_units()["VND"], api=chua_state)
    emit("FX-2", "after_dividend.cost_basis", exp["after_dividend"]["cost_basis"], numeric=True,
         engine=lambda: after_div.position("XYZ").cost_basis_listing, api=chua_state)
    emit("FX-2", "after_dividend.quantity", exp["after_dividend"]["quantity"], numeric=True,
         engine=lambda: after_div.position("XYZ").quantity, api=chua_state)
    emit("FX-2", "after_dividend.quantity_added", exp["after_dividend"]["quantity_added"], numeric=True,
         engine=lambda: after_div.position("XYZ").quantity - after_buy.position("XYZ").quantity, api=chua_state)

    emit("FX-2", "after_sell.cash", exp["after_sell"]["cash"], numeric=True,
         engine=lambda: sell.cash_after["VND"], api=lambda: api_get("FX-2", "valuation_1104")["cash"])
    emit("FX-2", "after_sell.cost_basis", exp["after_sell"]["cost_basis"], numeric=True,
         engine=lambda: pos.cost_basis_listing, api=lambda: xyz("holdings_1104")["cost_basis"])
    emit("FX-2", "after_sell.fee", exp["after_sell"]["fee"], numeric=True, engine=lambda: sell.fee,
         api=lambda: next(t for t in api_get("FX-2", "transactions") if t["type"] == "sell")["fee"])
    emit("FX-2", "after_sell.gross", exp["after_sell"]["gross"], numeric=True, engine=lambda: sell.gross,
         api="API không trả tiền gộp theo lệnh")
    emit("FX-2", "after_sell.net", exp["after_sell"]["net"], numeric=True, engine=lambda: sell.net,
         api="API không trả tiền thuần theo lệnh")
    emit("FX-2", "after_sell.quantity", exp["after_sell"]["quantity"], numeric=True, engine=lambda: sell.quantity,
         api=lambda: next(t for t in api_get("FX-2", "transactions") if t["type"] == "sell")["quantity"])
    emit("FX-2", "after_sell.quantity_after", exp["after_sell"]["quantity_after"], numeric=True,
         engine=lambda: sell.quantity_after, api=lambda: xyz("holdings_1104")["quantity"])
    emit("FX-2", "after_sell.realized", exp["after_sell"]["realized"], numeric=True, engine=lambda: sell.realized_base,
         api="API chỉ trả lãi/lỗ đã thực hiện lũy kế, không trả theo từng lệnh")
    emit("FX-2", "after_sell.released_basis", exp["after_sell"]["released_basis"], numeric=True,
         engine=lambda: before_sell.position("XYZ").cost_basis_listing - pos.cost_basis_listing,
         api="API không trả giá vốn được giải phóng theo lệnh")
    emit("FX-2", "after_sell.tax", exp["after_sell"]["tax"], numeric=True, engine=lambda: sell.tax,
         api=lambda: next(t for t in api_get("FX-2", "transactions") if t["type"] == "sell")["tax"])

    emit("FX-2", "final.cash", exp["final"]["cash"], numeric=True, engine=lambda: full.cash_units()["VND"],
         api=lambda: api_get("FX-2", "valuation_1104")["cash"])
    emit("FX-2", "final.cost_basis.XYZ", exp["final"]["cost_basis"]["XYZ"], numeric=True,
         engine=lambda: pos.cost_basis_listing, api=lambda: xyz("holdings_1104")["cost_basis"])
    emit("FX-2", "final.fee_total", exp["final"]["fee_total"], numeric=True, engine=lambda: full.fees["VND"],
         api=lambda: str(sum(Decimal(t["fee"]) for t in api_get("FX-2", "transactions"))))
    emit("FX-2", "final.last_positions_value", exp["final"]["last_positions_value"], numeric=True,
         engine=lambda: val.positions_value, api=lambda: api_get("FX-2", "valuation_1104")["positions_value"])
    emit("FX-2", "final.nav", exp["final"]["nav"], numeric=True, engine=lambda: val.nav,
         api=lambda: api_get("FX-2", "valuation_1104")["nav"])
    emit("FX-2", "final.positions_value", exp["final"]["positions_value"], numeric=True,
         engine=lambda: val.positions_value, api=lambda: api_get("FX-2", "valuation_1104")["positions_value"])
    emit("FX-2", "final.quantity.XYZ", exp["final"]["quantity"]["XYZ"], numeric=True, engine=lambda: pos.quantity,
         api=lambda: xyz("holdings_1104")["quantity"])
    emit("FX-2", "final.realized_pnl", exp["final"]["realized_pnl"], numeric=True, engine=lambda: full.realized_base,
         api=lambda: api_get("FX-2", "valuation_1104")["realized_pnl"])
    emit("FX-2", "final.tax_total", exp["final"]["tax_total"], numeric=True, engine=lambda: full.taxes["VND"],
         api=lambda: str(sum(Decimal(t["tax"]) for t in api_get("FX-2", "transactions"))))
    emit("FX-2", "final.unrealized_pnl", exp["final"]["unrealized_pnl"], numeric=True, engine=lambda: val.unrealized_total,
         api=lambda: api_get("FX-2", "valuation_1104")["unrealized_pnl"])
    emit("FX-2", "unit_basis_after_dividend", exp["unit_basis_after_dividend"], numeric=True,
         engine=lambda: after_div.position("XYZ").cost_basis_listing / after_div.position("XYZ").quantity,
         api=chua_state)


def fx2_api_world() -> None:
    case_json = load("fx2_stock_dividend.json")
    ref: dict[str, int] = {}

    def seed(db: Any) -> None:
        ref["XYZ"] = _xstc_world(db, case_json, "XYZ")

    pg_run("FX-2", EMAIL, seed, _xstc_steps("FX-2", "XYZ", [
        {"type": "deposit", "trade_date": "2026-11-02", "currency": "VND", "amount": "50000000"},
        {"type": "buy", "trade_date": "2026-11-03", "asset_id": "", "quantity": "1000", "price": "20000"},
        {"type": "stock_dividend", "trade_date": "2026-11-04", "asset_id": "", "quantity": "250"},
        {"type": "sell", "trade_date": "2026-11-04", "asset_id": "", "quantity": "250", "price": "22000"},
    ], ref))


# ----------------------------------------------------------------- FX-3
def fx3() -> None:
    case_json = load("fx3_nav_fx.json")
    events = _events(case_json)
    prices = _prices(case_json)
    rates = _rates(case_json)
    exp = ANSWERS["FX-3"]
    d1, d2, d8 = (date.fromisoformat(value) for value in case_json["sessions"])
    book = Book("VND", {"XYZ": Listing("XYZ", "XNYS", "USD")}, [], rates, {"XNYS": _sessions(case_json, "XNYS")}).replay(events)
    v = {day: book.valuate(day, prices) for day in (d1, d2, d8)}
    twr = twr_between(v[d1].nav, v[d2].nav)

    def api_val(day: str) -> dict[str, Any]:
        return api_get("FX-3", f"valuation_{day}")

    def api_xyz(day: str, key: str) -> Any:
        return next(p for p in api_val(day)["positions"] if p["symbol"] == "XYZ")[key]

    def api_usd(day: str) -> Any:
        return next(c["amount"] for c in api_val(day)["cash_by_currency"] if c["currency"] == "USD")

    def api_usd_rate(day: str) -> Any:
        # holdings có fx_rate theo vị thế USD (đã kiểm khóa phản hồi); valuation không có tỷ giá.
        return next(p for p in api_get("FX-3", f"holdings_{day}")["positions"] if p["symbol"] == "XYZ")["fx_rate"]

    for day_text, day in (("2026-11-02", d1), ("2026-11-03", d2), ("2026-11-11", d8)):
        node = exp["navs"][day_text]
        emit("FX-3", f"navs.{day_text}.nav", node["nav"], numeric=True, engine=lambda day=day: v[day].nav,
             api=lambda day_text=day_text: api_val(day_text)["nav"])
        emit("FX-3", f"navs.{day_text}.cash_vnd", node["cash_vnd"], numeric=True,
             engine=lambda: book.cash_units()["VND"], api=lambda day_text=day_text: api_val(day_text)["cash"])
        emit("FX-3", f"navs.{day_text}.cash_usd", node["cash_usd"], numeric=True,
             engine=lambda: book.cash_units()["USD"], api=lambda day_text=day_text: api_usd(day_text))
        emit("FX-3", f"navs.{day_text}.price", node["price"], numeric=True,
             engine=lambda day=day: prices[("XYZ", day)], api=lambda day_text=day_text: api_xyz(day_text, "price"))
        emit("FX-3", f"navs.{day_text}.quantity", node["quantity"], numeric=True,
             engine=lambda: book.position("XYZ").quantity, api=lambda day_text=day_text: api_xyz(day_text, "quantity"))
        emit("FX-3", f"navs.{day_text}.usd_vnd", node["usd_vnd"], numeric=True,
             engine=lambda day=day: lookup(rates, "USD", "VND", day).rate,
             api=lambda day_text=day_text: api_usd_rate(day_text))

    emit("FX-3", "d2.price_gain", exp["d2"]["price_gain"], numeric=True, engine=lambda: v[d2].price_gain,
         api=lambda: api_val("2026-11-03")["unrealized_price_gain_base"])
    emit("FX-3", "d2.fx_gain_position", exp["d2"]["fx_gain_position"], numeric=True,
         engine=lambda: v[d2].fx_gain_position, api=lambda: api_val("2026-11-03")["unrealized_fx_gain_base"])
    emit("FX-3", "d2.fx_gain_cash", exp["d2"]["fx_gain_cash"], numeric=True,
         engine=lambda: v[d2].fx_gain_cash, api=lambda: api_val("2026-11-03")["cash_fx_gain_base"])
    emit("FX-3", "d2.unrealized_total", exp["d2"]["unrealized_total"], numeric=True,
         engine=lambda: v[d2].unrealized_total, api=lambda: api_val("2026-11-03")["unrealized_pnl"])

    emit("FX-3", "d8.missing_fx", exp["d8"]["missing_fx"], numeric=False,
         engine=lambda: list(v[d8].missing_fx), api=lambda: api_val("2026-11-11")["missing_fx"])
    emit("FX-3", "d8.reason", exp["d8"]["reason"], numeric=False, engine=lambda: v[d8].reason,
         api=lambda: api_val("2026-11-11")["data_reason"])
    emit("FX-3", "d8.status", exp["d8"]["status"], numeric=False, engine=lambda: v[d8].status,
         api=lambda: api_val("2026-11-11")["data_status"])

    # Đáp án answers_v2 ghi TWR ở 8 chữ số thập phân; engine so ở đúng độ chính xác đó (làm tròn nửa lên).
    # Giá trị thô của engine được ghi kèm ở engine_tho để kiểm tra lại. Fixture expect giữ đủ chữ số.
    emit("FX-3", "twr_d2", exp["twr_d2"], numeric=True,
         engine=lambda: twr.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP),
         api="API chỉ trả TWR làm tròn hai chữ số (xem twr_d2_display)")
    ROWS[-1]["engine_tho"] = str(twr)
    emit("FX-3", "twr_d2_display", exp["twr_d2_display"], numeric=True,
         engine=lambda: percent_display(twr),
         api=lambda: _get_twr(api_get("FX-3", "performance_1103")))

    for node in exp["fx_staleness"]:
        day = date.fromisoformat(node["valuation_date"])
        vd = node["valuation_date"]
        prefix = f"fx_staleness.{node['id']}"
        look = lambda day=day: lookup(rates, "USD", "VND", day)  # noqa: E731
        # Khóa phản hồi valuation/holdings không có tuổi và ngày của tỷ giá: hai ô đó chua_do, ghi đúng lý do.
        api_tuoi = "API không có trường tuổi tỷ giá (age_days) trong valuation hay holdings"
        api_ngay = "API không có trường ngày tỷ giá (rate_date) trong valuation hay holdings"
        emit("FX-3", f"{prefix}.age_days", node["age_days"], numeric=True, engine=lambda look=look: look().age_days,
             api=api_tuoi)
        emit("FX-3", f"{prefix}.rate_date", node["rate_date"], numeric=False,
             engine=lambda look=look: look().rate_date, api=api_ngay)
        emit("FX-3", f"{prefix}.status", node["status"], numeric=False, engine=lambda look=look: look().status,
             api=lambda vd=vd: api_val(vd)["data_status"])
        emit("FX-3", f"{prefix}.reason", node["reason"], numeric=False,
             engine=lambda look=look: None if look().status == "ok" else look().status,
             api=lambda vd=vd: api_val(vd)["data_reason"])
        emit("FX-3", f"{prefix}.usd_vnd", node["usd_vnd"], numeric=True, engine=lambda look=look: look().rate,
             api=lambda vd=vd: api_usd_rate(vd))
        emit("FX-3", f"{prefix}.missing_fx", node["missing_fx"], numeric=False,
             engine=lambda look=look, day=day: [] if look().status == "ok" else [look().missing_entry()],
             api=lambda vd=vd: api_val(vd)["missing_fx"])

    chua_cp = ("chưa đo trong lượt này: API có calendar=primary&primary_exchange, nhưng chưa dựng dữ liệu lịch sàn ""như test_tv3_t25 (D-T24-02) trong bộ này")
    emit("FX-3", "calendar_primary", [c["id"] for c in exp["calendar_primary"]], numeric=False,
         engine=chua_cp, api=chua_cp)


def _get_twr(body: dict[str, Any]) -> Any:
    return body["twr"]["value"]


# Ngày lấy từ đáp án (không gõ tay): ngày định giá của fx_staleness và ngày của navs.
FX3_NGAY_GIA_TRI = tuple(node["valuation_date"] for node in ANSWERS["FX-3"]["fx_staleness"])
FX3_NGAY_VI_THE = tuple(sorted({*ANSWERS["FX-3"]["navs"].keys(), *FX3_NGAY_GIA_TRI}))


def fx3_api_world() -> None:
    ref: dict[str, int] = {}

    def seed(db: Any) -> None:
        # Giá theo mọi phiên XNYS 11-02 đến 11-11 để chuỗi NAV không đứt; cùng số liệu với test_analytics_v2_pg.
        asset_id = _asset(db, "XYZ", "USD", "XNYS")
        for day, close in (("2026-11-02", "100"), ("2026-11-03", "110"), ("2026-11-04", "110"), ("2026-11-05", "110"),
                           ("2026-11-06", "110"), ("2026-11-09", "110"), ("2026-11-10", "110"), ("2026-11-11", "120")):
            _price(db, asset_id, day, close)
        _fx(db, "2026-11-02", "25400")
        _fx(db, "2026-11-03", "25900")
        db.commit()
        ref["XYZ"] = asset_id

    def steps(client: Any, token: str, db: Any) -> dict[str, Any]:
        pid = _vnd_portfolio(client, token)
        _post(client, pid, token, {"type": "deposit", "trade_date": "2026-11-02", "currency": "VND", "amount": "254000000"})
        _post(client, pid, token, {"type": "fx_exchange", "trade_date": "2026-11-02", "fx_from": "VND", "fx_to": "USD",
                                   "amount": "254000000", "fx_rate": "25400"})
        _post(client, pid, token, {"type": "buy", "trade_date": "2026-11-02", "asset_id": str(ref["XYZ"]), "quantity": "50",
                                   "price": "100"})
        out = {
            "valuation_2026-11-02": _get(client, pid, "valuation?as_of=2026-11-02"),
            "valuation_2026-11-03": _get(client, pid, "valuation?as_of=2026-11-03"),
            "valuation_2026-11-11": _get(client, pid, "valuation?as_of=2026-11-11"),
            "performance_1103": _get(client, pid, "performance?as_of=2026-11-03&period=ALL"),
        }
        for day in FX3_NGAY_GIA_TRI:
            out[f"valuation_{day}"] = _get_any(client, pid, f"valuation?as_of={day}")
        for day in FX3_NGAY_VI_THE:
            out[f"holdings_{day}"] = _get_any(client, pid, f"holdings?as_of={day}")
        return out

    pg_run("FX-3", EMAIL, seed, steps)


# ----------------------------------------------------------------- FX-5: chỉ số (engine; API chưa đo)
API_FX5 = "API chưa đo trong lượt này: getBenchmarkAnalytics cần chuỗi NAV danh mục và mốc chỉ số trong PG khớp fixture; chưa dựng"
API_FX6 = "API chưa đo trong lượt này: lệnh giấy qua API (createPaperOrder, match) chưa dựng trong lượt này; engine đã đo"
API_FX7 = "API chưa đo trong lượt này: đường service evaluate_alerts trong PG chưa dựng trong lượt này; engine đã đo"
FX5_KEY_FORMATTED = {"alpha_annualized": "alpha", "tracking_error_annualized": "tracking_error"}


def _fx5_value(metrics: Any, formatted: dict[str, Any], key: str) -> Any:
    if key == "status":
        return metrics.status
    if key == "reason":
        return metrics.reason
    if key == "observations":
        return metrics.observations
    if key.endswith("_status"):
        return metrics.statuses[key[: -len("_status")]]
    if key.endswith("_reason"):
        return metrics.reasons[key[: -len("_reason")]]
    return formatted[FX5_KEY_FORMATTED.get(key, key)]


def fx5() -> None:
    from app.services.benchmark import _format_metrics, compute_metrics

    case_json = load("fx5_benchmark.json")
    exp = ANSWERS["FX-5"]
    scenarios = {
        "main": (case_json["benchmark"]["returns"], case_json["portfolio_returns"]),
        "flat": (case_json["flat"]["benchmark_returns"], case_json["flat"]["portfolio_returns"]),
        "short": (case_json["short"]["benchmark_returns"], case_json["short"]["portfolio_returns"]),
    }
    for name, (bench, port) in scenarios.items():
        metrics = compute_metrics([Decimal(v) for v in bench], [Decimal(v) for v in port])
        formatted = _format_metrics(metrics)
        for key, want in exp[name].items():
            numeric = not (key in ("status", "reason") or key.endswith(("_status", "_reason")))
            api_src: Any = lambda sc=name, k=key: _fx5_api(sc, k)  # noqa: E731
            emit("FX-5", f"{name}.{key}", want, numeric=numeric,
                 engine=lambda m=metrics, f=formatted, k=key: _fx5_value(m, f, k), api=api_src)


# ----------------------------------------------------------------- FX-5: API getBenchmarkAnalytics trên PG (ba kịch bản)
def _level_series(returns: list[str]) -> list[Decimal]:
    """Mức 1000 ở ngày gốc, rồi nhân theo từng lợi suất (cùng cách với test_benchmark_pg)."""
    levels = [Decimal("1000")]
    for item in returns:
        levels.append(levels[-1] * (Decimal("1") + Decimal(item)))
    return levels


def fx5_api_scenario(scenario: str, stock_levels: list[Decimal], spx_levels: list[Decimal]) -> None:
    from sqlalchemy import text

    from app.db.models import PriceHistory
    from app.services.benchmark import seed_demo_benchmarks
    from app.services.calendar import xnys_sessions_through
    from app.services.markets import seed_market_demo
    from tests.conftest import START
    from tests.helpers import csrf_headers

    n = len(stock_levels)
    assert n == len(spx_levels)
    ref: dict[str, Any] = {}

    def seed(db: Any) -> None:
        seed_market_demo(db, now=START)
        seed_demo_benchmarks(db)
        sessions = [d for d in xnys_sessions_through(date(2026, 12, 31), START) if d >= date(2026, 10, 1)][:n]
        assert len(sessions) == n, "lịch XNYS không đủ phiên"
        stock_id = int(db.execute(text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " VALUES ('BMKFX5', 'Mã kiểm FX-5', 'stock', 'USD', 'XNYS', true, 1) RETURNING id")).scalar_one())
        spx_id = int(db.execute(text("SELECT asset_id FROM benchmarks WHERE code = 'SPX'")).scalar_one())
        for asset_id, levels in ((stock_id, stock_levels), (spx_id, spx_levels)):
            for day, level in zip(sessions, levels):
                db.add(PriceHistory(asset_id=asset_id, session_date=day, close=level, source="fixture", is_simulated=True))
        db.commit()
        ref["stock_id"] = stock_id
        ref["sessions"] = sessions

    def steps(client: Any, token: str, db: Any) -> dict[str, Any]:
        created = client.post("/api/v1/portfolios", json={"name": "FX-5 SPX", "base_currency": "USD"},
                              headers=csrf_headers(token))
        assert created.status_code == 201, created.text
        pid = str(created.json()["id"])
        day0 = ref["sessions"][0].isoformat()
        _post(client, pid, token, {"type": "deposit", "trade_date": day0, "amount": "1000.00"})
        _post(client, pid, token, {"type": "buy", "trade_date": day0, "asset_id": str(ref["stock_id"]),
                                   "quantity": "1", "price": "1000", "fee": "0"})
        as_of = ref["sessions"][-1].isoformat()
        return {"benchmark": _get_any(client, pid, f"benchmark?code=SPX&period=ALL&as_of={as_of}")}

    pg_run(f"FX-5-{scenario}", EMAIL, seed, steps)


def fx5_api_world_main() -> None:
    fx = load("fx5_benchmark.json")
    fx5_api_scenario("main", _level_series(fx["portfolio_returns"]), _level_series(fx["benchmark"]["returns"]))


def fx5_api_world_flat() -> None:
    fx5_api_scenario("flat", [Decimal("1000")] * 26, [Decimal("1000")] * 26)


def fx5_api_world_short() -> None:
    fx = load("fx5_benchmark.json")
    fx5_api_scenario("short", _level_series(fx["short"]["portfolio_returns"]),
                     _level_series(fx["short"]["benchmark_returns"]))


def _fx5_api(scenario: str, key: str) -> Any:
    body = api_get(f"FX-5-{scenario}", "benchmark")
    if key in ("status", "reason", "observations"):
        return body[key]
    if key.endswith(("_status", "_reason")):
        return body[key]
    return body[FX5_KEY_FORMATTED.get(key, key)]


# ----------------------------------------------------------------- FX-6: giao dịch giấy (engine + API HTTP trên PG)
API_FX6_NAV = "API không trả NAV theo phiên; bảng xếp hạng chỉ có twr/mdd dạng phần trăm làm tròn 2 chữ số"
API_FX6_NO_ENGINE_TOP = "engine: nằm ở lớp khớp lệnh; ô này đo ở API"


def _json_ok(response: Any) -> Any:
    if response.status_code not in (200, 201, 202):
        return {"__http__": response.status_code, "__chi_tiet__": response.text[:120]}
    return response.json()


def fx6_api_world() -> None:
    from datetime import UTC
    from datetime import datetime as dt
    from datetime import time as dtime
    from zoneinfo import ZoneInfo

    from fastapi.testclient import TestClient
    from sqlalchemy import text

    from app.core.clock import get_now
    from app.services import paper_trading
    from app.services.markets import seed_market_demo
    from tests.conftest import PASSWORD_B, START
    from tests.helpers import csrf_headers, register_and_login

    vn = ZoneInfo("Asia/Ho_Chi_Minh")
    fixture = load("fx6_paper.json")
    ref: dict[str, int] = {}

    def seed(db: Any) -> None:
        seed_market_demo(db, now=START)
        db.execute(text(
            "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
            " SELECT 'ABC', 'ABC demo', 'stock', 'VND', 'XSTC', true, 100"
            " WHERE NOT EXISTS (SELECT 1 FROM assets WHERE symbol = 'ABC' AND exchange = 'XSTC')"))
        asset_id = int(db.execute(text("SELECT id FROM assets WHERE symbol = 'ABC' AND exchange = 'XSTC'")).scalar_one())
        for price in fixture["prices"]:
            db.execute(text(
                "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency)"
                " VALUES (:asset, :day, :close, 'fixture', true, 'VND') ON CONFLICT (asset_id, session_date) DO NOTHING"),
                {"asset": asset_id, "day": date.fromisoformat(price["date"]), "close": Decimal(price["close"])})
        # Giá tham chiếu phiên liền trước (QĐ 22 Điều 33 khoản 2, T31): fixture bắt đầu 02/11 nên A1 (phiên đầu)
        # bị từ chối missing_reference_price. Giống test_paper_fx6_pg.py: thêm giá phiên trước bằng giá phiên đầu của
        # fixture, chỉ trong schema của bộ đo API. Fixture và đáp án không đổi; engine không đọc các dòng này.
        first_close = Decimal(fixture["prices"][0]["close"])
        prior_days = [date(2026, 10, d) for d in range(20, 32)] + [date(2026, 11, 1)]
        for day in prior_days:
            db.execute(text(
                "INSERT INTO price_history (asset_id, session_date, close, source, is_simulated, currency)"
                " VALUES (:asset, :day, :close, 'fixture', true, 'VND') ON CONFLICT (asset_id, session_date) DO NOTHING"),
                {"asset": asset_id, "day": day, "close": first_close})
        db.commit()
        ref["asset_id"] = asset_id

    def steps(client: Any, token: str, db: Any) -> dict[str, Any]:
        clock = client.app.dependency_overrides[get_now]

        def at(day: str, hhmm: str) -> None:
            clock.now = dt.combine(date.fromisoformat(day), dtime.fromisoformat(hhmm), tzinfo=vn)

        people: dict[str, dict[str, Any]] = {"A": {"client": client, "token": token}}
        for name, email in (("B", "fx6.b@example.com"), ("C", "fx6.c@example.com")):
            other = TestClient(client.app, base_url="https://testserver", raise_server_exceptions=False)
            people[name] = {"client": other, "token": register_and_login(other, email, PASSWORD_B)}

        def create_group(owner: dict[str, Any], name: str) -> dict[str, Any]:
            response = owner["client"].post("/api/v1/paper-groups", json={
                "name": name, "start_cash": fixture["start_cash"], "currency": "VND",
                "start_date": "2026-11-02", "end_date": "2026-12-31"}, headers=csrf_headers(owner["token"]))
            return _json_ok(response)

        at("2026-11-02", "09:00")
        group = create_group(people["A"], "Lớp FX-6")
        for minute, name in (("01", "B"), ("02", "C")):
            at("2026-11-02", f"09:{minute}")
            joined = people[name]["client"].post("/api/v1/paper-groups/join", json={"join_code": group["join_code"]},
                                                 headers=csrf_headers(people[name]["token"]))
            people[name]["portfolio_id"] = _json_ok(joined)["portfolio_id"]
        people["A"]["portfolio_id"] = group["portfolio_id"]

        def place(person: dict[str, Any], pid: str, item: dict[str, Any]) -> dict[str, Any]:
            at(item["date"], item["time"])
            return _json_ok(person["client"].post(
                f"/api/v1/portfolios/{pid}/paper-orders",
                json={"asset_id": str(ref["asset_id"]), "side": item["side"], "quantity": item["quantity"]},
                headers=csrf_headers(person["token"])))

        fixture_ids: dict[str, str] = {}
        for user, items in fixture["users"].items():
            for item in items:
                created = place(people[user], people[user]["portfolio_id"], item)
                fixture_ids[item["id"]] = created.get("id", "")
                if "__http__" in created:
                    fixture_ids[item["id"]] = ""
                    fixture_ids[f"{item['id']}__http"] = str(created["__http__"])

        boundary_group = create_group(people["A"], "Lớp mốc cutoff")
        boundary_ids: dict[str, str] = {}
        for given in fixture["boundary_cases"]:
            created = place(people["A"], boundary_group["portfolio_id"], given)
            boundary_ids[given["id"]] = created.get("id", "")

        at("2026-11-13", "16:00")
        paper_trading.match_pending_orders(db, as_of=date(2026, 11, 13), now=clock.now)

        orders: dict[str, list[dict[str, Any]]] = {}
        transactions: dict[str, dict[str, Any]] = {}
        for user in fixture["users"]:
            pid = people[user]["portfolio_id"]
            listed = _json_ok(people[user]["client"].get(f"/api/v1/portfolios/{pid}/paper-orders"))
            orders[user] = listed.get("items", [])
            tx_list = _json_ok(people[user]["client"].get(f"/api/v1/portfolios/{pid}/transactions"))
            for tx in tx_list.get("items", []):
                transactions[tx["id"]] = tx
        boundary_listed = _json_ok(people["A"]["client"].get(
            f"/api/v1/portfolios/{boundary_group['portfolio_id']}/paper-orders"))
        boundary_orders = {item["id"]: item for item in boundary_listed.get("items", [])}
        board = _json_ok(people["A"]["client"].get(
            f"/api/v1/paper-groups/{group['id']}/leaderboard", params={"as_of": "2026-11-13"}))
        own_board = _json_ok(people["A"]["client"].get(
            f"/api/v1/paper-groups/{boundary_group['id']}/leaderboard", params={"as_of": "2026-11-13"}))
        return {
            "fixture_ids": fixture_ids,
            "orders": orders,
            "transactions": transactions,
            "boundary_ids": boundary_ids,
            "boundary_orders": boundary_orders,
            "leaderboard": board,
            "own_leaderboard_names": [item["display_name"] for item in own_board.get("items", [])],
        }

    pg_run("FX-6", EMAIL, seed, steps)


FX6_DIAG: dict[str, dict[str, Any]] = {}


def _fx6_order(user: str, fid: str) -> dict[str, Any]:
    api = api_get("FX-6", "fixture_ids")
    wanted = api.get(fid)
    for item in api_get("FX-6", "orders")[user]:
        if item["id"] == wanted:
            # Chẩn đoán (không vào hàng đối chiếu): trạng thái và lý do từ chối thật của API, để truy nguyên lệnh lệch.
            FX6_DIAG[f"{user}.{fid}"] = {k: item.get(k) for k in ("status", "reject_reason", "fill_session", "fill_price")}
            return item
    raise KeyError(f"không thấy lệnh {fid} của {user} trong API")


def _fx6_board_item(name: str) -> dict[str, Any]:
    for item in api_get("FX-6", "leaderboard")["items"]:
        if item["display_name"] == name:
            return item
    raise KeyError(f"không thấy {name} trong bảng xếp hạng API")


def fx6() -> None:
    from datetime import datetime
    from datetime import time as dtime
    from zoneinfo import ZoneInfo

    from app.analytics.fees_vn import FeeSchedule
    from app.analytics.paper_matching import (
        Cutoff, OrderIn, Standing, cutoff_rule, match, nav_series, performance, rank, to_api_percent,
    )

    fixture = load("fx6_paper.json")
    exp = ANSWERS["FX-6"]
    sessions = [date.fromisoformat(s) for s in fixture["sessions"]]
    fs = fixture["fee_schedule"]
    schedule = FeeSchedule(
        exchange_mic="XSTC", broker_code="FX6", buy_rate=Decimal(fs["buy_rate"]), sell_rate=Decimal(fs["sell_rate"]),
        min_fee=Decimal(fs["min_fee"]), sell_tax_rate=Decimal(fs["sell_tax_rate"]),
        effective_from=date.fromisoformat(fs["effective_from"]),
    )
    asset = fixture["asset"]
    cutoff = Cutoff(timezone=ZoneInfo(asset["timezone"]), close=dtime.fromisoformat(asset["close_time"]))
    closes = {(asset["symbol"], date.fromisoformat(p["date"])): Decimal(p["close"]) for p in fixture["prices"]}
    orders: list[OrderIn] = []
    seq = 0
    for user, items in fixture["users"].items():
        for item in items:
            seq += 1
            placed = datetime.combine(date.fromisoformat(item["date"]), dtime.fromisoformat(item["time"]),
                                      tzinfo=cutoff.timezone)
            orders.append(OrderIn(item["id"], user, asset["symbol"], item["side"], Decimal(item["quantity"]), placed, seq))
    as_of = sessions[-1]
    result = match(orders, sessions=sessions, closes=closes, lot_size={asset["symbol"]: asset["lot_size"]},
                   fee=schedule, cutoff=cutoff, start_cash=Decimal(fixture["start_cash"]), as_of=as_of)
    by_id = {fill.order_id: fill for fill in result.fills}
    standings: list[Standing] = []
    for index, (user, rows) in enumerate(exp["users"].items()):
        ufills = [fill for fill in result.fills if fill.user == user]
        for want in rows["orders"]:
            fill = by_id[want["id"]]
            base = f"{user}.{want['id']}"
            emit("FX-6", f"{base}.status", want["status"], numeric=False, engine=lambda f=fill: f.status,
                 api=lambda u=user, i=want["id"]: _fx6_order(u, i)["status"])
            if want["status"] == "rejected":
                emit("FX-6", f"{base}.reason", want["reason"], numeric=False, engine=lambda f=fill: f.reason,
                     api=lambda u=user, i=want["id"]: _fx6_order(u, i)["reject_reason"])
                continue
            emit("FX-6", f"{base}.fill_session", want["fill_session"], numeric=False,
                 engine=lambda f=fill: f.fill_session, api=lambda u=user, i=want["id"]: _fx6_order(u, i)["fill_session"])
            emit("FX-6", f"{base}.fill_price", want["fill_price"], numeric=True,
                 engine=lambda f=fill: f.fill_price, api=lambda u=user, i=want["id"]: _fx6_order(u, i)["fill_price"])
            emit("FX-6", f"{base}.fee", want["fee"], numeric=True, engine=lambda f=fill: f.fee,
                 api=lambda u=user, i=want["id"]: api_get("FX-6", "transactions")[_fx6_order(u, i)["transaction_id"]]["fee"])
            emit("FX-6", f"{base}.tax", want["tax"], numeric=True, engine=lambda f=fill: f.tax,
                 api=lambda u=user, i=want["id"]: api_get("FX-6", "transactions")[_fx6_order(u, i)["transaction_id"]]["tax"])
        emit("FX-6", f"{user}.filled_count", exp["filled_counts"][user], numeric=True,
             engine=lambda uf=ufills: sum(1 for f in uf if f.status == "filled"),
             api=lambda u=user: sum(1 for o in api_get("FX-6", "orders")[u] if o["status"] == "filled"))
        navs = nav_series(sessions=sessions, closes=closes, fills=ufills, start_cash=Decimal(fixture["start_cash"]),
                          start_session=sessions[0], as_of=as_of)
        nav_by_day = dict(navs)
        for want in rows["navs"]:
            day = date.fromisoformat(want["date"])
            emit("FX-6", f"{user}.navs.{want['date']}", want["nav"], numeric=True,
                 engine=lambda d=day, n=nav_by_day: n[d], api=API_FX6_NAV)
        twr, mdd = performance(navs)
        emit("FX-6", f"{user}.twr", rows["twr"], numeric=True,
             engine=lambda t=twr: t.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP), api=API_FX6_NAV)
        emit("FX-6", f"{user}.mdd", rows["mdd"], numeric=True,
             engine=lambda m=mdd: m.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP), api=API_FX6_NAV)
        emit("FX-6", f"{user}.twr_display", rows["twr_display"], numeric=True,
             engine=lambda t=twr: to_api_percent(t), api=lambda u=user: _fx6_board_item(u)["twr"])
        emit("FX-6", f"{user}.mdd_display", rows["mdd_display"], numeric=True,
             engine=lambda m=mdd: to_api_percent(m), api=lambda u=user: _fx6_board_item(u)["mdd"])
        trades = sum(1 for f in ufills if f.status == "filled")
        standings.append(Standing(user, twr, mdd, trades, datetime(2026, 11, 2, 9, index, tzinfo=ZoneInfo("UTC"))))
    emit("FX-6", "ranking", exp["ranking"], numeric=False,
         engine=lambda: [item.user for _pos, item in rank(standings)],
         api=lambda: [item["display_name"] for item in api_get("FX-6", "leaderboard")["items"]])
    emit("FX-6", "ranking_rank_positions", [1, 2, 3], numeric=False,
         engine=lambda: [pos for pos, _item in rank(standings)],
         api=lambda: [item["rank"] for item in api_get("FX-6", "leaderboard")["items"]])
    # Lệnh mốc cutoff nằm ở nhóm riêng: bảng xếp hạng chính chỉ có A, B, C (API), nhóm mốc chỉ có A.
    emit("FX-6", "ranking_main_excludes_boundary", ["B", "C", "A"], numeric=False,
         engine=lambda: sorted(item.user for item in standings) and [item.user for _pos, item in rank(standings)],
         api=lambda: [item["display_name"] for item in api_get("FX-6", "leaderboard")["items"]])
    emit("FX-6", "boundary_group_names", ["A"], numeric=False,
         engine="engine: nhóm mốc cutoff là khái niệm của DB (nhóm và thành viên); engine thuần không có",
         api=lambda: api_get("FX-6", "own_leaderboard_names"))

    inputs = {item["id"]: item for item in fixture["boundary_cases"]}
    for want in exp["boundary_cases"]:
        given = inputs[want["id"]]
        placed = datetime.combine(date.fromisoformat(given["date"]), dtime.fromisoformat(given["time"]),
                                  tzinfo=cutoff.timezone)
        single = match(
            [OrderIn(given["id"], "boundary", asset["symbol"], given["side"], Decimal(given["quantity"]), placed, 1)],
            sessions=sessions, closes=closes, lot_size={asset["symbol"]: asset["lot_size"]}, fee=schedule,
            cutoff=cutoff, start_cash=Decimal("100000000"), as_of=as_of,
        )
        fill = single.fills[0]
        base = f"boundary.{want['id']}"

        def b_order(i: str = want["id"]) -> dict[str, Any]:
            return api_get("FX-6", "boundary_orders")[api_get("FX-6", "boundary_ids")[i]]

        emit("FX-6", f"{base}.status", want["status"], numeric=False, engine=lambda f=fill: f.status,
             api=lambda b=b_order: b()["status"])
        emit("FX-6", f"{base}.fill_session", want["fill_session"], numeric=False,
             engine=lambda f=fill: f.fill_session, api=lambda b=b_order: b()["fill_session"])
        emit("FX-6", f"{base}.fill_price", want["fill_price"], numeric=True,
             engine=lambda f=fill: f.fill_price, api=lambda b=b_order: b()["fill_price"])
        emit("FX-6", f"{base}.rule", want["rule"], numeric=False,
             engine=lambda p=placed: cutoff_rule(p, sessions, cutoff), api=lambda b=b_order: b()["cutoff_rule"])


# ----------------------------------------------------------------- FX-7: cảnh báo (engine + tầng dịch vụ trên PG)
def _is_number(text_value: str) -> bool:
    try:
        return Decimal(text_value).is_finite()
    except InvalidOperation:
        return False


def _fx7_db(key: str, field: str) -> Any:
    db_events = api_get("FX-7", "db_events")
    if key not in db_events:
        return "ausente"  # không có bản ghi alert_events cho khóa này: đối chiếu thất bại, ghi nguyên trạng
    return db_events[key][field]


def fx7_api_world() -> None:
    from datetime import UTC, datetime
    from tempfile import TemporaryDirectory

    from sqlalchemy import text

    from app.db.models import AlertRule
    from app.services import alert_evaluation
    from app.services.markets import seed_market_demo
    from tests.conftest import START

    fixture = load("fx7_alerts.json")
    sessions = [date.fromisoformat(day) for day in fixture["sessions"]]
    now = datetime(2026, 11, 4, 18, 0, tzinfo=UTC)

    def steps(client: Any, token: str, db: Any) -> dict[str, Any]:
        seed_market_demo(db, now=START)
        user_id = str(db.execute(text("SELECT id FROM users WHERE email = :e"), {"e": EMAIL}).scalar_one())
        ids: dict[str, int] = {}
        for rule in fixture["rules"]:
            channels = ["in_app", "email"] if rule["id"] in ("M-YES", "S-FAIL") else ["in_app"]
            row = AlertRule(user_id=user_id, kind=rule["kind"], threshold=Decimal(rule["threshold"]), channels=channels,
                            is_active=True, cooldown_hours=fixture["cooldown_hours"], armed=True, last_fired_on=None)
            db.add(row)
            db.flush()
            ids[rule["id"]] = row.id
        db.commit()
        name_of = {value: key for key, value in ids.items()}
        with TemporaryDirectory() as tmp:
            feed_path = Path(tmp) / "feed.json"
            feed_path.write_text(json.dumps([
                {"rule_id": ids[item["rule_id"]], "date": item["date"], "value": item["value"]}
                for item in fixture["observations"]
            ]), encoding="utf-8")
            feed = alert_evaluation.load_simulated_feed(feed_path)
            summaries = [
                alert_evaluation.evaluate_alerts(db, as_of=day, now=now, feed=feed, smtp_url="", smtp_from="iprm-demo@localhost")
                for day in sessions
            ]
        rows = db.execute(text("SELECT e.dedupe_key, e.status, e.observed_value FROM alert_events e ORDER BY e.id")).all()
        db_events: dict[str, dict[str, Any]] = {}
        for dedupe_key, status, observed in rows:
            rule_db_id, day = dedupe_key.split(":")
            name = f"{name_of[int(rule_db_id)]}:{day}"
            db_events[name] = {"status": "fired" if status in ("fired", "sent") else status,
                               "observed_value": None if observed is None else str(observed)}
        reasons: dict[str, int] = {}
        for summary in summaries:
            for reason, count in summary["suppressed_reasons"].items():
                reasons[reason] = reasons.get(reason, 0) + count
        return {
            "fired_total": sum(s["fired"] for s in summaries),
            "suppressed_total": sum(s["suppressed"] for s in summaries),
            "suppressed_reasons": reasons,
            "db_events": db_events,
        }

    pg_run("FX-7", EMAIL, lambda db: None, steps)


def fx7() -> None:
    from collections import Counter

    from app.analytics.alert_eval import Observation, Rule, evaluate

    fixture = load("fx7_alerts.json")
    exp = ANSWERS["FX-7"]
    rules = [Rule(item["id"], item["kind"], Decimal(item["threshold"])) for item in fixture["rules"]]
    observations = [Observation(item["rule_id"], date.fromisoformat(item["date"]), item["value"])
                    for item in fixture["observations"]]
    events, _states = evaluate(rules, observations, {}, cooldown_hours=fixture["cooldown_hours"])
    wants = exp["events"]
    fired_expected = sum(1 for e in wants if e["status"] == "fired")
    suppressed_expected = sum(1 for e in wants if e["status"] == "suppressed")
    reasons_expected = dict(Counter(e["reason"] for e in wants if e["status"] == "suppressed"))
    API_NOT_STORED = ("API/DB không lưu sự kiện bị chặn hoặc không kích hoạt theo từng dòng; "
                      "chỉ có số đếm theo lý do (tong.suppressed_reasons)")
    emit("FX-7", "events.count", len(wants), numeric=True, engine=lambda: len(events), api=API_NOT_STORED)
    emit("FX-7", "tong.fired", fired_expected, numeric=True,
         engine=lambda: sum(1 for e in events if e.status == "fired"), api=lambda: api_get("FX-7", "fired_total"))
    emit("FX-7", "tong.suppressed", suppressed_expected, numeric=True,
         engine=lambda: sum(1 for e in events if e.status == "suppressed"),
         api=lambda: api_get("FX-7", "suppressed_total"))
    emit("FX-7", "tong.suppressed_reasons", reasons_expected, numeric=False,
         engine=lambda: dict(Counter(e.reason for e in events if e.status == "suppressed")),
         api=lambda: api_get("FX-7", "suppressed_reasons"))
    for index, want in enumerate(wants):
        ev = events[index]
        base = f"events[{index}]"
        key = f"{want['rule_id']}:{want['date']}"
        emit("FX-7", f"{base}.rule_id", want["rule_id"], numeric=False, engine=lambda e=ev: e.rule_id, api=API_NOT_STORED)
        emit("FX-7", f"{base}.date", want["date"], numeric=False, engine=lambda e=ev: e.session.isoformat(), api=API_NOT_STORED)
        emit("FX-7", f"{base}.status", want["status"], numeric=False, engine=lambda e=ev: e.status,
             api=(lambda k=key: _fx7_db(k, "status")) if want["status"] == "fired" else API_NOT_STORED)
        emit("FX-7", f"{base}.value", want["value"], numeric=_is_number(want["value"]), engine=lambda e=ev: e.value,
             api=(lambda k=key: _fx7_db(k, "observed_value")) if (want["status"] == "fired" and _is_number(want["value"]))
             else "observed_value chỉ lưu số; giá trị văn bản hoặc bool không được ghi ở DB (không đối chiếu được)"
             if want["status"] == "fired" else API_NOT_STORED)
        emit("FX-7", f"{base}.reason", want["reason"], numeric=False, engine=lambda e=ev: e.reason, api=API_NOT_STORED)


# ----------------------------------------------------------------- FX-4: sao kê (API trên PG; engine chưa tách được)

def _http_or_json(response: Any) -> Any:
    if response.status_code != 200 and response.status_code != 202:
        return {"__http__": response.status_code, "__chi_tiet__": response.text[:120]}
    return response.json()


def fx4_api_world() -> None:
    from sqlalchemy import text

    from app.services.imports import seed_import_templates
    from app.services.markets import seed_market_demo
    from tests.conftest import START
    from tests.helpers import csrf_headers

    content = (FIXTURES / "fx4_import.csv").read_bytes()
    ref: dict[str, int] = {}

    def seed(db: Any) -> None:
        seed_market_demo(db, now=START)
        seed_import_templates(db)
        db.execute(
            text(
                "INSERT INTO assets (symbol, name, asset_type, currency, exchange, is_active, lot_size)"
                " SELECT 'ABC', 'ABC demo', 'stock', 'VND', 'XSTC', true, 100"
                " WHERE NOT EXISTS (SELECT 1 FROM assets WHERE symbol = 'ABC' AND exchange = 'XSTC')"
            )
        )
        db.commit()
        ref["tid"] = int(db.execute(text("SELECT id FROM import_templates WHERE code = 'IPRM_STANDARD'")).scalar_one())

    def upload(client: Any, token: str, pid: str) -> Any:
        return client.post(
            f"/api/v1/portfolios/{pid}/imports",
            files={"file": ("fx4_import.csv", content, "text/csv")},
            data={"template_id": str(ref["tid"])},
            headers=csrf_headers(token),
        )

    def commit(client: Any, token: str, pid: str, batch_id: str) -> Any:
        return client.post(
            f"/api/v1/portfolios/{pid}/imports/{batch_id}/commit",
            json={"mode": "valid_only"},
            headers=csrf_headers(token),
        )

    def steps(client: Any, token: str, db: Any) -> dict[str, Any]:
        pid = _vnd_portfolio(client, token)
        preview = _http_or_json(upload(client, token, pid))
        if "__http__" in preview:
            return {"preview": preview}
        result = _http_or_json(commit(client, token, pid, preview["id"]))
        second = _http_or_json(upload(client, token, pid))
        reimport = _http_or_json(commit(client, token, pid, second["id"])) if "id" in second else second
        holdings = _get_any(client, pid, "holdings")
        return {"preview": preview, "commit": result, "reimport": reimport, "holdings": holdings}

    pg_run("FX-4", EMAIL, seed, steps)


_FX4_PARSE_CACHE: dict[str, Any] = {}
FX4_DB_VALIDATE = ("engine: kiểm nghiệp vụ (lịch phiên, tài sản, số dư) nằm trong services.imports._validate và cần DB; "
                   "engine parse (parse_csv) chỉ đo được rows_total và lỗi trùng mã")
FX4_CASH_API = "API không trả số dư lũy kế theo từng dòng sao kê (mẫu chỉ có dòng đã chuẩn hóa)"


def _fx4_parse() -> Any:
    """Engine thuần: parse_csv với mẫu IPRM_STANDARD dựng từ SYSTEM_TEMPLATES (không qua DB)."""
    if "r" not in _FX4_PARSE_CACHE:
        from types import SimpleNamespace

        from app.services import imports as import_service

        item = next(t for t in import_service.SYSTEM_TEMPLATES if t["code"] == "IPRM_STANDARD")
        template = SimpleNamespace(code=item["code"], file_kind=item["file_kind"], column_map=item["column_map"],
                                   date_format=item["date_format"], decimal_sep=item["decimal_sep"])
        _FX4_PARSE_CACHE["r"] = import_service.parse_csv((FIXTURES / "fx4_import.csv").read_bytes(), template)
    return _FX4_PARSE_CACHE["r"]


def fx4() -> None:
    exp = ANSWERS["FX-4"]
    parse_by_row = {err.row: err for err in _fx4_parse().errors}
    emit("FX-4", "preview.rows_total", exp["rows_total"], numeric=True, engine=lambda: _fx4_parse().rows_total,
         api=lambda: api_get("FX-4", "preview")["rows_total"])
    emit("FX-4", "preview.rows_ok", exp["rows_ok"], numeric=True, engine=FX4_DB_VALIDATE,
         api=lambda: api_get("FX-4", "preview")["rows_ok"])
    emit("FX-4", "preview.rows_error", exp["rows_error"], numeric=True, engine=FX4_DB_VALIDATE,
         api=lambda: api_get("FX-4", "preview")["rows_error"])
    for index, want in enumerate(exp["errors"]):
        # Dòng 29 (số lượng âm) và 30 (trùng mã) là lỗi parse, đo được ở engine theo số dòng;
        # bốn dòng còn lại (26–28, và số lượng) do _validate đánh giá trong DB.
        hit = parse_by_row.get(want["row"])
        emit("FX-4", f"errors[{index}].row", want["row"], numeric=True,
             engine=(lambda r=want["row"]: parse_by_row[r].row) if hit else FX4_DB_VALIDATE,
             api=lambda i=index: api_get("FX-4", "preview")["errors"][i]["row"])
        emit("FX-4", f"errors[{index}].code", want["code"], numeric=False,
             engine=(lambda r=want["row"]: parse_by_row[r].code) if hit else FX4_DB_VALIDATE,
             api=lambda i=index: api_get("FX-4", "preview")["errors"][i]["code"])
        # external_id của lỗi: engine đo được ở lỗi parse (dòng có trong parse_by_row); lỗi nghiệp vụ DB thì chua_do.
        emit("FX-4", f"errors[{index}].external_id", want["external_id"], numeric=False,
             engine=(lambda r=want["row"]: parse_by_row[r].external_id) if hit else FX4_DB_VALIDATE,
             api=lambda i=index: api_get("FX-4", "preview")["errors"][i].get("external_id"))
    for index, want in enumerate(exp["valid_sample"]):
        # API đặt số dòng ở trường `row` của mẫu; `line` là tên trong đáp án, ánh xạ một-một.
        emit("FX-4", f"valid_sample[{index}].line", want["line"], numeric=True,
             engine=lambda i=index: _fx4_parse().staged[i].row,
             api=lambda i=index: api_get("FX-4", "preview")["sample"][i]["row"])
        emit("FX-4", f"valid_sample[{index}].type", want["type"], numeric=False,
             engine=lambda i=index: _fx4_parse().staged[i].type,
             api=lambda i=index: api_get("FX-4", "preview")["sample"][i]["type"])
        emit("FX-4", f"valid_sample[{index}].external_id", want["external_id"], numeric=False,
             engine=lambda i=index: _fx4_parse().staged[i].external_id,
             api=lambda i=index: api_get("FX-4", "preview")["sample"][i]["external_id"])
        emit("FX-4", f"valid_sample[{index}].cash", want["cash"], numeric=True, engine=FX4_DB_VALIDATE,
             api=FX4_CASH_API)
        # Đáp án ghi số dư sau dòng (0 sau khi bán hết); engine và API cùng trả số lượng của chính dòng.
        if "quantity" in want:
            emit("FX-4", f"valid_sample[{index}].quantity", want["quantity"], numeric=True,
                 engine=lambda i=index: _fx4_parse().staged[i].quantity,
                 api=lambda i=index: api_get("FX-4", "preview")["sample"][i]["quantity"])
    emit("FX-4", "commit.final_cash", exp["final_cash"], numeric=True, engine=FX4_DB_VALIDATE,
         api=lambda: api_get("FX-4", "commit")["final_cash"])
    emit("FX-4", "commit.errors_count", len(exp["errors"]), numeric=True, engine=FX4_DB_VALIDATE,
         api=lambda: len(api_get("FX-4", "commit")["errors"]))
    emit("FX-4", "reimport.reimport_new", exp["reimport_new"], numeric=True,
         engine="engine: nhập lại cần lô đã ghi và khóa idempotency trong DB", api=lambda: api_get("FX-4", "reimport")["reimport_new"])
    emit("FX-4", "final_quantity.ABC", exp["final_quantity"], numeric=True,
         engine="engine: số dư vị thế sau ghi cần sổ đã ghi trong DB", 
         api=lambda: sum((Decimal(p["quantity"]) for p in api_get("FX-4", "holdings")["positions"] if p["symbol"] == "ABC"),
                         Decimal("0")))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--package", type=Path, required=True, help="Tệp gói ứng viên (ghi SHA-256 vào hàng).")
    parser.add_argument("--sha", required=True, help="SHA Git 40 ký tự của bản dựng.")
    parser.add_argument("--out", type=Path, required=True, help="Tệp JSON hàng đối chiếu đầu ra.")
    args = parser.parse_args()
    if len(args.sha) != 40 or any(ch not in "0123456789abcdef" for ch in args.sha):
        parser.error("--sha phải là SHA đầy đủ ở dạng hex chữ thường")

    if PG_URL is None:
        for case in ("FX-1", "FX-2", "FX-3", "FX-4", "FX-7", "FX-5-main", "FX-5-flat", "FX-5-short", "FX-6"):
            API_ERR[case] = "thiếu DATABASE_URL_TEST: không đo API"
    else:
        for name, runner in (("FX-1", fx1_api_world), ("FX-2", fx2_api_world), ("FX-3", fx3_api_world), ("FX-7", fx7_api_world), ("FX-4", fx4_api_world), ("FX-5-main", fx5_api_world_main), ("FX-5-flat", fx5_api_world_flat), ("FX-5-short", fx5_api_world_short), ("FX-6", fx6_api_world)):
            try:
                runner()
            except Exception as exc:  # ghi lỗi đo, không điền số
                API_ERR[name] = f"lỗi dựng/gọi API: {type(exc).__name__}: {str(exc)[:160]}"

    fx1()
    fx2()
    fx3()
    fx5()
    fx6()
    fx7()
    fx4()

    package_digest = sha256(args.package)
    payload = {
        "package_git_sha": args.sha,
        "package_sha256": package_digest,
        "generator": "docs/tv3/v2/xuat_hang_t39.py",
        "api_err": API_ERR,
        "rows": ROWS,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    measured_engine = sum(1 for r in ROWS if r["engine"] != CHUA_DO)
    measured_api = sum(1 for r in ROWS if r["api"] != CHUA_DO)
    if FX6_DIAG:
        diag = args.out.parent / "diagnostico-fx6.json"
        diag.write_text(json.dumps(FX6_DIAG, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"hang={len(ROWS)} engine_do={measured_engine} api_do={measured_api} api_err={sorted(API_ERR)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
