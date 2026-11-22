"""Kiểm tự động hồ sơ T22 (SRS v2, wireframe v2, ma trận trường UI ↔ API).

Chạy: python docs/tv1/v2/kiem-tra/check_t22.py [--case-json-only]

Kiểm:
- SRS có đủ 08 use case (UC-V2-01…08) và nhắc đủ 21 màn hình.
- Wireframe có bảng 21 màn hình SCR-V2-01…21, đủ 4 nhóm trạng thái, câu miễn trừ AI nguyên văn ≥ 4 vị trí,
  hạn mức 20 lượt/ngày.
- Ma trận: mỗi dòng đủ 9 cột, ID dạng MT-xx-nn, màn hình tồn tại, endpoint E# có trong danh mục, mọi endpoint
  trong danh mục có trong khung Ke_hoach_v2/03 (trừ điểm mở E33 đã ghi), dòng "chờ" phải có nhãn T23/T24.
- Ca thiếu dữ liệu JSON hợp lệ và đúng kỳ vọng (MDD null + missing_prices, cash_weight = 0 hợp lệ).

Không đụng mạng, không cần thư viện ngoài. Mã thoát 0 = PASS.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DOCS = ROOT / "docs" / "tv1" / "v2"
PLAN03 = ROOT / "Ke_hoach_v2" / "03_Hop_dong_API_v2.md"

# Windows console mặc định cp1258 không in được đủ chữ Việt; ép UTF-8 cho stdout.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SRS = DOCS / "srs-luong-nguoi-dung-v2.md"
WIRE = DOCS / "wireframe-v2.md"
MATRIX = DOCS / "ma-tran-truong-ui-api.md"
CASE = DOCS / "kiem-tra" / "ca-thieu-du-lieu-risk.json"

DISCLAIMER = (
    "Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, "
    "không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. "
    "Hãy kiểm tra lại trước khi ra quyết định."
)

SCREENS = [f"SCR-V2-{i:02d}" for i in range(1, 22)]
USE_CASES = [f"UC-V2-{i:02d}" for i in range(1, 9)]
KNOWN_GAP_ENDPOINTS = {"E33"}  # endpoint bật/tắt trợ lý chưa có trong khung 03 (ghi ở ma trận mục 3)

failures: list[str] = []
checks = 0


def check(condition: bool, message: str) -> None:
    global checks
    checks += 1
    if condition:
        print(f"PASS  {message}")
    else:
        failures.append(message)
        print(f"FAIL  {message}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def normalize(text: str) -> str:
    text = text.replace(">", " ")
    return re.sub(r"\s+", " ", text).strip()


def row_cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case-json-only", action="store_true", help="chỉ kiểm ca thiếu dữ liệu")
    args = parser.parse_args()

    for path in (SRS, WIRE, MATRIX, CASE, PLAN03):
        check(path.is_file(), f"tồn tại {path.relative_to(ROOT)}")
    if failures:
        print(f"\nKẾT LUẬN: FAIL ({len(failures)} lỗi)")
        return 1

    srs = read(SRS)
    wire = read(WIRE)
    matrix = read(MATRIX)
    plan = read(PLAN03)
    case = json.loads(read(CASE))

    if not args.case_json_only:
        # --- SRS ---
        for uc in USE_CASES:
            check(re.search(rf"^## \d+\. {uc} ", srs, re.M) is not None, f"SRS có mục {uc}")
        missing_screens = [s for s in SCREENS if s not in srs]
        check(not missing_screens, f"SRS nhắc đủ 21 màn hình (thiếu: {missing_screens})")
        check(normalize(DISCLAIMER) in normalize(srs), "SRS có câu miễn trừ AI nguyên văn")
        check("20 lượt" in srs, "SRS nêu hạn mức 20 lượt/người/ngày")

        # --- Wireframe ---
        missing_wf = [s for s in SCREENS if s not in wire]
        check(not missing_wf, f"Wireframe có đủ 21 màn hình (thiếu: {missing_wf})")
        for state in ("đang tải", "rỗng", "lỗi", "thiếu dữ liệu"):
            check(state in wire.lower(), f"Wireframe có trạng thái '{state}'")
        disclaimer_count = normalize(wire).count(normalize(DISCLAIMER))
        check(disclaimer_count >= 4, f"Câu miễn trừ nguyên văn xuất hiện ≥ 4 vị trí (thực tế {disclaimer_count})")
        check("20" in wire and "lượt" in wire, "Wireframe nêu hạn mức lượt AI")
        check(
            all(token in wire for token in ("429", "422", "503")),
            "Wireframe có trạng thái lỗi 429/422/503",
        )
        check("Dữ liệu mô phỏng" in wire and "is_simulated" in wire, "Wireframe nêu nhãn mô phỏng theo is_simulated")

        # --- Ma trận ---
        registry: dict[str, str] = {}
        for line in matrix.splitlines():
            cells = row_cells(line)
            if len(cells) >= 3 and re.fullmatch(r"E\d+", cells[0]):
                registry[cells[0]] = cells[1]
        check(len(registry) >= 33, f"Danh mục endpoint có ≥ 33 mục (thực tế {len(registry)})")

        matrix_rows = []
        for line in matrix.splitlines():
            cells = row_cells(line)
            if cells and re.fullmatch(r"MT-\d{2}-\d{2}", cells[0]):
                matrix_rows.append(cells)
        check(len(matrix_rows) >= 90, f"Ma trận có ≥ 90 dòng trường (thực tế {len(matrix_rows)})")

        bad_shape = [c[0] for c in matrix_rows if len(c) != 9]
        check(not bad_shape, f"Mỗi dòng đủ 9 cột (lỗi: {bad_shape[:5]})")

        covered_screens = set()
        unknown_endpoints = set()
        bad_nullable = []
        bad_status = []
        unlabeled_pending = []
        for cells in matrix_rows:
            rid, endpoint_cell, path_cell, _type, _unit, nullable, display, source, status = cells
            screen_num = rid.split("-")[1]
            covered_screens.add(f"SCR-V2-{screen_num}")
            for ref in re.findall(r"E\d+", endpoint_cell):
                if ref not in registry:
                    unknown_endpoints.add(ref)
            if nullable not in {"Y", "N"}:
                bad_nullable.append(rid)
            if status not in {"v1", "mới", "sửa", "chờ"}:
                bad_status.append((rid, status))
            if status == "chờ" and "chờ T23" not in source and "chờ T24" not in source:
                unlabeled_pending.append(rid)
            if not path_cell:
                bad_shape.append(rid)
        missing_screen_rows = [s for s in SCREENS if s not in covered_screens]
        check(not missing_screen_rows, f"Mỗi màn hình có ≥ 1 dòng trường (thiếu: {missing_screen_rows})")
        check(not unknown_endpoints, f"Mọi endpoint tham chiếu có trong danh mục (thiếu: {sorted(unknown_endpoints)})")
        check(not bad_nullable, f"Cột Nullable chỉ Y/N (lỗi: {bad_nullable[:5]})")
        check(not bad_status, f"Cột TT thuộc {{v1, mới, sửa, chờ}} (lỗi: {bad_status[:5]})")
        check(not unlabeled_pending, f"Dòng 'chờ' có nhãn T23/T24 (thiếu: {unlabeled_pending[:5]})")

        # Endpoint trong danh mục phải có trong khung 03 (trừ điểm mở đã ghi).
        # Khung 03 có viết gộp nhiều đường dẫn trong một ô (ví dụ "`/performance`, `/allocation`, `/risk`"),
        # nên chấp nhận khớp theo đoạn cuối nếu đường dẫn đầy đủ không xuất hiện.
        plan_text = plan
        missing_in_plan = []
        for ref, endpoint_text in sorted(registry.items()):
            if ref in KNOWN_GAP_ENDPOINTS:
                continue
            parts = [p.strip().strip("`") for p in re.split(r"[·|]", endpoint_text)]
            for part in parts:
                m = re.search(r"/(?:[A-Za-z0-9_{}\-]+/)*[A-Za-z0-9_{}\-]+", part)
                if not m:
                    continue
                path = m.group(0)
                tail = "/" + path.rsplit("/", 1)[-1]
                if path not in plan_text and tail not in plan_text:
                    missing_in_plan.append(f"{ref}:{path}")
        check(not missing_in_plan, f"Mọi endpoint có trong khung Ke_hoach_v2/03 (thiếu: {missing_in_plan[:5]})")

    # --- Ca thiếu dữ liệu ---
    check(case.get("case_id") == "T22-MD-01", "Ca thiếu dữ liệu có mã T22-MD-01")
    data = case.get("input", {})
    check(data.get("data_status") == "missing_prices", "Ca có data_status=missing_prices")
    mdd = data.get("metrics", {}).get("max_drawdown", {})
    check(mdd.get("value") is None, "MDD value = null")
    check(mdd.get("status") == "missing_prices", "MDD status=missing_prices")
    cash_weight = data.get("concentration", {}).get("cash_weight", {})
    check(cash_weight.get("value") == "0.00" and cash_weight.get("status") == "ok",
          "Tỷ trọng tiền mặt = 0.00 với status=ok (phân biệt 0 với thiếu)")
    check(data.get("missing_prices_total", 0) >= 1 and data.get("missing_prices"),
          "Có danh sách missing_prices")
    expected = case.get("expected_ui", {})
    check(expected.get("screen") in SCREENS, "Ca trỏ tới màn hình có trong wireframe")
    targets = " ".join(item.get("target", "") for item in expected.get("assertions", []))
    check("MDD" in targets and "tiền mặt" in targets, "Kỳ vọng UI nêu MDD và tỷ trọng tiền mặt")
    check("2026-11-12" in json.dumps(case, ensure_ascii=False), "Ca ghi rõ ngày chốt as_of")
    if not args.case_json_only:
        check("chờ T23" in matrix, "Ma trận có nhãn 'chờ T23' cho điểm chưa chốt")

    print()
    print(f"Đã kiểm {checks} mục · {len(failures)} lỗi")
    if failures:
        for item in failures:
            print(f"  - {item}")
        print("KẾT LUẬN: FAIL")
        return 1
    print("KẾT LUẬN: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
