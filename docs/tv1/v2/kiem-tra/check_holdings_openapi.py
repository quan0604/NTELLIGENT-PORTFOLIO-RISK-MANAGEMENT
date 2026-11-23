"""Kiểm response Holdings theo schema trong OpenAPI (T23-IMP-3).

Chạy:
    python docs/tv1/v2/kiem-tra/check_holdings_openapi.py \
        --openapi <openapi.yaml> \
        --example docs/tv1/v2/kiem-tra/ca-v2-holdings-thieu-fx-dung.json

Không cần thư viện YAML: đọc trực tiếp các khối schema `Holdings`, `CashByCurrency`, `Position`,
`MissingFx`/inline, `Decimal`, `MoneyOrNull`, `Date` theo thụt lề 4 dấu cách của OpenAPI 3.
Kiểm: trường bắt buộc, kiểu, nullable, enum, pattern Decimal/Money, và mảng con.
Mã thoát 0 = PASS.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DECIMAL = re.compile(r"^-?\d+(\.\d+)?$")
MONEY = re.compile(r"^-?\d+\.\d{2}$")
VND = re.compile(r"^-?\d+$")


def load_schemas(path: Path) -> dict[str, dict]:
    lines = path.read_text(encoding="utf-8").splitlines()
    starts: dict[str, int] = {}
    for index, line in enumerate(lines):
        match = re.match(r"^    ([A-Za-z0-9_]+):\s*$", line)
        if match:
            starts.setdefault(match.group(1), index)
    order = sorted(starts.items(), key=lambda item: item[1])
    schemas: dict[str, dict] = {}
    for position, (name, start) in enumerate(order):
        end = order[position + 1][1] if position + 1 < len(order) else len(lines)
        block = lines[start:end]
        required: list[str] = []
        properties: dict[str, dict] = {}
        in_required = False
        current: str | None = None
        for raw in block[1:]:
            if re.match(r"^      required:\s*$", raw):
                in_required = True
                continue
            if in_required:
                item = re.match(r"^      - ([A-Za-z0-9_]+)\s*$", raw)
                if item:
                    required.append(item.group(1))
                    continue
                in_required = False
            prop = re.match(r"^        ([A-Za-z0-9_]+):\s*$", raw)
            if prop:
                current = prop.group(1)
                properties[current] = {"type": None, "ref": None, "enum": [], "items": None}
                continue
            if current is None:
                continue
            type_line = re.match(r"^          type:\s*(.+)$", raw)
            if type_line:
                value = type_line.group(1).strip()
                if value.startswith("["):
                    properties[current]["type"] = [v.strip().strip("'\"") for v in value.strip("[]").split(",")]
                else:
                    properties[current]["type"] = value
                continue
            ref_line = re.match(r"^          \$ref:\s*'#/components/schemas/([A-Za-z0-9_]+)'", raw)
            if ref_line:
                properties[current]["ref"] = ref_line.group(1)
                continue
            items_line = re.match(r"^            \$ref:\s*'#/components/schemas/([A-Za-z0-9_]+)'", raw)
            if items_line:
                properties[current]["items"] = items_line.group(1)
                continue
            enum_item = re.match(r"^          - ([A-Za-z0-9_]+)\s*$", raw)
            if enum_item and properties[current]["type"] == "string":
                properties[current]["enum"].append(enum_item.group(1))
        schema_type = None
        type_list: list[str] = []
        for raw in block[1:]:
            inline = re.match(r"^      type:\s*(\[.+\])\s*$", raw)
            if inline:
                schema_type = [v.strip().strip(chr(39)).strip(chr(34)) for v in inline.group(1).strip("[]").split(",")]
                break
            scalar = re.match(r"^      type:\s*([A-Za-z]+)\s*$", raw)
            if scalar:
                schema_type = scalar.group(1)
                break
            item = re.match(r"^      - .?([A-Za-z]+).?\s*$", raw)
            if item:
                type_list.append(item.group(1))
        if schema_type is None and type_list:
            schema_type = type_list
        schemas[name] = {"required": required, "properties": properties, "type": schema_type}
    return schemas


def type_of(schemas: dict[str, dict], prop: dict) -> list[str]:
    if prop["ref"]:
        target = schemas.get(prop["ref"], {})
        base = target.get("type") or "object"
        return [base] if isinstance(base, str) else list(base)
    if prop["type"] is None:
        return ["object"]
    return [prop["type"]] if isinstance(prop["type"], str) else list(prop["type"])


def value_matches(kind: str, value, prop: dict) -> bool:
    if value is None:
        return kind == "null"
    if kind == "string":
        return isinstance(value, str)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "boolean":
        return isinstance(value, bool)
    if kind == "array":
        return isinstance(value, list)
    if kind == "object":
        return isinstance(value, dict)
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--openapi", required=True)
    parser.add_argument("--example", required=True)
    args = parser.parse_args()
    schemas = load_schemas(Path(args.openapi))
    doc = json.loads(Path(args.example).read_text(encoding="utf-8"))
    payload = doc.get("input") or doc.get("response") or doc

    failures: list[str] = []
    checks = 0

    def check(condition: bool, message: str) -> None:
        nonlocal checks
        checks += 1
        if condition:
            print(f"PASS  {message}")
        else:
            failures.append(message)
            print(f"FAIL  {message}")

    check("Holdings" in schemas, "OpenAPI có schema Holdings")
    schema = schemas["Holdings"]
    for name in schema["required"]:
        check(name in payload, f"Holdings có trường bắt buộc '{name}'")
    for name, prop in schema["properties"].items():
        if name not in payload:
            continue
        value = payload[name]
        kinds = type_of(schemas, prop)
        nullable_money = value is None and prop.get("ref") in {"MoneyOrNull", "MoneyV2OrNull"}
        check(
            nullable_money or any(value_matches(kind, value, prop) for kind in kinds),
            f"Holdings.{name} đúng kiểu {'/'.join(kinds)} (thực tế {type(value).__name__})",
        )
        if prop["enum"]:
            check(value in prop["enum"], f"Holdings.{name} thuộc enum {prop['enum']}")
        if prop["ref"] == "Decimal" and value is not None:
            check(isinstance(value, str) and bool(DECIMAL.match(value)), f"Holdings.{name} khớp pattern Decimal")
        if prop["ref"] in {"MoneyOrNull", "MoneyV2OrNull", "Money", "MoneyV2"} and value is not None:
            check(
                isinstance(value, str) and bool(MONEY.match(value) or VND.match(value)),
                f"Holdings.{name} khớp Money (USD 2dp) hoặc VNDMoney (0dp)",
            )

    for entry in payload.get("cash_by_currency") or []:
        cash_schema = schemas.get("CashByCurrency", {})
        for name in cash_schema.get("required", []):
            check(name in entry, f"cash_by_currency[] có '{name}'")
        prop = cash_schema.get("properties", {}).get("amount", {})
        check(
            entry.get("amount") is None or (isinstance(entry.get("amount"), str) and bool(DECIMAL.match(entry["amount"]))),
            "cash_by_currency[].amount khớp Decimal",
        )
        if "amount_base" in entry and entry["amount_base"] is not None:
            check(
                isinstance(entry["amount_base"], str) and bool(MONEY.match(entry["amount_base"]) or VND.match(entry["amount_base"])),
                "cash_by_currency[].amount_base khớp Money hoặc VNDMoney",
            )

    for pos in payload.get("positions") or []:
        for name in schemas.get("Position", {}).get("required", []):
            check(name in pos, f"positions[] có '{name}'")
    for item in payload.get("missing_fx") or []:
        check(all(key in item for key in ("base", "quote", "date")), "missing_fx[] có base/quote/date")

    print()
    print(f"Đã kiểm {checks} mục · {len(failures)} lỗi")
    print("KẾT LUẬN: PASS" if not failures else "KẾT LUẬN: FAIL")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
