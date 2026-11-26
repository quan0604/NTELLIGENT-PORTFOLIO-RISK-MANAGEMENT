"""Nạp docs/hop-dong/openapi.yaml và kiểm tra phản hồi thật theo schema của đúng mã HTTP."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

CONTRACT_PATH = Path(__file__).resolve().parents[2] / "docs" / "hop-dong" / "openapi.yaml"
BASE = "urn:openapi"


@lru_cache(maxsize=1)
def contract() -> dict[str, Any]:
    return yaml.safe_load(CONTRACT_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _registry() -> Registry:
    return Registry().with_resource(BASE, Resource.from_contents(contract(), DRAFT202012))


def _deref(node: dict[str, Any]) -> dict[str, Any]:
    doc = contract()
    while isinstance(node, dict) and "$ref" in node:
        target: Any = doc
        for part in node["$ref"].removeprefix("#/").split("/"):
            target = target[part.replace("~1", "/").replace("~0", "~")]
        node = target
    return node


def _absolutize_refs(node: Any) -> Any:
    """Thay `#/...` bằng `urn:openapi#/...` trong schema nhúng để dùng được với registry."""
    if isinstance(node, dict):
        return {
            key: (f"{BASE}{value}" if key == "$ref" and isinstance(value, str) and value.startswith("#/") else _absolutize_refs(value))
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [_absolutize_refs(item) for item in node]
    return node


def operation(op_id: str) -> tuple[str, str, dict[str, Any]]:
    for path, item in contract()["paths"].items():
        for method in ("get", "post", "put", "patch", "delete"):
            op = item.get(method)
            if op is not None and op["operationId"] == op_id:
                return method, path, op
    raise KeyError(op_id)


def declared_status_codes(op_id: str) -> set[str]:
    _, _, op = operation(op_id)
    return set(op["responses"])


def assert_matches_contract(op_id: str, status: int, response: Any) -> None:
    """Kiểm tra mã HTTP có trong hợp đồng và thân phản hồi khớp schema của mã đó."""
    _, _, op = operation(op_id)
    key = str(status)
    assert key in op["responses"], f"{op_id} không khai báo mã {status} trong openapi.yaml"
    spec = _deref(op["responses"][key])
    media = spec.get("content", {}).get("application/json")
    if media is None:
        assert response.content in (b"", None) or not response.content, (
            f"{op_id} {status} không có thân nhưng phản hồi có nội dung: {response.text}"
        )
        return
    schema = media["schema"]
    if "$ref" in schema:
        root_schema: dict[str, Any] = {"$ref": f"{BASE}{schema['$ref']}"}
    else:
        # Schema nhúng trực tiếp: đưa mọi $ref nội bộ về tài liệu gốc để registry giải được.
        root_schema = _absolutize_refs(schema)
    validator = Draft202012Validator(
        root_schema,
        registry=_registry(),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    errors = sorted(validator.iter_errors(response.json()), key=lambda e: list(e.absolute_path))
    assert not errors, f"{op_id} {status} không khớp schema: {[e.message for e in errors]}"


def assert_matches_v2_contract(op_id: str, status: int, response: Any) -> None:
    """Kiểm thân theo `x-v2-schema` của mã đó (LĐ-V2-01): schema v2 là một thành phần đã khai báo trong hợp đồng."""
    _, _, op = operation(op_id)
    media = op["responses"][str(status)].get("content", {}).get("application/json", {})
    ref = media.get("x-v2-schema")
    assert ref, f"{op_id} {status} không khai báo x-v2-schema"
    validator = Draft202012Validator(
        {"$ref": f"{BASE}{ref}"},
        registry=_registry(),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    errors = sorted(validator.iter_errors(response.json()), key=lambda e: list(e.absolute_path))
    assert not errors, f"{op_id} {status} không khớp {ref}: {[(list(e.absolute_path), e.message) for e in errors]}"
