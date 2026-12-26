"""PostgreSQL regression for Google identity migration."""
import pytest
from sqlalchemy import text
from tests.test_migration_0006_v1_data_pg import schema_engine, _migrate, _downgrade, _seed_v1  # noqa: F401

pytestmark = pytest.mark.postgres


def _assert_flow_cookie_cleared(response):
    from app.api.deps import SESSION_COOKIE_NAME
    flow_headers = [value.lower() for value in response.headers.get_list('set-cookie')
                    if value.lower().startswith('ipr_google_flow=')]
    assert len(flow_headers) == 1
    assert 'max-age=0' in flow_headers[0]
    assert 'path=/api/v1/auth/google' in flow_headers[0]
    assert not any(value.lower().startswith(f'{SESSION_COOKIE_NAME.lower()}=')
                   for value in response.headers.get_list('set-cookie'))


def test_trailing_slash_callback_is_rejected_without_redirect(new_client, monkeypatch, db_session):
    from app.services import google_oauth
    client = new_client(google_client_id='client', google_client_secret='secret')
    called = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: called.append(True))
    response = client.get('/api/v1/auth/google/callback/', params={'code': 'fake-code', 'state': 'fake-state'}, follow_redirects=False)
    assert response.status_code == 404
    assert 'location' not in response.headers
    assert not called
    assert db_session.execute(text('SELECT count(*) FROM sessions')).scalar_one() == 0


def test_google_migration_preserves_existing_user(schema_engine):
    _migrate(schema_engine, '0016_price_alerts')
    seed = _seed_v1(schema_engine)
    _migrate(schema_engine, '0017_google_login')
    with schema_engine.connect() as conn:
        assert conn.execute(text('SELECT google_sub FROM users WHERE id=:id'), {'id': seed['user_id']}).scalar_one() is None
    _downgrade(schema_engine, '0016_price_alerts')
    _migrate(schema_engine, '0017_google_login')
    with schema_engine.connect() as conn:
        assert conn.execute(text('SELECT count(*) FROM users WHERE id=:id AND google_sub IS NULL'), {'id': seed['user_id']}).scalar_one() == 1


def test_callback_new_and_existing_sub(new_client, monkeypatch, db_session):
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth
    claims = {'iss':'https://accounts.google.com','aud':'client','exp':2000000000,'email':'new@example.com','email_verified':True,'sub':'sub-1'}
    def exchange(settings, code, verifier):
        return {**claims, 'nonce': nonce[0]}
    monkeypatch.setattr(google_oauth, 'exchange_code', exchange)
    client = new_client(google_client_id='client', google_client_secret='secret')
    nonce = ['']
    def run():
        start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
        assert start.status_code == 302
        query = parse_qs(urlsplit(start.headers['location']).query)
        nonce[0] = query['nonce'][0]
        return client.get('/api/v1/auth/google/callback', params={'state':query['state'][0], 'code':'fake'}, follow_redirects=False)
    response = run()
    assert response.status_code == 302
    assert response.headers['location'] == '/#/tong-quan'
    assert client.get('/api/v1/auth/me').status_code == 200
    assert run().status_code == 302
    assert db_session.execute(text("SELECT count(*) FROM users WHERE google_sub='sub-1'")).scalar_one() == 1


def test_callback_bad_state_never_exchanges_or_creates_session(new_client, monkeypatch):
    from app.services import google_oauth
    client = new_client(google_client_id='client', google_client_secret='secret')
    called = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: called.append(True))
    client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    response = client.get('/api/v1/auth/google/callback?code=fake&state=wrong', follow_redirects=False)
    assert response.status_code == 401
    assert response.json()['error']['code'] == 'google_login_failed'
    assert response.headers.get('location') is None
    assert not called
    assert client.get('/api/v1/auth/me').status_code == 401


@pytest.mark.parametrize('case', ['password_email', 'admin', 'inactive', 'locked', 'different_sub'])
def test_google_denies_conflicting_or_restricted_account(new_client, db_session, case):
    from datetime import timedelta
    from app.core.config import Settings
    from app.core.errors import ApiError
    from app.db.models import User
    from app.services.auth import login_with_google, register_user
    from app.services.google_oauth import GoogleIdentity
    from tests.conftest import START, TEST_SECRET
    from sqlalchemy import select
    settings = Settings(_env_file=None, secret_key=TEST_SECRET)
    user = register_user(db_session, email='existing@example.com', password='long-password-here', display_name='x', now=START, ip_address=None, request_id=None)
    if case != 'password_email':
        user.google_sub = 'known-sub'
    if case == 'admin': user.role = 'admin'
    if case == 'inactive': user.is_active = False
    if case == 'locked': user.locked_until = START + timedelta(minutes=10)
    db_session.commit()
    sub = 'other-sub' if case in ('password_email', 'different_sub') else 'known-sub'
    with pytest.raises(ApiError):
        login_with_google(db_session, GoogleIdentity(sub, 'existing@example.com', 'Name'), settings=settings, now=START, ip_address=None, user_agent=None, request_id=None)
    db_session.expire_all()
    stored = db_session.scalar(select(User).where(User.email == 'existing@example.com'))
    assert stored.google_sub == (None if case == 'password_email' else 'known-sub')
    assert db_session.execute(text('SELECT count(*) FROM sessions')).scalar_one() == 0


def test_google_only_password_is_invalid(new_client, db_session):
    from tests.conftest import START, TEST_SECRET
    from app.core.config import Settings
    from app.services.auth import login_with_google
    from app.services.google_oauth import GoogleIdentity
    from tests.helpers import login
    login_with_google(db_session, GoogleIdentity('only-sub','only@example.com','Test'), settings=Settings(_env_file=None, secret_key=TEST_SECRET), now=START, ip_address=None, user_agent=None, request_id=None)
    response = login(new_client(), 'only@example.com', 'some-password')
    assert response.status_code == 401
    assert response.json()['error']['code'] == 'invalid_credentials'


def test_two_callbacks_same_sub_create_one_account(new_client, monkeypatch, db_session):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth
    barrier = Barrier(2)
    clients = [new_client(google_client_id='client', google_client_secret='secret') for _ in range(2)]
    queries = [parse_qs(urlsplit(c.get('/api/v1/auth/google/start', follow_redirects=False).headers['location']).query) for c in clients]
    nonce_by_code = {'one': queries[0]['nonce'][0], 'two': queries[1]['nonce'][0]}
    def exchange(settings, code, verifier):
        barrier.wait(timeout=10)
        return {'iss':'accounts.google.com','aud':'client','exp':2000000000,'email':'race@example.com','email_verified':True,'sub':'race-sub','nonce':nonce_by_code[code]}
    monkeypatch.setattr(google_oauth, 'exchange_code', exchange)
    def call(i):
        return clients[i].get('/api/v1/auth/google/callback', params={'code':['one','two'][i], 'state':queries[i]['state'][0]}, follow_redirects=False).status_code
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert list(executor.map(call, range(2))) == [302, 302]
    assert db_session.execute(text("SELECT count(*) FROM users WHERE google_sub='race-sub'")).scalar_one() == 1


@pytest.mark.parametrize('case', ['password_email','admin','inactive','locked','different_sub'])
def test_callback_rejects_restricted_accounts(new_client, db_session, monkeypatch, case):
    from urllib.parse import parse_qs, urlsplit
    from datetime import timedelta
    from app.services import google_oauth
    from app.services.auth import register_user
    from tests.conftest import START
    user = register_user(db_session, email='blocked@example.com', password='long-password-here', display_name='Test', now=START, ip_address=None, request_id=None)
    if case != 'password_email': user.google_sub = 'known'
    if case == 'admin': user.role = 'admin'
    if case == 'inactive': user.is_active = False
    if case == 'locked': user.locked_until = START + timedelta(minutes=5)
    db_session.commit()
    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    query = parse_qs(urlsplit(start.headers['location']).query)
    sub = 'different' if case in ('password_email','different_sub') else 'known'
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: {'iss':'accounts.google.com','aud':'client','exp':2000000000,'email':'blocked@example.com','email_verified':True,'sub':sub,'nonce':query['nonce'][0]})
    result = client.get('/api/v1/auth/google/callback', params={'code':'fake','state':query['state'][0]}, follow_redirects=False)
    assert result.status_code == 302
    expected_error = 'email_conflict' if case in ('password_email', 'different_sub') else 'login_failed'
    assert result.headers['location'] == f'/#/dang-nhap?google_error={expected_error}'
    assert client.get('/api/v1/auth/me').status_code == 401
    db_session.expire_all()
    assert db_session.get(type(user), user.id).google_sub == (None if case == 'password_email' else 'known')
    assert db_session.execute(text('SELECT count(*) FROM sessions')).scalar_one() == 0


@pytest.mark.parametrize('case', ['missing','tampered','expired','wrong_state','unicode_state'])
def test_bad_flow_never_exchanges(new_client, monkeypatch, clock, case):
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth
    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    query = parse_qs(urlsplit(start.headers['location']).query)
    state = query['state'][0]
    called = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: called.append(True))
    if case == 'missing': client.cookies.clear()
    if case == 'tampered':
        value = client.cookies.get('ipr_google_flow')
        client.cookies.set('ipr_google_flow', value + 'x', domain='testserver.local', path='/api/v1/auth/google')
    if case == 'expired': clock.advance(minutes=11)
    if case == 'wrong_state': state = 'wrong'
    if case == 'unicode_state': state = 'đ'
    response = client.get('/api/v1/auth/google/callback', params={'code':'fake', 'state':state}, follow_redirects=False)
    if case in ('wrong_state', 'unicode_state'):
        assert response.status_code == 401
        assert response.json()['error']['code'] == 'google_login_failed'
        assert response.headers.get('location') is None
    else:
        assert response.status_code == 302
        assert response.headers['location'] == '/#/dang-nhap?google_error=login_failed'
    assert not called
    assert client.get('/api/v1/auth/me').status_code == 401


@pytest.mark.parametrize('case', ['wrong_state', 'missing_state', 'unicode_state', 'duplicate_state', 'cross_flow'])
def test_callback_error_requires_unambiguous_matching_state_and_preserves_flow(new_client, monkeypatch, case):
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth

    client = new_client(google_client_id='client', google_client_secret='secret')
    first = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    first_state = parse_qs(urlsplit(first.headers['location']).query)['state'][0]
    first_cookie = client.cookies.get('ipr_google_flow')
    second_state = first_state
    if case == 'cross_flow':
        second = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
        second_state = parse_qs(urlsplit(second.headers['location']).query)['state'][0]
        client.cookies.set('ipr_google_flow', first_cookie, domain='testserver.local', path='/api/v1/auth/google')

    exchanges = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: exchanges.append(True))
    if case == 'missing_state':
        path = '/api/v1/auth/google/callback?error=access_denied'
    elif case == 'unicode_state':
        path = '/api/v1/auth/google/callback?error=access_denied&state=%C4%91'
    elif case == 'duplicate_state':
        path = f'/api/v1/auth/google/callback?error=access_denied&state={first_state}&state={second_state}'
    else:
        path = f'/api/v1/auth/google/callback?error=access_denied&state={second_state if case == "cross_flow" else "wrong"}'
    response = client.get(path, follow_redirects=False)

    assert response.status_code == 401
    assert response.json()['error']['code'] == 'google_login_failed'
    assert response.headers.get('location') is None
    assert not any('ipr_google_flow=' in value and ('Max-Age=0' in value or 'max-age=0' in value.lower()) for value in response.headers.get_list('set-cookie'))
    assert client.cookies.get('ipr_google_flow') == first_cookie
    assert not exchanges


@pytest.mark.parametrize('case', ['duplicate_code', 'duplicate_error', 'code_and_error'])
def test_callback_rejects_ambiguous_code_or_error_without_consuming_flow(new_client, monkeypatch, case):
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth

    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    state = parse_qs(urlsplit(start.headers['location']).query)['state'][0]
    cookie = client.cookies.get('ipr_google_flow')
    exchanges = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: exchanges.append(True))

    if case == 'duplicate_code':
        path = f'/api/v1/auth/google/callback?state={state}&code=one&code=two'
    elif case == 'duplicate_error':
        path = f'/api/v1/auth/google/callback?state={state}&error=access_denied&error=server_error'
    else:
        path = f'/api/v1/auth/google/callback?state={state}&code=one&error=access_denied'
    response = client.get(path, follow_redirects=False)

    assert response.status_code == 401
    assert response.json()['error']['code'] == 'google_login_failed'
    assert response.headers.get('location') is None
    assert client.cookies.get('ipr_google_flow') == cookie
    assert not any('ipr_google_flow=' in value and ('Max-Age=0' in value or 'max-age=0' in value.lower())
                   for value in response.headers.get_list('set-cookie'))
    assert not exchanges
    assert client.get('/api/v1/auth/me').status_code == 401


def test_signed_state_recovers_v3_error_when_flow_cookie_missing(new_client, monkeypatch, db_session):
    from sqlalchemy import text
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth

    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    state = parse_qs(urlsplit(start.headers['location']).query)['state'][0]
    client.cookies.clear()
    called = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: called.append(True))
    response = client.get('/api/v1/auth/google/callback', params={'error': 'access_denied', 'state': state}, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers['location'] == '/#/dang-nhap?google_error=cancelled'
    _assert_flow_cookie_cleared(response)
    assert not called
    assert client.get('/api/v1/auth/me').status_code == 401
    assert db_session.execute(text('SELECT count(*) FROM sessions')).scalar_one() == 0


def test_expired_flow_cookie_recovers_only_from_live_signed_state(new_client, monkeypatch, clock, db_session):
    from sqlalchemy import text
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth

    client = new_client(google_client_id='client', google_client_secret='secret', public_base_url='https://localhost:9443')
    start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    state = parse_qs(urlsplit(start.headers['location']).query)['state'][0]
    calls = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: calls.append(True))
    clock.advance(seconds=601)

    response = client.get('/api/v1/auth/google/callback', params={'error': 'access_denied', 'state': state}, follow_redirects=False)

    assert response.status_code == 302
    assert response.headers['location'] == '/#/dang-nhap?google_error=cancelled'
    _assert_flow_cookie_cleared(response)
    assert not calls
    assert client.get('/api/v1/auth/me').status_code == 401
    assert db_session.execute(text('SELECT count(*) FROM sessions')).scalar_one() == 0


def test_signed_state_recovers_v2_error_without_exchange_or_session(new_client, monkeypatch, db_session):
    from sqlalchemy import text
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth

    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', follow_redirects=False)
    state = parse_qs(urlsplit(start.headers['location']).query)['state'][0]
    client.cookies.clear()
    exchanges = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: exchanges.append(True))

    response = client.get('/api/v1/auth/google/callback', params={'error': 'access_denied', 'state': state}, follow_redirects=False)

    assert response.status_code == 401
    assert response.json()['error']['code'] == 'google_login_failed'
    assert response.headers.get('location') is None
    _assert_flow_cookie_cleared(response)
    assert not exchanges
    assert client.get('/api/v1/auth/me').status_code == 401
    assert db_session.execute(text('SELECT count(*) FROM sessions')).scalar_one() == 0


def test_signed_state_recovers_v3_error_when_flow_cookie_is_tampered(new_client, monkeypatch, db_session):
    from sqlalchemy import text
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth

    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    state = parse_qs(urlsplit(start.headers['location']).query)['state'][0]
    cookie = client.cookies.get('ipr_google_flow')
    client.cookies.set('ipr_google_flow', cookie + 'x', domain='testserver.local', path='/api/v1/auth/google')
    exchanges = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: exchanges.append(True))

    response = client.get('/api/v1/auth/google/callback', params={'error': 'access_denied', 'state': state}, follow_redirects=False)

    assert response.status_code == 302
    assert response.headers['location'] == '/#/dang-nhap?google_error=cancelled'
    _assert_flow_cookie_cleared(response)
    assert not exchanges
    assert client.get('/api/v1/auth/me').status_code == 401
    assert db_session.execute(text('SELECT count(*) FROM sessions')).scalar_one() == 0


def test_valid_v2_cancellation_returns_json_and_clears_flow_cookie(new_client, monkeypatch, db_session):
    from sqlalchemy import text
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth

    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', follow_redirects=False)
    state = parse_qs(urlsplit(start.headers['location']).query)['state'][0]
    exchanges = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: exchanges.append(True))

    response = client.get('/api/v1/auth/google/callback', params={'error': 'access_denied', 'state': state}, follow_redirects=False)

    assert response.status_code == 401
    assert response.json()['error']['code'] == 'google_login_failed'
    assert response.headers.get('location') is None
    _assert_flow_cookie_cleared(response)
    assert not exchanges
    assert client.get('/api/v1/auth/me').status_code == 401
    assert db_session.execute(text('SELECT count(*) FROM sessions')).scalar_one() == 0


def test_replayed_signed_state_without_flow_cookie_never_exchanges(new_client, monkeypatch):
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth

    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    state = parse_qs(urlsplit(start.headers['location']).query)['state'][0]
    client.cookies.clear()
    called = []
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: called.append(True))
    response = client.get('/api/v1/auth/google/callback', params={'state': state, 'code': 'replayed-code'}, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers['location'] == '/#/dang-nhap?google_error=login_failed'
    assert not called


def test_unexpected_google_login_error_rolls_back_and_logs_no_exception_text(new_client, monkeypatch, db_session, caplog):
    import time
    from urllib.parse import parse_qs, urlsplit
    from app.api.deps import SESSION_COOKIE_NAME
    from app.db.models import User
    from app.services import auth as auth_service, google_oauth
    from sqlalchemy import text

    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    query = parse_qs(urlsplit(start.headers['location']).query)
    monkeypatch.setattr(google_oauth, 'exchange_code', lambda *args: {
        'iss': 'accounts.google.com', 'aud': 'client', 'exp': int(time.time()) + 300,
        'email': 'exception@example.com', 'email_verified': True, 'sub': 'exception-sub',
        'nonce': query['nonce'][0],
    })

    def fail(db, *args, **kwargs):
        db.add(User(email='rollback@example.com', google_sub='rollback-sub', password_hash='!google',
                   display_name='Rollback', role='user', is_active=True, failed_login_count=0))
        raise RuntimeError('sentinel-secret-value')

    monkeypatch.setattr(auth_service, 'login_with_google', fail)
    response = client.get('/api/v1/auth/google/callback', params={'state': query['state'][0], 'code': 'fake'}, follow_redirects=False)
    assert response.status_code == 302
    assert response.headers['location'] == '/#/dang-nhap?google_error=provider_error'
    assert not any(f'{SESSION_COOKIE_NAME}=' in value for value in response.headers.get_list('set-cookie'))
    assert any('ipr_google_flow=' in value and ('Max-Age=0' in value or 'max-age=0' in value.lower()) for value in response.headers.get_list('set-cookie'))
    assert 'sentinel-secret-value' not in caplog.text
    assert 'RuntimeError' in caplog.text
    assert db_session.execute(text('SELECT count(*) FROM sessions')).scalar_one() == 0
    assert db_session.execute(text("SELECT count(*) FROM users WHERE email='rollback@example.com'")).scalar_one() == 0
    assert client.get('/api/v1/auth/me').status_code == 401


def test_provider_disabled(new_client):
    client = new_client()
    assert client.get('/api/v1/auth/providers').json() == {
        'google': False,
        'phone_login': False,
        'phone_registration': False,
        'phone_password_reset': False,
    }
    assert client.get('/api/v1/auth/google/start', follow_redirects=False).status_code == 404


def test_insecure_or_invalid_public_base_disables_google(new_client):
    for base in ('http://localhost:9443', 'https://example.com/path?x=1', 'https://user@example.com'):
        client = new_client(google_client_id='client', google_client_secret='secret', public_base_url=base)
        assert client.get('/api/v1/auth/providers').json() == {
            'google': False,
            'phone_login': False,
            'phone_registration': False,
            'phone_password_reset': False,
        }
        assert client.get('/api/v1/auth/google/start', follow_redirects=False).status_code == 404


def test_v3_flow_verifies_real_jwt_redirects_to_overview_and_supports_logout(new_client, monkeypatch, db_session):
    import time
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth
    from tests.test_v3_google_oauth import _make_rsa_keypair, _mock_certs_request, _sign_id_token

    priv, pub = _make_rsa_keypair()
    certs_req = _mock_certs_request({'kid-pg': pub.decode('ascii')})
    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    assert start.status_code == 302
    query = parse_qs(urlsplit(start.headers['location']).query)

    now_ts = int(time.time())
    id_tok = _sign_id_token(
        priv,
        {
            'iss': 'https://accounts.google.com',
            'aud': 'client',
            'exp': now_ts + 300,
            'iat': now_ts,
            'sub': 'v3-sub-1',
            'email': 'v3user@example.com',
            'email_verified': True,
            'nonce': query['nonce'][0],
        },
        kid='kid-pg',
    )
    monkeypatch.setattr(google_oauth, '_default_auth_request', lambda: certs_req)
    monkeypatch.setattr(google_oauth, '_post_form', lambda url, form: {'id_token': id_tok})

    cb = client.get('/api/v1/auth/google/callback', params={'state': query['state'][0], 'code': 'fake-code'}, follow_redirects=False)
    assert cb.status_code == 302
    assert cb.headers['location'] == '/#/tong-quan'
    set_cookies = cb.headers.get_list('set-cookie')
    assert any('ipr_google_flow=' in c and ('Max-Age=0' in c or 'max-age=0' in c.lower()) for c in set_cookies)

    me = client.get('/api/v1/auth/me')
    assert me.status_code == 200
    csrf = me.json()['csrf_token']
    logout_res = client.post('/api/v1/auth/logout', headers={'X-CSRF-Token': csrf, 'Origin': 'http://127.0.0.1:5173'})
    assert logout_res.status_code == 204
    assert client.get('/api/v1/auth/me').status_code == 401


def test_start_rejects_arbitrary_ui_and_ignores_referer(new_client):
    client = new_client(google_client_id='client', google_client_secret='secret')
    for bad_ui in ('v4', 'https://evil.example', '/#/tong-quan', ''):
        res = client.get('/api/v1/auth/google/start', params={'ui': bad_ui}, follow_redirects=False)
        assert res.status_code in (400, 422)
        assert 'ipr_google_flow' not in res.cookies

    # Referer must not switch default legacy V2 flow to V3
    from app.services.google_oauth import read_flow
    from tests.conftest import START, TEST_SECRET
    res_ref = client.get(
        '/api/v1/auth/google/start',
        headers={'Referer': 'https://localhost:9443/#/dang-nhap'},
        follow_redirects=False,
    )
    assert res_ref.status_code == 302
    flow = read_flow(res_ref.cookies.get('ipr_google_flow'), secret=TEST_SECRET, now=START)
    assert flow.ui == 'v2'


@pytest.mark.parametrize('scenario,expected_error', [
    ('cancelled', 'cancelled'),
    ('provider_error', 'provider_error'),
    ('email_conflict', 'email_conflict'),
])
def test_v3_callback_failures_redirect_with_safe_error_and_clear_cookie(new_client, monkeypatch, db_session, scenario, expected_error):
    import time
    from urllib.parse import parse_qs, urlsplit
    from app.services import google_oauth
    from app.services.auth import register_user
    from tests.conftest import START
    from tests.test_v3_google_oauth import _make_rsa_keypair, _mock_certs_request, _sign_id_token

    if scenario == 'email_conflict':
        register_user(db_session, email='conflict@example.com', password='long-password-here', display_name='C', now=START, ip_address=None, request_id=None)

    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', params={'ui': 'v3'}, follow_redirects=False)
    query = parse_qs(urlsplit(start.headers['location']).query)

    if scenario == 'cancelled':
        cb = client.get('/api/v1/auth/google/callback', params={'error': 'access_denied', 'state': query['state'][0]}, follow_redirects=False)
    else:
        priv, pub = _make_rsa_keypair()
        certs_req = _mock_certs_request({'kid-err': pub.decode('ascii')})
        monkeypatch.setattr(google_oauth, '_default_auth_request', lambda: certs_req)
        if scenario == 'provider_error':
            # Forged token
            monkeypatch.setattr(google_oauth, '_post_form', lambda url, form: {'id_token': 'bad.jwt.sig'})
        else:
            now_ts = int(time.time())
            tok = _sign_id_token(
                priv,
                {'iss': 'https://accounts.google.com', 'aud': 'client', 'exp': now_ts + 300, 'iat': now_ts,
                 'sub': 'sub-conflict', 'email': 'conflict@example.com', 'email_verified': True, 'nonce': query['nonce'][0]},
                kid='kid-err',
            )
            monkeypatch.setattr(google_oauth, '_post_form', lambda url, form: {'id_token': tok})
        cb = client.get('/api/v1/auth/google/callback', params={'code': 'fake', 'state': query['state'][0]}, follow_redirects=False)

    assert cb.status_code == 302
    assert cb.headers['location'] == f'/#/dang-nhap?google_error={expected_error}'
    _assert_flow_cookie_cleared(cb)
    assert client.get('/api/v1/auth/me').status_code == 401
    assert db_session.execute(text('SELECT count(*) FROM sessions')).scalar_one() == 0


def test_v2_invalid_state_preserves_flow_cookie(new_client, monkeypatch):
    from urllib.parse import parse_qs, urlsplit
    client = new_client(google_client_id='client', google_client_secret='secret')
    start = client.get('/api/v1/auth/google/start', follow_redirects=False)
    query = parse_qs(urlsplit(start.headers['location']).query)
    res = client.get('/api/v1/auth/google/callback', params={'code': 'fake', 'state': 'wrong-state'}, follow_redirects=False)
    assert res.status_code == 401
    assert res.json()['error']['code'] == 'google_login_failed'
    set_cookies = res.headers.get_list('set-cookie')
    assert not any('ipr_google_flow=' in c and ('Max-Age=0' in c or 'max-age=0' in c.lower()) for c in set_cookies)
    assert client.cookies.get('ipr_google_flow') is not None
