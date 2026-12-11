"""주문 요청 앞의 토큰 준비에는 마감이 있다. 마감을 넘기면 주문을 보내지 않고 `OrderTokenNotReady` 로 끝낸다(결과 불명이 아니다).
TS 판 `order-token-deadline.test.ts`, `toss-order-token-deadline.test.ts`, `kbsec-order-token-deadline.test.ts` 와 같은 규칙이다.

동기 판은 토큰 준비를 중간에 끊을 수 없어, 준비가 끝난 뒤 마감을 넘겼으면 주문을 보내지 않는다. 비동기 판은 마감에서 바로 던진다.
"""

import asyncio
import time
from typing import Any, Dict, List, Optional

import pytest

import kr_broker
import kr_broker.async_support
from kr_broker.async_support.base.exchange import Exchange as AsyncExchange, HttpResponse
from kr_broker.base.errors import (
    AuthenticationError, OrderOutcomeUnknown, OrderTokenNotReady, RequestTimeout, TossTokenRejected,
)
from kr_broker.base.exchange import ORDER_TOKEN_READY_DEADLINE_MS, Exchange as SyncExchange
from kr_broker.kbsec_error_codes import KBSEC_ERROR_DETAIL
from kr_broker.kbsec_token_breaker import reset_kbsec_token_breaker

# 테스트의 마감(밀리초)과, 그보다 확실히 긴 토큰 준비 시간(초).
DEADLINE_MS = 50
SLOW_SECONDS = 0.3


def _describe(base: Dict[str, Any], deep_extend: Any) -> Dict[str, Any]:
    return deep_extend(base, {
        'id': 'fake',
        'urls': {'api': {'private': 'https://example.invalid'}},
        'requiredCredentials': {'apiKey': False, 'secret': False, 'uid': False},
    })


class SyncSlowToken(SyncExchange):
    """`authenticate` 가 `token_seconds` 초 걸리는 가짜 증권사."""

    def __init__(self, token_seconds: float, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(config)
        self.token_seconds = token_seconds
        self.sent: List[str] = []

    def describe(self) -> Dict[str, Any]:
        return _describe(super().describe(), self.deep_extend)

    def authenticate(self, path: str, api: Any, method: str, params: Dict[str, Any], headers: Any, body: Any) -> None:
        time.sleep(self.token_seconds)

    def http_request(self, method: str, url: str, headers: Any = None, body: Any = None, timeout_ms: Any = None) -> Any:
        self.sent.append(url)
        return _Response('{"id":"O1"}')


class AsyncSlowToken(AsyncExchange):
    def __init__(self, token_seconds: float, config: Optional[Dict[str, Any]] = None, fail_late: bool = False) -> None:
        super().__init__(config)
        self.token_seconds = token_seconds
        self.fail_late = fail_late
        self.sent: List[str] = []

    def describe(self) -> Dict[str, Any]:
        return _describe(super().describe(), self.deep_extend)

    async def authenticate(self, path: str, api: Any, method: str, params: Dict[str, Any], headers: Any, body: Any) -> None:
        await asyncio.sleep(self.token_seconds)
        if self.fail_late:
            raise RuntimeError('late token failure')

    async def http_request(self, method: str, url: str, headers: Any = None, body: Any = None, timeout_ms: Any = None) -> Any:
        self.sent.append(url)
        return HttpResponse(200, '', {}, 'utf-8', b'{"id":"O1"}')


class _Response:
    def __init__(self, body: str) -> None:
        self.status_code = 200
        self.reason = ''
        self.headers: Dict[str, str] = {}
        self.encoding = 'utf-8'
        self.content = body.encode('utf-8')


def _call(ex: Any, order: bool = True) -> Any:
    """비공개 요청 하나를 보내고 결과나 오류를 돌려준다. 비동기 판은 같은 루프에서 인스턴스를 닫는다."""
    config = {'order': True} if order else {}
    if isinstance(ex, AsyncExchange):
        async def run() -> Any:
            try:
                return await ex.fetch2('orders', 'private', 'POST', {}, None, None, config)
            except Exception as e:
                return e
            finally:
                await ex.close()
        return asyncio.run(run())
    try:
        return ex.fetch2('orders', 'private', 'POST', {}, None, None, config)
    except Exception as e:
        return e


@pytest.mark.parametrize('cls', [SyncSlowToken, AsyncSlowToken])
def test_order_is_not_sent_when_token_is_not_ready_by_the_deadline(cls: Any) -> None:
    ex = cls(SLOW_SECONDS, {'orderTokenDeadline': DEADLINE_MS})

    error = _call(ex)

    assert isinstance(error, OrderTokenNotReady)
    assert ex.sent == []  # 요청이 나가지 않았다


@pytest.mark.parametrize('cls', [SyncSlowToken, AsyncSlowToken])
def test_order_token_not_ready_is_not_an_unknown_outcome(cls: Any) -> None:
    error = _call(cls(SLOW_SECONDS, {'orderTokenDeadline': DEADLINE_MS}))

    assert isinstance(error, OrderTokenNotReady)
    assert not isinstance(error, (OrderOutcomeUnknown, RequestTimeout))
    assert error.retryable is True
    assert error.detail == 'order-token-not-ready'
    assert kr_broker.OrderTokenNotReady is OrderTokenNotReady
    assert kr_broker.async_support.OrderTokenNotReady is OrderTokenNotReady


@pytest.mark.parametrize('cls', [SyncSlowToken, AsyncSlowToken])
def test_order_is_sent_when_token_is_ready_in_time(cls: Any) -> None:
    ex = cls(0.0, {'orderTokenDeadline': 5_000})

    assert _call(ex) == {'id': 'O1'}
    assert len(ex.sent) == 1


@pytest.mark.parametrize('cls', [SyncSlowToken, AsyncSlowToken])
def test_reads_have_no_token_deadline(cls: Any) -> None:
    ex = cls(SLOW_SECONDS, {'orderTokenDeadline': DEADLINE_MS})

    assert _call(ex, order=False) == {'id': 'O1'}
    assert len(ex.sent) == 1


def test_default_deadline_is_15_seconds() -> None:
    assert ORDER_TOKEN_READY_DEADLINE_MS == 15_000
    assert SyncSlowToken(0.0)._order_token_deadline_ms() == 15_000
    assert SyncSlowToken(0.0, {'orderTokenDeadline': 2_000})._order_token_deadline_ms() == 2_000


def test_async_late_token_failure_is_swallowed() -> None:
    """마감을 넘긴 토큰 준비가 나중에 실패해도 '처리 안 된 예외' 경고를 남기지 않는다."""
    unhandled: List[Dict[str, Any]] = []

    async def run() -> Any:
        asyncio.get_running_loop().set_exception_handler(lambda _loop, context: unhandled.append(context))
        ex = AsyncSlowToken(0.1, {'orderTokenDeadline': 10}, fail_late=True)
        try:
            return await ex.fetch2('orders', 'private', 'POST', {}, None, None, {'order': True})
        except Exception as e:
            return e
        finally:
            await ex.close()  # 밀린 준비가 끝날 때까지 기다린다

    error = asyncio.run(run())

    assert isinstance(error, OrderTokenNotReady)
    assert unhandled == []


# ============ 토큰 거절 뒤 재전송 ============

def _toss(sync: bool) -> Any:
    config = {'apiKey': 'k', 'secret': 's', 'enableRateLimit': False, 'orderTokenDeadline': DEADLINE_MS}
    return kr_broker.toss(config) if sync else kr_broker.async_support.toss(config)


@pytest.mark.parametrize('sync', [True, False])
def test_toss_second_order_request_is_not_sent_when_invalidation_misses_the_deadline(sync: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    broker = _toss(sync)
    sent: List[Dict[str, Any]] = []

    def fetch_once_sync(*args: Any) -> Any:
        sent.append(args[-1])
        raise TossTokenRejected('token-revoked', failed_token='old')

    async def fetch_once_async(*args: Any) -> Any:
        return fetch_once_sync(*args)

    def invalidate_sync(_token: Any) -> None:
        time.sleep(SLOW_SECONDS)

    async def invalidate_async(_token: Any) -> None:
        await asyncio.sleep(SLOW_SECONDS)

    fetch_once = fetch_once_sync if sync else fetch_once_async
    invalidate = invalidate_sync if sync else invalidate_async
    monkeypatch.setattr(broker, '_fetch_once', fetch_once)
    monkeypatch.setattr(broker.token_auth(), 'invalidate', invalidate)

    error = _settle(broker, lambda: broker.fetch2('orders', 'private', 'POST', {}, None, None, {'order': True}))

    assert isinstance(error, OrderTokenNotReady)
    assert len(sent) == 1  # 첫 시도만 나갔다
    assert sent[0].get('orderTokenUntil') is not None  # 두 시도가 나눠 쓸 마감을 첫 시도 앞에서 정했다


@pytest.mark.parametrize('sync', [True, False])
def test_kbsec_retry_is_not_sent_when_rotation_misses_the_deadline(sync: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    reset_kbsec_token_breaker()
    config = {'apiKey': 'k', 'secret': 's', 'enableRateLimit': False, 'orderTokenDeadline': DEADLINE_MS}
    broker = kr_broker.kbsec(config) if sync else kr_broker.async_support.kbsec(config)
    parent = SyncExchange if sync else AsyncExchange
    sent: List[Dict[str, Any]] = []

    def rejected() -> AuthenticationError:
        return AuthenticationError('token invalid', detail=KBSEC_ERROR_DETAIL['TOKEN_INVALID'])

    def base_fetch2_sync(self: Any, *args: Any) -> Any:
        sent.append(args[-1])
        raise rejected()

    async def base_fetch2_async(self: Any, *args: Any) -> Any:
        return base_fetch2_sync(self, *args)

    def rotate_sync(_token: Any) -> None:
        time.sleep(SLOW_SECONDS)

    async def rotate_async(_token: Any) -> None:
        await asyncio.sleep(SLOW_SECONDS)

    base_fetch2 = base_fetch2_sync if sync else base_fetch2_async
    rotate = rotate_sync if sync else rotate_async
    monkeypatch.setattr(parent, 'fetch2', base_fetch2)
    monkeypatch.setattr(broker._get_auth(), 'rotate_after_token_failure', rotate)
    try:
        error = _settle(broker, lambda: broker.fetch2('SKAM2101', 'private', 'POST', {}, None, None, {'order': True}))
    finally:
        reset_kbsec_token_breaker()

    assert isinstance(error, OrderTokenNotReady)
    assert len(sent) == 1


def _settle(broker: Any, start: Any) -> Any:
    """`start()` 를 불러 결과나 오류를 돌려준다. 비동기 판은 코루틴을 끝까지 돌리고 같은 루프에서 인스턴스를 닫는다."""
    try:
        call = start()
    except Exception as e:
        return e
    if not asyncio.iscoroutine(call):
        return call

    async def run() -> Any:
        try:
            return await call
        except Exception as e:
            return e
        finally:
            await broker.close()
    return asyncio.run(run())
