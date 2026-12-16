"""KB증권 도우미 가운데 요청 픽스처로 재현할 수 없는 동작(`jti` 읽기, 호스트 주소, 토큰 차단기, 해외 체결 조회 래치, 확장 조회 TR 래치, 엄격한 한국 시각,
체결 시각 상속, 빈 행 거르기, 미국 소수점 수량 버림, `price_to_precision`, `kbsec_num`).
기대값은 TypeScript 판의 같은 테스트에서 가져왔다."""

import base64
import json
import socket
import uuid
from types import SimpleNamespace
from typing import Any, Dict, Iterator, List

import pytest

import kr_broker
from kr_broker import kbsec_envelope
from kr_broker.async_support.kbsec import token_jti
from kr_broker.base import functions as fn
from kr_broker.base.errors import ExchangeNotAvailable
from kr_broker.kbsec_fill_row import kbsec_resolve_fills, parse_kbsec_domestic_fill_row, parse_kbsec_overseas_fill_row
from kr_broker.kbsec_pick import drop_blank_rows, is_blank_row
from kr_broker.kbsec_time import kbsec_strict_kst_timestamp
from kr_broker.kbsec_token_breaker import (
    TOKEN_BREAKER_OPEN_MS, TOKEN_BREAKER_THRESHOLD, kbsec_token_breaker_state, record_kbsec_call_ok, record_token_failure,
    throw_if_token_breaker_open,
)
from kr_broker.kbsec_types import kbsec_num
from kr_broker.testing import reset_kbsec_token_breaker

MASTER: Dict[str, Any] = {
    'kospi': [{'code': '005930', 'name': '삼성전자', 'market': 'KOSPI', 'securityType': 'STOCK'},
              {'code': '069500', 'name': 'KODEX 200', 'market': 'KOSPI', 'securityType': 'ETF'}],
    'kosdaq': [], 'nasdaq': [], 'nyse': [], 'amex': [],
}


@pytest.fixture(autouse=True)
def _breaker() -> Iterator[None]:
    reset_kbsec_token_breaker()
    yield
    reset_kbsec_token_breaker()


def _b64url(value: Any) -> str:
    return base64.urlsafe_b64encode(json.dumps(value).encode('utf-8')).decode('ascii').rstrip('=')


# ============ jti ============

def test_token_jti_reads_unpadded_base64url_payloads() -> None:
    for jti in ('aaa', 'jti-01', 'x12'):
        payload = _b64url({'sub': 'token', 'jti': jti})
        assert token_jti(f'{_b64url({"typ": "JWT"})}.{payload}.sig') == jti
    assert token_jti(f'h.{_b64url({"jti": "aaa"})}.s') != token_jti(f'h.{_b64url({"jti": "bbb"})}.s')


@pytest.mark.parametrize('token', ['TOK1', 'a.b.c', f'h.{_b64url({"sub": "token"})}.s', f'h.{_b64url({"jti": ""})}.s', 'h.!!!.s', 'h..s'])
def test_token_jti_is_none_when_unknown(token: str) -> None:
    assert token_jti(token) is None


# ============ 호스트 주소 ============

def test_host_addr_uses_the_given_values_and_fills_only_the_missing_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(kbsec_envelope, '_cached_host_addr', {'ipAddr': '198.51.100.7', 'macAddr': '00-00-5E-00-53-FF'})
    broker = kr_broker.kbsec({'apiKey': 'k', 'secret': 's', 'options': {'hostAddr': {'ipAddr': '203.0.113.10'}}})
    body = json.loads(broker.sign('ivu10140', 'private', 'POST', {'shrt_cd': '005930'})['body'])
    assert body['dataHeader'] == {'ipAddr': '203.0.113.10', 'macAddr': '00-00-5E-00-53-FF'}
    assert body['dataBody'] == {'excg_clsf': '', 'shrt_cd': '005930'}


class _Probe:
    def __init__(self, address: str) -> None:
        self.address = address

    def __enter__(self) -> '_Probe':
        return self

    def __exit__(self, *exc: Any) -> None:
        return None

    def connect(self, target: Any) -> None:
        if self.address == '':
            raise OSError('Network is unreachable')

    def getsockname(self) -> Any:
        return (self.address, 40000)


@pytest.mark.parametrize('address,node,expected', [
    ('203.0.113.10', 0x00005E005301, {'ipAddr': '203.0.113.10', 'macAddr': '00-00-5E-00-53-01'}),
    # MAC 을 찾지 못한 `getnode` 는 멀티캐스트 비트를 켠 임의 값을 준다.
    ('203.0.113.10', 0x010203040506, {'ipAddr': '203.0.113.10', 'macAddr': '00-00-00-00-00-00'}),
    # 밖으로 나가는 경로가 없으면 루프백 주소다.
    ('', 0x00005E005301, {'ipAddr': '127.0.0.1', 'macAddr': '00-00-00-00-00-00'}),
    ('127.0.0.1', 0x00005E005301, {'ipAddr': '127.0.0.1', 'macAddr': '00-00-00-00-00-00'}),
])
def test_host_addr_fallbacks(monkeypatch: pytest.MonkeyPatch, address: str, node: int, expected: Dict[str, str]) -> None:
    monkeypatch.setattr(kbsec_envelope, '_cached_host_addr', None)
    monkeypatch.setattr(socket, 'socket', lambda *args: _Probe(address))
    monkeypatch.setattr(uuid, 'getnode', lambda: node)
    assert kbsec_envelope.kbsec_host_addr() == expected
    assert kbsec_envelope.kbsec_host_addr() is kbsec_envelope.kbsec_host_addr()


# ============ 토큰 차단기 ============

def test_breaker_opens_after_the_threshold_and_refuses_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fn, 'milliseconds', lambda: 1_000_000)
    for _ in range(TOKEN_BREAKER_THRESHOLD - 1):
        record_token_failure('app-a', 'IVU10140', 'TOKEN_INVALID')
    throw_if_token_breaker_open('app-a', 'IVU10140')
    record_token_failure('app-a', 'IVU10140', 'TOKEN_INVALID')
    assert kbsec_token_breaker_state('app-a') == {'streak': TOKEN_BREAKER_THRESHOLD, 'openUntil': 1_000_000 + TOKEN_BREAKER_OPEN_MS}
    with pytest.raises(ExchangeNotAvailable) as caught:
        throw_if_token_breaker_open('app-a', 'IVU10140')
    assert caught.value.retryable is False
    # 앱키마다 따로 센다.
    throw_if_token_breaker_open('app-b', 'IVU10140')


def test_breaker_closes_on_a_good_response_and_after_the_open_window(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [1_000_000]
    monkeypatch.setattr(fn, 'milliseconds', lambda: now[0])
    for _ in range(TOKEN_BREAKER_THRESHOLD):
        record_token_failure('app-a', 'IVU10140', 'TOKEN_INVALID')
    now[0] += TOKEN_BREAKER_OPEN_MS
    throw_if_token_breaker_open('app-a', 'IVU10140')
    record_kbsec_call_ok('app-a')
    assert kbsec_token_breaker_state('app-a') == {'streak': 0, 'openUntil': 0}
    record_token_failure('app-a', 'IVU10140', 'TOKEN_INVALID')
    reset_kbsec_token_breaker()
    assert kbsec_token_breaker_state('app-a') == {'streak': 0, 'openUntil': 0}


class _ScriptedSession:
    """응답을 순서대로 돌려주는 동기 판 세션. 요청 경로의 끝(`token`, TR 코드)만 기록한다."""

    def __init__(self, replies: List[Dict[str, Any]]) -> None:
        self.replies = replies
        self.seen: List[str] = []

    def request(self, method: str, url: str, **kwargs: Any) -> Any:
        self.seen.append(url.rsplit('/', 1)[-1])
        reply = self.replies[len(self.seen) - 1]
        return SimpleNamespace(status_code=reply['status'], reason='', headers={}, encoding='utf-8',
                               content=json.dumps(reply['body']).encode('utf-8'))

    def close(self) -> None:
        pass


def _broker(replies: List[Dict[str, Any]]) -> Any:
    broker = kr_broker.kbsec({'apiKey': 'app-a', 'secret': 's', 'enableRateLimit': False,
                              'options': {'hostAddr': {'ipAddr': '203.0.113.10', 'macAddr': '00-00-5E-00-53-01'}}})
    broker.session = _ScriptedSession(replies)
    return broker


TOKEN = {'status': 200, 'body': {'dataBody': {'access_token': 'kb-token', 'expires_in': 86400}}}
I445 = {'status': 500, 'body': {'dataHeader': {'processFlag': 'B', 'processCode': 'I445'}, 'dataBody': {}}}


def test_token_failure_after_rotation_is_counted_and_an_open_breaker_sends_nothing() -> None:
    broker = _broker([TOKEN, I445, TOKEN, I445])
    with pytest.raises(kr_broker.AuthenticationError):
        broker.private_post_ssqm1801({})
    assert broker.session.seen == ['token', 'ssqm1801', 'token', 'ssqm1801']
    assert kbsec_token_breaker_state('app-a')['streak'] == 1
    for _ in range(TOKEN_BREAKER_THRESHOLD - 1):
        record_token_failure('app-a', 'SSQM1801', 'TOKEN_INVALID')
    blocked = _broker([])
    with pytest.raises(ExchangeNotAvailable):
        blocked.fetch_ticker('005930/KRW')
    assert blocked.session.seen == []


def test_a_business_rejection_closes_the_breaker_but_a_bare_5xx_does_not() -> None:
    record_token_failure('app-a', 'SSQM1801', 'TOKEN_INVALID')
    with pytest.raises(ExchangeNotAvailable):
        _broker([TOKEN, {'status': 503, 'body': 'down'}]).private_post_ssqm1801({})
    assert kbsec_token_breaker_state('app-a')['streak'] == 1
    with pytest.raises(kr_broker.PermissionDenied):
        _broker([TOKEN, {'status': 500, 'body': {'dataHeader': {'processFlag': 'B', 'processCode': 'I446'}}}]).private_post_ssqm1801({})
    assert kbsec_token_breaker_state('app-a')['streak'] == 0


def test_a_token_issue_rejection_does_not_close_the_breaker() -> None:
    """발급이 거절되면 TR 을 보내지 않았으므로 토큰이 통했다는 뜻이 아니다. 차단기를 풀지 않는다."""
    record_token_failure('app-a', 'SSQM1801', 'TOKEN_INVALID')
    e021 = {'status': 500, 'body': {'dataHeader': {'processFlag': 'B', 'processCode': 'E021'}, 'dataBody': {}}}
    broker = _broker([e021, e021])
    with pytest.raises(kr_broker.AuthenticationError):
        broker.private_post_ssqm1801({})
    assert broker.session.seen == ['token', 'token']
    assert kbsec_token_breaker_state('app-a')['streak'] == 1


# ============ 해외 체결 조회 래치 ============

def test_overseas_fills_latch_after_a_business_rejection_but_not_after_a_transient_failure() -> None:
    """한 인스턴스를 여러 번 부르는 동작이라 픽스처로 볼 수 없다. 일시 오류 뒤에는 다시 부르고, 업무 오류 뒤에는 요청 없이 던진다."""
    i446 = {'status': 500, 'body': {'dataHeader': {'processFlag': 'B', 'processCode': 'I446'}, 'dataBody': {}}}
    broker = _broker([TOKEN, {'status': 503, 'body': 'down'}, i446])
    with pytest.raises(ExchangeNotAvailable):
        broker.fetch_my_trades('AAPL/USD', None, None, {'date': '20260922'})
    with pytest.raises(kr_broker.PermissionDenied):
        broker.fetch_my_trades('AAPL/USD', None, None, {'date': '20260922'})
    with pytest.raises(kr_broker.ExchangeError, match='다시 부르지 않는다'):
        broker.fetch_my_trades('AAPL/USD', None, None, {'date': '20260922'})
    assert broker.session.seen == ['token', 'spqm2103', 'spqm2103']


def test_overseas_fills_latch_only_on_account_state_codes_not_on_other_business_errors() -> None:
    """TypeScript `isPermanentFillsFailure` 와 같은 기준이다. 코드 없는 업무 오류와 조회일자 거절(2854)은 다음 호출이 KB 를 다시 부른다. H049 는 래치한다."""
    for code in ('9999', '2854'):
        broker = _broker([TOKEN, _biz_error(code), _biz_error(code)])
        for _ in range(2):
            with pytest.raises(kr_broker.ExchangeError) as caught:
                broker.fetch_my_trades('AAPL/USD', None, None, {'date': '20260926'})
            assert '다시 부르지 않는다' not in str(caught.value)
        assert broker.session.seen[:1] == ['token'] and broker.session.seen.count('spqm2103') >= 2
    broker = _broker([TOKEN, _biz_error('H049')])
    for _ in range(2):
        with pytest.raises(kr_broker.ExchangeError):
            broker.fetch_my_trades('AAPL/USD', None, None, {'date': '20260922'})
    assert broker.session.seen == ['token', 'spqm2103']


# ============ 영업일 되감기 ============

def test_a_backoff_limit_below_the_steps_cached_today_raises_bad_request_without_a_request(monkeypatch: pytest.MonkeyPatch) -> None:
    """한 인스턴스를 두 번 부르는 동작이라 픽스처로 볼 수 없다. 상한을 오늘 되감은 칸 수보다 작게 줄이면 `TypeError` 가 아니라 `BadRequest` 다."""
    monkeypatch.setattr(fn, 'milliseconds', lambda: 1789952400000)   # 2026-09-21(월) 10:00 KST
    future_date = {'status': 200, 'body': {'dataHeader': {'processFlag': 'B', 'processCode': '2854'}, 'dataBody': {}}}
    no_rows = {'status': 200, 'body': {'dataHeader': {'processFlag': 'B', 'processCode': '1861'}, 'dataBody': {}}}
    broker = _broker([TOKEN, future_date, no_rows])
    # `market` KR 로 국내 조회(`SSQM2341`)만 부른다. 심볼 없는 호출은 미국 미체결(`SPQM2204`)도 부른다.
    assert broker.fetch_open_orders(None, None, None, {'market': 'KR'}) == []   # 월요일이 2854 라 금요일로 한 칸 되감고, 그 칸 수를 그날 캐시한다
    broker.options['businessDateMaxBackoff'] = 0
    with pytest.raises(kr_broker.BadRequest):
        broker.fetch_open_orders(None, None, None, {'market': 'KR'})
    assert broker.session.seen == ['token', 'ssqm2341', 'ssqm2341']


# ============ price_to_precision ============

def test_price_to_precision_rounds_domestic_stock_prices_with_the_krx_table() -> None:
    broker = kr_broker.kbsec({'apiKey': 'k', 'secret': 's', 'options': {'masterData': MASTER}})
    assert broker.price_to_precision('005930/KRW', 70030) == '70000'
    assert broker.price_to_precision('005930/KRW', 4997) == '4995'
    assert broker.price_to_precision('069500/KRW', 35005) == '35005'
    assert broker.price_to_precision('AAPL/USD', 229.456) == '229.456'


# ============ kbsec_num ============

# 기대값은 TypeScript 판 `kbsecNum` 을 돌려 얻었다. `toFixed` 는 가운데 값을 0 에서 먼 쪽으로 올리고, Python `round` 는 짝수 쪽으로 보낸다.
@pytest.mark.parametrize('value,decimals,expected', [
    (30, 0, '30'), (2.5, 0, '3'), (-2.5, 0, '-3'), (0.03125, 4, '0.0313'), (1.005, 2, '1.00'), (1e-7, 8, '0.00000010'), (float('nan'), 0, '0'),
])
def test_kbsec_num_rounds_like_javascript_to_fixed(value: float, decimals: int, expected: str) -> None:
    assert kbsec_num(value, decimals) == expected


# ============ 확장 조회 TR 의 영구 실패 래치 ============

class _RecordingSession(_ScriptedSession):
    """`_ScriptedSession` 에 요청 본문도 남긴다."""

    def __init__(self, replies: List[Dict[str, Any]]) -> None:
        super().__init__(replies)
        self.bodies: List[Any] = []

    def request(self, method: str, url: str, **kwargs: Any) -> Any:
        self.bodies.append(json.loads(kwargs['data'].decode('utf-8')) if kwargs.get('data') else None)
        return super().request(method, url, **kwargs)


def _biz_error(code: str) -> Dict[str, Any]:
    return {'status': 500, 'body': {'dataHeader': {'processFlag': 'B', 'processCode': code}, 'dataBody': {}}}


I446_REPLY = _biz_error('I446')
EMPTY_REPLY: Dict[str, Any] = {'status': 200, 'body': {'dataHeader': {'processFlag': 'A', 'processCode': '0011'}, 'dataBody': {'Record1': []}}}
NOW_MS = 1790038800000  # 2026-09-22 10:00 KST
PNL_OPTIONS = {'marginType': 'krw', 'currencyBasis': 'foreign', 'exchangeRate': 'standard'}

# (메서드, 부르는 TR, 호출). 두 번째 호출이 요청 없이 같은 오류를 던지는지 본다.
LATCH_CASES = [
    ('fetch_overseas_stock_master', 'siam4983', lambda b: b.fetch_overseas_stock_master('AAPL/USD')),
    ('fetch_total_asset_valuation', 'ssqm0009',
     lambda b: b.fetch_total_asset_valuation({'inquiryBy': 'customer', 'basis': 'account', 'securities': 'stock'})),
    ('fetch_holding_quantities', 'ssqm1801', lambda b: b.fetch_holding_quantities()),
    ('fetch_overseas_pnl_today', 'spqm2206', lambda b: b.fetch_overseas_pnl_today(NOW_MS, PNL_OPTIONS)),
    ('fetch_overseas_pnl_period', 'spqm2207', lambda b: b.fetch_overseas_pnl_period(NOW_MS, NOW_MS, PNL_OPTIONS)),
    ('fetch_order_execution_status', 'ssqm0832', lambda b: b.fetch_order_execution_status()),
    ('fetch_realtime_order_executions', 'ssqm0833', lambda b: b.fetch_realtime_order_executions()),
    ('fetch_currency_deposits', 'spqm2220', lambda b: b.fetch_currency_deposits({'exchangeRate': 'standard'})),
    ('fetch_overseas_balance_valuation', 'spqo2226',
     lambda b: b.fetch_overseas_balance_valuation({'currencyBasis': 'foreign', 'exchangeRate': 'standard'})),
]


@pytest.mark.parametrize('name,tr,call', LATCH_CASES, ids=[case[0] for case in LATCH_CASES])
def test_extension_queries_latch_after_the_first_i446_and_rethrow_the_same_error_without_a_request(name: str, tr: str, call: Any) -> None:
    broker = _broker([TOKEN, I446_REPLY])
    with pytest.raises(kr_broker.PermissionDenied) as first:
        call(broker)
    with pytest.raises(kr_broker.PermissionDenied) as second:
        call(broker)
    assert first.value.broker_code == 'I446'
    assert second.value is first.value
    assert broker.session.seen == ['token', tr]


def test_the_extension_latch_is_per_instance_and_h049_latches_too() -> None:
    for _ in range(2):
        broker = _broker([TOKEN, I446_REPLY])
        with pytest.raises(kr_broker.PermissionDenied):
            broker.fetch_currency_deposits({'exchangeRate': 'standard'})
        assert broker.session.seen == ['token', 'spqm2220']
    broker = _broker([TOKEN, _biz_error('H049')])
    for _ in range(2):
        with pytest.raises(kr_broker.AccountNotEnabled):
            broker.fetch_currency_deposits({'exchangeRate': 'standard'})
    assert broker.session.seen == ['token', 'spqm2220']


def test_a_non_permanent_error_does_not_latch_and_the_next_call_asks_again() -> None:
    broker = _broker([TOKEN, _biz_error('9999'), {'status': 503, 'body': 'down'}, EMPTY_REPLY])
    with pytest.raises(kr_broker.ExchangeError):
        broker.fetch_currency_deposits({'exchangeRate': 'standard'})
    with pytest.raises(ExchangeNotAvailable):
        broker.fetch_currency_deposits({'exchangeRate': 'standard'})
    assert broker.fetch_currency_deposits({'exchangeRate': 'standard'})['rows'] == []
    assert broker.session.seen == ['token', 'spqm2220', 'spqm2220', 'spqm2220']


def test_one_trs_latch_does_not_block_another_tr_and_existing_methods_do_not_latch() -> None:
    broker = _broker([TOKEN, I446_REPLY, EMPTY_REPLY, I446_REPLY, I446_REPLY])
    with pytest.raises(kr_broker.PermissionDenied):
        broker.fetch_currency_deposits({'exchangeRate': 'standard'})
    assert broker.fetch_overseas_balance_valuation({'currencyBasis': 'foreign', 'exchangeRate': 'standard'})['rows'] == []
    for _ in range(2):
        with pytest.raises(kr_broker.PermissionDenied):
            broker.fetch_one_market_margin_usage()
    assert broker.session.seen == ['token', 'spqm2220', 'spqo2226', 'spqn3390', 'spqn3390']


def test_the_latch_never_covers_order_trs(monkeypatch: pytest.MonkeyPatch) -> None:
    """취소 TR 은 `_call_tr` 의 래치를 쓰지 않는다. I446 뒤에도 다음 호출은 요청을 보낸다."""
    monkeypatch.setattr(fn, 'milliseconds', lambda: 1790085600000)   # 2026-09-22 10:00 ET, 미국 정규장
    broker = _broker([TOKEN, I446_REPLY, I446_REPLY])
    broker.options['masterData'] = {**MASTER, 'nasdaq': [{'code': 'AAPL', 'name': 'APPLE INC', 'market': 'NAS', 'currency': 'USD'}]}
    for _ in range(2):
        with pytest.raises(kr_broker.PermissionDenied):
            broker.cancel_overseas_fractional_order('0000000055', 'AAPL/USD')
    assert broker.session.seen == ['token', 'skam2202', 'skam2202']


# ============ 엄격한 한국 시각 ============

def test_strict_kst_timestamp_reads_only_a_valid_six_digit_time_on_an_eight_digit_date() -> None:
    assert kbsec_strict_kst_timestamp('20260922', '093012') == 1790037012000
    assert kbsec_strict_kst_timestamp('20260922', '000000') == 1790002800000


@pytest.mark.parametrize('ymd,hms', [
    ('20260922', ''), ('20260922', '      '), ('20260922', '93012'), ('20260922', '09301500'), ('20260922', '240000'), ('20260922', '096000'),
    ('20260922', '093060'), ('20260922', '09:30:1'), ('', '093012'), ('2026092', '093012'), ('20260931', '093012'), ('00000000', '093012'),
    (None, '093012'), ('20260922', None),
])
def test_strict_kst_timestamp_is_none_instead_of_midnight(ymd: Any, hms: Any) -> None:
    assert kbsec_strict_kst_timestamp(ymd, hms) is None


# ============ 체결 시각 상속 ============

_FILL_HEADER = {'ordr_no': 'H1', 'stnd_is_no': 'A005930', 'trd_dl_ccd_nm': '현금매수', 'ordr_q': '6', 'tl_ccls_q': '1', 'ccls_uprc': '70000',
                'ccls_ntc_tm': '093012', 'ordr_dt': '20260922'}


def _fill_continuation(**over: Any) -> Dict[str, Any]:
    return {'ordr_no': '0000000000', 'stnd_is_no': ' ', 'trd_dl_ccd_nm': ' ', 'ordr_q': '0', 'tl_ccls_q': '2', 'ccls_uprc': '70000',
            'ccls_ntc_tm': '      ', 'ordr_dt': '        ', **over}


def _resolve(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return kbsec_resolve_fills([parse_kbsec_domestic_fill_row(row) for row in rows])


def test_continuation_rows_inherit_the_previous_rows_time_and_order_date() -> None:
    fills = _resolve([_FILL_HEADER, _fill_continuation(), _fill_continuation(ccls_ntc_tm='093500'), _fill_continuation()])
    assert [fill.get('time') for fill in fills] == ['093012', '093012', '093500', '093500']
    assert [fill.get('orderDate') for fill in fills] == ['20260922'] * 4


def test_a_header_row_does_not_inherit_and_an_empty_chain_stays_empty() -> None:
    fills = _resolve([_FILL_HEADER, {**_FILL_HEADER, 'ordr_no': 'H2', 'ccls_ntc_tm': '      ', 'ordr_dt': ''}, _fill_continuation()])
    assert [fill.get('time') for fill in fills] == ['093012', None, None]
    assert [fill.get('orderDate') for fill in fills] == ['20260922', None, None]
    assert all('time' not in fill and 'orderDate' not in fill for fill in fills[1:])


def test_a_continuation_row_without_a_header_has_nothing_to_inherit() -> None:
    fills = _resolve([_fill_continuation(), _FILL_HEADER])
    assert 'time' not in fills[0] and 'orderDate' not in fills[0]
    assert fills[0]['orderId'] == ''
    assert fills[1]['time'] == '093012'


def test_overseas_fills_never_carry_a_time() -> None:
    fills = kbsec_resolve_fills([parse_kbsec_overseas_fill_row({
        'ordr_no': 'U1', 'is_cd': 'AAPL', 'dl_clsf_nm': '매수', 'ccls_q_p6': '1', 'frgn_ccls_prc_p6': '200', 'ccls_ttm': '09301500', 'ordr_ttm': '093000'})])
    assert len(fills) == 1
    assert 'time' not in fills[0]


# ============ 빈 행 거르기 ============

def test_a_row_is_blank_only_when_every_value_is_none_or_whitespace() -> None:
    assert is_blank_row({'a': '', 'b': '   ', 'c': None})
    assert is_blank_row({})
    assert not is_blank_row({'a': '', 'b': '0'})
    assert not is_blank_row({'a': '0.00'})
    assert not is_blank_row({'a': 0})
    assert drop_blank_rows('SIAM4983', [{'a': ' '}, {'a': 'x'}, {'a': None}]) == [{'a': 'x'}]


# ============ 미국 소수점 매도 수량 ============

@pytest.mark.parametrize('amount,expected', [
    (0.5, '0.500000'), (2.14, '2.140000'), (1.9999999, '1.999999'), (0.1435009, '0.143500'), (3, '3.000000'),
    (0.1 + 0.2, '0.300000'), (1.1, '1.100000'),
])
def test_us_fractional_sell_truncates_the_quantity_to_six_decimals_as_text(amount: float, expected: str) -> None:
    broker = _broker([TOKEN, {'status': 200, 'body': {'dataHeader': {'processFlag': 'A', 'processCode': '0011'}, 'dataBody': {'ordr_no': '7'}}}])
    session = _RecordingSession(broker.session.replies)
    broker.session = session
    order = broker._create_overseas_fractional_sell(broker.market('AAPL/USD'), amount, {})
    body = session.bodies[-1]['dataBody']
    assert (body['dcml_ordr_q_p6'], body['amt_q_clsf'], body['spclz_ordr_ccd'], body['frgn_ordr_typ_cd']) == (expected, '1', '34', 'E')
    # 반환 수량은 보낸(버린) 수량이다. 호출자가 준 수량이 아니다.
    assert order['amount'] == float(expected) and order['side'] == 'sell' and order['info']['fillConfirmed'] is False


def test_us_fractional_sell_that_truncates_to_zero_raises_without_a_request_unless_sell_all() -> None:
    broker = _broker([])
    with pytest.raises(kr_broker.InvalidOrder):
        broker._create_overseas_fractional_sell(broker.market('AAPL/USD'), 1e-7, {})
    assert broker.session.seen == []
    broker = _broker([TOKEN, {'status': 200, 'body': {'dataHeader': {'processFlag': 'A', 'processCode': '0011'}, 'dataBody': {'ordr_no': '7'}}}])
    broker._create_overseas_fractional_sell(broker.market('AAPL/USD'), 1e-7, {'sellAll': True})
    assert broker.session.seen == ['token', 'skam2201']


# ============ 미국 미체결(SPQM2204) ============

NO_ROWS_REPLY: Dict[str, Any] = {'status': 200, 'body': {'dataHeader': {'processFlag': 'B', 'processCode': '1861'}, 'dataBody': {}}}


def _us_rows_reply(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {'status': 200, 'body': {'dataHeader': {'processFlag': 'A', 'processCode': '0011'}, 'dataBody': {'Record1': rows}}}


def _weekday(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fn, 'milliseconds', lambda: NOW_MS)


def test_open_orders_without_symbol_skip_a_permanent_us_failure_once_and_never_ask_again(monkeypatch: pytest.MonkeyPatch,
                                                                                         caplog: pytest.LogCaptureFixture) -> None:
    _weekday(monkeypatch)
    broker = _broker([TOKEN, NO_ROWS_REPLY, I446_REPLY, NO_ROWS_REPLY])
    with caplog.at_level('WARNING'):
        assert broker.fetch_open_orders() == []
        assert broker.fetch_open_orders() == []
    assert broker.session.seen == ['token', 'ssqm2341', 'spqm2204', 'ssqm2341']   # 두 번째는 래치돼 미국 요청이 없다
    skips = [record for record in caplog.records if '국내 결과만 돌려준다' in record.getMessage()]
    assert len(skips) == 1


def test_open_orders_still_raise_for_an_explicit_us_scope_and_for_non_permanent_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    _weekday(monkeypatch)
    broker = _broker([TOKEN, I446_REPLY])
    for _ in range(2):
        with pytest.raises(kr_broker.PermissionDenied):
            broker.fetch_open_orders(None, None, None, {'market': 'US'})
        with pytest.raises(kr_broker.PermissionDenied):
            broker.fetch_open_orders('AAPL/USD')
    assert broker.session.seen == ['token', 'spqm2204']
    broker = _broker([TOKEN, NO_ROWS_REPLY, _biz_error('9999')])
    with pytest.raises(kr_broker.ExchangeError):
        broker.fetch_open_orders()


def test_cancel_all_orders_cancels_domestic_first_and_logs_a_summary_when_the_us_query_fails(monkeypatch: pytest.MonkeyPatch,
                                                                                           caplog: pytest.LogCaptureFixture) -> None:
    _weekday(monkeypatch)
    broker = _broker([TOKEN, NO_ROWS_REPLY, _biz_error('9999')])
    with caplog.at_level('WARNING'), pytest.raises(kr_broker.ExchangeError):
        broker.cancel_all_orders()
    assert broker.session.seen == ['token', 'ssqm2341', 'spqm2204']
    assert any('국내 취소 결과 요약' in record.getMessage() and 'attempted=0' in record.getMessage() for record in caplog.records)
    # 영구 실패는 국내 결과만 돌려준다. 미국을 명시하면 던지고 요약 로그도 없다.
    broker = _broker([TOKEN, NO_ROWS_REPLY, I446_REPLY])
    assert broker.cancel_all_orders() == []
    caplog.clear()
    with caplog.at_level('WARNING'), pytest.raises(kr_broker.PermissionDenied):
        _broker([TOKEN, I446_REPLY]).cancel_all_orders(None, {'market': 'US'})
    assert not any('국내 취소 결과 요약' in record.getMessage() for record in caplog.records)


def test_us_open_orders_query_general_and_fractional_and_keep_amount_based_fractional_rows_open(monkeypatch: pytest.MonkeyPatch) -> None:
    _weekday(monkeypatch)
    general = {'ordr_no': '1', 'shrt_is_cd': 'AAPL', 'etc_trd_ccd': '02', 'frgn_ordr_q_p6': '2', 'nccls_q_p6': '2', 'ccls_q_p6': '0'}
    amount_based = {'ordr_no': '2', 'shrt_is_cd': 'AAPL', 'etc_trd_ccd': '02', 'frgn_ordr_q_p6': '0', 'nccls_q_p6': '0', 'fcrncy_ordr_amt': '25.5'}
    done = {'ordr_no': '3', 'shrt_is_cd': 'AAPL', 'etc_trd_ccd': '02', 'frgn_ordr_q_p6': '1', 'nccls_q_p6': '0', 'fcrncy_ordr_amt': '10'}   # 수량 주문이라 잔량 0 이면 미체결이 아니다
    zero_amount = {'ordr_no': '4', 'shrt_is_cd': 'AAPL', 'etc_trd_ccd': '02', 'frgn_ordr_q_p6': '0', 'nccls_q_p6': '0', 'fcrncy_ordr_amt': '0'}
    broker = _broker([TOKEN, _us_rows_reply([general]), _us_rows_reply([amount_based, done, zero_amount])])
    session = _RecordingSession(broker.session.replies)
    broker.session = session
    orders = broker.fetch_open_orders(None, None, None, {'market': 'US'})
    assert session.seen == ['token', 'spqm2204', 'spqm2204']
    assert [body['dataBody']['dl_clsf'] for body in session.bodies[1:]] == ['1', '2']
    assert [body['dataBody']['ccls_clsf'] for body in session.bodies[1:]] == ['2', '2']
    assert [(order['id'], order['info']['fractional']) for order in orders] == [('1', False), ('2', True)]
    assert orders[1]['cost'] == 25.5 and orders[1]['amount'] is None and orders[1]['remaining'] is None and orders[1]['status'] == 'open'
    assert orders[0]['amount'] == 2 and orders[0]['remaining'] == 2


def test_us_open_orders_for_a_symbol_raise_bad_response_on_a_blank_ticker_row(monkeypatch: pytest.MonkeyPatch) -> None:
    _weekday(monkeypatch)
    blank = {'ordr_no': '9', 'shrt_is_cd': '', 'etc_trd_ccd': '02', 'frgn_ordr_q_p6': '1', 'nccls_q_p6': '1'}
    broker = _broker([TOKEN, _us_rows_reply([blank]), NO_ROWS_REPLY])
    with pytest.raises(kr_broker.BadResponse):
        broker.fetch_open_orders('AAPL/USD')
    broker = _broker([TOKEN, _us_rows_reply([blank]), NO_ROWS_REPLY])
    orders = broker.fetch_open_orders(None, None, None, {'market': 'US'})
    assert [order['id'] for order in orders] == ['9'] and orders[0]['symbol'] is None
