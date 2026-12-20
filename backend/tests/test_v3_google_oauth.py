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
