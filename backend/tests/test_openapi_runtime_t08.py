"""Đối chiếu /openapi.json (runtime) với docs/hop-dong/openapi.yaml cho bốn thao tác T08 (T08-F01).

Phần đầu không cần PostgreSQL: chỉ so tài liệu. Phần sau (marker postgres) gửi yêu cầu thật rồi đối chiếu thân
phản hồi với schema của /openapi.json, nên lỗi lệch giữa app và tài liệu sẽ lộ ra ở đây.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.services.assets import load_seed_file, upsert_assets
from tests.conftest import PASSWORD_A, PASSWORD_B
from tests.contract import contract, operation
from tests.helpers import csrf_headers, register_and_login
from tests.openapi_runtime import assert_matches_runtime, runtime_operation, runtime_spec, runtime_validator

CATALOG = Path(__file__).parent / "data" / "asset_catalog_t08.json"
EMAIL_A = "lan.pham@example.com"
EMAIL_B = "minh.do@example.com"
MISSING_ID = "00000000-0000-4000-8000-000000000000"
PORTFOLIO_PATH = "/api/v1/portfolios/{portfolio_id}"

# Bốn thao tác và mã HTTP phải có, theo brief T08-F01. Hợp đồng là chuẩn: test kiểm cả hai phía.
T08_OPERATIONS: dict[str, tuple[str, str, set[str]]] = {
    "listAssets": ("get", "/api/v1/assets", {"200", "401", "422"}),
    "listTransactions": ("get", f"{PORTFOLIO_PATH}/transactions", {"200", "401", "404", "422"}),
    "createTransaction": ("post", f"{PORTFOLIO_PATH}/transactions", {"201", "401", "403", "404", "409", "422"}),
    "getHoldings": ("get", f"{PORTFOLIO_PATH}/holdings", {"200", "401", "404", "422"}),
}
ERROR_CASES = [
    (op_id, code)
    for op_id, (_, _, codes) in T08_OPERATIONS.items()
    for code in sorted(codes)
    if code.startswith(("4", "5"))
]


# ----------------------------------------------------------------- tiện ích đọc hợp đồng và tài liệu runtime
def _deref_contract(node: dict[str, Any]) -> dict[str, Any]:
    doc = contract()
    while isinstance(node, dict) and "$ref" in node:
        target: Any = doc
        for part in node["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        node = target
    return node


def _contract_params(op: dict[str, Any], item: dict[str, Any]) -> set[tuple[str, str]]:
    """Cặp (tên, nơi đặt) của tham số, gộp tham số mức đường dẫn và mức thao tác, đã giải $ref."""
    found = set()
    for param in [*item.get("parameters", []), *op.get("parameters", [])]:
        resolved = _deref_contract(param)
        found.add((resolved["name"], resolved["in"]))
    return found


def _runtime_params(op: dict[str, Any], item: dict[str, Any]) -> set[tuple[str, str]]:
    return {(p["name"], p["in"]) for p in [*item.get("parameters", []), *op.get("parameters", [])]}


def _runtime_path_item(path: str) -> dict[str, Any]:
    return runtime_spec()["paths"][path]


def _all_refs(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str):
                yield value
            else:
                yield from _all_refs(value)
    elif isinstance(node, list):
        for item in node:
            yield from _all_refs(item)


def _lookup_runtime(ref: str) -> Any:
    target: Any = runtime_spec()
    for part in ref.removeprefix("#/").split("/"):
        target = target[part]
    return target


def _runtime_error_body() -> dict[str, Any]:
    """Thân `error` của schema Error trong /openapi.json, đã giải $ref (ErrorBody)."""
    error_schema = _lookup_runtime("#/components/schemas/Error")
    return _lookup_runtime(error_schema["properties"]["error"]["$ref"])


# ----------------------------------------------------------------- phần 1: không cần PostgreSQL
def test_contract_declares_the_agreed_t08_status_codes() -> None:
    # Chặn việc đổi hợp đồng để khớp app: bảng mã ở đây là thỏa thuận T08-F01.
    for op_id, (_, _, expected) in T08_OPERATIONS.items():
        _, _, op = operation(op_id)
        assert set(op["responses"]) == expected, op_id


def test_runtime_info_version_matches_contract() -> None:
    assert runtime_spec()["info"]["version"] == contract()["info"]["version"] == "2.0.0"


@pytest.mark.parametrize("op_id", sorted(T08_OPERATIONS))
def test_runtime_path_and_method_match_contract(op_id: str) -> None:
    method, path, _ = operation(op_id)
    runtime_method, runtime_path, _ = runtime_operation(op_id)
    assert (runtime_method, runtime_path) == (method, path)


@pytest.mark.parametrize("op_id", sorted(T08_OPERATIONS))
def test_runtime_status_codes_match_contract(op_id: str) -> None:
    _, _, contract_op = operation(op_id)
    _, _, runtime_op = runtime_operation(op_id)
    assert set(runtime_op["responses"]) == set(contract_op["responses"]), op_id


@pytest.mark.parametrize("op_id", sorted(T08_OPERATIONS))
def test_runtime_parameters_match_contract(op_id: str) -> None:
    _, path, contract_op = operation(op_id)
    _, _, runtime_op = runtime_operation(op_id)
    contract_item = contract()["paths"][path]
    assert _runtime_params(runtime_op, _runtime_path_item(path)) == _contract_params(contract_op, contract_item), op_id


@pytest.mark.parametrize(("op_id", "code"), ERROR_CASES)
def test_runtime_error_response_points_to_resolvable_error_schema(op_id: str, code: str) -> None:
    _, _, op = runtime_operation(op_id)
    content = op["responses"][code]["content"]["application/json"]
    assert content["schema"] == {"$ref": "#/components/schemas/Error"}, (op_id, code)
    error_schema = _lookup_runtime("#/components/schemas/Error")
    assert error_schema["required"] == ["error"]
    body = _runtime_error_body()
    assert set(body["required"]) == {"code", "message", "details", "request_id"}
    # Mọi $ref kéo theo từ schema Error (ErrorDetail, ...) đều phân giải được trong /openapi.json.
    for ref in _all_refs(error_schema):
        _lookup_runtime(ref)


@pytest.mark.parametrize(("op_id", "code"), ERROR_CASES)
def test_runtime_error_schema_has_the_contract_error_shape(op_id: str, code: str) -> None:
    contract_error = _deref_contract(operation(op_id)[2]["responses"][code])
    schema_name = contract_error["content"]["application/json"]["schema"]["$ref"]
    contract_schema = _deref_contract({"$ref": schema_name})
    runtime_schema = _lookup_runtime("#/components/schemas/Error")
    assert runtime_schema["required"] == contract_schema["required"]
    runtime_body = _runtime_error_body()
    contract_body = contract_schema["properties"]["error"]
    assert set(runtime_body["required"]) == set(contract_body["required"])
    assert set(runtime_body["properties"]) == set(contract_body["properties"])


def _contract_examples(op_id: str) -> list[tuple[str, Any]]:
    """Mọi ví dụ lỗi của hợp đồng cho thao tác (example hoặc examples[].value), kèm mã HTTP."""
    _, _, op = operation(op_id)
    found: list[tuple[str, Any]] = []
    for code, response in op["responses"].items():
        if not code.startswith(("4", "5")):
            continue
        media = _deref_contract(response)["content"]["application/json"]
        if "example" in media:
            found.append((code, media["example"]))
        for example in media.get("examples", {}).values():
            found.append((code, example["value"]))
    return found


@pytest.mark.parametrize("op_id", sorted(T08_OPERATIONS))
def test_runtime_error_schema_accepts_every_contract_error_example(op_id: str) -> None:
    validator = runtime_validator("#/components/schemas/Error")
    examples = _contract_examples(op_id)
    assert examples, f"{op_id} không có ví dụ lỗi trong hợp đồng"
    for code, example in examples:
        errors = list(validator.iter_errors(example))
        assert not errors, (op_id, code, [e.message for e in errors])


def test_runtime_created_response_declares_idempotent_replayed_header() -> None:
    _, _, op = runtime_operation("createTransaction")
    header = op["responses"]["201"]["headers"]["Idempotent-Replayed"]
    assert header["schema"] == {"type": "string", "enum": ["true"]}


def test_runtime_success_schemas_resolve_inside_the_document() -> None:
    for op_id in T08_OPERATIONS:
        _, _, op = runtime_operation(op_id)
        for ref in _all_refs(op["responses"]):
            _lookup_runtime(ref)


def _shape(prop: dict[str, Any]) -> dict[str, Any]:
    """Hình dạng so được giữa hợp đồng và runtime: tập kiểu (null là một kiểu), format và pattern."""
    branches = prop.get("anyOf", [prop])
    types: set[str] = set()
    for branch in branches:
        declared = branch.get("type")
        types.update(declared if isinstance(declared, list) else [declared])
    return {"types": frozenset(types), "format": prop.get("format"), "pattern": prop.get("pattern")}


@pytest.mark.parametrize(
    ("contract_name", "runtime_name"),
    [("ErrorDetail", "ErrorDetail"), ("Error.error", "ErrorBody")],
)
def test_error_detail_and_body_fields_match_contract_shape(contract_name: str, runtime_name: str) -> None:
    if contract_name == "ErrorDetail":
        contract_schema = _deref_contract({"$ref": "#/components/schemas/ErrorDetail"})
    else:
        contract_schema = _deref_contract({"$ref": "#/components/schemas/Error"})["properties"]["error"]
    runtime_schema = _lookup_runtime(f"#/components/schemas/{runtime_name}")
    assert set(runtime_schema["required"]) == set(contract_schema["required"]), contract_name
    assert set(runtime_schema["properties"]) == set(contract_schema["properties"]), contract_name
    for field, contract_prop in contract_schema["properties"].items():
        runtime_prop = runtime_schema["properties"][field]
        assert _shape(runtime_prop) == _shape(contract_prop), f"{contract_name}.{field}"


# Mỗi trường tùy chọn: giá trị hợp lệ, giá trị sai kiểu hoặc sai ràng buộc, và có nhận null hay không.
# Trường cấp chi tiết nằm trong details[0]. retry_after_seconds nằm ở error.
DETAIL_FIELD_SPECS: dict[str, dict[str, Any]] = {
    "trade_date": {"valid": ["2026-10-14"], "invalid": ["2026-13-45", "14/10/2026", 20261014], "null_ok": False},
    "shortfall": {"valid": ["504.00", "0.5", "2"], "invalid": ["0.00", "0", "-1.00", "1,00", "", 504], "null_ok": False},
    "symbol": {"valid": ["DEMO"], "invalid": [5, ["DEMO"]], "null_ok": False},
    "transaction_id": {"valid": ["7d1e0c11-0c9b-4c35-a9f0-1e1d4a6c0b02"], "invalid": [42], "null_ok": True},
    "sequence": {"valid": [2], "invalid": ["2", 2.5], "null_ok": True},
}
BODY_FIELD_SPECS: dict[str, dict[str, Any]] = {
    "retry_after_seconds": {"valid": [30], "invalid": ["30", 1.5], "null_ok": False},
}


def _error_with(detail: dict[str, Any] | None = None, body: dict[str, Any] | None = None) -> dict[str, Any]:
    entry: dict[str, Any] = {"field": "amount", "code": "insufficient_cash", "message": "Thiếu tiền mặt."}
    entry.update(detail or {})
    payload: dict[str, Any] = {
        "code": "insufficient_cash",
        "message": "Tiền mặt không đủ cho giao dịch này.",
        "details": [entry],
        "request_id": "req_regression_01",
    }
    payload.update(body or {})
    return {"error": payload}


def _is_valid_error(payload: dict[str, Any]) -> bool:
    return next(runtime_validator("#/components/schemas/Error").iter_errors(payload), None) is None


def _with_field(name: str, value: Any) -> dict[str, Any]:
    if name in BODY_FIELD_SPECS:
        return _error_with(body={name: value})
    return _error_with(detail={name: value})


ALL_OPTIONAL = [*DETAIL_FIELD_SPECS, *BODY_FIELD_SPECS]


@pytest.mark.parametrize("name", ALL_OPTIONAL)
def test_optional_error_field_may_be_omitted(name: str) -> None:
    # Ca bỏ qua: không có khóa vẫn hợp lệ. Thân tối thiểu chỉ có field, code, message ở chi tiết.
    assert _is_valid_error(_error_with())


@pytest.mark.parametrize(
    ("name", "value"),
    [(name, value) for name, spec in {**DETAIL_FIELD_SPECS, **BODY_FIELD_SPECS}.items() for value in spec["valid"]],
)
def test_optional_error_field_accepts_valid_value(name: str, value: Any) -> None:
    assert _is_valid_error(_with_field(name, value)), (name, value)


@pytest.mark.parametrize(
    ("name", "value"),
    [(name, value) for name, spec in {**DETAIL_FIELD_SPECS, **BODY_FIELD_SPECS}.items() for value in spec["invalid"]],
)
def test_optional_error_field_rejects_wrong_type_or_format(name: str, value: Any) -> None:
    assert not _is_valid_error(_with_field(name, value)), (name, value)


@pytest.mark.parametrize("name", ALL_OPTIONAL)
def test_optional_error_field_null_follows_contract(name: str) -> None:
    spec = DETAIL_FIELD_SPECS.get(name) or BODY_FIELD_SPECS[name]
    # null được nhận đúng ở transaction_id và sequence. Các trường còn lại trả lỗi schema.
    assert _is_valid_error(_with_field(name, None)) is spec["null_ok"], name


def test_error_detail_keeps_the_contract_fields_that_may_be_null() -> None:
    schema = _lookup_runtime("#/components/schemas/ErrorDetail")
    nullable = {name for name, prop in schema["properties"].items() if any(b.get("type") == "null" for b in prop.get("anyOf", []))}
    assert nullable == {"transaction_id", "sequence"}


@pytest.mark.parametrize("op_id", sorted(T08_OPERATIONS))
def test_runtime_tags_match_contract(op_id: str) -> None:
    _, _, contract_op = operation(op_id)
    _, _, runtime_op = runtime_operation(op_id)
    assert runtime_op.get("tags") == contract_op.get("tags"), op_id


# ----------------------------------------------------------------- phần 2: PostgreSQL, phản hồi thật
@pytest.fixture
def seeded(pg_schema: tuple[Engine, str], db_session: Session) -> Iterator[None]:
    upsert_assets(db_session, load_seed_file(CATALOG))
    db_session.commit()
    yield


@pytest.fixture
def client_a(new_client: Callable[..., TestClient], seeded: None) -> tuple[TestClient, str]:
    client = new_client()
    token = register_and_login(client, EMAIL_A, PASSWORD_A)
    return client, token


@pytest.fixture
def portfolio(client_a: tuple[TestClient, str]) -> str:
    client, token = client_a
    created = client.post("/api/v1/portfolios", json={"name": "Danh mục đối chiếu", "base_currency": "USD"}, headers=csrf_headers(token))
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


def _path(portfolio_id: str, suffix: str = "") -> str:
    return f"/api/v1/portfolios/{portfolio_id}{suffix}"


def _deposit(client: TestClient, pid: str, token: str, day: str, amount: str, key: str | None = None) -> Any:
    headers = csrf_headers(token)
    if key is not None:
        headers["Idempotency-Key"] = key
    body = {"type": "deposit", "trade_date": day, "amount": amount}
    return client.post(_path(pid, "/transactions"), json=body, headers=headers)


@pytest.mark.postgres
def test_anonymous_requests_match_runtime_401(new_client: Callable[..., TestClient], seeded: None) -> None:
    anonymous = new_client()
    assert_matches_runtime("listAssets", 401, anonymous.get("/api/v1/assets"))
    assert_matches_runtime("listTransactions", 401, anonymous.get(_path(MISSING_ID, "/transactions")))
    assert_matches_runtime("getHoldings", 401, anonymous.get(_path(MISSING_ID, "/holdings")))
    body = {"type": "deposit", "trade_date": "2026-10-13", "amount": "1.00"}
    assert_matches_runtime("createTransaction", 401, anonymous.post(_path(MISSING_ID, "/transactions"), json=body))


@pytest.mark.postgres
def test_success_bodies_match_runtime_200_and_201(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    assert_matches_runtime("listAssets", 200, client.get("/api/v1/assets"))

    created = _deposit(client, portfolio, token, "2026-10-13", "1000.00")
    assert created.status_code == 201
    assert_matches_runtime("createTransaction", 201, created)
    assert "Idempotent-Replayed" not in created.headers

    assert_matches_runtime("listTransactions", 200, client.get(_path(portfolio, "/transactions")))
    assert_matches_runtime("getHoldings", 200, client.get(_path(portfolio, "/holdings")))


@pytest.mark.postgres
def test_replayed_create_matches_runtime_201_with_header(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    first = _deposit(client, portfolio, token, "2026-10-13", "10.00", key="khoa-doi-chieu-01")
    replay = _deposit(client, portfolio, token, "2026-10-13", "10.00", key="khoa-doi-chieu-01")
    assert replay.status_code == 201
    assert replay.headers["Idempotent-Replayed"] == "true"
    assert_matches_runtime("createTransaction", 201, replay)
    assert first.json() == replay.json()


@pytest.mark.postgres
def test_other_users_portfolio_matches_runtime_404(
    new_client: Callable[..., TestClient], client_a: tuple[TestClient, str], portfolio: str
) -> None:
    client_b = new_client()
    token_b = register_and_login(client_b, EMAIL_B, PASSWORD_B)
    assert_matches_runtime("listTransactions", 404, client_b.get(_path(portfolio, "/transactions")))
    assert_matches_runtime("getHoldings", 404, client_b.get(_path(portfolio, "/holdings")))
    rejected = _deposit(client_b, portfolio, token_b, "2026-10-13", "1.00")
    assert rejected.status_code == 404
    assert_matches_runtime("createTransaction", 404, rejected)


@pytest.mark.postgres
def test_post_without_csrf_matches_runtime_403(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, _ = client_a
    response = client.post(_path(portfolio, "/transactions"), json={"type": "deposit", "trade_date": "2026-10-13", "amount": "1.00"})
    assert response.status_code == 403
    assert_matches_runtime("createTransaction", 403, response)


@pytest.mark.postgres
def test_validation_errors_match_runtime_422(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    assert_matches_runtime("listAssets", 422, client.get("/api/v1/assets", params={"q": "x" * 51}))
    assert_matches_runtime("listTransactions", 422, client.get(_path(portfolio, "/transactions"), params={"limit": 0}))
    assert_matches_runtime("getHoldings", 422, client.get(_path(portfolio, "/holdings"), params={"as_of": "2026-13-45"}))
    bad_buy = client.post(
        _path(portfolio, "/transactions"),
        json={"type": "buy", "trade_date": "2026-10-14", "quantity": "1", "price": "1.00"},
        headers=csrf_headers(token),
    )
    assert bad_buy.status_code == 422
    assert_matches_runtime("createTransaction", 422, bad_buy)


@pytest.mark.postgres
def test_insufficient_cash_and_key_reuse_match_runtime_409(client_a: tuple[TestClient, str], portfolio: str) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "100.00")
    short = client.post(
        _path(portfolio, "/transactions"),
        json={"type": "withdrawal", "trade_date": "2026-10-14", "amount": "130.00"},
        headers=csrf_headers(token),
    )
    assert short.status_code == 409
    assert_matches_runtime("createTransaction", 409, short)

    _deposit(client, portfolio, token, "2026-10-13", "5.00", key="khoa-doi-chieu-02")
    reused = _deposit(client, portfolio, token, "2026-10-13", "6.00", key="khoa-doi-chieu-02")
    assert reused.status_code == 409
    assert_matches_runtime("createTransaction", 409, reused)


@pytest.mark.postgres
def test_backdated_violation_detail_has_transaction_id_matches_runtime_409(
    client_a: tuple[TestClient, str], portfolio: str
) -> None:
    # Rút 600 chèn lùi vào 2026-10-13 làm lệnh mua 2026-10-14 (502 USD) thiếu 102.00.
    # Chi tiết có transaction_id và sequence khác null, trỏ tới giao dịch cũ.
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "1000.00")
    buy = client.post(
        _path(portfolio, "/transactions"),
        json={"type": "buy", "trade_date": "2026-10-14", "symbol": "DEMO", "quantity": "5", "price": "100.00", "fee": "2.00"},
        headers=csrf_headers(token),
    )
    assert buy.status_code == 201, buy.text
    rejected = client.post(
        _path(portfolio, "/transactions"),
        json={"type": "withdrawal", "trade_date": "2026-10-13", "amount": "600.00"},
        headers=csrf_headers(token),
    )
    assert rejected.status_code == 409, rejected.text
    detail = rejected.json()["error"]["details"][0]
    assert detail["transaction_id"] == buy.json()["id"]
    assert detail["sequence"] == buy.json()["sequence"]
    assert detail["shortfall"] == "102.00"
    assert_matches_runtime("createTransaction", 409, rejected)


@pytest.mark.postgres
def test_insufficient_quantity_detail_has_symbol_matches_runtime_409(
    client_a: tuple[TestClient, str], portfolio: str
) -> None:
    client, token = client_a
    _deposit(client, portfolio, token, "2026-10-13", "1000.00")
    buy = client.post(
        _path(portfolio, "/transactions"),
        json={"type": "buy", "trade_date": "2026-10-14", "symbol": "DEMO", "quantity": "5", "price": "100.00"},
        headers=csrf_headers(token),
    )
    assert buy.status_code == 201, buy.text
    rejected = client.post(
        _path(portfolio, "/transactions"),
        json={"type": "sell", "trade_date": "2026-10-15", "symbol": "DEMO", "quantity": "6", "price": "100.00"},
        headers=csrf_headers(token),
    )
    assert rejected.status_code == 409, rejected.text
    detail = rejected.json()["error"]["details"][0]
    assert detail["code"] == "insufficient_quantity"
    assert detail["symbol"] == "DEMO"
    assert detail["shortfall"] == "1"
    assert_matches_runtime("createTransaction", 409, rejected)
