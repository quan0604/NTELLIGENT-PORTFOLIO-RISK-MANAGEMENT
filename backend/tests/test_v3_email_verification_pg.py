"""PostgreSQL integration tests for email verification (migration 0021 + service + API)."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import EmailVerificationToken, User
from tests.conftest import START


@pytest.mark.postgres
def test_email_verification_schema_and_user_column(db_session: Session) -> None:
    inspector = inspect(db_session.get_bind())
    user_cols = {col["name"]: col for col in inspector.get_columns("users")}
    assert "email_verified_at" in user_cols
    assert user_cols["email_verified_at"]["nullable"] is True

    token_cols = {col["name"]: col for col in inspector.get_columns("email_verification_tokens")}
    assert {"id", "user_id", "token_hash", "expires_at", "used_at", "created_at"} <= token_cols.keys()

    user = User(
        id=uuid.uuid4(),
        email="schema-check@example.com",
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

    same_hash = "a" * 64
    db_session.add(
        EmailVerificationToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=same_hash,
            expires_at=START + timedelta(hours=24),
            created_at=START,
        )
    )
    db_session.flush()

    db_session.add(
        EmailVerificationToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=same_hash,
            expires_at=START + timedelta(hours=24),
            created_at=START,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
