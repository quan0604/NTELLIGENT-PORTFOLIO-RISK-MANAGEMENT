"""F-02 · kiểm hợp đồng MT-16-04 và các mapping đã duyệt.

Chạy từ backend/:

    uv run --locked --with pyyaml python ../docs/hop-dong/kiem_tra_f02_mt1604.py

Kiểm ở mức hợp đồng/ví dụ:
1. PaperGroup có portfolio_id bắt buộc, mô tả phạm vi người gọi.
2. Tạo nhóm, join nhóm A, join nhóm B, join lặp nhóm A có ID đúng và ổn định.
3. Người ngoài nhóm có ví dụ 404.
4. createPaperOrder B2 150/lô 100 trả 201 rejected, giữ quantity, không fill.
5. uploadImport.id dùng đúng làm batch_id của commitImport.
6. join_code có trong response tạo/tham gia nhóm.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import yaml

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE / "mau" / "v2.json"
OPENAPI = HERE / "openapi.yaml"


def load() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    return (
        yaml.safe_load(OPENAPI.read_text(encoding="utf-8")),
        json.loads(EXAMPLES.read_text(encoding="utf-8"))["examples"],
    )


def find(
    examples: list[dict[str, Any]],
    operation: str,
    *,
    name_contains: str | None = None,
    status: int | None = None,
) -> dict[str, Any]:
    matches = [
        example
        for example in examples
        if example.get("operationId") == operation
        and (name_contains is None or name_contains in example.get("name", ""))
        and (status is None or example.get("status") == status)
    ]
    if len(matches) != 1:
        raise AssertionError(
            f"cần đúng một ví dụ {operation} name~{name_contains!r} status={status}, "
            f"thấy {len(matches)}"
        )
    return matches[0]


def main() -> int:
    doc, examples = load()
    errors: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)

    group_schema = doc["components"]["schemas"]["PaperGroup"]
    check(
        "portfolio_id" in group_schema.get("required", []),
        "PaperGroup.portfolio_id phải required",
    )
    portfolio_description = group_schema["properties"]["portfolio_id"].get("description", "")
    check(
        "người gọi" in portfolio_description,
        "PaperGroup.portfolio_id phải mô tả phạm vi người gọi",
    )
    check(
        "gắn" in portfolio_description and "nhóm" in portfolio_description,
        "PaperGroup.portfolio_id phải mô tả liên kết với group id",
    )
    check(
        "404" in portfolio_description and "quyền sở hữu" in portfolio_description,
        "PaperGroup.portfolio_id phải mô tả quyền sở hữu/404",
    )

    create = find(examples, "createPaperGroup", status=201)
    join_a = find(examples, "joinPaperGroup", name_contains="thành công", status=200)
    join_b = find(examples, "joinPaperGroup", name_contains="nhóm B", status=200)
    join_repeat = find(
        examples, "joinPaperGroup", name_contains="join lặp nhóm A", status=200
    )
    outsider = find(examples, "getPaperLeaderboard", status=404)

    for label, example in (
        ("createPaperGroup", create),
        ("joinPaperGroup A", join_a),
        ("joinPaperGroup B", join_b),
        ("joinPaperGroup lặp A", join_repeat),
    ):
        check(
            bool(example["response"].get("portfolio_id")),
            f"{label}: thiếu response.portfolio_id",
        )
        check(
            example["response"].get("portfolio_id") != example["response"].get("id"),
            f"{label}: portfolio_id không được trùng group id",
        )

    index_a = examples.index(join_a)
    index_b = examples.index(join_b)
    index_repeat = examples.index(join_repeat)
    check(
        index_a < index_b < index_repeat,
        "thứ tự ca phải là join A, join B mới hơn, rồi join lặp A",
    )

    id_a = join_a["response"]["portfolio_id"]
    id_b = join_b["response"]["portfolio_id"]
    check(id_a != id_b, "hai nhóm phải trả hai portfolio_id khác nhau")
    check(
        join_repeat["response"]["portfolio_id"] == id_a,
        "join lặp nhóm A phải trả đúng portfolio_id của A, không lấy danh mục mới hơn của B",
    )
    check(
        join_repeat["response"]["id"] == join_a["response"]["id"],
        "join lặp nhóm A phải trả cùng group id",
    )
    check(
        outsider["response"]["error"]["code"] == "not_found",
        "người ngoài nhóm phải nhận 404 not_found",
    )
    check(
        "portfolio_id" not in outsider["response"],
        "response 404 của người ngoài không được lộ portfolio_id",
    )

    b2 = find(examples, "createPaperOrder", name_contains="B2", status=201)
    b2_response = b2["response"]
    check(b2["request"]["quantity"] == "150", "B2 quantity phải giữ 150")
    check(b2_response["quantity"] == "150", "B2 response quantity phải giữ 150")
    check(b2_response["status"] == "rejected", "B2 phải rejected")
    check(
        b2_response["reject_reason"] == "invalid_lot_size",
        "B2 reject_reason phải invalid_lot_size",
    )
    check(b2_response["fill_session"] is None, "B2 không được có fill_session")
    check(b2_response["fill_price"] is None, "B2 không được có fill_price")
    check(b2_response["transaction_id"] is None, "B2 không được sinh transaction")

    upload = find(examples, "uploadImport", name_contains="thành công", status=202)
    commit = find(examples, "commitImport", name_contains="thành công", status=200)
    check(
        upload["response"]["id"] == commit["tham_so"]["batch_id"] == commit["response"]["batch_id"],
        "uploadImport.id phải khớp batch_id của commitImport",
    )
    check(
        upload["tham_so"]["portfolio_id"] == upload["response"]["portfolio_id"] == commit["tham_so"]["portfolio_id"],
        "uploadImport phải trả đúng portfolio_id của danh mục nhận tệp",
    )
    for label, example in (("createPaperGroup", create), ("joinPaperGroup A", join_a)):
        check(bool(example["response"].get("join_code")), f"{label}: thiếu join_code")

    if errors:
        print(f"F-02 MT-16-04 FAIL ({len(errors)} lỗi):")
        for error in errors:
            print(f" - {error}")
        return 1

    print("F-02 MT-16-04 PASS")
    print(f" - createPaperGroup.portfolio_id={create['response']['portfolio_id']}")
    print(f" - joinPaperGroup A.portfolio_id={id_a}")
    print(f" - joinPaperGroup B.portfolio_id={id_b}")
    print(" - join lặp A giữ nguyên portfolio_id và group id")
    print(" - người ngoài nhóm: 404 not_found, không lộ portfolio_id")
    print(" - B2 150/lô 100: 201 rejected invalid_lot_size, không fill")
    print(" - uploadImport.id khớp commitImport.batch_id")
    print(" - join_code có trong response tạo/tham gia nhóm")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
