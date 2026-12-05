"""Nghiệm thu T28 với ánh xạ cùng một sao kê FX-4 và số tính tay FX-5."""

import csv
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
import io
from itertools import pairwise
from math import prod
from pathlib import Path

import pytest
from sqlalchemy import select

from app.db.models import Benchmark, FxRate, PriceHistory

from app.services.benchmark import compute_metrics
from tests.test_benchmark_pg import _portfolio, fx5, fx5_market
from tests.test_imports_b2_pg import _commit, _upload, _vnd_portfolio, _xlsx_bytes, client_a, market
from tests.test_imports_pg import _count

FIXTURES = Path(__file__).resolve().parents[2] / "docs" / "tv3" / "v2" / "fixtures"
ERRORS = [
    (26, "non_trading_session"),
    (27, "unknown_symbol"),
    (28, "insufficient_quantity"),
    (29, "invalid_quantity"),
    (30, "duplicate_external_id"),
]
EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

TEMPLATES = {
    "SIM_BROKER_A": (
        "Mã GD,Ngày GD,Loại,Mã CK,Sàn,KL,Giá,Số tiền,Phí,Thuế,Tiền tệ,Ghi chú", "%d/%m/%Y",
        {"buy": "Mua", "sell": "Bán", "deposit": "Nạp", "withdrawal": "Rút"},
    ),
    "SIM_BROKER_B": (
        "RefId,TradeDate,Side,Ticker,Venue,Qty,Px,Cash,Fee,Tax,Ccy,Memo", "%d-%m-%Y",
        {"buy": "B", "sell": "S", "deposit": "DEP", "withdrawal": "WDR"},
    ),
}


def statement(code, changed=None):
    with (FIXTURES / "fx4_import.csv").open(encoding="utf-8", newline="") as source:
        header, *rows = csv.reader(source)
    if changed is not None:
        row, col, value = changed
        rows[row][col] = value
    if code == "IPRM_STANDARD_XLSX":
        for row in rows:
            row[1] = date.fromisoformat(row[1])
        return _xlsx_bytes([header, *rows]), "fx4.xlsx", EXCEL
    if code in TEMPLATES:
        names, pattern, types = TEMPLATES[code]
        header = names.split(",")
        for row in rows:
            row[1] = date.fromisoformat(row[1]).strftime(pattern)
            row[2] = types[row[2]]
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(header)
    writer.writerows(rows)
    return output.getvalue().encode("utf-8"), "fx4.csv", "text/csv"


@pytest.mark.postgres
@pytest.mark.parametrize("code", ["IPRM_STANDARD", "SIM_BROKER_A", "SIM_BROKER_B", "IPRM_STANDARD_XLSX"])
def test_tv3_t28_same_fx4_counts_and_atomic_commit(code, client_a, market, db_session):
    client, token = client_a
    portfolio = _vnd_portfolio(client_a)
    upload_args = (client, token, portfolio, market[code], *statement(code))
    preview = _upload(*upload_args)
    assert preview.status_code == 202
    batch = preview.json()
    assert (batch["rows_total"], batch["rows_ok"], batch["rows_error"]) == (30, 25, 5)
    assert [(row["row"], row["code"]) for row in batch["errors"]] == ERRORS
    assert _count(db_session, portfolio) == 0
    all_rows = _commit(client, token, portfolio, batch["id"], "all_or_nothing")
    assert all_rows.status_code == 200 and all_rows.json()["created"] == 0
    assert _count(db_session, portfolio) == 0
    batch = _upload(*upload_args).json()
    valid = _commit(client, token, portfolio, batch["id"], "valid_only")
    assert valid.status_code == 200
    assert (valid.json()["created"], valid.json()["final_cash"]) == (25, "500068580")
    again = _upload(*upload_args).json()
    reimport = _commit(client, token, portfolio, again["id"], "valid_only")
    assert reimport.status_code == 200
    assert (reimport.json()["created"], reimport.json()["existing"]) == (0, 25)
    assert _count(db_session, portfolio) == 25


@pytest.mark.postgres
@pytest.mark.parametrize("code", ["SIM_BROKER_A", "SIM_BROKER_B", "IPRM_STANDARD_XLSX"])
def test_tv3_t28_formula_and_decimal_separator(code, client_a, market):
    client, token = client_a
    portfolio = _vnd_portfolio(client_a)
    args = (client, token, portfolio, market[code])
    formula = _upload(*args, *statement(code, (0, 11, "=1+1"))).json()
    assert (1, "formula_like") in [(row["row"], row["code"]) for row in formula["errors"]]
    comma = _upload(*args, *statement(code, (1, 6, "10100,5"))).json()
    dot = _upload(*args, *statement(code, (1, 6, "10100.5"))).json()
    assert not any(row["row"] == 2 for row in dot["errors"]), dot["errors"]
    assert any(row["row"] == 2 for row in comma["errors"]), comma["errors"]


def test_tv3_t28_fx5_manual_stats_and_variance_boundaries():
    import json

    case = json.loads((FIXTURES / "fx5_benchmark.json").read_text(encoding="utf-8"))
    b = list(map(D, case["benchmark"]["returns"]))
    p = list(map(D, case["portfolio_returns"]))
    normal = compute_metrics(b, p)
    assert normal.observations == 25
    assert normal.beta == D("1.2") and normal.alpha == D("0.00504")
    assert normal.tracking_error.quantize(D(".00000001")) == D(".03549648")
    assert normal.information_ratio.quantize(D(".00000001")) == D(".14198591")
    assert normal.excess_return.quantize(D(".00000001")) == D("-.00003996")
    flat = compute_metrics([D(0)] * 25, [D(0)] * 25)
    assert (flat.status, flat.reason, flat.observations) == ("ok", None, 25)
    for field in ("beta", "information_ratio"):
        assert flat.statuses[field] == "undefined" and flat.reasons[field] == "zero_variance"
    assert flat.tracking_error == D(0)
    short = compute_metrics(b[:19], p[:19])
    assert (short.status, short.reason) == ("insufficient_data", "insufficient_observations")



@pytest.mark.postgres
def test_tv3_t28_cross_currency_index_prices_are_converted_each_day(client_a, fx5_market, db_session):
    client, _ = client_a
    portfolio = _portfolio(client_a, fx5_market)
    indices = dict(db_session.execute(select(Benchmark.code, Benchmark.asset_id)).all())
    spx_closes = dict(
        db_session.execute(
            select(PriceHistory.session_date, PriceHistory.close).where(PriceHistory.asset_id == indices["SPX"])
        ).all()
    )
    converted_levels = []
    for index, day in enumerate(fx5_market["sessions"]):
        usd_vnd = D(25_000 + 20 * index)
        db_session.add(FxRate(base="USD", quote="VND", rate_date=day, rate=usd_vnd))
        inverse = (D(1) / usd_vnd).quantize(D("0.000000000001"), rounding=ROUND_HALF_UP)
        converted_levels.append(spx_closes[day] * usd_vnd * inverse)
        db_session.add(PriceHistory(
            asset_id=indices["VNINDEX"], currency="VND", session_date=day,
            close=spx_closes[day] * usd_vnd, source="fixture", is_simulated=True,
        ))
    db_session.commit()
    path = f"/api/v1/portfolios/{portfolio}/benchmark"
    day = fx5_market["sessions"][-1].isoformat()
    usd = client.get(path, params={"as_of": day, "code": "SPX"})
    vnd = client.get(path, params={"as_of": day, "code": "VNINDEX"})
    assert usd.status_code == vnd.status_code == 200
    expected, actual = usd.json(), vnd.json()
    assert actual["converted_currency"] == "VND"
    assert expected["beta"] == "1.20000000"

    portfolio_levels = list(db_session.scalars(
        select(PriceHistory.close).where(PriceHistory.asset_id == fx5_market["stock_id"]).order_by(PriceHistory.session_date)
    ))
    b = [end / start - 1 for start, end in pairwise(converted_levels)]
    p = [end / start - 1 for start, end in pairwise(portfolio_levels)]
    active = [portfolio_return - benchmark_return for benchmark_return, portfolio_return in zip(b, p, strict=True)]
    n = len(b)
    assert actual["observations"] == n == 25
    mean_b, mean_p, mean_active = sum(b) / n, sum(p) / n, sum(active) / n
    cov = sum((x - mean_b) * (y - mean_p) for x, y in zip(b, p, strict=True)) / (n - 1)
    variance = sum((x - mean_b) ** 2 for x in b) / (n - 1)
    beta = cov / variance
    te = (sum((x - mean_active) ** 2 for x in active) * 252 / (n - 1)).sqrt()
    independently_expected = {
        "beta": beta,
        "alpha": (mean_p - beta * mean_b) * 252,
        "tracking_error": te,
        "information_ratio": mean_active * 252 / te,
        "excess_return": prod(1 + value for value in p) - prod(1 + value for value in b),
    }
    for field, value in independently_expected.items():
        assert D(actual[field]) == value.quantize(D(".00000001"), rounding=ROUND_HALF_UP), field
