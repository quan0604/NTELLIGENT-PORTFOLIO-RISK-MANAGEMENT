"""G-UI0-IMP-02 · Bộ sinh nguyên mẫu IPRM v2 (độc lập với frontend v1).

Chạy từ thư mục gốc repo:
    python docs/tv1/g-ui0/src/build.py
Sinh:
    proto/NN-<màn>-<tối|sáng>-<desktop|mobile>.html   (44 tệp)
    index.html                                         (mục lục 44 tổ hợp)
    thanh-phan.html                                    (token, thành phần, focus bàn phím)

Dữ liệu là mô phỏng; mọi số ghi rõ nguồn/as_of và nhãn "Dữ liệu mô phỏng".
Số tiền theo quy ước 0.2 của SRS: VND 0 lẻ, chấm nghìn; USD 2 lẻ; % 2 lẻ.
"""

from __future__ import annotations

import html
import itertools
import json
import re
import hashlib
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PROTO = ROOT / "proto"
SRC = ROOT / "src"
# G-UI1-IMP-1 (LĐ-UI-07): nguồn token duy nhất nằm ở frontend/src/v2/tokens.css.
# Bộ sinh sao chép nguồn đó vào src/tokens.css trước khi sinh; check.py kiểm hai tệp giống hệt nhau.
TOKEN_SOURCE = ROOT.parents[2] / "frontend" / "src" / "v2" / "tokens.css"
PREVIEW_CASES = json.loads((ROOT / "fixtures/ui-preview-cases.json").read_text(encoding="utf-8"))
ASSET_FIXTURE = json.loads((ROOT / "fixtures/ui-preview-assets.json").read_text(encoding="utf-8"))

THEMES = [("dark", "Tối"), ("light", "Sáng")]
VIEWPORTS = [("desktop", "Desktop"), ("mobile", "Mobile")]

ASOF = "27/11/2026"
ASOF_ISO = "2026-11-27"
PRICE_SRC = "Bộ dữ liệu mẫu"

# Bộ đếm mã trong một trang để nhãn và ô nhập khớp nhau; đặt lại trước mỗi trang.
_IDS = itertools.count(1)


def reset_ids() -> None:
    global _IDS
    _IDS = itertools.count(1)


# ---------------------------------------------------------------- định dạng
def css_version() -> str:
    """Tham số phiên bản theo nội dung tệp CSS (SHA-256 rút gọn): không phụ thuộc thời gian sửa tệp,
    và chuẩn hóa xuống dòng CRLF → LF trước khi băm nên Windows và Linux cho cùng giá trị (F-07)."""
    h = hashlib.sha256()
    for name in ("tokens.css", "app.css"):
        h.update((SRC / name).read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:12]


def write_lf(path: Path, text: str) -> None:
    """Ghi đầu ra với LF cố định, không phụ thuộc hệ điều hành (write_text trên Windows ghi CRLF)."""
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def fmt_dec(value, places: int) -> str:
    d = Decimal(str(value)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    text = f"{abs(d):,.{places}f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return ("−" if d < 0 else "") + text


def vnd(value) -> str:
    return fmt_dec(value, 0) + " ₫"


def usd(value) -> str:
    return fmt_dec(value, 2) + " USD"


def ratio_to_pct(ratio_text: str) -> str:
    """Quy đổi tỷ lệ thập phân sang phần trăm đúng một lần, 2 chữ số lẻ."""
    return fmt_dec(Decimal(ratio_text) * 100, 2) + "%"


def signed_pct(ratio_text: str) -> str:
    value = Decimal(ratio_text) * 100
    body = fmt_dec(abs(value), 2) + "%"
    if value > 0:
        return f'<span class="up">▲ Tăng +{body}</span>'
    if value < 0:
        return f'<span class="down">▼ Giảm −{body}</span>'
    return f'<span class="dash">■ {body}</span>'


def chip(text: str, kind: str = "") -> str:
    return f'<span class="chip {kind}">{esc(text)}</span>'


SIM = chip("Dữ liệu mô phỏng", "sim")


def btn(label: str, kind: str = "", disabled: bool = False) -> str:
    dis = " disabled" if disabled else ""
    return f'<button type="button" class="btn {kind}"{dis}>{esc(label)}</button>'


def kpi(label: str, value: str, sub: str = "", missing: bool = False) -> str:
    cls = "card kpi is-missing" if missing else "card kpi"
    sub_html = f'<div class="sub">{esc(sub)}</div>' if sub else ""
    return f'<div class="{cls}"><div class="label">{esc(label)}</div><div class="value">{value}</div>{sub_html}</div>'


def card(title: str, body: str, meta: str = "", extra_class: str = "", level: str = "h2") -> str:
    meta_html = f'<span class="meta">{esc(meta)}</span>' if meta else ""
    cls = f"card {extra_class}".strip()
    return (
        f'<section class="{cls}"><div class="card-head"><{level}>{esc(title)}</{level}>{meta_html}</div>'
        f"{body}</section>"
    )


def banner(kind: str, glyph: str, text_html: str) -> str:
    return f'<div class="banner {kind}" role="status"><span class="glyph">{esc(glyph)}</span><div>{text_html}</div></div>'


def table(headers, rows, num=(), highlight_rows=()) -> str:
    head = "".join(
        f'<th scope="col"{" class=\"num\"" if i in num else ""}>{esc(h)}</th>' for i, h in enumerate(headers)
    )
    body_rows = []
    for r_idx, row in enumerate(rows):
        cls = ' class="is-row-highlight"' if r_idx in highlight_rows else ""
        cells = []
        for i, cell in enumerate(row):
            klass = ' class="num"' if i in num else ""
            label = esc(headers[i]) if i < len(headers) else ""
            cells.append(f'<td{klass} data-label="{label}">{cell}</td>')
        body_rows.append(f"<tr{cls}>{''.join(cells)}</tr>")
    return (
        f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead>'
        f"<tbody>{''.join(body_rows)}</tbody></table></div>"
    )


def bars(items) -> str:
    rows = []
    for i, (label, pct, value) in enumerate(items):
        cls = ["", "c2", "c3", "c4", "c5"][i % 5]
        rows.append(
            f'<div class="bar-row"><span>{esc(label)}</span>'
            f'<span class="bar-track"><span class="bar-fill {cls}" style="width:{pct}%"></span></span>'
            f'<span class="num">{esc(value)}</span></div>'
        )
    return f'<div class="bars">{"".join(rows)}</div>'


def line_chart(series, labels, label_text: str) -> str:
    w, h = 640, 200
    values = [v for _, _, vals in series for v in vals]
    lo, hi = min(values), max(values)
    pad = (hi - lo) * 0.08 or 1.0
    lo, hi = lo - pad, hi + pad
    n = len(labels)

    def xs(i):
        return 40 + i * (w - 56) / (n - 1)

    def ys(v):
        return 12 + (h - 40) * (1 - (v - lo) / (hi - lo))

    parts = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label_text)}">']
    for k in range(5):
        y = 12 + (h - 40) * k / 4
        parts.append(f'<line class="grid" x1="40" x2="{w - 16}" y1="{y:.1f}" y2="{y:.1f}"/>')
    step = max(1, n // 6)
    for i, lab in enumerate(labels):
        if i % step == 0 or i == n - 1:
            parts.append(f'<text class="axis-label" x="{xs(i):.1f}" y="{h - 10}" text-anchor="middle">{esc(lab)}</text>')
    for _, color, vals in series:
        pts = " ".join(f"{xs(i):.1f},{ys(v):.1f}" for i, v in enumerate(vals))
        parts.append(f'<polyline class="series" style="stroke:var({color})" points="{pts}"/>')
    parts.append("</svg>")
    legend = "".join(
        f'<span><i style="background:var({color})"></i>{esc(name)}</span>' for name, color, _ in series
    )
    return "".join(parts) + f'<div class="legend" style="margin-top:8px">{legend}</div>'


def skeleton(widths=("w80", "w60", "w40")) -> str:
    return "".join(f'<div class="skeleton {w}"></div>' for w in widths)


def state(kind: str, glyph: str, title: str, body: str, code: str = "", action: str = "") -> str:
    code_html = f'<div class="state-code">{esc(code)}</div>' if code else ""
    action_html = f'<div>{action}</div>' if action else ""
    return (
        f'<div class="state" data-state="{esc(kind)}"><div class="state-title"><span aria-hidden="true">{esc(glyph)}</span>'
        f"{esc(title)}</div><div class=\"state-body\">{body}</div>{code_html}{action_html}</div>"
    )


def gallery(items) -> str:
    return card(
        "Trạng thái",
        f'<div class="grid-states">{"".join(items)}</div>',
        meta="Đang tải · rỗng · lỗi · thiếu dữ liệu · quyền · hạn mức",
        extra_class="span-2",
    )


def stepper(current: int) -> str:
    labels = ["Chọn mẫu và tải tệp", "Xem trước", "Chế độ ghi", "Kết quả"]
    out = []
    for i, lab in enumerate(labels, start=1):
        if i < current:
            cls, cur, done = "step done", "", True
        elif i == current:
            cls, cur, done = "step", ' aria-current="step"', False
        else:
            cls, cur, done = "step", "", False
        mark = "✓" if done else str(i)
        out.append(f'<div class="{cls}"{cur}><span class="n">{mark}</span>{esc(lab)}</div>')
    return f'<div class="stepper" aria-label="Bước nhập sao kê">{"".join(out)}</div>'


def tab_set(labels, panels, active: int = 0, label_text: str = "Phần") -> str:
    """Bộ tab đầy đủ: nút role=tab (mũi tên, Home/End) và một tabpanel cho mỗi tab."""
    uid = next(_IDS)
    items = []
    for i, lab in enumerate(labels):
        on = i == active
        items.append(
            f'<button type="button" class="tab" role="tab" id="tab{uid}-{i}" aria-controls="panel{uid}-{i}" '
            f'aria-selected="{"true" if on else "false"}" tabindex="{0 if on else -1}">{esc(lab)}</button>'
        )
    body = []
    for i, content in enumerate(panels):
        hidden = "" if i == active else " hidden"
        body.append(
            f'<div role="tabpanel" id="panel{uid}-{i}" aria-labelledby="tab{uid}-{i}"{hidden}>{content}</div>'
        )
    return f'<div class="tabs" role="tablist" aria-label="{esc(label_text)}">{"".join(items)}</div>' + "".join(body)


def field(label: str, control: str, help_text: str = "", error: str = "", help_raw: str = "") -> str:
    """Nhãn gắn với ô nhập bằng for/id; mô tả và lỗi gắn bằng aria-describedby.

    Khối không phải ô nhập (số hiển thị, nhóm nút) dùng nhãn dạng khối, không giả làm control.
    """
    n = next(_IDS)
    fid, hid, eid = f"fld{n}", f"hlp{n}", f"err{n}"
    desc = []
    help_html = help_raw
    if help_text:
        help_html = f'<span class="help" id="{hid}">{esc(help_text)}</span>'
        desc.append(hid)
    err_html = ""
    if error:
        err_html = f'<span class="err-text" id="{eid}">{esc(error)}</span>'
        desc.append(eid)
    if control.startswith(("<input", "<select")):
        attrs = f' id="{fid}"' + (f' aria-describedby="{" ".join(desc)}"' if desc else "")
        control = re.sub(r"^<(input|select)", lambda m: f"<{m.group(1)}{attrs}", control, count=1)
        label_html = f'<label for="{fid}">{esc(label)}</label>'
    else:
        label_html = f'<div class="label">{esc(label)}</div>'
    return f'<div class="field">{label_html}{control}{help_html}{err_html}</div>'


def select(options, selected: int = 0, invalid: bool = False, aria: str = "") -> str:
    cls = ' class="is-invalid"' if invalid else ""
    lab = f' aria-label="{esc(aria)}"' if aria else ""
    opts = "".join(
        f'<option{" selected" if i == selected else ""}>{esc(o)}</option>' for i, o in enumerate(options)
    )
    return f"<select{cls}{lab}>{opts}</select>"


def select_kv(pairs, selected: str, attrs: str = "", disabled: bool = False, invalid: bool = False) -> str:
    """Hộp chọn có giá trị riêng và thuộc tính tùy chọn (ví dụ data-role cho script)."""
    cls = ' class="is-invalid"' if invalid else ""
    dis = " disabled" if disabled else ""
    opts = "".join(
        f'<option value="{esc(v)}"{" selected" if v == selected else ""}>{esc(t)}</option>' for v, t in pairs
    )
    return f"<select{cls}{attrs}{dis}>{opts}</select>"


def text_input(value: str = "", placeholder: str = "", invalid: bool = False, kind: str = "text", aria: str = "") -> str:
    cls = ' class="is-invalid"' if invalid else ""
    val = f' value="{esc(value)}"' if value else ""
    ph = f' placeholder="{esc(placeholder)}"' if placeholder else ""
    lab = f' aria-label="{esc(aria)}"' if aria else ""
    return f'<input type="{kind}"{cls}{val}{ph}{lab}>'


def switch(on: bool, label: str) -> str:
    cls = "switch on" if on else "switch"
    state_txt = "Bật" if on else "Tắt"
    return (
        f'<button type="button" class="{cls}" role="switch" aria-checked="{"true" if on else "false"}" '
        f'aria-label="{esc(label)}"><span class="track" aria-hidden="true"></span>'
        f'<span class="state-txt">{state_txt}</span></button>'
    )


def vn_ts(iso: str | None, tz: str = "Asia/Ho_Chi_Minh") -> str:
    """Thời điểm theo múi giờ hiển thị kèm độ lệch; None nghĩa là chưa ghi."""
    if iso is None:
        return '<span class="dash">—</span> Chưa ghi'
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ZoneInfo(tz))
    off = dt.strftime("%z")
    return f"{dt:%d/%m/%Y %H:%M} (UTC{off[:3]}:{off[3:]})"


DISCLAIMER = (
    "Nội dung do trợ lý AI tạo từ số liệu của chính danh mục và tin tức tổng hợp, chỉ nhằm mô tả, "
    "không phải khuyến nghị hay tư vấn đầu tư. Số liệu có thể là dữ liệu mô phỏng. Hãy kiểm tra lại "
    "trước khi ra quyết định."
)


def disclaimer() -> str:
    return f'<p class="disclaimer">{esc(DISCLAIMER)}</p>'


def page_head(title: str, meta_items, actions: str = "") -> str:
    meta = "".join(meta_items)
    return (
        f'<div class="page-head"><div><h1>{esc(title)}</h1>'
        f'<div class="meta" style="margin-top:6px">{meta}</div></div>'
        f'<div class="row">{actions}</div></div>'
    )


def meta_asof() -> list[str]:
    return [f"<span>Chốt {esc(ASOF)}</span>", f"<span>Nguồn giá: {esc(PRICE_SRC)}</span>", SIM]


# ---------------------------------------------------------------- dữ liệu mô phỏng
HOLDINGS_VND = [
    # mã, sàn, tiền, số lượng, giá vốn, giá thị trường, giá trị quy đổi, lãi giá, lãi tỷ giá, tỷ trọng
    ("VCB", "XSTC", "VND", "300", "92.400 ₫", "94.500 ₫", "28.350.000 ₫", "+630.000 ₫", "0 ₫", "36,3%"),
    ("FPT", "XSTC", "VND", "100", "118.000 ₫", "121.300 ₫", "12.130.000 ₫", "+330.000 ₫", "0 ₫", "15,5%"),
    ("AAPL", "XNAS", "USD", "5", "100,40 USD", "104,00 USD", "13.208.000 ₫", "+18,00 USD", "—", "16,9%"),
]

SERIES_NAV = [52.1, 52.8, 53.0, 52.6, 53.9, 54.4, 54.1, 55.2, 55.9, 56.3, 56.0, 57.1]
SERIES_PORT = [100.0, 100.4, 100.9, 100.6, 101.3, 101.9, 101.7, 102.6, 103.1, 103.4, 103.2, 104.1]
SERIES_BENCH = [100.0, 100.2, 100.5, 100.1, 100.9, 101.1, 100.8, 101.4, 101.8, 101.9, 101.6, 101.9]
MONTHS = ["06/26", "07", "08", "09", "10", "11", "12", "01", "02", "03", "04", "05"]
LABELS_12 = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T11", "T12"]


# ---------------------------------------------------------------- nội dung từng màn
def body_01(ctx) -> str:
    kpis = (
        kpi("Tổng tài sản quy đổi", "—", "Thiếu tỷ giá · Danh mục đa tiền", missing=True)
        + kpi("Tiền mặt quy đổi", "—", "Thiếu tỷ giá · VND 25.000.000 vẫn hiển thị riêng", missing=True)
        + kpi("TWR kỳ Tất cả", "+1,80%", "Danh mục USD · " + ASOF)
        + kpi("Lãi/lỗ đã thực hiện", "—", "Thiếu lịch sử bán kỳ này", missing=True)
    )
    portfolios = table(
        ["Danh mục", "Tiền cơ sở", "NAV", "TWR (Tất cả)", "Trạng thái dữ liệu"],
        [
            [
                "Danh mục đa tiền",
                "VND (khóa)",
                "—",
                "—",
                chip("Thiếu tỷ giá", "warn") + ' <span class="small muted">USD/VND 15/10/2026</span>',
            ],
            ["Danh mục USD", "USD (khóa)", usd(1018), signed_pct("0.0180"), chip("Đủ dữ liệu", "ok")],
            [
                "Lớp giao dịch giấy · FX-6",
                "VND",
                vnd(101200000),
                signed_pct("0.0120"),
                chip("Mô phỏng · tách khỏi danh mục thật", "sim"),
            ],
        ],
        num=(2, 3),
    )
    alloc = card(
        "Phân bổ theo sàn",
        bars([("XSTC · HOSE", 62, "62,1%"), ("XNAS · NASDAQ", 24, "24,3%"), ("Tiền mặt", 14, "13,6%")])
        + f'<p class="small muted" style="margin-top:10px">Phân bổ theo tiền: VND 58,2% · USD 41,8%. Số liệu chốt {esc(ASOF)}.</p>',
        meta="Ví dụ riêng · Đủ tỷ giá",
    )
    notes = card(
        "Thông báo gần đây",
        table(
            ["Thông báo", "Thời điểm", "Trạng thái"],
            [
                ["Giá VCB chạm 95.000 ₫", "27/11 09:31", chip("Chưa đọc", "warn")],
                ["Báo cáo tháng 10 đã sẵn sàng", "26/11 18:02", chip("Đã đọc")],
                ["Email cảnh báo chưa gửi được", "26/11 10:15", chip("Email lỗi", "err")],
            ],
        ),
        meta="Chuông: 2 chưa đọc",
    )
    missing = banner(
        "warn",
        "!",
        "<strong>Thiếu tỷ giá USD/VND ngày 15/10/2026.</strong> Tổng quy đổi của Danh mục đa tiền hiện “—”; "
        "các dòng VND vẫn hiện đầy đủ. Số liệu chốt " + esc(ASOF) + ".",
    )
    grid = (
        '<div class="grid-2">'
        f'<div class="stack">{card("Danh mục của tôi", portfolios, meta="Chốt " + ASOF)}{alloc}</div>'
        f'<div class="stack">{notes}</div></div>'
    )
    states = gallery(
        [
            state("loading", "◌", "Đang tải", skeleton(), "GET valuation · đang chờ"),
            state("empty", "○", "Chưa có danh mục", "Tạo danh mục đầu tiên để bắt đầu ghi giao dịch.", "Chưa có portfolio", btn("Tạo danh mục", "primary")),
            state("error", "!", "Không tải được tổng quan", "Giữ dữ liệu đã có. Thử lại sau.", "HTTP 500", btn("Thử lại", "sm")),
            state("missing", "—", "Thiếu dữ liệu", "Thiếu tỷ giá; ô quy đổi hiện “—” kèm ngày thiếu.", "data_status = missing_fx"),
        ]
    )
    return page_head("Tổng quan danh mục", meta_asof(), btn("Tạo danh mục", "primary")) + (
        f'<div class="stack">{missing}<div class="grid-kpi">{kpis}</div>{grid}{states}</div>'
    )


def body_02(ctx) -> str:
    cash = table(
        ["Loại tiền", "Số dư", "Quy đổi VND"],
        [["USD", usd(500), vnd(12700000)], ["VND", vnd(25000000), vnd(25000000)], ["Tổng", "—", vnd(37700000)]],
        num=(1, 2),
        highlight_rows=(2,),
    )
    holdings = table(
        ["Mã", "Sàn", "Tiền", "Số lượng", "Giá vốn", "Giá", "Giá trị quy đổi", "Lãi do giá", "Lãi do tỷ giá", "Tỷ trọng"],
        [
            [
                f"<strong>{esc(h[0])}</strong>",
                f'<span class="mono">{esc(h[1])}</span>',
                esc(h[2]),
                esc(h[3]),
                esc(h[4]),
                esc(h[5]),
                esc(h[6]),
                f'<span class="up">▲ Tăng {esc(h[7])}</span>' if h[7].startswith("+") else esc(h[7]),
                esc(h[8]),
                esc(h[9]),
            ]
            for h in HOLDINGS_VND
        ],
        num=(3, 4, 5, 6, 7, 8, 9),
    )
    chart = card(
        "Giá trị danh mục theo tháng",
        line_chart([("NAV (triệu ₫)", "--chart-1", SERIES_NAV)], MONTHS, "Biểu đồ NAV 12 tháng"),
        meta="Số liệu chốt " + ASOF,
    )
    risk = (
        '<div class="grid-3">'
        + kpi("Sụt giảm tối đa", "—", "Thiếu 17 ngày giá (cần 20 để tính)", missing=True)
        + kpi("Tỷ trọng tiền mặt", "48,2%", "Theo giá trị quy đổi")
        + kpi("Beta so với VN-Index", "1,20", "Chỉ số mô phỏng · 25 quan sát")
        + "</div>"
    )
    alloc = card(
        "Phân bổ theo sàn",
        bars([("XSTC · HOSE", 62, "62,1%"), ("XNAS · NASDAQ", 24, "24,3%"), ("Tiền mặt", 14, "13,6%")])
        + f'<p class="small muted" style="margin-top:10px">Số liệu chốt {esc(ASOF)}, khớp tổng quan.</p>',
        meta="Dữ liệu mô phỏng",
    )
    history = card(
        "Lịch sử giao dịch",
        table(
            ["Ngày", "Loại", "Mã", "Số lượng", "Giá", "Tiền"],
            [
                ["20/11/2026", "Mua", "VCB · XSTC", "300", "92.400 ₫", "−27.720.000 ₫"],
                ["12/11/2026", "Cổ tức tiền mặt", "FPT · XSTC", "100", "—", "+1.200.000 ₫"],
            ],
            num=(3, 4, 5),
        ),
        meta="Dữ liệu mô phỏng",
    )
    panels = [
        f'<div class="stack">{card("Tiền mặt theo loại tiền", cash, meta="Không lấy tiền mặt làm tổng")}'
        f'{card("Nắm giữ", holdings, meta="Sàn, tiền, tỷ giá · ▲ tăng  ▼ giảm")}</div>',
        chart,
        alloc,
        card("Rủi ro", risk, meta="Thiếu dữ liệu hiện —"),
        history,
    ]
    tabs_html = tab_set(["Nắm giữ", "Biểu đồ", "Phân bổ", "Rủi ro", "Lịch sử giao dịch"], panels, 0, "Phần danh mục")
    states = gallery(
        [
            state("loading", "◌", "Đang tải nắm giữ", skeleton(("w60", "w80")), "GET holdings · đang chờ"),
            state("empty", "○", "Chưa có vị thế", "Danh mục chưa có giao dịch. Thêm giao dịch để thấy nắm giữ.", "holdings = []", btn("Thêm giao dịch", "primary")),
            state("error", "!", "Không tải được nắm giữ", "Giữ bảng tiền mặt đã tải. Thử lại.", "HTTP 500", btn("Thử lại", "sm")),
            state("missing", "—", "Lãi tỷ giá thiếu", "Mã AAPL thiếu tỷ giá mốc ngày mua; ô hiện “—”.", "missing_fx · USD/VND"),
        ]
    )
    return page_head(
        "Danh mục đa tiền · VND",
        ["<span>Tiền cơ sở VND (đã khóa)</span>", "<span>Chốt " + esc(ASOF) + "</span>", SIM],
        btn("Thêm giao dịch", "primary") + btn("Xuất báo cáo", "ghost"),
    ) + f'<div class="stack">{tabs_html}{states}</div>'


def body_03(ctx) -> str:
    filters = card(
        "Bộ lọc mã",
        '<div class="stack">'
        + field("Sàn", select(["Tất cả sàn", "XSTC · HOSE", "XNAS · NASDAQ"]), "Lọc trước khi chọn mã")
        + field("Loại tài sản", select(["Cổ phiếu", "ETF", "Tất cả"]))
        + field(
            "Khoảng giá",
            '<div class="row">' + text_input("", "Từ", aria="Giá từ") + text_input("", "Đến", aria="Giá đến") + "</div>",
        )
        + field("Mức thay đổi", select(["Bất kỳ", "Tăng trên 3%", "Giảm trên 3%"]))
        + '<p class="small muted">Bộ lọc không có cột điểm hoặc khuyến nghị.</p>'
        + '<div class="row">' + btn("Áp dụng", "primary") + btn("Xóa bộ lọc", "ghost") + "</div>"
        + "</div>",
    )
    quotes = table(
        ["Mã", "Tên", "Sàn", "Giá", "Thay đổi", "Trạng thái giá", "Chốt"],
        [
            ["<strong>VCB</strong>", "Vietcombank", "XSTC", "94.500 ₫", signed_pct("0.0227"), "—", ASOF],
            ["<strong>FPT</strong>", "FPT", "XSTC", "121.300 ₫", signed_pct("-0.0061"), "—", ASOF],
            ["<strong>MWG</strong>", "Thế Giới Di Động", "XSTC", '<span class="ceil">T Trần 52.000 ₫</span>', signed_pct("0.0695"), chip("Trần", "outline"), ASOF],
            ["<strong>HPG</strong>", "Hòa Phát", "XSTC", '<span class="ref">◆ Tham chiếu 27.150 ₫</span>', signed_pct("0.0000"), chip("Tham chiếu", "outline"), ASOF],
            ["<strong>SAB</strong>", "Sabeco", "XSTC", '<span class="floor">S Sàn 61.000 ₫</span>', signed_pct("-0.0695"), chip("Sàn", "outline"), ASOF],
            ["<strong>AAPL</strong>", "Apple Inc.", "XNAS", "104,00 USD", signed_pct("0.0038"), chip("Giá chậm", "warn"), ASOF],
        ],
        num=(3, 4),
    )
    watch = (
        '<div class="row" style="justify-content:space-between">'
        + '<div class="field" style="min-width:260px">'
        + select(["Theo dõi ngân hàng · 7/100 mã", "Theo dõi VN30 · 30/100 mã", "Danh sách trống"], aria="Danh sách theo dõi")
        + "</div>"
        + '<div class="row">' + btn("Thêm mã", "primary") + btn("Sửa danh sách", "ghost") + "</div></div>"
    )
    list_card = card(
        "Bảng giá theo dõi",
        watch + '<div style="height:12px"></div>' + quotes
        + '<div class="table-foot"><span>Trang 1 / 3 · 25 dòng mỗi trang</span><span class="row">'
        + btn("Trước", "sm", disabled=True)
        + btn("Sau", "sm")
        + "</span></div>",
        meta="Có ngày chốt và nguồn giá",
    )
    grid = f'<div class="grid-2">{list_card}<div class="stack">{filters}</div></div>'
    states = gallery(
        [
            state("loading", "◌", "Đang tải bảng giá", skeleton(), "GET watchlists/quotes · đang chờ"),
            state("empty", "○", "Chưa có danh sách theo dõi", "Tạo danh sách để theo dõi giá các mã bạn quan tâm.", "watchlists = []", btn("Tạo danh sách", "primary")),
            state("error", "!", "Không có kết quả lọc", "Không mã nào khớp bộ lọc. Đổi tiêu chí hoặc xóa bộ lọc.", "screener · total = 0"),
            state("missing", "—", "Giá chưa có ngày chốt", "Mã này chưa có giá; hiện “—” kèm lý do.", "price_status = missing_prices", btn("Đã đủ 100 mã", "sm", disabled=True)),
        ]
    )
    return page_head("Bảng giá, theo dõi và bộ lọc", meta_asof()) + f'<div class="stack">{grid}{states}</div>'


# Sàn, mã, giá, phí và thuế lấy từ fixtures/ui-preview-assets.json: nguồn duy nhất cho HTML tĩnh và script.
EXCHANGES = ASSET_FIXTURE["exchanges"]
FEE_RULE = ASSET_FIXTURE["fee"]
QTY = ASSET_FIXTURE["quantity"]
ASSETS = {a["code"]: a for a in ASSET_FIXTURE["assets"]}
DEFAULT_SAN, DEFAULT_MA = "XNAS", "AAPL"
MA_BY_SAN: dict[str, list[tuple[str, str]]] = {}
for _a in ASSET_FIXTURE["assets"]:
    MA_BY_SAN.setdefault(_a["exchange"], []).append((_a["code"], f"{_a['code']} · {_a['exchange']}"))
SAN_OPTIONS = [("", "Chọn sàn")] + [(k, f"{k} · {v['name']}") for k, v in EXCHANGES.items()]
ASSET_DATA = {"exchanges": EXCHANGES, "fee": FEE_RULE, "assets": ASSETS}
MA_HELP = (
    '<span class="help" id="ma-help-set">Lưu theo asset_id, không theo ký hiệu</span>'
    '<span class="help" id="ma-help-none" hidden>Chọn sàn trước để xem mã</span>'
)


def asset_amounts(code: str) -> tuple[str, str]:
    """Phí và thuế dự kiến của số lượng mặc định, cùng công thức với script (đơn vị theo sàn của mã)."""
    a = ASSETS[code]
    cur = EXCHANGES[a["exchange"]]["currency"]
    gross = Decimal(QTY) * Decimal(a["price"])
    fee = max(gross * Decimal(FEE_RULE["rate"]), Decimal(FEE_RULE["min"][cur]))
    tax = gross * Decimal(a["tax_rate"])
    money = vnd if cur == "VND" else usd
    return money(fee), money(tax)


def asset_price_text(code: str) -> str:
    a = ASSETS[code]
    cur = EXCHANGES[a["exchange"]]["currency"]
    return fmt_dec(a["price"], 0 if cur == "VND" else 2)


FX = ASSET_FIXTURE["fx_exchange_sample"]


def fx_target(amount: str, rate: str, src: str, dst: str) -> Decimal:
    """Tiền đích làm tròn một lần, ROUND_HALF_UP: VND 0 lẻ, USD 2 lẻ. USD → VND nhân; VND → USD chia (MT-06-09)."""
    a, r = Decimal(amount), Decimal(rate)
    raw = a * r if (src == "USD" and dst == "VND") else a / r
    places = 0 if dst == "VND" else 2
    return raw.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def fx_target_text() -> str:
    target = fx_target(FX["amount"], FX["fx_rate"], FX["fx_from"], FX["fx_to"])
    return vnd(target) if FX["fx_to"] == "VND" else usd(target)


def num_input(base: str, label: str, value: str, help_text: str) -> str:
    """Ô số theo quy ước vi-VN (LĐ-UI-08). Dòng xem trước và lỗi gắn theo id <base>-prev và <base>-err."""
    return (
        f'<div class="field"><label for="{base}-input">{esc(label)}</label>'
        f'<input id="{base}-input" type="text" inputmode="decimal" value="{esc(value)}" '
        f'aria-describedby="{base}-help {base}-prev {base}-err">'
        f'<span class="help" id="{base}-help">{esc(help_text)}</span>'
        f'<span class="help" id="{base}-prev" hidden></span>'
        f'<span class="err-text" id="{base}-err" hidden></span></div>'
    )


def body_04(ctx) -> str:
    fx_block = card(
        "Đổi tiền (fx_exchange)",
        '<div class="form-grid">'
        + field("Tiền nguồn", select(["USD", "VND"]), "Tiền trừ đi: số tiền + phí")
        + field("Tiền đích", select(["VND", "USD"]), "Khác tiền nguồn")
        + num_input("fx-rate", "Tỷ giá", fmt_dec(FX["fx_rate"], 0), "VND cho 1 USD. VND → USD chia; USD → VND nhân")
        + num_input("fx-amt", "Số tiền nguồn", fmt_dec(FX["amount"], 2), "Đơn vị theo tiền nguồn; USD tối đa 2 chữ số lẻ")
        + num_input("fx-fee", "Phí (tiền nguồn)", fmt_dec(FX["fee"], 2), f"Đơn vị {FX['fx_from']} (tiền nguồn); không âm")
        + '<div class="field"><div class="label">Tiền đích dự kiến</div>'
        + f'<div class="mono" id="fx-target">{esc(fx_target_text())}</div>'
        + '<span class="help">Làm tròn một lần, VND 0 lẻ, USD 2 lẻ</span></div>'
        + "</div>",
        meta="Đổi tiền nằm trong danh mục đa tiền",
    )
    form = card(
        "Thêm giao dịch",
        '<div class="form-grid">'
        + field("Loại giao dịch", select(["Mua", "Bán", "Nạp tiền", "Rút tiền", "Cổ tức tiền mặt", "Cổ tức cổ phiếu", "Đổi tiền", "Phí"]))
        + '<div class="field"><label for="date-input">Ngày giao dịch</label>'
        + '<input id="date-input" type="date" value="2026-11-26" aria-describedby="session-help">'
        + '<span class="help" id="session-help">' + esc(EXCHANGES[DEFAULT_SAN]["session"]) + "</span></div>"
        + field(
            "Sàn",
            select_kv(SAN_OPTIONS, DEFAULT_SAN, attrs=' data-role="san"'),
            "Chọn sàn trước, mã chỉ hiện theo sàn",
        )
        + field(
            "Mã",
            select_kv([("", "Chọn mã của sàn")] + MA_BY_SAN[DEFAULT_SAN], DEFAULT_MA, attrs=' data-role="ma"'),
            help_raw=MA_HELP,
        )
        + '<div class="field"><label for="qty-input">Số lượng</label>'
        + f'<input id="qty-input" type="text" inputmode="decimal" value="{esc(QTY)}" placeholder="cổ phần" aria-describedby="qty-help qty-prev qty-err">'
        + '<span class="help" id="qty-help">Chỉ cảnh báo lô, không chặn. Dấu phẩy cho phần lẻ, tối đa 6 chữ số lẻ</span>'
        + '<span class="help" id="qty-prev" hidden></span>'
        + '<span class="err-text" id="qty-err" hidden></span></div>'
        + '<div class="field"><label for="px-input">Giá (<span data-role="px-unit">'
        + esc(EXCHANGES[DEFAULT_SAN]["currency"])
        + '</span>)</label>'
        + f'<input id="px-input" type="text" inputmode="decimal" data-role="px" value="{esc(asset_price_text(DEFAULT_MA))}" aria-describedby="px-help px-prev px-err">'
        + '<span class="help" id="px-help">'
        + esc(f"{EXCHANGES[DEFAULT_SAN]['currency']} / cổ phần · sàn {EXCHANGES[DEFAULT_SAN]['name']}")
        + "</span>"
        + '<span class="help" id="px-prev" hidden></span>'
        + '<span class="err-text" id="px-err" hidden></span></div>'
        + '<div class="field"><div class="label">Phí dự kiến</div>'
        + f'<div class="mono" id="fee-out">{asset_amounts(DEFAULT_MA)[0]}</div>'
        + '<span class="help">Theo biểu phí sàn, tối thiểu theo đơn vị tiền của sàn</span></div>'
        + '<div class="field"><div class="label">Thuế dự kiến</div>'
        + f'<div class="mono" id="tax-out">{asset_amounts(DEFAULT_MA)[1]}</div>'
        + '<span class="help">Theo biểu thuế</span></div>'
        + '<div class="full" id="lot-warn">'
        + banner("warn", "!", 'Số lượng <span data-role="lot-qty">' + esc(QTY) + '</span> chưa đủ lô 100 của sàn này. Lệnh vẫn được ghi.')
        + "</div>"
        + "</div>"
        + '<div class="modal-foot" style="margin-top:16px">' + btn("Hủy", "ghost") + btn("Lưu giao dịch", "primary") + "</div>",
        meta="Mẫu tạo giao dịch",
        extra_class="modal",
    )
    grid = f'<div class="grid-2">{form}<div class="stack">{fx_block}</div></div>'
    # Cảnh báo số dư là ví dụ của lệnh AAPL · XNAS, tách khỏi form để không gắn vào lệnh đang nhập.
    example = card(
        "Tình huống minh họa · lệnh AAPL · XNAS 5 cổ phần",
        '<div class="stack">'
        + banner(
            "err",
            "×",
            "<strong>409 insufficient_cash · Số dư tiền mặt không đủ.</strong> Thiếu 504,00 USD cho lệnh mua AAPL · XNAS. "
            "Dòng ngày 14/10/2026 (giao dịch #tx-0182, thứ tự 7) bị âm nếu ghi lệnh này. "
            "Gắn vào ô <strong>Số lượng</strong> (details[0].field = quantity; lệnh mua thiếu tiền theo ví dụ hợp đồng).",
        )
        + banner(
            "err",
            "×",
            "<strong>409 insufficient_cash · Đổi tiền thiếu tiền nguồn.</strong> Thiếu 120,00 USD cho lệnh đổi tiền USD → VND. "
            "Gắn vào ô <strong>Số tiền nguồn</strong> (details[0].field = amount; theo ví dụ rút tiền của hợp đồng).",
        )
        + banner(
            "neutral",
            "i",
            "<strong>Phản hồi thiếu đơn vị tiền</strong> (runtime v1): hiện thông báo chung “Số dư tiền mặt không đủ cho lệnh này.”, không đoán số tiền.",
        )
        + banner(
            "err",
            "×",
            "<strong>409 insufficient_quantity · Số lượng không đủ.</strong> Thiếu 10 cổ phần AAPL cho lệnh bán. Không có đơn vị tiền.",
        )
        + '<p class="small muted">Khối này chỉ minh họa cách hiển thị lỗi POST /api/v1/portfolios/{portfolio_id}/transactions khi thiếu số dư (MT-06-10). '
        "Lệnh đang nhập ở trên không mang cảnh báo này; nó chỉ xuất hiện sau khi máy chủ trả lỗi.</p>"
        + "</div>",
        meta="HTTP 409 · mẫu cho TV3 đối chiếu MT-06-10",
    )
    states = gallery(
        [
            state("loading", "◌", "Đang tải mã theo sàn", skeleton(("w60",)), "GET assets?exchange · đang chờ"),
            state("empty", "○", "Chưa chọn sàn", "Chọn sàn để xem danh sách mã.", "exchange = null", None),
            state("error", "!", "Mã trùng nhiều sàn", "Mã có ở nhiều sàn, hãy chọn sàn trước.", "HTTP 422 · ambiguous_symbol"),
            state("missing", "—", "Không tải được danh mục mã", "Giữ lựa chọn đã nhập, thử lại sau.", "HTTP 503", btn("Thử lại", "sm")),
        ]
    )
    return page_head("Đặt giao dịch", ["<span>Sàn trước mã</span>", "<span>Chốt " + esc(ASOF) + "</span>"]) + f'<div class="stack">{grid}{example}{states}</div>'


def body_05(ctx) -> str:
    sample_rows = []
    sample_preview = PREVIEW_CASES["sample"][-1]["input"]["sample"]
    for row in sample_preview[:20]:
        i = row["row"]
        sample_rows.append(
            [
                str(i),
                f"2026-10-{(i % 28) + 1:02d}",
                ["AAPL", "VCB", "FPT", "MWG"][i % 4],
                ["buy", "sell", "dividend", "deposit"][i % 4],
                str(i + 1),
                vnd(94500) if i % 4 == 1 else usd(104),
            ]
        )
    sample = table(
        ["Dòng", "Ngày", "Mã", "Loại", "Số lượng", "Giá"],
        sample_rows,
        num=(0, 4, 5),
    )
    errors = table(
        ["Dòng", "Trường", "Mã lỗi", "Lý do"],
        [
            ["4", "symbol", "unknown_symbol", "Mã không tồn tại"],
            ["9", "quantity", "out_of_range", "Số lượng bằng 0"],
            ["13", "trade_date", "non_trading_session", "Ngày không phải phiên"],
            ["21", "fee", "too_many_decimals", "Quá số chữ số lẻ"],
            ["27", "type", "invalid_choice", "Loại không hợp lệ"],
        ],
        num=(0,),
    )
    timestamp_case = PREVIEW_CASES["import_timestamp"]
    created_at_label = vn_ts(timestamp_case["input"], timestamp_case["timezone"])
    upload = card(
        "Bước 1–2 · Tệp và xem trước",
        '<div class="form-grid">'
        + field("Mẫu ánh xạ", select(["IPRM_STANDARD · Chuẩn IPRM"]), "Mẫu đã dùng: IPRM_STANDARD")
        + field("Tệp", '<div class="row"><span class="chip outline">sao-ke-2026-10.csv</span><span class="small muted">Tên đã làm sạch, 120 ký tự tối đa</span></div>', "Chỉ đường dẫn tên tệp; không hiện đường dẫn máy")
        + "</div>"
        + '<div class="grid-3" style="margin-top:16px">'
        + kpi("Tổng dòng", "30", "Tạo lúc " + created_at_label)
        + kpi("Dòng hợp lệ", "25", "Sẽ ghi nếu xác nhận")
        + kpi("Dòng lỗi", "5", "Không ghi các dòng này")
        + "</div>"
        + '<p class="small muted" style="margin-top:12px">Lô xem trước · người tạo: Người dùng demo · SHA-256 tệp: aaaaaaaa… (rút gọn)</p>',
        meta="Trạng thái: xem trước",
    )
    ok_sample = card(
        "Dòng mẫu (tối đa 20)",
        sample + f'<p class="small muted" style="margin-top:8px">Hiển thị {len(sample_rows)} trên {len(sample_preview)} dòng mẫu. Không có dòng mẫu: “Không có dòng mẫu”.</p>',
        meta="sample là mảng, không nullable",
    )
    err_card = card("Dòng lỗi", errors, meta="ImportRowError · không phải lỗi HTTP")
    mode = card(
        "Bước 3–4 · Chế độ ghi",
        '<div class="stack">'
        + '<label class="checkline"><input type="radio" name="mode" checked> Ghi 25 dòng hợp lệ, bỏ 5 dòng lỗi (valid_only)</label>'
        + '<label class="checkline"><input type="radio" name="mode" disabled> Chỉ ghi khi không còn dòng lỗi (all_or_nothing) · không khả dụng: còn 5 dòng lỗi</label>'
        + '<div class="row">' + btn("Xác nhận ghi 25 dòng", "primary") + btn("Quay lại", "ghost") + "</div>"
        + "</div>",
    )
    history = card(
        "Lịch sử nhập",
        table(
            ["Tệp", "Tạo lúc", "Người tạo", "Trạng thái", "Hợp lệ / lỗi", "Ghi lúc"],
            [
                ["sao-ke-2026-10.csv", created_at_label, "Người dùng demo", chip("Xem trước", "warn"), "25 / 5", vn_ts(None)],
                [
                    "sao-ke-2026-09.csv",
                    vn_ts("2026-10-14T09:10:00Z"),
                    "Người dùng demo",
                    chip("Đã ghi", "ok"),
                    "30 / 0",
                    vn_ts("2026-10-14T09:12:00Z"),
                ],
                ["so-cu-loi.xlsx", vn_ts("2026-10-12T02:02:00Z"), "Người dùng demo", chip("Lỗi", "err"), "0 / 0", vn_ts(None)],
            ],
            num=(4,),
        ),
        meta="Tên tệp đã làm sạch · không đường dẫn",
    )
    states = gallery(
        [
            state("loading", "◌", "Đang phân tích tệp", skeleton(), "POST imports · đang chờ"),
            state("empty", "○", "Không có dòng mẫu", "Tệp không có dòng hợp lệ để xem trước. Đây là trạng thái hợp lệ, không phải lỗi.", "sample = []"),
            state("error", "!", "Phản hồi không đúng hợp đồng", "Thiếu trường sample. Không hiện như danh sách rỗng; báo lỗi và thử lại.", "sample null/thiếu"),
            state("error", "⊘", "Tệp quá lớn", "Tệp vượt 2 MB (2.097.152 byte). Chia nhỏ rồi tải lại.", "HTTP 413 · file_too_large · từ ứng dụng"),
            state("error", "⊘", "Thân yêu cầu quá lớn", "Nginx chặn trước khi tới ứng dụng khi thân trên 3 MB. Tệp nhập tối đa 2 MB.", "HTTP 413 · payload_too_large · ngưỡng 3 MB của Nginx"),
            state("missing", "◷", "Đã đạt giới hạn nhập", "Chờ vài phút rồi thử lại.", "HTTP 429 · rate_limited", btn("Thử lại", "sm", disabled=True)),
            state("forbidden", "⊘", "Không có quyền nhập tệp", "Danh mục này không thuộc tài khoản bạn.", "HTTP 403"),
        ]
    )
    return page_head("Nhập sao kê", meta_asof(), btn("Tải tệp mới", "primary")) + (
        f'<div class="stack">{stepper(2)}{upload}'
        f'<div class="grid-2"><div class="stack">{ok_sample}</div><div class="stack">{err_card}{mode}</div></div>'
        f"{history}{states}</div>"
    )


def body_06(ctx) -> str:
    positive, zero, missing = (case["input"] for case in PREVIEW_CASES["alpha"])
    cards = (
        '<div class="grid-3">'
        + kpi("Beta", "1,20", "Tỷ lệ · 25 quan sát · đủ dữ liệu")
        + kpi("Alpha (năm)", ratio_to_pct(positive["alpha"]), "Thẻ alpha · alpha_status = ok")
        + kpi("Tracking error", ratio_to_pct("0.03549648"), "Tỷ lệ năm")
        + kpi("Information ratio", "0,14", "Tỷ lệ")
        + kpi("Lợi suất vượt", "1,25%", "TWR danh mục − chỉ số")
        + kpi("TWR danh mục / chỉ số", "+1,80% / +1,20%", "Kỳ Tất cả")
        + "</div>"
    )
    alpha_cases = table(
        ["Ca", "alpha (JSON)", "alpha_status", "Hiển thị", "Quy tắc"],
        [
            ["Có alpha dương", '<span class="mono">' + esc(json.dumps(positive["alpha"])) + '</span>', chip(positive["alpha_status"], "ok"), "<strong>" + ratio_to_pct(positive["alpha"]) + "</strong>", "×100 một lần, 2 lẻ"],
            ["Alpha bằng 0 thật", '<span class="mono">' + esc(json.dumps(zero["alpha"])) + '</span>', chip(zero["alpha_status"], "ok"), "<strong>" + ratio_to_pct(zero["alpha"]) + "</strong>", "0 là giá trị hợp lệ"],
            ["Thiếu giá", '<span class="mono">' + esc(json.dumps(missing["alpha"])) + '</span>', chip(missing["alpha_status"], "warn"), '<span class="dash">—</span> Thiếu giá', "Hiện lý do theo alpha_status"],
        ],
    )
    chart = card(
        "Danh mục so với chỉ số",
        line_chart(
            [("Danh mục (chỉ số)", "--chart-1", SERIES_PORT), ("VN-Index mô phỏng", "--chart-3", SERIES_BENCH)],
            MONTHS,
            "Biểu đồ danh mục và chỉ số",
        ),
        meta="Chỉ số mô phỏng · " + ASOF,
    )
    note = banner(
        "neutral",
        "i",
        "Alpha đọc từ <span class=\"mono\">alpha_status</span>, không đọc <span class=\"mono\">status</span> hay <span class=\"mono\">reason</span> tổng của phân tích. "
        "Ghi chú quy đổi: số liệu quy đổi về VND theo tỷ giá ngày " + esc(ASOF) + ".",
    )
    states = gallery(
        [
            state("loading", "◌", "Đang tính chỉ số", skeleton(), "GET benchmark · đang chờ"),
            state("missing", "—", "Chưa đủ 20 cặp ngày", "Hiện 14 cặp; beta, alpha để “—” kèm lý do.", "observations = 14"),
            state("error", "!", "Chỉ số phẳng", "Phương sai bằng 0: không tính beta và IR.", "reason = zero_variance"),
            state("empty", "○", "Chưa chọn chỉ số", "Chọn một chỉ số tham chiếu để so sánh.", "benchmark = null"),
        ]
    )
    return page_head(
        "So sánh với chỉ số tham chiếu",
        ["<span>Chỉ số: VN-Index mô phỏng</span>", SIM, "<span>Chốt " + esc(ASOF) + "</span>"],
        select(["VN-Index · mô phỏng", "Chỉ số khác"], aria="Chỉ số tham chiếu")
        + select(["1 năm", "3 tháng", "Tất cả"], aria="Kỳ so sánh"),
    ) + f'<div class="stack">{note}{cards}{chart}{card("Ca kiểm alpha", alpha_cases, meta="Hai chữ số lẻ trong bản xem trước")}{states}</div>'


def body_07(ctx) -> str:
    rules = table(
        ["Mã", "Điều kiện", "Ngưỡng", "Kênh", "Trạng thái"],
        [
            ["<strong>VCB</strong>", "Giá vượt ngưỡng", "95.000 ₫", chip("In-app") + " " + chip("Email"), switch(True, "Bật quy tắc VCB")],
            ["<strong>FPT</strong>", "Tỷ trọng vượt", "35,00%", chip("In-app"), switch(False, "Bật quy tắc FPT")],
            ["Danh mục USD", "Đồng bộ giá lỗi", "—", chip("Email"), switch(True, "Bật cảnh báo đồng bộ")],
        ],
    )
    events = table(
        ["Thời điểm", "Quy tắc", "Thực tế / ngưỡng", "Giao"],
        [
            ["27/11 09:31", "VCB · giá", "95.200 ₫ / 95.000 ₫", chip("In-app", "ok")],
            ["26/11 10:15", "Danh mục USD · đồng bộ", "Lỗi / —", chip("Email không gửi được", "err") + ' <span class="small muted">vẫn có trong thông báo</span>'],
            ["25/11 14:02", "FPT · tỷ trọng", "35,00% / 35,00%", chip("Trong thời gian chờ · không kích hoạt lại", "outline")],
        ],
    )
    notifications = card(
        "Thông báo",
        '<div class="row" style="justify-content:space-between"><span class="chip warn">2 chưa đọc</span>'
        + btn("Đánh dấu đã đọc", "sm")
        + "</div>"
        + '<div class="stack" style="margin-top:12px">'
        + banner("neutral", "●", "<strong>Giá VCB chạm 95.200 ₫</strong> · 27/11 09:31")
        + banner("neutral", "●", "Báo cáo tháng 10 đã sẵn sàng · 26/11 18:02 · đã đọc")
        + "</div>",
    )
    form = card(
        "Đặt quy tắc mới",
        '<div class="form-grid">'
        + field("Loại", select(["Giá vượt ngưỡng", "Tỷ trọng vượt", "Đồng bộ giá lỗi"]))
        + field("Mã", select(["VCB · XSTC", "FPT · XSTC"]))
        + field("Ngưỡng", text_input("95000", "₫"), "Bằng ngưỡng không kích hoạt", error="Ngưỡng phải lớn hơn 0")
        + field("Kênh nhận", select(["In-app + Email", "Chỉ In-app"]))
        + "</div>"
        + '<div class="row" style="margin-top:16px">' + btn("Lưu quy tắc", "primary") + btn("Hủy", "ghost") + "</div>",
    )
    grid = f'<div class="grid-2"><div class="stack">{card("Quy tắc cảnh báo", rules)}{card("Lịch sử kích hoạt", events, meta="AlertEvent · giá trị và ngưỡng")}</div><div class="stack">{form}{notifications}</div></div>'
    states = gallery(
        [
            state("loading", "◌", "Đang tải quy tắc", skeleton(), "GET alert-rules · đang chờ"),
            state("empty", "○", "Chưa có quy tắc", "Tạo quy tắc để nhận thông báo khi giá hoặc tỷ trọng vượt ngưỡng.", "alert-rules = []", btn("Tạo quy tắc", "primary")),
            state("error", "!", "Không gửi được email", "Thông báo vẫn lưu trong ứng dụng. Thử lại sau.", "delivery = email_failed"),
            state("missing", "—", "Thiếu giá", "Không đánh giá được quy tắc khi giá thiếu.", "missing_prices", None),
        ]
    )
    return page_head("Cảnh báo và thông báo", meta_asof()) + f'<div class="stack">{grid}{states}</div>'


PAPER = ASSET_FIXTURE["paper_session"]
LOT_QTY_EXAMPLE = "150"  # cùng số lượng với B2 (FX-6, sai lô), nhưng ca VCB này không thuộc fixture FX-6
CUTOFF_HELP = "cutoff_rule: current_session trước 14:45; next_session từ 14:45 trở đi (schema đơn lệnh giấy, readOnly)"


def paper_session_text() -> str:
    """Phiên khớp lấy từ fixture (F-05): ngày phải là ngày giao dịch, không phải thứ Bảy hay Chủ nhật."""
    d = datetime.fromisoformat(PAPER["date"]).date()
    return f"Phiên {d:%d/%m/%Y} · close_time {PAPER['close_time']} ({PAPER['timezone']})"


FX6 = ASSET_FIXTURE["paper_fx6"]
PAPER_RANK = ASSET_FIXTURE["paper_rank"]


def paper_rank_cells(member: str) -> list:
    """TWR, MDD, số lệnh khớp của một thành viên FX-6. Trường không có trong fixture hiển thị —."""
    m = PAPER_RANK["members"][member]
    twr = signed_pct(m["twr"]) if m["twr"] is not None else "—"
    mdd = fmt_dec(Decimal(m["mdd"]) * 100, 2) + "%" if m["mdd"] is not None else "—"
    return [twr, mdd, m["filled_count"]]
A2 = next(o for o in FX6["orders"] if o["id"] == "A2")


def a2_fee() -> Decimal:
    """Phí mua của ca A2: quantity × giá đóng cửa của phiên khớp × buy_rate, tối thiểu fee_min (FX-6, cùng fixture)."""
    gross = Decimal(A2["quantity"]) * Decimal(A2["close_price"])
    return max(gross * Decimal(FX6["fee_buy_rate"]), Decimal(FX6["fee_min"]))


def vcb_fee_text() -> str:
    """Phí của ca minh họa riêng VCB 150 cổ phần: dùng biểu phí trong ui-preview-assets.json, không phải FX-6."""
    a = ASSETS["VCB"]
    gross = Decimal(LOT_QTY_EXAMPLE) * Decimal(a["price"])
    return vnd(max(gross * Decimal(FEE_RULE["rate"]), Decimal(FEE_RULE["min"]["VND"])))


def a2_row_reason(o: dict) -> str:
    if o["status"] == "rejected":
        return f"reject_reason = {o['reject_reason']} · không phát sinh khớp lệnh"
    if o["cutoff_rule"] == "next_session":
        return f"{o['time']} ≥ 14:45 → next_session · khớp phiên {o['fill_session'][8:]}/{o['fill_session'][5:7]} giá {vnd(Decimal(o['fill_price']))}"
    return f"Giá khớp {vnd(Decimal(o['fill_price']))} · phiên {o['fill_session'][8:]}/{o['fill_session'][5:7]} ({o['cutoff_rule']})"


def body_08(ctx) -> str:
    group = card(
        "Nhóm lớp · FX-6",
        '<div class="row" style="justify-content:space-between">'
        + '<div><div class="small muted">Mã tham gia</div><div class="mono" style="font-size:18px">LOP-FX6</div></div>'
        + '<div class="row">' + btn("Tham gia bằng mã", "ghost") + btn("Chia sẻ mã", "sm") + "</div></div>"
        + '<p class="small muted" style="margin-top:10px">3 thành viên · Danh mục giấy có nhãn “Mô phỏng”, tách khỏi danh mục thật.</p>'
        + '<div style="margin-top:12px">' + banner("sim", "◫", "Giao dịch giấy: không phải lệnh thật. Phiên khớp theo lịch XSTC mô phỏng.") + "</div>",
        meta="Tiền giấy",
    )
    order = card(
        "Đặt lệnh giấy · ca A2 FX-6",
        '<div class="form-grid">'
        + field("Mã", select(["ABC · XSTC", "VCB · XSTC", "FPT · XSTC"]))
        + field("Loại", select(["Mua", "Bán"]))
        + field("Số lượng", text_input(A2["quantity"], "cổ phần"), "Lô 100. 200.000 là bội của 100, nên lỗi của ca này là số dư tiền giấy")
        + field("Phiên dự kiến", '<div class="mono">' + esc(paper_session_text()) + "</div>", f"Đặt {A2['time']} trước cutoff 14:45 → {A2['cutoff_rule']}")
        + field("Phí dự kiến nếu khớp", '<div class="mono">' + vnd(a2_fee()) + "</div>", f"{fmt_dec(A2['quantity'], 0)} × {fmt_dec(A2['close_price'], 0)} ₫ × {FX6['fee_buy_rate']} (buy_rate FX-6), tối thiểu {fmt_dec(FX6['fee_min'], 0)} ₫. Lệnh này không khớp nên không phát sinh phí.")
        + field("Thuế dự kiến", '<div class="mono">0 ₫</div>', "Lệnh mua không có thuế bán")
        + '<div class="full">' + banner("err", "×", "Từ chối — thiếu số dư (reject_reason = insufficient_cash). Không có giao dịch khớp.") + "</div>"
        + '<div class="full">' + banner("sim", "◫", "Ca minh họa riêng, không lấy từ fixture FX-6: VCB 150 cổ phần sai lô 100 → Từ chối, reject_reason = invalid_lot_size, số lượng giữ nguyên 150. Phí " + vcb_fee_text() + " = 150 × 94.500 ₫ × 0,001, tối thiểu 1.000 ₫ (ui-preview-assets.json).") + "</div>"
        + "</div>"
        + '<div class="row" style="margin-top:16px">' + btn("Đặt lệnh giấy", "primary") + "</div>",
    )
    orders = table(
        ["Thời điểm", "Mã", "Loại", "Số lượng", "Trạng thái", "Lý do"],
        [
            [
                f"{o['date'][8:]}/{o['date'][5:7]} {o['time']}",
                "ABC",
                "Mua" if o["side"] == "buy" else "Bán",
                fmt_dec(o["quantity"], 0),
                chip("Đã khớp", "ok") if o["status"] == "filled" else chip("Từ chối", "err"),
                a2_row_reason(o),
            ]
            for o in FX6["orders"]
        ],
        num=(3,),
    )
    board = table(
        ["Hạng", "Thành viên", "TWR", "MDD", "Số lệnh khớp"],
        [
            [str(i), f"Thành viên {m}", *paper_rank_cells(m)]
            for i, m in enumerate(PAPER_RANK["rank_order"], start=1)
        ],
        num=(0, 2, 3, 4),
    )
    board_card = card("Bảng xếp hạng", board, meta="Không hiện nắm giữ của thành viên khác")
    states = gallery(
        [
            state("empty", "○", "Chưa tham gia nhóm nào", "Nhập mã nhóm hoặc tạo nhóm mới để đặt lệnh giấy.", "paper-groups = []", btn("Tham gia bằng mã", "primary")),
            state("forbidden", "⊘", "Không tìm thấy nhóm", "Nhóm này không tồn tại hoặc bạn không phải thành viên.", "HTTP 404 · người ngoài nhóm"),
            state("missing", "—", "Phiên đã đóng", "Lệnh đặt từ 14:45 trở đi (bằng hoặc sau cutoff) khớp phiên kế tiếp.", "cutoff_rule = next_session"),
            state("error", "×", "Lệnh Từ chối", "Số dư tiền giấy không đủ. Lệnh được lưu với trạng thái Từ chối, số lượng giữ nguyên.", "status = rejected · reject_reason = insufficient_cash"),
        ]
    )
    return page_head("Giao dịch giấy và xếp hạng", ["<span>Mô phỏng</span>", SIM]) + (
        f'<div class="stack">{group}<div class="grid-2"><div class="stack">{order}{card("Lệnh giấy", orders)}</div>'
        f'<div class="stack">{board_card}</div></div>{states}</div>'
    )


def body_09(ctx) -> str:
    create = card(
        "Tạo báo cáo",
        '<div class="form-grid">'
        + field("Kỳ", select(["Tháng 10/2026", "Tháng 11/2026 (đến 27/11)", "Tùy chọn"]))
        + field("Định dạng", '<div class="row"><label class="checkline"><input type="radio" name="fmt" checked> PDF</label><label class="checkline"><input type="radio" name="fmt"> XLSX</label></div>')
        + '<div class="full"><label class="checkline"><input type="checkbox" checked> Kèm tóm tắt AI (nội dung có câu miễn trừ)</label></div>'
        + "</div>"
        + '<div class="stack" style="margin-top:12px">' + disclaimer() + "</div>"
        + '<div class="row" style="margin-top:16px">' + btn("Tạo báo cáo", "primary") + "</div>",
    )
    jobs = table(
        ["Mã job", "Kỳ", "Định dạng", "Trạng thái", "Dung lượng", "SHA-256 tệp", "Hành động"],
        [
            ["rpt-2041", "10/2026", "PDF", chip("Sẵn sàng", "ok"), "1,2 MB", "7f3a9c…e21b", btn("Tải về", "sm")],
            ["rpt-2042", "11/2026", "XLSX", chip("Đang chạy", "warn"), "—", "—", btn("Đang tạo", "sm", disabled=True)],
            ["rpt-2039", "09/2026", "PDF", chip("Lỗi", "err"), "—", "—", btn("Thử lại", "sm")],
        ],
        num=(4,),
    )
    failure = banner("err", "×", "<strong>rpt-2039 không tạo được.</strong> Lý do: dữ liệu giá kỳ 09/2026 thiếu 2 ngày. Tạo lại sau khi có đủ giá.")
    states = gallery(
        [
            state("loading", "◌", "Đang xếp hàng", skeleton(("w60", "w40")), "ReportJob · queued"),
            state("empty", "○", "Chưa có báo cáo", "Tạo báo cáo đầu tiên để xem tại đây.", "reports = []"),
            state("error", "!", "Dịch vụ báo cáo tạm ngưng", "Thử lại sau ít phút. Các báo cáo đã tạo vẫn tải được.", "HTTP 503"),
            state("forbidden", "⊘", "Không có quyền", "Báo cáo của danh mục này không thuộc tài khoản bạn.", "HTTP 403"),
        ]
    )
    # Danh sách báo cáo dùng toàn chiều rộng: cột SHA-256 và nút hành động phải thấy ngay ở 1440px.
    list_card = card("Danh sách báo cáo", jobs, meta="SHA-256 để kiểm tệp")
    return page_head("Báo cáo và tải tệp", meta_asof()) + (
        f'<div class="stack">{failure}{create}{list_card}{states}</div>'
    )


def body_10(ctx) -> str:
    toggle = card(
        "Hồ sơ · Trợ lý AI",
        '<div class="stack">'
        + '<div class="row" style="justify-content:space-between">' + switch(False, "Bật trợ lý AI") + chip("Mặc định tắt", "outline") + "</div>"
        + '<p class="small muted">Khi bật, trợ lý gửi số liệu đã tổng hợp của danh mục và tin tức mô phỏng. Không gửi mật khẩu, email hay số tài khoản.</p>'
        + '<div class="small muted">Còn 14/20 lượt hôm nay · đặt lại lúc 00:00</div>'
        + "</div>",
    )
    summary = card(
        "Tóm tắt AI · Dashboard",
        '<div class="stack">'
        + '<h3>Danh mục USD tăng 1,80% kỳ Tất cả, phần lớn từ AAPL</h3>'
        + '<ul class="small" style="margin:0;padding-left:18px;display:grid;gap:8px">'
        + '<li>Danh mục tăng 1,80% kỳ Tất cả. <span class="chip outline">Dữ kiện 1: TWR 1,80% · 27/11/2026</span></li>'
        + '<li>Lãi do giá 18,00 USD từ AAPL. <span class="chip outline">Dữ kiện 2: lãi giá · 27/11/2026</span></li>'
        + "</ul>"
        + '<div class="banner warn"><span class="glyph">!</span><div><strong>Dữ liệu còn thiếu:</strong> 3 ngày giá AAPL trong kỳ; không tính được beta.</div></div>'
        + disclaimer()
        + '<div class="row">' + btn("Tạo tóm tắt", "primary") + btn("Hữu ích", "ghost") + btn("Chưa hữu ích", "ghost") + "</div>"
        + '<div class="small muted">Còn 14/20 lượt hôm nay</div>'
        + "</div>",
        meta="Mỗi câu có dữ kiện dẫn",
    )
    news = card(
        "Tin tức",
        table(
            ["Tiêu đề", "Nguồn", "Thời điểm", "Mã", "Nhãn"],
            [
                ["Tin mẫu về nhóm ngân hàng", "fixture", "26/11 08:00", "VCB", chip("Mô phỏng", "sim")],
                ["Tin mẫu về nhóm công nghệ", "fixture", "25/11 15:30", "FPT, AAPL", chip("Mô phỏng", "sim")],
            ],
        )
        + '<div style="margin-top:12px">' + disclaimer() + "</div>",
        meta="Tab Tin tức · nguồn và link",
    )
    states = gallery(
        [
            state("empty", "○", "Chưa bật trợ lý", "Bật trợ lý để tạo tóm tắt và xem tin.", "assistant_disabled · 403", btn("Bật trợ lý AI", "primary")),
            state("missing", "◷", "Đã dùng đủ 20 lượt hôm nay", "Thử lại vào ngày mai. Nút tạo tóm tắt đã ẩn.", "HTTP 429 · remaining = 0", None),
            state("error", "⊘", "Trợ lý tạm ngưng", "Tính năng AI đang bảo trì. Phần còn lại của ứng dụng vẫn dùng được.", "HTTP 503"),
            state("error", "!", "Tóm tắt không đạt kiểm tra", "Nội dung không được hiển thị. Thử tạo lại.", "HTTP 422 · ai_output_rejected"),
        ]
    )
    return page_head("Trợ lý AI, dữ kiện và tin tức", meta_asof()) + (
        f'<div class="stack"><div class="grid-2"><div class="stack">{toggle}</div><div class="stack">{summary}</div></div>'
        f'{news}{states}</div>'
    )


def body_11(ctx) -> str:
    login = card(
        "Đăng nhập",
        level="h1",
        body='<div class="stack">'
        + banner("warn", "!", "Email hoặc mật khẩu chưa đúng. Hãy kiểm tra lại.")
        + field("Email", text_input("", "ten@vi-du.vn", kind="email"))
        + field("Mật khẩu", text_input("", "Nhập mật khẩu", kind="password"))
        + '<div class="row" style="justify-content:space-between"><label class="checkline"><input type="checkbox"> Ghi nhớ thiết bị này</label><span class="small"><a href="#">Quên mật khẩu?</a></span></div>'
        + btn("Đăng nhập", "primary")
        + '<p class="small muted" style="text-align:center">Chưa có tài khoản? <a href="#">Tạo tài khoản</a></p>'
        + "</div>",
    )
    states_html = gallery(
        [
            state("loading", "◌", "Đang đăng nhập", skeleton(("w60",)), "POST auth/login · đang chờ"),
            state("error", "!", "Đăng nhập sai nhiều lần", "Thử lại sau ít phút.", "HTTP 429 · too_many_attempts"),
            state("missing", "◷", "Phiên đã hết hạn", "Hãy đăng nhập lại để tiếp tục.", "HTTP 401 · session_expired"),
        ]
    )
    return (
        f'<div class="login-wrap"><div class="stack login-card">'
        f'<div class="brand" style="justify-content:center;margin-bottom:8px"><span class="brand-mark">IP</span>'
        f'<span>IPRM <small>v2 · nguyên mẫu</small></span></div>{login}</div></div>{states_html}'
    )


# ---------------------------------------------------------------- khung trang
SCREENS = [
    dict(n=1, slug="tong-quan", title="Tổng quan danh mục", nav="TQ", ids="SCR-V2-01, 04, 05",
         mt="MT-01-*, MT-04-04/05, MT-05-*", body=body_01, bottom=True, nav_label="Tổng quan"),
    dict(n=2, slug="chi-tiet-danh-muc", title="Chi tiết danh mục, nắm giữ và biểu đồ", nav="DM",
         ids="SCR-V2-03, 05", mt="MT-03-*, MT-04-*, MT-05-06/07", body=body_02, bottom=False, nav_label="Danh mục"),
    dict(n=3, slug="bang-gia-theo-doi", title="Bảng giá, theo dõi và bộ lọc", nav="BG",
         ids="SCR-V2-10, 11", mt="MT-10-*, MT-11-*", body=body_03, bottom=True, nav_label="Bảng giá"),
    dict(n=4, slug="dat-giao-dich", title="Đặt giao dịch", nav="GD", ids="SCR-V2-06",
         mt="MT-06-04, MT-06-09, MT-06-10", body=body_04, bottom=True, nav_label="Giao dịch"),
    dict(n=5, slug="nhap-sao-ke", title="Nhập sao kê và xem trước dòng lỗi", nav="SK",
         ids="SCR-V2-08, 09", mt="MT-08-05/06, MT-09-01", body=body_05, bottom=False, nav_label="Nhập sao kê"),
    dict(n=6, slug="so-sanh-chi-so", title="So sánh với chỉ số tham chiếu", nav="SS",
         ids="SCR-V2-12", mt="MT-12-*, MT-05-07", body=body_06, bottom=False, nav_label="So sánh chỉ số"),
    dict(n=7, slug="canh-bao-thong-bao", title="Cảnh báo và thông báo", nav="CB",
         ids="SCR-V2-13, 14, 15", mt="MT-13-*, MT-14-*, MT-15-*", body=body_07, bottom=True, nav_label="Cảnh báo"),
    dict(n=8, slug="giao-dich-giay-xep-hang", title="Giao dịch giấy và bảng xếp hạng", nav="GG",
         ids="SCR-V2-16, 17, 18", mt="MT-16-*, MT-17-*, MT-18-*", body=body_08, bottom=False, nav_label="Giao dịch giấy"),
    dict(n=9, slug="bao-cao", title="Báo cáo và tải tệp", nav="BC", ids="SCR-V2-19",
         mt="MT-19-*", body=body_09, bottom=False, nav_label="Báo cáo"),
    dict(n=10, slug="tro-ly-ai-tin-tuc", title="Trợ lý AI, dữ kiện và tin tức", nav="AI",
         ids="SCR-V2-07, 20, 21", mt="MT-07-*, MT-20-*, MT-21-*", body=body_10, bottom=True, nav_label="Trợ lý AI"),
    dict(n=11, slug="dang-nhap", title="Đăng nhập", nav="DN", ids="Màn đăng nhập v1 (vẽ lại)",
         mt="Không có dòng trường riêng", body=body_11, bottom=False, nav_label="Đăng nhập"),
]

SIDEBAR_ITEMS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
BOTTOM_ITEMS = [1, 3, 4, 7, 10]


# Script nhỏ, không gọi mạng: chọn sàn lọc mã, tab dùng mũi tên/Home/End, switch bật-tắt bằng nút.
_SCRIPT = r"""
(function () {
  var MA = __MA__;
  var DATA = __DATA__;
  var EX = DATA.exchanges, AS = DATA.assets, FEE = DATA.fee;
  var san = document.querySelector('select[data-role="san"]');
  var ma = document.querySelector('select[data-role="ma"]');
  var qty = document.getElementById('qty-input');
  var qtyErr = document.getElementById('qty-err');
  var px = document.getElementById('px-input');
  var pxErr = document.getElementById('px-err');
  var pxUnit = document.querySelector('[data-role="px-unit"]');
  var pxHelp = document.getElementById('px-help');
  var pxPrev = document.getElementById('px-prev');
  var qtyPrev = document.getElementById('qty-prev');
  var fxAmt = document.getElementById('fx-amt-input');
  var fxAmtErr = document.getElementById('fx-amt-err');
  var fxAmtPrev = document.getElementById('fx-amt-prev');
  var fxFee = document.getElementById('fx-fee-input');
  var fxFeeErr = document.getElementById('fx-fee-err');
  var fxRate = document.getElementById('fx-rate-input');
  var fxRateErr = document.getElementById('fx-rate-err');
  var fxTarget = document.getElementById('fx-target');
  var sessHelp = document.getElementById('session-help');
  var lotWarn = document.getElementById('lot-warn');
  var lotQty = document.querySelector('[data-role="lot-qty"]');
  var feeOut = document.getElementById('fee-out');
  var taxOut = document.getElementById('tax-out');
  var helpSet = document.getElementById('ma-help-set');
  var helpNone = document.getElementById('ma-help-none');

  function opt(value, text) {
    var o = document.createElement('option');
    o.value = value;
    o.textContent = text;
    return o;
  }
  // Số kiểu Việt Nam: VND 0 lẻ, chấm nghìn; USD 2 lẻ, phẩy thập phân.
  function dpOf(cur) { return cur === 'VND' ? 0 : 2; }
  function fmt(v, dp) {
    var p = Math.abs(v).toFixed(dp).split('.');
    p[0] = p[0].replace(/\B(?=(\d{3})+(?!\d))/g, '.');
    return (v < 0 ? '−' : '') + p.join(',');
  }
  function money(v, cur) { return fmt(v, dpOf(cur)) + (cur === 'VND' ? ' ₫' : ' USD'); }
  function roundTo(v, cur) { var k = cur === 'VND' ? 1 : 100; return Math.round(v * k) / k; }
  // Quy ước vi-VN (LĐ-UI-08) cho mọi ô số: "." là nhóm nghìn, "," là phần thập phân.
  // dp là số chữ số lẻ tối đa của trường; allowZero cho phép 0 (phí).
  var GROUP_MSG = 'Dùng dấu phẩy cho phần thập phân, ví dụ 1,5';
  function parseVi(text, dp, label, allowZero) {
    var s = String(text).trim();
    var low = label.charAt(0).toLowerCase() + label.slice(1);
    if (s === '') return { ok: false, msg: 'Nhập ' + low };
    if (s.charAt(0) === '-') return { ok: false, msg: label + ' không được âm' };
    if (!/^[0-9.,]+$/.test(s)) return { ok: false, msg: label + ' chỉ gồm chữ số, dấu chấm nhóm nghìn và dấu phẩy' };
    var parts = s.split(',');
    if (parts.length > 2) return { ok: false, msg: 'Chỉ dùng một dấu phẩy thập phân' };
    var ip = parts[0];
    var dec = parts.length === 2 ? parts[1] : '';
    if (ip.indexOf('.') >= 0 && !/^\d{1,3}(\.\d{3})+$/.test(ip)) return { ok: false, msg: GROUP_MSG };
    if (dec.indexOf('.') >= 0) return { ok: false, msg: GROUP_MSG };
    var digits = ip.replace(/\./g, '');
    if (digits === '') return { ok: false, msg: 'Thêm chữ số trước dấu phẩy, ví dụ 0,5' };
    if (digits.length > 12) return { ok: false, msg: label + ' tối đa 12 chữ số phần nguyên' };
    if (parts.length === 2 && dec === '') return { ok: false, msg: 'Nhập chữ số sau dấu phẩy hoặc bỏ dấu' };
    if (dec.length > dp) return { ok: false, msg: dp === 0 ? label + ' là số nguyên' : label + ' tối đa ' + dp + ' chữ số lẻ' };
    var v = Number(digits + (dec ? '.' + dec : ''));
    if (v === 0 && !allowZero) return { ok: false, msg: label + ' phải lớn hơn 0' };
    return { ok: true, value: v };
  }
  // Số chữ số lẻ theo tiền: VND 0 lẻ; USD giá tối đa 4 lẻ, hiển thị tối thiểu 2 lẻ.
  function priceDp(cur) { return cur === 'VND' ? { max: 0, min: 0, dp: 0 } : { max: 4, min: 2, dp: 4 }; }
  function parsePrice(text, cur) {
    return parseVi(text, priceDp(cur).dp, cur === 'VND' ? 'Giá VND' : 'Giá USD', false);
  }
  // Hiển thị theo trường: nhóm nghìn bằng dấu chấm, phần lẻ bằng dấu phẩy, từ minDp đến maxDp chữ số lẻ.
  function fmtMin(v, maxDp, minDp) {
    var p = v.toFixed(maxDp).split('.');
    var dec = p[1] || '';
    while (dec.length > minDp && dec.charAt(dec.length - 1) === '0') dec = dec.slice(0, -1);
    p[0] = p[0].replace(/\B(?=(\d{3})+(?!\d))/g, '.');
    return dec.length ? p[0] + ',' + dec : p[0];
  }
  // Dòng xem trước dưới ô: số được hiển thị là đúng số dùng để tính phí và thuế.
  function setPrev(el, text) {
    el.textContent = text;
    el.hidden = !text;
  }
  // Số lượng theo hợp đồng (quantity): số dương, phần nguyên tối đa 12 chữ số, tối đa 6 chữ số lẻ (vi-VN).
  function parseQty(text) { return parseVi(text, 6, 'Số lượng', false); }
  // Thông báo lỗi nằm ngay cạnh ô nhập; ô sai có aria-invalid để đọc màn hình báo đúng.
  function setErr(el, input, msg) {
    if (msg) {
      el.textContent = msg;
      el.hidden = false;
      input.classList.add('is-invalid');
      input.setAttribute('aria-invalid', 'true');
    } else {
      el.textContent = '';
      el.hidden = true;
      input.classList.remove('is-invalid');
      input.removeAttribute('aria-invalid');
    }
  }

  // Làm mới nhãn đơn vị, gợi ý phiên, lỗi và phí/thuế dự kiến theo mã đang chọn.
  // Phí và thuế dùng giá và số lượng đủ độ chính xác đã nhập; chỉ làm tròn khi hiển thị.
  function refresh() {
    var a = AS[ma.value];
    var sanCur = EX[san.value] ? EX[san.value].currency : '';
    var cur = a ? EX[a.exchange].currency : sanCur;
    if (pxUnit) pxUnit.textContent = cur || '—';
    sessHelp.textContent = EX[san.value] ? EX[san.value].session : 'Chọn sàn để xác định phiên giao dịch';
    var q = parseQty(qty.value);
    setErr(qtyErr, qty, q.ok ? '' : q.msg);
    setPrev(qtyPrev, q.ok ? 'Xem trước: ' + fmtMin(q.value, 6, 0) + ' cổ phần · số dùng để tính phí và thuế' : '');
    lotWarn.hidden = !(q.ok && q.value % 100 !== 0);
    if (lotQty) lotQty.textContent = qty.value.trim();
    if (!a) {
      pxHelp.textContent = 'Chọn mã để xem giá';
      px.placeholder = 'Chọn mã trước';
      setErr(pxErr, px, '');
      setPrev(pxPrev, '');
      feeOut.textContent = '—';
      taxOut.textContent = '—';
      return;
    }
    var pd = priceDp(cur);
    pxHelp.textContent = cur + ' / cổ phần · sàn ' + EX[a.exchange].name
      + (cur === 'USD' ? ' · dấu phẩy thập phân, tối đa 4 chữ số lẻ' : ' · số nguyên');
    if (a.price === null) {
      px.value = '';
      px.placeholder = 'Chưa có giá mô phỏng';
      setErr(pxErr, px, '');
      setPrev(pxPrev, '');
      feeOut.textContent = '—';
      taxOut.textContent = '—';
      return;
    }
    px.placeholder = '';
    var p = parsePrice(px.value, cur);
    setErr(pxErr, px, p.ok ? '' : p.msg);
    setPrev(pxPrev, p.ok ? 'Xem trước: ' + fmtMin(p.value, pd.max, pd.min) + ' ' + cur + ' / cổ phần · số dùng để tính phí và thuế' : '');
    if (!p.ok || !q.ok) {
      feeOut.textContent = '—';
      taxOut.textContent = '—';
      return;
    }
    var gross = q.value * p.value;
    var fee = Math.max(gross * Number(FEE.rate), Number(FEE.min[cur]));
    feeOut.textContent = money(roundTo(fee, cur), cur);
    taxOut.textContent = money(roundTo(gross * Number(a.tax_rate), cur), cur);
  }

  // Đổi mã: điền giá của đúng mã đó từ fixture (không giữ giá của mã cũ).
  function fillPrice() {
    var a = AS[ma.value];
    if (a && a.price !== null) {
      var pd = priceDp(EX[a.exchange].currency);
      px.value = fmtMin(Number(a.price), pd.max, pd.min);
    } else {
      px.value = '';
    }
    refresh();
  }

  // Đổi sàn: mã của sàn cũ không còn hợp lệ, nên trở về trạng thái chưa chọn mã.
  function syncMa() {
    var ex = san.value;
    ma.innerHTML = '';
    if (!ex) {
      ma.appendChild(opt('', 'Chọn sàn trước'));
      ma.disabled = true;
    } else {
      ma.disabled = false;
      ma.appendChild(opt('', 'Chọn mã của sàn'));
      (MA[ex] || []).forEach(function (p) { ma.appendChild(opt(p[0], p[1])); });
    }
    ma.value = '';
    if (helpSet) helpSet.hidden = !ex;
    if (helpNone) helpNone.hidden = !!ex;
    fillPrice();
  }
  // Đổi tiền: số tiền, phí và tỷ giá theo vi-VN; tiền đích tính từ đúng các số đã hợp lệ (USD → VND, nhân).
  function refreshFx() {
    var a = parseVi(fxAmt.value, 2, 'Số tiền nguồn', false);
    setErr(fxAmtErr, fxAmt, a.ok ? '' : a.msg);
    setPrev(fxAmtPrev, a.ok ? 'Xem trước: ' + fmtMin(a.value, 2, 2) + ' USD · số dùng để tính tiền đích' : '');
    var f = parseVi(fxFee.value, 2, 'Phí', true);
    setErr(fxFeeErr, fxFee, f.ok ? '' : f.msg);
    var r = parseVi(fxRate.value, 8, 'Tỷ giá', false);
    setErr(fxRateErr, fxRate, r.ok ? '' : r.msg);
    fxTarget.textContent = a.ok && r.ok ? money(roundTo(a.value * r.value, 'VND'), 'VND') : '—';
  }

  if (san && ma) {
    san.addEventListener('change', syncMa);
    ma.addEventListener('change', fillPrice);
    qty.addEventListener('input', refresh);
    qty.addEventListener('blur', function () {
      var q = parseQty(qty.value);
      if (q.ok) qty.value = fmtMin(q.value, 6, 0);
      refresh();
    });
    px.addEventListener('input', refresh);
    px.addEventListener('blur', function () {
      var a = AS[ma.value];
      if (a) {
        var cur = EX[a.exchange].currency;
        var pd = priceDp(cur);
        var p = parsePrice(px.value, cur);
        if (p.ok) px.value = fmtMin(p.value, pd.max, pd.min);
      }
      refresh();
    });
  }
  fxAmt.addEventListener('input', refreshFx);
  fxAmt.addEventListener('blur', function () {
    var a = parseVi(fxAmt.value, 2, 'Số tiền nguồn', false);
    if (a.ok) fxAmt.value = fmtMin(a.value, 2, 2);
    refreshFx();
  });
  fxFee.addEventListener('input', refreshFx);
  fxFee.addEventListener('blur', function () {
    var f = parseVi(fxFee.value, 2, 'Phí', true);
    if (f.ok) fxFee.value = fmtMin(f.value, 2, 2);
    refreshFx();
  });
  fxRate.addEventListener('input', refreshFx);
  fxRate.addEventListener('blur', function () {
    var r = parseVi(fxRate.value, 8, 'Tỷ giá', false);
    if (r.ok) fxRate.value = fmtMin(r.value, 8, 0);
    refreshFx();
  });
  refresh();
  refreshFx();

  document.querySelectorAll('[role="tablist"]').forEach(function (list) {
    var tabs = Array.prototype.slice.call(list.querySelectorAll('[role="tab"]'));
    function show(tab) {
      tabs.forEach(function (t) {
        var on = t === tab;
        t.setAttribute('aria-selected', on ? 'true' : 'false');
        t.tabIndex = on ? 0 : -1;
        var p = document.getElementById(t.getAttribute('aria-controls'));
        if (p) p.hidden = !on;
      });
    }
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { show(t); });
      t.addEventListener('keydown', function (e) {
        var j = null;
        if (e.key === 'ArrowRight') j = (i + 1) % tabs.length;
        else if (e.key === 'ArrowLeft') j = (i - 1 + tabs.length) % tabs.length;
        else if (e.key === 'Home') j = 0;
        else if (e.key === 'End') j = tabs.length - 1;
        if (j === null) return;
        e.preventDefault();
        show(tabs[j]);
        tabs[j].focus();
      });
    });
  });

  document.querySelectorAll('[role="switch"]').forEach(function (s) {
    s.addEventListener('click', function () {
      var on = s.getAttribute('aria-checked') !== 'true';
      s.setAttribute('aria-checked', on ? 'true' : 'false');
      s.classList.toggle('on', on);
      s.querySelector('.state-txt').textContent = on ? 'Bật' : 'Tắt';
    });
  });
})();
"""


def script_tag() -> str:
    js = _SCRIPT.replace("__MA__", json.dumps(MA_BY_SAN, ensure_ascii=False)).replace(
        "__DATA__", json.dumps(ASSET_DATA, ensure_ascii=False)
    )
    return f"<script>{js}</script>\n"


def page_name(idx: int, screen: dict, theme: str, vp: str) -> str:
    return f"{idx:02d}-{screen['slug']}-{theme}-{vp}.html"


def theme_label(theme: str) -> str:
    return dict(THEMES)[theme]


def vp_label(vp: str) -> str:
    return dict(VIEWPORTS)[vp]


def nav_html(active_idx: int, theme: str, vp: str) -> str:
    def link(i: int, label: str) -> str:
        scr = SCREENS[i - 1]
        cur = ' aria-current="page"' if i == active_idx else ""
        href = page_name(i, scr, theme, vp)
        return f'<a class="nav-link" href="{href}"{cur}><span class="nav-glyph" aria-hidden="true">{esc(scr["nav"])}</span>{esc(label)}</a>'

    side = ['<aside class="sidebar" aria-label="Điều hướng chính">', '<div class="group-label">Danh mục</div>']
    for i in SIDEBAR_ITEMS:
        side.append(link(i, SCREENS[i - 1]["nav_label"]))
    side.append('<div class="group-label">Tài khoản</div>')
    side.append(link(11, "Đăng nhập"))
    side.append("</aside>")

    bottom = ['<nav class="bottomnav" aria-label="Điều hướng nhanh">']
    for i in BOTTOM_ITEMS:
        scr = SCREENS[i - 1]
        cur = ' aria-current="page"' if i == active_idx else ""
        href = page_name(i, scr, theme, vp)
        short = {1: "Tổng quan", 3: "Bảng giá", 4: "Giao dịch", 7: "Cảnh báo", 10: "Trợ lý"}[i]
        bottom.append(
            f'<a href="{href}"{cur}><span class="nav-glyph" aria-hidden="true">{esc(scr["nav"])}</span>{esc(short)}</a>'
        )
    bottom.append("</nav>")
    return "".join(side) + "".join(bottom)


def page_html(idx: int, screen: dict, theme: str, vp: str) -> str:
    ctx = {"theme": theme, "vp": vp}
    reset_ids()
    main_html = screen["body"](ctx)
    name = page_name(idx, screen, theme, vp)
    other_theme = "light" if theme == "dark" else "dark"
    other_vp = "mobile" if vp == "desktop" else "desktop"
    swap_theme = page_name(idx, screen, other_theme, vp)
    swap_vp = page_name(idx, screen, theme, other_vp)
    strip = (
        f'<div class="review-strip" role="note"><strong>G-UI0 · {idx:02d} {esc(screen["title"])}</strong>'
        f'<span>Chủ đề: {esc(theme_label(theme))}</span><span>Cỡ: {esc(vp_label(vp))}</span>'
        f'<span>Màn hình: {esc(screen["ids"])}</span><span>Ma trận: {esc(screen["mt"])}</span>'
        f'<nav aria-label="Đổi tổ hợp"><a href="{swap_theme}">Đổi sang chủ đề {esc(theme_label(other_theme).lower())}</a>'
        f'<a href="{swap_vp}">Đổi sang {esc(vp_label(other_vp))}</a><a href="../index.html">Mục lục</a></nav></div>'
    )
    topbar = (
        '<header class="topbar"><div class="brand"><span class="brand-mark">IP</span>'
        '<span>IPRM <small>v2 · nguyên mẫu</small></span></div>'
        '<label class="search"><span class="sr-only" style="position:absolute;left:-9999px">Tìm mã hoặc danh mục</span>'
        '<input type="text" placeholder="Tìm mã, danh mục…" aria-label="Tìm mã hoặc danh mục"></label>'
        '<div class="topbar-end"><span class="chip sim">Mô phỏng</span>'
        '<button type="button" class="btn ghost sm" aria-label="Thông báo, 2 chưa đọc">Chuông · 2</button>'
        '<span class="avatar" aria-hidden="true">N</span></div></header>'
    )
    return (
        "<!doctype html>\n"
        f'<html lang="vi" data-theme="{theme}">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{idx:02d} · {esc(screen['title'])} · {esc(theme_label(theme))} · {esc(vp_label(vp))} — IPRM v2 G-UI0</title>\n"
        '<link rel="stylesheet" href="../src/tokens.css">\n<link rel="stylesheet" href="../src/app.css">\n'
        "</head>\n"
        f'<body class="vp-{vp}">\n{strip}\n<div class="app">\n{topbar}\n<div class="shell">\n'
        f'{nav_html(idx, theme, vp)}\n<main id="main" class="content">\n{main_html}\n</main>\n'
        "</div>\n</div>\n" + script_tag() + "</body>\n</html>\n"
    )


def index_html() -> str:
    rows = []
    for idx, screen in enumerate(SCREENS, start=1):
        links = []
        for theme, t_label in THEMES:
            for vp, v_label in VIEWPORTS:
                href = f"proto/{page_name(idx, screen, theme, vp)}"
                links.append(f'<a class="btn sm" href="{href}">{esc(t_label)} · {esc(v_label)}</a>')
        rows.append(
            f"<tr><td><strong>{idx:02d}</strong></td><td>{esc(screen['title'])}</td>"
            f'<td class="mono">{esc(screen["ids"])}</td><td class="mono">{esc(screen["mt"])}</td>'
            f'<td><div class="row">{"".join(links)}</div></td></tr>'
        )
    table_html = (
        '<div class="table-wrap"><table><thead><tr><th>Số</th><th>Màn hình</th><th>Màn hình v2</th>'
        "<th>Dòng ma trận</th><th>Mở đúng tổ hợp (44)</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )
    return (
        "<!doctype html>\n"
        '<html lang="vi" data-theme="light">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>G-UI0 · Mục lục nguyên mẫu IPRM v2 (44 tổ hợp)</title>\n"
        '<link rel="stylesheet" href="src/tokens.css">\n<link rel="stylesheet" href="src/app.css">\n'
        "</head>\n<body class=\"vp-desktop\">\n"
        '<div class="review-strip"><strong>G-UI0-IMP-02 · Mục lục</strong><span>Dữ liệu mô phỏng · không kết nối API</span>'
        '<nav><a href="thanh-phan.html">Token và thành phần</a><a href="README.md">README</a></nav></div>\n'
        '<main class="content" style="max-width:1280px;margin:0 auto">\n'
        '<div class="page-head"><div><h1>Nguyên mẫu IPRM v2 · 11 màn × tối/sáng × desktop/mobile</h1>'
        '<p class="muted" style="margin-top:6px">44 tổ hợp. Mở một liên kết để xem đúng màn hình, chủ đề và cỡ màn. '
        'Mỗi trang có nhãn rà soát ở đầu để đối chiếu với ma trận UI ↔ API.</p></div></div>\n'
        + banner("neutral", "i", "Nguyên mẫu độc lập: không thay đổi ứng dụng v1 và không gọi API. Số liệu và trạng thái là mô phỏng để rà soát thiết kế.")
        + '\n<div class="stack" style="margin-top:16px">'
        + card("Danh sách 11 màn hình", table_html, meta="Mỗi màn 4 tổ hợp")
        + "</div>\n</main>\n</body>\n</html>\n"
    )


def components_html(tokens: dict) -> str:
    reset_ids()

    def swatches(theme: str) -> str:
        vals = tokens[theme]
        keys = [
            "bg", "surface", "surface-2", "surface-3", "text", "text-2", "text-3", "accent", "up", "down", "ref",
            "ceil", "floor", "focus", "warn-bg", "err-bg", "ok-bg", "sim-bg",
        ]
        rows = []
        for k in keys:
            v = vals.get(f"--{k}", "")
            rows.append(
                f'<tr><td class="mono">--{esc(k)}</td><td><span style="display:inline-block;width:28px;height:16px;'
                f'border-radius:4px;border:1px solid var(--line-strong);background:{esc(v)};vertical-align:middle"></span>'
                f' <span class="mono">{esc(v)}</span></td></tr>'
            )
        return "<table><thead><tr><th>Token</th><th>Giá trị</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"

    def sample_block(theme: str) -> str:
        return (
            f'<section data-theme="{theme}" style="background:var(--bg);color:var(--text);padding:16px;border-radius:12px">'
            f'<h2>{esc(theme_label(theme))}</h2>'
            '<div class="stack" style="margin-top:12px">'
            '<div class="row">' + btn("Thêm giao dịch", "primary") + btn("Tùy chọn", "") + btn("Xóa", "danger") + btn("Vô hiệu", "", disabled=True) + "</div>"
            '<div class="row"><span class="up">▲ Tăng +2,27%</span><span class="down">▼ Giảm −0,61%</span><span class="ref">◆ 27.150 ₫ Tham chiếu</span>'
            '<span class="ceil">T Trần 52.000 ₫</span><span class="floor">S Sàn 61.000 ₫</span></div>'
            '<div class="row">' + chip("Dữ liệu mô phỏng", "sim") + chip("Đủ dữ liệu", "ok") + chip("Thiếu tỷ giá", "warn") + chip("Lỗi", "err") + "</div>"
            '<div class="grid-2">'
            + field("Số lượng", text_input("5", "cổ phần"), "Chỉ cảnh báo lô")
            + field("Mã lỗi", text_input("", "", invalid=True), error="Thiếu 504,00 USD")
            + "</div>"
            '<div class="row"><span class="btn" aria-hidden="true" style="outline:3px solid var(--focus);outline-offset:2px">Mẫu vòng focus (minh họa tĩnh)</span>'
            '<button type="button" class="btn">Nhấn Tab để xem vòng focus thật</button>' + switch(True, "Bật") + "</div>"
            + banner("warn", "!", "Cảnh báo: số lượng chưa đủ lô.")
            + banner("err", "×", "Lỗi: số dư tiền mặt không đủ.")
            + '<p class="disclaimer">' + esc(DISCLAIMER) + "</p>"
            + gallery_small()
            + "</div></section>"
        )

    def gallery_small() -> str:
        return (
            '<div class="grid-states">'
            + state("loading", "◌", "Đang tải", skeleton(("w60",)), "")
            + state("empty", "○", "Rỗng", "Chưa có dữ liệu.", "")
            + state("error", "!", "Lỗi", "Thử lại.", "")
            + "</div>"
        )

    return (
        "<!doctype html>\n"
        '<html lang="vi" data-theme="light">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>G-UI0 · Token, thành phần và focus bàn phím</title>\n"
        '<link rel="stylesheet" href="src/tokens.css">\n<link rel="stylesheet" href="src/app.css">\n'
        "</head>\n<body class=\"vp-desktop\">\n"
        '<div class="review-strip"><strong>G-UI0-IMP-02 · Token và thành phần</strong><span>Kiểm tương phản: kiem-tuong-phan.md</span>'
        '<nav><a href="index.html">Mục lục 44 tổ hợp</a></nav></div>\n'
        '<main class="content" style="max-width:1280px;margin:0 auto">\n'
        '<div class="page-head"><div><h1>Token, thành phần và focus bàn phím</h1>'
        '<p class="muted" style="margin-top:6px">Hai chủ đề dùng chung một bộ tên token. Nhấn Tab để kiểm vòng focus; '
        'vòng focus vàng ở chủ đề tối, xanh ở chủ đề sáng.</p></div></div>\n'
        '<div class="grid-2">'
        + card("Token · chủ đề tối", swatches("dark"))
        + card("Token · chủ đề sáng", swatches("light"))
        + "</div>\n"
        '<div class="stack" style="margin-top:16px">'
        + card("Thành phần · chủ đề tối", sample_block("dark"))
        + card("Thành phần · chủ đề sáng", sample_block("light"))
        + card("Quy ước tăng/giảm và ký hiệu", table(
            ["Trạng thái", "Ký hiệu", "Màu", "Đọc được khi không có màu"],
            [
                ["Tăng", '<span class="up">▲</span>', "xanh lá", "▲ Tăng và dấu +"],
                ["Giảm", '<span class="down">▼</span>', "đỏ", "▼ Giảm và dấu −"],
                ["Tham chiếu", '<span class="ref">◆</span>', "vàng", "◆ Tham chiếu"],
                ["Trần", '<span class="ceil">T</span>', "tím", "T Trần"],
                ["Sàn", '<span class="floor">S</span>', "xanh lơ", "S Sàn"],
            ],
        ))
        + "</div>\n</main>\n" + script_tag() + "</body>\n</html>\n"
    )


def with_version(text: str) -> str:
    """Gắn tham số phiên bản cho liên kết CSS cục bộ để trình duyệt tải bản mới."""
    ver = css_version()
    return re.sub(r'href="((?:\.\./|)src/(?:tokens|app)\.css)"', lambda m: f'href="{m.group(1)}?v={ver}"', text)


def sync_tokens() -> None:
    """Sao chép token từ nguồn của frontend (LĐ-UI-07) vào src/tokens.css, LF cố định."""
    write_lf(SRC / "tokens.css", TOKEN_SOURCE.read_bytes().decode("utf-8"))


def build_all() -> int:
    import check  # noqa: E402  (cùng thư mục src)

    sync_tokens()
    PROTO.mkdir(parents=True, exist_ok=True)
    count = 0
    for idx, screen in enumerate(SCREENS, start=1):
        for theme, _ in THEMES:
            for vp, _ in VIEWPORTS:
                write_lf(PROTO / page_name(idx, screen, theme, vp), with_version(page_html(idx, screen, theme, vp)))
                count += 1
    write_lf(ROOT / "index.html", with_version(index_html()))
    tokens = check.parse_tokens((SRC / "tokens.css").read_text(encoding="utf-8"))
    write_lf(ROOT / "thanh-phan.html", with_version(components_html(tokens)))
    return count


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(SRC))
    print(f"Đã sinh {build_all()} nguyên mẫu + index.html + thanh-phan.html")
