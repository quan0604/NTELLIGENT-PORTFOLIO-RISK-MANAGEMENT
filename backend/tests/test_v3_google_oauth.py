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
