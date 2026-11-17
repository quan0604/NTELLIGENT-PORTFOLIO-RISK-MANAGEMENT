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


@pytest.mark.postgres
def test_anonymous_requests_match_runtime_401(new_client: Callable[..., TestClient]) -> None:
    anonymous = new_client()
    assert_matches_runtime("getValuation", 401, anonymous.get(f"/api/v1/portfolios/{MISSING_ID}/valuation"))
    assert_matches_runtime("getPerformance", 401, anonymous.get(f"/api/v1/portfolios/{MISSING_ID}/performance"))
    assert_matches_runtime("getAllocation", 401, anonymous.get(f"/api/v1/portfolios/{MISSING_ID}/allocation?dimension=symbol"))
    assert_matches_runtime("getPriceStatus", 401, anonymous.get("/api/v1/prices/status"))
