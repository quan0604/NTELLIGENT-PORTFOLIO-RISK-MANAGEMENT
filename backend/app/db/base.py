from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Lớp gốc cho mô hình. Metadata dùng chung cho Alembic."""
