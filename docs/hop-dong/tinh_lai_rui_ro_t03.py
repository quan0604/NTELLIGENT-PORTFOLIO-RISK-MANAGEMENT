"""Tính lại chỉ số rủi ro từ fixture T03, độc lập với số trong hợp đồng.

Nguồn quy ước: docs/tv3/quy-uoc-tinh.md mục 2, 3 và 4 tại tv3/t03-quy-uoc-tinh @ 4cd79cc.
Nguồn dữ liệu: docs/hop-dong/fixtures-t03/*.json (bản sao chỉ đọc, xem README ở đó).
Mọi phép tính dùng Decimal, không làm tròn trung gian. Làm tròn ROUND_HALF_UP đúng một lần,
ở bước in kết quả, giống biên API.

Chạy từ thư mục backend/:

    uv run --locked python ../docs/hop-dong/tinh_lai_rui_ro_t03.py

Thoát 0 khi bốn số chính và mọi trạng thái khớp số kỳ vọng; thoát 1 nếu lệch.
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
        by_date.setdefault(e["date"], []).append(e)

    cash = D(0)
    qty: dict[str, D] = {}
    cost: dict[str, D] = {}
    out = {"sessions": sessions, "nav": {}, "flow": {}, "cash": {}, "mv": {}, "missing": []}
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
    elif "no_nav_baseline" in reasons:
        res["max_drawdown"] = {"value": None, "status": "no_data", "reason": "no_nav_baseline", "observations": None}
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


def concentration_at(sim: dict, as_of: str) -> dict:
    nav = sim["nav"][as_of]
    if nav is None:
        return {"largest_position": None, "cash_weight": None, "reason": "missing_prices"}
    if nav <= 0 or not sim["mv"][as_of]:
        if nav <= 0:
            return {"largest_position": None, "cash_weight": None, "reason": "no_positions"}
        return {"largest_position": None, "cash_weight": r2(sim["cash"][as_of] / nav * 100), "reason": "no_positions"}
    largest = max(sim["mv"][as_of].values()) / nav * 100
    return {"largest_position": r2(largest), "cash_weight": r2(sim["cash"][as_of] / nav * 100), "reason": None}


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
