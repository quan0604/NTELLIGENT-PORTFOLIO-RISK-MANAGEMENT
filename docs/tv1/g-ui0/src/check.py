"""G-UI0 · Kiểm tra độc lập cho gói thiết kế.

Chạy: python docs/tv1/g-ui0/src/check.py
  1. Kiểm tương phản WCAG cho mọi cặp token ở hai chủ đề (ghi kiem-tuong-phan.md).
  2. Kiểm 44/44 tổ hợp nguyên mẫu: tồn tại, đúng chủ đề, đúng cỡ màn, có nhãn rà soát.
  3. Kiểm mục lục và trang thành phần có liên kết tới đúng tệp.
  4. Kiểm không có tài nguyên ngoài (CDN, font từ mạng) để mở offline.
Thoát mã 1 nếu có mục không đạt.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
PROTO = ROOT / "proto"
sys.path.insert(0, str(SRC))

from decimal import Decimal  # noqa: E402

# G-UI0-IMP-14 · bản mirror của parseVi trong _SCRIPT (build.py), quy ước vi-VN (LĐ-UI-08):
# "." là nhóm nghìn (đúng ba chữ số mỗi nhóm), "," là phần thập phân, dp là số chữ số lẻ tối đa của trường.
VI_GROUP = "Dùng dấu phẩy cho phần thập phân, ví dụ 1,5"


def parse_vi(text: str, dp: int, allow_zero: bool = False):
    """Trả (giá trị, None) khi hợp lệ, (None, thông báo) khi sai. Cùng thứ tự kiểm với parseVi."""
    s = text.strip()
    if s == "":
        return None, "trống"
    if s.startswith("-"):
        return None, "âm"
    if not re.fullmatch(r"[0-9.,]+", s):
        return None, "ký tự"
    parts = s.split(",")
    if len(parts) > 2:
        return None, "hai dấu phẩy"
    ip = parts[0]
    dec = parts[1] if len(parts) == 2 else ""
    if "." in ip and not re.fullmatch(r"\d{1,3}(\.\d{3})+", ip):
        return None, VI_GROUP
    if "." in dec:
        return None, VI_GROUP
    digits = ip.replace(".", "")
    if digits == "":
        return None, "thiếu phần nguyên"
    if len(digits) > 12:
        return None, "quá 12 chữ số nguyên"
    if len(parts) == 2 and dec == "":
        return None, "thiếu chữ số lẻ"
    if len(dec) > dp:
        return None, ("số nguyên" if dp == 0 else f"quá {dp} chữ số lẻ")
    value = Decimal(digits + ("." + dec if dec else ""))
    if value == 0 and not allow_zero:
        return None, "bằng 0"
    return value, None


# (chuỗi nhập, giá trị kỳ vọng hoặc None nếu phải báo lỗi, số chữ số lẻ tối đa, cho phép 0)
VI_CASES_QTY = [
    ("1,5", Decimal("1.5"), 6, False), ("1.500", Decimal("1500"), 6, False), ("0,000001", Decimal("0.000001"), 6, False),
    ("0,0000001", None, 6, False), ("1.5", None, 6, False), ("0", None, 6, False), ("-1", None, 6, False),
    ("abc", None, 6, False), ("", None, 6, False), ("1" * 13, None, 6, False),
]
VI_CASES_PRICE_USD = [
    ("1.500", Decimal("1500"), 4, False), ("1.500,00", Decimal("1500"), 4, False), ("1,5", Decimal("1.5"), 4, False),
    ("1,500", Decimal("1.5"), 4, False), ("104.125", Decimal("104125"), 4, False), ("104,125", Decimal("104.125"), 4, False),
    ("1.500.000,25", Decimal("1500000.25"), 4, False), ("1.5", None, 4, False), ("104.12345", None, 4, False),
    ("104,12345", None, 4, False), ("-1", None, 4, False), ("0", None, 4, False),
]
VI_CASES_FX_AMOUNT = [
    ("50,00", Decimal("50"), 2, False), ("50.00", None, 2, False), ("50,001", None, 2, False), ("0,50", Decimal("0.5"), 2, True),
]


def parse_tokens(css_text: str) -> dict[str, dict[str, str]]:
    blocks: dict[str, dict[str, str]] = {}
    for m in re.finditer(r"\[data-theme=\"(\w+)\"\]\s*\{(.*?)\}", css_text, re.S):
        vals = {}
        for k, v in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", m.group(2)):
            vals[k] = v.strip()
        blocks[m.group(1)] = vals
    return blocks


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def ch(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# (tên, màu chữ/nổi, màu nền, ngưỡng tối thiểu, loại)
PAIRS = [
    ("Chữ chính trên nền", "text", "bg", 4.5, "văn bản"),
    ("Chữ chính trên thẻ", "text", "surface", 4.5, "văn bản"),
    ("Chữ chính trên thẻ phụ", "text", "surface-2", 4.5, "văn bản"),
    ("Chữ chính trên hàng tiêu đề bảng", "text", "surface-3", 4.5, "văn bản"),
    ("Chữ phụ trên nền", "text-2", "bg", 4.5, "văn bản"),
    ("Chữ phụ trên thẻ", "text-2", "surface", 4.5, "văn bản"),
    ("Chữ phụ trên thẻ phụ", "text-2", "surface-2", 4.5, "văn bản"),
    ("Chữ mờ trên nền", "text-3", "bg", 4.5, "văn bản"),
    ("Chữ mờ trên thẻ", "text-3", "surface", 4.5, "văn bản"),
    ("Chữ mờ trên thẻ phụ", "text-3", "surface-2", 4.5, "văn bản"),
    ("Liên kết/nhấn trên nền", "accent", "bg", 4.5, "văn bản"),
    ("Liên kết/nhấn trên thẻ", "accent", "surface", 4.5, "văn bản"),
    ("Chữ nút chính", "on-accent", "accent-strong", 4.5, "văn bản"),
    ("Tăng (▲) trên thẻ", "up", "surface", 4.5, "văn bản"),
    ("Tăng (▲) trên thẻ phụ", "up", "surface-2", 4.5, "văn bản"),
    ("Giảm (▼) trên thẻ", "down", "surface", 4.5, "văn bản"),
    ("Giảm (▼) trên thẻ phụ", "down", "surface-2", 4.5, "văn bản"),
    ("Tham chiếu (◆) trên thẻ", "ref", "surface", 4.5, "văn bản"),
    ("Trần (T) trên thẻ", "ceil", "surface", 4.5, "văn bản"),
    ("Sàn (S) trên thẻ", "floor", "surface", 4.5, "văn bản"),
    ("Cảnh báo: chữ trên nền", "warn-text", "warn-bg", 4.5, "văn bản"),
    ("Lỗi: chữ trên nền", "err-text", "err-bg", 4.5, "văn bản"),
    ("Thành công: chữ trên nền", "ok-text", "ok-bg", 4.5, "văn bản"),
    ("Nhãn mô phỏng: chữ trên nền", "sim-text", "sim-bg", 4.5, "văn bản"),
    ("Vòng focus trên nền", "focus", "bg", 3.0, "thành phần UI"),
    ("Vòng focus trên thẻ", "focus", "surface", 3.0, "thành phần UI"),
    ("Viền ô nhập trên thẻ", "line-strong", "surface", 3.0, "thành phần UI"),
    ("Biểu đồ 1 trên thẻ", "chart-1", "surface", 3.0, "đồ họa"),
    ("Biểu đồ 2 trên thẻ", "chart-2", "surface", 3.0, "đồ họa"),
    ("Biểu đồ 3 trên thẻ", "chart-3", "surface", 3.0, "đồ họa"),
    ("Biểu đồ 4 trên thẻ", "chart-4", "surface", 3.0, "đồ họa"),
    ("Biểu đồ 5 trên thẻ", "chart-5", "surface", 3.0, "đồ họa"),
]


def check_contrast(tokens: dict[str, dict[str, str]]) -> tuple[list[str], list[str]]:
    rows = ["| Chủ đề | Cặp | Chữ/nét | Nền | Tỷ lệ | Ngưỡng | Kết quả |", "|---|---|---|---|---:|---:|---|"]
    failures: list[str] = []
    for theme in ("dark", "light"):
        vals = tokens[theme]
        for name, fg_key, bg_key, need, kind in PAIRS:
            fg = vals[f"--{fg_key}"]
            bg = vals[f"--{bg_key}"]
            ratio = contrast(fg, bg)
            ok = ratio >= need
            label = "Đạt" if ok else "Không đạt"
            rows.append(
                f"| {'Tối' if theme == 'dark' else 'Sáng'} | {name} ({kind}) | `{fg}` | `{bg}` | "
                f"{ratio:.2f}:1 | ≥ {need}:1 | {label} |"
            )
            if not ok:
                failures.append(f"{theme}: {name} {ratio:.2f} < {need}")
    return rows, failures


TEXT_TYPES = {"text", "date", "email", "password", "search", "number"}


def check_a11y(text: str) -> list[str]:
    """Kiểm tên truy cập và liên kết tab (F4–F6): mọi ô nhập/combobox có nhãn; tab có tabpanel."""
    issues: list[str] = []
    if text.count("<h1") != 1:
        issues.append(f"số h1 khác 1 (có {text.count('<h1')})")
    label_for = set(re.findall(r'<label[^>]*\bfor="([^"]+)"', text))
    for m in re.finditer(r"<(input|select)\b([^>]*)>", text):
        tag, attrs = m.group(1), m.group(2)
        typ = re.search(r'\btype="(\w+)"', attrs)
        if tag == "input" and (not typ or typ.group(1) not in TEXT_TYPES):
            continue  # radio, checkbox và nút được bọc trong <label>
        if 'aria-label="' in attrs or 'aria-labelledby="' in attrs:
            continue
        idm = re.search(r'\bid="([^"]+)"', attrs)
        if not idm or idm.group(1) not in label_for:
            issues.append(f"ô không có tên truy cập: <{tag}{attrs[:60]}>")
    for ctrl in re.findall(r'role="tab"[^>]*aria-controls="([^"]+)"', text):
        if f'id="{ctrl}"' not in text:
            issues.append(f"tab thiếu tabpanel: {ctrl}")
    for ctrl in re.findall(r'aria-controls="([^"]+)"[^>]*role="tab"', text):
        if f'id="{ctrl}"' not in text:
            issues.append(f"tab thiếu tabpanel: {ctrl}")
    return issues


def check_proto() -> list[str]:
    from build import PREVIEW_CASES, SCREENS, THEMES, VIEWPORTS, page_name

    issues: list[str] = []
    count = 0
    expected_ts = PREVIEW_CASES["import_timestamp"]["expected"]
    for idx, screen in enumerate(SCREENS, start=1):
        for theme_key, _ in THEMES:
            for vp_key, _ in VIEWPORTS:
                count += 1
                path = PROTO / page_name(idx, screen, theme_key, vp_key)
                if not path.exists():
                    issues.append(f"thiếu: {path.name}")
                    continue
                text = path.read_text(encoding="utf-8")
                if f'data-theme="{theme_key}"' not in text:
                    issues.append(f"sai chủ đề: {path.name}")
                if f"vp-{vp_key}" not in text:
                    issues.append(f"sai cỡ màn: {path.name}")
                if "review-strip" not in text or screen["ids"] not in text:
                    issues.append(f"thiếu nhãn rà soát: {path.name}")
                if re.search(r"https?://(?!www\.w3\.org)", text):
                    issues.append(f"có liên kết mạng ngoài: {path.name}")
                for item in check_a11y(text):
                    issues.append(f"{item}: {path.name}")
                if idx == 5 and expected_ts not in text:
                    issues.append(f"thiếu thời điểm theo Asia/Ho_Chi_Minh ({expected_ts}): {path.name}")
    if count != 44:
        issues.append(f"số tổ hợp {count} khác 44")
    return issues


def check_index_and_components() -> list[str]:
    from build import SCREENS, THEMES, VIEWPORTS, page_name

    issues: list[str] = []
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    for idx, screen in enumerate(SCREENS, start=1):
        for theme_key, _ in THEMES:
            for vp_key, _ in VIEWPORTS:
                name = page_name(idx, screen, theme_key, vp_key)
                if f"proto/{name}" not in index:
                    issues.append(f"mục lục thiếu liên kết: {name}")
    thanh = ROOT / "thanh-phan.html"
    if not thanh.exists():
        issues.append("thiếu thanh-phan.html")
    for css in ("src/tokens.css", "src/app.css"):
        if not (ROOT / css).exists():
            issues.append(f"thiếu {css}")
    return issues


def check_ticket_rules() -> list[str]:
    """Kiểm tĩnh cho G-UI0-IMP-10: đổi tiền (F-04), phiên màn 08 (F-05), chuỗi thông báo (F-06)."""
    from decimal import Decimal

    from build import FX, PAPER, PROTO as P, fx_target, fx_target_text

    issues: list[str] = []
    # F-04 · MT-06-09 (kiểm tĩnh trong G-UI0; kiểm tương tác và API nằm ở T27/G-UI2).
    if FX["fx_from"] == FX["fx_to"]:
        issues.append("fx: tiền đích trùng tiền nguồn")
    rate = Decimal(FX["fx_rate"])
    if rate <= 0 or -rate.as_tuple().exponent > 8:
        issues.append("fx: fx_rate phải dương, tối đa 8 chữ số thập phân")
    if FX["fx_from"] == "USD" and -Decimal(FX["amount"]).as_tuple().exponent > 2:
        issues.append("fx: số tiền USD tối đa 2 chữ số lẻ")
    if fx_target("1000", "25400", "VND", "USD") != Decimal("0.04"):
        issues.append("fx: làm tròn VND→USD sai (1000 / 25400 phải là 0,04 USD)")
    if fx_target("50.00", "25400", "USD", "VND") != Decimal("1270000"):
        issues.append("fx: làm tròn USD→VND sai (50 × 25400 phải là 1.270.000 VND)")
    p04 =(P / "04-dat-giao-dich-dark-desktop.html").read_text(encoding="utf-8")
    if fx_target_text() not in p04:
        issues.append(f"fx: tiền đích hiển thị không khớp kết quả tính ({fx_target_text()})")
    if 'Đơn vị ' + FX["fx_from"] + " (tiền nguồn)" not in p04:
        issues.append("fx: phí không ghi đơn vị theo tiền nguồn")

    # F-05 · màn 08: phiên khớp theo fixture, không rơi vào thứ Bảy hay Chủ nhật.
    from datetime import date

    d = date.fromisoformat(PAPER["date"])
    if d.weekday() >= 5:
        issues.append(f"màn 08: phiên {d:%d/%m/%Y} là cuối tuần")
    p08 = (P / "08-giao-dich-giay-xep-hang-dark-desktop.html").read_text(encoding="utf-8")
    if f"{d:%d/%m/%Y}" not in p08 or "28/11/2026" in p08:
        issues.append("màn 08: ngày phiên không khớp fixture hoặc còn 28/11/2026")

    # F-06 · chuỗi thông báo lệch ma trận hoặc hợp đồng đã sửa.
    for stale in ("Lệnh vẫn được gửi", "Sai lô chỉ cảnh báo"):
        if stale in p08:
            issues.append(f"màn 08: còn chuỗi lệch hợp đồng “{stale}”")
    if "Mã này có ở nhiều sàn" in p04:
        issues.append("màn 04: chuỗi ambiguous_symbol chưa khớp ma trận")

    # G-UI0-IMP-11 / IMP-14 · số lượng theo quy ước vi-VN (LĐ-UI-08) và giới hạn của hợp đồng quantity:
    # phần nguyên tối đa 12 chữ số, tối đa 6 chữ số lẻ, số dương. Bản mirror của parseVi trong _SCRIPT.
    for raw, value, dp, allow_zero in VI_CASES_QTY:
        got, msg = parse_vi(raw, dp, allow_zero)
        if value is None and got is not None:
            issues.append(f"số lượng: “{raw}” phải báo lỗi")
        elif value is not None and (got is None or got != value):
            issues.append(f"số lượng: “{raw}” phải là {value}, nhận {got} ({msg})")
    for msg in ("Dùng dấu phẩy cho phần thập phân, ví dụ 1,5", "chữ số lẻ", "chữ số phần nguyên", "phải lớn hơn 0"):
        if msg not in p04:
            issues.append(f"màn 04: thiếu thông báo “{msg}”")
    # Thiếu số dư gắn đúng ô theo details[].field (mua: quantity; đổi tiền: amount).
    for tag in ("details[0].field = quantity", "details[0].field = amount"):
        if tag not in p04:
            issues.append(f"màn 04: thiếu ghi chú ô lỗi “{tag}”")

    # G-UI0-IMP-11 · màn 08, lệnh giấy: trạng thái Từ chối theo fixture FX-6 (expect.rejected A2), phí minh họa có nguồn.
    if "HTTP 422 · insufficient_cash" in p08:
        issues.append("màn 08: còn nhãn HTTP 422 cho lệnh giấy")
    if "reject_reason = insufficient_cash" not in p08:
        issues.append("màn 08: thiếu trạng thái Từ chối cho thiếu tiền giấy")
    if "45.000 ₫" in p08:
        issues.append("màn 08: còn phí 45.000 ₫ không có nguồn")
    if "14.175 ₫" not in p08:
        issues.append("màn 08: phí minh họa không khớp 150 × 94.500 × 0,001")

    # G-UI0-IMP-12 · ca A2 FX-6 trên màn 08 khớp fixture gốc (docs/tv3/v2/fixtures/fx6_paper.json).
    import json as _json

    from build import ASSET_FIXTURE as AF

    src = _json.loads((ROOT.parents[1] / "tv3/v2/fixtures/fx6_paper.json").read_text(encoding="utf-8"))
    mine = AF["paper_fx6"]
    close_src = {x["date"]: x["close"] for x in src["prices"]}
    a2_src = next(o for o in src["users"]["A"] if o["id"] == "A2")
    a2 = next(o for o in mine["orders"] if o["id"] == "A2")
    for key in ("date", "time", "side", "quantity"):
        if a2_src[key] != a2[key]:
            issues.append(f"FX-6 A2: {key} không khớp fixture gốc")
    if "A2:insufficient_cash" not in src["expect"]["rejected"]["A"] or a2["status"] != "rejected" or a2["reject_reason"] != "insufficient_cash":
        issues.append("FX-6 A2: trạng thái không khớp expect.rejected")
    if a2["close_price"] != close_src.get(a2["date"]):
        issues.append("FX-6 A2: giá đóng cửa không khớp fixture gốc")
    if mine["fee_buy_rate"] != src["fee_schedule"]["buy_rate"] or mine["fee_min"] != src["fee_schedule"]["min_fee"]:
        issues.append("FX-6: biểu phí không khớp fixture gốc")
    if AF["paper_session"]["date"] != a2["date"]:
        issues.append("màn 08: ngày phiên không phải ngày của ca A2")
    for o in mine["orders"]:
        src_o = next(x for x in src["users"]["A"] if x["id"] == o["id"])
        if (src_o["date"], src_o["time"], src_o["side"], src_o["quantity"]) != (o["date"], o["time"], o["side"], o["quantity"]):
            issues.append(f"FX-6 {o['id']}: dòng lệnh không khớp fixture gốc")
        if o["cutoff_rule"] != ("current_session" if src_o["time"] < "14:45" else "next_session"):
            issues.append(f"FX-6 {o['id']}: cutoff_rule không theo mốc 14:45")
        if o["status"] == "filled":
            if o["fill_price"] != close_src.get(o["fill_session"]):
                issues.append(f"FX-6 {o['id']}: giá khớp không khớp giá đóng cửa phiên khớp")
            expect_session = src_o["date"] if src_o["time"] < "14:45" else next(s for s in src["sessions"] if s > src_o["date"])
            if o["fill_session"] != expect_session:
                issues.append(f"FX-6 {o['id']}: phiên khớp không theo cutoff 14:45")
    if sum(1 for o in mine["orders"] if o["status"] == "filled") != src["expect"]["filled_counts"]["A"]:
        issues.append("FX-6: số lệnh khớp của A không khớp expect.filled_counts")
    if "3.090.000 ₫" not in p08:
        issues.append("màn 08: phí A2 không hiển thị 3.090.000 ₫ (200.000 × 10.300 × 0,0015)")
    for stale in ("27/11/2026", "45.000 ₫", "HTTP 422 · insufficient_cash"):
        if stale in p08:
            issues.append(f"màn 08: còn chuỗi cũ “{stale}”")
    if "Ca minh họa riêng" not in p08:
        issues.append("màn 08: thiếu nhãn ca minh họa riêng cho VCB 150")

    # G-UI0-IMP-14 · giá USD theo vi-VN (LĐ-UI-08): "." là nhóm nghìn, "," là thập phân; giá tối đa 4 chữ số lẻ.
    for raw, value, dp, allow_zero in VI_CASES_PRICE_USD:
        got, msg = parse_vi(raw, dp, allow_zero)
        if value is None and got is not None:
            issues.append(f"giá USD: “{raw}” phải báo lỗi")
        elif value is not None and (got is None or got != value):
            issues.append(f"giá USD: “{raw}” phải là {value}, nhận {got} ({msg})")
    if "1.500 USD được hiểu là 1,5 USD" in p04 or "1500 hoặc 1.500,00" in p04 or 'id="px-hint"' in p04:
        issues.append("màn 04: còn gợi ý cũ về 1.500 USD (IMP-12)")
    for needle in ("function parseVi", "addEventListener('blur'", "Xem trước:", 'id="px-prev"', 'id="fx-amt-prev"'):
        if needle not in p04:
            issues.append(f"màn 04 IMP-14: thiếu “{needle}”")
    if "function displayPrice" in p04:
        issues.append("màn 04: còn hàm displayPrice của IMP-12")
    # Số tiền, phí, tỷ giá mặc định theo vi-VN; tiền đích tính từ số hợp lệ.
    for needle in ("50,00", "0,50", "25.400"):
        if f'value="{needle}"' not in p04:
            issues.append(f"màn 04: ô đổi tiền thiếu giá trị vi-VN “{needle}”")
    for raw, value, dp, allow_zero in VI_CASES_FX_AMOUNT:
        got, msg = parse_vi(raw, dp, allow_zero)
        if value is None and got is not None:
            issues.append(f"số tiền USD: “{raw}” phải báo lỗi")
        elif value is not None and (got is None or got != value):
            issues.append(f"số tiền USD: “{raw}” phải là {value}, nhận {got} ({msg})")

    # G-UI0-IMP-14 · màn 05: 413 file_too_large ghi 2 MB (2.097.152 byte); ngưỡng 3 MB ghi riêng cho Nginx.
    p05 = next(P.glob("05-*-dark-desktop.html")).read_text(encoding="utf-8")
    for needle in ("Tệp vượt 2 MB (2.097.152 byte)", "HTTP 413 · file_too_large", "HTTP 413 · payload_too_large", "ngưỡng 3 MB của Nginx"):
        if needle not in p05:
            issues.append(f"màn 05: thiếu “{needle}”")
    if "Tệp vượt 3 MB" in p05:
        issues.append("màn 05: còn ghi giới hạn 3 MB cho file_too_large")

    # G-UI0-IMP-14 · miễn trừ AI: câu trên màn 09, 10 và trang thành phần khớp nguyên văn với backend (openapi.yaml)
    # và ví dụ trong docs/hop-dong/mau/v2.json (bản trên nhánh; v2.json không có trên main).
    from build import DISCLAIMER as DIS

    openapi_text = (ROOT.parents[1] / "hop-dong/openapi.yaml").read_text(encoding="utf-8")
    v2_text = (ROOT.parents[1] / "hop-dong/mau/v2.json").read_text(encoding="utf-8")
    if DIS not in openapi_text:
        issues.append("miễn trừ AI: không khớp nguyên văn openapi.yaml")
    if DIS not in v2_text:
        issues.append("miễn trừ AI: không khớp ví dụ docs/hop-dong/mau/v2.json")
    for glob_pat in ("09-*-dark-desktop.html", "10-*-dark-desktop.html"):
        page = next(P.glob(glob_pat)).read_text(encoding="utf-8")
        if DIS not in page:
            issues.append(f"miễn trừ AI: {glob_pat} không hiển thị nguyên văn")
    if DIS not in (P.parent / "thanh-phan.html").read_text(encoding="utf-8"):
        issues.append("miễn trừ AI: trang thành phần không hiển thị nguyên văn")

    # G-UI0-IMP-13 · màn 08: nhãn phiên dự kiến, trạng thái Từ chối, phí "nếu khớp", bảng xếp hạng FX-6 B → C → A.
    for text in ("Phiên dự kiến", "Phí dự kiến nếu khớp", "05/11/2026", "Từ chối — thiếu số dư (reject_reason = insufficient_cash)",
                 "Không có giao dịch khớp", "3.090.000 ₫", "Thành viên B", "Số lệnh khớp"):
        if text not in p08:
            issues.append(f"màn 08 IMP-13: thiếu “{text}”")
    for stale in ("Thời điểm khớp", "Nhóm A", "Nhóm C", "Bạn"):
        if stale in p08:
            issues.append(f"màn 08 IMP-13: còn nhãn cũ “{stale}”")
    order_pos = [p08.find(f"Thành viên {m}") for m in ("B", "C", "A")]
    if any(p < 0 for p in order_pos) or order_pos != sorted(order_pos):
        issues.append("màn 08 IMP-13: bảng xếp hạng không theo thứ tự B → C → A")
    import json as _json2

    from build import ASSET_FIXTURE as AF2

    src_rank = _json2.loads((ROOT.parents[1] / "tv3/v2/fixtures/fx6_paper.json").read_text(encoding="utf-8"))
    rank = AF2["paper_rank"]
    if rank["rank_order"] != src_rank["expect"]["rank_order"]:
        issues.append("FX-6 xếp hạng: thứ tự không khớp expect.rank_order")
    for m, n in src_rank["expect"]["filled_counts"].items():
        if rank["members"][m]["filled_count"] != str(n):
            issues.append(f"FX-6 xếp hạng: số lệnh khớp của {m} không khớp expect.filled_counts")
    for m, row in rank["members"].items():
        if row["twr"] is None and "—" not in p08:
            issues.append(f"màn 08 IMP-13: thiếu “—” cho TWR của {m}")
    # Phiếu QAC-3 (Phần A): không còn kỳ vọng cũ.
    phieu = (ROOT / "phieu-imp10.md").read_text(encoding="utf-8")
    part_a = phieu.split("## Phần A", 1)[1].split("## Phần B", 1)[0] if "## Phần A" in phieu else ""
    if not part_a:
        issues.append("phiếu: thiếu Phần A")
    for stale in ("27/11/2026", "45.000 ₫", "HTTP 422 · insufficient_cash"):
        if stale in part_a:
            issues.append(f"phiếu Phần A: còn kỳ vọng cũ “{stale}”")
    for text in ("05/11/2026", "1,500", "104.125", "1500", "1.500,00", "Thành viên B", "14.175 ₫"):
        if text not in part_a:
            issues.append(f"phiếu Phần A: thiếu ca “{text}”")
    return issues


TOKEN_SOURCE = ROOT.parents[2] / "frontend" / "src" / "v2" / "tokens.css"


def token_sync_issues() -> list[str]:
    """G-UI1 (LĐ-UI-07): src/tokens.css phải giống hệt nguồn chung của frontend sau khi chuẩn hóa LF."""
    if not TOKEN_SOURCE.exists():
        return [f"Thiếu nguồn token: {TOKEN_SOURCE}"]
    want = TOKEN_SOURCE.read_bytes().replace(b"\r\n", b"\n")
    have = (SRC / "tokens.css").read_bytes().replace(b"\r\n", b"\n")
    if want != have:
        return ["src/tokens.css khác frontend/src/v2/tokens.css; chạy build.py để đồng bộ"]
    return []


def main() -> int:
    # Console Windows có thể là cp1258 (không mã hóa được mọi ký tự tiếng Việt và ký hiệu ▲▼◆):
    # in UTF-8 để không lỗi UnicodeEncodeError khi chạy với cấu hình mặc định.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    tokens_text = (SRC / "tokens.css").read_text(encoding="utf-8")
    tokens = parse_tokens(tokens_text)
    contrast_rows, failures = check_contrast(tokens)
    proto_issues = check_proto()
    index_issues = check_index_and_components()
    sync_issues = token_sync_issues()
    print(f"Token đồng bộ với frontend/src/v2/tokens.css: {'đạt' if not sync_issues else 'không đạt'}")

    report = ROOT / "kiem-tuong-phan.md"
    body = [
        "# G-UI0 · Bằng chứng kiểm tương phản",
        "",
        "Sinh tự động bởi `src/check.py` từ `src/tokens.css`. Ngưỡng theo WCAG 2.2 AA:",
        "văn bản thường 4,5:1; thành phần UI, vòng focus và đồ họa 3:1.",
        "",
        "\n".join(contrast_rows),
        "",
        f"Kết quả: {len(PAIRS) * 2 - len(failures)}/{len(PAIRS) * 2} cặp đạt.",
    ]
    report.write_bytes(("\n".join(body) + "\n").replace("\r\n", "\n").encode("utf-8"))

    print(f"Tương phản: {len(PAIRS) * 2 - len(failures)}/{len(PAIRS) * 2} đạt")
    print(f"Nguyên mẫu: {44 - len(proto_issues)}/44 tổ hợp đạt kiểm tra cấu trúc")
    rule_issues = check_ticket_rules()
    print(f"Quy tắc IMP-10/11/12/13: {'đạt' if not rule_issues else 'có mục không đạt'} (đổi tiền, phiên màn 08, chuỗi thông báo, số lượng, lệnh giấy)")
    for item in failures + proto_issues + index_issues + rule_issues + sync_issues:
        print("  KHÔNG ĐẠT:", item)
    ok = not (failures or proto_issues or index_issues or rule_issues or sync_issues)
    print("KẾT QUẢ:", "ĐẠT" if ok else "KHÔNG ĐẠT")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
