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
    report.write_text("\n".join(body) + "\n", encoding="utf-8")

    print(f"Tương phản: {len(PAIRS) * 2 - len(failures)}/{len(PAIRS) * 2} đạt")
    print(f"Nguyên mẫu: {44 - len(proto_issues)}/44 tổ hợp đạt kiểm tra cấu trúc")
    for item in failures + proto_issues + index_issues:
        print("  KHÔNG ĐẠT:", item)
    ok = not (failures or proto_issues or index_issues)
    print("KẾT QUẢ:", "ĐẠT" if ok else "KHÔNG ĐẠT")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
