"""Kiểm tra mẫu rủi ro T14 (mau/rui-ro.json), bổ sung cho kiem_tra_mau.py.

Chạy từ thư mục backend/ (cùng môi trường với kiem_tra_mau.py):

    uv run --locked python ../docs/hop-dong/kiem_tra_rui_ro_t14.py [đường dẫn mau/rui-ro.json khác]

Đường dẫn khác chỉ dùng để kiểm âm (bản sao đã bị cắt); mặc định là mau/rui-ro.json.

Kiểm tra:
1. Mỗi chỉ số (volatility, sharpe, max_drawdown, largest_position, cash_weight) có đủ bảy trường:
   value, unit, as_of, period, observations, status, reason. as_of và period bằng cấp phản hồi.
2. Mỗi ô tương quan có value, unit, status, reason, observations, missing_prices, pair, as_of, period.
   pair đúng hai mã theo vị trí trong symbols. as_of và period bằng cấp phản hồi.
3. data_status và data_reason khớp quy tắc của getRisk. data_status là missing_prices khi và chỉ khi
   missing_prices không rỗng; danh sách sắp theo ngày rồi mã, không trùng, chứa mọi cặp của các ô.
4. Phủ trạng thái: mỗi trạng thái trong DANH_SACH_PHU có ít nhất một ví dụ.
5. Tính lại từ fixture T03 hoặc từ kịch bản dựng trong tinh_lai_rui_ro_t03.py: so value, status, reason,
   observations của từng chỉ số, từng tỷ trọng, từng ô tương quan và missing_prices. Ví dụ minh họa
   (MINH_HOA) chỉ kiểm tỷ trọng, bằng kịch bản 21 mã.
6. Tự kiểm: xóa as_of khỏi một chỉ số, hoặc largest_position_symbol, by_symbol, by_sector khỏi bản sao,
   schema RiskAnalytics phải báo lỗi.
7. Tỷ trọng (T14 F-01, F-03): by_symbol và by_sector có trong schema và trong mọi ví dụ có concentration;
   mỗi phần tử có khóa, value và bảy trường; sắp theo value giảm dần, hòa theo khóa tăng dần, value null
   xếp sau; khóa ngành không rỗng; tổng tỷ trọng mã cộng tiền mặt bằng 100 trong sai số làm tròn;
   mảng rỗng khi NAV bằng 0, không có vị thế hoặc sổ rỗng; giá trị khớp tính lại.
8. Bốn trường hợp as_of (T14 F-02, mục J): mỗi trường hợp có đúng một ví dụ đánh dấu bằng khóa
   "tinh_huong": bo_trong, phien_xnyz, thu_bay, thieu_gia_ma_nam. Thiếu một ví dụ là lỗi.
9. Mô tả getRisk có bốn trường hợp as_of và không có câu "lùi về phiên có giá" (quy tắc as_of dùng chung `AsOf` của T11).
10. Embed trong openapi.yaml khớp ví dụ "Đủ mẫu, chỉ số ok" về tỷ trọng.

Thoát 0 khi không có lỗi. Đầu ra in số ví dụ, số chỉ số và số ô đã kiểm.
"""

from __future__ import annotations

import copy
import json
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tinh_lai_rui_ro_t03 as t3  # noqa: E402

SPEC = HERE / "openapi.yaml"
RUI = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "mau" / "rui-ro.json"
FIX = HERE / "fixtures-t03"
BASE = "urn:openapi"
METRIC_FIELDS = ["value", "unit", "as_of", "period", "observations", "status", "reason"]
CELL_FIELDS = ["value", "unit", "as_of", "period", "observations", "status", "reason", "missing_prices", "pair"]
METRIC_KEYS = ["volatility", "sharpe", "max_drawdown"]
CONC_KEYS = ["largest_position", "cash_weight"]
WEIGHT_LISTS = (("by_symbol", "symbol"), ("by_sector", "sector"))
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
TRUONG_HOP_AS_OF = ["bo_trong", "phien_xnyz", "thu_bay", "thieu_gia_ma_nam"]
# Ví dụ minh họa, không kiểm chỉ số bằng fixture. Lý do ghi trong bàn giao, mục 4 (L4).
MINH_HOA = {
    "Hơn 20 mã nắm giữ: lấy 20 mã lớn nhất, symbols_total là 21": "minh họa, không kiểm bằng fixture",
}
# Ví dụ không có fixture T03 riêng: dựng từ kịch bản trong tinh_lai_rui_ro_t03.py.
KICH_BAN = {
    "Chỉ có tiền mặt": t3.cash_only_scenario,
    "MDD 25,00%: TWR 100 → 120 → 90": t3.mdd25_scenario,
    "Giá đứng yên kèm nạp và rút: TWR 0,00%": t3.flat_price_scenario,
    "as_of bỏ trống: lấy phiên mới nhất có giá": t3.flat_price_scenario,
    "as_of 17/10 (thứ Bảy) lùi về phiên 16/10": t3.flat_price_scenario,
    "Nhiều mã thuộc nhiều ngành": t3.allocation_scenario,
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


def check_weights(name: str, r: dict) -> int:
    """Cấu trúc và thứ tự của by_symbol, by_sector (T14 F-01, F-03). Trả số mục đã kiểm."""
    conc = r["concentration"]
    checked = 0
    cash = conc["cash_weight"]["value"]
    empty_case = conc["largest_position"]["reason"] in ("no_positions", "no_transactions")
    for field, id_key in WEIGHT_LISTS:
        if field not in conc:
            fail(f"{name}: concentration thiếu {field}")
            continue
        items = conc[field]
        checked += 1
        for it in items:
            for f in [id_key] + METRIC_FIELDS:
                if f not in it:
                    fail(f"{name}: {field} có phần tử thiếu trường {f}")
            if not it.get(id_key) or it.get(id_key) == "":
                fail(f"{name}: {field} có khóa rỗng")
            if it.get("as_of") != r["as_of"] or it.get("period") != r["period"]:
                fail(f"{name}: {field} có as_of/period khác cấp phản hồi")
            if it.get("value") is None and it.get("status") != "missing_prices":
                fail(f"{name}: {field} có value null nhưng status {it.get('status')}, phải là missing_prices")
        keys = [it.get(id_key) for it in items]
        if len(set(keys)) != len(keys):
            fail(f"{name}: {field} có khóa trùng")
        vals = [it for it in items if it["value"] is not None]
        nulls = [it for it in items if it["value"] is None]
        expect = sorted(vals, key=lambda it: (-Decimal(it["value"]), it[id_key])) + \
            sorted(nulls, key=lambda it: it[id_key])
        if [it[id_key] for it in items] != [it[id_key] for it in expect]:
            fail(f"{name}: {field} không sắp theo value giảm dần, hòa theo khóa tăng dần, null xếp sau")
        if empty_case and items:
            fail(f"{name}: {field} phải rỗng khi {conc['largest_position']['reason']}")
        if items and not nulls and cash is not None:
            total = sum(Decimal(it["value"]) for it in items) + Decimal(cash)
            if abs(total - 100) > Decimal("0.01") * (len(items) + 1):
                fail(f"{name}: {field} cộng tiền mặt bằng {total}, không gần 100")
    if "by_symbol" in conc and conc["by_symbol"] and conc["largest_position_symbol"] is not None:
        first = next((it for it in conc["by_symbol"] if it["value"] is not None), None)
        if first is None or first["symbol"] != conc["largest_position_symbol"]:
            fail(f"{name}: largest_position_symbol không là mã đứng đầu của by_symbol")
    return checked


def check_empty_book(name: str, r: dict) -> int:
    """Sổ rỗng tại ngày chốt: no_data/no_transactions, vị thế và tương quan rỗng (T03 mục 5).

    Số quan sát của MDD là 0 khi chưa có giao dịch, giống twr.observations của /performance (T11).
    Volatility và Sharpe là insufficient_data với 0 quan sát (IMP-4, quy ước sổ rỗng).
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
    for field, _ in WEIGHT_LISTS:
        checked += 1
        if r["concentration"].get(field) != []:
            fail(f"{name}: {field} phải rỗng khi sổ rỗng")
    corr = r["correlation"]
    checked += 1
    if (corr["symbols"], corr["matrix"], corr["status"], corr["reason"]) != ([], [], "no_data", "no_transactions"):
        fail(f"{name}: tương quan khác quy ước sổ rỗng")
    checked += 1
    if r["concentration"]["largest_position_symbol"] is not None or r["missing_prices"]:
        fail(f"{name}: sổ rỗng nhưng có largest_position_symbol hoặc missing_prices")
    return checked


def cell_fx(fx: dict, end: str) -> dict:
    """Ô tương quan chỉ dùng các phiên đến ngày chốt (T14 F-02, mục 4 quy ước ô): không lấy phiên sau kỳ."""
    return dict(fx, sessions=[d for d in fx["sessions"] if d <= end])


def fixture_name(ghi_chu: str | None) -> str | None:
    m = re.search(r"fixtures/([a-z0-9_]+)\.json", ghi_chu or "")
    return m.group(1) if m else None


def weight_tuples(items: list[dict], id_key: str) -> list[tuple]:
    return [(it[id_key], None if it["value"] is None else str(it["value"]), it["status"], it["reason"]) for it in items]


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
    for field, id_key in WEIGHT_LISTS:
        checked += 1
        if field not in r["concentration"]:
            continue  # thiếu đã báo ở check_weights
        got = weight_tuples(r["concentration"][field], id_key)
        exp = weight_tuples(c[field], "key")
        if got != exp:
            fail(f"{name}: {field} khác tính lại: ví dụ {got}, tính lại {exp}")
    syms = r["correlation"]["symbols"]
    fxc = cell_fx(fx, end)
    for i, a in enumerate(syms):
        for j, b in enumerate(syms):
            cell = r["correlation"]["matrix"][i][j]
            exp = t3.pair_cell(fxc, a, b)
            exp_missing = [{"symbol": s_, "date": d_} for s_, d_ in exp["missing"]]
            checked += 1
            if not (same_value(cell["value"], exp["value"]) and cell["status"] == exp["status"]
                    and cell["reason"] == exp["reason"] and cell["observations"] == exp["observations"]
                    and cell["missing_prices"] == exp_missing):
                fail(f"{name}: ô {a}–{b} khác tính lại: ví dụ {cell['value']}/{cell['status']}/{cell['reason']}/{cell['observations']}, "
                     f"tính lại {exp['value']}/{exp['status']}/{exp['reason']}/{exp['observations']}")
    # Thiếu giá của phản hồi (T14 IMP-3 9.1, 9.2; IMP-4 L2): hợp của thiếu giá do chỉ số trong kỳ
    # và phiên ngay trước kỳ (T15 dòng 244–247), và do ô tương quan.
    start = r["period"]["start"]
    ss = sim["sessions"]
    lo = start
    if start in ss and ss.index(start) > 0:
        lo = ss[ss.index(start) - 1]
    expect = {(d_, s_) for s_, d_ in sim["missing"] if lo <= d_ <= end}
    for a in syms:
        for b in syms:
            expect |= {(d_, s_) for s_, d_ in t3.pair_cell(fxc, a, b)["missing"] if start <= d_ <= end}
    got_keys = sorted((m_["date"], m_["symbol"]) for m_ in r["missing_prices"])
    checked += 1
    if got_keys != sorted(expect):
        fail(f"{name}: missing_prices khác tính lại: ví dụ {got_keys}, tính lại {sorted(expect)}")
    return checked


def check_minh_hoa(name: str, r: dict) -> int:
    """Ví dụ minh họa không kiểm chỉ số, nhưng tỷ trọng tính lại từ kịch bản 21 mã."""
    c = t3.concentration_at(t3.simulate(t3.twenty_one_scenario()), r["as_of"])
    checked = 0
    for key in CONC_KEYS:
        checked += 1
        if not same_value(r["concentration"][key]["value"], c[key]):
            fail(f"{name}: {key} khác kịch bản 21 mã: ví dụ {r['concentration'][key]['value']}, tính lại {c[key]}")
    checked += 1
    if r["concentration"]["largest_position_symbol"] != c["largest_position_symbol"]:
        fail(f"{name}: largest_position_symbol {r['concentration']['largest_position_symbol']} khác kịch bản {c['largest_position_symbol']}")
    for field, id_key in WEIGHT_LISTS:
        checked += 1
        if field not in r["concentration"]:
            continue  # thiếu đã báo ở check_weights
        got = weight_tuples(r["concentration"][field], id_key)
        exp = weight_tuples(c[field], "key")
        if got != exp:
            fail(f"{name}: {field} khác kịch bản 21 mã")
    return checked


def check_tinh_huong(examples: list[dict]) -> set[str]:
    """Bốn trường hợp as_of (T14 F-02, mục J). Mỗi trường hợp có một ví dụ đánh dấu 'tinh_huong'."""
    found: set[str] = set()
    for ex in examples:
        th = ex.get("tinh_huong")
        if th is None:
            continue
        if th not in TRUONG_HOP_AS_OF:
            fail(f"{ex['name']}: tinh_huong {th} không thuộc bốn trường hợp")
            continue
        found.add(th)
        r = ex["response"]
        req = (ex.get("tham_so") or {}).get("as_of")
        fx = KICH_BAN[ex["name"]]() if ex["name"] in KICH_BAN else t3.load_fixture(fixture_name(ex.get("ghi_chu")))
        conc = r["concentration"]
        if th == "bo_trong":
            latest = max(p["date"] for p in fx["prices"])
            if req is not None or r["as_of"] != latest:
                fail(f"{ex['name']}: bỏ trống as_of phải dùng phiên mới nhất có giá {latest}, ghi {r['as_of']}")
        elif th == "thu_bay":
            if req is None or date.fromisoformat(req).weekday() < 5:
                fail(f"{ex['name']}: tham_so.as_of phải là một ngày thứ Bảy hoặc Chủ nhật")
            prev = max(s for s in fx["sessions"] if s <= req)
            if r["as_of"] != prev:
                fail(f"{ex['name']}: {req} phải lùi về {prev}, ghi {r['as_of']}")
        elif th == "thieu_gia_ma_nam":
            if req is None or r["as_of"] != req or req not in fx["sessions"]:
                fail(f"{ex['name']}: as_of phải là đúng phiên XNYS đã gửi {req}")
            if r["data_status"] != "missing_prices" or not any(m_["date"] == r["as_of"] for m_ in r["missing_prices"]):
                fail(f"{ex['name']}: phải có thiếu giá ngày {r['as_of']} cho mã đang nắm")
            if conc["largest_position"]["value"] is not None or conc["cash_weight"]["value"] is not None:
                fail(f"{ex['name']}: NAV chưa xác định thì tỷ trọng phải null")
            if any(it["value"] is not None for it in conc["by_symbol"] + conc["by_sector"]):
                fail(f"{ex['name']}: khi thiếu giá một mã còn nắm, mọi value của by_symbol và by_sector phải null")
        elif th == "phien_xnyz":
            if req is None or date.fromisoformat(req).weekday() >= 5 or r["as_of"] != req:
                fail(f"{ex['name']}: as_of phải giữ nguyên ngày phiên XNYS đã gửi {req}, ghi {r['as_of']}")
    return found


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
    no_symbol["concentration"].pop("largest_position_symbol", None)
    if not list(validator.iter_errors(no_symbol)):
        fail("schema không bắt buộc largest_position_symbol (kiểm tự thử thất bại)")
    no_sector = copy.deepcopy(sample)
    no_sector["concentration"].pop("by_sector", None)
    if not list(validator.iter_errors(no_sector)):
        fail("schema không bắt buộc by_sector (kiểm tự thử thất bại)")
    no_symbol_list = copy.deepcopy(sample)
    no_symbol_list["concentration"].pop("by_symbol", None)
    if not list(validator.iter_errors(no_symbol_list)):
        fail("schema không bắt buộc by_symbol (kiểm tự thử thất bại)")


def check_contract_text(doc: dict) -> None:
    """Mô tả getRisk và schema: bốn trường hợp as_of, không có 'lùi về phiên có giá', by_symbol và by_sector."""
    op = next(v["get"] for k, v in doc["paths"].items() if k.endswith("/risk") and v.get("get", {}).get("operationId") == "getRisk")
    desc = op["description"]
    for needle in ["latest_session_date", "lùi về phiên XNYS gần nhất", "in_future", "out_of_range",
                   "bỏ trống", "unclassified", "by_symbol", "by_sector"]:
        if needle not in desc:
            fail(f"mô tả getRisk thiếu '{needle}'")
    if "lùi về phiên có giá" in desc:
        fail("mô tả getRisk có 'lùi về phiên có giá' (quy tắc as_of dùng chung AsOf của T11, không được viết)")
    conc_schema = doc["components"]["schemas"]["RiskAnalytics"]["properties"]["concentration"]
    for f in ["by_symbol", "by_sector"]:
        if f not in conc_schema["properties"] or f not in conc_schema["required"]:
            fail(f"schema concentration thiếu {f} (bắt buộc)")
    embedded = op["responses"]["200"]["content"]["application/json"]["example"]["concentration"]
    return embedded


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    doc = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    registry = Registry().with_resource(BASE, Resource.from_contents(doc, DRAFT202012))
    rui = json.loads(RUI.read_text(encoding="utf-8"))
    embedded_conc = check_contract_text(doc)

    coverage: set = set()
    skipped: list[str] = []
    n_examples = n_metrics = n_cells = n_fixture_checks = n_conc = n_weight_lists = 0
    validator = Draft202012Validator({"$ref": f"{BASE}#/components/schemas/RiskAnalytics"}, registry=registry)
    getrisk = [ex for ex in rui["examples"] if isinstance(ex.get("response"), dict) and "metrics" in ex["response"]]
    for ex in getrisk:
        r = ex["response"]
        name = ex["name"]
        n_examples += 1
        n_conc += 1
        nm, nc = check_structure(name, r, coverage)
        n_metrics += nm
        n_cells += nc
        n_weight_lists += check_weights(name, r)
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

    found = check_tinh_huong(getrisk)
    for th in TRUONG_HOP_AS_OF:
        if th not in found:
            fail(f"thiếu ví dụ cho trường hợp as_of '{th}' (khóa tinh_huong)")

    sample = next(ex["response"] for ex in rui["examples"] if ex["name"] == "Đủ mẫu, chỉ số ok")
    check_schema_enforces(doc, registry, sample)
    if embedded_conc != sample["concentration"]:
        fail("ví dụ embed trong openapi.yaml không khớp tỷ trọng của ví dụ 'Đủ mẫu, chỉ số ok'")

    print(f"Ví dụ getRisk 200: {n_examples}; chỉ số: {n_metrics}; ô tương quan: {n_cells}; có tỷ trọng: {n_conc}; "
          f"danh sách tỷ trọng: {n_weight_lists}; mục đã tính lại: {n_fixture_checks}.")
    print(f"Trường hợp as_of: {', '.join(sorted(found))}.")
    for s_ in skipped:
        print(f"Bỏ qua tính lại chỉ số: {s_}")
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
