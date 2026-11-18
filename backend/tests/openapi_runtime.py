"""Đối chiếu phản hồi thật với /openapi.json của app (runtime), khác tests.contract (đối chiếu với openapi.yaml).

Schema chạy thật được lấy từ chính route app đang phục vụ, nên ca test biết được khi app và tài liệu lệch nhau.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

BASE = "urn:openapi"


@lru_cache(maxsize=1)
def runtime_spec() -> dict[str, Any]:
    """Tải /openapi.json đúng như client nhận được. Không chạy lifespan, nên không cần cấu hình hay DB."""
    from app.main import app

    response = TestClient(app).get("/openapi.json")
    assert response.status_code == 200, response.text
    return response.json()


@lru_cache(maxsize=1)
def _registry() -> Registry:
    return Registry().with_resource(BASE, Resource.from_contents(runtime_spec(), DRAFT202012))


def runtime_operation(op_id: str) -> tuple[str, str, dict[str, Any]]:
    for path, item in runtime_spec()["paths"].items():
        for method, op in item.items():
            if isinstance(op, dict) and op.get("operationId") == op_id:
                return method, path, op
    raise KeyError(op_id)


def runtime_validator(ref: str) -> Draft202012Validator:
    """Validator cho một $ref nội bộ của /openapi.json, ví dụ #/components/schemas/Error."""
    return Draft202012Validator(
        {"$ref": f"{BASE}{ref}"},
        registry=_registry(),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )


def assert_matches_runtime(op_id: str, status: int, response: Any) -> None:
    """Mã HTTP phải được /openapi.json khai báo cho thao tác, và thân phản hồi khớp schema của mã đó."""
    _, _, op = runtime_operation(op_id)
    key = str(status)
    assert key in op["responses"], f"/openapi.json của {op_id} không khai báo mã {status}"
    media = op["responses"][key].get("content", {}).get("application/json")
    if media is None:
        assert not response.content, f"{op_id} {status} không có thân trong /openapi.json nhưng phản hồi có nội dung"
        return
    schema = media["schema"]
    assert "$ref" in schema, f"{op_id} {status}: schema không phải $ref tới components"
    errors = sorted(runtime_validator(schema["$ref"].removeprefix(BASE)).iter_errors(response.json()), key=lambda e: list(e.absolute_path))
    assert not errors, f"{op_id} {status} không khớp /openapi.json: {[e.message for e in errors]}"
