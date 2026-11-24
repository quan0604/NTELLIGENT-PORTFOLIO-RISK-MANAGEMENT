"""Kiểm tự động hồ sơ T22 (SRS v2, wireframe v2, ma trận trường UI ↔ API).

Chạy:
    python docs/tv1/v2/kiem-tra/check_t22.py
    python docs/tv1/v2/kiem-tra/check_t22.py --case-file docs/tv1/v2/kiem-tra/ca-thieu-du-lieu-risk.json
    python docs/tv1/v2/kiem-tra/check_t22.py --case-file docs/tv1/v2/kiem-tra/ca-sai-mau.json   # phải FAIL

- Đọc đúng tệp JSON được chỉ định trong lệnh (mặc định ca T22-MD-01).
- Kiểm SRS (8 use case, đủ màn hình, miễn trừ, hạn mức), wireframe (21 màn hình, trạng thái, hợp đồng cash),
  ma trận (9 cột/dòng, endpoint ⊂ khung 03, dòng "chờ" có nguồn dạng "chờ T23/T24 · <artifact>").
- Kiểm ca thiếu dữ liệu: null phải kèm trạng thái/lý do; 0 hợp lệ vẫn là 0 (không lẫn với thiếu).
Mã thoát 0 = PASS. Không dùng mạng, không cần thư viện ngoài.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DOCS = ROOT / "docs" / "tv1" / "v2"
PLAN03 = ROOT / "Ke_hoach_v2" / "03_Hop_dong_API_v2.md"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SRS = DOCS / "srs-luong-nguoi-dung-v2.md"
WIRE = DOCS / "wireframe-v2.md"
MATRIX = DOCS / "ma-tran-truong-ui-api.md"
DEFAULT_CASE = DOCS / "kiem-tra" / "ca-thieu-du-lieu-risk.json"

DISCLAIMER = (
    "Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, "
    "không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. "
    "Hãy kiểm tra lại trước khi ra quyết định."
)
MISSING_STATUSES = {"missing_prices", "missing_fx", "insufficient_data", "no_data", "no_nav_baseline"}
SCREENS = [f"SCR-V2-{i:02d}" for i in range(1, 22)]
USE_CASES = [f"UC-V2-{i:02d}" for i in range(1, 9)]
KNOWN_GAP_ENDPOINTS = {"E33"}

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


def metric_block(payload: dict, name: str) -> dict:
    return (payload.get("metrics") or {}).get(name) or {}


DECIMAL_RE = re.compile(r"^-?\d+(\.\d+)?$")
PERCENT_2 = Decimal("0.01")
# T23 c0cb28b mau/v2.json · T24 86d91de answers_v2.json (FX-5 main)
ALPHA_FX5 = "0.00504000"


def format_percent_2(raw: str | None) -> str | None:
    """Đổi tỷ lệ thô sang % 2 lẻ kiểu Việt, làm tròn một lần (B5/T24 oracle.pct)."""
    if raw is None:
        return None
    value = (Decimal(raw) * 100).quantize(PERCENT_2, rounding=ROUND_HALF_UP)
    return format(value, "f").replace(".", ",") + "%"


def ui_sample_rows(sample: list | None) -> list | None:
    """UI chỉ vẽ 20 dòng đầu; None là sai hợp đồng (không có mảng)."""
    return None if sample is None else sample[:20]


def check_holdings_case(payload: dict) -> None:
    """Kiểm response theo schema Holdings (T23 485c160): cash chuỗi Decimal, cash_by_currency, missing_fx."""
    for key in ("portfolio_id", "currency", "as_of", "cash", "realized_pnl", "positions"):
        check(key in payload, f"Holdings có trường bắt buộc '{key}'")
    check(
        isinstance(payload.get("cash"), str) and bool(DECIMAL_RE.match(payload.get("cash", ""))),
        "Holdings.cash là chuỗi Decimal (client v1 đọc được)",
    )
    cash_by = payload.get("cash_by_currency")
    check(isinstance(cash_by, list), "cash_by_currency là mảng")
    null_amount_base = []
    for entry in cash_by or []:
        check(entry.get("currency") in {"USD", "VND"}, "cash_by_currency[].currency ∈ {USD, VND}")
        check(
            isinstance(entry.get("amount"), str) and bool(DECIMAL_RE.match(entry.get("amount", ""))),
            "cash_by_currency[].amount là chuỗi Decimal",
        )
        if entry.get("amount_base") is None:
            null_amount_base.append(entry.get("currency"))
    total = payload.get("cash_total_base")
    status = payload.get("data_status")
    if status == "missing_fx":
        check(total is None, "thiếu FX: cash_total_base phải là null (hiển thị “—”), không thay bằng 0")
    else:
        check(
            isinstance(total, str) and bool(DECIMAL_RE.match(total)),
            "cash_total_base là chuỗi Decimal khi không thiếu FX",
        )
    missing = payload.get("missing_fx") or []
    positions = payload.get("positions") or []
    null_fx_rate = [pos for pos in positions if pos.get("fx_rate") is None]
    if null_amount_base or null_fx_rate:
        check(status == "missing_fx", "có giá trị quy đổi null → data_status = missing_fx")
        check(bool(missing), "có giá trị quy đổi null → missing_fx[] không rỗng")
    if status == "missing_fx":
        check(bool(missing), "data_status = missing_fx phải kèm missing_fx[]")
    for item in missing:
        check(all(key in item for key in ("base", "quote", "date")), "missing_fx[] có base/quote/date")
    if positions:
        first = positions[0]
        check("market_value_base" in first, "positions[] có market_value_base")
        check("unrealized_price_gain_base" in first and "unrealized_fx_gain_base" in first,
              "positions[] tách lãi do giá và lãi do tỷ giá")


def check_case(path: Path) -> dict:
    """Đọc và kiểm tệp ca; tự nhận dạng Risk (metrics) hoặc Holdings (cash_by_currency)."""
    try:
        shown = path.relative_to(ROOT)
    except ValueError:
        shown = path  # tệp ngoài checkout vẫn hợp lệ
    check(path.is_file(), f"tệp ca tồn tại: {shown}")
    if not path.is_file():
        return {}
    doc = json.loads(read(path))
    payload = doc.get("input") or doc.get("response") or doc
    check(isinstance(payload, dict) and payload, "ca có object dữ liệu (input hoặc response)")
    if not isinstance(payload, dict):
        return doc

    kind = "risk" if isinstance(payload.get("metrics"), dict) else (
        "holdings" if "cash_by_currency" in payload or "positions" in payload else "unknown"
    )
    check(kind in {"risk", "holdings"}, f"nhận dạng được loại ca (risk/holdings), thực tế {kind}")

    if kind == "risk":
        data_status = payload.get("data_status")
        mdd = metric_block(payload, "max_drawdown")
        missing = payload.get("missing_prices") or []
        missing_total = payload.get("missing_prices_total", 0)
        cash_weight = (payload.get("concentration") or {}).get("cash_weight") or {}
        if mdd.get("value") is None:
            check(
                mdd.get("status") in MISSING_STATUSES and isinstance(mdd.get("reason"), str) and mdd.get("reason").strip() != "",
                "MDD null phải kèm status thiếu dữ liệu và reason có nội dung",
            )
        else:
            check(mdd.get("status") == "ok", "MDD có giá trị thì status=ok")
        if missing or (data_status or "").startswith("missing_"):
            check(data_status in MISSING_STATUSES, f"data_status nhận trạng thái thiếu dữ liệu (thực tế {data_status})")
        check(int(missing_total) == len(missing), "missing_prices_total khớp số phần tử missing_prices")
        if cash_weight:
            if cash_weight.get("value") is None:
                check(
                    cash_weight.get("status") in MISSING_STATUSES
                    and isinstance(cash_weight.get("reason"), str)
                    and cash_weight.get("reason").strip() != "",
                    "tỷ trọng tiền mặt null phải kèm trạng thái thiếu và reason có nội dung",
                )
            else:
                check(cash_weight.get("status") == "ok", "tỷ trọng tiền mặt có giá trị phải status=ok")
                check(cash_weight.get("value") == "0.00", "ca kiểm giá trị 0 hợp lệ của tỷ trọng tiền mặt")
    else:
        check_holdings_case(payload)

    expected = doc.get("expected_ui") or {}
    if expected:
        check(expected.get("screen") in SCREENS, "ca trỏ tới màn hình có trong wireframe")
        targets = " ".join(item.get("target", "") for item in expected.get("assertions", []))
        check("MDD" in targets or "số dư" in targets or "giá trị quy đổi" in targets or "tổng" in targets,
              "kỳ vọng UI nêu điểm kiểm chính (MDD / số dư / quy đổi)")
    check(json.dumps(doc, ensure_ascii=False).find("as_of") >= 0, "ca có trường as_of")
    return doc


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case-file", default=str(DEFAULT_CASE), help="tệp JSON ca thiếu dữ liệu cần kiểm")
    parser.add_argument("--case-json-only", action="store_true", help="chỉ kiểm ca")
    parser.add_argument("--docs-only", action="store_true", help="chỉ kiểm tài liệu")
    args = parser.parse_args()
    case_path = Path(args.case_file)
    if not case_path.is_absolute():
        case_path = (ROOT / case_path).resolve()

    for path in (SRS, WIRE, MATRIX, PLAN03):
        check(path.is_file(), f"tồn tại {path.relative_to(ROOT)}")

    srs = read(SRS) if SRS.is_file() else ""
    wire = read(WIRE) if WIRE.is_file() else ""
    matrix = read(MATRIX) if MATRIX.is_file() else ""
    plan = read(PLAN03) if PLAN03.is_file() else ""

    if not args.case_json_only:
        for uc in USE_CASES:
            check(re.search(rf"^## \d+\. {uc} ", srs, re.M) is not None, f"SRS có mục {uc}")
        check("### 1.1 Tương thích" in srs, "SRS có mục 1.1 tương thích holdings.cash")
        check("cash_by_currency" in srs and "Decimal" in srs, "SRS nêu hợp đồng cash Decimal + cash_by_currency")
        check("tỷ lệ năm" in srs and "×100 đúng một lần" in srs,
              "SRS nêu alpha là tỷ lệ năm và quy tắc ×100 đúng một lần")
        check(format_percent_2(ALPHA_FX5) in srs and format_percent_2("0") in srs and "alpha_status" in srs,
              "SRS nêu alpha 2 lẻ (0,50%/0,00%) và nhãn theo alpha_status")
        check("sample[]" in srs and "không nullable" in srs and "[]" in srs,
              "SRS nêu sample[] bắt buộc, không nullable, [] hợp lệ")
        missing_screens = [s for s in SCREENS if s not in srs]
        check(not missing_screens, f"SRS nhắc đủ 21 màn hình (thiếu: {missing_screens})")
        check(normalize(DISCLAIMER) in normalize(srs), "SRS có câu miễn trừ AI nguyên văn")

        missing_wf = [s for s in SCREENS if s not in wire]
        check(not missing_wf, f"Wireframe có đủ 21 màn hình (thiếu: {missing_wf})")
        for state in ("đang tải", "rỗng", "lỗi", "thiếu dữ liệu"):
            check(state in wire.lower(), f"Wireframe có trạng thái '{state}'")
        disclaimer_count = normalize(wire).count(normalize(DISCLAIMER))
        check(disclaimer_count >= 4, f"Câu miễn trừ nguyên văn xuất hiện ≥ 4 vị trí (thực tế {disclaimer_count})")
        check("20" in wire and "lượt" in wire, "Wireframe nêu hạn mức lượt AI")
        check(all(token in wire for token in ("429", "422", "503")), "Wireframe có trạng thái lỗi 429/422/503")
        check("Dữ liệu mô phỏng" in wire and "is_simulated" in wire, "Wireframe nêu nhãn mô phỏng theo is_simulated")
        check("cash_by_currency" in wire and "client v1" in wire, "Wireframe nêu hợp đồng cash cho client v1")
        check("×100 đúng một lần" in wire and format_percent_2(ALPHA_FX5) in wire,
              "Wireframe nêu quy tắc alpha ×100 đúng một lần và ca 0,50%")
        check("sample[]" in wire and "không nullable" in wire,
              "Wireframe nêu sample[] bắt buộc, không nullable")
        check(
            not any(x in srs + wire + matrix for x in ("0,504", "0,000%")),
            "Không còn ví dụ alpha 3 lẻ (0,504/0,000%) trong SRS/wireframe/ma trận",
        )

        check(format_percent_2(ALPHA_FX5) == "0,50%", "Số học: FX-5 0.00504000 → 0,50% (2 lẻ, HALF_UP)")
        check(format_percent_2("0") == "0,00%", "Số học: alpha 0 → 0,00% (0 hợp lệ)")
        check(format_percent_2(None) is None, "Số học: alpha null → không sinh chuỗi %")
        check(format_percent_2("0.03549648") == "3,55%", "Số học: FX-5 TE 0.03549648 → 3,55%")
        check(format_percent_2("-0.00003996") == "-0,00%", "Số học: FX-5 excess -0.00003996 → -0,00%")
        check(
            ui_sample_rows([]) == [] and len(ui_sample_rows([{}] * 25)) == 20 and ui_sample_rows(None) is None,
            "UI sample[]: [] rỗng, 25 phần tử cắt còn 20, null là sai hợp đồng",
        )

        registry: dict[str, str] = {}
        for line in matrix.splitlines():
            cells = row_cells(line)
            if len(cells) >= 3 and re.fullmatch(r"E\d+", cells[0]):
                registry[cells[0]] = cells[1]
        check(len(registry) >= 33, f"Danh mục endpoint có ≥ 33 mục (thực tế {len(registry)})")

        matrix_body = matrix.split("## 3. Hàng ưu tiên")[0]
        matrix_rows = [row_cells(line) for line in matrix_body.splitlines() if row_cells(line) and re.fullmatch(r"MT-\d{2}-\d{2}", row_cells(line)[0])]
        check(len(matrix_rows) >= 140, f"Ma trận có ≥ 140 dòng trường (thực tế {len(matrix_rows)})")

        bad_shape = [c[0] for c in matrix_rows if len(c) != 9]
        check(not bad_shape, f"Mỗi dòng đủ 9 cột (lỗi: {bad_shape[:5]})")

        covered_screens, unknown_endpoints, bad_nullable, bad_status = set(), set(), [], []
        unlabeled_pending, pending_no_artifact, bad_reconciled, bad_partial = [], [], [], []
        for cells in matrix_rows:
            rid, endpoint_cell, path_cell, _type, _unit, nullable, _display, source, status = cells
            covered_screens.add(f"SCR-V2-{rid.split('-')[1]}")
            for ref in re.findall(r"E\d+", endpoint_cell):
                if ref not in registry:
                    unknown_endpoints.add(ref)
            if nullable not in {"Y", "N"}:
                bad_nullable.append(rid)
            if status not in {"v1", "mới", "sửa", "chờ", "khớp sơ bộ", "đã khớp"}:
                bad_status.append((rid, status))
            if status == "chờ":
                if "chờ T23" not in source and "chờ T24" not in source:
                    unlabeled_pending.append(rid)
                elif re.search(r"chờ T2[34]( [0-9a-f]{7,40})? · .{3,}", source) is None:
                    pending_no_artifact.append(rid)
            if status == "đã khớp" and (
                "chờ" in source or "sơ bộ" in source or ("T23" not in source and "T24" not in source)
            ):
                bad_reconciled.append(rid)
            if status == "khớp sơ bộ" and (
                re.search(r"T2[34] [0-9a-f]{7,40}", source) is None or "sơ bộ" not in source
            ):
                bad_partial.append(rid)
            if not path_cell:
                bad_shape.append(rid)
        missing_screen_rows = [s for s in SCREENS if s not in covered_screens]
        check(not missing_screen_rows, f"Mỗi màn hình có ≥ 1 dòng trường (thiếu: {missing_screen_rows})")
        check(not unknown_endpoints, f"Mọi endpoint tham chiếu có trong danh mục (thiếu: {sorted(unknown_endpoints)})")
        check(not bad_nullable, f"Cột Nullable chỉ Y/N (lỗi: {bad_nullable[:5]})")
        check(not bad_status, f"Cột TT thuộc {{v1, mới, sửa, chờ}} (lỗi: {bad_status[:5]})")
        check(not unlabeled_pending, f"Dòng 'chờ' có nhãn T23/T24 (thiếu: {unlabeled_pending[:5]})")
        check(not pending_no_artifact, f"Dòng 'chờ' ghi rõ artifact T23/T24 (thiếu: {pending_no_artifact[:5]})")
        check(not bad_reconciled, f"Dòng 'đã khớp' phải dẫn nguồn T23/T24 đã chốt, không 'chờ'/'sơ bộ' (lỗi: {bad_reconciled[:5]})")
        check(not bad_partial, f"Dòng 'khớp sơ bộ' phải dẫn T23/T24 kèm SHA và ghi 'sơ bộ' (lỗi: {bad_partial[:5]})")

        alpha_row = next((c for c in matrix_rows if c[0] == "MT-05-07"), None)
        sample_row = next((c for c in matrix_rows if c[0] == "MT-08-06"), None)
        mid_row = next((c for c in matrix_rows if c[0] == "MT-12-03"), None)
        check(
            alpha_row is not None and alpha_row[4] == "ratio" and alpha_row[8] == "đã khớp"
            and "×100" in alpha_row[6]
            and format_percent_2(ALPHA_FX5) in alpha_row[6] and format_percent_2("0") in alpha_row[6]
            and "alpha_status" in alpha_row[6]
            and "c0cb28b" in alpha_row[7] and "86d91de" in alpha_row[7],
            "MT-05-07 alpha: 2 lẻ 0,50%/0,00%, nhãn alpha_status, nguồn T23 c0cb28b + T24 86d91de",
        )
        check(
            mid_row is not None and mid_row[8] == "đã khớp"
            and format_percent_2(ALPHA_FX5) in mid_row[6] and "alpha_status" in mid_row[6]
            and "c0cb28b" in mid_row[7],
            "MT-12-03 alpha: 2 lẻ 0,50%, nhãn alpha_status, nguồn làm mới c0cb28b",
        )
        check(
            sample_row is not None and sample_row[5] == "N" and sample_row[8] == "đã khớp"
            and "[]" in sample_row[6] and "UI" in sample_row[6] and "c0cb28b" in sample_row[7],
            "MT-08-06 sample[]: Nullable N, [] hợp lệ, UI giới hạn 20 dòng, nguồn T23 c0cb28b",
        )

        missing_in_plan = []
        for ref, endpoint_text in sorted(registry.items()):
            if ref in KNOWN_GAP_ENDPOINTS:
                continue
            for part in [p.strip().strip("`") for p in re.split(r"[·|]", endpoint_text)]:
                m = re.search(r"/(?:[A-Za-z0-9_{}\-]+/)*[A-Za-z0-9_{}\-]+", part)
                if not m:
                    continue
                path = m.group(0)
                tail = "/" + path.rsplit("/", 1)[-1]
                if path not in plan and tail not in plan:
                    missing_in_plan.append(f"{ref}:{path}")
        check(not missing_in_plan, f"Mọi endpoint có trong khung Ke_hoach_v2/03 (thiếu: {missing_in_plan[:5]})")

        check(matrix.count("| 1 · USD v1 rỗng") >= 1 and matrix.count("| 2 · USD v1 có giao dịch") >= 1
              and matrix.count("| 3 · Đa tiền tệ") >= 1, "Ma trận có đủ 3 ca đối chiếu cash")
        check("## 8. Đối chiếu" in matrix, "Ma trận có mục 8 đối chiếu sơ bộ T23/T24")
        check("86d91de" in matrix and "5b8a9ec" in matrix, "Mục 8/12 dẫn đúng SHA T23 5b8a9ec và T24 86d91de")
        check("order_time" in matrix and "cutoff_rule" in matrix and "14:45" in matrix, "Ma trận có cutoff FX-6")
        check("## 10. Cần Leader chốt" in matrix and "MT-06-04" in matrix and "MT-09-01" in matrix, "Ma trận có mục 10 cần Leader chốt")
        f12_ids = {"MT-01-03", "MT-03-07", "MT-03-18", "MT-09-02", "MT-09-03", "MT-10-01", "MT-11-04", "MT-15-01", "MT-19-03", "MT-19-06", "MT-19-07", "MT-20-01", "MT-20-02", "MT-20-03", "MT-20-04", "MT-20-05", "MT-20-07", "MT-20-09", "MT-20-11", "MT-21-01"}
        not_restored = sorted(c[0] for c in matrix_rows if c[0] in f12_ids and c[8] != "đã khớp")
        check(not not_restored, f"F12-01: 20 dòng đã khớp (lệch: {not_restored})")
        planned = [c[0] for c in matrix_rows if c[0] in {"MT-04-13", "MT-04-14"} and c[8] != "chờ"]
        check(not planned, f"Sàn/Tiền giữ planned v2 (lệch: {planned})")
        coord = DOCS / "kiem-tra" / "t24-10-doi-chieu.md"
        if coord.is_file():
            coord_text = coord.read_text(encoding="utf-8")
            missing = [i for i in ['MT-05-06', 'MT-05-07', 'MT-08-02', 'MT-08-03', 'MT-08-06', 'MT-16-01', 'MT-16-02', 'MT-16-03', 'MT-16-04', 'MT-17-05'] if i not in coord_text]
            check(not missing, f"Bảng đối chiếu 10 dòng T24 đủ mã (thiếu: {missing})")
            check("QAC-6 PASS trên T23 c0cb28b" in matrix and "45411107444" in coord_text, "Ma trận dẫn kết quả QAC-6 và CI đúng head")
        inventory = DOCS / "kiem-tra" / "danh-sach-dong-cho.md"
        if inventory.is_file():
            inv_ids = set(re.findall(r"^\| (MT-\d{2}-\d{2}) \|", inventory.read_text(encoding="utf-8"), re.M))
            pending_ids = {c[0] for c in matrix_rows if c[8] == "chờ"}
            check(inv_ids == pending_ids, f"Danh sách dòng chờ khớp ma trận (lệch: {sorted(inv_ids ^ pending_ids)[:5]})")
        check("afa70aa" in matrix and "52f90f0" in matrix, "Mục 8 dẫn đúng SHA T23/T24 đang dùng")
        check("## 7. Điểm chưa có căn cứ" in matrix and "DO phụ trách" in matrix,
              "Ma trận có mục 7 liệt kê điểm chưa có căn cứ và DO phụ trách")

    if not args.docs_only:
        check_case(case_path)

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
