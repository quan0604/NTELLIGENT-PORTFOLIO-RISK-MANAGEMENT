from datetime import datetime, timezone

import pytest

from app.core.config import Settings
from app.core.errors import ApiError
from app.services.google_oauth import code_challenge, validate_claims

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def test_pkce_rfc7636():
    assert code_challenge('dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk') == 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'


@pytest.mark.parametrize(('field', 'value'), [
    ('iss', 'https://evil.example'), ('iss', None), ('aud', 'wrong'), ('aud', None),
    ('exp', 0), ('exp', None), ('nonce', 'wrong'), ('nonce', None),
    ('email_verified', False), ('email_verified', None),
    ('sub', ''), ('sub', None), ('email', ''), ('email', None),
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


def test_signed_state_is_bounded_domain_separated_and_expires():
    import base64
    import json
    from app.services.google_oauth import STATE_RECOVERY_SECONDS, new_flow, read_state, sign_state

    flow = new_flow(ui='v3')
    state = sign_state(flow.state, ui=flow.ui, secret='test-secret', now=NOW)
    assert len(state) <= 512
    payload = json.loads(base64.urlsafe_b64decode(state.split('.')[0] + '=='))
    assert set(payload) == {'id', 'ui', 'iat', 'exp'}
    assert 'test-secret' not in state
    verified = read_state(state, secret='test-secret', now=NOW)
    assert (verified.flow_id, verified.ui) == (flow.state, 'v3')
    from datetime import timedelta
    for invalid, when in ((state + 'x', NOW), (state, NOW.replace(hour=2)),
                          (state, NOW + timedelta(seconds=STATE_RECOVERY_SECONDS)), ('x' * 513, NOW)):
        with pytest.raises(ApiError):
            read_state(invalid, secret='test-secret', now=when)
    with pytest.raises(ApiError):
        read_state(state, secret='different-secret', now=NOW)
    assert STATE_RECOVERY_SECONDS > 600


def test_signed_state_rejects_validly_signed_ui_outside_allowlist():
    import base64
    import hashlib
    import hmac
    import json
    from datetime import timedelta
    from app.services.google_oauth import STATE_RECOVERY_SECONDS, read_state

    issued = int(NOW.timestamp())
    payload = base64.urlsafe_b64encode(json.dumps(
        {'id': 'a' * 43, 'ui': 'https://evil.example', 'iat': issued,
         'exp': issued + STATE_RECOVERY_SECONDS}, separators=(',', ':')
    ).encode()).rstrip(b'=').decode()
    signature = base64.urlsafe_b64encode(hmac.new(
        b'test-secret', ('iprm:google-oauth-state:v1:' + payload).encode('ascii'), hashlib.sha256
    ).digest()).rstrip(b'=').decode()
    with pytest.raises(ApiError):
        read_state(payload + '.' + signature, secret='test-secret', now=NOW + timedelta(seconds=1))


def test_flow_cookie_and_recovery_state_expiry_boundaries_are_separate():
    from datetime import timedelta
    from app.services.google_oauth import (
        FLOW_COOKIE_SECONDS, STATE_RECOVERY_SECONDS, new_flow, read_flow, read_state,
        sign_flow, sign_state,
    )

    flow = new_flow(ui='v3')
    cookie = sign_flow(flow, secret='test-secret', now=NOW)
    state = sign_state(flow.state, ui=flow.ui, secret='test-secret', now=NOW)
    assert FLOW_COOKIE_SECONDS == 600
    assert STATE_RECOVERY_SECONDS == 900
    assert read_flow(cookie, secret='test-secret', now=NOW + timedelta(seconds=600)) == flow
    with pytest.raises(ApiError):
        read_flow(cookie, secret='test-secret', now=NOW + timedelta(seconds=601))
    assert read_state(state, secret='test-secret', now=NOW + timedelta(seconds=899)).flow_id == flow.state
    with pytest.raises(ApiError):
        read_state(state, secret='test-secret', now=NOW + timedelta(seconds=900))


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


def _make_rsa_keypair():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    pub_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return priv_pem, pub_pem


def _sign_id_token(priv_pem: bytes, payload: dict, *, kid: str = 'kid-1') -> str:
    from google.auth import crypt, jwt

    signer = crypt.RSASigner.from_string(priv_pem)
    return jwt.encode(signer, payload, key_id=kid).decode('ascii')


def _mock_certs_request(certs: dict[str, str] | None = None, *, status: int = 200, error: Exception | None = None):
    import json
    from google.auth.transport import Request, Response

    class MockResp(Response):
        def __init__(self, body: bytes, code: int):
            self._body = body
            self._code = code

        @property
        def status(self):
            return self._code

        @property
        def headers(self):
            return {'content-type': 'application/json'}

        @property
        def data(self):
            return self._body

    class MockReq(Request):
        def __call__(self, url, method='GET', body=None, headers=None, timeout=None, **kwargs):
            if error is not None:
                raise error
            return MockResp(json.dumps(certs or {}).encode('utf-8'), status)

    return MockReq()


def test_exchange_verifies_real_rsa_signature_and_rejects_forged_tokens():
    import base64
    import json
    import time
    from google.auth import exceptions as google_exceptions
    from app.services.google_oauth import exchange_code

    priv1, pub1 = _make_rsa_keypair()
    priv2, _ = _make_rsa_keypair()
    now_ts = int(time.time())
    base_payload = {
        'iss': 'https://accounts.google.com',
        'aud': 'client',
        'exp': now_ts + 300,
        'iat': now_ts,
        'sub': 'sub-real',
        'email': 'real@example.com',
        'email_verified': True,
        'nonce': 'nonce-1',
    }
    valid_token = _sign_id_token(priv1, base_payload, kid='kid-1')
    certs_req = _mock_certs_request({'kid-1': pub1.decode('ascii')})
    settings = Settings(google_client_id='client', google_client_secret='fake-secret')

    calls = []

    def post(url, form):
        calls.append((url, form))
        return {'id_token': valid_token}

    claims = exchange_code(settings, 'fake-code', 'verifier', http_post=post, auth_request=certs_req)
    assert claims['sub'] == 'sub-real'
    assert calls[0][0] == 'https://oauth2.googleapis.com/token'
    assert calls[0][1]['code_verifier'] == 'verifier'
    assert calls[0][1]['grant_type'] == 'authorization_code'

    # 1) Tampered payload
    h, p, s = valid_token.split('.')
    tampered_p = base64.urlsafe_b64encode(json.dumps({**base_payload, 'sub': 'evil'}).encode()).decode().rstrip('=')
    tampered_token = f'{h}.{tampered_p}.{s}'

    # 2) Wrong signing key
    wrong_key_token = _sign_id_token(priv2, base_payload, kid='kid-1')

    # 3) Unknown kid
    unknown_kid_token = _sign_id_token(priv1, base_payload, kid='unknown-kid')

    # 4) alg=none
    none_header = base64.urlsafe_b64encode(json.dumps({'alg': 'none', 'typ': 'JWT'}).encode()).decode().rstrip('=')
    none_token = f'{none_header}.{p}.'

    # 5) HS256 using public key
    import hmac
    import hashlib
    hs_header = base64.urlsafe_b64encode(json.dumps({'alg': 'HS256', 'typ': 'JWT', 'kid': 'kid-1'}).encode()).decode().rstrip('=')
    hs_sig = base64.urlsafe_b64encode(hmac.new(pub1, f'{hs_header}.{p}'.encode(), hashlib.sha256).digest()).decode().rstrip('=')
    hs_token = f'{hs_header}.{p}.{hs_sig}'

    # 6) Wrong issuer, wrong audience, expired
    bad_iss = _sign_id_token(priv1, {**base_payload, 'iss': 'https://evil.example'}, kid='kid-1')
    bad_aud = _sign_id_token(priv1, {**base_payload, 'aud': 'other-client'}, kid='kid-1')
    expired = _sign_id_token(priv1, {**base_payload, 'exp': now_ts - 60, 'iat': now_ts - 360}, kid='kid-1')

    for bad_token in (tampered_token, wrong_key_token, unknown_kid_token, none_token, hs_token, bad_iss, bad_aud, expired):
        with pytest.raises(ApiError) as err:
            exchange_code(settings, 'fake-code', 'verifier', http_post=lambda *_: {'id_token': bad_token}, auth_request=certs_req)
        assert err.value.code == 'google_login_failed'

    # 7) Certs fetch failure / timeout
    for bad_req in (
        _mock_certs_request(status=503),
        _mock_certs_request(error=google_exceptions.TransportError('timeout')),
    ):
        with pytest.raises(ApiError) as err:
            exchange_code(settings, 'fake-code', 'verifier', http_post=post, auth_request=bad_req)
        assert err.value.code == 'google_login_failed'


def test_flow_ui_selector_signed_and_validated():
    import base64
    import json
    from app.services.google_oauth import new_flow, sign_flow, read_flow

    assert new_flow().ui == 'v2'
    flow_v3 = new_flow(ui='v3')
    assert flow_v3.ui == 'v3'
    cookie = sign_flow(flow_v3, secret='test-secret', now=NOW)
    assert read_flow(cookie, secret='test-secret', now=NOW) == flow_v3

    with pytest.raises(ApiError):
        new_flow(ui='https://evil.example')  # type: ignore[arg-type]

    # Legacy cookie without ui or tampered ui rejected
    _, sig = cookie.split('.')
    bad_payload = base64.urlsafe_b64encode(json.dumps({
        'state': flow_v3.state, 'nonce': flow_v3.nonce, 'verifier': flow_v3.verifier, 'iat': int(NOW.timestamp()), 'ui': 'v4'
    }).encode()).decode().rstrip('=')
    with pytest.raises(ApiError):
        read_flow(f'{bad_payload}.{sig}', secret='test-secret', now=NOW)


@pytest.mark.parametrize('response', [{}, {'id_token':'invalid'}, {'id_token':12}])
def test_exchange_rejects_missing_or_invalid_token(response):
    from app.services.google_oauth import exchange_code
    with pytest.raises(ApiError) as error:
        exchange_code(Settings(google_client_id='client',google_client_secret='fake-secret'), 'fake', 'verifier', http_post=lambda *_: response)
    assert error.value.code == 'google_login_failed'


def test_exchange_tolerates_small_clock_skew_and_rejects_large_future_iat():
    import time
    from app.services.google_oauth import exchange_code

    priv, pub = _make_rsa_keypair()
    now_ts = int(time.time())
    certs_req = _mock_certs_request({'kid-1': pub.decode('ascii')})
    settings = Settings(google_client_id='client', google_client_secret='fake-secret')
    base = {
        'iss': 'https://accounts.google.com',
        'aud': 'client',
        'sub': 'sub-skew',
        'email': 'skew@example.com',
        'email_verified': True,
        'nonce': 'nonce-skew',
    }
    slightly_ahead = _sign_id_token(priv, {**base, 'iat': now_ts + 5, 'exp': now_ts + 305}, kid='kid-1')
    claims = exchange_code(settings, 'fake-code', 'verifier', http_post=lambda *_: {'id_token': slightly_ahead}, auth_request=certs_req)
    assert claims['sub'] == 'sub-skew'

    far_future = _sign_id_token(priv, {**base, 'iat': now_ts + 60, 'exp': now_ts + 360}, kid='kid-1')
    with pytest.raises(ApiError) as err:
        exchange_code(settings, 'fake-code', 'verifier', http_post=lambda *_: {'id_token': far_future}, auth_request=certs_req)
    assert err.value.code == 'google_login_failed'


def test_exchange_logs_only_exception_type_without_secrets(caplog):
    import logging
    from app.services.google_oauth import exchange_code

    def boom(*args, **kwargs):
        raise TimeoutError('secret-token-value')

    with caplog.at_level(logging.WARNING, logger='app.auth.google'):
        with pytest.raises(ApiError):
            exchange_code(Settings(google_client_id='client', google_client_secret='fake-secret'), 'secret-auth-code', 'secret-verifier', http_post=boom)

    text = caplog.text
    assert 'TimeoutError' in text
    assert 'secret-token-value' not in text
    assert 'secret-auth-code' not in text
    assert 'secret-verifier' not in text
    assert 'fake-secret' not in text
