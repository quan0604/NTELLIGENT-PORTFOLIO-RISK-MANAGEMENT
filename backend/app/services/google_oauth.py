"""Các phép kiểm độc lập cho luồng Google OAuth."""
from __future__ import annotations

import base64
import hashlib
import math
import secrets
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.core.errors import ApiError

UiTarget = Literal['v2', 'v3']
VALID_UI_TARGETS: tuple[UiTarget, ...] = ('v2', 'v3')
STATE_RECOVERY_SECONDS = 900
FLOW_COOKIE_SECONDS = 600
MAX_SIGNED_STATE_LENGTH = 512
ID_TOKEN_CLOCK_SKEW_SECONDS = 30


def _failure() -> ApiError:
    return ApiError(401, 'google_login_failed', 'Không thể đăng nhập bằng Google. Vui lòng thử lại.')


def validate_ui_target(ui: str | None) -> UiTarget:
    if ui is None:
        return 'v2'
    if ui in VALID_UI_TARGETS:
        return ui  # type: ignore[return-value]
    raise ApiError(400, 'validation_error', 'Giao diện đích không hợp lệ.')


@dataclass(frozen=True)
class FlowState:
    state: str
    nonce: str
    verifier: str
    ui: UiTarget = 'v2'
    intent: Literal['login', 'link'] = 'login'
    link_user_id: str | None = None


@dataclass(frozen=True)
class VerifiedState:
    flow_id: str
    ui: UiTarget


def new_flow(ui: UiTarget = 'v2', *, intent: Literal['login', 'link'] = 'login', link_user_id: str | None = None) -> FlowState:
    validated_ui = validate_ui_target(ui)
    if intent not in ('login', 'link'):
        raise ValueError('Invalid OAuth flow intent')
    if intent == 'link' and (not isinstance(link_user_id, str) or not link_user_id.strip()):
        raise ValueError('link_user_id is required for link flow')
    if intent == 'login' and link_user_id is not None:
        raise ValueError('link_user_id must be None for login flow')
    return FlowState(*(secrets.token_urlsafe(32) for _ in range(3)), ui=validated_ui,
                     intent=intent, link_user_id=link_user_id)


def code_challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode('ascii')).digest()).rstrip(b'=').decode('ascii')


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str
    name: str


def validate_claims(claims: dict, *, settings, nonce: str, now: datetime) -> GoogleIdentity:
    sub, email, exp = claims.get('sub'), claims.get('email'), claims.get('exp')
    if (claims.get('iss') not in ('https://accounts.google.com', 'accounts.google.com')
        or claims.get('aud') != settings.google_client_id
        or not isinstance(exp, (int, float)) or isinstance(exp, bool) or not math.isfinite(exp) or not exp > now.timestamp()
        or claims.get('nonce') != nonce or claims.get('email_verified') is not True
        or not isinstance(sub, str) or not sub.strip()
        or not isinstance(email, str) or not email.strip()):
        raise _failure()
    from pydantic import EmailStr, TypeAdapter, ValidationError
    try:
        email = TypeAdapter(EmailStr).validate_python(email)
    except ValidationError:
        raise _failure() from None
    name = claims.get('name')
    return GoogleIdentity(sub=sub, email=email.strip().lower(), name=name if isinstance(name, str) else '')


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode('ascii')


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def sign_flow(flow: FlowState, *, secret: str, now: datetime) -> str:
    import hmac
    import json
    payload = _b64(json.dumps({'state': flow.state, 'nonce': flow.nonce, 'verifier': flow.verifier,
                               'ui': flow.ui, 'intent': flow.intent, 'link_user_id': flow.link_user_id,
                               'iat': int(now.timestamp())}, separators=(',', ':')).encode())
    mac = hmac.new(secret.encode(), ('iprm:google-flow-cookie:v1:' + payload).encode(), hashlib.sha256).digest()
    return payload + '.' + _b64(mac)


def read_flow(cookie: str | None, *, secret: str, now: datetime) -> FlowState:
    import hmac
    import json
    try:
        if not cookie or len(cookie) > 2048:
            raise ValueError()
        payload, signature = cookie.split('.')
        expected = _b64(hmac.new(secret.encode(), ('iprm:google-flow-cookie:v1:' + payload).encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError()
        data = json.loads(_unb64(payload))
        age = now.timestamp() - data['iat']
        ui = data.get('ui')
        if not 0 <= age <= FLOW_COOKIE_SECONDS or ui not in VALID_UI_TARGETS or any(not isinstance(data[k], str) or not data[k] for k in ('state','nonce','verifier')):
            raise ValueError()
        intent = data.get('intent', 'login')
        link_user_id = data.get('link_user_id')
        if intent not in ('login', 'link'):
            raise ValueError()
        if intent == 'link' and (not isinstance(link_user_id, str) or not link_user_id.strip()):
            raise ValueError()
        if intent == 'login' and link_user_id is not None:
            raise ValueError()
        return FlowState(data['state'], data['nonce'], data['verifier'], ui, intent, link_user_id)
    except (ValueError, TypeError, KeyError, UnicodeError, OverflowError):
        raise _failure() from None


def sign_state(flow_id: str, *, ui: UiTarget, secret: str, now: datetime) -> str:
    import hmac
    import json

    if not flow_id.isascii() or not 32 <= len(flow_id) <= 64 or ui not in VALID_UI_TARGETS:
        raise _failure()
    issued = int(now.timestamp())
    payload = _b64(json.dumps(
        {'id': flow_id, 'ui': ui, 'iat': issued, 'exp': issued + STATE_RECOVERY_SECONDS},
        separators=(',', ':'),
    ).encode('utf-8'))
    signature = _b64(hmac.new(
        secret.encode(), ('iprm:google-oauth-state:v1:' + payload).encode('ascii'), hashlib.sha256
    ).digest())
    return payload + '.' + signature


def read_state(value: str | None, *, secret: str, now: datetime) -> VerifiedState:
    import hmac
    import json

    try:
        if not value or len(value) > MAX_SIGNED_STATE_LENGTH or value.count('.') != 1:
            raise ValueError()
        payload, signature = value.split('.')
        expected = _b64(hmac.new(
            secret.encode(), ('iprm:google-oauth-state:v1:' + payload).encode('ascii'), hashlib.sha256
        ).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError()
        data = json.loads(_unb64(payload))
        issued, expires, flow_id, ui = data['iat'], data['exp'], data['id'], data['ui']
        now_ts = int(now.timestamp())
        if (not isinstance(issued, int) or isinstance(issued, bool)
            or not isinstance(expires, int) or isinstance(expires, bool)
            or expires - issued != STATE_RECOVERY_SECONDS or issued > now_ts
            or expires <= now_ts or ui not in VALID_UI_TARGETS
            or not isinstance(flow_id, str) or not flow_id.isascii() or not 32 <= len(flow_id) <= 64):
            raise ValueError()
        return VerifiedState(flow_id=flow_id, ui=ui)
    except (ValueError, TypeError, KeyError, UnicodeError, OverflowError):
        raise _failure() from None


def callback_uri(settings) -> str:
    return settings.public_base_url.rstrip('/') + '/api/v1/auth/google/callback'


def authorize_url(settings, flow: FlowState, *, secret: str, now: datetime) -> str:
    from urllib.parse import urlencode
    return 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode({
        'client_id': settings.google_client_id, 'redirect_uri': callback_uri(settings),
        'response_type': 'code', 'scope': 'openid email profile',
        'state': sign_state(flow.state, ui=flow.ui, secret=secret, now=now),
        'nonce': flow.nonce, 'code_challenge': code_challenge(flow.verifier), 'code_challenge_method': 'S256',
    })


def _post_form(url: str, form: dict) -> dict:
    import json
    from urllib.parse import urlencode
    from urllib.request import Request, urlopen
    request = Request(url, data=urlencode(form).encode(), headers={'Content-Type': 'application/x-www-form-urlencoded'})
    with urlopen(request, timeout=10) as response:
        return json.loads(response.read(65537))


def _default_auth_request():
    from google.auth.transport.requests import Request as GoogleAuthRequest

    class _TimeoutGoogleAuthRequest(GoogleAuthRequest):
        def __call__(self, url, method='GET', body=None, headers=None, timeout=10, **kwargs):
            return super().__call__(url, method=method, body=body, headers=headers, timeout=10, **kwargs)

    return _TimeoutGoogleAuthRequest()


def exchange_code(settings, code: str, verifier: str, http_post=None, auth_request=None) -> dict:
    import logging
    from google.oauth2 import id_token as google_id_token
    try:
        post = http_post or _post_form
        data = post('https://oauth2.googleapis.com/token', {
            'client_id': settings.google_client_id, 'client_secret': settings.google_client_secret.get_secret_value(),
            'code': code, 'code_verifier': verifier, 'redirect_uri': callback_uri(settings), 'grant_type': 'authorization_code',
        })
        token = data['id_token']
        if not isinstance(token, str) or len(token) > 16384:
            raise ValueError()
        claims = google_id_token.verify_oauth2_token(
            token,
            auth_request or _default_auth_request(),
            audience=settings.google_client_id,
            clock_skew_in_seconds=ID_TOKEN_CLOCK_SKEW_SECONDS,
        )
        if not isinstance(claims, dict):
            claims = dict(claims)
        return claims
    except Exception as exc:
        logging.getLogger('app.auth.google').warning(
            'Google token exchange failed exception_type=%s', type(exc).__name__
        )
        raise _failure() from None
