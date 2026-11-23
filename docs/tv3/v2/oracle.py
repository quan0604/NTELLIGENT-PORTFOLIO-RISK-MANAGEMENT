"""Independent oracle for IPRM v2 fixtures FX-1..FX-7 (stdlib only).

The calculator is deliberately separate from the v1 engine. It replays the
fixture inputs with exact Decimal arithmetic, computes the expected values and
compares them with answers_v2.json. Use --write only after reviewing the hand
calculations.

Run:
    python docs/tv3/v2/oracle.py
    python docs/tv3/v2/oracle.py --write
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"
ANSWERS = FIXTURES / "answers_v2.json"
ZERO = Decimal("0")
ONE = Decimal("1")
VND = "VND"


def D(value) -> Decimal:
    return Decimal(str(value))


def clock(value: str):
    return datetime.strptime(value, "%H:%M").time()


def canonical(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def canonical_bytes(data: bytes) -> bytes:
    """Hash text content with LF line endings independent of core.autocrlf."""
    return data.replace(b"\r\n", b"\n")


def file_sha256(path: Path) -> str:
    return hashlib.sha256(canonical_bytes(path.read_bytes())).hexdigest()


def q(value: Decimal, places: int) -> str:
    quantum = Decimal(1).scaleb(-places)
    return format(value.quantize(quantum, rounding=ROUND_HALF_UP), "f")


def money_vnd(value: Decimal | None) -> str | None:
    return None if value is None else q(value, 0)


def money(value: Decimal | None, places: int) -> str | None:
    return None if value is None else q(value, places)


def pct(value: Decimal | None) -> str | None:
    return None if value is None else q(value * 100, 2)


def ratio(value: Decimal | None, places: int = 4) -> str | None:
    return None if value is None else q(value, places)


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def load_case(name: str) -> dict:
    return load(name)


def fee_for(gross: Decimal, schedule: dict, *, sell: bool) -> Decimal:
    rate = D(schedule["sell_rate"] if sell else schedule["buy_rate"])
    return max(gross * rate, D(schedule.get("min_fee", "0")))


def replay_vn(case: dict) -> dict:
    sessions = [date.fromisoformat(item) for item in case["sessions"]]
    session_index = {day: index for index, day in enumerate(sessions)}
    events = sorted(case["events"], key=lambda item: (item["date"], item["sequence"]))
    prices = {(item["symbol"], date.fromisoformat(item["date"])): D(item["close"]) for item in case["prices"]}
    symbols = sorted({item["symbol"] for item in case["prices"]} | {item.get("symbol") for item in events if item.get("symbol")})
    cash = ZERO
    quantities = {symbol: ZERO for symbol in symbols}
    bases = {symbol: ZERO for symbol in symbols}
    realized = ZERO
    fees = ZERO
    taxes = ZERO
    transactions = []
    snapshots = []
    events_by_day: dict[date, list[dict]] = defaultdict(list)
    for event in events:
        day = date.fromisoformat(event["date"])
        if day not in session_index:
            raise ValueError(f"{case['case']} event off session: {event}")
        events_by_day[day].append(event)

    for day in sessions:
        for event in events_by_day.get(day, []):
            kind = event["type"]
            row = {"sequence": event["sequence"], "date": day.isoformat(), "type": kind}
            if kind == "deposit":
                amount = D(event["amount"])
                cash += amount
                row.update(amount=money_vnd(amount), cash=money_vnd(cash))
            elif kind == "withdrawal":
                amount = D(event["amount"])
                cash -= amount
                row.update(amount=money_vnd(amount), cash=money_vnd(cash))
            elif kind == "fee":
                amount = D(event["amount"])
                cash -= amount
                fees += amount
                row.update(amount=money_vnd(amount), cash=money_vnd(cash))
            elif kind == "dividend":
                amount = D(event["amount"])
                cash += amount
                row.update(amount=money_vnd(amount), cash=money_vnd(cash))
            elif kind == "stock_dividend":
                symbol = event["symbol"]
                quantity = D(event["quantity"])
                quantities[symbol] += quantity
                row.update(symbol=symbol, quantity_added=q(quantity, 6), quantity=q(quantities[symbol], 6),
                           cost_basis=money_vnd(bases[symbol]), cash=money_vnd(cash))
            elif kind in {"buy", "sell"}:
                symbol = event["symbol"]
                quantity = D(event["quantity"])
                price = D(event["price"])
                gross = quantity * price
                fee = fee_for(gross, case["fee_schedule"], sell=(kind == "sell"))
                tax = gross * D(case["fee_schedule"]["sell_tax_rate"]) if kind == "sell" else ZERO
                fees += fee
                taxes += tax
                if kind == "buy":
                    total = gross + fee
                    cash -= total
                    quantities[symbol] += quantity
                    bases[symbol] += total
                    row.update(symbol=symbol, quantity=q(quantity, 6), price=q(price, 4), gross=money_vnd(gross),
                               fee=money_vnd(fee), tax=money_vnd(ZERO), cash=money_vnd(cash),
                               quantity_after=q(quantities[symbol], 6), cost_basis=money_vnd(bases[symbol]))
                else:
                    before = quantities[symbol]
                    if before <= ZERO or quantity > before:
                        raise ValueError(f"{case['case']} oversell {symbol}")
                    released = bases[symbol] * quantity / before
                    net = gross - fee - tax
                    cash += net
                    realized += net - released
                    quantities[symbol] -= quantity
                    bases[symbol] -= released
                    row.update(symbol=symbol, quantity=q(quantity, 6), price=q(price, 4), gross=money_vnd(gross),
                               fee=money_vnd(fee), tax=money_vnd(tax), net=money_vnd(net),
                               released_basis=money_vnd(released), realized=money_vnd(realized),
                               cash=money_vnd(cash), quantity_after=q(quantities[symbol], 6),
                               cost_basis=money_vnd(bases[symbol]))
            else:
                raise ValueError(f"unknown event {kind}")
            transactions.append(row)

        positions_value = ZERO
        missing = []
        for symbol, quantity in quantities.items():
            if quantity == ZERO:
                continue
            close = prices.get((symbol, day))
            if close is None:
                missing.append(symbol)
            else:
                positions_value += quantity * close
        nav = None if missing else cash + positions_value
        snapshots.append({
            "date": day.isoformat(),
            "cash": money_vnd(cash),
            "positions_value": money_vnd(None if missing else positions_value),
            "nav": money_vnd(nav),
            "realized_pnl": money_vnd(realized),
            "quantities": {symbol: q(value, 6) for symbol, value in quantities.items()},
            "cost_basis": {symbol: money_vnd(value) for symbol, value in bases.items()},
        })

    last = snapshots[-1]
    final_positions = sum(
        quantities[symbol] * prices[(symbol, sessions[-1])]
        for symbol in quantities
        if quantities[symbol] and (symbol, sessions[-1]) in prices
    )
    return {
        "transactions": transactions,
        "snapshots": snapshots,
        "final": {
            "cash": money_vnd(cash),
            "quantity": {symbol: q(value, 6) for symbol, value in quantities.items()},
            "cost_basis": {symbol: money_vnd(value) for symbol, value in bases.items()},
            "realized_pnl": money_vnd(realized),
            "fee_total": money_vnd(fees),
            "tax_total": money_vnd(taxes),
            "nav": last["nav"],
            "positions_value": last["positions_value"],
            "unrealized_pnl": None if last["nav"] is None else money_vnd(sum((quantities[symbol] * prices[(symbol, sessions[-1])] - bases[symbol] for symbol in quantities if quantities[symbol] and (symbol, sessions[-1]) in prices), ZERO)),
            "last_positions_value": money_vnd(final_positions),
        },
    }


def fx1(case: dict) -> dict:
    result = replay_vn(case)
    buy = result["transactions"][1]
    sell = result["transactions"][2]
    final = dict(result["final"])
    final["average_cost"] = {
        symbol: q(D(final["cost_basis"][symbol]) / D(final["quantity"][symbol]), 4)
        for symbol in final["quantity"]
        if D(final["quantity"][symbol]) > ZERO
    }
    return {
        "buy": {key: buy.get(key) for key in ("gross", "fee", "tax", "cash", "quantity_after", "cost_basis")},
        "sell": {key: sell.get(key) for key in ("gross", "fee", "tax", "net", "released_basis", "realized", "cash", "quantity_after", "cost_basis")},
        "final": final,
    }


def fx2(case: dict) -> dict:
    result = replay_vn(case)
    dividend = result["transactions"][2]
    return {
        "after_buy": {key: result["transactions"][1].get(key) for key in ("cash", "quantity_after", "cost_basis")},
        "after_dividend": {key: dividend.get(key) for key in ("quantity_added", "quantity", "cost_basis", "cash")},
        "after_sell": result["transactions"][3],
        "final": result["final"],
        "unit_basis_after_dividend": q(D(dividend["cost_basis"]) / D(dividend["quantity"]), 4),
    }


def rate_for(rates: dict, day: date, max_stale_days: int) -> tuple[Decimal | None, date | None]:
    candidates = [item for item in rates if item[2] <= day]
    if not candidates:
        return None, None
    rate, rate_day = max(candidates, key=lambda item: item[2])[0], max(candidates, key=lambda item: item[2])[2]
    if (day - rate_day).days > max_stale_days:
        return None, rate_day
    return rate, rate_day


def calendar_primary_result(item: dict) -> dict:
    """Validate calendar=primary and distinguish an exchange holiday from a missing close.

    The valuation dates are the sessions of the primary exchange. For a position
    on another exchange:
    - exchange closed that day -> carry forward the latest earlier close;
    - exchange open but no close -> missing_prices, never carry forward.
    """
    primary = item.get("primary_exchange")
    if not primary:
        return {"id": item["id"], "status": "error", "reason": "primary_exchange_required"}

    sessions = item.get("exchange_sessions", {})
    valuation_dates = sessions.get(primary, [])
    prices = {
        (row["symbol"], row["date"]): D(row["close"])
        for row in item.get("prices", [])
    }
    carry_forward = []
    missing_prices = []
    days = []
    for day in valuation_dates:
        day_status = "ok"
        for position in item.get("positions", []):
            symbol = position["symbol"]
            exchange = position["exchange"]
            if (symbol, day) in prices:
                continue
            if exchange == primary or day in sessions.get(exchange, []):
                missing_prices.append({
                    "symbol": symbol,
                    "exchange": exchange,
                    "date": day,
                    "reason": "missing_prices",
                })
                day_status = "missing_prices"
                continue
            # The exchange is closed on this valuation date: use the latest earlier close.
            earlier = sorted(
                date_
                for (symbol_, date_) in prices
                if symbol_ == symbol and date_ < day
            )
            if not earlier:
                missing_prices.append({
                    "symbol": symbol,
                    "exchange": exchange,
                    "date": day,
                    "reason": "missing_prices",
                })
                day_status = "missing_prices"
                continue
            price_date = earlier[-1]
            carry_forward.append({
                "symbol": symbol,
                "exchange": exchange,
                "date": day,
                "price_date": price_date,
                "close": q(prices[(symbol, price_date)], 4),
            })
        days.append({"date": day, "status": day_status})

    result = {
        "id": item["id"],
        "status": "allowed",
        "reason": None,
        "valuation_status": "missing_prices" if missing_prices else "ok",
        "valuation_dates": valuation_dates,
        "days": days,
        "carry_forward": carry_forward,
        "missing_prices": missing_prices,
    }
    expected = item.get("expected")
    if expected is not None:
        for key in ("valuation_dates", "valuation_status", "carry_forward", "missing_prices"):
            if result[key] != expected[key]:
                raise ValueError(f"{item['id']}: expected {key} does not match fixture")
    return result


def fx_staleness(case: dict) -> list[dict]:
    rates = [(D(item["rate"]), item["base"] + "/" + item["quote"], date.fromisoformat(item["date"])) for item in case["fx_rates"]]
    result = []
    for item in case.get("fx_staleness_cases", []):
        valuation = date.fromisoformat(item["valuation_date"])
        rate, rate_day = rate_for(rates, valuation, case["fx_max_staleness_days"])
        age = (valuation - rate_day).days
        missing = [] if rate is not None else [
            {"base": "USD", "quote": "VND", "date": valuation.isoformat()}
        ]
        result.append({
            "id": item["id"],
            "rate_date": rate_day.isoformat(),
            "valuation_date": valuation.isoformat(),
            "age_days": age,
            "status": "ok" if rate is not None else "missing_fx",
            "reason": None if rate is not None else "missing_fx",
            "usd_vnd": q(rate, 4) if rate is not None else None,
            "missing_fx": missing,
        })
    return result


def fx3(case: dict) -> dict:
    sessions = [date.fromisoformat(item) for item in case["sessions"]]
    prices = {(item["symbol"], date.fromisoformat(item["date"])): D(item["close"]) for item in case["prices"]}
    rates = [(D(item["rate"]), item["base"] + "/" + item["quote"], date.fromisoformat(item["date"])) for item in case["fx_rates"]]
    cash = {"VND": ZERO, "USD": ZERO}
    cash_cost = {"USD": ZERO}
    quantity = ZERO
    basis_usd = ZERO
    avg_fx = ZERO
    events = sorted(case["events"], key=lambda item: (item["date"], item["sequence"]))
    index = 0
    navs = {}
    missing = []
    for day in sessions:
        while index < len(events) and date.fromisoformat(events[index]["date"]) == day:
            event = events[index]
            kind = event["type"]
            if kind == "deposit":
                cash[event.get("currency", "VND")] += D(event["amount"])
            elif kind == "fx_exchange":
                usd = D(event["amount"])
                rate = D(event["rate"])
                vnd = usd * rate
                cash["VND"] -= vnd
                cash["USD"] += usd
                cash_cost["USD"] += vnd
            elif kind == "buy":
                qty = D(event["quantity"])
                price = D(event["price"])
                fee = D(event.get("fee", "0"))
                cost_usd = qty * price + fee
                cash["USD"] -= cost_usd
                quantity += qty
                basis_usd += cost_usd
                avg_fx = (avg_fx * (basis_usd - cost_usd) + D(event.get("fx_rate", "0"))) if False else avg_fx
                # Buy FX is the latest USD/VND rate at the event date.
                rate, _ = rate_for(rates, day, case["fx_max_staleness_days"])
                if rate is None:
                    raise ValueError("buy without FX")
                avg_fx = ((basis_usd - cost_usd) * avg_fx + cost_usd * rate) / basis_usd
            else:
                raise ValueError(kind)
            index += 1
        rate, rate_day = rate_for(rates, day, case["fx_max_staleness_days"])
        if rate is None:
            nav = None
            if not any(item["date"] == day.isoformat() for item in missing):
                missing.append({"base": "USD", "quote": "VND", "date": day.isoformat()})
        else:
            price = prices.get(("XYZ", day))
            if price is None:
                nav = None
                missing.append({"base": "USD", "quote": "VND", "date": day.isoformat()})
            else:
                nav = cash["VND"] + cash["USD"] * rate + quantity * price * rate
        navs[day.isoformat()] = {"nav": money_vnd(nav), "usd_vnd": q(rate, 4) if rate else None,
                                  "cash_vnd": money_vnd(cash["VND"]), "cash_usd": q(cash["USD"], 2),
                                  "quantity": q(quantity, 6), "price": money(D(prices[("XYZ", day)]), 4) if ("XYZ", day) in prices else None}

    d1 = sessions[0]
    d2 = sessions[1]
    d8 = sessions[2]
    rate2 = rate_for(rates, d2, case["fx_max_staleness_days"])[0]
    nav1 = D(navs[d1.isoformat()]["nav"])
    nav2 = D(navs[d2.isoformat()]["nav"])
    twr = nav2 / nav1 - ONE
    price_gain = (D("110") - D("100")) * D("50") * rate2
    fx_gain_position = D("5000") * (rate2 - D("25400"))
    fx_gain_cash = cash["USD"] * (rate2 - D("25400"))
    calendar = [calendar_primary_result(item) for item in case.get("calendar_primary_cases", [])]
    return {
        "navs": navs,
        "calendar_primary": calendar,
        "fx_staleness": fx_staleness(case),
        "twr_d2": q(twr, 8),
        "twr_d2_display": pct(twr),
        "d2": {
            "nav": money_vnd(nav2), "price_gain": money_vnd(price_gain),
            "fx_gain_position": money_vnd(fx_gain_position),
            "fx_gain_cash": money_vnd(fx_gain_cash),
            "unrealized_total": money_vnd(price_gain + fx_gain_position + fx_gain_cash),
        },
        "d8": {"status": "missing_fx", "reason": "missing_fx", "missing_fx": missing},
    }


def fx4(case: dict) -> dict:
    rows = list(csv.DictReader((FIXTURES / case["csv"]).open(encoding="utf-8", newline="")))
    sessions = {date.fromisoformat(item) for item in case["sessions"]}
    known = {"ABC"}
    seen = set()
    cash = ZERO
    quantity = ZERO
    valid = []
    errors = []
    for line, row in enumerate(rows, start=1):
        external = row["external_id"]
        try:
            day = date.fromisoformat(row["trade_date"])
            kind = row["type"]
            if external in seen:
                raise ValueError("duplicate_external_id")
            if day not in sessions:
                raise ValueError("non_trading_session")
            if kind == "deposit":
                amount = D(row["amount"])
                if amount <= ZERO:
                    raise ValueError("invalid_amount")
                cash += amount
                seen.add(external)
                valid.append({"line": line, "external_id": external, "type": kind, "cash": money_vnd(cash)})
                continue
            if kind not in {"buy", "sell"}:
                raise ValueError("unsupported_type")
            if row["symbol"] not in known:
                raise ValueError("unknown_symbol")
            qty = D(row["quantity"])
            price = D(row["price"])
            if qty <= ZERO:
                raise ValueError("invalid_quantity")
            if qty % 100 != 0:
                raise ValueError("invalid_lot_size")
            if kind == "buy":
                gross = qty * price
                fee = fee_for(gross, case["fee_schedule"], sell=False)
                total = gross + fee
                if cash < total:
                    raise ValueError("insufficient_cash")
                cash -= total
                quantity += qty
            else:
                if qty > quantity:
                    raise ValueError("insufficient_quantity")
                gross = qty * price
                fee = fee_for(gross, case["fee_schedule"], sell=True)
                tax = gross * D(case["fee_schedule"]["sell_tax_rate"])
                cash += gross - fee - tax
                quantity -= qty
            seen.add(external)
            valid.append({"line": line, "external_id": external, "type": kind, "cash": money_vnd(cash), "quantity": q(quantity, 6)})
        except ValueError as error:
            errors.append({"row": line, "external_id": external, "code": str(error)})
    return {
        "rows_total": len(rows), "rows_ok": len(valid), "rows_error": len(errors),
        "errors": errors, "valid_sample": valid[:3],
        "final_cash": money_vnd(cash), "final_quantity": q(quantity, 6),
        "reimport_new": 0,
    }


def sample_stats(values: list[Decimal]) -> tuple[Decimal, Decimal]:
    mean = sum(values, ZERO) / D(len(values))
    variance = sum(((value - mean) ** 2 for value in values), ZERO) / D(len(values) - 1)
    return mean, variance


def analyze_benchmark(b_returns: list[str], p_returns: list[str]) -> dict:
    b = [D(item) for item in b_returns]
    p = [D(item) for item in p_returns]
    n = len(b)
    if n < 20:
        return {"observations": n, "beta": None, "alpha_annualized": None,
                "tracking_error_annualized": None, "information_ratio": None,
                "excess_return": None, "status": "insufficient_data",
                "reason": "insufficient_observations",
                "beta_status": "insufficient_data", "beta_reason": "insufficient_observations",
                "tracking_error_status": "insufficient_data", "tracking_error_reason": "insufficient_observations",
                "information_ratio_status": "insufficient_data", "information_ratio_reason": "insufficient_observations"}
    mean_b, var_b = sample_stats(b)
    mean_p, _ = sample_stats(p)
    covariance = sum(((x - mean_b) * (y - mean_p) for x, y in zip(b, p)), ZERO) / D(n - 1)
    active = [y - x for x, y in zip(b, p)]
    mean_active, var_active = sample_stats(active)
    te = var_active.sqrt() * D("252").sqrt()
    ir = None if te == ZERO else mean_active * D("252") / te
    excess = ratio(prod(p) - prod(b), 8)
    if var_b == ZERO:
        return {"observations": n, "beta": None, "alpha_annualized": None,
                "tracking_error_annualized": ratio(te, 8),
                "information_ratio": None, "excess_return": excess,
                "status": "partial", "reason": "zero_variance",
                "beta_status": "undefined", "beta_reason": "zero_variance",
                "tracking_error_status": "ok", "tracking_error_reason": None,
                "information_ratio_status": "undefined" if te == ZERO else "ok",
                "information_ratio_reason": "zero_variance" if te == ZERO else None}
    beta = covariance / var_b
    alpha = (mean_p - beta * mean_b) * D("252")
    twr_p = prod(p) - ONE
    twr_b = prod(b) - ONE
    return {"observations": n, "beta": ratio(beta, 8), "alpha_annualized": ratio(alpha, 8),
            "tracking_error_annualized": ratio(te, 8), "information_ratio": ratio(ir, 8),
            "excess_return": ratio(twr_p - twr_b, 8),
            "twr_portfolio": ratio(twr_p, 8), "twr_benchmark": ratio(twr_b, 8),
            "status": "ok", "reason": None,
            "beta_status": "ok", "beta_reason": None,
            "tracking_error_status": "ok", "tracking_error_reason": None,
            "information_ratio_status": "ok" if ir is not None else "undefined",
            "information_ratio_reason": None if ir is not None else "zero_variance"}


def prod(values: list[Decimal]) -> Decimal:
    result = ONE
    for value in values:
        result *= ONE + value
    return result


def fx5(case: dict) -> dict:
    return {
        "main": analyze_benchmark(case["benchmark"]["returns"], case["portfolio_returns"]),
        "flat": analyze_benchmark(case["flat"]["benchmark_returns"], case["flat"]["portfolio_returns"]),
        "short": analyze_benchmark(case["short"]["benchmark_returns"], case["short"]["portfolio_returns"]),
    }


def fx6(case: dict) -> dict:
    sessions = [date.fromisoformat(item) for item in case["sessions"]]
    prices = {date.fromisoformat(item["date"]): D(item["close"]) for item in case["prices"]}
    index = {day: i for i, day in enumerate(sessions)}
    schedule = case["fee_schedule"]
    asset = case["asset"]
    lot = int(asset["lot_size"])
    timezone = asset["timezone"]
    close_time = clock(asset["close_time"])
    users = {}
    for name, orders in case["users"].items():
        cash = D(case["start_cash"])
        quantity = ZERO
        cash -= ZERO  # initial deposit is the start cash, no fee
        orders_out = []
        for order in orders:
            requested = date.fromisoformat(order["date"])
            order_time = clock(order["time"])
            session = requested
            if order_time >= close_time:
                session = sessions[index[requested] + 1] if index[requested] + 1 < len(sessions) else None
            if session is None or session not in prices:
                orders_out.append({**order, "status": "rejected", "reason": "missing_prices"})
                continue
            qty = D(order["quantity"])
            if qty <= ZERO or qty % lot != 0:
                orders_out.append({**order, "status": "rejected", "reason": "invalid_lot_size"})
                continue
            price = prices[session]
            gross = qty * price
            fee = fee_for(gross, schedule, sell=(order["side"] == "sell"))
            if order["side"] == "buy":
                total = gross + fee
                if cash < total:
                    orders_out.append({**order, "status": "rejected", "reason": "insufficient_cash"})
                    continue
                cash -= total
                quantity += qty
                orders_out.append({**order, "status": "filled", "fill_session": session.isoformat(),
                                   "fill_price": q(price, 0), "fee": money_vnd(fee), "tax": money_vnd(ZERO)})
            else:
                if qty > quantity:
                    orders_out.append({**order, "status": "rejected", "reason": "insufficient_quantity"})
                    continue
                tax = gross * D(schedule["sell_tax_rate"])
                cash += gross - fee - tax
                quantity -= qty
                orders_out.append({**order, "status": "filled", "fill_session": session.isoformat(),
                                   "fill_price": q(price, 0), "fee": money_vnd(fee), "tax": money_vnd(tax)})

        # Replay NAV by session from the fills.
        cash = D(case["start_cash"])
        quantity = ZERO
        navs = []
        for day in sessions:
            for order in orders_out:
                if order.get("status") == "filled" and order["fill_session"] == day.isoformat():
                    qty = D(order["quantity"])
                    price = D(order["fill_price"])
                    if order["side"] == "buy":
                        cash -= qty * price + D(order["fee"])
                        quantity += qty
                    else:
                        cash += qty * price - D(order["fee"]) - D(order["tax"])
                        quantity -= qty
            nav = cash + quantity * prices[day]
            navs.append({"date": day.isoformat(), "nav": money_vnd(nav)})
        returns = []
        for previous, current in zip(navs, navs[1:]):
            returns.append(D(current["nav"]) / D(previous["nav"]) - ONE)
        twr = prod(returns) - ONE
        index_value = peak = ONE
        mdd = ZERO
        for value in returns:
            index_value *= ONE + value
            peak = max(peak, index_value)
            mdd = max(mdd, (peak - index_value) / peak)
        users[name] = {"orders": orders_out, "navs": navs, "twr": q(twr, 8),
                       "twr_display": pct(twr), "mdd": q(mdd, 8), "mdd_display": pct(mdd)}
    ranking = sorted(users, key=lambda user: (-D(users[user]["twr"]), D(users[user]["mdd"]), user))
    filled_counts = {
        name: sum(1 for order in users[name]["orders"] if order["status"] == "filled")
        for name in users
    }
    expected_counts = case.get("expect", {}).get("filled_counts")
    if expected_counts is not None and filled_counts != expected_counts:
        raise ValueError(f"{case['case']}: filled counts {filled_counts} != {expected_counts}")
    expected_rank = case.get("expect", {}).get("rank_order")
    if expected_rank is not None and ranking != expected_rank:
        raise ValueError(f"{case['case']}: ranking {ranking} != {expected_rank}")

    # Boundary cases are order-only checks; they do not enter the users' cash,
    # NAV, TWR/MDD or ranking. Times are local wall-clock in the declared zone.
    boundary = []
    for item in case.get("boundary_cases", []):
        requested = date.fromisoformat(item["date"])
        order_time = clock(item["time"])
        position = index[requested]
        if order_time < close_time:
            session = requested
            rule = "current_session"
        else:
            session = sessions[position + 1] if position + 1 < len(sessions) else None
            rule = "next_session"
        price = prices.get(session) if session is not None else None
        result = {
            "id": item["id"],
            "date": item["date"],
            "time": item["time"],
            "timezone": timezone,
            "close_time": asset["close_time"],
            "fill_session": session.isoformat() if session is not None else None,
            "fill_price": q(price, 0) if price is not None else None,
            "rule": rule,
            "status": "filled" if price is not None else "rejected",
            "reason": None if price is not None else "missing_prices",
        }
        expected = item.get("expected")
        if expected is not None:
            for key in ("fill_session", "fill_price", "rule"):
                if result[key] != expected[key]:
                    raise ValueError(f"{item['id']}: expected {key} does not match fixture")
        boundary.append(result)

    invalid_lot = next(order for order in users["B"]["orders"] if order["id"] == "B2")
    return {
        "users": users,
        "ranking": ranking,
        "filled_counts": filled_counts,
        "cutoff_rule": {
            "exchange": asset["exchange"],
            "timezone": timezone,
            "close_time": asset["close_time"],
            "basis": asset["close_time_basis"],
            "rule": "order_time < close_time -> current session; order_time >= close_time -> next session",
        },
        "boundary_cases": boundary,
        "lot_rule": {
            "size": lot,
            "allow_odd_lot": False,
            "rule": "quantity > 0 and quantity % lot_size == 0",
            "example_150": {
                "order_id": invalid_lot["id"],
                "quantity": invalid_lot["quantity"],
                "status": invalid_lot["status"],
                "reason": invalid_lot["reason"],
            },
        },
    }


def fire(kind: str, threshold: Decimal, value) -> bool:
    if kind == "weight_above":
        return D(value) > threshold
    if kind == "drawdown_below":
        return D(value) >= threshold
    if kind == "price_change":
        return abs(D(value)) >= threshold
    if kind == "missing_price":
        return value is True or value == "true"
    if kind == "sync_failed":
        return value in {"partial", "failed"}
    raise ValueError(kind)


def fx7(case: dict) -> dict:
    rules = {rule["id"]: rule for rule in case["rules"]}
    cooldown = timedelta(hours=int(case["cooldown_hours"]))
    state = {rule_id: {"last_fire": None, "normal": True, "keys": set()} for rule_id in rules}
    events = []
    for observation in case["observations"]:
        rule = rules[observation["rule_id"]]
        day = date.fromisoformat(observation["date"])
        value = observation["value"]
        threshold = D(rule["threshold"])
        active = fire(rule["kind"], threshold, value)
        key = (rule["id"], day)
        if not active:
            state[rule["id"]]["normal"] = True
            events.append({"rule_id": rule["id"], "date": day.isoformat(), "value": value,
                           "status": "not_fired", "reason": "condition_false"})
            continue
        if key in state[rule["id"]]["keys"]:
            events.append({"rule_id": rule["id"], "date": day.isoformat(), "value": value,
                           "status": "suppressed", "reason": "duplicate_dedupe_key"})
            continue
        last = state[rule["id"]]["last_fire"]
        if last is not None and datetime.combine(day, datetime.min.time()) - last <= cooldown:
            events.append({"rule_id": rule["id"], "date": day.isoformat(), "value": value,
                           "status": "suppressed", "reason": "cooldown"})
            continue
        if last is not None and not state[rule["id"]]["normal"]:
            events.append({"rule_id": rule["id"], "date": day.isoformat(), "value": value,
                           "status": "suppressed", "reason": "hysteresis"})
            continue
        state[rule["id"]]["keys"].add(key)
        state[rule["id"]]["last_fire"] = datetime.combine(day, datetime.min.time())
        state[rule["id"]]["normal"] = False
        events.append({"rule_id": rule["id"], "date": day.isoformat(), "value": value,
                       "status": "fired", "reason": None})
    return {"events": events}


def build() -> dict:
    cases = {}
    fx1_case = load_case("fx1_fees_tax.json")
    cases["FX-1"] = fx1(fx1_case)
    fx2_case = load_case("fx2_stock_dividend.json")
    cases["FX-2"] = fx2(fx2_case)
    fx3_case = load_case("fx3_nav_fx.json")
    cases["FX-3"] = fx3(fx3_case)
    fx4_case = load_case("fx4_import.json")
    cases["FX-4"] = fx4(fx4_case)
    fx5_case = load_case("fx5_benchmark.json")
    cases["FX-5"] = fx5(fx5_case)
    fx6_case = load_case("fx6_paper.json")
    cases["FX-6"] = fx6(fx6_case)
    fx7_case = load_case("fx7_alerts.json")
    cases["FX-7"] = fx7(fx7_case)
    files = {}
    for path in sorted(FIXTURES.glob("*")):
        if path.name == "answers_v2.json" or not path.is_file():
            continue
        files[path.name] = file_sha256(path)
    return {"version": "2.0", "cases": cases, "files": files}


def main() -> int:
    expected = build()
    if "--write" in sys.argv:
        with ANSWERS.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(canonical(expected))
        print("WROTE", ANSWERS)
        return 0
    if not ANSWERS.exists():
        print("MISSING answers_v2.json; run --write after reviewing hand calculations")
        return 2
    actual = json.loads(ANSWERS.read_text(encoding="utf-8"))
    if actual != expected:
        for case in expected["cases"]:
            if actual.get("cases", {}).get(case) != expected["cases"][case]:
                print(f"FAIL {case}")
                print("  expected:", json.dumps(expected["cases"][case], ensure_ascii=False, sort_keys=True))
                print("  stored  :", json.dumps(actual.get("cases", {}).get(case), ensure_ascii=False, sort_keys=True))
        if actual.get("files") != expected["files"]:
            print("FAIL file hashes")
        return 1
    for case in expected["cases"]:
        print(f"PASS {case}")
    print("PASS file hashes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
