"""KB증권이 이용 중지를 알린 TR 을 부르면 사용 중단 경고를 남긴다."""

import asyncio
import logging
from typing import Any, Dict

import pytest

import kr_broker.async_support as async_kr_broker


def test_extended_hours_change_rate_ranking_warns_deprecation(caplog: pytest.LogCaptureFixture) -> None:
    broker = async_kr_broker.kbsec({})
    sent: Dict[str, Any] = {}

    async def fake_call_tr(tr_code: str, body: Dict[str, Any], *args: Any, **kwargs: Any) -> Dict[str, Any]:
        sent['tr'] = tr_code
        return {'Record1': [{'is_cd': '005930', 'is_nm': '삼성전자', 'now_prc': '71000'}]}

    broker._call_tr = fake_call_tr  # type: ignore[method-assign]

    async def run() -> Any:
        try:
            return await broker.fetch_rankings('EXTENDED_HOURS_CHANGE_RATE')
        finally:
            await broker.close()

    with caplog.at_level(logging.WARNING):
        items = asyncio.run(run())
    assert sent['tr'] == 'IVS11190'
    assert items[0]['rank'] == 1
    assert any('사용 중단' in record.getMessage() for record in caplog.records)
