"""Báo cáo định kỳ PDF/XLSX (V2B4 · E6).

Số liệu lấy từ CÙNG hàm dịch vụ mà API phân tích dùng, với `as_of = min(period_end, hôm nay theo giờ New York)`, nên mọi
ô số trong tệp khớp với `GET valuation / performance / allocation / risk` tại cùng ngày. Kỳ đang diễn ra (chưa hết kỳ)
chốt số liệu tại hôm nay và ghi rõ "số liệu tính đến ngày YYYY-MM-DD"; kỳ bắt đầu sau hôm nay bị 422 ngay lúc POST.
Chuỗi số được giữ nguyên như API trả về (không định dạng lại), để đối chiếu FX-3 không sai lệch do làm tròn.

Vòng đời: POST tạo `report_jobs` ở trạng thái queued. Worker `build-reports` (`process_queued`) chuyển sang running rồi
done (có `file_sha256`) hoặc failed (có `error_code`). API không tự chạy tác vụ nền. Tệp nằm dưới `IPRM_REPORT_DIR`
trên volume dùng chung với worker; Nginx không phục vụ trực tiếp. Nếu worker dừng sau khi ghi running, lượt
`process_queued` kế tiếp dựng lại job đó (khóa tư vấn PostgreSQL theo từng job phân biệt job còn đang chạy thật
với job bị bỏ dở); tệp được ghi qua tệp tạm cùng thư mục rồi thay thế nguyên tử.
"""

from __future__ import annotations

import hashlib
import html
import logging
import math
import os
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from typing import Any

import reportlab.rl_config
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import ApiError, field_detail
from app.db.models import Asset, Portfolio, ReportJob, Transaction, User
from app.services import analytics as analytics_service
from app.services import analytics_v2
from app.services import portfolio_v2, report_benchmark, risk as risk_service
from app.services.calendar import new_york_today
from app.services.transactions import to_transaction_out

# Tệp PDF phải tái lập được: không dấu thời gian và không ID ngẫu nhiên trong nội dung (sha256 ổn định với cùng đầu vào).
reportlab.rl_config.invariant = 1

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
FONT = "DejaVuSans"
FONT_BOLD = "DejaVuSans-Bold"
_fonts_ready = False

logger = logging.getLogger("app.reports")

PERIOD_LABELS = {"month": "Tháng", "quarter": "Quý", "year": "Năm", "custom": "Tùy chọn"}
FORMAT_LABELS = {"pdf": "PDF", "xlsx": "XLSX"}
# Độ rộng 8 cột của bảng giao dịch trong PDF (pt). Tổng 510 = bề rộng nội dung, như ReportTable.col_widths.
TXN_COL_WIDTHS = [66, 70, 50, 56, 66, 86, 58, 58]


@dataclass
class ReportSection:
    title: str
    rows: list[tuple[str, str]] = field(default_factory=list)
    # Mã trường (ví dụ "valuation.nav.end") cho từng dòng, song song với `rows`; None nếu dòng không phải số liệu.
    fields: list[str | None] = field(default_factory=list)


@dataclass
class ReportTable:
    title: str
    header: list[str]
    rows: list[list[str]] = field(default_factory=list)
    # Mã trường cho từng ô, song song với `rows`; None nếu ô không phải số liệu.
    fields: list[list[str | None]] = field(default_factory=list)
    # Độ rộng cột (pt) trong PDF, tổng không quá 510. None thì chia đều.
    col_widths: list[int] | None = None


@dataclass
class LedgerEntry:
    """Một ô số trong báo cáo: mã trường, nhãn, giá trị nguyên văn từ dịch vụ và vị trí trong XLSX.

    `ref` xác định ô trong bố cục ("section", i, j) hoặc ("table", t, r, c). `sheet` và `cell` được điền khi dựng XLSX.
    """

    field: str
    label: str
    value: str
    ref: tuple[Any, ...]
    sheet: str | None = None
    cell: str | None = None


@dataclass
class ReportDoc:
    """Nội dung đã chốt. PDF và XLSX được dựng từ cùng một đối tượng này."""

    title: str
    meta: list[tuple[str, str]]
    sections: list[ReportSection]
    tables: list[ReportTable]
    ledger: list[LedgerEntry] = field(default_factory=list)


def _is_number(value: str | None) -> bool:
    if value is None:
        return False
    try:
        return Decimal(value).is_finite()
    except (InvalidOperation, TypeError, ValueError):
        return False


def collect_ledger(doc: ReportDoc) -> list[LedgerEntry]:
    """Lập sổ các ô số có mã trường, theo đúng bố cục đã dựng. Không đọc lại tệp."""
    entries: list[LedgerEntry] = []
    for i, section in enumerate(doc.sections):
        for j, (label, value) in enumerate(section.rows):
            fid = section.fields[j] if j < len(section.fields) else None
            if fid and _is_number(value):
                entries.append(LedgerEntry(field=fid, label=label, value=value, ref=("section", i, j)))
    for t, table in enumerate(doc.tables):
        for r, row in enumerate(table.rows):
            for c, cell in enumerate(row):
                fid = table.fields[r][c] if r < len(table.fields) and c < len(table.fields[r]) else None
                if fid and _is_number(cell):
                    label = f"{row[0]} / {table.header[c]}"
                    entries.append(LedgerEntry(field=fid, label=label, value=cell, ref=("table", t, r, c)))
    return entries


def _dump(model: Any) -> dict[str, Any]:
    return model.model_dump(mode="json")


def valuation_dict(db: Session, portfolio: Portfolio, as_of: date, now: datetime) -> dict[str, Any]:
    if analytics_v2.uses_v2_read(db, portfolio):
        return _dump(analytics_v2.valuation(db, portfolio=portfolio, as_of=as_of.isoformat(), now=now))
    return _dump(analytics_service.valuation(db, portfolio=portfolio, as_of=as_of.isoformat(), now=now))


def performance_dict(
    db: Session, portfolio: Portfolio, as_of: date, now: datetime, period: str | None = None, since: date | None = None
) -> dict[str, Any]:
    service = analytics_v2 if analytics_v2.uses_v2_read(db, portfolio) else analytics_service
    return _dump(
        service.performance(db, portfolio=portfolio, period=period, as_of=as_of.isoformat(), now=now, since=since)
    )


def allocation_dict(db: Session, portfolio: Portfolio, dimension: str, as_of: date, now: datetime) -> dict[str, Any]:
    if analytics_v2.uses_v2_read(db, portfolio):
        return _dump(analytics_v2.allocation(db, portfolio=portfolio, dimension=dimension, as_of=as_of.isoformat(), now=now))
    return _dump(analytics_service.allocation(db, portfolio=portfolio, dimension=dimension, as_of=as_of.isoformat(), now=now))


def risk_dict(
    db: Session, portfolio: Portfolio, as_of: date, now: datetime, period: str | None = None, since: date | None = None
) -> dict[str, Any]:
    service = analytics_v2 if analytics_v2.uses_v2_read(db, portfolio) else risk_service
    return _dump(service.risk(db, portfolio=portfolio, period=period, as_of=as_of.isoformat(), now=now, since=since))


def _dec(text: str | None) -> Decimal | None:
    return None if text is None else Decimal(text)


def _diff(end: str | None, start: str | None) -> str | None:
    lo, hi = _dec(start), _dec(end)
    if lo is None or hi is None:
        return None
    return f"{hi - lo:.2f}"


def _cash_rows(end_v: dict[str, Any], base: str) -> list[tuple[str, str | None, str | None]]:
    """Dòng tiền mặt của mục định giá. Danh mục đa tiền: tổng quy đổi tiền cơ sở rồi số dư từng đồng tiền;
    thiếu tỷ giá thì ghi trạng thái, không ghi số. Danh mục USD v1 giữ trường `cash`."""
    if "cash_total_base" not in end_v:
        return [(f"Tiền mặt ({base})", end_v.get("cash"), "valuation.cash.end")]
    total = end_v["cash_total_base"]
    label = f"Tiền mặt quy đổi ({base})"
    rows: list[tuple[str, str | None, str | None]] = [
        (label, total, "valuation.cash_total_base.end") if total is not None else (label, "chưa đủ dữ liệu: thiếu tỷ giá", None)
    ]
    rows.extend(
        (f"Số dư tiền mặt ({item['currency']})", item["amount"], f"valuation.cash_by_currency[{item['currency']}].end")
        for item in end_v.get("cash_by_currency", [])
    )
    return rows


def _txn_rows(
    db: Session, portfolio: Portfolio, start: date, end: date
) -> tuple[list[list[str]], list[list[str | None]]]:
    rows = db.execute(
        select(Transaction, Asset.symbol)
        .outerjoin(Asset, Asset.id == Transaction.asset_id)
        .where(
            Transaction.portfolio_id == portfolio.id,
            Transaction.trade_date >= start,
            Transaction.trade_date <= end,
        )
        .order_by(Transaction.trade_date, Transaction.sequence)
    ).all()
    out: list[list[str]] = []
    fields: list[list[str | None]] = []
    v2 = analytics_v2.uses_v2_read(db, portfolio)
    for index, (txn, symbol) in enumerate(rows):
        # Cùng bộ định dạng với đầu ra của đường đọc danh mục: v2 dùng portfolio_v2.to_out, v1 dùng to_transaction_out.
        api = portfolio_v2.to_out(db, txn) if v2 else to_transaction_out(txn, symbol)
        out.append(
            [
                api.trade_date.isoformat(),
                api.type,
                api.symbol or "",
                api.quantity or "",
                api.price or "",
                api.amount or "",
                api.fee,
                getattr(api, "tax", None) or "",
            ]
        )
        fields.append(
            [
                None,
                None,
                None,
                f"transactions[{index}].quantity",
                f"transactions[{index}].price",
                f"transactions[{index}].amount",
                f"transactions[{index}].fee",
                f"transactions[{index}].tax" if getattr(api, "tax", None) else None,
            ]
        )
    return out, fields


def report_as_of(period_end: date, *, now: datetime) -> date:
    """Ngày chốt số liệu: cuối kỳ, nhưng không sau hôm nay theo giờ New York (kỳ đang diễn ra)."""
    return min(period_end, new_york_today(now))


def check_period_not_future(period_start: date, *, now: datetime) -> None:
    """Kỳ bắt đầu sau hôm nay theo giờ New York chưa có số liệu nào để chốt: 422 ngay lúc POST, không tạo tác vụ."""
    if period_start > new_york_today(now):
        raise ApiError(
            422,
            "validation_error",
            "Dữ liệu không hợp lệ.",
            details=[
                field_detail(
                    "period_start", "in_future", "Kỳ báo cáo không được bắt đầu sau hôm nay theo giờ New York."
                )
            ],
        )


def build_document(
    db: Session,
    *,
    portfolio: Portfolio,
    period_kind: str,
    period_start: date,
    period_end: date,
    fmt: str,
    now: datetime,
    iprm_version: str,
) -> ReportDoc:
    """Dựng nội dung báo cáo. Ném ApiError nếu một mục phân tích không tính được (để tác vụ ghi failed với mã đó).

    Mọi số liệu chốt tại `as_of` = min(period_end, hôm nay theo giờ New York). Kỳ đã kết thúc có as_of = period_end nên
    đầu ra không đổi.
    """
    as_of = report_as_of(period_end, now=now)
    end_v = valuation_dict(db, portfolio, as_of, now)
    start_v = valuation_dict(db, portfolio, period_start, now)
    perf = performance_dict(db, portfolio, as_of, now, since=period_start)
    risk = risk_dict(db, portfolio, as_of, now, since=period_start)
    symbol_alloc = allocation_dict(db, portfolio, "symbol", as_of, now)
    sector_alloc = allocation_dict(db, portfolio, "sector", as_of, now)

    base = end_v.get("base_currency") or end_v.get("currency") or "USD"
    # Ngày cuối kỳ có thể thiếu giá hoặc FX dù hiệu suất trong kỳ đã dùng giá.
    price_snapshots = (start_v, end_v, perf)
    sources = {snapshot["price_source"] for snapshot in price_snapshots if snapshot.get("price_source")}
    price_source = "mixed" if len(sources) > 1 else next(iter(sources), "không có")
    simulated = "Có (dữ liệu mô phỏng)" if any(snapshot.get("is_simulated") for snapshot in price_snapshots) else "Không"
    meta = [
        ("Danh mục", portfolio.name),
        ("Loại kỳ", PERIOD_LABELS[period_kind]),
        ("Từ ngày", period_start.isoformat()),
        ("Đến ngày", period_end.isoformat()),
        ("Ngày chốt số liệu", as_of.isoformat()),
        # Kỳ chưa kết thúc: ghi rõ số liệu chỉ tính đến ngày chốt, không phải cuối kỳ.
        *(
            [("Phạm vi số liệu", f"số liệu tính đến ngày {as_of.isoformat()} (kỳ chưa kết thúc)")]
            if as_of < period_end
            else []
        ),
        ("Tiền cơ sở", base),
        ("Nguồn giá", price_source),
        ("Dữ liệu mô phỏng", simulated),
        ("Phiên bản IPRM", iprm_version),
        ("Định dạng", FORMAT_LABELS[fmt]),
    ]

    nav_start = start_v.get("nav") if start_v.get("data_status") == "ok" else None
    value_rows = [
        (f"NAV đầu kỳ ({base})", nav_start if nav_start is not None else "chưa đủ dữ liệu", "valuation.nav.start"),
        (f"NAV cuối kỳ ({base})", end_v.get("nav") or "chưa đủ dữ liệu", "valuation.nav.end"),
        *_cash_rows(end_v, base),
        (f"Giá trị vị thế ({base})", end_v.get("positions_value") or "chưa đủ dữ liệu", "valuation.positions_value.end"),
        (f"Lãi/lỗ đã thực hiện lũy kế ({base})", end_v.get("realized_pnl"), "valuation.realized_pnl.end"),
        (
            f"Lãi/lỗ đã thực hiện trong kỳ ({base})",
            _diff(end_v.get("realized_pnl"), start_v.get("realized_pnl")) or "chưa đủ dữ liệu",
            "valuation.realized_pnl.period",
        ),
        (f"Lãi/lỗ chưa thực hiện ({base})", end_v.get("unrealized_pnl") or "chưa đủ dữ liệu", "valuation.unrealized_pnl.end"),
    ]
    value_section = ReportSection(
        "Tổng quan danh mục",
        [(label, value) for label, value, _ in value_rows],
        [fid for _, _, fid in value_rows],
    )
    perf_section = ReportSection(
        "Hiệu suất",
        [
            ("TWR trong kỳ (%)", perf["twr"]["value"] or "chưa đủ dữ liệu"),
            (f"Dòng tiền ròng trong kỳ ({base})", perf["net_cash_flow_total"]),
        ],
        ["performance.twr.value", "performance.net_cash_flow_total"],
    )
    risk_section = ReportSection(
        "Rủi ro",
        [
            ("Biến động (volatility)", risk["metrics"]["volatility"]["value"] or "chưa đủ dữ liệu"),
            ("Sharpe", risk["metrics"]["sharpe"]["value"] or "chưa đủ dữ liệu"),
            ("Mức sụt giảm tối đa (max drawdown)", risk["metrics"]["max_drawdown"]["value"] or "chưa đủ dữ liệu"),
        ],
        ["risk.volatility.value", "risk.sharpe.value", "risk.max_drawdown.value"],
    )
    # Khối so sánh chỉ số (V2 đợt 2 · E6): đặt ngay sau Rủi ro, trước các bảng.
    bench_rows, bench_fields = report_benchmark.benchmark_rows(
        db, portfolio=portfolio, period_start=period_start, period_end=as_of, now=now
    )
    benchmark_section = ReportSection(report_benchmark.SECTION_TITLE, bench_rows, bench_fields)
    # Hết khối so sánh chỉ số.
    alloc_symbol = _alloc_table("Phân bổ theo mã", "Mã", "symbol", symbol_alloc)
    alloc_sector = _alloc_table("Phân bổ theo ngành", "Ngành", "sector", sector_alloc)
    # Khối E2-A: phân bổ theo sàn và tiền tệ niêm yết, cùng nguồn với API allocation.
    alloc_exchange = _alloc_table(
        "Phân bổ theo sàn", "Sàn", "exchange", allocation_dict(db, portfolio, "exchange", as_of, now)
    )
    alloc_currency = _alloc_table(
        "Phân bổ theo tiền tệ", "Tiền tệ", "currency", allocation_dict(db, portfolio, "currency", as_of, now)
    )
    txn_rows, txn_fields = _txn_rows(db, portfolio, period_start, as_of)
    txn_table = ReportTable(
        "Giao dịch trong kỳ",
        ["Ngày", "Loại", "Mã", "Số lượng", "Giá", "Số tiền", "Phí", "Thuế"],
        txn_rows,
        txn_fields,
        col_widths=TXN_COL_WIDTHS,
    )
    doc = ReportDoc(
        title=f"Báo cáo định kỳ {PERIOD_LABELS[period_kind].lower()} {period_start.isoformat()} – {period_end.isoformat()}",
        meta=meta,
        sections=[value_section, perf_section, risk_section, benchmark_section],
        tables=[alloc_symbol, alloc_sector, alloc_exchange, alloc_currency, txn_table],
    )
    doc.ledger = collect_ledger(doc)
    return doc


def _alloc_table(title: str, label_header: str, dimension: str, data: dict[str, Any]) -> ReportTable:
    rows: list[list[str]] = []
    fields: list[list[str | None]] = []
    for item in data["items"]:
        key = str(item["label"])
        rows.append([key, item["value"] or "", item["weight"]["value"] or ""])
        fields.append([None, f"allocation.{dimension}[{key}].value", f"allocation.{dimension}[{key}].weight"])
    return ReportTable(title, [label_header, "Giá trị", "Tỷ trọng (%)"], rows, fields)


def _ensure_fonts() -> None:
    global _fonts_ready
    if _fonts_ready:
        return
    pdfmetrics.registerFont(TTFont(FONT, str(FONT_DIR / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, str(FONT_DIR / "DejaVuSans-Bold.ttf")))
    _fonts_ready = True


def render_pdf(doc: ReportDoc) -> bytes:
    _ensure_fonts()
    body = ParagraphStyle("body", fontName=FONT, fontSize=9, leading=12)
    title = ParagraphStyle("title", fontName=FONT_BOLD, fontSize=14, leading=18, spaceAfter=8)
    # keepWithNext: tiêu đề không nằm lại cuối trang trong khi bảng sang trang sau.
    heading = ParagraphStyle(
        "heading", fontName=FONT_BOLD, fontSize=11, leading=14, spaceBefore=10, spaceAfter=4, keepWithNext=1
    )
    buf = BytesIO()
    pdf = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=40,
        rightMargin=40,
        topMargin=40,
        bottomMargin=40,
        title=doc.title,
        author="IPRM",
        subject="Báo cáo định kỳ",
        invariant=1,
    )
    story: list[Any] = [Paragraph(html.escape(doc.title), title)]
    story.append(_grid([[html.escape(k), html.escape(v)] for k, v in doc.meta], body, col_widths=[190, 320]))
    for section in doc.sections:
        story.append(Paragraph(html.escape(section.title), heading))
        story.append(_grid([[html.escape(k), html.escape(v)] for k, v in section.rows], body, col_widths=[300, 210]))
    for table in doc.tables:
        story.append(Paragraph(html.escape(table.title), heading))
        width = 510 // max(len(table.header), 1)
        widths = table.col_widths or [width] * len(table.header)
        rows = [table.header, *table.rows]
        if not table.rows:
            rows = [table.header, ["Không có dữ liệu"] + [""] * (len(table.header) - 1)]
        story.append(_grid([[html.escape(c) for c in r] for r in rows], body, col_widths=widths, header=True))
    story.append(Spacer(1, 8))
    pdf.build(story)
    return buf.getvalue()


def _grid(rows: list[list[str]], style: ParagraphStyle, *, col_widths: list[int], header: bool = False) -> Table:
    cells = [[Paragraph(c, style) for c in row] for row in rows]
    table = Table(cells, colWidths=col_widths, hAlign="LEFT")
    commands: list[Any] = [
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
    if len(col_widths) >= 8:
        # Bảng nhiều cột: thu lề ô để ngày, loại, mã và số không bị ngắt dòng trên trang A4.
        commands += [("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
    if header:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF5")))
    table.setStyle(TableStyle(commands))
    return table


def render_xlsx(doc: ReportDoc) -> bytes:
    """Số liệu được ghi thành số (không phải chuỗi) khi chuỗi là số thập phân hợp lệ; còn lại ghi chuỗi nguyên văn."""
    from openpyxl.styles import Font

    wb = Workbook()
    summary = wb.active
    summary.title = "Tổng quan"
    summary.append([doc.title])
    summary["A1"].font = Font(bold=True)
    for key, value in doc.meta:
        summary.append([key, _cell(value)])
    by_ref = {entry.ref: entry for entry in doc.ledger}
    for i, section in enumerate(doc.sections):
        summary.append([])
        summary.append([section.title])
        summary.cell(row=summary.max_row, column=1).font = Font(bold=True)
        for j, (key, value) in enumerate(section.rows):
            summary.append([key, _cell(value)])
            entry = by_ref.get(("section", i, j))
            if entry is not None:
                entry.sheet, entry.cell = summary.title, f"B{summary.max_row}"
    summary.column_dimensions["A"].width = 52
    summary.column_dimensions["B"].width = 22
    for t, table in enumerate(doc.tables):
        sheet = wb.create_sheet(title=table.title[:31])
        sheet.append(table.header)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for r, row in enumerate(table.rows):
            sheet.append([_cell(v) for v in row])
            for c in range(len(row)):
                entry = by_ref.get(("table", t, r, c))
                if entry is not None:
                    entry.sheet, entry.cell = sheet.title, f"{get_column_letter(c + 1)}{sheet.max_row}"
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


_FORMULA_PREFIX = ("=", "+", "-", "@", "\t", "\r")


def _cell(value: str) -> Any:
    """Chuỗi số thập phân thành số để Excel tính được; chuỗi khác (ngày, chú thích) giữ nguyên.

    Chống formula injection (CSV/XLSX injection): openpyxl coi chuỗi bắt đầu bằng "=, +, -, @" là công thức, nên
    dữ liệu người dùng (tên, ghi chú) có thể thành công thức khi mở tệp. Tiền tố nháy đơn để Excel lưu là văn bản.
    Số thật đã được chuyển thành float ở nhánh dưới nên không bị ảnh hưởng.
    """
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        if isinstance(value, str) and value.startswith(_FORMULA_PREFIX):
            return "'" + value
        return value
    if not number.is_finite():
        return value
    return float(number)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# Giới hạn tạo báo cáo theo người dùng: đếm báo cáo đã xếp hàng trong report_jobs trong cửa sổ trượt; vượt thì 429.
REPORT_RATE_LIMIT = 20
REPORT_RATE_WINDOW = timedelta(minutes=10)


def enforce_create_rate(db: Session, *, user_id: uuid.UUID, now: datetime) -> None:
    """Tối đa 20 báo cáo xếp hàng mỗi người dùng trong 10 phút. Đếm trực tiếp report_jobs, không cần migration.

    Chỉ báo cáo đã được tạo (202) mới là dòng trong report_jobs, nên 422 và 429 không được tính. Khóa dòng người dùng
    để các yêu cầu song song xếp hàng; lệnh tạo ngay sau đó nằm trong cùng giao dịch và commit, nên lượt đếm và lượt
    ghi không xen kẽ. Vượt ngưỡng thì 429 kèm retry_after_seconds, tính đến khi lần cũ nhất trong số vượt hết hạn.
    """
    db.execute(select(User.id).where(User.id == user_id).with_for_update())
    recent = list(
        db.scalars(
            select(ReportJob.created_at)
            .where(ReportJob.created_by == user_id, ReportJob.created_at > now - REPORT_RATE_WINDOW)
            .order_by(ReportJob.created_at)
        )
    )
    if len(recent) >= REPORT_RATE_LIMIT:
        expires_at = recent[len(recent) - REPORT_RATE_LIMIT] + REPORT_RATE_WINDOW
        retry_after = max(1, math.ceil((expires_at - now).total_seconds()))
        db.rollback()
        raise ApiError(
            429,
            "rate_limited",
            "Bạn tạo quá nhiều báo cáo. Thử lại sau.",
            retry_after_seconds=retry_after,
        )


def create_job(
    db: Session,
    *,
    portfolio: Portfolio,
    created_by: uuid.UUID,
    period_kind: str,
    period_start: date,
    period_end: date,
    fmt: str,
    include_ai_summary: bool,
    now: datetime,
) -> ReportJob:
    job = ReportJob(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        period_kind=period_kind,
        period_start=period_start,
        period_end=period_end,
        format=fmt,
        include_ai_summary=include_ai_summary,
        status="queued",
        created_by=created_by,
        created_at=now,
    )
    db.add(job)
    db.commit()
    return job


def _report_lock_keys(job_id: uuid.UUID) -> tuple[int, int]:
    return (
        int.from_bytes(job_id.bytes[:4], "big", signed=True),
        int.from_bytes(job_id.bytes[4:8], "big", signed=True),
    )


def _try_report_lock(bind: Any, job_id: uuid.UUID) -> tuple[Any | None, bool]:
    """Thử giữ khóa tư vấn theo phiên cho một job trên PostgreSQL.

    Trả `(connection, locked)`; connection là None khi dialect không phải PostgreSQL
    (đường dự phòng cho môi trường không có advisory lock — khi đó việc phân biệt
    job đang chạy thật dựa vào kiểm trạng thái trong `_run_job_body`). Connection
    phải được mở khóa và đóng lại qua `_release_report_lock` trước khi trả về pool,
    kẻo khóa phiên bị giữ lại cho người dùng kết nối kế tiếp.
    """
    if getattr(getattr(bind, "dialect", None), "name", "") != "postgresql":
        return None, True
    key1, key2 = _report_lock_keys(job_id)
    conn = bind.connect()
    locked = bool(
        conn.execute(text("SELECT pg_try_advisory_lock(:key1, :key2)"), {"key1": key1, "key2": key2}).scalar_one()
    )
    if not locked:
        conn.close()
        return None, False
    return conn, True


def _release_report_lock(conn: Any | None, job_id: uuid.UUID) -> None:
    if conn is None:
        return
    try:
        key1, key2 = _report_lock_keys(job_id)
        conn.execute(text("SELECT pg_advisory_unlock(:key1, :key2)"), {"key1": key1, "key2": key2})
        conn.commit()
    finally:
        conn.close()


def run_job(
    job_id: uuid.UUID,
    *,
    bind: Any,
    report_dir: str,
    now: datetime,
    iprm_version: str,
    provider: Any | None = None,
    daily_limit: int = 20,
) -> bool:
    """Xử lý một job queued, hoặc dựng lại job running bị bỏ dở khi worker trước dừng.

    Trên PostgreSQL, mỗi job chỉ có một lượt xử lý tại một thời điểm: lượt nào không
    lấy được khóa tư vấn của job thì bỏ qua ngay (trả False) thay vì dựng song song.
    Job nào cũng không còn được giữ khóa — tức lượt chạy trước đã chết và nhả khóa
    theo phiên — thì được dựng lại từ đầu và ghi tệp thay thế nguyên tử; dựng lỗi
    thì chuyển failed như thường lệ để người dùng tạo lại. Trả True chỉ khi lượt
    này thực sự đã xử lý job.
    """
    lock_conn, locked = _try_report_lock(bind, job_id)
    if not locked:
        return False
    try:
        return _run_job_body(
            job_id,
            bind=bind,
            report_dir=report_dir,
            now=now,
            iprm_version=iprm_version,
            provider=provider,
            daily_limit=daily_limit,
        )
    finally:
        _release_report_lock(lock_conn, job_id)


def _run_job_body(
    job_id: uuid.UUID,
    *,
    bind: Any,
    report_dir: str,
    now: datetime,
    iprm_version: str,
    provider: Any | None = None,
    daily_limit: int = 20,
) -> bool:
    """Chạy một tác vụ báo cáo: running -> done/failed. Không ném lỗi ra ngoài (tác vụ nền).

    Khi `include_ai_summary`, tóm tắt AI đi qua đúng pipeline E9 (cache, hạn mức, G1/G2) và được thêm vào báo cáo
    kèm câu miễn trừ. Nếu AI lỗi thì tác vụ failed với mã của AI, không xuất báo cáo thiếu phần đã yêu cầu.
    """
    factory = sessionmaker(bind=bind, expire_on_commit=False)
    with factory() as db:
        job = db.get(ReportJob, job_id)
        if job is None or job.status in ("done", "failed"):
            return False
        if job.status == "queued":
            job.status = "running"
            db.commit()
        elif job.status != "running":
            return False
        # status == "running" khi vào đây là job bị bỏ dở (khóa đã được wrapper lấy
        # lại sau khi worker trước chết) hoặc đường dự phòng không khóa: dựng lại từ đầu.
        try:
            portfolio = db.get(Portfolio, job.portfolio_id)
            if portfolio is None:
                raise ApiError(404, "not_found", "Không tìm thấy.")
            doc = build_document(
                db,
                portfolio=portfolio,
                period_kind=job.period_kind,
                period_start=job.period_start,
                period_end=job.period_end,
                fmt=job.format,
                now=now,
                iprm_version=iprm_version,
            )
            if job.include_ai_summary:
                from app.services import assistant as assistant_service

                summary, _cached = assistant_service.summarize(
                    db,
                    portfolio=portfolio,
                    user_id=job.created_by,
                    as_of=report_as_of(job.period_end, now=now),
                    period=None,
                    provider=provider or assistant_service.StubProvider(),
                    daily_limit=daily_limit,
                    now=now,
                )
                doc.sections.append(ai_section(summary.output, summary.model))
            data = render_pdf(doc) if job.format == "pdf" else render_xlsx(doc)
            rel = f"{job.portfolio_id}/{job.id}.{job.format}"
            target = Path(report_dir) / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            # Ghi qua tệp tạm cùng thư mục rồi thay thế nguyên tử: lượt chết giữa chừng
            # không để lại tệp cụt tại đường dẫn đích, và lượt dựng lại thay trọn tệp.
            tmp_target = target.with_name(f".{target.name}.tmp")
            tmp_target.write_bytes(data)
            os.replace(tmp_target, target)
            job.file_path = rel
            job.file_sha256 = sha256_hex(data)
            job.iprm_version = iprm_version
            job.status = "done"
            job.finished_at = now
            db.commit()
        except ApiError as exc:
            db.rollback()
            _mark_failed(factory, job_id, exc.code, now)
        except Exception:  # noqa: BLE001 - ghi mã lỗi chung, không ghi thông điệp (có thể chứa dữ liệu)
            db.rollback()
            logger.exception("report_build_failed")
            _mark_failed(factory, job_id, "report_build_failed", now)
        return True


def process_queued(
    bind: Any,
    *,
    report_dir: str,
    now: datetime,
    iprm_version: str,
    provider: Any | None = None,
    daily_limit: int = 20,
    limit: int = 20,
) -> dict[str, Any]:
    """Worker `build-reports`: chạy các tác vụ queued theo thứ tự tạo, kèm dựng lại các job
    `running` bị bỏ dở do worker trước dừng (xem `run_job`). Job running còn đang được
    worker khác giữ thì bị bỏ qua và không tính vào `processed`. Chạy lại khi không còn
    việc thì không làm gì và không ghi `job_runs` ở tầng worker.
    """
    factory = sessionmaker(bind=bind, expire_on_commit=False)
    with factory() as db:
        ids = list(
            db.scalars(
                select(ReportJob.id)
                .where(ReportJob.status.in_(["queued", "running"]))
                .order_by(ReportJob.created_at, ReportJob.id)
                .limit(limit)
            ).all()
        )
    attempted_ids: list[uuid.UUID] = []
    for job_id in ids:
        if run_job(
            job_id,
            bind=bind,
            report_dir=report_dir,
            now=now,
            iprm_version=iprm_version,
            provider=provider,
            daily_limit=daily_limit,
        ):
            attempted_ids.append(job_id)
    counts: dict[str, int] = {}
    if attempted_ids:
        with factory() as db:
            rows = db.execute(
                select(ReportJob.status, func.count())
                .where(ReportJob.id.in_(attempted_ids))
                .group_by(ReportJob.status)
            ).all()
            counts = {status: int(total) for status, total in rows}
    return {
        "processed": len(attempted_ids),
        "done": counts.get("done", 0),
        "failed": counts.get("failed", 0),
        "job_ids": [str(job_id) for job_id in attempted_ids],
    }


def ai_section(output: dict[str, Any], model: str) -> ReportSection:
    """Mục tóm tắt AI: tiêu đề, từng câu (đã qua G1/G2) và câu miễn trừ cố định của backend."""
    from app.services.assistant import DISCLAIMER

    rows: list[tuple[str, str]] = [("Tóm tắt", str(output.get("headline", "")))]
    for index, statement in enumerate(output.get("statements", []), start=1):
        rows.append((f"Nhận định {index}", str(statement.get("text", ""))))
    for index, gap in enumerate(output.get("data_gaps", []), start=1):
        rows.append((f"Thiếu dữ liệu {index}", str(gap.get("text", ""))))
    rows.append(("Mô hình", model))
    rows.append(("Miễn trừ", DISCLAIMER))
    return ReportSection("Tóm tắt trợ lý AI (tham khảo)", rows)


def _mark_failed(factory: sessionmaker[Session], job_id: uuid.UUID, code: str, now: datetime) -> None:
    with factory() as db:
        job = db.get(ReportJob, job_id)
        if job is None:
            return
        job.status = "failed"
        job.error_code = code
        job.finished_at = now
        db.commit()


def file_path_for(report_dir: str, job: ReportJob) -> Path:
    if not job.file_path:
        raise ApiError(404, "report_not_ready", "Báo cáo chưa sẵn sàng để tải.")
    base = Path(report_dir).resolve()
    target = (base / job.file_path).resolve()
    if base not in target.parents:
        raise ApiError(500, "report_integrity_failed", "Tệp báo cáo không hợp lệ.")
    return target


def file_size_for(report_dir: str, job: ReportJob) -> int | None:
    """Số byte của tệp mà tải về sẽ trả: chỉ khi job done, tệp còn đọc được và khớp `file_sha256`; còn lại None."""
    if job.status != "done" or not job.file_sha256:
        return None
    try:
        data = file_path_for(report_dir, job).read_bytes()
    except (ApiError, OSError):
        return None
    if sha256_hex(data) != job.file_sha256:
        return None
    return len(data)
