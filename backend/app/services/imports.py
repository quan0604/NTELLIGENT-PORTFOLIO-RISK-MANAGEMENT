"""Nhập sao kê CSV và XLSX (V2B2 · E3, FX-4).

Quy trình: tải tệp → phân tích và chuẩn hóa từng dòng → kiểm từng dòng bằng đúng sổ engine của API ghi giao dịch
(mã tồn tại trên sàn, ngày phiên, số lượng bán không vượt số dư, tiền không âm khi phát lại theo thứ tự) → xem
trước (lưu lô, không ghi giao dịch) → xác nhận ghi.

- Khóa idempotency mỗi dòng: SHA-256 của `external_id`, hoặc của các trường đã chuẩn hóa khi tệp không có mã. Khóa
  này lưu ở `transactions.idempotency_key`, nên nhập lại cùng dòng không tạo giao dịch mới.
- `all_or_nothing`: có dòng lỗi thì không ghi dòng nào. `valid_only`: ghi các dòng hợp lệ trong một transaction DB.
- Tệp gốc không được lưu. Chỉ lưu tên đã làm sạch và các dòng đã chuẩn hóa của lô xem trước (`staged_rows`).
- Dữ liệu mô phỏng: hai mẫu CTCK là mô phỏng, không dùng thương hiệu thật.
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.multicurrency import Book, Event, MissingFxError, MultiCcyInputError, Violation
from app.core.errors import ApiError, field_detail
from app.db.models import Asset, AuditLog, ImportBatch, ImportTemplate, Portfolio, Transaction, User
from app.services import analytics_v2
from app.services.assets import TRADABLE
from app.services import audit as audit_service
from app.services.portfolio_v2 import _build_book, _event_of, engine_key

MAX_FILE_BYTES = 2 * 1024 * 1024
FILE_TOO_LARGE_MESSAGE = "Tệp vượt giới hạn 2 MB (2.097.152 byte)."
MAX_ROWS = 5000
FILE_NAME_MAX = 120
# Giới hạn tải lên theo người dùng: đếm lô xem trước tạo trong cửa sổ trượt; vượt thì 429 rate_limited.
IMPORT_RATE_LIMIT = 20
IMPORT_RATE_WINDOW = timedelta(minutes=10)
ZIP_MAGIC = b"PK\x03\x04"
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
PDF_MAGIC = b"%PDF-"
TRADE_TYPES = ("buy", "sell")
CASH_TYPES = ("deposit", "withdrawal", "fee", "dividend")
IMPORT_TYPES = TRADE_TYPES + CASH_TYPES
STANDARD_COLUMNS = (
    "external_id", "trade_date", "type", "symbol", "exchange", "quantity", "price",
    "amount", "fee", "tax", "currency", "note",
)
REQUIRED_FIELDS = ("trade_date", "type")
FORMULA_PREFIXES = ("=", "+", "-", "@")
CONTROL_OR_PATH = re.compile(r"[\x00-\x1f\x7f/\\]")
# Mã lỗi phát sinh ở bước phân tích (không cần sổ engine). Dùng để giữ lại khi xác nhận.
PARSE_CODES = frozenset(
    {
        "invalid_date", "unsupported_type", "missing_symbol", "invalid_quantity", "invalid_price",
        "amount_not_allowed", "invalid_amount", "symbol_not_allowed", "invalid_currency", "invalid_number",
        "formula_like", "duplicate_external_id", "duplicate_row", "invalid_fee", "invalid_tax",
        "fee_not_allowed", "tax_not_allowed",
    }
)
SYSTEM_TEMPLATES: tuple[dict[str, Any], ...] = (
    {
        "code": "IPRM_STANDARD",
        "name": "Mẫu IPRM",
        "file_kind": "csv",
        "column_map": {column: column for column in STANDARD_COLUMNS},
        "date_format": "%Y-%m-%d",
        "decimal_sep": ".",
    },
    {
        "code": "IPRM_STANDARD_XLSX",
        "name": "Mẫu IPRM (XLSX)",
        "file_kind": "xlsx",
        "column_map": {column: column for column in STANDARD_COLUMNS},
        "date_format": "%Y-%m-%d",
        "decimal_sep": ".",
    },
    {
        "code": "SIM_BROKER_A",
        "name": "Mẫu CTCK mô phỏng A",
        "file_kind": "csv",
        "column_map": {
            "external_id": "Mã GD", "trade_date": "Ngày GD", "type": "Loại", "symbol": "Mã CK",
            "exchange": "Sàn", "quantity": "KL", "price": "Giá", "amount": "Số tiền", "fee": "Phí",
            "tax": "Thuế", "currency": "Tiền tệ", "note": "Ghi chú",
            "_type_map": {"Mua": "buy", "Bán": "sell", "Nạp": "deposit", "Rút": "withdrawal"},
        },
        "date_format": "%d/%m/%Y",
        "decimal_sep": ".",
    },
    {
        "code": "SIM_BROKER_B",
        "name": "Mẫu CTCK mô phỏng B",
        "file_kind": "csv",
        "column_map": {
            "external_id": "RefId", "trade_date": "TradeDate", "type": "Side", "symbol": "Ticker",
            "exchange": "Venue", "quantity": "Qty", "price": "Px", "amount": "Cash", "fee": "Fee",
            "tax": "Tax", "currency": "Ccy", "note": "Memo",
            "_type_map": {"B": "buy", "S": "sell", "DEP": "deposit", "WDR": "withdrawal"},
        },
        "date_format": "%d-%m-%Y",
        "decimal_sep": ".",
    },
)


def _invalid(field_name: str, code: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=[field_detail(field_name, code, message)])


@dataclass
class RowError:
    row: int
    code: str
    field: str
    message: str
    external_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"row": self.row, "code": self.code, "field": self.field, "message": self.message}
        # Khóa external_id chỉ có khi dòng có mã giao dịch: lỗi không có mã giữ đúng bốn khóa cũ.
        if self.external_id:
            out["external_id"] = self.external_id
        return out


@dataclass
class StagedRow:
    """Dòng đã chuẩn hóa và đã qua kiểm tra định dạng. Chưa qua sổ engine."""

    row: int
    trade_date: date
    type: str
    symbol: str | None
    exchange: str | None
    quantity: Decimal | None
    price: Decimal | None
    amount: Decimal | None
    currency: str
    note: str | None
    external_id: str | None
    fee: Decimal | None = None
    tax: Decimal | None = None

    def key(self) -> str:
        if self.external_id:
            canonical = f"ext|{self.external_id}"
        else:
            canonical = "|".join(
                [
                    "row", self.trade_date.isoformat(), self.type, self.symbol or "", self.exchange or "",
                    _text(self.quantity), _text(self.price), _text(self.amount), self.currency, self.note or "",
                    _text(self.fee), _text(self.tax),
                ]
            )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def to_json(self) -> dict[str, Any]:
        return {
            "row": self.row,
            "trade_date": self.trade_date.isoformat(),
            "type": self.type,
            "symbol": self.symbol,
            "exchange": self.exchange,
            "quantity": _text(self.quantity),
            "price": _text(self.price),
            "amount": _text(self.amount),
            "fee": _text(self.fee),
            "tax": _text(self.tax),
            "currency": self.currency,
            "note": self.note,
            "external_id": self.external_id,
        }

    @staticmethod
    def from_json(item: dict[str, Any]) -> StagedRow:
        return StagedRow(
            row=int(item["row"]),
            trade_date=date.fromisoformat(item["trade_date"]),
            type=item["type"],
            symbol=item["symbol"],
            exchange=item["exchange"],
            quantity=Decimal(item["quantity"]) if item["quantity"] is not None else None,
            price=Decimal(item["price"]) if item["price"] is not None else None,
            amount=Decimal(item["amount"]) if item["amount"] is not None else None,
            currency=item["currency"],
            note=item["note"],
            external_id=item["external_id"],
            fee=Decimal(item["fee"]) if item.get("fee") is not None else None,
            tax=Decimal(item["tax"]) if item.get("tax") is not None else None,
        )


def _text(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


@dataclass
class ParseResult:
    rows_total: int
    staged: list[StagedRow]
    errors: list[RowError]


# ------------------------------------------------------------------ mẫu
def seed_import_templates(db: Session) -> dict[str, int]:
    """Nạp ba mẫu hệ thống (owner NULL). Chạy lại không tạo thêm dòng."""
    created = 0
    for item in SYSTEM_TEMPLATES:
        exists = db.execute(
            select(ImportTemplate.id).where(ImportTemplate.owner_user_id.is_(None), ImportTemplate.code == item["code"])
        ).scalar_one_or_none()
        if exists is None:
            db.add(ImportTemplate(owner_user_id=None, **item))
            created += 1
    db.commit()
    return {"templates": created}


def template_out(row: ImportTemplate) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "code": row.code,
        "name": row.name,
        "file_kind": row.file_kind,
        "column_map": {key: value for key, value in row.column_map.items() if not key.startswith("_")},
        "date_format": row.date_format,
        "decimal_sep": row.decimal_sep,
        "owner_user_id": None if row.owner_user_id is None else str(row.owner_user_id),
    }


def list_templates(db: Session, *, user_id: uuid.UUID) -> list[dict[str, Any]]:
    rows = db.execute(
        select(ImportTemplate)
        .where((ImportTemplate.owner_user_id.is_(None)) | (ImportTemplate.owner_user_id == user_id))
        .order_by(ImportTemplate.id)
    ).scalars()
    return [template_out(row) for row in rows]


def _template_for(db: Session, *, user_id: uuid.UUID, template_id: str) -> ImportTemplate:
    try:
        tid = int(template_id)
    except (TypeError, ValueError):
        raise _invalid("template_id", "unknown_template", "Không có mẫu nhập này.") from None
    row = db.get(ImportTemplate, tid)
    if row is None or row.owner_user_id not in (None, user_id):
        raise _invalid("template_id", "unknown_template", "Không có mẫu nhập này.")
    return row


# ------------------------------------------------------------------ phân tích tệp
def clean_file_name(raw: str | None) -> str | None:
    """Bỏ đường dẫn và ký tự điều khiển, cắt còn tối đa 120 ký tự. Không có tên thì trả None."""
    if not raw:
        return None
    base = re.split(r"[/\\]", raw)[-1]
    base = CONTROL_OR_PATH.sub("", base).strip()
    return base[:FILE_NAME_MAX] or None


def _mapped(record: dict[str, str], columns: dict[str, str], name: str) -> str:
    header = columns.get(name)
    if header is None:
        return ""
    return (record.get(header) or "").strip()


def _decimal_or_none(record: dict[str, str], columns: dict[str, str], name: str, decimal_sep: str) -> Decimal | None:
    raw = _mapped(record, columns, name)
    if not raw:
        return None
    text_value = raw.replace(",", ".") if decimal_sep == "," else raw
    value = Decimal(text_value)
    if not value.is_finite():
        raise InvalidOperation
    return value


def _check_file_kind(content: bytes, template: ImportTemplate) -> None:
    """Từ chối tệp không đúng loại của mẫu. Kiểm chữ ký tệp và byte NUL, không tin vào phần mở rộng tên tệp."""
    looks_zip = content.startswith(ZIP_MAGIC)
    looks_binary = content.startswith((OLE_MAGIC, PDF_MAGIC)) or b"\x00" in content
    if template.file_kind == "csv" and (looks_zip or looks_binary):
        raise _invalid("file", "invalid_file_type", "Tệp không phải CSV UTF-8 theo mẫu đã chọn.")
    if template.file_kind == "xlsx" and not looks_zip:
        raise _invalid("file", "invalid_file_type", "Tệp không phải XLSX theo mẫu đã chọn.")


def _parse_header_and_records(header: list[str], records: list[dict[str, str]], template: ImportTemplate) -> ParseResult:
    columns = {key: value for key, value in template.column_map.items() if not key.startswith("_")}
    type_map = {str(k).strip().lower(): v for k, v in (template.column_map.get("_type_map") or {}).items()}
    for name in REQUIRED_FIELDS:
        if columns.get(name) not in header:
            raise _invalid(name, "missing_column", f"Thiếu cột bắt buộc {columns.get(name, name)!r} theo mẫu.")
    if len(records) > MAX_ROWS:
        raise _invalid("file", "too_many_rows", f"Tệp tối đa {MAX_ROWS} dòng dữ liệu.")

    staged: list[StagedRow] = []
    errors: list[RowError] = []
    seen_external: set[str] = set()
    seen_keys: set[str] = set()
    for number, record in enumerate(records, start=1):
        result = _normalize(record, number, columns, type_map, template)
        if isinstance(result, RowError):
            result.external_id = result.external_id or (_mapped(record, columns, "external_id") or None)
            errors.append(result)
            continue
        if result.external_id:
            if result.external_id in seen_external:
                errors.append(RowError(number, "duplicate_external_id", "external_id", "Trùng mã giao dịch trong tệp.",
                                       external_id=result.external_id))
                continue
            seen_external.add(result.external_id)
        key = result.key()
        if key in seen_keys:
            errors.append(RowError(number, "duplicate_row", "row", "Dòng trùng hoàn toàn với dòng trước trong tệp.",
                                   external_id=result.external_id))
            continue
        seen_keys.add(key)
        staged.append(result)
    return ParseResult(rows_total=len(records), staged=staged, errors=errors)


def parse_csv(content: bytes, template: ImportTemplate) -> ParseResult:
    try:
        text_value = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise _invalid("file", "invalid_encoding", "Tệp phải là UTF-8.") from None
    reader = csv.reader(io.StringIO(text_value))
    try:
        header = [item.strip() for item in next(reader)]
    except StopIteration:
        raise _invalid("file", "empty_file", "Tệp không có tiêu đề.") from None
    records = [dict(zip(header, row)) for row in reader if any(cell.strip() for cell in row)]
    return _parse_header_and_records(header, records, template)


def _xlsx_cell_text(value: Any, date_format: str) -> str:
    """Đổi ô XLSX thành chuỗi để đi cùng đường phân tích CSV. Ngày theo định dạng của mẫu."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().strftime(date_format)
    if isinstance(value, date):
        return value.strftime(date_format)
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float, Decimal)):
        return format(Decimal(str(value)), "f")
    return str(value)


def parse_xlsx(content: bytes, template: ImportTemplate) -> ParseResult:
    """Đọc sheet đầu tiên. Ô công thức được giữ nguyên chuỗi `=...` (không tính lại), nên bị từ chối như CSV."""
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=False)
    except Exception:  # openpyxl và zipfile ném nhiều loại lỗi khác nhau với tệp hỏng
        raise _invalid("file", "invalid_file_type", "Tệp XLSX không đọc được.") from None
    try:
        sheet = workbook.worksheets[0]
        rows_iter = sheet.iter_rows(values_only=True)
        header: list[str] | None = None
        records: list[dict[str, str]] = []
        for raw in rows_iter:
            cells = [_xlsx_cell_text(value, template.date_format).strip() for value in raw]
            if header is None:
                if any(cells):
                    header = cells
                continue
            if not any(cells):
                continue
            if len(records) >= MAX_ROWS + 1:
                break
            records.append(dict(zip(header, cells)))
    finally:
        workbook.close()
    if header is None:
        raise _invalid("file", "empty_file", "Tệp không có tiêu đề.")
    return _parse_header_and_records(header, records, template)


def parse_file(content: bytes, template: ImportTemplate) -> ParseResult:
    _check_file_kind(content, template)
    if template.file_kind == "xlsx":
        return parse_xlsx(content, template)
    return parse_csv(content, template)


def _normalize(
    record: dict[str, str], number: int, columns: dict[str, str], type_map: dict[str, str], template: ImportTemplate
) -> StagedRow | RowError:
    raw_date = _mapped(record, columns, "trade_date")
    try:
        trade_date = datetime.strptime(raw_date, template.date_format).date()
    except ValueError:
        return RowError(number, "invalid_date", "trade_date", "Ngày không đúng định dạng của mẫu.")

    raw_type = _mapped(record, columns, "type")
    mapped_type = type_map.get(raw_type.lower(), raw_type.lower())
    if mapped_type not in IMPORT_TYPES:
        return RowError(number, "unsupported_type", "type", "Loại giao dịch không được nhập từ tệp.")

    symbol = _mapped(record, columns, "symbol").upper() or None
    exchange = _mapped(record, columns, "exchange").upper() or None
    external_id = _mapped(record, columns, "external_id") or None
    note = _mapped(record, columns, "note") or None
    for field_name, value in (("external_id", external_id or ""), ("symbol", symbol or ""), ("note", note or "")):
        if value.startswith(FORMULA_PREFIXES):
            return RowError(number, "formula_like", field_name, "Ô bắt đầu bằng ký tự công thức không được nhận.")

    try:
        quantity = _decimal_or_none(record, columns, "quantity", template.decimal_sep)
        price = _decimal_or_none(record, columns, "price", template.decimal_sep)
        amount = _decimal_or_none(record, columns, "amount", template.decimal_sep)
        fee = _decimal_or_none(record, columns, "fee", template.decimal_sep)
        tax = _decimal_or_none(record, columns, "tax", template.decimal_sep)
    except InvalidOperation:
        return RowError(number, "invalid_number", "quantity", "Số không đúng định dạng.")

    currency = _mapped(record, columns, "currency").upper()
    if currency and currency not in ("USD", "VND"):
        return RowError(number, "invalid_currency", "currency", "Tiền tệ chỉ nhận USD hoặc VND.")

    if mapped_type in TRADE_TYPES:
        if not symbol:
            return RowError(number, "missing_symbol", "symbol", "Giao dịch mua bán cần mã.")
        if quantity is None or quantity <= 0:
            return RowError(number, "invalid_quantity", "quantity", "Số lượng phải lớn hơn 0.")
        if price is None or price <= 0:
            return RowError(number, "invalid_price", "price", "Giá phải lớn hơn 0.")
        if amount is not None:
            return RowError(number, "amount_not_allowed", "amount", "Giao dịch mua bán không nhận cột số tiền.")
        if fee is not None and fee < 0:
            return RowError(number, "invalid_fee", "fee", "Phí không được âm.")
        if tax is not None and mapped_type == "buy":
            return RowError(number, "tax_not_allowed", "tax", "Lệnh mua không nhận thuế.")
        if tax is not None and tax < 0:
            return RowError(number, "invalid_tax", "tax", "Thuế không được âm.")
        return StagedRow(
            number, trade_date, mapped_type, symbol, exchange, quantity, price, None, currency, note, external_id,
            fee=fee, tax=tax,
        )

    if symbol:
        return RowError(number, "symbol_not_allowed", "symbol", "Tiền mặt không có mã.")
    if fee is not None:
        return RowError(number, "fee_not_allowed", "fee", "Dòng tiền mặt không nhận phí từ tệp.")
    if tax is not None:
        return RowError(number, "tax_not_allowed", "tax", "Dòng tiền mặt không nhận thuế từ tệp.")
    if amount is None or amount <= 0:
        return RowError(number, "invalid_amount", "amount", "Số tiền phải lớn hơn 0.")
    if not currency:
        return RowError(number, "invalid_currency", "currency", "Tiền mặt cần tiền tệ.")
    return StagedRow(number, trade_date, mapped_type, None, exchange, None, None, amount, currency, note, external_id)


# ------------------------------------------------------------------ kiểm bằng sổ engine
@dataclass
class _Candidate:
    staged: StagedRow
    sequence: int
    event: Event
    asset_id: int | None


@dataclass
class Validation:
    errors: list[RowError]
    accepted: list[_Candidate]
    existing_keys: set[str]
    applied: dict[int, Any]
    cash_base: Decimal


def _attach_external_ids(errors: list[RowError], staged_rows: list[StagedRow]) -> None:
    """Gắn external_id của dòng vào lỗi kiểm nghiệp vụ (chỉ khi lỗi chưa có mã và dòng có mã)."""
    ext_by_row = {staged.row: staged.external_id for staged in staged_rows if staged.external_id}
    for error in errors:
        if error.external_id is None and error.row in ext_by_row:
            error.external_id = ext_by_row[error.row]


def _resolve_asset(db: Session, staged: StagedRow) -> tuple[Asset | None, RowError | None]:
    query = select(Asset).where(Asset.symbol == staged.symbol, Asset.is_active.is_(True), TRADABLE)
    if staged.exchange:
        query = query.where(Asset.exchange == staged.exchange)
    matches = list(db.execute(query).scalars())
    if not matches:
        return None, RowError(staged.row, "unknown_symbol", "symbol", "Mã không có trên sàn đã chọn.")
    if len(matches) > 1:
        return None, RowError(staged.row, "ambiguous_symbol", "symbol", "Mã có nhiều sàn; hãy ghi cột sàn.")
    return matches[0], None


def _validate(db: Session, *, portfolio: Portfolio, staged_rows: list[StagedRow], now: datetime) -> Validation:
    """Kiểm từng dòng mới bằng đúng sổ engine, theo thứ tự (trade_date, sequence) cùng các giao dịch đã ghi.

    Dòng bị từ chối không tác động sổ. Dòng có khóa idempotency đã tồn tại được xếp là "đã có", không kiểm lại.
    """
    existing_rows = list(
        db.scalars(
            select(Transaction)
            .where(Transaction.portfolio_id == portfolio.id)
            .order_by(Transaction.trade_date, Transaction.sequence)
        )
    )
    existing_keys = {row.idempotency_key for row in existing_rows if row.idempotency_key}
    existing_events = [_event_of(row) for row in existing_rows]

    errors: list[RowError] = []
    candidates: list[_Candidate] = []
    next_sequence = portfolio.last_sequence
    for staged in staged_rows:
        if staged.key() in existing_keys:
            continue
        asset_id: int | None = None
        if staged.type in TRADE_TYPES:
            asset, problem = _resolve_asset(db, staged)
            if problem is not None:
                errors.append(problem)
                continue
            asset_id = asset.id
            if staged.currency and staged.currency != asset.currency:
                errors.append(RowError(staged.row, "currency_mismatch", "currency", "Tiền tệ không khớp với tiền của mã."))
                continue
            # Phí và thuế từ tệp được giữ nguyên khi hợp lệ; ô trống thì engine tính theo biểu phí (quy tắc B1).
            event = Event(
                sequence=next_sequence + 1, trade_date=staged.trade_date, type=staged.type,
                symbol=engine_key(asset.id), quantity=staged.quantity, price=staged.price,
                fee=staged.fee, tax=staged.tax if staged.type == "sell" else None,
            )
        else:
            event = Event(
                sequence=next_sequence + 1, trade_date=staged.trade_date, type=staged.type,
                currency=staged.currency, amount=staged.amount,
            )
        next_sequence += 1
        candidates.append(_Candidate(staged=staged, sequence=event.sequence, event=event, asset_id=asset_id))

    all_events = existing_events + [item.event for item in candidates]
    through = max((item.trade_date for item in all_events), default=now.date())
    book, _assets = _build_book(db, base_currency=portfolio.base_currency, events=all_events, through=through, now=now)
    by_sequence = {item.sequence: item for item in candidates}
    accepted: list[_Candidate] = []
    for event in sorted(all_events, key=lambda item: (item.trade_date, item.sequence)):
        candidate = by_sequence.get(event.sequence)
        if candidate is None:
            book._apply(event)  # giao dịch đã ghi: áp dụng, không kiểm lại
            continue
        try:
            book._apply(event)
            accepted.append(candidate)
        except MissingFxError as exc:
            errors.append(RowError(candidate.staged.row, "missing_fx", "currency", str(exc)))
        except Violation as exc:
            errors.append(RowError(candidate.staged.row, exc.code, exc.field, exc.code))
        except MultiCcyInputError as exc:
            errors.append(RowError(candidate.staged.row, exc.code, exc.field, exc.message))
    _attach_external_ids(errors, staged_rows)
    return Validation(
        errors=sorted(errors, key=lambda item: item.row),
        accepted=sorted(accepted, key=lambda item: item.staged.row),
        existing_keys=existing_keys,
        applied={row.sequence: row for row in book.applied},
        cash_base=book.cash_units().get(portfolio.base_currency, Decimal("0")),
    )


# ------------------------------------------------------------------ lô, xem trước và xác nhận
def batch_out(row: ImportBatch, template_code: str) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "portfolio_id": str(row.portfolio_id),
        "status": row.status,
        "rows_total": row.rows_total,
        "rows_ok": row.rows_ok,
        "rows_error": row.rows_error,
        "errors": list(row.errors or []),
        "sample": list((row.staged_rows or [])[:5]) if row.status == "preview" else [],
        "file_sha256": row.file_sha256,
        "file_name": row.file_name,
        "template_code": template_code,
        "created_at": row.created_at,
        "committed_at": row.committed_at,
    }


def _template_code(db: Session, template_id: int) -> str:
    row = db.get(ImportTemplate, template_id)
    return row.code if row is not None else ""


def _enforce_upload_rate(db: Session, *, user_id: uuid.UUID, portfolio_id: uuid.UUID, now: datetime) -> None:
    """Giới hạn số lần tải lên của mỗi người dùng trong cửa sổ trượt 10 phút (20 lần).

    Mỗi yêu cầu đã qua xác thực và quyền sở hữu danh mục, và tới được kiểm tra tệp của ứng dụng, được ghi một dòng
    `import.upload_attempt` trong cùng giao dịch. Yêu cầu bị 413 hoặc 422 vẫn được ghi (commit trước khi trả lỗi),
    nên tính vào quota. Yêu cầu bị 429 bị rollback nên không được ghi và không kéo dài cửa sổ. Yêu cầu bị Nginx
    chặn trước khi tới ứng dụng không tới đây nên không tính.

    Khóa dòng người dùng để các yêu cầu song song xếp hàng. Vượt ngưỡng thì 429 `rate_limited` kèm
    `retry_after_seconds`, cùng hình dạng với khóa đăng nhập v1.
    """
    db.execute(select(User.id).where(User.id == user_id).with_for_update())
    recent = list(
        db.scalars(
            select(AuditLog.occurred_at)
            .where(
                AuditLog.actor_user_id == user_id,
                AuditLog.action == "import.upload_attempt",
                AuditLog.occurred_at > now - IMPORT_RATE_WINDOW,
            )
            .order_by(AuditLog.occurred_at)
        )
    )
    if len(recent) >= IMPORT_RATE_LIMIT:
        # Phải chờ lần cũ nhất trong số vượt ngưỡng hết hạn khỏi cửa sổ.
        expires_at = recent[len(recent) - IMPORT_RATE_LIMIT] + IMPORT_RATE_WINDOW
        retry_after = max(1, math.ceil((expires_at - now).total_seconds()))
        db.rollback()
        raise ApiError(
            429,
            "rate_limited",
            "Bạn tải lên quá nhiều tệp nhập. Thử lại sau.",
            retry_after_seconds=retry_after,
        )
    audit_service.record(
        db,
        action="import.upload_attempt",
        now=now,
        actor_user_id=user_id,
        entity_type="portfolio",
        entity_id=str(portfolio_id),
    )
    db.flush()


def preview_upload(
    db: Session,
    *,
    portfolio: Portfolio,
    user_id: uuid.UUID,
    template_id: str,
    file_name: str | None,
    content: bytes,
    now: datetime,
) -> dict[str, Any]:
    _enforce_upload_rate(db, user_id=user_id, portfolio_id=portfolio.id, now=now)
    try:
        if len(content) > MAX_FILE_BYTES:
            raise ApiError(413, "file_too_large", FILE_TOO_LARGE_MESSAGE)
        template = _template_for(db, user_id=user_id, template_id=template_id)
        parsed = parse_file(content, template)
    except ApiError as exc:
        if exc.status_code in (413, 422):
            # Lần thử đã được tính vào quota: ghi lại trước khi trả lỗi của ứng dụng.
            db.commit()
        else:
            db.rollback()
        raise
    validation = _validate(db, portfolio=portfolio, staged_rows=parsed.staged, now=now)
    errors = sorted(parsed.errors + validation.errors, key=lambda item: item.row)
    existing = sum(1 for row in parsed.staged if row.key() in validation.existing_keys)
    batch = ImportBatch(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        template_id=template.id,
        file_sha256=hashlib.sha256(content).hexdigest(),
        file_name=clean_file_name(file_name),
        status="preview",
        rows_total=parsed.rows_total,
        rows_ok=len(validation.accepted) + existing,
        rows_error=len(errors),
        errors=[item.as_dict() for item in errors],
        staged_rows=[row.to_json() for row in parsed.staged],
        created_by=user_id,
        created_at=now,
    )
    db.add(batch)
    db.flush()
    audit_service.record(
        db, action="import.previewed", now=now, actor_user_id=user_id, entity_type="import_batch",
        entity_id=str(batch.id), details={"rows_total": parsed.rows_total, "rows_error": len(errors)},
    )
    db.commit()
    return batch_out(batch, template.code)


def list_batches(db: Session, *, portfolio: Portfolio) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(ImportBatch).where(ImportBatch.portfolio_id == portfolio.id).order_by(ImportBatch.created_at.desc())
    ).all()
    return [batch_out(row, _template_code(db, row.template_id)) for row in rows]


def find_batch(db: Session, *, portfolio: Portfolio, batch_id: str) -> ImportBatch:
    try:
        bid = uuid.UUID(batch_id)
    except ValueError:
        raise ApiError(404, "not_found", "Không tồn tại hoặc không thuộc về bạn.") from None
    row = db.get(ImportBatch, bid)
    if row is None or row.portfolio_id != portfolio.id:
        raise ApiError(404, "not_found", "Không tồn tại hoặc không thuộc về bạn.")
    return row


def _transaction_of(
    portfolio: Portfolio, candidate: _Candidate, applied: Any, batch: ImportBatch, user_id: uuid.UUID, now: datetime
) -> Transaction:
    staged = candidate.staged
    trade = staged.type in TRADE_TYPES
    fee = applied.fee if applied is not None and applied.fee is not None else Decimal("0")
    tax = applied.tax if applied is not None and applied.tax is not None else Decimal("0")
    return Transaction(
        portfolio_id=portfolio.id,
        sequence=candidate.sequence,
        trade_date=staged.trade_date,
        type=staged.type,
        asset_id=candidate.asset_id,
        quantity=staged.quantity if trade else None,
        price=staged.price if trade else None,
        amount=None if trade else staged.amount,
        fee=fee if trade else Decimal("0"),
        tax=tax if staged.type == "sell" else Decimal("0"),
        currency=staged.currency or portfolio.base_currency,
        note=staged.note,
        idempotency_key=staged.key(),
        created_by=user_id,
        created_at=now,
        source="import",
        import_batch_id=batch.id,
    )


def commit_batch(
    db: Session, *, portfolio: Portfolio, batch_id: str, mode: str, user_id: uuid.UUID, now: datetime
) -> dict[str, Any]:
    locked = db.scalar(
        select(Portfolio).where(Portfolio.id == portfolio.id).with_for_update().execution_options(populate_existing=True)
    )
    if locked is None:
        raise ApiError(404, "not_found", "Không tồn tại hoặc không thuộc về bạn.")
    batch = find_batch(db, portfolio=locked, batch_id=batch_id)
    if batch.status == "committed":
        db.rollback()
        raise ApiError(409, "already_committed", "Lô này đã được ghi.")
    sha_committed_before = db.execute(
        select(ImportBatch.id).where(
            ImportBatch.portfolio_id == locked.id,
            ImportBatch.file_sha256 == batch.file_sha256,
            ImportBatch.status == "committed",
        )
    ).first() is not None

    staged = [StagedRow.from_json(item) for item in (batch.staged_rows or [])]
    validation = _validate(db, portfolio=locked, staged_rows=staged, now=now)
    parse_errors = [RowError(**item) for item in (batch.errors or []) if item.get("code") in PARSE_CODES]
    errors = sorted(parse_errors + validation.errors, key=lambda item: item.row)
    existing = sum(1 for row in staged if row.key() in validation.existing_keys)

    if mode == "all_or_nothing" and errors:
        batch.status = "failed"
        batch.errors = [item.as_dict() for item in errors]
        # rows_ok là số dòng hợp lệ theo lần kiểm gần nhất (không phải số dòng đã ghi). Phải đếm lại cùng rows_error:
        # sổ đổi sau khi xem trước làm thêm dòng lỗi, giữ rows_ok cũ sẽ vi phạm rows_ok + rows_error <= rows_total.
        batch.rows_ok = len(validation.accepted) + existing
        batch.rows_error = len(errors)
        db.commit()
        return _commit_result(batch, created=0, existing=existing, errors=errors, reimport_new=0, cash=validation.cash_base, base=locked.base_currency)

    created = 0
    sequence_max = locked.last_sequence
    for candidate in validation.accepted:
        db.add(_transaction_of(locked, candidate, validation.applied.get(candidate.sequence), batch, user_id, now))
        created += 1
        sequence_max = max(sequence_max, candidate.sequence)
    locked.last_sequence = sequence_max
    locked.updated_at = now

    batch.status = "committed"
    batch.committed_at = now
    batch.errors = [item.as_dict() for item in errors]
    batch.rows_ok = created + existing
    batch.rows_error = len(errors)
    batch.staged_rows = None
    audit_service.record(
        db, action="import.committed", now=now, actor_user_id=user_id, entity_type="import_batch",
        entity_id=str(batch.id), details={"mode": mode, "created": created, "existing": existing},
    )
    db.commit()
    reimport_new = created if sha_committed_before else 0
    return _commit_result(batch, created=created, existing=existing, errors=errors, reimport_new=reimport_new, cash=validation.cash_base, base=locked.base_currency)


def _commit_result(
    batch: ImportBatch, *, created: int, existing: int, errors: list[RowError], reimport_new: int, cash: Decimal, base: str
) -> dict[str, Any]:
    return {
        "batch_id": str(batch.id),
        "status": "committed" if batch.status == "committed" else "failed",
        "created": created,
        "existing": existing,
        "errors": [item.as_dict() for item in errors],
        "reimport_new": reimport_new,
        "final_cash": analytics_v2.amount_text(cash, base),
    }
