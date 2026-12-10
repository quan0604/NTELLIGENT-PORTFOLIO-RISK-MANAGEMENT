"""Nhóm giao dịch giấy: tạo, tham gia bằng mã, kiểm quyền xem (V2B3 · E8).

Mỗi người tham gia có một danh mục `kind='paper'` riêng, gắn `paper_group_id` với nhóm. Thành viên không xem được
danh mục hay giao dịch của nhau; người ngoài nhóm nhận 404. Mã tham gia ngẫu nhiên 8 ký tự từ bảng chữ không dễ nhầm
(không có 0, O, 1, I, L).

Phần chưa có trong bản này (thuộc T31/T32 tiếp theo): ghi số dư ban đầu `start_cash` vào sổ giao dịch, bảng xếp hạng,
lệnh giấy và khớp lệnh. `start_cash` được lưu trên nhóm và trả về nguyên văn.
Giới hạn: MAX_PAPER_GROUPS nhóm mỗi người dùng (tính cả nhóm làm chủ và nhóm đã tham gia); chờ DO xác nhận mặc định.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError, field_detail
from app.db.models import PaperGroup, PaperGroupMember, Portfolio, Transaction
from app.services import audit
from app.services.alerts import decimal_text

MAX_PAPER_GROUPS = 5
JOIN_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
JOIN_CODE_LENGTH = 8
JOIN_CODE_ATTEMPTS = 5
MAX_NAME = 80
MAX_START_CASH = Decimal("1000000000000")
CURRENCIES = ("USD", "VND")
NOT_FOUND_MESSAGE = "Không tồn tại hoặc không thuộc về bạn."


def _invalid(field: str, code: str, message: str) -> ApiError:
    return ApiError(422, "validation_error", "Dữ liệu không hợp lệ.", details=[field_detail(field, code, message)])


def _not_found() -> ApiError:
    return ApiError(404, "not_found", NOT_FOUND_MESSAGE)


PAPER_MANUAL_WRITE_MESSAGE = "Danh mục giấy của nhóm không nhận ghi tay: chỉ vốn ban đầu và khớp lệnh giấy được ghi vào sổ."


def reject_manual_write(portfolio: Portfolio) -> None:
    """Chặn ghi tay (POST giao dịch, commit nhập sao kê) vào danh mục giấy đã gắn nhóm.

    Gọi sau kiểm quyền sở hữu (người ngoài vẫn nhận 404) và trước mọi thao tác ghi, nên lỗi 403 không để lại dòng,
    số dư hay sequence nào. Danh mục thật không bị ảnh hưởng. Đường ghi nội bộ (vốn ban đầu, khớp lệnh) gọi service
    trực tiếp, không đi qua hàm này.
    """
    if portfolio.kind == "paper" and portfolio.paper_group_id is not None:
        raise ApiError(403, "forbidden", PAPER_MANUAL_WRITE_MESSAGE)


def new_join_code() -> str:
    return "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(JOIN_CODE_LENGTH))


def _parse_date(raw: Any, field: str) -> date:
    if not isinstance(raw, str):
        raise _invalid(field, "invalid_date", "Ngày phải có dạng YYYY-MM-DD.")
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise _invalid(field, "invalid_date", "Ngày phải có dạng YYYY-MM-DD.") from None


def _parse_start_cash(raw: Any) -> Decimal:
    if not isinstance(raw, str) or not raw.strip():
        raise _invalid("start_cash", "invalid_number", "Vốn ban đầu phải là chuỗi số thập phân.")
    try:
        value = Decimal(raw.strip())
    except InvalidOperation:
        raise _invalid("start_cash", "invalid_number", "Vốn ban đầu phải là chuỗi số thập phân.") from None
    if not value.is_finite() or value <= 0 or value > MAX_START_CASH:
        raise _invalid("start_cash", "out_of_range", "Vốn ban đầu phải lớn hơn 0 và không quá 1000000000000.")
    if value.as_tuple().exponent < -8:
        raise _invalid("start_cash", "too_many_decimals", "Vốn ban đầu tối đa tám chữ số thập phân.")
    return value


def _clean_name(raw: Any) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise _invalid("name", "blank", "Tên nhóm không được để trống.")
    name = raw.strip()
    if len(name) > MAX_NAME:
        raise _invalid("name", "too_long", f"Tên nhóm tối đa {MAX_NAME} ký tự.")
    return name


def _paper_portfolio(
    user_id: uuid.UUID, portfolio_id: uuid.UUID, name: str, currency: str, group_id: uuid.UUID, now: datetime
) -> Portfolio:
    return Portfolio(
        id=portfolio_id,
        user_id=user_id,
        name=name,
        description=None,
        base_currency=currency,
        last_sequence=0,
        kind="paper",
        paper_group_id=group_id,
        created_at=now,
        updated_at=now,
    )


def _seed_start_cash(db: Session, *, portfolio: Portfolio, group: PaperGroup, user_id: uuid.UUID, now: datetime) -> None:
    """Ghi vốn giấy ban đầu thành giao dịch nạp đầu tiên của danh mục giấy, nguồn `paper`.

    Chỉ nằm trong sổ của danh mục giấy. Danh mục thật không có dòng nào từ đây, nên không đổi tổng tài sản thật.
    """
    portfolio.last_sequence = 1
    db.add(
        Transaction(
            id=uuid.uuid4(),
            portfolio_id=portfolio.id,
            sequence=1,
            trade_date=group.start_date,
            type="deposit",
            amount=group.start_cash,
            fee=Decimal("0"),
            tax=Decimal("0"),
            currency=group.currency,
            note="Vốn giấy ban đầu",
            created_by=user_id,
            created_at=now,
            source="paper",
        )
    )


def _count_memberships(db: Session, user_id: uuid.UUID) -> int:
    """Số nhóm người dùng đang tham gia, gồm nhóm làm chủ (chủ nhóm cũng là thành viên)."""
    count = db.execute(
        select(func.count()).select_from(PaperGroupMember).where(PaperGroupMember.user_id == user_id)
    ).scalar_one()
    return int(count)


def _group_out(group: PaperGroup, portfolio_id: uuid.UUID) -> dict[str, Any]:
    return {
        "id": str(group.id),
        "name": group.name,
        "join_code": group.join_code,
        "portfolio_id": str(portfolio_id),
        "start_cash": decimal_text(group.start_cash),
        "currency": group.currency,
        "start_date": group.start_date,
        "end_date": group.end_date,
    }


def create_group(
    db: Session,
    *,
    user_id: uuid.UUID,
    body: dict[str, Any],
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> dict[str, Any]:
    name = _clean_name(body.get("name"))
    start_cash = _parse_start_cash(body.get("start_cash"))
    currency = body.get("currency")
    if currency not in CURRENCIES:
        raise _invalid("currency", "unsupported_currency", "Tiền tệ chỉ là USD hoặc VND.")
    start_date = _parse_date(body.get("start_date"), "start_date")
    end_date = _parse_date(body.get("end_date"), "end_date")
    if end_date < start_date:
        raise _invalid("end_date", "before_start", "Ngày kết thúc phải sau hoặc bằng ngày bắt đầu.")
    if _count_memberships(db, user_id) >= MAX_PAPER_GROUPS:
        raise _invalid("name", "limit_reached", f"Tối đa {MAX_PAPER_GROUPS} nhóm giao dịch giấy mỗi người dùng.")

    group_id = uuid.uuid4()
    portfolio_id = uuid.uuid4()
    portfolio_name = f"Giấy · {name}"[:100]
    if db.execute(
        select(Portfolio.id).where(Portfolio.user_id == user_id, func.lower(Portfolio.name) == portfolio_name.lower())
    ).first():
        raise _invalid("name", "duplicate", "Đã có danh mục giấy cùng tên với nhóm này.")

    group: PaperGroup | None = None
    for _ in range(JOIN_CODE_ATTEMPTS):
        group = PaperGroup(
            id=group_id,
            name=name,
            owner_user_id=user_id,
            join_code=new_join_code(),
            start_cash=start_cash,
            currency=currency,
            start_date=start_date,
            end_date=end_date,
            created_at=now,
        )
        portfolio = _paper_portfolio(user_id, portfolio_id, portfolio_name, currency, group_id, now)
        try:
            # Từng bước flush theo thứ tự khóa ngoại: nhóm, danh mục (cần nhóm), rồi thành viên (cần cả hai).
            db.add(group)
            db.flush()
            db.add(portfolio)
            db.flush()
            _seed_start_cash(db, portfolio=portfolio, group=group, user_id=user_id, now=now)
            db.flush()
            db.add(PaperGroupMember(group_id=group_id, user_id=user_id, portfolio_id=portfolio_id, joined_at=now))
            db.flush()
            break
        except IntegrityError:
            db.rollback()
            group = None
    if group is None:
        raise ApiError(503, "join_code_unavailable", "Chưa tạo được mã tham gia. Thử lại sau.")
    audit.record(
        db,
        action="paper_group.created",
        now=now,
        actor_user_id=user_id,
        entity_type="paper_group",
        entity_id=str(group_id),
        ip_address=ip_address,
        request_id=request_id,
    )
    db.commit()
    return _group_out(group, portfolio_id)


def join_group(
    db: Session,
    *,
    user_id: uuid.UUID,
    join_code: Any,
    today: date,
    now: datetime,
    ip_address: str | None,
    request_id: str | None,
) -> dict[str, Any]:
    if not isinstance(join_code, str):
        raise _invalid("join_code", "invalid_format", "Mã tham gia gồm 8 ký tự chữ và số.")
    code = join_code.strip().upper()
    if len(code) != JOIN_CODE_LENGTH or any(ch not in JOIN_CODE_ALPHABET for ch in code):
        raise _invalid("join_code", "invalid_format", "Mã tham gia gồm 8 ký tự chữ và số.")
    group = db.execute(select(PaperGroup).where(PaperGroup.join_code == code)).scalar_one_or_none()
    if group is None:
        raise _not_found()

    existing = db.execute(
        select(PaperGroupMember).where(
            PaperGroupMember.group_id == group.id, PaperGroupMember.user_id == user_id
        )
    ).scalar_one_or_none()
    if existing is not None:
        return _group_out(group, existing.portfolio_id)

    if group.end_date < today:
        raise ApiError(409, "group_ended", "Nhóm đã kết thúc, không tham gia thêm.")
    if _count_memberships(db, user_id) >= MAX_PAPER_GROUPS:
        raise _invalid("join_code", "limit_reached", f"Tối đa {MAX_PAPER_GROUPS} nhóm giao dịch giấy mỗi người dùng.")

    portfolio_name = f"Giấy · {group.name}"[:100]
    if db.execute(
        select(Portfolio.id).where(Portfolio.user_id == user_id, func.lower(Portfolio.name) == portfolio_name.lower())
    ).first():
        raise _invalid("join_code", "duplicate_name", "Đã có danh mục giấy cùng tên với nhóm này.")
    portfolio = Portfolio(
        id=uuid.uuid4(),
        user_id=user_id,
        name=portfolio_name,
        description=None,
        base_currency=group.currency,
        last_sequence=0,
        kind="paper",
        paper_group_id=group.id,
        created_at=now,
        updated_at=now,
    )
    db.add(portfolio)
    db.flush()
    _seed_start_cash(db, portfolio=portfolio, group=group, user_id=user_id, now=now)
    db.flush()
    db.add(PaperGroupMember(group_id=group.id, user_id=user_id, portfolio_id=portfolio.id, joined_at=now))
    audit.record(
        db,
        action="paper_group.joined",
        now=now,
        actor_user_id=user_id,
        entity_type="paper_group",
        entity_id=str(group.id),
        ip_address=ip_address,
        request_id=request_id,
    )
    try:
        db.commit()
    except IntegrityError:
        # Hai lần tham gia đồng thời: lần thua gặp khóa duy nhất của thành viên, trả đúng danh mục đã có.
        db.rollback()
        existing = db.execute(
            select(PaperGroupMember).where(
                PaperGroupMember.group_id == group.id, PaperGroupMember.user_id == user_id
            )
        ).scalar_one_or_none()
        if existing is None:
            raise ApiError(409, "conflict", "Không tham gia được nhóm, thử lại.")
        return _group_out(group, existing.portfolio_id)
    return _group_out(group, portfolio.id)


def list_groups(db: Session, *, user_id: uuid.UUID) -> list[dict[str, Any]]:
    """Nhóm người dùng là chủ hoặc thành viên, mới nhất trước. `portfolio_id` là danh mục giấy của chính người gọi;
    `join_code` chỉ có với chủ nhóm, thành viên nhận null. Người không thuộc nhóm nào nhận danh sách rỗng."""
    rows = db.execute(
        select(PaperGroup, PaperGroupMember.portfolio_id)
        .join(PaperGroupMember, PaperGroupMember.group_id == PaperGroup.id)
        .where(PaperGroupMember.user_id == user_id)
        .order_by(PaperGroup.created_at.desc(), PaperGroup.id.desc())
    ).all()
    items: list[dict[str, Any]] = []
    for group, portfolio_id in rows:
        item = _group_out(group, portfolio_id)
        if group.owner_user_id != user_id:
            item["join_code"] = None
        items.append(item)
    return items


def member_portfolio(db: Session, *, user_id: uuid.UUID, group_id: str) -> uuid.UUID:
    """Danh mục giấy của người gọi trong nhóm. Không phải thành viên thì 404, không phân biệt với nhóm không tồn tại."""
    try:
        gid = uuid.UUID(group_id)
    except (TypeError, ValueError):
        raise _not_found() from None
    row = db.execute(
        select(PaperGroupMember.portfolio_id).where(
            PaperGroupMember.group_id == gid, PaperGroupMember.user_id == user_id
        )
    ).scalar_one_or_none()
    if row is None:
        raise _not_found()
    return row
