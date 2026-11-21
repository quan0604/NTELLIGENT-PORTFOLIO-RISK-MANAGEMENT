"""Rebuild or verify the T18 fixture and independent expected results (stdlib only)."""

from argparse import ArgumentParser
from collections import defaultdict
from csv import DictReader, writer
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction
from hashlib import sha256
from io import StringIO
from itertools import combinations_with_replacement, pairwise
import json
from math import prod
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"
PRICE_FIELDS = ("symbol", "session_date", "close", "source")
MIN_OBSERVATIONS = 20


def canonical_json(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def csv_text(rows):
    output = StringIO()
    csv = writer(output, lineterminator="\n")
    csv.writerow(PRICE_FIELDS)
    csv.writerows(rows)
    return output.getvalue()


def make_prices(demo):
    calendar = demo["calendar"]
    first, last = map(date.fromisoformat, (calendar["first"], calendar["last"]))
    dates = [first + timedelta(days=i) for i in range((last - first).days + 1)]
    sessions = [d.isoformat() for d in dates if d.weekday() < 5 and d.isoformat() not in calendar["weekday_closures"]]
    assert sessions == calendar["sessions"] and len(sessions) == 75
    symbols = [asset["symbol"] for asset in demo["assets"]]
    params = demo["price_formula"]["parameters"]
    assert len(symbols) == len(set(symbols)) == 3 and set(symbols) == set(params)
    rows = []
    for i, day in enumerate(sessions):
        for symbol in symbols:
            base, slope, amplitude, step = params[symbol]
            cents = base + slope * i + amplitude * ((i * step) % 13 - 6) + 7 * ((i * i) % 5 - 2)
            rows.append((symbol, day, f"{cents // 100}.{cents % 100:02}", demo["price_source"]))
    hole = (demo["missing"]["symbol"], demo["missing"]["session_date"])
    keep = [row for row in rows if row[:2] != hole]
    repair = [row for row in rows if row[:2] == hole]
    assert len(rows) == 225 and len(keep) == 224 and len(repair) == 1
    return {
        "prices-full.csv": csv_text(rows),
        "prices-gap.csv": csv_text(keep),
        "prices-repair.csv": csv_text(repair),
    }


def indexed_prices(data, demo):
    result = {}
    rows = DictReader(StringIO(data))
    assert tuple(rows.fieldnames or ()) == PRICE_FIELDS
    for row in rows:
        key = row["symbol"], row["session_date"]
        close = Fraction(row["close"])
        assert key[0] in demo["price_formula"]["parameters"] and key[1] in demo["calendar"]["sessions"]
        assert key not in result and close > 0 and row["source"] == "fixture"
        result[key] = close
    return result


def replay(demo, prices):
    sessions = demo["calendar"]["sessions"]
    symbols = [asset["symbol"] for asset in demo["assets"]]
    events = demo["events"]
    assert {row["type"] for row in events} == {"deposit", "withdrawal", "buy", "sell", "dividend", "fee"}
    assert [row["sequence"] for row in events] == list(range(1, len(events) + 1))
    assert events == sorted(events, key=lambda row: (row["date"], row["sequence"]))
    effective = defaultdict(list)
    for event in events:
        day, kind = event["date"], event["type"]
        if kind in ("buy", "sell"):
            assert day in sessions and event["symbol"] in symbols
        effective[next(session for session in sessions if session >= day)].append(event)

    cash = realized = Fraction(0)
    quantity = dict.fromkeys(symbols, Fraction(0))
    basis = quantity.copy()
    snapshots = {}
    for day in sessions:
        flow = Fraction(0)
        for event in effective[day]:
            kind = event["type"]
            if kind in ("buy", "sell"):
                symbol = event["symbol"]
                units, price, fee = (Fraction(event[field]) for field in ("quantity", "price", "fee"))
                assert units > 0 and price > 0 and fee >= 0
                if kind == "buy":
                    paid = units * price + fee
                    cash -= paid
                    quantity[symbol] += units
                    basis[symbol] += paid
                else:
                    assert units <= quantity[symbol]
                    released = units * basis[symbol] / quantity[symbol]
                    proceeds = units * price - fee
                    cash += proceeds
                    realized += proceeds - released
                    quantity[symbol] -= units
                    basis[symbol] -= released
            else:
                amount = Fraction(event["amount"])
                assert amount > 0
                signed_amount = -amount if kind in ("withdrawal", "fee") else amount
                cash += signed_amount
                if kind in ("deposit", "withdrawal"):
                    flow += signed_amount
            assert cash >= 0
        held = [symbol for symbol in symbols if quantity[symbol] > 0]
        missing = [(symbol, day) for symbol in held if (symbol, day) not in prices]
        market = {symbol: quantity[symbol] * prices[symbol, day] for symbol in held if (symbol, day) in prices}
        market_total = None if missing else sum(market.values(), Fraction(0))
        snapshots[day] = {
            "cash": cash, "realized": realized, "flow": flow, "quantity": quantity.copy(), "basis": basis.copy(),
            "held": held, "missing": missing, "market": market, "market_total": market_total,
            "nav": None if missing else cash + market_total,
        }
    return snapshots


def decimal(value):
    if isinstance(value, Fraction):
        return Decimal(value.numerator) / Decimal(value.denominator)
    return Decimal(value)


def metric(value, unit, observations, reason=None):
    status = {
        None: "ok",
        "missing_prices": "missing_prices",
        "insufficient_observations": "insufficient_data",
        "zero_variance": "undefined",
        "no_nav_baseline": "no_data",
    }[reason]
    if value is None:
        assert reason is not None
        raw = display = None
    else:
        assert reason is None
        raw = format(decimal(value), "f")
        scaled = decimal(value * 100 if unit == "percent" else value)
        display = format(scaled if unit == "quantity" else scaled.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")
    return {"raw": raw, "value": display, "unit": unit, "status": status, "reason": reason, "observations": observations}


def point(value, unit):
    return metric(value, unit, 1 if value is not None else None, "missing_prices" if value is None else None)


def snapshot_fields(snapshot, assets):
    cash, nav, market = (snapshot[key] for key in ("cash", "nav", "market"))
    missing = bool(snapshot["missing"])
    fields = {
        "cash": point(cash, "usd"),
        "nav": point(nav, "usd"),
        "positions_value": point(snapshot["market_total"], "usd"),
        "realized_pnl": point(snapshot["realized"], "usd"),
        "unrealized_pnl": point(None if missing else sum(market[s] - snapshot["basis"][s] for s in market), "usd"),
        "cash_weight": point(None if nav is None else cash / nav, "percent"),
    }
    sectors = defaultdict(list)
    for symbol in snapshot["held"]:
        quantity, basis = snapshot["quantity"][symbol], snapshot["basis"][symbol]
        value = market.get(symbol)
        sectors[assets[symbol]["sector"]].append(symbol)
        for field, amount, unit in (
            ("quantity", quantity, "quantity"), ("cost_basis", basis, "usd"),
            ("market_value", value, "usd"), ("unrealized_pnl", None if value is None else value - basis, "usd"),
            ("weight", None if nav is None else value / nav, "percent"),
        ):
            fields[f"{symbol}.{field}"] = point(amount, unit)
    largest = None if nav is None else min(market, key=lambda symbol: (-market[symbol], symbol))
    fields["largest_weight"] = point(None if largest is None else market[largest] / nav, "percent")
    for sector, symbols in sorted(sectors.items()):
        fields[f"sector.{sector}.weight"] = point(
            None if nav is None else sum(market[s] for s in symbols) / nav, "percent"
        )
    return fields, largest


def annualized(returns):
    n = len(returns)
    if n < MIN_OBSERVATIONS:
        return tuple(metric(None, unit, n, "insufficient_observations") for unit in ("percent", "ratio"))
    mean = sum(returns) / n
    variance = sum((r - mean) ** 2 for r in returns) / (n - 1)
    volatility = metric(decimal(252 * variance).sqrt(), "percent", n)
    sharpe = (
        metric(decimal(mean) * decimal(Fraction(252) / variance).sqrt(), "ratio", n)
        if variance else metric(None, "ratio", n, "zero_variance")
    )
    return volatility, sharpe


def correlation(links, prices, symbols):
    result = {}
    for left, right in combinations_with_replacement(symbols, 2):
        required = {(symbol, day) for link in links for day in link for symbol in (left, right)}
        missing = sorted(required - prices.keys(), key=lambda key: (key[1], key[0]))
        pairs = []
        for prev, day in links:
            if all((symbol, d) in prices for symbol in (left, right) for d in (prev, day)):
                pairs.append(tuple(prices[s, day] / prices[s, prev] - 1 for s in (left, right)))

        # Verify count by excluding every link which touches the missing set.
        expected_count = len(links) - sum(
            any((s, d) in missing for s in (left, right) for d in link) for link in links
        )
        n = len(pairs)
        assert n == expected_count >= MIN_OBSERVATIONS
        mx = sum(x for x, _ in pairs) / n
        my = sum(y for _, y in pairs) / n
        cross = sum((x - mx) * (y - my) for x, y in pairs)
        sx = sum((x - mx) ** 2 for x, _ in pairs)
        sy = sum((y - my) ** 2 for _, y in pairs)
        assert sx > 0 and sy > 0
        coefficient = decimal(cross) / decimal(sx * sy).sqrt() if left != right else Decimal(1)
        assert -1 <= coefficient <= 1
        result[f"{left}/{right}"] = {**metric(coefficient, "ratio", n), "missing_prices": missing_records(missing)}
    return result


def missing_records(keys):
    return [{"symbol": symbol, "session_date": day} for symbol, day in sorted(set(keys), key=lambda p: (p[1], p[0]))]


def case_answers(demo, case, prices):
    start, end = case["start"], case["as_of"]
    snapshots = replay(demo, prices)
    links = [(a, b) for a, b in pairwise(snapshots) if start <= b <= end]
    assert links and links[0][1] == start and links[-1][1] == end
    historical_missing = {
        gap for day in {d for link in links for d in link} for gap in snapshots[day]["missing"]
    }
    returns, daily = [], {}
    for prev, day in links:
        first, last = snapshots[prev], snapshots[day]
        net = last["flow"]
        if first["nav"] is None or last["nav"] is None:
            day_return, reason = None, "missing_prices"
        elif first["nav"] <= 0:
            day_return, reason = None, "no_nav_baseline"
        else:
            day_return = (last["nav"] - net) / first["nav"] - 1
            reason = None
            returns.append(day_return)
        daily[day] = {
            "nav": point(last["nav"], "usd"),
            "net_cash_flow": point(net, "usd"),
            "daily_return": metric(day_return, "percent", int(day_return is not None), reason),
        }
    excluded = sum(any(snapshots[d]["missing"] for d in link) for link in links)
    assert len(returns) == len(links) - 1 - excluded >= MIN_OBSERVATIONS
    assert snapshots[links[0][0]]["nav"] == 0

    volatility, sharpe = annualized(returns)
    if historical_missing:
        twr = metric(None, "percent", len(returns), "missing_prices")
        mdd = metric(None, "percent", None, "missing_prices")
    else:
        factors = [1 + r for r in returns]
        twr = metric(prod(factors) - 1, "percent", len(returns))
        peak = level = Fraction(1)
        depth = Fraction(0)
        for factor in factors:
            level *= factor
            peak = max(peak, level)
            depth = max(depth, 1 - level / peak)
        mdd = metric(depth, "percent", len(returns) + 1)
    snapshot = snapshots[end]
    fields, largest = snapshot_fields(snapshot, {asset["symbol"]: asset for asset in demo["assets"]})
    return {
        "case": case,
        "baseline": {"session_date": links[0][0], "nav": point(snapshots[links[0][0]]["nav"], "usd")},
        "sessions_in_period": len(links),
        "snapshot": fields,
        "largest_position_symbol": largest,
        "snapshot_missing_prices": missing_records(snapshot["missing"]),
        "period_missing_prices": missing_records(historical_missing),
        "metrics": {"twr": twr, "mdd": mdd, "volatility": volatility, "sharpe": sharpe},
        "correlation": correlation(links, prices, snapshot["held"]),
        "net_cash_flow_total": point(sum(snapshots[day]["flow"] for _, day in links), "usd"),
        "daily_checkpoints": {
            day: daily[day] for day in daily
            if day in {start, end, "2026-09-08", "2026-10-05", "2026-10-06", "2026-10-07"}
        },
    }

def verify_oracles(data, demo, full_prices, gap_prices, repair_prices):
    hole = (demo["missing"]["symbol"], demo["missing"]["session_date"])
    assert set(full_prices) - set(gap_prices) == {hole}
    assert set(repair_prices) == {hole} and gap_prices | repair_prices == full_prices
    full, close_gap, history_gap, restored = (data[key] for key in ("FULL", "GAP-CHOT", "GAP-SAU", "RESTORE"))
    assert full["snapshot"] == history_gap["snapshot"] == restored["snapshot"]
    for key in ("metrics", "correlation", "daily_checkpoints"):
        assert full[key] == restored[key]
    assert close_gap["snapshot_missing_prices"] == missing_records([hole])
    assert history_gap["snapshot_missing_prices"] == []
    assert close_gap["period_missing_prices"] == history_gap["period_missing_prices"] == missing_records([hole])
    assert close_gap["snapshot"]["AAPL.quantity"]["value"] == "30"
    assert close_gap["snapshot"]["cash"]["value"] == "7581.65"
    assert close_gap["snapshot"]["nav"]["value"] is None
    assert close_gap["snapshot"]["GLD.market_value"]["value"] is not None
    assert full["snapshot"]["cash"]["value"] == "8148.60"
    assert full["snapshot"]["AAPL.cost_basis"]["value"] == "3175.10"
    assert full["snapshot"]["GLD.cost_basis"]["value"] == "1588.43"  # exact 1588.425
    assert full["snapshot"]["SPY.cost_basis"]["value"] == "3377.97"
    assert full["snapshot"]["realized_pnl"]["value"] == "72.09"
    assert full["net_cash_flow_total"]["value"] == "16200.00"
    assert full["daily_checkpoints"]["2026-09-08"]["net_cash_flow"]["value"] == "0.00"
    assert full["metrics"]["twr"]["observations"] == 73
    assert history_gap["metrics"]["volatility"]["observations"] == 71
    assert close_gap["metrics"]["volatility"]["observations"] == 42
    assert close_gap["correlation"]["AAPL/SPY"]["observations"] == 43
    assert history_gap["correlation"]["AAPL/SPY"]["observations"] == 72
    assert full["correlation"]["AAPL/SPY"]["observations"] == history_gap["correlation"]["GLD/SPY"]["observations"] == 74
    days = history_gap["daily_checkpoints"]
    assert days["2026-10-05"]["nav"]["value"] is None
    assert days["2026-10-06"]["nav"]["value"] is not None
    assert all(days[d]["daily_return"]["reason"] == "missing_prices" for d in ("2026-10-05", "2026-10-06"))
    assert days["2026-10-07"]["daily_return"]["status"] == "ok"


def comparison_table(data):
    lines = [
        "# T18 · Bảng đối chiếu engine, API và UI",
        "",
        "Bảng sinh từ oracle. Điền bản sao của bảng khi Leader ghim bản tích hợp.",
        "SHA-256 nhận diện gói đầu vào theo từng ca. Cách băm và ánh xạ trường có trong [README](README.md).",
        "Cột SL ghi số quan sát. `null` là giá trị null, `—` là không áp dụng.",
        "",
    ]
    for key, answer in data.items():
        case = answer["case"]
        files = case["prices"] + (" + " + case["repair"] if "repair" in case else "")
        lines.extend((
            f"## {key}",
            "",
            "| Mã ca | Đầu vào (demo.json + CSV) | SHA-256 fixture | Kỳ | as_of | Trường | Kỳ vọng | Trạng thái | Lý do | SL | Engine | API | UI |",
            "|---|---|---|---|---|---|---|---|---|---:|---|---|---|",
        ))

        def row(field, value, status, reason, n):
            displayed = "null" if value is None else value
            count = "null" if n is None else n
            lines.append(
                f"| {key} | {files} | `{answer['fixture_sha256']}` | {case['period']} {case['start']} → {case['as_of']} | "
                f"{case['as_of']} | {field} | {displayed} | {status} | {reason or '—'} | {count} | "
                "CHƯA CHẠY | CHƯA CHẠY | CHƯA CHẠY |"
            )

        def metric_row(field, record):
            value = record["value"]
            if value is not None:
                suffix = {"usd": " USD", "percent": "%", "ratio": "", "quantity": ""}[record["unit"]]
                value += suffix
            row(field, value, record["status"], record["reason"], record["observations"])

        def gap_rows(label, missing):
            status = "missing_prices" if missing else "ok"
            value = ", ".join(f"{gap['symbol']}/{gap['session_date']}" for gap in missing) or "[]"
            row(label, value, status, "missing_prices" if missing else None, "—")

        gap_rows("valuation.missing_prices", answer["snapshot_missing_prices"])
        gap_rows("performance/risk.missing_prices", answer["period_missing_prices"])
        gap_rows("allocation.missing_prices", answer["snapshot_missing_prices"])
        for field, record in answer["snapshot"].items():
            metric_row(field, record)
        largest = answer["snapshot"]["largest_weight"]
        row("largest_position_symbol", answer["largest_position_symbol"], largest["status"],
            largest["reason"], largest["observations"])
        metric_row("baseline.nav", answer["baseline"]["nav"])
        metric_row("net_cash_flow_total", answer["net_cash_flow_total"])
        for field, record in answer["metrics"].items():
            metric_row(field, record)
        for pair, record in answer["correlation"].items():
            missing = ", ".join(f"{gap['symbol']}/{gap['session_date']}" for gap in record["missing_prices"]) or "[]"
            row(f"Pearson {pair}; missing_prices = {missing}", record["value"],
                record["status"], record["reason"], record["observations"])
        for day, fields in answer["daily_checkpoints"].items():
            for field, record in fields.items():
                metric_row(f"series[{day}].{field}", record)
        lines.append("")
    return "\n".join(lines)


def run(write):
    demo_bytes = (FIXTURES / "demo.json").read_bytes()
    demo = json.loads(demo_bytes)
    generated_csv = make_prices(demo)
    raw_csv = {}
    for name, expected in generated_csv.items():
        path = FIXTURES / name
        raw_csv[name] = expected.encode() if write else path.read_bytes()
        assert raw_csv[name] == expected.encode(), f"CSV bytes differ: {path}"
    index = {name: indexed_prices(raw.decode(), demo) for name, raw in raw_csv.items()}
    full, gap, repair = (index[name] for name in ("prices-full.csv", "prices-gap.csv", "prices-repair.csv"))
    outputs = {}
    with localcontext(prec=64):
        for case in demo["cases"]:
            prices = index[case["prices"]]
            if "repair" in case:
                repairs = index[case["repair"]]
                assert not prices.keys() & repairs.keys()
                prices = prices | repairs
            package = [demo_bytes, raw_csv[case["prices"]]]
            if "repair" in case:
                package.append(raw_csv[case["repair"]])
            answer = case_answers(demo, case, prices)
            answer["fixture_sha256"] = sha256(b"\0".join(package)).hexdigest()
            outputs[case["id"]] = answer
        verify_oracles(outputs, demo, full, gap, repair)
    manifest = {name: sha256(contents).hexdigest() for name, contents in {"demo.json": demo_bytes, **raw_csv}.items()}
    files = {
        **{FIXTURES / name: content.decode() for name, content in raw_csv.items()},
        ROOT / "answers.json": canonical_json({"file_sha256": manifest, "cases": outputs}),
        ROOT / "doi-chieu.md": comparison_table(outputs),
    }
    for path, expected in files.items():
        if write:
            path.write_bytes(expected.encode())
        else:
            assert path.read_bytes() == expected.encode(), f"Generated output differs: {path}"
    print(f"PASS: {len(demo['calendar']['sessions'])} XNYS sessions; 12 events; {len(full)}/{len(gap)}/{len(repair)} CSV rows.")
    for key, result in outputs.items():
        m = result["metrics"]
        pairs = ", ".join(f"{k}={v['observations']}" for k, v in result["correlation"].items())
        print(f"{key}: NAV={result['snapshot']['nav']['value']}; TWR n={m['twr']['observations']}; Pearson {pairs}")
    print("PASS: trade chronology, accounting checkpoints, observation counts, missing link and repaired outputs.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Rewrite the generated CSV, JSON and comparison table.")
    args = parser.parse_args()
    run(args.write)
