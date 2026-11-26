"""Kiểm tra hợp đồng API và JSON mẫu (T02).

Chạy từ thư mục backend/ để dùng đúng môi trường và import được app:

    uv run --locked --with pyyaml --with openapi-spec-validator --with jsonschema \
        python ../docs/hop-dong/kiem_tra_mau.py

Kiểm tra:
1. openapi.yaml là OpenAPI 3.1 hợp lệ và operationId không trùng.
2. Mọi ví dụ nhúng trong openapi.yaml khớp schema của nó.
3. Mọi ví dụ trong mau/*.json khớp schema theo operationId và mã HTTP. Ví dụ 422 phải có
   thân yêu cầu thật sự không hợp lệ, trừ 422 do quy tắc nghiệp vụ (BUSINESS_422, ví dụ
   non_trading_session) thì thân yêu cầu phải hợp lệ theo schema. Các mã khác phải có thân yêu cầu
   hợp lệ. Header Idempotency-Key trong ví dụ phải khớp pattern của hợp đồng.
4. dashboard-mau.json không dùng trường nào ngoài schema Valuation.
5. Endpoint đánh dấu x-status: implemented khớp đúng các route đang chạy trong FastAPI.
6. Ca sai tự kiểm (không ghi vào mau/): dữ liệu sai theo LĐ-V2-01…04 phải bị schema hoặc kiểm tiền tệ
   từ chối; fx_to_amount của đổi tiền phải khớp làm tròn ROUND_HALF_UP một lần theo tiền đích.

Điểm mù đã biết (QA-005, không sửa): bước 5 đọc app.openapi(), nên route có include_in_schema=False
không xuất hiện trong danh sách. Route ẩn đang chạy thật nhưng không được đối chiếu với hợp đồng.

Đầu ra có tiếng Việt có dấu. Script tự chuyển stdout và stderr sang UTF-8 để chạy được trên console
Windows cp1258, không cần đặt PYTHONUTF8 hay PYTHONIOENCODING.
"""

from __future__ import annotations

import copy
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OPENAPI_PATH = HERE / "openapi.yaml"
BASE = "urn:openapi"
METHODS = ("get", "post", "put", "patch", "delete")
# 422 do quy tắc nghiệp vụ: thân yêu cầu vẫn hợp lệ theo schema. Nhận diện bằng mã chi tiết
# trong BUSINESS_422, hoặc bằng "nghiep_vu": true trên ví dụ (dùng cho out_of_range của tích
# quantity × price, vì out_of_range cũng xuất hiện ở lỗi schema như hồ sơ rủi ro).
BUSINESS_422 = {"non_trading_session"}
MONEY_KEYS = {
    "cash", "cash_total_base", "nav", "positions_value", "realized_pnl",
    "unrealized_price_gain_base", "unrealized_fx_gain_base", "market_value_base",
    "net_cash_flow_total", "net_cash_flow", "start_cash", "amount", "fee", "tax", "amount_base",
    "shortfall", "fx_to_amount",
    # V2B1-IMP-5 F2: tiền của vị thế valuation theo tiền cơ sở (ValuedPosition).
    "market_value", "cost_basis", "unrealized_pnl",
}
BASE_MONEY_KEYS = {
    "cash_total_base", "nav", "positions_value",
    "unrealized_price_gain_base", "unrealized_fx_gain_base", "market_value_base",
    "net_cash_flow_total", "net_cash_flow", "amount_base",
}
# F2: ValuedPosition (có price_date) tính market_value, cost_basis, unrealized_pnl theo tiền cơ sở của danh mục.
# Holdings dùng cost_basis theo tiền của mã, nên không áp quy tắc này cho nó.
VALUED_BASE_KEYS = {"market_value", "cost_basis", "unrealized_pnl"}
errors: list[str] = []


def tham_so_errors(doc: dict, path: str, op: dict, tham_so: object) -> list[str]:
    """Kiểm tham số ví dụ (tham_so) theo parameter/schema của OpenAPI."""
    if not isinstance(tham_so, dict):
        return ["tham_so phải là object"]
    item = doc["paths"][path]
    definitions: dict[str, dict] = {}
    for param in [*item.get("parameters", []), *op.get("parameters", [])]:
        if "$ref" in param:
            target = doc
            for part in param["$ref"].removeprefix("#/").split("/"):
                target = target[part]
            param = target
        definitions[param["name"]] = param
    found: list[str] = []
    for name, value in tham_so.items():
        param = definitions.get(name)
        if param is None:
            found.append(f"tham_so.{name}: không có trong OpenAPI")
            continue
        schema = param.get("schema", {})
        if "enum" in schema and value not in schema["enum"]:
            found.append(f"tham_so.{name}={value!r}: ngoài enum {schema['enum']}")
        declared = schema.get("type")
        if declared == "string" and not isinstance(value, str):
            found.append(f"tham_so.{name}: phải là string")
        elif declared == "integer" and not isinstance(value, int):
            found.append(f"tham_so.{name}: phải là integer")
    return found


def money_currency_errors(payload: object, base_currency: str | None = None) -> list[str]:
    """F-03: VND là chuỗi 0 lẻ, USD là chuỗi 2 lẻ; null được phép khi thiếu dữ liệu."""
    found: list[str] = []

    def walk(node: object, inherited_base: str | None) -> None:
        if isinstance(node, dict):
            current_base = node.get("base_currency") or inherited_base
            current_currency = node.get("currency") or current_base
            valued_position = "price_date" in node
            for key, value in node.items():
                if key == "cash_by_currency" and isinstance(value, list):
                    for entry in value:
                        walk(entry, current_base)
                    continue
                if key in MONEY_KEYS and isinstance(value, str):
                    if key == "shortfall":
                        # LĐ-V2-03: đơn vị theo đồng tiền của lỗi; null là số cổ phần, không kiểm tiền.
                        currency = node.get("currency")
                        if currency is None:
                            continue
                    elif key == "fx_to_amount":
                        currency = node.get("fx_to")
                    elif key in BASE_MONEY_KEYS or (valued_position and key in VALUED_BASE_KEYS):
                        currency = current_base
                    else:
                        currency = current_currency
                    if currency == "VND" and re.fullmatch(r"-?[0-9]+", value) is None:
                        found.append(f"{key}={value!r} phải là VND 0 chữ số thập phân")
                    elif currency == "USD" and re.fullmatch(r"-?[0-9]+\.[0-9]{2}", value) is None:
                        found.append(f"{key}={value!r} phải là USD 2 chữ số thập phân")
                else:
                    walk(value, current_base)
        elif isinstance(node, list):
            for item in node:
                walk(item, inherited_base)

    walk(payload, base_currency)
    return found



def fx_to_amount_errors(request: dict, response: dict) -> list[str]:
    """LĐ-V2-02: VND→USD chia fx_rate, USD→VND nhân; làm tròn ROUND_HALF_UP một lần theo tiền đích."""
    try:
        amount = Decimal(request["amount"])
        rate = Decimal(request["fx_rate"])
    except (KeyError, InvalidOperation) as exc:
        return [f"amount hoặc fx_rate thiếu/sai: {exc}"]
    if request.get("fx_from") == "VND":
        expected = (amount / rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        expected = (amount * rate).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    actual = response.get("fx_to_amount")
    try:
        same = actual is not None and Decimal(actual) == expected
    except InvalidOperation:
        same = False
    if not same:
        return [f"fx_to_amount={actual!r} phải là {expected} theo ROUND_HALF_UP"]
    return []


TRADE_TYPES = ("buy", "sell", "stock_dividend")


def v2_contract_errors(ex: dict, registry: Registry) -> list[str]:
    """Ví dụ v2 (mau/v2.json): LĐ-V2-01 yêu cầu asset_id trừ ví dụ đánh dấu v1_compat; phản hồi giao dịch
    tài sản có exchange_mic; lỗi v2 khớp ErrorV2 (LĐ-V2-03)."""
    found: list[str] = []
    req = ex.get("request")
    resp = ex.get("response")
    if isinstance(req, dict) and req.get("type") in TRADE_TYPES and ex["status"] != 422 \
            and not ex.get("v1_compat"):
        for msg in problems(make_validator(registry, pointer("components", "schemas", "TransactionCreateV2")), req):
            found.append(f"yêu cầu v2 thiếu asset_id: {msg}")
    if ex["status"] == 201 and isinstance(resp, dict) and resp.get("type") in TRADE_TYPES:
        for msg in problems(make_validator(registry, pointer("components", "schemas", "TransactionV2")), resp):
            found.append(f"phản hồi v2 thiếu exchange_mic: {msg}")
    if isinstance(resp, dict) and "error" in resp:
        for msg in problems(make_validator(registry, pointer("components", "schemas", "ErrorV2")), resp):
            found.append(f"lỗi v2: {msg}")
    return found


def ca_sai(doc: dict, registry: Registry) -> tuple[int, list[str]]:
    """Ca sai tự kiểm, không ghi vào mau/. Trả (số ca, danh sách ca lọt qua kiểm tra)."""
    escaped: list[str] = []
    total = 0

    def expect_invalid(label: str, ptr: str, instance: object) -> None:
        nonlocal total
        total += 1
        if not problems(make_validator(registry, ptr), instance):
            escaped.append(label)

    def expect_valid(label: str, ptr: str, instance: object) -> None:
        nonlocal total
        total += 1
        if problems(make_validator(registry, ptr), instance):
            escaped.append(label + " (phải hợp lệ nhưng bị từ chối)")

    def expect_money(label: str, payload: object, invalid: bool) -> None:
        nonlocal total
        total += 1
        if bool(money_currency_errors(payload)) != invalid:
            escaped.append(label)

    # createTransaction: schema planned v2 và tham chiếu runtime v1 phải được ghi rõ ở request, 201, 409
    tx_op = doc["paths"]["/api/v1/portfolios/{portfolio_id}/transactions"]["post"]
    planned_refs = [
        ("request", tx_op["requestBody"]["content"]["application/json"], "TransactionCreate", "TransactionCreateV2"),
        ("201", tx_op["responses"]["201"]["content"]["application/json"], "Transaction", "TransactionV2"),
        ("409", tx_op["responses"]["409"]["content"]["application/json"], "Error", "ErrorV2"),
    ]
    for where, media, v1_name, v2_name in planned_refs:
        total += 1
        ok = (
            media["schema"]["$ref"] == f"#/components/schemas/{v1_name}"
            and media.get("x-runtime-v1-schema") == f"#/components/schemas/{v1_name}"
            and media.get("x-v2-schema") == f"#/components/schemas/{v2_name}"
            and v2_name in doc["components"]["schemas"]
        )
        if not ok:
            escaped.append(f"createTransaction {where}: thiếu hoặc sai x-v2-schema/x-runtime-v1-schema")

    txn = pointer("components", "schemas", "TransactionCreate")
    fx_base = {"type": "fx_exchange", "trade_date": "2026-10-20", "fx_from": "VND", "fx_to": "USD",
               "amount": "254000000", "fx_rate": "25400.00000000"}

    def fx(**changes: object) -> dict:
        return {**fx_base, **changes}

    # LĐ-V2-01: buy/sell/stock_dividend cần asset_id hoặc symbol
    expect_invalid("LĐ-V2-01 buy thiếu asset_id và symbol", txn,
                   {"type": "buy", "trade_date": "2026-10-19", "quantity": "1000", "price": "25000"})
    expect_invalid("LĐ-V2-01 stock_dividend thiếu asset_id và symbol", txn,
                   {"type": "stock_dividend", "trade_date": "2026-10-19", "quantity": "100"})
    # LĐ-V2-01: bản v2 bắt buộc asset_id; đường symbol chỉ còn cho client v1 (TransactionCreate)
    txn_v2 = pointer("components", "schemas", "TransactionCreateV2")
    expect_invalid("LĐ-V2-01 v2 buy chỉ có symbol", txn_v2,
                   {"type": "buy", "trade_date": "2026-10-19", "symbol": "VNM", "quantity": "1000", "price": "25000"})
    expect_invalid("LĐ-V2-01 v2 sell chỉ có symbol", txn_v2,
                   {"type": "sell", "trade_date": "2026-10-20", "symbol": "VNM", "quantity": "100", "price": "26000"})
    expect_invalid("LĐ-V2-01 v2 stock_dividend chỉ có symbol", txn_v2,
                   {"type": "stock_dividend", "trade_date": "2026-10-21", "symbol": "VNM", "quantity": "100"})
    expect_valid("LĐ-V2-01 client v1 buy bằng symbol vẫn hợp lệ", txn,
                 {"type": "buy", "trade_date": "2026-10-19", "symbol": "VNM", "quantity": "1000", "price": "25000"})
    # LĐ-V2-01: phản hồi giao dịch tài sản v2 phải có exchange_mic
    tx_v2 = pointer("components", "schemas", "TransactionV2")
    tx_resp = {"id": "txn-x", "sequence": 1, "trade_date": "2026-10-19", "type": "buy", "symbol": "VNM",
               "quantity": "1000.000000", "price": "25000", "amount": "25000000", "fee": "37500",
               "note": None, "created_at": "2026-10-19T09:00:00Z", "currency": "VND", "tax": "0",
               "source": "manual", "asset_id": "asset-vnm-xstc"}
    expect_invalid("LĐ-V2-01 phản hồi buy thiếu exchange_mic", tx_v2, tx_resp)
    expect_valid("LĐ-V2-01 phản hồi buy đủ exchange_mic", tx_v2, {**tx_resp, "exchange_mic": "XSTC"})
    expect_invalid("LĐ-V2-01 phản hồi buy exchange_mic null", tx_v2, {**tx_resp, "exchange_mic": None})
    expect_invalid("LĐ-V2-01 phản hồi buy exchange_mic chuỗi rỗng", tx_v2, {**tx_resp, "exchange_mic": ""})
    expect_invalid("LĐ-V2-01 phản hồi stock_dividend exchange_mic null", tx_v2,
                   {**tx_resp, "type": "stock_dividend", "price": None, "amount": None,
                    "quantity": "100.000000", "exchange_mic": None})
    # LĐ-V2-02: đổi tiền
    expect_invalid("LĐ-V2-02 cùng đồng tiền VND→VND", txn, fx(fx_to="VND"))
    expect_invalid("LĐ-V2-02 fx_rate null", txn, fx(fx_rate=None))
    expect_invalid("LĐ-V2-02 cùng đồng tiền USD→USD", txn,
                   fx(fx_from="USD", fx_to="USD", amount="10.00"))
    expect_invalid("LĐ-V2-02 VND có phần thập phân", txn, fx(amount="254000000.50"))
    expect_invalid("LĐ-V2-02 amount = 0", txn, fx(amount="0"))
    expect_invalid("LĐ-V2-02 fx_rate = 0", txn, fx(fx_rate="0"))
    expect_invalid("LĐ-V2-02 fx_rate âm", txn, fx(fx_rate="-25400"))
    expect_invalid("LĐ-V2-02 USD 3 chữ số thập phân", txn,
                   fx(fx_from="USD", fx_to="VND", amount="1.005"))
    expect_invalid("LĐ-V2-02 fx_exchange kèm currency", txn, fx(currency="VND"))
    expect_invalid("LĐ-V2-02 fx_exchange kèm symbol", txn, fx(symbol="VNM"))
    # Phí fx_exchange theo fx_from (payload đầy đủ). Lỗi phải trỏ đúng trường fee.
    def expect_fee(label: str, payload: dict, valid: bool) -> None:
        nonlocal total
        total += 1
        errs = list(make_validator(registry, txn).iter_errors(payload))
        if valid and errs:
            escaped.append(label + " (phải hợp lệ nhưng bị từ chối)")
        if not valid and (not errs or any(not e.absolute_path or e.absolute_path[0] != "fee" for e in errs)):
            escaped.append(label + " (phải bị từ chối và lỗi phải trỏ đúng trường fee)")

    vnd_fx = {"type": "fx_exchange", "trade_date": "2026-10-20", "fx_from": "VND", "fx_to": "USD",
              "amount": "254000000", "fx_rate": "25400.00000000"}
    usd_fx = {"type": "fx_exchange", "trade_date": "2026-10-21", "fx_from": "USD", "fx_to": "VND",
              "amount": "1.00", "fx_rate": "25400.50000000"}
    for fee, ok in [("0", True), ("1500", True), ("0.50", False), ("1.5", False), ("-1", False)]:
        expect_fee(f"LĐ-V2-02 fee VND {fee!r}", {**vnd_fx, "fee": fee}, ok)
    for fee, ok in [("0.00", True), ("0.50", True), ("0", False), ("0.5", False), ("-0.50", False)]:
        expect_fee(f"LĐ-V2-02 fee USD {fee!r}", {**usd_fx, "fee": fee}, ok)

    # LĐ-V2-04: lô nhập
    ib = pointer("components", "schemas", "ImportBatch")
    batch = copy.deepcopy(doc["components"]["schemas"]["ImportBatch"]["example"])
    if problems(make_validator(registry, ib), batch):
        escaped.append("LĐ-V2-04 ví dụ ImportBatch gốc không hợp lệ")
    no_created = {k: v for k, v in batch.items() if k != "created_at"}
    expect_invalid("LĐ-V2-04 thiếu created_at", ib, no_created)
    expect_invalid("LĐ-V2-04 file_name có đường dẫn", ib, {**batch, "file_name": "C:/tmp/sao-ke.csv"})
    expect_invalid("LĐ-V2-04 file_name có ký tự điều khiển", ib, {**batch, "file_name": "sao\x07ke.csv"})
    expect_invalid("LĐ-V2-04 file_name 121 ký tự", ib, {**batch, "file_name": "a" * 121})
    expect_invalid("LĐ-V2-04 committed_at sai kiểu", ib, {**batch, "committed_at": 0})
    # LĐ-V2-03: đơn vị shortfall
    ed = pointer("components", "schemas", "ErrorDetailV2")
    detail = {"field": "quantity", "code": "insufficient_quantity", "message": "x",
              "shortfall": "2", "currency": None}
    expect_invalid("LĐ-V2-03 insufficient_quantity kèm currency USD", ed, {**detail, "currency": "USD"})
    expect_invalid("LĐ-V2-03 currency ngoài USD/VND", ed,
                   {**detail, "code": "insufficient_cash", "currency": "EUR"})
    cash = {"field": "amount", "code": "insufficient_cash", "message": "x", "shortfall": "120.00"}
    expect_invalid("LĐ-V2-03 insufficient_cash thiếu currency", ed, cash)
    expect_invalid("LĐ-V2-03 insufficient_cash currency null", ed, {**cash, "currency": None})
    expect_valid("LĐ-V2-03 insufficient_cash USD hợp lệ", ed, {**cash, "currency": "USD"})
    expect_valid("LĐ-V2-03 insufficient_cash VND hợp lệ", ed,
                 {**cash, "currency": "VND", "shortfall": "120000"})
    qty = {"field": "quantity", "code": "insufficient_quantity", "message": "x", "shortfall": "2"}
    expect_invalid("LĐ-V2-03 insufficient_quantity thiếu currency", ed, qty)
    expect_valid("LĐ-V2-03 insufficient_quantity currency null hợp lệ", ed, {**qty, "currency": None})
    expect_money("LĐ-V2-03 shortfall VND có phần thập phân", {"currency": "VND", "shortfall": "120.50"}, True)
    # F2: vị thế của danh mục VND theo tiền cơ sở; sai dạng (phần thập phân) phải bị bắt.
    expect_money("F2 ValuedPosition VND market_value có phần thập phân",
                 {"base_currency": "VND", "positions": [{"currency": "USD", "price_date": "2026-11-03", "market_value": "142450000.00"}]}, True)
    expect_money("F2 ValuedPosition VND cost_basis hợp lệ là số nguyên",
                 {"base_currency": "VND", "positions": [{"currency": "USD", "price_date": "2026-11-03", "cost_basis": "127000000"}]}, False)
    expect_money("F2 ValuedPosition USD unrealized_pnl thiếu 2 chữ số",
                 {"base_currency": "USD", "positions": [{"currency": "USD", "price_date": "2026-11-03", "unrealized_pnl": "3"}]}, True)
    expect_money("LĐ-V2-03 shortfall USD thiếu 2 chữ số", {"currency": "USD", "shortfall": "504"}, True)
    expect_money("LĐ-V2-03 shortfall cổ phần không bị kiểm tiền",
                 {"currency": None, "shortfall": "2"}, False)
    expect_money("LĐ-V2-02 fx_to_amount USD thiếu 2 chữ số",
                 {"currency": "VND", "fx_to": "USD", "fx_to_amount": "10000.5"}, True)
    # LĐ-V2-02: làm tròn fx_to_amount
    total += 1
    if not fx_to_amount_errors(fx_base, {"fx_to_amount": "10000.00"}) == []:
        escaped.append("LĐ-V2-02 fx_to_amount đúng 10000.00 bị báo sai")
    total += 1
    if not fx_to_amount_errors(fx_base, {"fx_to_amount": "10000.01"}):
        escaped.append("LĐ-V2-02 fx_to_amount lệch 0.01 lọt qua")
    total += 1
    if not fx_to_amount_errors({"fx_from": "USD", "fx_to": "VND", "amount": "1.00",
                                "fx_rate": "25400.50000000"}, {"fx_to_amount": "25400"}):
        escaped.append("LĐ-V2-02 điểm giữa 25400.5 phải làm tròn lên 25401, nhưng 25400 lọt qua")
    return total, escaped


def fail(message: str) -> None:
    errors.append(message)


def pointer(*parts: str) -> str:
    return "#/" + "/".join(p.replace("~", "~0").replace("/", "~1") for p in parts)


def deref(doc: dict, node: dict, ptr: str) -> tuple[dict, str]:
    """Đi theo $ref cục bộ, trả nút đích và con trỏ của nó."""
    while isinstance(node, dict) and "$ref" in node:
        ptr = node["$ref"]
        target = doc
        for part in ptr.removeprefix("#/").split("/"):
            target = target[part.replace("~1", "/").replace("~0", "~")]
        node = target
    return node, ptr


def make_validator(registry: Registry, ptr: str) -> Draft202012Validator:
    return Draft202012Validator(
        {"$ref": f"{BASE}{ptr}"},
        registry=registry,
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )


def problems(validator: Draft202012Validator, instance: object) -> list[str]:
    return [
        f"{'/'.join(str(p) for p in e.absolute_path) or '<gốc>'}: {e.message}"
        for e in validator.iter_errors(instance)
    ]


def json_schema_pointer(doc: dict, content_owner: dict, owner_ptr: str) -> str | None:
    """Con trỏ tới schema JSON của một response hoặc requestBody, nếu có."""
    owner, owner_ptr = deref(doc, content_owner, owner_ptr)
    media = owner.get("content", {}).get("application/json")
    if not media or "schema" not in media:
        return None
    schema = media["schema"]
    if "$ref" in schema:
        return schema["$ref"]
    return f"{owner_ptr}/content/application~1json/schema"


def main() -> int:
    # QA-005: console Windows cp1258 không in được một số ký tự tiếng Việt. Ép UTF-8 cho đầu ra.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")

    doc = yaml.safe_load(OPENAPI_PATH.read_text(encoding="utf-8"))

    # 1. Hợp lệ theo chuẩn OpenAPI
    try:
        from openapi_spec_validator import validate

        validate(doc)
    except Exception as exc:  # noqa: BLE001 - báo nguyên văn lỗi của thư viện
        fail(f"openapi.yaml không hợp lệ: {exc}")

    registry = Registry().with_resource(BASE, Resource.from_contents(doc, DRAFT202012))

    if doc["info"]["version"] != "2.0.0":
        fail(f"info.version phải là 2.0.0, đang là {doc['info']['version']!r}")

    operations: dict[str, tuple[str, str, dict, str]] = {}
    for path, item in doc["paths"].items():
        if not path.startswith("/api/v1"):
            fail(f"Đường dẫn ngoài tiền tố /api/v1: {path}")
        for method in METHODS:
            op = item.get(method)
            if op is None:
                continue
            op_id = op["operationId"]
            if op_id in operations:
                fail(f"operationId trùng: {op_id}")
            operations[op_id] = (
                method,
                path,
                op,
                pointer("paths", path, method),
            )
            if op.get("x-status") not in ("implemented", "planned"):
                fail(f"{op_id}: thiếu x-status hợp lệ")
            request_body = op.get("requestBody")
            if request_body:
                content = request_body.get("content", {})
                if "multipart/form-data" in content:
                    schema = content["multipart/form-data"].get("schema", {})
                    required = set(schema.get("required", []))
                    properties = set(schema.get("properties", {}))
                    if not {"file", "template_id"} <= properties or not {"file", "template_id"} <= required:
                        fail(f"{op_id}: multipart phải khai báo bắt buộc file và template_id")
            for status, response in op.get("responses", {}).items():
                media = response.get("content", {})
                if "application/octet-stream" in media:
                    schema = media["application/octet-stream"].get("schema", {})
                    if schema.get("type") != "string" or schema.get("format") != "binary":
                        fail(f"{op_id} {status}: tải nhị phân phải là string/binary")

    # 2. Ví dụ nhúng trong openapi.yaml
    embedded = 0
    example_ops: set[str] = set()
    for op_id, (_, _, op, op_ptr) in operations.items():
        bodies = []
        if "requestBody" in op:
            bodies.append((op["requestBody"], f"{op_ptr}/requestBody", "yêu cầu"))
        for status, resp in op["responses"].items():
            bodies.append((resp, f"{op_ptr}/responses/{status}", f"phản hồi {status}"))
        for owner, owner_ptr, label in bodies:
            owner, owner_ptr = deref(doc, owner, owner_ptr)
            media = owner.get("content", {}).get("application/json")
            schema_ptr = json_schema_pointer(doc, owner, owner_ptr)
            if not media or not schema_ptr:
                continue
            validator = make_validator(registry, schema_ptr)
            values = []
            if "example" in media:
                values.append(("example", media["example"]))
            for name, ex in media.get("examples", {}).items():
                values.append((f"examples.{name}", ex["value"]))
            for name, value in values:
                embedded += 1
                example_ops.add(op_id)
                for msg in problems(validator, value):
                    fail(f"{op_id} {label} [{name}]: {msg}")

    # 3. Ví dụ trong mau/*.json
    sample_count = 0
    for sample_file in sorted((HERE / "mau").glob("*.json")):
        data = json.loads(sample_file.read_text(encoding="utf-8"))
        for ex in data["examples"]:
            sample_count += 1
            label = f"{sample_file.name} · {ex['name']}"
            op_id, status = ex["operationId"], ex["status"]
            example_ops.add(op_id)
            if op_id not in operations:
                fail(f"{label}: operationId không tồn tại")
                continue
            _, path, op, op_ptr = operations[op_id]
            idem_pattern = doc["components"]["parameters"]["IdempotencyKey"]["schema"]["pattern"]
            key = ex.get("headers", {}).get("Idempotency-Key")
            if key is not None and not re.fullmatch(idem_pattern, key):
                fail(f"{label}: Idempotency-Key {key!r} không khớp pattern {idem_pattern}")
            resp = op["responses"].get(str(status))
            if resp is None:
                fail(f"{label}: openapi.yaml không khai báo mã {status} cho {op_id}")
                continue
            resp_node, resp_ptr = deref(doc, resp, f"{op_ptr}/responses/{status}")
            schema_ptr = json_schema_pointer(doc, resp_node, resp_ptr)
            if schema_ptr is None:
                if "response" in ex:
                    fail(f"{label}: mã {status} không có thân nhưng ví dụ có thân phản hồi")
            elif "response" not in ex:
                fail(f"{label}: thiếu thân phản hồi")
            else:
                for msg in problems(make_validator(registry, schema_ptr), ex["response"]):
                    fail(f"{label} · phản hồi: {msg}")
                for msg in money_currency_errors(ex["response"]):
                    fail(f"{label} · tiền tệ: {msg}")
            if "tham_so" in ex:
                for msg in tham_so_errors(doc, path, op, ex["tham_so"]):
                    fail(f"{label} · tham số: {msg}")
            if op_id == "createTransaction" and status == 201 and isinstance(ex.get("request"), dict) \
                    and ex["request"].get("type") == "fx_exchange":
                for msg in fx_to_amount_errors(ex["request"], ex.get("response", {})):
                    fail(f"{label} · fx: {msg}")
            if sample_file.name == "v2.json":
                for msg in v2_contract_errors(ex, registry):
                    fail(f"{label} · v2: {msg}")
            if op_id == "getAllocation":
                response_dimension = ex.get("response", {}).get("dimension")
                tham_so = ex.get("tham_so")
                query_dimension = tham_so.get("dimension") if isinstance(tham_so, dict) else None
                if response_dimension in {"exchange", "currency"} or query_dimension in {"exchange", "currency"}:
                    if query_dimension is None:
                        fail(f"{label}: thiếu tham_so.dimension cho getAllocation")
                    elif query_dimension != response_dimension:
                        fail(f"{label}: tham_so.dimension không khớp dimension trong phản hồi getAllocation")
            if "request" in ex:
                req_ptr = json_schema_pointer(doc, op.get("requestBody", {}), f"{op_ptr}/requestBody")
                if req_ptr is None:
                    fail(f"{label}: {op_id} không nhận thân yêu cầu")
                    continue
                req_errors = problems(make_validator(registry, req_ptr), ex["request"])
                details = ex.get("response", {}).get("error", {}).get("details", [])
                business = ex.get("nghiep_vu", False) or any(d.get("code") in BUSINESS_422 for d in details)
                if status == 422 and business:
                    for msg in req_errors:
                        fail(f"{label} · yêu cầu phải hợp lệ theo schema: {msg}")
                elif status == 422 and not req_errors:
                    fail(f"{label}: ví dụ 422 nhưng thân yêu cầu hợp lệ theo schema")
                if status != 422 and req_errors:
                    for msg in req_errors:
                        fail(f"{label} · yêu cầu: {msg}")

    v2_ops = {
        op_id
        for op_id, (_, _, op, _) in operations.items()
        if op.get("x-v2") is True
    }
    missing_examples = sorted(v2_ops - example_ops)
    if missing_examples:
        fail("Thiếu ví dụ JSON cho thao tác v2: " + ", ".join(missing_examples))

    # 4. dashboard-mau.json dùng trường có trong Valuation
    dashboard = json.loads((HERE / "dashboard-mau.json").read_text(encoding="utf-8"))
    known = set(doc["components"]["schemas"]["Valuation"]["properties"])
    extra = set(dashboard) - known
    if extra:
        fail(f"dashboard-mau.json có trường ngoài schema Valuation: {sorted(extra)}")

    # 5. Endpoint "implemented" khớp route FastAPI thật
    sys.path.insert(0, str(ROOT / "backend"))
    from app.main import app

    # Lấy route từ OpenAPI do app sinh ra. FastAPI mới gom router con thành đối tượng lồng nhau,
    # nên không duyệt app.routes trực tiếp được.
    live = {
        (method, path)
        for path, item in app.openapi()["paths"].items()
        if path.startswith("/api/v1")
        for method in item
        if method in METHODS
    }
    declared = {
        (method, path)
        for method, path, op, _ in operations.values()
        if op["x-status"] == "implemented"
    }
    if live != declared:
        fail(
            "x-status: implemented không khớp route đang chạy. "
            f"Chỉ có trong mã: {sorted(live - declared)}. Chỉ có trong hợp đồng: {sorted(declared - live)}"
        )

    ca_sai_total, ca_sai_escaped = ca_sai(doc, registry)
    for label in ca_sai_escaped:
        fail(f"ca tự kiểm không đạt: {label}")

    print(
        f"{len(operations)} thao tác, {embedded} ví dụ nhúng, {sample_count} ví dụ trong mau/, "
        f"{len(declared)} endpoint implemented."
    )
    print(f"{ca_sai_total} ca tự kiểm (ca âm và ca dương đối chứng), {ca_sai_total - len(ca_sai_escaped)} đạt.")
    if errors:
        print(f"\nCó {len(errors)} lỗi:")
        for msg in errors:
            print(f" - {msg}")
        return 1
    print("Hợp đồng và JSON mẫu khớp nhau.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
