"""PostgreSQL integration tests for password reset and change password."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import PasswordResetToken, User
from tests.conftest import START


@pytest.mark.postgres
def test_password_reset_tokens_schema_and_unique_hash(db_session: Session) -> None:
    inspector = inspect(db_session.get_bind())
    cols = {col["name"]: col for col in inspector.get_columns("password_reset_tokens")}
    assert {"id", "user_id", "token_hash", "expires_at", "used_at", "created_at"} <= cols.keys()
    indexes = {idx["name"] for idx in inspector.get_indexes("password_reset_tokens")}
    assert "ix_password_reset_tokens_user_id" in indexes

    user = User(
        id=uuid.uuid4(),
        email="reset-schema@example.com",
        password_hash="!test",
        display_name="Schema",
        role="user",
        is_active=True,
        failed_login_count=0,
        created_at=START,
        updated_at=START,
    )
    db_session.add(user)
    db_session.flush()

    same_hash = "b" * 64
    db_session.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=same_hash,
            expires_at=START + timedelta(minutes=30),
            created_at=START,
        )
    )
    db_session.flush()

    db_session.add(
        PasswordResetToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=same_hash,
            expires_at=START + timedelta(minutes=30),
            created_at=START,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
