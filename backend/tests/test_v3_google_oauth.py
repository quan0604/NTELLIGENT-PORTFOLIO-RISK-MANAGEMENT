from datetime import datetime, timezone

import pytest

from app.core.config import Settings
from app.core.errors import ApiError
from app.services.google_oauth import code_challenge, validate_claims

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def test_pkce_rfc7636():
    assert code_challenge('dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk') == 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'


@pytest.mark.parametrize(('field', 'value'), [
    ('iss', 'https://evil.example'), ('aud', 'wrong'), ('exp', 0),
    ('nonce', 'wrong'), ('email_verified', False), ('email_verified', None),
    ('sub', ''), ('email', ''),
])
def test_invalid_claims_rejected(field, value):
    claims = {'iss': 'https://accounts.google.com', 'aud': 'client', 'exp': NOW.timestamp() + 60,
              'nonce': 'expected', 'sub': 'subject', 'email': 'test@example.com', 'email_verified': True}
    claims[field] = value
    with pytest.raises(ApiError) as error:
        validate_claims(claims, settings=Settings(google_client_id='client'), nonce='expected', now=NOW)
    assert error.value.code == 'google_login_failed'


def test_cookie_requires_valid_signature_and_age():
    from app.services.google_oauth import new_flow, sign_flow, read_flow
    flow = new_flow()
    cookie = sign_flow(flow, secret='test-secret', now=NOW)
    assert read_flow(cookie, secret='test-secret', now=NOW) == flow
    for bad, when in [(None, NOW), (cookie + 'x', NOW), (cookie, NOW.replace(hour=1))]:
        with pytest.raises(ApiError):
            read_flow(bad, secret='test-secret', now=when)


def test_exchange_timeout_is_generic():
    from app.services.google_oauth import exchange_code
    def timeout(*args, **kwargs):
        raise TimeoutError('private-value')
    with pytest.raises(ApiError) as error:
        exchange_code(Settings(google_client_id='client', google_client_secret='secret'), 'code', 'verifier', http_post=timeout)
    assert error.value.code == 'google_login_failed'
    assert 'private-value' not in str(error.value)


def test_access_log_filter_strips_only_callback_query():
    import logging
    from app.main import GoogleCallbackAccessFilter
    filt = GoogleCallbackAccessFilter()
    def record(path):
        return logging.LogRecord('uvicorn.access', logging.INFO, '', 0, '%s - "%s %s HTTP/%s" %d', ('127.0.0.1', 'GET', path, '1.1', 200), None)
    callback = record('/api/v1/auth/google/callback?code=fake-code&state=fake-state')
    assert filt.filter(callback)
    assert callback.args[2] == '/api/v1/auth/google/callback'
    trailing = record('/api/v1/auth/google/callback/?code=slash-code&state=slash-state')
    assert filt.filter(trailing)
    assert trailing.args[2] == '/api/v1/auth/google/callback/'
    other = record('/api/v1/health?probe=ok')
    assert filt.filter(other)
    assert other.args[2] == '/api/v1/health?probe=ok'


@pytest.mark.parametrize(('field', 'value'), [('exp', float('inf')), ('email', 'not-an-email')])
def test_malformed_identity_claims_are_rejected(field, value):
    claims = {'iss':'accounts.google.com', 'aud':'client', 'exp':NOW.timestamp()+60,
              'nonce':'expected', 'sub':'subject', 'email':'test@example.com', 'email_verified':True}
    claims[field] = value
    with pytest.raises(ApiError):
        validate_claims(claims, settings=Settings(google_client_id='client'), nonce='expected', now=NOW)


def test_exchange_reads_only_token_endpoint_response():
    import base64
    import json
    from app.services.google_oauth import exchange_code
    body = base64.urlsafe_b64encode(json.dumps({'sub':'fixture'}).encode()).decode().rstrip('=')
    calls = []
    def post(url, form):
        calls.append((url, form))
        return {'id_token':'header.' + body + '.signature'}
    settings = Settings(google_client_id='client', google_client_secret='fake-secret')
    assert exchange_code(settings, 'fake-code', 'verifier', http_post=post) == {'sub':'fixture'}
    assert calls[0][0] == 'https://oauth2.googleapis.com/token'
    assert calls[0][1]['code_verifier'] == 'verifier'
    assert calls[0][1]['grant_type'] == 'authorization_code'


@pytest.mark.parametrize('response', [{}, {'id_token':'invalid'}, {'id_token':12}])
def test_exchange_rejects_missing_or_invalid_token(response):
    from app.services.google_oauth import exchange_code
    with pytest.raises(ApiError) as error:
        exchange_code(Settings(google_client_id='client',google_client_secret='fake-secret'), 'fake', 'verifier', http_post=lambda *_: response)
    assert error.value.code == 'google_login_failed'



def test_flow_sign_and_read_supports_login_and_link_intents():
    from app.services.google_oauth import FlowState, new_flow, read_flow, sign_flow

    login_flow = new_flow()
    assert login_flow.intent == 'login'
    assert login_flow.link_user_id is None
    restored_login = read_flow(sign_flow(login_flow, secret='s', now=NOW), secret='s', now=NOW)
    assert restored_login == login_flow

    link_flow = new_flow(intent='link', link_user_id='user-123')
    assert link_flow.intent == 'link'
    assert link_flow.link_user_id == 'user-123'
    restored_link = read_flow(sign_flow(link_flow, secret='s', now=NOW), secret='s', now=NOW)
    assert restored_link == link_flow

    for bad in (
        FlowState('st', 'no', 've', intent='link', link_user_id=None),
        FlowState('st', 'no', 've', intent='link', link_user_id='   '),
        FlowState('st', 'no', 've', intent='login', link_user_id='user-123'),
        FlowState('st', 'no', 've', intent='unknown', link_user_id=None),  # type: ignore[arg-type]
    ):
        with pytest.raises(ApiError):
            read_flow(sign_flow(bad, secret='s', now=NOW), secret='s', now=NOW)


def test_google_enabled_allows_loopback_http_only_when_cookie_insecure():
    from app.api.v1.auth import _google_enabled

    def cfg(base: str, *, secure: bool) -> Settings:
        return Settings(
            _env_file=None,
            google_client_id='client',
            google_client_secret='secret',
            public_base_url=base,
            cookie_secure=secure,
        )

    assert _google_enabled(cfg('https://example.com', secure=True)) is True
    assert _google_enabled(cfg('http://localhost:5173', secure=True)) is False
    assert _google_enabled(cfg('http://127.0.0.1:5173', secure=True)) is False

    assert _google_enabled(cfg('http://localhost:5173', secure=False)) is True
    assert _google_enabled(cfg('http://127.0.0.1:5173', secure=False)) is True
    assert _google_enabled(cfg('https://example.com', secure=False)) is True
    assert _google_enabled(cfg('http://example.com', secure=False)) is False
    assert _google_enabled(cfg('http://localhost.evil.com', secure=False)) is False
    assert _google_enabled(cfg('http://localhost:5173/path', secure=False)) is False
    assert _google_enabled(cfg('http://user@localhost:5173', secure=False)) is False


def test_audit_actions_include_google_linked():
    from app.services.audit import AUDIT_ACTIONS

    assert 'auth.google_linked' in AUDIT_ACTIONS



def test_link_google_account_succeeds_on_same_email_and_sets_verified_at():
    import uuid
    from unittest.mock import MagicMock

    from app.db.models import User
    from app.services.auth import link_google_account
    from app.services.google_oauth import GoogleIdentity

    user = User(
        id=uuid.uuid4(),
        email='alice@example.com',
        google_sub=None,
        password_hash='!hash',
        display_name='Alice',
        role='user',
        is_active=True,
        failed_login_count=0,
        locked_until=None,
        email_verified_at=None,
    )
    db = MagicMock()
    db.scalar.side_effect = [user, None]
    result = link_google_account(
        db,
        user_id=user.id,
        identity=GoogleIdentity(sub='sub-alice', email='ALICE@example.com', name='Alice'),
        now=NOW,
        ip_address=None,
        request_id='r1',
    )
    assert result.google_sub == 'sub-alice'
    assert result.email_verified_at == NOW
    assert db.commit.call_count == 1


def test_link_google_account_rejects_email_mismatch():
    import uuid
    from unittest.mock import MagicMock

    from app.db.models import User
    from app.services.auth import link_google_account
    from app.services.google_oauth import GoogleIdentity

    user = User(
        id=uuid.uuid4(),
        email='alice@example.com',
        google_sub=None,
        password_hash='!hash',
        display_name='Alice',
        role='user',
        is_active=True,
        failed_login_count=0,
        locked_until=None,
    )
    db = MagicMock()
    db.scalar.return_value = user
    with pytest.raises(ApiError) as exc_info:
        link_google_account(
            db,
            user_id=user.id,
            identity=GoogleIdentity(sub='sub-other', email='other@example.com', name='Other'),
            now=NOW,
            ip_address=None,
            request_id='r2',
        )
    assert exc_info.value.code == 'google_email_mismatch'
    assert user.google_sub is None
    assert db.rollback.call_count == 1


def test_link_google_account_rejects_google_sub_already_used_or_different():
    import uuid
    from unittest.mock import MagicMock

    from app.db.models import User
    from app.services.auth import link_google_account
    from app.services.google_oauth import GoogleIdentity

    user = User(
        id=uuid.uuid4(),
        email='alice@example.com',
        google_sub='existing-sub',
        password_hash='!hash',
        display_name='Alice',
        role='user',
        is_active=True,
        failed_login_count=0,
        locked_until=None,
    )
    db = MagicMock()
    db.scalar.return_value = user
    with pytest.raises(ApiError) as exc_info:
        link_google_account(
            db,
            user_id=user.id,
            identity=GoogleIdentity(sub='different-sub', email='alice@example.com', name='Alice'),
            now=NOW,
            ip_address=None,
            request_id='r3',
        )
    assert exc_info.value.code == 'google_already_used'

    # Case 2: user has no sub, but another user already owns the sub.
    user2 = User(
        id=uuid.uuid4(),
        email='bob@example.com',
        google_sub=None,
        password_hash='!hash',
        display_name='Bob',
        role='user',
        is_active=True,
        failed_login_count=0,
        locked_until=None,
    )
    other = User(id=uuid.uuid4(), email='other@example.com', google_sub='taken-sub', password_hash='!google', display_name='O', role='user', is_active=True, failed_login_count=0)
    db.scalar.side_effect = [user2, other]
    with pytest.raises(ApiError) as exc_info2:
        link_google_account(
            db,
            user_id=user2.id,
            identity=GoogleIdentity(sub='taken-sub', email='bob@example.com', name='Bob'),
            now=NOW,
            ip_address=None,
            request_id='r4',
        )
    assert exc_info2.value.code == 'google_already_used'


def test_link_google_account_is_idempotent_for_same_sub():
    import uuid
    from unittest.mock import MagicMock

    from app.db.models import User
    from app.services.auth import link_google_account
    from app.services.google_oauth import GoogleIdentity

    user = User(
        id=uuid.uuid4(),
        email='alice@example.com',
        google_sub='same-sub',
        password_hash='!hash',
        display_name='Alice',
        role='user',
        is_active=True,
        failed_login_count=0,
        locked_until=None,
    )
    db = MagicMock()
    db.scalar.return_value = user
    result = link_google_account(
        db,
        user_id=user.id,
        identity=GoogleIdentity(sub='same-sub', email='alice@example.com', name='Alice'),
        now=NOW,
        ip_address=None,
        request_id='r5',
    )
    assert result is user
    assert db.commit.call_count == 0


@pytest.mark.parametrize('kind', ['admin', 'inactive', 'locked'])
def test_link_google_account_rejects_restricted_accounts(kind):
    import uuid
    from datetime import timedelta
    from unittest.mock import MagicMock

    from app.db.models import User
    from app.services.auth import link_google_account
    from app.services.google_oauth import GoogleIdentity

    user = User(
        id=uuid.uuid4(),
        email='alice@example.com',
        google_sub=None,
        password_hash='!hash',
        display_name='Alice',
        role='admin' if kind == 'admin' else 'user',
        is_active=kind != 'inactive',
        failed_login_count=0,
        locked_until=(NOW + timedelta(minutes=10)) if kind == 'locked' else None,
    )
    db = MagicMock()
    db.scalar.return_value = user
    with pytest.raises(ApiError) as exc_info:
        link_google_account(
            db,
            user_id=user.id,
            identity=GoogleIdentity(sub='sub-x', email='alice@example.com', name='Alice'),
            now=NOW,
            ip_address=None,
            request_id='r6',
        )
    assert exc_info.value.code == 'google_login_failed'



def _make_auth_client(*, settings: Settings, current_auth=None, db=None):
    from unittest.mock import MagicMock

    from fastapi.testclient import TestClient

    from app.api.deps import get_current_auth
    from app.core.clock import get_now
    from app.core.config import get_settings
    from app.db.session import get_db
    from app.main import create_app

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_now] = lambda: NOW
    app.dependency_overrides[get_db] = lambda: (db if db is not None else MagicMock())
    if current_auth is not None:
        app.dependency_overrides[get_current_auth] = lambda: current_auth
    return TestClient(app)


def test_google_start_sets_cookie_secure_from_settings():
    local_settings = Settings(
        _env_file=None,
        secret_key='k' * 40,
        google_client_id='client',
        google_client_secret='secret',
        public_base_url='http://127.0.0.1:5173',
        cookie_secure=False,
    )
    client = _make_auth_client(settings=local_settings)
    resp = client.get('/api/v1/auth/google/start', follow_redirects=False)
    assert resp.status_code == 302
    set_cookie = resp.headers['set-cookie']
    assert 'ipr_google_flow=' in set_cookie
    assert '; Secure' not in set_cookie


def test_google_callback_access_denied_redirects_cancelled_without_exchange(monkeypatch):
    from app.services import google_oauth

    settings = Settings(
        _env_file=None,
        secret_key='k' * 40,
        google_client_id='client',
        google_client_secret='secret',
        public_base_url='http://127.0.0.1:5173',
        cookie_secure=False,
    )
    called = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: called.append(True))
    client = _make_auth_client(settings=settings)
    resp = client.get('/api/v1/auth/google/callback?error=access_denied', follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers['location'] == '/#/dang-nhap?google_error=cancelled'
    assert not called


def test_google_callback_bad_cookie_redirects_failed_and_clears_cookie():
    settings = Settings(
        _env_file=None,
        secret_key='k' * 40,
        google_client_id='client',
        google_client_secret='secret',
        public_base_url='http://127.0.0.1:5173',
        cookie_secure=False,
    )
    client = _make_auth_client(settings=settings)
    resp = client.get('/api/v1/auth/google/callback?code=fake&state=fake', follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers['location'] == '/#/dang-nhap?google_error=failed'
    assert 'ipr_google_flow=' in resp.headers['set-cookie']


def test_google_link_start_rejects_admin_with_redirect():
    import uuid
    from types import SimpleNamespace

    from app.api.deps import AuthContext
    from app.db.models import User

    admin_user = User(
        id=uuid.uuid4(),
        email='admin@example.com',
        google_sub=None,
        password_hash='!hash',
        display_name='Admin',
        role='admin',
        is_active=True,
        failed_login_count=0,
    )
    auth_ctx = AuthContext(user=admin_user, session=SimpleNamespace(id=uuid.uuid4()), csrf_token='c')
    settings = Settings(
        _env_file=None,
        secret_key='k' * 40,
        google_client_id='client',
        google_client_secret='secret',
        public_base_url='http://127.0.0.1:5173',
        cookie_secure=False,
    )
    client = _make_auth_client(settings=settings, current_auth=auth_ctx)
    resp = client.get('/api/v1/auth/google/link/start', follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers['location'] == '/#/ho-so?google_error=failed'
    assert 'ipr_google_flow=""' in resp.headers.get('set-cookie', '')
    assert 'Max-Age=0' in resp.headers.get('set-cookie', '')


def test_google_callback_link_rejects_missing_or_mismatched_session(monkeypatch):
    import uuid

    from app.services import google_oauth

    settings = Settings(
        _env_file=None,
        secret_key='k' * 40,
        google_client_id='client',
        google_client_secret='secret',
        public_base_url='http://127.0.0.1:5173',
        cookie_secure=False,
    )
    flow = google_oauth.new_flow(intent='link', link_user_id=str(uuid.uuid4()))
    signed = google_oauth.sign_flow(flow, secret=settings.secret_key, now=NOW)
    monkeypatch.setattr(
        google_oauth,
        'exchange_code',
        lambda *args: {
            'iss': 'https://accounts.google.com',
            'aud': 'client',
            'exp': NOW.timestamp() + 300,
            'nonce': flow.nonce,
            'email': 'u@example.com',
            'email_verified': True,
            'sub': 'sub-u',
        },
    )
    client = _make_auth_client(settings=settings)
    client.cookies.set('ipr_google_flow', signed, path='/api/v1/auth/google')
    resp = client.get(f'/api/v1/auth/google/callback?state={flow.state}&code=fake', follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers['location'] == '/#/dang-nhap?google_error=failed'
