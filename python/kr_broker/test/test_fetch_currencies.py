"""`has['fetchCurrencies']` 와 실제 동작의 일치. 세 증권사는 통화 목록을 따로 받지 않고 종목에서 만든 목록을 돌려주므로 `'emulated'` 다."""

import asyncio

import pytest

import kr_broker
import kr_broker.async_support as async_kr_broker

NAMES = ['kis', 'toss', 'kbsec']


@pytest.mark.parametrize('name', NAMES)
def test_sync_fetch_currencies_is_emulated(name: str) -> None:
    broker = getattr(kr_broker, name)({})
    assert broker.has['fetchCurrencies'] == 'emulated'
    assert broker.fetch_currencies() is broker.currencies


@pytest.mark.parametrize('name', NAMES)
def test_async_fetch_currencies_is_emulated(name: str) -> None:
    broker = getattr(async_kr_broker, name)({})
    assert broker.has['fetchCurrencies'] == 'emulated'

    async def run() -> None:
        try:
            assert await broker.fetch_currencies() is broker.currencies
        finally:
            await broker.close()

    asyncio.run(run())
