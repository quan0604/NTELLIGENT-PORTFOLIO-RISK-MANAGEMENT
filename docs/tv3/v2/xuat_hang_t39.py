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
from decimal import ROUND_HALF_UP, Decimal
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

    chua_cp = "ca calendar=primary (D-T24-02) do test T25 đo, chưa đưa vào bộ hàng T39 backend này"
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


# ----------------------------------------------------------------- FX-4…FX-7: chưa đo trong lượt này
def chua_case(case: str, reason: str) -> None:
    keys = sorted(ANSWERS[case].keys())
    emit(case, "toan_ca", {"nguon": "answers_v2.json", "khoa_dap_an": keys}, numeric=False,
         engine=reason, api=reason)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--package", type=Path, required=True, help="Tệp gói ứng viên (ghi SHA-256 vào hàng).")
    parser.add_argument("--sha", required=True, help="SHA Git 40 ký tự của bản dựng.")
    parser.add_argument("--out", type=Path, required=True, help="Tệp JSON hàng đối chiếu đầu ra.")
    args = parser.parse_args()
    if len(args.sha) != 40 or any(ch not in "0123456789abcdef" for ch in args.sha):
        parser.error("--sha phải là SHA đầy đủ ở dạng hex chữ thường")

    if PG_URL is None:
        for case in ("FX-1", "FX-2", "FX-3"):
            API_ERR[case] = "thiếu DATABASE_URL_TEST: không đo API"
    else:
        for name, runner in (("FX-1", fx1_api_world), ("FX-2", fx2_api_world), ("FX-3", fx3_api_world)):
            try:
                runner()
            except Exception as exc:  # ghi lỗi đo, không điền số
                API_ERR[name] = f"lỗi dựng/gọi API: {type(exc).__name__}: {str(exc)[:160]}"

    fx1()
    fx2()
    fx3()
    chua_case("FX-4", "chưa đo trong lượt này: nhập sao kê (CSV) là luồng import qua API và DB, cần bộ nạp riêng")
    chua_case("FX-5", "chưa đo trong lượt này: cần đọc chuỗi chỉ số và tính beta/alpha/TE/IR theo fixture FX-5")
    chua_case("FX-6", "chưa đo trong lượt này: khớp lệnh giấy cần nạp sổ lệnh và lịch phiên; chưa dựng")
    chua_case("FX-7", "chưa đo trong lượt này: cần dựng quy tắc, quan sát và trạng thái theo fixture FX-7")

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
    print(f"hang={len(ROWS)} engine_do={measured_engine} api_do={measured_api} api_err={sorted(API_ERR)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
