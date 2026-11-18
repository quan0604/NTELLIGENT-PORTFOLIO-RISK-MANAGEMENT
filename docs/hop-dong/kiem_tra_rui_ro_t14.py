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
5. Tính lại từ fixture T03 (tinh_lai_rui_ro_t03.py) cho các ví dụ có ghi_chu nêu fixture: so value,
   status, reason, observations của từng chỉ số, từng tỷ trọng, từng ô tương quan và missing_prices.
6. Tự kiểm: xóa as_of khỏi một chỉ số trong bản sao, schema RiskAnalytics phải báo lỗi.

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
# Ví dụ có lệch công thức đã ghi lại trong bàn giao (mục "Lệch cần DO"). Không tự đổi; không tính lại.
LECH_CONG_THUC = {
    "Chỉ có tiền mặt": "lệch công thức, chờ DO: ví dụ ghi 0 quan sát và MDD no_data/no_positions, "
    "quy ước T03 cho lợi suất 0% (NAV 250 → 250) cho 1 quan sát và MDD 0,00 ok",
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
    return n_metric, n_cell


def fixture_name(ghi_chu: str | None) -> str | None:
    m = re.search(r"fixtures/([a-z0-9_]+)\.json", ghi_chu or "")
    return m.group(1) if m else None


def check_empty_book(name: str, r: dict, fx_name: str) -> int:
    """Sổ rỗng tại ngày chốt: no_data/no_transactions, vị thế và tương quan rỗng (quy ước T03, mục 5)."""
    checked = 0
    expect = {
        "volatility": ("insufficient_data", "insufficient_observations", 0),
        "sharpe": ("insufficient_data", "insufficient_observations", 0),
        "max_drawdown": ("no_data", "no_transactions", None),
    }
    for key, (st, rs, obs) in expect.items():
        got = r["metrics"][key]
        checked += 1
        if (got["status"], got["reason"]) != (st, rs) or got["observations"] != obs:
            fail(f"{name}: {key} khác quy ước sổ rỗng ({fx_name}): {got['status']}/{got['reason']}/{got['observations']}")
    for key in CONC_KEYS:
        got = r["concentration"][key]
        checked += 1
        if (got["status"], got["reason"], got["value"]) != ("no_data", "no_transactions", None):
            fail(f"{name}: {key} khác quy ước sổ rỗng ({fx_name}): {got['status']}/{got['reason']}/{got['value']}")
    corr = r["correlation"]
    checked += 1
    if (corr["symbols"], corr["matrix"], corr["status"], corr["reason"]) != ([], [], "no_data", "no_transactions"):
        fail(f"{name}: tương quan khác quy ước sổ rỗng ({fx_name})")
    return checked


def check_against_fixture(name: str, r: dict, fx_name: str) -> int:
    fx = t3.load_fixture(fx_name)
    events = fx.get("events") or []
    end = r["as_of"]
    if r["data_reason"] == "no_transactions":
        if events and min(e["date"] for e in events) <= end:
            fail(f"{name}: ghi no_transactions nhưng sổ fixture {fx_name} có giao dịch đến ngày chốt")
        return check_empty_book(name, r, fx_name)
    sim = t3.simulate(fx) if events else t3.simulate(fx, t3.portfolio_events(fx, "AAA", "BBB"))
    m = t3.metrics_for_period(sim, r["period"]["start"], end)
    checked = 0
    for key in METRIC_KEYS:
        got, exp = r["metrics"][key], m[key]
        checked += 1
        same_obs = got["observations"] == exp["observations"]
        if not (same_value(got["value"], exp["value"]) and got["status"] == exp["status"]
                and got["reason"] == exp["reason"] and same_obs):
            fail(f"{name}: {key} khác tính lại ({fx_name}): ví dụ {got['value']}/{got['status']}/{got['reason']}/{got['observations']}, "
                 f"tính lại {exp['value']}/{exp['status']}/{exp['reason']}/{exp['observations']}")
    c = t3.concentration_at(sim, end)
    for key in CONC_KEYS:
        got = r["concentration"][key]
        checked += 1
        if not same_value(got["value"], c[key]):
            fail(f"{name}: {key} khác tính lại ({fx_name}): ví dụ {got['value']}, tính lại {c[key]}")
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
                fail(f"{name}: ô {a}–{b} khác tính lại ({fx_name}): ví dụ {cell['value']}/{cell['status']}/{cell['reason']}/{cell['observations']}, "
                     f"tính lại {exp['value']}/{exp['status']}/{exp['reason']}/{exp['observations']}")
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


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    doc = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    registry = Registry().with_resource(BASE, Resource.from_contents(doc, DRAFT202012))
    rui = json.loads(RUI.read_text(encoding="utf-8"))

    coverage: set = set()
    skipped: list[str] = []
    n_examples = n_metrics = n_cells = n_fixture_checks = 0
    validator = Draft202012Validator({"$ref": f"{BASE}#/components/schemas/RiskAnalytics"}, registry=registry)
    for ex in rui["examples"]:
        r = ex.get("response")
        if not isinstance(r, dict) or "metrics" not in r:
            continue
        n_examples += 1
        nm, nc = check_structure(ex["name"], r, coverage)
        n_metrics += nm
        n_cells += nc
        for msg in (e.message for e in validator.iter_errors(r)):
            fail(f"{ex['name']}: schema: {msg}")
        fx_name = fixture_name(ex.get("ghi_chu"))
        if ex["name"] in LECH_CONG_THUC:
            skipped.append(f"{ex['name']}: {LECH_CONG_THUC[ex['name']]}")
        elif fx_name and (FIX / f"{fx_name}.json").exists():
            n_fixture_checks += check_against_fixture(ex["name"], r, fx_name)
        elif fx_name:
            skipped.append(f"{ex['name']} (fixture {fx_name} không có trong fixtures-t03)")

    check_schema_enforces(doc, registry, next(ex["response"] for ex in rui["examples"] if ex["name"] == "Đủ mẫu, chỉ số ok"))

    print(f"Ví dụ getRisk 200: {n_examples}; chỉ số: {n_metrics}; ô tương quan: {n_cells}; mục đã tính lại từ fixture: {n_fixture_checks}.")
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
    print("Mẫu rủi ro T14 khớp quy ước, schema và số tính lại từ fixture.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
