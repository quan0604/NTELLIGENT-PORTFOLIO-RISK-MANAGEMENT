"""Tính lại chỉ số rủi ro từ fixture T03, độc lập với số trong hợp đồng.

Nguồn quy ước: docs/tv3/quy-uoc-tinh.md mục 2, 3 và 4 tại tv3/t03-quy-uoc-tinh @ 4cd79cc.
Nguồn dữ liệu: docs/hop-dong/fixtures-t03/*.json (bản sao chỉ đọc, xem README ở đó).
Mọi phép tính dùng Decimal, không làm tròn trung gian. Làm tròn ROUND_HALF_UP đúng một lần,
ở bước in kết quả, giống biên API.

Chạy từ thư mục backend/:

    uv run --locked python ../docs/hop-dong/tinh_lai_rui_ro_t03.py

Thoát 0 khi bốn số chính và mọi trạng thái khớp số kỳ vọng; thoát 1 nếu lệch.
Mục 5 kiểm ba kịch bản dựng trong script (tiền mặt, MDD 25%, giá đứng yên kèm nạp/rút), không có
fixture T03 riêng; mỗi kịch bản ghi rõ sổ giả định trong ghi_chu của mau/rui-ro.json.
Kiểm tra độc lập: script không đọc số từ openapi.yaml hay mau/rui-ro.json. Các số kỳ vọng
dưới đây chỉ là đối chiếu, lấy từ đề bài và từ fixture.
"""

from __future__ import annotations

import json
import sys
from decimal import ROUND_HALF_UP, Decimal as D, getcontext
from pathlib import Path

getcontext().prec = 60
TWO = D("0.01")
TRADING_DAYS = D(252)
MIN_OBS = 20
HERE = Path(__file__).resolve().parent
FIX = HERE / "fixtures-t03"


def load_fixture(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


def r2(x: D) -> D:
    return x.quantize(TWO, rounding=ROUND_HALF_UP)


def closes_of(fx: dict) -> dict[tuple[str, str], D]:
    return {(p["symbol"], p["date"]): D(p["close"]) for p in fx["prices"]}


def simulate(fx: dict, events: list[dict] | None = None) -> dict:
    """Phát lại sổ theo (date, sequence). NAV = None khi còn vị thế thiếu giá cuối phiên."""
    sessions = fx["sessions"]
    closes = closes_of(fx)
    evs = sorted(events if events is not None else fx.get("events", []), key=lambda e: (e["date"], e["sequence"]))
    by_date: dict[str, list[dict]] = {}
    for e in evs:
        if e["type"] in ("buy", "sell") and e["date"] not in sessions:
            raise ValueError(f"mua/bán ngoài phiên XNYS bị từ chối (T03 B1): {e['date']}")
        # Nạp/rút ngoài lịch ghi vào phiên XNYS kế tiếp (T03 mục 3, khoản 1). Sau phiên cuối thì bỏ.
        phien = next((s for s in sessions if s >= e["date"]), None)
        if phien is not None:
            by_date.setdefault(phien, []).append(e)

    cash = D(0)
    qty: dict[str, D] = {}
    cost: dict[str, D] = {}
    out = {"sessions": sessions, "nav": {}, "flow": {}, "cash": {}, "mv": {}, "missing": [], "held": {},
           "sectors": {a["symbol"]: (a.get("sector") or "unclassified") for a in fx.get("assets", [])}}
    for s in sessions:
        flow = D(0)
        for e in by_date.get(s, []):
            t = e["type"]
            if t == "deposit":
                a = D(e["amount"])
                cash += a
                flow += a
            elif t == "withdrawal":
                a = D(e["amount"])
                cash -= a
                flow -= a
            elif t == "buy":
                sym, q, p = e["symbol"], D(e["quantity"]), D(e["price"])
                fee = D(e.get("fee", "0"))
                cash -= q * p + fee
                qty[sym] = qty.get(sym, D(0)) + q
                cost[sym] = cost.get(sym, D(0)) + q * p + fee
            elif t == "sell":
                sym, q, p = e["symbol"], D(e["quantity"]), D(e["price"])
                fee = D(e.get("fee", "0"))
                big_q, big_b = qty[sym], cost[sym]
                c_out = q * (big_b / big_q)  # giá vốn xuất theo bình quân gia quyền
                cash += q * p - fee
                qty[sym] = big_q - q
                cost[sym] = big_b - c_out
            elif t == "fee":
                cash -= D(e["amount"])
            elif t == "dividend":
                cash += D(e["amount"])
            else:
                raise ValueError(f"loại sự kiện chưa hỗ trợ: {t}")
        out["flow"][s] = flow
        mv_total = D(0)
        mv_by_sym: dict[str, D] = {}
        missing_here = False
        for sym, q in qty.items():
            if q == 0:
                continue
            c = closes.get((sym, s))
            if c is None:
                missing_here = True
                out["missing"].append((sym, s))
            else:
                mv_by_sym[sym] = q * c
                mv_total += q * c
        out["cash"][s] = cash
        out["mv"][s] = mv_by_sym
        out["held"][s] = sorted(sym for sym, q in qty.items() if q != 0)
        out["nav"][s] = None if missing_here else cash + mv_total
    return out


def daily_returns(sim: dict, start: str, end: str) -> list[tuple[str, D | None, str | None]]:
    """Lợi suất phiên trong [start, end]. Phiên mốc trước kỳ không được tính (quy ước B4)."""
    s = sim["sessions"]
    out: list[tuple[str, D | None, str | None]] = []
    for i in range(1, len(s)):
        prev, cur = s[i - 1], s[i]
        if not (start <= cur <= end):
            continue
        n1, n0 = sim["nav"][cur], sim["nav"][prev]
        if n1 is None or n0 is None:
            out.append((cur, None, "missing_prices"))
        elif n0 <= 0:
            out.append((cur, None, "no_nav_baseline"))
        else:
            out.append((cur, (n1 - sim["flow"][cur]) / n0 - 1, None))
    return out


def vol_sharpe(rs: list[D]) -> dict:
    n = len(rs)
    mean = sum(rs) / n
    s = (sum((r - mean) ** 2 for r in rs) / (n - 1)).sqrt()
    vol_pct = s * TRADING_DAYS.sqrt() * 100
    sharpe = None if s == 0 else mean / s * TRADING_DAYS.sqrt()
    return {"n": n, "mean": mean, "s": s, "vol_pct": vol_pct, "sharpe": sharpe}


def max_drawdown(rs: list[D]) -> tuple[D, int]:
    """MDD từ chỉ số TWR bắt đầu từ 100 (quy ước mục 4). Trả (phần trăm, số điểm chỉ số kể cả mốc)."""
    idx = [D(100)]
    for r in rs:
        idx.append(idx[-1] * (1 + r))
    peak, worst = idx[0], D(0)
    for v in idx:
        peak = max(peak, v)
        worst = max(worst, (peak - v) / peak)
    return worst * 100, len(idx)


def spans_recapitalization(sim: dict, start: str, end: str) -> bool:
    """Kỳ có NAV dương, rồi NAV 0, rồi NAV dương lại, kể cả phiên ngay trước kỳ (T15 dòng 110–126)."""
    s = sim["sessions"]
    idx = [i for i, d in enumerate(s) if start <= d <= end]
    navs = []
    if idx and idx[0] > 0:
        navs.append(sim["nav"][s[idx[0] - 1]])
    navs += [sim["nav"][s[i]] for i in idx]
    positive_before_zero = reached_zero = False
    for nav in navs:
        if nav is None:
            continue
        if nav > 0:
            if reached_zero:
                return True
            positive_before_zero = True
        elif nav == 0 and positive_before_zero:
            reached_zero = True
    return False


def metrics_for_period(sim: dict, start: str, end: str) -> dict:
    """Ba chỉ số của kỳ theo quy ước: đủ 20 lợi suất hợp lệ, phương sai dương, không ghép qua khoảng trống."""
    rets = daily_returns(sim, start, end)
    valid = [r for _, r, _ in rets if r is not None]
    reasons = {reason for _, r, reason in rets if r is None}
    res: dict = {"returns_total": len(rets), "valid": len(valid), "invalid_reasons": sorted(reasons)}

    if len(valid) < MIN_OBS:
        res["volatility"] = {"value": None, "status": "insufficient_data", "reason": "insufficient_observations", "observations": len(valid)}
        res["sharpe"] = {"value": None, "status": "insufficient_data", "reason": "insufficient_observations", "observations": len(valid)}
    else:
        vs = vol_sharpe(valid)
        res["volatility"] = {"value": r2(vs["vol_pct"]), "raw": vs["vol_pct"], "status": "ok", "reason": None, "observations": vs["n"]}
        if vs["sharpe"] is None:
            res["sharpe"] = {"value": None, "status": "undefined", "reason": "zero_variance", "observations": vs["n"]}
        else:
            res["sharpe"] = {"value": r2(vs["sharpe"]), "raw": vs["sharpe"], "status": "ok", "reason": None, "observations": vs["n"]}

    if "missing_prices" in reasons:
        res["max_drawdown"] = {"value": None, "status": "missing_prices", "reason": "missing_prices", "observations": None}
    elif spans_recapitalization(sim, start, end):
        res["max_drawdown"] = {"value": None, "status": "no_data", "reason": "no_nav_baseline", "observations": None}
    elif not valid:
        res["max_drawdown"] = {"value": None, "status": "no_data", "reason": "no_nav_baseline", "observations": 0}
    else:
        mdd, pts = max_drawdown(valid)
        res["max_drawdown"] = {"value": r2(mdd), "raw": mdd, "status": "ok", "reason": None, "observations": pts}
    return res


def pair_cell(fx: dict, a: str, b: str) -> dict:
    """Một ô tương quan: ngưỡng 20 cặp trước, rồi phương sai (quy ước mục 4)."""
    s = fx["sessions"]
    closes = closes_of(fx)

    def rets(sym: str) -> dict[str, D]:
        out = {}
        for i in range(1, len(s)):
            c0, c1 = closes.get((sym, s[i - 1])), closes.get((sym, s[i]))
            if c0 is not None and c1 is not None:
                out[s[i]] = c1 / c0 - 1
        return out

    ra, rb = rets(a), rets(b)
    common = [d for d in s if d in ra and d in rb]
    x = [ra[d] for d in common]
    y = [rb[d] for d in common]
    missing = sorted({(sym, d) for sym in {a, b} for d in s if closes.get((sym, d)) is None}, key=lambda t: (t[1], t[0]))
    n = len(common)
    if n < MIN_OBS:
        return {"value": None, "status": "insufficient_data", "reason": "insufficient_observations", "observations": n, "missing": missing}
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((p - mx) * (q - my) for p, q in zip(x, y))
    sxx = sum((p - mx) ** 2 for p in x)
    syy = sum((q - my) ** 2 for q in y)
    if sxx == 0 or syy == 0:
        return {"value": None, "status": "undefined", "reason": "zero_variance", "observations": n, "missing": missing}
    rho = sxy / (sxx * syy).sqrt()
    return {"value": r2(rho), "raw": rho, "status": "ok", "reason": None, "observations": n, "missing": missing}


def pair_matrix(fx: dict, symbols: list[str]) -> list[list[dict]]:
    return [[pair_cell(fx, a, b) for b in symbols] for a in symbols]


def one_plus_one_events(fx: dict, a: str, b: str) -> list[dict]:
    """Giả định dựng các ví dụ hai mã: nạp 200 USD, mua 1 mã a và 1 mã b giá 100 ở phiên đầu.

    Giả định này khớp tỷ trọng 50,00% và tiền mặt 0,00% trong ví dụ. Fixture pearson không có sổ giao dịch.
    """
    d0 = fx["sessions"][0]
    return [
        {"sequence": 1, "date": d0, "type": "deposit", "amount": "200.00"},
        {"sequence": 2, "date": d0, "type": "buy", "symbol": a, "quantity": "1", "price": "100.00", "fee": "0.00"},
        {"sequence": 3, "date": d0, "type": "buy", "symbol": b, "quantity": "1", "price": "100.00", "fee": "0.00"},
    ]


def portfolio_events(fx: dict, a: str, b: str) -> list[dict]:
    """Sổ của fixture nếu có; fixture pearson_nonunit_correlation_20 không có sổ nên dùng giả định 1 + 1."""
    return fx["events"] if fx.get("events") else one_plus_one_events(fx, a, b)


def twr(rs: list[D]) -> D:
    """TWR của đoạn liên tục = product(1 + r) − 1, đổi sang phần trăm (T03 mục 3)."""
    out = D(1)
    for r in rs:
        out *= 1 + r
    return (out - 1) * 100


def cash_only_scenario() -> dict:
    """Kịch bản 'Chỉ có tiền mặt' (T03 B4): nạp 250 USD ngày 13/10, kỳ 13–14/10, không vị thế, không giá."""
    return {
        "sessions": ["2026-10-13", "2026-10-14"],
        "events": [{"sequence": 1, "date": "2026-10-13", "type": "deposit", "amount": "250.00"}],
        "prices": [],
    }


def mdd25_scenario() -> dict:
    """Kịch bản MDD 25,00%: chỉ số TWR 100 → 120 → 90 của fixture max_drawdown.json.

    Fixture chỉ có chỉ số, không có sổ. Sổ giả định: nạp 1.000 và mua 10 DEMO giá 100 ngày 13/10;
    DEMO đóng cửa 120 ngày 14/10 và 90 ngày 15/10. NAV 1.000 → 1.200 → 900 cho lợi suất +20% và −25%.
    """
    return {
        "sessions": ["2026-10-13", "2026-10-14", "2026-10-15"],
        "events": [
            {"sequence": 1, "date": "2026-10-13", "type": "deposit", "amount": "1000.00"},
            {"sequence": 2, "date": "2026-10-13", "type": "buy", "symbol": "DEMO", "quantity": "10", "price": "100.00", "fee": "0.00"},
        ],
        "prices": [
            {"symbol": "DEMO", "date": "2026-10-13", "close": "100.00", "source": "assumption"},
            {"symbol": "DEMO", "date": "2026-10-14", "close": "120.00", "source": "assumption"},
            {"symbol": "DEMO", "date": "2026-10-15", "close": "90.00", "source": "assumption"},
        ],
    }


def flat_price_scenario() -> dict:
    """Kịch bản giá đứng yên kèm nạp/rút (fixture twr_flat_price.json).

    Sổ và lịch lấy từ fixture. Thêm giá DEMO ngày 13/10 = 100 vì fixture không có giá ngày đó, khi chưa
    nắm DEMO; giá này không vào NAV và chỉ để ô DEMO–DEMO không thiếu giá không cần thiết.
    """
    fx = load_fixture("twr_flat_price")
    prices = list(fx["prices"]) + [{"symbol": "DEMO", "date": "2026-10-13", "close": "100.00", "source": "assumption"}]
    return {"sessions": fx["sessions"], "events": fx["events"], "prices": prices, "expected": fx["expected"]}


def el(key, value, status="ok", reason=None):
    """Một phần tử của by_symbol hoặc by_sector (T14 F-01, T15 weight_metric @ 0c6c39a)."""
    return {"key": key, "value": value, "status": status, "reason": reason,
            "observations": 1 if status == "ok" else None}


def twenty_one_scenario() -> dict:
    """Kịch bản minh họa 'Hơn 20 mã nắm giữ' (mau/rui-ro.json, không có fixture): 21 mã, mỗi mã 1 cổ phiếu
    giá 100 tại 12/11, nạp 2.100 cùng ngày. NAV 2.100, không tiền mặt. Chỉ dùng để tính tỷ trọng và mã lớn nhất."""
    syms = [f"M{i:02d}" for i in range(1, 22)]
    events = [{"sequence": 1, "date": "2026-11-12", "type": "deposit", "amount": "2100.00"}]
    events += [
        {"sequence": i + 2, "date": "2026-11-12", "type": "buy", "symbol": s, "quantity": "1", "price": "100.00", "fee": "0.00"}
        for i, s in enumerate(syms)
    ]
    prices = [{"symbol": s, "date": "2026-11-12", "close": "100.00", "source": "assumption"} for s in syms]
    return {"sessions": ["2026-11-12"], "events": events, "prices": prices}


def allocation_scenario() -> dict:
    """Kịch bản 'Nhiều mã thuộc nhiều ngành' (fixture allocation_three_asset_types_missing_sector, T03).

    Fixture chỉ có sự kiện ngày 13/10 và giá ngày 16/10. Thêm sổ phiên 13–16/10 và giá 13–15/10 bằng giá mua
    (giả định, ghi trong ghi_chu của ví dụ) để có đủ phiên XNYS. NAV 1.000 ba phiên đầu, 1.060 ngày 16/10.
    """
    fx = load_fixture("allocation_three_asset_types_missing_sector")
    sessions = ["2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16"]
    buy_px = {"AAPL": "100.00", "SPY": "50.00", "GLD": "200.00"}
    assumed = [{"symbol": s, "date": d, "close": p, "source": "assumption"}
               for d in sessions[:3] for s, p in buy_px.items()]
    return {"sessions": sessions, "events": fx["events"], "prices": list(fx["prices"]) + assumed,
            "assets": fx["assets"], "expected": fx["expected"]}


def concentration_at(sim: dict, as_of: str) -> dict:
    """Tỷ trọng ảnh chụp tại as_of (T14 F-01, F-03).

    NAV 0 hoặc không có vị thế: mảng rỗng. Thiếu giá một mã còn nắm: mọi value null, missing_prices.
    Mã lớn nhất theo giá trị USD, hòa thì mã tăng dần. Khóa ngành trống là "unclassified".
    """
    nav, cash = sim["nav"][as_of], sim["cash"][as_of]
    held, mv, secs = sim["held"][as_of], sim["mv"][as_of], sim["sectors"]

    def sector(sym):
        return secs.get(sym) or "unclassified"

    if nav is None:
        by_sym = [el(s, None, "missing_prices", "missing_prices") for s in sorted(held)]
        by_sec = [el(k, None, "missing_prices", "missing_prices") for k in sorted({sector(s) for s in held})]
        return {"largest_position": None, "largest_position_symbol": None,
                "largest_status": ("missing_prices", "missing_prices"),
                "cash_weight": None, "cash_status": ("missing_prices", "missing_prices"),
                "by_symbol": by_sym, "by_sector": by_sec}
    if nav <= 0:
        return {"largest_position": None, "largest_position_symbol": None,
                "largest_status": ("no_data", "no_positions"),
                "cash_weight": None, "cash_status": ("no_data", "no_positions"),
                "by_symbol": [], "by_sector": []}
    cw = r2(cash / nav * 100)
    if not mv:
        return {"largest_position": None, "largest_position_symbol": None,
                "largest_status": ("no_data", "no_positions"),
                "cash_weight": cw, "cash_status": ("ok", None), "by_symbol": [], "by_sector": []}
    usd_sym = sorted(mv.items(), key=lambda kv: (-kv[1], kv[0]))
    by_sym = [el(s, r2(v / nav * 100)) for s, v in usd_sym]
    usd_sec: dict[str, D] = {}
    for s, v in mv.items():
        usd_sec[sector(s)] = usd_sec.get(sector(s), D(0)) + v
    by_sec = [el(k, r2(v / nav * 100)) for k, v in sorted(usd_sec.items(), key=lambda kv: (-kv[1], kv[0]))]
    top_sym, top_usd = usd_sym[0]
    return {"largest_position": r2(top_usd / nav * 100), "largest_position_symbol": top_sym,
            "largest_status": ("ok", None), "cash_weight": cw, "cash_status": ("ok", None),
            "by_symbol": by_sym, "by_sector": by_sec}



# ---------------------------------------------------------------------------
# Các kiểm tra. Mỗi mục: (nhãn, số tính lại, số kỳ vọng dạng chuỗi). Lệch khi làm tròn không khớp.
# ---------------------------------------------------------------------------

def fmt(x) -> str:
    if x is None:
        return "—"
    if isinstance(x, D):
        return f"{x:.10f}"
    return f"{x}"


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    failures: list[str] = []
    rows: list[tuple[str, str, str, str, str]] = []

    def check(label: str, computed_raw: D | None, computed_rounded, expected: str) -> None:
        if computed_raw is None:
            dev = "—"
            ok = computed_rounded is None and expected == "null"
        else:
            dev = f"{abs(computed_raw - D(expected)):.6f}"
            ok = str(computed_rounded) == expected
        if not ok:
            failures.append(f"{label}: tính lại {computed_rounded}, kỳ vọng {expected}")
        rows.append((label, fmt(computed_raw), fmt(computed_rounded), expected, dev))

    print("== 1. Bốn số chính (đề bài T14, mục 4)")
    fx = load_fixture("risk_sharpe_nonzero_mean_20")
    sim = simulate(fx)
    m = metrics_for_period(sim, fx["period"]["start"], fx["period"]["end"])
    check("Volatility, risk_sharpe_nonzero_mean_20 (%)", m["volatility"]["raw"], m["volatility"]["value"], "12.22")
    check("Sharpe, risk_sharpe_nonzero_mean_20", m["sharpe"]["raw"], m["sharpe"]["value"], "5.16")
    check("MDD, risk_sharpe_nonzero_mean_20 (%) [mẫu của ví dụ 'đủ mẫu']", *_mdd_pair(m), "0.50")

    fxp = load_fixture("pearson_nonunit_correlation_20")
    cell = pair_cell(fxp, "AAA", "BBB")
    check("Pearson AAA–BBB, pearson_nonunit_correlation_20", cell["raw"], cell["value"], "0.80")

    fxm = load_fixture("max_drawdown")
    idx = [D(p["index"]) for p in fxm["twr_index"]]
    mdd_raw, _ = max_drawdown_from_index(idx)
    check("MDD, max_drawdown 100 → 120 → 90 (%)", mdd_raw, r2(mdd_raw), "25.00")

    print("== 2. Ví dụ theo trạng thái")
    # Đủ mẫu, chỉ số ok: đã có ở mục 1.
    # Thiếu một giá, phương sai dương: Volatility 16,29, Sharpe 0,00, data_status missing_prices.
    fxg = load_fixture("risk_metrics_missing_gap_20_positive_variance")
    mg = metrics_for_period(simulate(fxg), fxg["period"]["start"], fxg["period"]["end"])
    check("Thiếu giá, phương sai dương: Volatility (%)", mg["volatility"]["raw"], mg["volatility"]["value"], "16.29")
    check("Thiếu giá, phương sai dương: Sharpe", mg["sharpe"]["raw"], mg["sharpe"]["value"], "0.00")
    rows.append(("Thiếu giá: lợi suất hợp lệ", str(mg["valid"]), "—", "20", "—"))
    if mg["valid"] != 20:
        failures.append("Thiếu giá phương sai dương: số lợi suất hợp lệ không bằng 20")

    # Thiếu giá, phương sai bằng 0: Volatility 0,00 ok, Sharpe undefined/zero_variance.
    fxz = load_fixture("risk_metrics_missing_gap_20")
    mz = metrics_for_period(simulate(fxz), fxz["period"]["start"], fxz["period"]["end"])
    check("Phương sai 0 (thiếu giá): Volatility (%)", mz["volatility"]["raw"], mz["volatility"]["value"], "0.00")
    rows.append(("Phương sai 0: Sharpe", "—", fmt(mz["sharpe"]["value"]), "null (undefined/zero_variance)", "—"))
    if not (mz["sharpe"]["status"] == "undefined" and mz["sharpe"]["reason"] == "zero_variance"):
        failures.append("Phương sai 0: Sharpe không phải undefined/zero_variance")

    # Cặp thiếu giá 19 quan sát: insufficient_observations.
    fx19 = load_fixture("pearson_missing_gap_19")
    c19 = pair_cell(fx19, "AAA", "BBB")
    rows.append(("Cặp 19 quan sát (AAA–BBB)", str(c19["observations"]), fmt(c19["value"]), "19 / null", "—"))
    if not (c19["status"] == "insufficient_data" and c19["reason"] == "insufficient_observations" and c19["observations"] == 19):
        failures.append("Cặp 19 quan sát: không ra insufficient_data/insufficient_observations/19")

    # Cặp đứng yên đủ 20 quan sát: zero_variance.
    fxs = load_fixture("pearson_missing_gap_20_stationary")
    cs = pair_cell(fxs, "AAA", "BBB")
    rows.append(("Cặp đứng yên 20 quan sát", f"{cs['status']}/{cs['reason']}", fmt(cs["value"]), "undefined/zero_variance", "—"))
    rows.append(("Cặp đứng yên 20 quan sát: quan sát AAA–AAA / BBB–BBB", f"{pair_cell(fxs, 'AAA', 'AAA')['observations']} / {pair_cell(fxs, 'BBB', 'BBB')['observations']}", "—", "20 / 22", "—"))
    fxs_s = simulate(fxs, portfolio_events(fxs, "AAA", "BBB"))
    ms = metrics_for_period(fxs_s, "2026-10-14", fxs["sessions"][-1])
    rows.append(("Cặp đứng yên (1+1): Volatility (%)", fmt(ms["volatility"].get("raw")), fmt(ms["volatility"]["value"]), "0.00", "—"))
    if ms["volatility"]["value"] != D("0.00") or ms["sharpe"]["reason"] != "zero_variance":
        failures.append("Cặp đứng yên (1+1): Volatility không 0,00 hoặc Sharpe không zero_variance")
    if not (cs["status"] == "undefined" and cs["reason"] == "zero_variance" and cs["observations"] == 20):
        failures.append("Cặp đứng yên: không ra undefined/zero_variance/20")

    # Cặp đủ 20 quan sát, phương sai dương: hệ số 1,00.
    fxq = load_fixture("pearson_missing_gap_20_positive_variance")
    cq = pair_cell(fxq, "AAA", "BBB")
    check("Cặp 20 quan sát, y = 2x: hệ số", cq["raw"], cq["value"], "1.00")

    # Kỳ bắc qua cấp vốn lại và NAV về 0.
    fxr = load_fixture("period_boundary_recapitalization")
    simr = simulate(fxr)
    for name, start, end in (("NAV về 0 (kỳ 10-13..10-15)", "2026-10-13", "2026-10-15"),
                             ("Kỳ bắc qua cấp vốn lại (10-13..10-19)", "2026-10-13", "2026-10-19")):
        mr = metrics_for_period(simr, start, end)
        rows.append((f"{name}: lợi suất hợp lệ", str(mr["valid"]), "—", "", "—"))
        rows.append((f"{name}: MDD", fmt(mr["max_drawdown"]["value"]), "—", f"{mr['max_drawdown']['status']}/{mr['max_drawdown']['reason']}", "—"))
    mr_zero = metrics_for_period(simr, "2026-10-13", "2026-10-15")
    check("NAV về 0: MDD (%)", mr_zero["max_drawdown"]["raw"], mr_zero["max_drawdown"]["value"], "0.00")
    if mr_zero["volatility"]["observations"] != 2:
        failures.append("NAV về 0: số lợi suất hợp lệ không bằng 2")
    mr_span = metrics_for_period(simr, "2026-10-13", "2026-10-19")
    if not (mr_span["max_drawdown"]["status"] == "no_data" and mr_span["max_drawdown"]["reason"] == "no_nav_baseline"):
        failures.append("Kỳ bắc qua: MDD không phải no_data/no_nav_baseline")
    # L3: kỳ bắt đầu sau điểm cấp vốn lại (16/10–19/10) không bắc qua điểm đó: MDD 0,00 với 2 điểm.
    mr_after = metrics_for_period(simr, "2026-10-16", "2026-10-19")
    check("Kỳ sau cấp vốn lại 16–19/10: MDD (%)", mr_after["max_drawdown"]["raw"], mr_after["max_drawdown"]["value"], "0.00")
    if not (mr_after["max_drawdown"]["status"] == "ok" and mr_after["max_drawdown"]["observations"] == 2):
        failures.append("Kỳ sau cấp vốn lại 16–19/10: không phải ok với 2 điểm chỉ số")

    print("== 3. Ví dụ hai mã trong mau/rui-ro.json (sổ của fixture; nếu không có thì 1 AAA + 1 BBB, nạp 200)")
    checks_pair = [
        ("Hệ số 0,80: Volatility (%)", "pearson_nonunit_correlation_20", "21.85"),
        ("Hệ số 0,80: Sharpe", "pearson_nonunit_correlation_20", "-0.01"),
        ("Hệ số 0,80: MDD (%)", "pearson_nonunit_correlation_20", "3.13"),
    ]
    for label, name, expected in checks_pair:
        f2 = load_fixture(name)
        s2 = simulate(f2, portfolio_events(f2, "AAA", "BBB"))
        m2 = metrics_for_period(s2, "2026-10-14", f2["sessions"][-1])
        key = "volatility" if "Volatility" in label else ("sharpe" if "Sharpe" in label else "max_drawdown")
        check(label, m2[key].get("raw"), m2[key]["value"], expected)
    fx19b = load_fixture("pearson_missing_gap_19")
    s19 = simulate(fx19b, portfolio_events(fx19b, "AAA", "BBB"))
    m19 = metrics_for_period(s19, "2026-10-14", fx19b["sessions"][-1])
    rows.append(("Cặp 19 (1+1): Volatility", str(m19["valid"]) + " quan sát", "—", "insufficient_data/insufficient_observations/19", "—"))
    if not (m19["volatility"]["status"] == "insufficient_data" and m19["volatility"]["observations"] == 19):
        failures.append("Cặp 19 (1+1): Volatility không phải insufficient_data/19")
    cc = concentration_at(s19, fx19b["sessions"][-1])
    rows.append(("Cặp 19 (1+1): largest / cash", fmt(cc["largest_position"]), fmt(cc["cash_weight"]), "50.00 / 0.00", "—"))

    print("== 4. Ma trận hai mã, so với ô trong mau/rui-ro.json")
    m_dev = pair_matrix(load_fixture("pearson_missing_gap_19"), ["AAA", "BBB"])
    rows.append(("Ma trận cặp 19: ô AAA–AAA", str(m_dev[0][0]["observations"]), fmt(m_dev[0][0]["value"]), "insufficient_data/19", "—"))
    rows.append(("Ma trận cặp 19: ô BBB–BBB", str(m_dev[1][1]["observations"]), fmt(m_dev[1][1]["value"]), "undefined/zero_variance/21", "—"))
    if m_dev[1][1]["observations"] != 21 or m_dev[1][1]["reason"] != "zero_variance":
        failures.append("Ma trận cặp 19: ô BBB–BBB không phải zero_variance với 21 quan sát")

    print("== 5. Ba kịch bản dựng trong script (tiền mặt, MDD 25%, giá đứng yên kèm nạp/rút)")
    sc = simulate(cash_only_scenario())
    mc = metrics_for_period(sc, "2026-10-13", "2026-10-14")
    rows.append(("Tiền mặt: lợi suất hợp lệ", str(mc["valid"]), "—", "1", "—"))
    if not (mc["valid"] == 1 and mc["volatility"]["status"] == "insufficient_data" and mc["volatility"]["observations"] == 1
            and mc["sharpe"]["status"] == "insufficient_data" and mc["sharpe"]["observations"] == 1):
        failures.append("Tiền mặt: Volatility/Sharpe không phải insufficient_data với 1 quan sát")
    check("Tiền mặt: MDD (%)", mc["max_drawdown"]["raw"], mc["max_drawdown"]["value"], "0.00")
    if not (mc["max_drawdown"]["status"] == "ok" and mc["max_drawdown"]["observations"] == 2):
        failures.append("Tiền mặt: MDD không phải ok với 2 điểm chỉ số")
    cash_now = concentration_at(sc, "2026-10-14")
    check("Tiền mặt: tỷ trọng tiền mặt (%)", cash_now["cash_weight"], cash_now["cash_weight"], "100.00")

    s25 = simulate(mdd25_scenario())
    rets25 = [r for _, r, _ in daily_returns(s25, "2026-10-13", "2026-10-15") if r is not None]
    idx25 = [D(100)]
    for r in rets25:
        idx25.append(idx25[-1] * (1 + r))
    exp25 = [D(p["index"]) for p in load_fixture("max_drawdown")["twr_index"]]
    rows.append(("MDD 25%: chỉ số TWR của kịch bản", " / ".join(f"{x:.2f}" for x in idx25), "—", "100 / 120 / 90", "—"))
    if idx25 != exp25:
        failures.append("Kịch bản MDD 25%: chỉ số TWR không khớp max_drawdown.json")
    m25 = metrics_for_period(s25, "2026-10-13", "2026-10-15")
    check("MDD 25% (%), kịch bản max_drawdown.json", m25["max_drawdown"]["raw"], m25["max_drawdown"]["value"], "25.00")
    if m25["max_drawdown"]["observations"] != 3:
        failures.append("Kịch bản MDD 25%: số điểm chỉ số không bằng 3")

    sf = simulate(flat_price_scenario())
    fxf = load_fixture("twr_flat_price")
    if not all(sf["nav"][x["date"]] == D(x["nav"]) for x in fxf["expected"]["series"]):
        failures.append("Giá đứng yên: NAV theo phiên không khớp twr_flat_price.json")
    rets_f = [r for _, r, _ in daily_returns(sf, "2026-10-13", "2026-10-19") if r is not None]
    twr_raw = twr(rets_f)
    check("Giá đứng yên: TWR (%)", twr_raw, r2(twr_raw), "0.00")
    if not (len(rets_f) == fxf["expected"]["twr"]["observations"] and r2(twr_raw) == D(fxf["expected"]["twr"]["value"])):
        failures.append("Giá đứng yên: số quan sát hoặc TWR không khớp twr_flat_price.json")
    mf = metrics_for_period(sf, "2026-10-13", "2026-10-19")
    check("Giá đứng yên: MDD (%)", mf["max_drawdown"]["raw"], mf["max_drawdown"]["value"], "0.00")
    if mf["max_drawdown"]["observations"] != 5:
        failures.append("Giá đứng yên: MDD không có 5 điểm chỉ số")
    nav_end = sf["nav"]["2026-10-19"]
    cnow = concentration_at(sf, "2026-10-19")
    check("Giá đứng yên: vị thế lớn nhất (%) 19/10", max(sf["mv"]["2026-10-19"].values()) / nav_end * 100, cnow["largest_position"], "47.62")
    check("Giá đứng yên: tiền mặt (%) 19/10", sf["cash"]["2026-10-19"] / nav_end * 100, cnow["cash_weight"], "52.38")
    if cnow["largest_position_symbol"] != "DEMO":
        failures.append("Giá đứng yên: mã có vị thế lớn nhất không phải DEMO")

    # Mục 6: tỷ trọng của ví dụ minh họa 21 mã (không kiểm chỉ số rủi ro, vì không có fixture).
    print("== 6. Kịch bản 21 mã của ví dụ 'Hơn 20 mã nắm giữ' (chỉ tỷ trọng và mã lớn nhất)")
    s21 = simulate(twenty_one_scenario())
    c21 = concentration_at(s21, "2026-11-12")
    check("21 mã: vị thế lớn nhất (%)", max(s21["mv"]["2026-11-12"].values()) / s21["nav"]["2026-11-12"] * 100, c21["largest_position"], "4.76")
    check("21 mã: tiền mặt (%)", s21["cash"]["2026-11-12"] / s21["nav"]["2026-11-12"] * 100, c21["cash_weight"], "0.00")
    if c21["largest_position_symbol"] != "M01":
        failures.append("21 mã: mã lớn nhất không phải M01 (hòa giá trị, lấy mã tăng dần)")

    print("== 7. Tỷ trọng của fixture phân bổ (kịch bản 'Nhiều mã thuộc nhiều ngành', 16/10)")
    sa = simulate(allocation_scenario())
    ca = concentration_at(sa, "2026-10-16")
    fexp = load_fixture("allocation_three_asset_types_missing_sector")["expected"]
    check("Phân bổ: NAV (USD)", sa["nav"]["2026-10-16"], r2(sa["nav"]["2026-10-16"]), "1060.00")
    for p in fexp["positions"]:
        got = next(e for e in ca["by_symbol"] if e["key"] == p["symbol"])
        check(f"Phân bổ: {p['symbol']} (%)", got["value"], got["value"], p["weight_percent"])
    for g, rec in fexp["groups_by_sector"].items():
        got = next(e for e in ca["by_sector"] if e["key"] == g)
        check(f"Phân bổ: ngành {g} (%)", got["value"], got["value"], rec["weight_percent"])
    check("Phân bổ: tiền mặt (%)", ca["cash_weight"], ca["cash_weight"], "42.45")
    if ca["largest_position_symbol"] != "AAPL":
        failures.append("Phân bổ: mã lớn nhất không phải AAPL")
    if [e["key"] for e in ca["by_sector"]] != ["Information Technology", "Gold", "unclassified"]:
        failures.append("Phân bổ: thứ tự ngành")

    print()
    print(f"{'Mục':<58} {'Tính lại':>14} {'Làm tròn':>12} {'Kỳ vọng':>22} {'|Sai lệch|':>12}")
    print("-" * 124)
    for label, raw, rounded, expected, dev in rows:
        print(f"{label:<58} {raw:>14} {rounded:>12} {expected:>22} {dev:>12}")
    print()
    if failures:
        print("CÓ LỆCH:")
        for f in failures:
            print(f" - {f}")
        return 1
    print("Mọi số tính lại khớp kỳ vọng.")
    return 0


def _mdd_pair(m: dict):
    raw = m["max_drawdown"].get("raw")
    return raw, m["max_drawdown"]["value"]


def max_drawdown_from_index(idx: list[D]) -> tuple[D, int]:
    peak, worst = idx[0], D(0)
    for v in idx:
        peak = max(peak, v)
        worst = max(worst, (peak - v) / peak)
    return worst * 100, len(idx)


if __name__ == "__main__":
    sys.exit(main())
