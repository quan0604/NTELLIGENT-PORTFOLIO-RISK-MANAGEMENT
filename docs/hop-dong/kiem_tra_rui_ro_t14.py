"""Kiểm tra mẫu rủi ro T14 (mau/rui-ro.json), bổ sung cho kiem_tra_mau.py.

Chạy từ thư mục backend/ (cùng môi trường với kiem_tra_mau.py):

    uv run --locked python ../docs/hop-dong/kiem_tra_rui_ro_t14.py

Kiểm tra:
1. Mỗi chỉ số (volatility, sharpe, max_drawdown, largest_position, cash_weight) có đủ bảy trường:
   value, unit, as_of, period, observations, status, reason. as_of và period bằng cấp phản hồi.
2. Mỗi ô tương quan có value, unit, status, reason, observations, missing_prices, pair, as_of, period.
   pair đúng hai mã theo vị trí trong symbols. as_of và period bằng cấp phản hồi.
3. data_status và data_reason khớp quy tắc của getRisk.
4. Phủ trạng thái: mỗi trạng thái trong DANH_SACH_PHU có ít nhất một ví dụ.
5. Tính lại từ fixture T03 hoặc từ kịch bản dựng trong tinh_lai_rui_ro_t03.py: so value, status, reason,
   observations của từng chỉ số, từng tỷ trọng, từng ô tương quan và missing_prices.
   Ví dụ duy nhất không tính lại là ví dụ ghi trong MINH_HOA, và script in lý do.
6. Tự kiểm: xóa as_of khỏi một chỉ số trong bản sao, schema RiskAnalytics phải báo lỗi.
7. Tỷ trọng: largest_position_symbol có trong mọi ví dụ có concentration, null đúng khi largest_position là null,
   và khớp mã tính lại. Ví dụ minh họa 21 mã được kiểm tỷ trọng bằng kịch bản twenty_one_scenario().
8. missing_prices: data_status là missing_prices khi và chỉ khi danh sách không rỗng; danh sách sắp theo
   ngày rồi mã, không trùng, chứa mọi cặp của các ô tương quan; khi có fixture, bằng hợp tính lại
   (thiếu giá do định giá, do chỉ số và do ô tương quan trong kỳ).

Thoát 0 khi không có lỗi. Đầu ra in số ví dụ, số chỉ số và số ô đã kiểm.
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tinh_lai_rui_ro_t03 as t3  # noqa: E402

SPEC = HERE / "openapi.yaml"
RUI = HERE / "mau" / "rui-ro.json"
FIX = HERE / "fixtures-t03"
BASE = "urn:openapi"
METRIC_FIELDS = ["value", "unit", "as_of", "period", "observations", "status", "reason"]
CELL_FIELDS = ["value", "unit", "as_of", "period", "observations", "status", "reason", "missing_prices", "pair"]
METRIC_KEYS = ["volatility", "sharpe", "max_drawdown"]
CONC_KEYS = ["largest_position", "cash_weight"]
DANH_SACH_PHU = [
    ("metric", "ok", None),
    ("metric", "insufficient_data", "insufficient_observations"),
    ("metric", "undefined", "zero_variance"),
    ("metric", "missing_prices", "missing_prices"),
    ("metric", "no_data", "no_nav_baseline"),
    ("metric", "no_data", "no_transactions"),
    ("metric", "no_data", "no_positions"),
    ("cell", "ok", None),
    ("cell", "insufficient_data", "insufficient_observations"),
    ("cell", "undefined", "zero_variance"),
    ("data", "ok", None),
    ("data", "missing_prices", "missing_prices"),
    ("data", "no_data", "no_transactions"),
]
# Ví dụ minh họa, không kiểm bằng fixture hay kịch bản. Lý do ghi trong bàn giao, mục 4 (L4).
MINH_HOA = {
    "Hơn 20 mã nắm giữ: lấy 20 mã lớn nhất, symbols_total là 21": "minh họa, không kiểm bằng fixture",
}
# Ví dụ không có fixture T03 riêng: dựng từ kịch bản trong tinh_lai_rui_ro_t03.py (T03 B4 và mục 3).
KICH_BAN = {
    "Chỉ có tiền mặt": t3.cash_only_scenario,
    "MDD 25,00%: TWR 100 → 120 → 90": t3.mdd25_scenario,
    "Giá đứng yên kèm nạp và rút: TWR 0,00%": t3.flat_price_scenario,
}
errors: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def same_value(a, b) -> bool:
    if a is None or b is None:
        return a is b
    return str(a) == str(b)


def check_structure(name: str, r: dict, coverage: set) -> tuple[int, int]:
    n_metric = n_cell = 0
    for group, keys in (("metrics", METRIC_KEYS), ("concentration", CONC_KEYS)):
        for key in keys:
            m = r[group][key]
            n_metric += 1
            for f in METRIC_FIELDS:
                if f not in m:
                    fail(f"{name}: {group}.{key} thiếu trường {f}")
            if m.get("as_of") != r["as_of"] or m.get("period") != r["period"]:
                fail(f"{name}: {group}.{key} có as_of/period khác cấp phản hồi")
            coverage.add(("metric", m["status"], m["reason"]))
    conc = r["concentration"]
    if "largest_position_symbol" not in conc:
        fail(f"{name}: concentration thiếu largest_position_symbol")
    elif (conc["largest_position_symbol"] is None) != (conc["largest_position"]["value"] is None):
        fail(f"{name}: largest_position_symbol phải null đúng khi largest_position.value null")
    corr = r["correlation"]
    syms = corr["symbols"]
    if len(corr["matrix"]) != len(syms):
        fail(f"{name}: ma trận không vuông theo symbols")
    for i, row in enumerate(corr["matrix"]):
        for j, cell in enumerate(row):
            n_cell += 1
            for f in CELL_FIELDS:
                if f not in cell:
                    fail(f"{name}: ô [{i}][{j}] thiếu trường {f}")
            if cell.get("pair") != [syms[i], syms[j]]:
                fail(f"{name}: ô [{i}][{j}] pair {cell.get('pair')} không khớp {[syms[i], syms[j]]}")
            if cell.get("as_of") != r["as_of"] or cell.get("period") != r["period"]:
                fail(f"{name}: ô [{i}][{j}] có as_of/period khác cấp phản hồi")
            coverage.add(("cell", cell["status"], cell["reason"]))
    coverage.add(("data", r["data_status"], r["data_reason"]))
    # data_status và data_reason
    if r["data_status"] == "ok" and r["data_reason"] is not None:
        fail(f"{name}: data_status ok nhưng data_reason khác null")
    if r["data_status"] == "missing_prices" and r["data_reason"] != "missing_prices":
        fail(f"{name}: data_status missing_prices nhưng data_reason {r['data_reason']}")
    if r["data_status"] == "no_data" and r["data_reason"] != "no_transactions":
        fail(f"{name}: data_status no_data nhưng data_reason {r['data_reason']}")
    if r["missing_prices_total"] != len(r["missing_prices"]) and len(r["missing_prices"]) < 200:
        fail(f"{name}: missing_prices_total không bằng số phần tử của missing_prices")
    keys = [(m["date"], m["symbol"]) for m in r["missing_prices"]]
    if keys != sorted(set(keys)):
        fail(f"{name}: missing_prices không sắp theo ngày rồi mã, hoặc có cặp trùng")
    if (r["data_status"] == "missing_prices") != bool(keys):
        fail(f"{name}: data_status {r['data_status']} không khớp missing_prices ({len(keys)} cặp)")
    if len(keys) < 200:
        for row in r["correlation"]["matrix"]:
            for cell in row:
                for m in cell["missing_prices"]:
                    if (m["date"], m["symbol"]) not in keys:
                        fail(f"{name}: cặp {m} của ô {cell['pair']} không có trong missing_prices của phản hồi")
    return n_metric, n_cell


def fixture_name(ghi_chu: str | None) -> str | None:
    m = re.search(r"fixtures/([a-z0-9_]+)\.json", ghi_chu or "")
    return m.group(1) if m else None


def check_empty_book(name: str, r: dict) -> int:
    """Sổ rỗng tại ngày chốt: no_data/no_transactions, vị thế và tương quan rỗng (T03 mục 5).

    Số quan sát của MDD là 0 khi chưa có giao dịch, giống twr.observations của /performance (T11).
    """
    checked = 0
    expect = {
        "volatility": ("insufficient_data", "insufficient_observations", 0),
        "sharpe": ("insufficient_data", "insufficient_observations", 0),
        "max_drawdown": ("no_data", "no_transactions", 0),
    }
    for key, (st, rs, obs) in expect.items():
        got = r["metrics"][key]
        checked += 1
        if (got["status"], got["reason"]) != (st, rs) or got["observations"] != obs:
            fail(f"{name}: {key} khác quy ước sổ rỗng: {got['status']}/{got['reason']}/{got['observations']}")
    for key in CONC_KEYS:
        got = r["concentration"][key]
        checked += 1
        if (got["status"], got["reason"], got["value"]) != ("no_data", "no_transactions", None):
            fail(f"{name}: {key} khác quy ước sổ rỗng: {got['status']}/{got['reason']}/{got['value']}")
    corr = r["correlation"]
    checked += 1
    if (corr["symbols"], corr["matrix"], corr["status"], corr["reason"]) != ([], [], "no_data", "no_transactions"):
        fail(f"{name}: tương quan khác quy ước sổ rỗng")
    checked += 1
    if r["concentration"]["largest_position_symbol"] is not None or r["missing_prices"]:
        fail(f"{name}: sổ rỗng nhưng có largest_position_symbol hoặc missing_prices")
    return checked


def check_against_fixture(name: str, r: dict, fx: dict) -> int:
    """So số trong ví dụ với tính lại từ fx (fixture hoặc kịch bản có sessions, events, prices)."""
    events = fx.get("events") or []
    end = r["as_of"]
    if r["data_reason"] == "no_transactions":
        if events and min(e["date"] for e in events) <= end:
            fail(f"{name}: ghi no_transactions nhưng sổ có giao dịch đến ngày chốt")
        return check_empty_book(name, r)
    sim = t3.simulate(fx) if events else t3.simulate(fx, t3.portfolio_events(fx, "AAA", "BBB"))
    m = t3.metrics_for_period(sim, r["period"]["start"], end)
    checked = 0
    for key in METRIC_KEYS:
        got, exp = r["metrics"][key], m[key]
        checked += 1
        same_obs = got["observations"] == exp["observations"]
        if not (same_value(got["value"], exp["value"]) and got["status"] == exp["status"]
                and got["reason"] == exp["reason"] and same_obs):
            fail(f"{name}: {key} khác tính lại: ví dụ {got['value']}/{got['status']}/{got['reason']}/{got['observations']}, "
                 f"tính lại {exp['value']}/{exp['status']}/{exp['reason']}/{exp['observations']}")
    c = t3.concentration_at(sim, end)
    for key in CONC_KEYS:
        got = r["concentration"][key]
        checked += 1
        if not same_value(got["value"], c[key]):
            fail(f"{name}: {key} khác tính lại: ví dụ {got['value']}, tính lại {c[key]}")
    checked += 1
    if r["concentration"]["largest_position_symbol"] != c["largest_position_symbol"]:
        fail(f"{name}: largest_position_symbol {r['concentration']['largest_position_symbol']} khác tính lại {c['largest_position_symbol']}")
    syms = r["correlation"]["symbols"]
    for i, a in enumerate(syms):
        for j, b in enumerate(syms):
            cell = r["correlation"]["matrix"][i][j]
            exp = t3.pair_cell(fx, a, b)
            exp_missing = [{"symbol": s_, "date": d_} for s_, d_ in exp["missing"]]
            checked += 1
            if not (same_value(cell["value"], exp["value"]) and cell["status"] == exp["status"]
                    and cell["reason"] == exp["reason"] and cell["observations"] == exp["observations"]
                    and cell["missing_prices"] == exp_missing):
                fail(f"{name}: ô {a}–{b} khác tính lại: ví dụ {cell['value']}/{cell['status']}/{cell['reason']}/{cell['observations']}, "
                     f"tính lại {exp['value']}/{exp['status']}/{exp['reason']}/{exp['observations']}")
    # Thiếu giá của phản hồi (T14 mục 9.1, 9.2): hợp của thiếu giá do chỉ số trong kỳ và do ô tương quan.
    start = r["period"]["start"]
    expect = {(d_, s_) for s_, d_ in sim["missing"] if start <= d_ <= end}
    for a in syms:
        for b in syms:
            expect |= {(d_, s_) for s_, d_ in t3.pair_cell(fx, a, b)["missing"] if start <= d_ <= end}
    got_keys = sorted((m["date"], m["symbol"]) for m in r["missing_prices"])
    checked += 1
    if got_keys != sorted(expect):
        fail(f"{name}: missing_prices khác tính lại: ví dụ {got_keys}, tính lại {sorted(expect)}")
    return checked


def check_minh_hoa(name: str, r: dict) -> int:
    """Ví dụ minh họa không kiểm chỉ số, nhưng tỷ trọng và mã lớn nhất tính lại từ kịch bản 21 mã."""
    c = t3.concentration_at(t3.simulate(t3.twenty_one_scenario()), r["as_of"])
    checked = 0
    for key in CONC_KEYS:
        checked += 1
        if not same_value(r["concentration"][key]["value"], c[key]):
            fail(f"{name}: {key} khác kịch bản 21 mã: ví dụ {r['concentration'][key]['value']}, tính lại {c[key]}")
    checked += 1
    if r["concentration"]["largest_position_symbol"] != c["largest_position_symbol"]:
        fail(f"{name}: largest_position_symbol {r['concentration']['largest_position_symbol']} khác kịch bản {c['largest_position_symbol']}")
    return checked


def check_schema_enforces(doc: dict, registry: Registry, sample: dict) -> None:
    validator = Draft202012Validator({"$ref": f"{BASE}#/components/schemas/RiskAnalytics"}, registry=registry)
    base_errors = list(validator.iter_errors(sample))
    if base_errors:
        fail(f"ví dụ gốc không khớp schema: {base_errors[0].message}")
    broken = copy.deepcopy(sample)
    del broken["metrics"]["volatility"]["as_of"]
    if not list(validator.iter_errors(broken)):
        fail("schema không bắt buộc as_of trên chỉ số volatility (kiểm tự thử thất bại)")
    no_symbol = copy.deepcopy(sample)
    del no_symbol["concentration"]["largest_position_symbol"]
    if not list(validator.iter_errors(no_symbol)):
        fail("schema không bắt buộc largest_position_symbol (kiểm tự thử thất bại)")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    doc = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    registry = Registry().with_resource(BASE, Resource.from_contents(doc, DRAFT202012))
    rui = json.loads(RUI.read_text(encoding="utf-8"))

    coverage: set = set()
    skipped: list[str] = []
    n_examples = n_metrics = n_cells = n_fixture_checks = n_conc = 0
    validator = Draft202012Validator({"$ref": f"{BASE}#/components/schemas/RiskAnalytics"}, registry=registry)
    for ex in rui["examples"]:
        r = ex.get("response")
        if not isinstance(r, dict) or "metrics" not in r:
            continue
        name = ex["name"]
        n_examples += 1
        n_conc += 1
        nm, nc = check_structure(name, r, coverage)
        n_metrics += nm
        n_cells += nc
        for msg in (e.message for e in validator.iter_errors(r)):
            fail(f"{name}: schema: {msg}")
        if name in MINH_HOA:
            skipped.append(f"{name}: {MINH_HOA[name]}")
            n_fixture_checks += check_minh_hoa(name, r)
        elif name in KICH_BAN:
            n_fixture_checks += check_against_fixture(name, r, KICH_BAN[name]())
        else:
            fx_name = fixture_name(ex.get("ghi_chu"))
            if fx_name and (FIX / f"{fx_name}.json").exists():
                n_fixture_checks += check_against_fixture(name, r, t3.load_fixture(fx_name))
            elif fx_name:
                fail(f"{name}: ghi_chu nêu fixture {fx_name} không có trong fixtures-t03")
            else:
                fail(f"{name}: không có fixture, kịch bản hay lý do bỏ qua trong script")

    check_schema_enforces(doc, registry, next(ex["response"] for ex in rui["examples"] if ex["name"] == "Đủ mẫu, chỉ số ok"))

    print(f"Ví dụ getRisk 200: {n_examples}; chỉ số: {n_metrics}; ô tương quan: {n_cells}; có tỷ trọng: {n_conc}; mục đã tính lại: {n_fixture_checks}.")
    for s_ in skipped:
        print(f"Bỏ qua tính lại: {s_}")
    print("Phủ trạng thái:")
    for kind, status, reason in DANH_SACH_PHU:
        ok = (kind, status, reason) in coverage
        print(f"  [{'x' if ok else ' '}] {kind:<6} {status:<18} {reason or '—'}")
        if not ok:
            fail(f"thiếu ví dụ cho trạng thái {kind} {status} {reason}")
    if errors:
        print(f"\nCó {len(errors)} lỗi:")
        for msg in errors:
            print(f" - {msg}")
        return 1
    print("Mẫu rủi ro T14 khớp quy ước, schema và số tính lại từ fixture hoặc kịch bản.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
