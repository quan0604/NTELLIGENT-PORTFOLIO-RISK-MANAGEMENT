"""Đối chiếu /openapi.json (runtime) với docs/hop-dong/openapi.yaml cho bốn thao tác T11.

Phần đầu không cần PostgreSQL: mã HTTP, đường dẫn, tham số, tags. Phần sau (postgres) gửi yêu cầu thật và đối chiếu
thân lỗi với schema Error của /openapi.json.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.contract import contract, operation
from tests.openapi_runtime import assert_matches_runtime, runtime_operation, runtime_spec

T11_OPERATIONS: dict[str, tuple[str, str, set[str]]] = {
    "getValuation": ("get", "/api/v1/portfolios/{portfolio_id}/valuation", {"200", "401", "404", "422"}),
    "getPerformance": ("get", "/api/v1/portfolios/{portfolio_id}/performance", {"200", "401", "404", "422"}),
    "getAllocation": ("get", "/api/v1/portfolios/{portfolio_id}/allocation", {"200", "401", "404", "422"}),
    "getPriceStatus": ("get", "/api/v1/prices/status", {"200", "401"}),
    "adminStartPriceSync": ("post", "/api/v1/admin/price-sync", {"202", "401", "403", "409", "422", "503"}),
    "adminListPriceSyncRuns": ("get", "/api/v1/admin/price-sync-runs", {"200", "401", "403", "422"}),
}
MISSING_ID = "00000000-0000-4000-8000-000000000000"


def _params(op: dict[str, Any], item: dict[str, Any], *, resolve: bool) -> set[tuple[str, str, bool]]:
    found: set[tuple[str, str, bool]] = set()
    for param in [*item.get("parameters", []), *op.get("parameters", [])]:
        if "$ref" in param and resolve:
            ref = param["$ref"].removeprefix("#/components/parameters/")
            param = contract()["components"]["parameters"][ref]
        if param.get("x-status") == "planned":
            # Tham số hợp đồng v2 chưa triển khai runtime v1 (ví dụ calendar/primary_exchange).
            continue
        found.add((param["name"], param["in"], bool(param.get("required", False))))
    return found


@pytest.mark.parametrize("op_id", sorted(T11_OPERATIONS))
def test_contract_declares_the_agreed_t11_status_codes(op_id: str) -> None:
    _, _, expected = T11_OPERATIONS[op_id]
    _, _, op = operation(op_id)
    assert set(op["responses"]) == expected, op_id


@pytest.mark.parametrize("op_id", sorted(T11_OPERATIONS))
def test_runtime_path_and_method_match_contract(op_id: str) -> None:
    method, path, _ = operation(op_id)
    runtime_method, runtime_path, _ = runtime_operation(op_id)
    assert (runtime_method, runtime_path) == (method, path)


@pytest.mark.parametrize("op_id", sorted(T11_OPERATIONS))
def test_runtime_status_codes_match_contract(op_id: str) -> None:
    _, _, contract_op = operation(op_id)
    _, _, runtime_op = runtime_operation(op_id)
    assert set(runtime_op["responses"]) == set(contract_op["responses"]), op_id


@pytest.mark.parametrize("op_id", sorted(T11_OPERATIONS))
def test_runtime_parameters_match_contract(op_id: str) -> None:
    _, path, contract_op = operation(op_id)
    _, _, runtime_op = runtime_operation(op_id)
    contract_item = contract()["paths"][path]
    runtime_item = runtime_spec()["paths"][path]
    contract_names = {(name, where) for name, where, _ in _params(contract_op, contract_item, resolve=True)}
    runtime_names = {(name, where) for name, where, _ in _params(runtime_op, runtime_item, resolve=False)}
    assert runtime_names == contract_names, op_id


@pytest.mark.parametrize("op_id", sorted(T11_OPERATIONS))
def test_runtime_required_query_parameters_match_contract(op_id: str) -> None:
    _, path, contract_op = operation(op_id)
    _, _, runtime_op = runtime_operation(op_id)
    contract_item = contract()["paths"][path]
    runtime_item = runtime_spec()["paths"][path]
    required_contract = {(n, w) for n, w, req in _params(contract_op, contract_item, resolve=True) if req}
    required_runtime = {(n, w) for n, w, req in _params(runtime_op, runtime_item, resolve=False) if req}
    assert required_runtime == required_contract, op_id


@pytest.mark.parametrize("op_id", sorted(T11_OPERATIONS))
def test_runtime_tags_match_contract(op_id: str) -> None:
    _, _, contract_op = operation(op_id)
    _, _, runtime_op = runtime_operation(op_id)
    assert runtime_op.get("tags") == contract_op.get("tags"), op_id


AS_OF_OPERATIONS = ("getValuation", "getPerformance", "getAllocation")


def _runtime_as_of(op_id: str) -> dict[str, Any]:
    _, _, op = runtime_operation(op_id)
    matches = [p for p in op.get("parameters", []) if p.get("name") == "as_of"]
    assert len(matches) == 1, f"{op_id}: cần đúng một tham số as_of trong /openapi.json"
    return matches[0]


@pytest.mark.parametrize("op_id", AS_OF_OPERATIONS)
def test_as_of_references_the_shared_contract_parameter(op_id: str) -> None:
    _, _, contract_op = operation(op_id)
    assert {"$ref": "#/components/parameters/AsOf"} in contract_op["parameters"], op_id


@pytest.mark.parametrize("op_id", AS_OF_OPERATIONS)
def test_as_of_is_optional_query_parameter(op_id: str) -> None:
    contract_param = contract()["components"]["parameters"]["AsOf"]
    runtime_param = _runtime_as_of(op_id)
    assert runtime_param["in"] == "query", op_id
    assert contract_param["required"] is False
    assert runtime_param.get("required", False) is False, op_id


@pytest.mark.parametrize("op_id", AS_OF_OPERATIONS)
def test_as_of_schema_is_date_string_with_contract_pattern(op_id: str) -> None:
    contract_schema = contract()["components"]["parameters"]["AsOf"]["schema"]
    schema = _runtime_as_of(op_id)["schema"]
    # Không được là anyOf với null: /openapi.json phải khai báo đúng kiểu chuỗi của hợp đồng.
    assert "anyOf" not in schema and "oneOf" not in schema, op_id
    assert schema.get("type") == contract_schema["type"] == "string", op_id
    assert schema.get("format") == contract_schema["format"] == "date", op_id
    assert schema.get("pattern") == contract_schema["pattern"], op_id


def test_holdings_as_of_schema_equals_the_contract_parameter() -> None:
    """getHoldings dùng HoldingsAsOf của hợp đồng: /openapi.json phải công bố đúng {type: string, format: date}.

    Không anyOf với null, không pattern (hợp đồng không có pattern cho HoldingsAsOf), tham số không bắt buộc.
    Bỏ qua `title`: FastAPI tự sinh "As Of" từ tên tham số; hợp đồng không khai báo title.
    """
    _, _, contract_op = operation("getHoldings")
    assert {"$ref": "#/components/parameters/HoldingsAsOf"} in contract_op["parameters"]
    contract_param = contract()["components"]["parameters"]["HoldingsAsOf"]
    assert contract_param["required"] is False
    assert contract_param["schema"] == {"type": "string", "format": "date"}

    _, _, runtime_op = runtime_operation("getHoldings")
    matches = [p for p in runtime_op.get("parameters", []) if p.get("name") == "as_of"]
    assert len(matches) == 1, "getHoldings: cần đúng một tham số as_of trong /openapi.json"
    assert matches[0]["in"] == "query"
    assert matches[0].get("required", False) is False
    runtime_schema = {k: v for k, v in matches[0]["schema"].items() if k != "title"}
    assert "anyOf" not in matches[0]["schema"] and "oneOf" not in matches[0]["schema"]
    assert runtime_schema == contract_param["schema"]


@pytest.mark.postgres
def test_anonymous_requests_match_runtime_401(new_client: Callable[..., TestClient]) -> None:
    anonymous = new_client()
    assert_matches_runtime("getValuation", 401, anonymous.get(f"/api/v1/portfolios/{MISSING_ID}/valuation"))
    assert_matches_runtime("getPerformance", 401, anonymous.get(f"/api/v1/portfolios/{MISSING_ID}/performance"))
    assert_matches_runtime("getAllocation", 401, anonymous.get(f"/api/v1/portfolios/{MISSING_ID}/allocation?dimension=symbol"))
    assert_matches_runtime("getPriceStatus", 401, anonymous.get("/api/v1/prices/status"))
