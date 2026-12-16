"""KB증권 Open API(`class kbsec(Exchange, ImplicitAPI)`). TypeScript 판 `ts/src/kbsec.ts` 와 `ts/src/kbsec/kbsec-auth.ts` 를 옮겼다.
인증과 요청 봉투, 오류 처리, 토큰 복구, 시세(`fetch_ticker`, `fetch_order_book`, `fetch_ohlcv`, `fetch_trades`), 수수료 추정
(`fetch_trading_fee`), 휴장일(`fetch_market_calendar`, `refresh_market_calendar`), 투자자 매매동향(`fetch_investor_trading`), 주문·체결 조회
(`fetch_order`, `fetch_orders`, `fetch_open_orders`, `fetch_closed_orders`, `fetch_canceled_orders`, `fetch_my_trades`, `fetch_overseas_order_status`),
잔고(`fetch_balance`, `fetch_one_market_margin`), 주문(`create_order`, `create_trigger_order`, `create_market_buy_order_with_cost`, `edit_order`,
`cancel_order`, `cancel_all_orders`, `fetch_marketable_buy_price`), 시세·정보 확장 메서드(`fetch_stocks`, `fetch_trading_restriction`,
`fetch_stock_warnings`, `fetch_company_profile`, `fetch_foreign_brokers`, `fetch_program_trading_trend`, `fetch_market_overview`, `fetch_rankings`,
`fetch_new_high_low`, `fetch_investor_ranking`, `fetch_theme_groups`, `fetch_sector_ranking`, `fetch_market_fund_flow`, `fetch_exchange_rates`,
`fetch_world_indices`, `fetch_holidays`, `fetch_overseas_candles`), 계좌 조회 확장 메서드(매수가능금액 `fetch_buyable_amount`,
`fetch_overseas_buyable_amount`, `fetch_one_market_buying_power`, `fetch_overseas_orderable_amount`, `fetch_fractional_buyable_amount`, 잔고·손익
`fetch_unrealized_pnl`, `fetch_account_summary`, `fetch_realtime_asset_valuation`, `fetch_integrated_balance`, `fetch_realized_pnl`,
`fetch_realized_pnl_daily`, `fetch_realized_pnl_by_symbol`, 소수점 `fetch_fractional_holdings`, `fetch_overseas_fractional_holdings`,
`fetch_fractional_trades`, `fetch_fractional_orders`, `fetch_overseas_fractional_orders`, `fetch_overseas_fractional_order_history`, 예약주문 조회
`fetch_reserved_order_results`, `fetch_reserved_orders`, 계좌원장 `fetch_account_ledger`, `fetch_cma_ledger`, `fetch_ledger_entry_detail`,
예수금 `fetch_withdrawable_amount`, `fetch_deposit_details`, `fetch_one_market_margin_usage`, `fetch_one_market_settlement_detail`, 그 밖에
`fetch_corporate_actions`, `fetch_coupons`, `fetch_overseas_orders`, 정산 `fetch_domestic_settlements`, `fetch_overseas_settlements`, 그 밖의 TR
`fetch_overseas_stock_master`, `fetch_total_asset_valuation`, `fetch_holding_quantities`, `fetch_overseas_pnl_today`, `fetch_overseas_pnl_period`,
`fetch_order_execution_status`, `fetch_realtime_order_executions`, `fetch_currency_deposits`, `fetch_overseas_balance_valuation`), 예약주문
(`create_reserved_order`, `cancel_reserved_order`), 소수점 취소(`cancel_fractional_order`, `cancel_overseas_fractional_order`)를 옮겼다. 공개 메서드와 통합 메서드의 `has` 는 TypeScript 판과 같다. 모든 TR 은 암묵 메서드로
부를 수 있다.

.. code-block:: python

    import kr_broker
    broker = kr_broker.kbsec({'apiKey': APP_KEY, 'secret': APP_SECRET})
    ticker = broker.fetch_ticker('005930/KRW')
    body = broker.private_post_ssqm1801({'inq_clsf': '1', 'mkt_tm_ccd': '1'})['dataBody']

자격증명
    `apiKey` 는 앱키, `secret` 은 앱시크릿이다. KB 는 계좌번호를 받지 않는다(계좌가 앱키에 묶인다). 모의투자 서버가 없어
    `set_sandbox_mode(True)` 는 `NotSupported` 다.

심볼
    국내는 `005930/KRW`, 미국은 `AAPL/USD` 다. 종목 목록을 받지 않고 심볼 모양으로 종목을 만든다(`market['info']['country']` 가 `KR` 이나 `US`).
    현금 코드와 같은 티커(`USD`)는 `commonStockCodes` 의 통합 코드로 심볼을 만든다(`ProShares Ultra Semiconductors/USD`). 입력은 `USD/USD` 도 받는다.

주문
    주문 TR 은 다시 보내지 않는다. 시간 초과나 연결 끊김, 증권사 오류 코드 없는 5xx 는 `OrderOutcomeUnknown` 이다(토큰 무효 `I445` 는 접수 전
    거절이라 재발급 뒤 한 번 다시 보낸다). 주문과 정정은 장 시간 밖이면 요청 없이 `MarketClosed` 다. 판정은 세 증권사 공용 게이트(`trading_hours`)이고,
    국내는 판정 전에 휴장일 캘린더를 받는다. 미국 종목은 `options['masterData']` 로 상장 거래소를 알아야 낸다. 국내 지정가는 `masterData` 가
    주식이라고 알려 주면 호가 단위를 요청 전에 확인한다(`InvalidOrder`, `detail` `price-tick-invalid`). 접수 뒤에는 체결내역(`fetch_my_trades`)으로
    체결을 확정하고, 확정하지 못하면 `info['fillConfirmed']` 가 `False` 다. 예약주문(`create_reserved_order`, `cancel_reserved_order`)은 장 밖에
    걸어 두는 주문이라 장 시간 게이트를 거치지 않지만, 주문 TR 이라 다시 보내지 않는 것은 같다. 메서드마다 규칙은 메서드 설명에 있다.

요청
    모든 호출이 `POST /api/v1/{trcode}` 이고 본문은 `{dataHeader, dataBody}` 봉투다. `dataBody` 는 TR 입력 레이아웃(`kbsec_tr_inputs`)의 빠진 필드를
    빈 문자열로 채워 보낸다. 업무 오류는 HTTP 200 으로도 500 으로도 온다. 봉투의 `processFlag` 가 정본이고, `processCode` 는 오류의 `broker_code` 에 싣는다.
    토큰이 무효(HTTP 401, `I445`)면 토큰을 회전하고 한 번만 다시 보낸다. 그 뒤에도 토큰 실패가 이어지면 차단기(`kbsec_token_breaker`)가 호출을 멈춘다.

옵션
    `tokenStore`(토큰 저장소), `masterData`(국내 종목 유형과 시장, 해외 종목의 상장 거래소. `price_to_precision`, 통합차트의 시장구분, 주문 게이트가 쓴다),
    `nxtRouting`(정규장 국내 주문을 SOR 로 보낸다), `blockAuctionBuys`(종가 동시호가의 신규 매수를 막는다), `confirmBudget`(체결 확정 조회 예산),
    `marketableLimitBuffer`(해외 시장가 매수를 대체하는 지정가의 버퍼), `hostAddr`(TR 본문에 싣는 `{'ipAddr', 'macAddr'}`.
    주지 않으면 이 호스트의 주소를 찾아 쓴다. KB 는 빈 값을 받지 않는다), `krwIntegratedMargin`(원마켓 계좌의 미국 주식 매수여력을 원화 환산분으로
    보강, 환율은 `usdKrwRate`)다.
"""

import base64
import datetime
import json
import logging
import math
import re
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Dict, List, Optional, Set, Tuple, cast

from kr_broker.abstract.kbsec import ImplicitAPI
from kr_broker.async_support.base.exchange import Exchange
from kr_broker.async_support.base.runtime import maybe_await, new_lock
from kr_broker.async_support.base.token_store import refresh_token_with_lock
from kr_broker.async_support.execution_confirm import confirm_execution_detailed, fill_deviation_bps, trade_list_probe
from kr_broker.async_support.market_calendar import refresh_market_calendar as refresh_shared_market_calendar
from kr_broker.base import functions as fn
from kr_broker.base.decimal_to_precision import DECIMAL_PLACES, NO_PADDING, PAD_WITH_ZERO, ROUND, TICK_SIZE, TRUNCATE, decimal_to_precision
from kr_broker.base.errors import (
    ArgumentsRequired, AuthenticationError, BadRequest, BadResponse, BadSymbol, BaseError, ExchangeError, ExchangeNotAvailable, InvalidOrder,
    MarketClosed, NetworkError, NotSupported, NullResponse, OrderNotFound, RateLimitExceeded,
)
from kr_broker.base.exchange import assert_secure_url, body_for_error, kst_trade_timestamps, url_for_error
from kr_broker.base.precise import Precise
from kr_broker.base.token_store import BrokerTokenStore, token_store_key
from kr_broker.base.types import ApiName, Balances, Int, Market, MarketInterface, Num, Order, OrderBook, Str, Ticker, Trade, TradingFeeInterface
from kr_broker.broker_time import candle_period_utc_ms, kst_ymd
from kr_broker.edit_order_amount import assert_whole_remaining_edit
from kr_broker.kbsec_chart import (
    KBSEC_CHART_MAX, KBSEC_OVERSEAS_CHART_CODE, KBSEC_OVERSEAS_CHART_MAX, KBSEC_OVERSEAS_CHART_PERIOD, KBSEC_TIMEFRAMES, kbsec_bar_ms,
    kbsec_candle_timestamp, kbsec_chart_params, kbsec_us_candle_timestamp,
)
from kr_broker.kbsec_envelope import is_kbsec_business_error, is_kbsec_token_failure, kbsec_host_addr
from kr_broker.kbsec_error_codes import KBSEC_ERROR_DETAIL, KBSEC_PERMANENT_FAILURE_CODES, kbsec_error_detail, kbsec_exact_exceptions
from kr_broker.kbsec_fee import kbsec_estimated_fee_rate
from kr_broker.kbsec_fill_row import kbsec_resolve_fills, parse_kbsec_domestic_fill_row, parse_kbsec_overseas_fill_row
from kr_broker.kbsec_fill_warnings import warn_fill_without_price, warn_if_fill_side_unreadable, warn_if_fill_totals_inconsistent
from kr_broker.kbsec_number import kbsec_number_of
from kr_broker.kbsec_order_body import build_kr_order_body
from kr_broker.kbsec_overseas_settlement_row import (
    KBSEC_OVERSEAS_SETTLE_DL_CLSF, KBSEC_OVERSEAS_SETTLE_FX_AXIS, KBSEC_OVERSEAS_SETTLE_TRD_CLSF, kbsec_attach_overseas_applied_fx,
    kbsec_resolve_overseas_settlement_rows, parse_kbsec_overseas_settlement_row,
)
from kr_broker.kbsec_pick import (
    OVERSEAS_QTY_CANDIDATES, drop_blank_rows, is_empty_cash_row, is_usd_cash_row, kbsec_holding_quantity, kbsec_raw_fields, kbsec_raw_response, kbsec_sector_index,
    pick_array, pick_cash_grid, pick_grid, pick_holding_grid, pick_num, pick_optional_num, pick_overseas_settlement_grid, pick_positive_num,
    pick_settlement_grid, pick_str, unknown_grids,
)
from kr_broker.kbsec_settlement_row import KBSEC_SETTLE_CLSF, KBSEC_SETTLE_TRD_CLSF, kbsec_resolve_settlement_rows, parse_kbsec_domestic_settlement_row
from kr_broker.kbsec_time import kbsec_strict_kst_timestamp
from kr_broker.kbsec_token_breaker import record_kbsec_call_ok, record_token_failure, throw_if_token_breaker_open
from kr_broker.kbsec_tr_inputs import KBSEC_TR_INPUTS, fill_tr_inputs
from kr_broker.kbsec_types import (
    KBSEC_API_BASE, KBSEC_CCLS_ALL, KBSEC_CCLS_FILLED, KBSEC_CCLS_PENDING, KBSEC_CHART_KIND, KBSEC_CONT_FIRST, KBSEC_CONT_NEXT, KBSEC_CREDIT_CASH,
    KBSEC_CURRENCY_BASIS_CODE, KBSEC_EXCH_RATE_MARKET, KBSEC_EXCHANGE_RATE_BASIS_CODE, KBSEC_EXECUTION_FILTER_CODE, KBSEC_EXECUTION_SCOPE_CODE,
    KBSEC_FEE_EXCLUDED, KBSEC_FRACTIONAL_STD, KBSEC_HIGH_LOW_TYPE_CODE, KBSEC_INQ_ALL, KBSEC_INQ_STOCK, KBSEC_INQUIRY_BY_CODE, KBSEC_INVESTOR_CODE,
    KBSEC_INVESTOR_RANKING_TYPE_CODE, KBSEC_MARGIN_TYPE_CODE, KBSEC_MEDIA_CLASS_CODE, KBSEC_ORDER_SIDE_KR, KBSEC_ORDER_SIDE_US, KBSEC_ORDER_TYPE_KR, KBSEC_ORDER_TYPE_US,
    KBSEC_PNL_TRADE_TYPE_CODE, KBSEC_REALTIME_FILTER_CODE, KBSEC_REALTIME_SIDE_CODE, KBSEC_REALTIME_SORT_CODE, KBSEC_REVOKE_PATH, KBSEC_SECTOR_MARKET_CODE, KBSEC_SESSION_REGULAR, KBSEC_SOR, KBSEC_STD_CURRENCY_FOREIGN, KBSEC_TOKEN_DEFAULT_TTL_MS, KBSEC_TOKEN_PATH,
    KBSEC_TOKEN_SAFETY_MARGIN_MS, KBSEC_TR, KBSEC_TR_PATH_PREFIX, KBSEC_US_EXCHANGES, KBSEC_VALUATION_BASIS_CODE, KBSEC_VALUATION_SECURITIES_CODE,
    KBSEC_WORLD_INDEX_SCOPE_CODE, kbsec_base_symbol,
    kbsec_business_date_kst, kbsec_business_date_us_eastern, kbsec_market_of, kbsec_normalize_code, kbsec_num,
)
from kr_broker.kis_master_data import master_data_of
from kr_broker.kis_stock_master import get_krx_stock_by_code
from kr_broker.krx_tick_size import KRX_TICK_INVALID_DETAIL, get_krx_tick_size, krx_tick_violation
from kr_broker.market_calendar import expand_business_days
from kr_broker.trading_hours import market_session_block_reason
from kr_broker.us_market_hours import et_ymd

logger = logging.getLogger('kr_broker')

# 조회 요청 상한. KB 는 토큰 발급이 분당 1회로 제한되고 과도한 반복 조회를 계정 제한 사유로 들므로, 정상 응답을 자르지 않게 넉넉히 둔다.
READ_TIMEOUT_MS = 20_000
# 주문 요청 상한. 호출하는 쪽이 주문에 두는 바깥 상한(보통 30초)보다 짧아야 요청을 끊고 `OrderOutcomeUnknown` 으로 다룬다.
ORDER_TIMEOUT_MS = 25_000
# 요청 사이 간격(ms). API 카탈로그는 TR 마다 `rateLimitRule`(200, 5, 3)을 적지만 단위와 뜻이 설명되지 않아 초당 2~3회로 낮게 잡았다.
RATE_LIMIT_MS = 400
# 토큰 발급·폐기 요청 상한. 토큰 요청이 멈추면 그 뒤의 TR 이 모두 멈추므로 조회 상한보다 짧다.
AUTH_TIMEOUT_MS = 10_000
# 토큰 발급 락 TTL(한국투자증권과 같은 값).
TOKEN_FETCH_LOCK_TTL_MS = 90 * 1000
# 토큰 폐기 쿨다운. 토큰 장애 중에는 모든 TR 이 I445 로 실패하므로 실패마다 폐기를 부르지 않는다.
REVOKE_COOLDOWN_MS = 5 * 60 * 1000
# 휴장일 캘린더를 다시 받기까지의 시간. 장운영상태 TR 은 전·기준·익영업일만 줘서 자주 받아야 한다.
CALENDAR_TTL_MS = 6 * 60 * 60 * 1000
# 토큰 저장소 키 앞부분. 뒤에 앱키의 해시가 붙는다.
KBSEC_TOKEN_KEY_PREFIX = 'kbsec:token:'
# 발급·폐기 요청의 `dataHeader`. TR 과 달리 빈 주소를 받는다.
_EMPTY_HOST = {'ipAddr': '', 'macAddr': ''}
# 국내 통합차트(`IVS11560`)의 차트구분 가운데 기간 봉의 타임프레임. 분봉은 없다. `'1mo'` 로 불러도 월봉(M)을 보내므로 `'1M'` 의 규칙을 쓴다.
KBSEC_CHART_PERIOD = {KBSEC_CHART_KIND['DAY']: '1d', KBSEC_CHART_KIND['WEEK']: '1w', KBSEC_CHART_KIND['MONTH']: '1M'}
# 해외 체결현황(`SPQM2204`) 기타매매구분코드(`etc_trd_ccd`)의 방향. 명세에 값 설명이 없다.
# 실계좌(2026-09-28)에서 입력 매매구분(`trd_clsf`)을 `01` 로 거르면 `01` 행만, `02` 로 거르면 `02` 행만 왔다.
KBSEC_OVERSEAS_ORDER_SIDE = {'01': 'sell', '02': 'buy'}
# 소수점·예약주문 조회의 매매거래구분코드(`trd_dl_ccd`)·매매구분(`trd_clsf`) 방향. 명세에 설명된 코드다.
KBSEC_TWO_DIGIT_SIDE = {'01': 'sell', '02': 'buy'}
# 접수 응답에 주문번호가 없을 때의 값(`pick_str` 가 빈 문자열을 돌려준다). 이때 주문의 `id` 를 비우고 체결 확정을 하지 않는다.
NO_ORDER_ID = ''
# 종목 순위(`fetch_rankings`)의 종류별 TR, 기본 입력, 거래량 필드, 순위를 배열 순서로 매기는지(응답에 순위 필드가 없는 TR).
KBSEC_RANKINGS: Dict[str, Tuple[str, Dict[str, str], str, bool]] = {
    'FLUCTUATION': ('RANK_FLUCTUATION', {'excg_clsf': '0', 'mkt_clsf': '1', 'inq_cnt': '', 'srt_clsf': '1'}, 'vlm', False),
    'VOLUME': ('RANK_VOLUME', {'excg_clsf': '0', 'mkt_clsf': '1'}, 'acml_vlm', False),
    'PROGRAM_TRADING': ('RANK_PROGRAM_TRADING', {'inq_cnt': ''}, 'vlm', False),
    'TRADING_VALUE': ('RANK_TRADING_VALUE', {'excg_clsf': '1', 'mkt_clsf': '1', 'thdy_bdy_clsf': '1', 'inq_cnt': '10', 'srt_clsf': '1'}, 'vlm', False),
    'OPEN_CHANGE_RATE': ('RANK_OPEN_CHANGE_RATE', {'mkt_clsf': '1', 'inq_cnt': '10', 'srt_clsf': '1'}, 'vlm', False),
    'EXTENDED_HOURS_CHANGE_RATE': ('RANK_EXTENDED_HOURS_CHANGE_RATE', {'mkt_clsf': '1', 'srt_clsf': '1', 'thdy_bdy_clsf': '1', 'inq_cnt': '10'}, 'vlm',
                                   True),
    'SURGE_PLUNGE': ('RANK_SURGE_PLUNGE', {'excg_clsf': '1', 'mkt_clsf': '1', 'inq_cnt': '10', 'up_dwn_ccd': '1', 'minute_dy_ccd': '1',
                                           'minute_dy_unt': ''}, 'vlm', True),
}
# `create_order` 가 받지 않는 ccxt 조건 주문 인자. 버리고 일반 주문으로 내면 조건 주문을 의도한 호출이 곧바로 체결된다.
UNSUPPORTED_CONDITIONAL_PARAMS = ('triggerPrice', 'stopPrice', 'stopLossPrice', 'takeProfitPrice', 'stopLoss', 'takeProfit')


def _now_ms() -> int:
    return fn.milliseconds()


def _js_truthy(value: Any) -> bool:
    """JavaScript 의 참 거짓 판정. `None`, 0, NaN, 빈 문자열이 거짓이다."""
    if value is None or value == 0 or value == '':
        return False
    return not (isinstance(value, float) and math.isnan(value))


def _kbsec_two_digit_side(code: str) -> str:
    """소수점·예약주문 조회의 매매 방향. 명세에 설명된 코드(`01` 매도, `02` 매수) 밖의 값은 `unknown` 이다."""
    return KBSEC_TWO_DIGIT_SIDE.get(code, 'unknown')


# 미국 거래소 이름 → 해외 순위 TR 의 거래소코드(`krx_cd`).
_KBSEC_US_EXCHANGE_CODE: Dict[str, str] = {'NASDAQ': 'NAS', 'NYSE': 'NYS', 'AMEX': 'AMX'}
# 해외시세분석(`GSA10600`)의 해외거래소구분(`frex_clsf`). `ALL` 은 미국 전체(`AA`)다.
_KBSEC_US_ANALYSIS_EXCHANGE_CODE: Dict[str, str] = {'ALL': 'AA', 'NASDAQ': 'AB', 'NYSE': 'AC', 'AMEX': 'AD'}
# 해외시세분석(`GSA10600`)으로 받는 순위의 구분(`clsf`).
_KBSEC_US_ANALYSIS_CLSF: Dict[str, str] = {
    'CHANGE_RATE': '1', 'WEEK52_HIGH': '4', 'WEEK52_LOW': '5', 'PER': '6', 'EPS': '7', 'DIVIDEND_YIELD': '8', 'TRADING_VALUE': 'a',
}


def _code_of(table: Dict[str, str], key: Any) -> Str:
    """코드 표에서 이름의 코드. 표에 없는 이름이면 `None` 이다(TypeScript 판에서 표를 읽은 값이 `undefined` 인 것과 같다)."""
    return table.get(key) if isinstance(key, str) else None


def _get(value: Any, key: str) -> Any:
    """JavaScript `value?.[key]` 처럼 읽는다. 사전이 아니면 `None` 이다."""
    return value.get(key) if isinstance(value, dict) else None


def _process_code_of(text: str) -> Str:
    """KB 봉투(`dataHeader.processCode`)의 업무 코드. JSON 이 아니거나 코드가 비었으면 `None` 이다."""
    try:
        code = _get(_get(json.loads(text), 'dataHeader'), 'processCode')
    except ValueError:
        return None
    return code if isinstance(code, str) and code.strip() != '' else None


def token_jti(token: str) -> Str:
    """JWT 의 `jti`. 토큰 동일성 판정의 정본이다.

    앞부분 비교로 판정하지 않는다. 헤더와 payload 앞부분(`sub`·`aud`)이 모든 토큰에서 같아 서로 다른 토큰도 접두가 같다.
    JWT 가 아니거나 `jti` 가 없으면 `None` 이고, 그때는 동일성을 모르는 것으로 다룬다. payload 는 패딩 없는 base64url 이다.
    """
    parts = token.split('.')
    payload = parts[1] if len(parts) > 1 else ''
    if not payload:
        return None
    try:
        claims = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)).decode('utf-8', errors='replace'))
    except ValueError:
        return None
    jti = _get(claims, 'jti')
    return jti if isinstance(jti, str) and jti != '' else None


class KbsecAuth:
    """KB증권 OAuth2 토큰의 캐시와 발급, 토큰 장애 뒤의 회전. TypeScript 판 `ts/src/kbsec/kbsec-auth.ts` 와 같다.

    토큰은 프로세스 메모리 → 토큰 저장소 → 새 발급 순으로 찾는다. 발급은 저장소의 락으로 한 곳에서만 한다(KB 는 발급 빈도를 제한한다).
    발급 본문은 공식 예제 저장소의 봉투 형태(`grantType`)를 먼저 보내고, 거절되면 포털 가이드의 평면 형태(`grant_type`)로 한 번 더 보낸다.
    통한 형태는 기억한다. 연결 실패, 시간 초과, 업무 코드 없는 5xx, 429 는 본문 형태와 관계없으므로 다른 형태로 다시 보내지 않는다.

    요청은 `post_json(url, body)` 로 보낸다. 증권사 인스턴스의 `http_request` 를 직접 쓰므로 `handle_errors` 와 verbose 로그를 거치지 않는다.
    """

    def __init__(self, app_key: str, app_secret: str, base_url: str, post_json: Callable[[str, Any], Awaitable[Tuple[int, str]]],
                 store_of: Callable[[], Optional[BrokerTokenStore]] = lambda: None) -> None:
        self.app_key = app_key
        self.app_secret = app_secret
        self.base_url = base_url
        self.post_json = post_json
        self.raw_store_of = store_of
        self.cached_token: Optional[Dict[str, Any]] = None
        # 통한 발급 본문 형태. 두 번째 발급부터는 그 형태만 보낸다.
        self.working_shape: Str = None
        # 마지막 폐기 시도 시각(ms). 인스턴스 단위로만 제한한다.
        self.last_revoke_attempt_at = 0
        self._lock = new_lock()

    @property
    def store_key(self) -> str:
        return token_store_key(KBSEC_TOKEN_KEY_PREFIX, self.app_key)

    def store_of(self) -> Any:
        """토큰 저장소. 인스턴스 옵션 `tokenStore` 를 그대로 쓴다."""
        return self.raw_store_of()

    async def get_access_token(self) -> str:
        """유효한 접근 토큰. 같은 프로세스 안의 동시 갱신은 락으로 하나로 합친다."""
        cached = self.cached_token
        if cached is not None and cached['expiresAt'] > _now_ms():
            return cached['accessToken']
        async with self._lock:
            cached = self.cached_token
            if cached is not None and cached['expiresAt'] > _now_ms():
                return cached['accessToken']
            stored = await self._read_cached_token()
            if stored is not None:
                return stored
            return await refresh_token_with_lock('[KBSecAuth]', self.store_of(), self.store_key, TOKEN_FETCH_LOCK_TTL_MS,
                                           self._read_cached_token, self._issue_token)

    async def invalidate(self, failed_token: Str = None) -> None:
        """토큰 캐시를 프로세스 메모리와 토큰 저장소에서 지운다. 토큰 실패 뒤 다시 보내기 전에 부르고 끝날 때까지 기다린다.

        `failed_token` 을 주면 그 토큰이 캐시에 그대로 있을 때만 메모리 캐시를 비우고, 저장소도 같은 토큰일 때만 지운다.
        동시 요청 가운데 먼저 끝난 쪽이 받아 둔 새 토큰을 지우지 않기 위해서다.
        """
        cached = self.cached_token
        if failed_token is None or (cached is not None and cached['accessToken'] == failed_token):
            self.cached_token = None
        store = self.store_of()
        if store is not None:
            try:
                if failed_token:
                    if not await maybe_await(store.delete_if_access_token_equals(self.store_key, failed_token)):
                        logger.info('[KBSecAuth] 메모리 캐시만 무효화 — 토큰 저장소에는 이미 다른(더 새) 토큰이 있다')
                        return
                else:
                    await maybe_await(store.delete(self.store_key))
            except Exception:
                logger.debug('[KBSecAuth] 토큰 저장소 삭제 실패 (메모리 캐시 무효화는 완료)', exc_info=True)
        logger.info('[KBSecAuth] 토큰 캐시 초기화')

    async def rotate_after_token_failure(self, failed_token: str) -> None:
        """토큰 실패(I445) 뒤 토큰을 회전한다.

        KB 는 쓸 수 없게 된 토큰을 재발급 요청에도 같은 `jti` 로 돌려줄 수 있어 무효화만으로는 회복되지 않는다. 재발급 결과가 실패한 토큰과
        같은 `jti` 일 때만 `/oauth2/revoke` 로 폐기하고 한 번 더 발급한다. 새 토큰이 오면 폐기하지 않으므로 다른 프로세스가 쓰는 토큰을 없애지 않는다.
        폐기가 실패하면 재발급한 토큰을 그대로 둔다. 폐기는 `REVOKE_COOLDOWN_MS` 에 한 번만 시도한다.
        """
        await self.invalidate(failed_token)
        reissued = await self.get_access_token()
        if token_jti(reissued) is None or token_jti(reissued) != token_jti(failed_token):
            return
        now = _now_ms()
        if now - self.last_revoke_attempt_at < REVOKE_COOLDOWN_MS:
            logger.debug('[KBSecAuth] 폐기 쿨다운 중 — 이번 실패는 종전 동작으로: sinceMs=%s', now - self.last_revoke_attempt_at)
            return
        self.last_revoke_attempt_at = now
        logger.warning('[KBSecAuth] 재발급이 같은 토큰을 돌려줬다 — 명시 폐기 후 재발급: jti=%s', token_jti(failed_token))
        if not await self._revoke_token(failed_token):
            return
        # 폐기된 토큰은 누가 갖고 있든 쓸 수 없으므로 무조건 지운다.
        await self.invalidate()
        fresh = await self.get_access_token()
        logger.info('[KBSecAuth] 폐기 후 재발급 완료: rotated=%s jti=%s', token_jti(fresh) != token_jti(failed_token), token_jti(fresh))

    async def _revoke_token(self, token: str) -> bool:
        """`/oauth2/revoke` 호출. `processFlag` 가 `A` 면 성공이다. 본문 필드 이름이 공식 문서에 없어 후보를 순서대로 시도한다."""
        credentials = {'appKey': self.app_key, 'appSecret': self.app_secret}
        candidates = [
            ('token', fn.extend(credentials, {'token': token})),
            ('accessToken', fn.extend(credentials, {'accessToken': token})),
            ('access_token', fn.extend(credentials, {'access_token': token})),
        ]
        for label, data_body in candidates:
            try:
                status, text = await self.post_json(f'{self.base_url}{KBSEC_REVOKE_PATH}', {'dataHeader': _EMPTY_HOST, 'dataBody': data_body})
                if _get(_get(json.loads(text), 'dataHeader'), 'processFlag') == 'A':
                    logger.info('[KBSecAuth] 토큰 폐기 성공: shape=%s', label)
                    return True
                logger.debug('[KBSecAuth] 토큰 폐기 실패 — 다음 형태 시도: shape=%s status=%s body=%s', label, status, body_for_error(text))
            except Exception:
                logger.debug('[KBSecAuth] 토큰 폐기 요청 오류 — 다음 형태 시도: shape=%s', label, exc_info=True)
        logger.warning('[KBSecAuth] 토큰 폐기 — 시도한 본문 형태 전부 실패: shapes=%s', [label for label, _ in candidates])
        return False

    async def _read_cached_token(self) -> Optional[str]:
        """토큰 저장소의 유효한 토큰. 없거나 만료됐으면 `None`."""
        store = self.store_of()
        if store is None:
            return None
        try:
            raw = await maybe_await(store.get(self.store_key))
            if not raw:
                return None
            parsed = json.loads(raw)
            if parsed['expiresAt'] <= _now_ms():
                return None
            self.cached_token = parsed
            return parsed['accessToken']
        except Exception:
            logger.debug('[KBSecAuth] 토큰 저장소 조회 실패 — 신규 발급', exc_info=True)
            return None

    async def _issue_token(self) -> str:
        """본문 형태를 차례로 보내 발급한다. 모두 거절되면 형태별 오류를 모아 `AuthenticationError` 로 던진다.
        `broker_code` 는 첫 형태의 업무 코드만 싣는다. 나중에 보내는 평면 형태는 원인과 관계없이 `E021` 을 받기 때문이다."""
        shapes = [self.working_shape] if self.working_shape else ['envelope', 'flat']
        failures: List[str] = []
        broker_code: Str = None
        for shape in shapes:
            try:
                token = await self._request_token(shape)
                self.working_shape = shape
                return token
            except NetworkError:
                raise
            except Exception as err:
                if not failures and isinstance(err, BaseError):
                    broker_code = err.broker_code
                failures.append(f'{shape}: {type(err).__name__}: {err}')
                logger.warning('[KBSecAuth] 토큰 발급 실패 — 다른 본문 형태로 재시도: shape=%s err=%s', shape, err)
        raise AuthenticationError('[KBSecAuth] 토큰 발급 실패 — 시도한 본문 형태 전부 실패\n  ' + '\n  '.join(failures), broker_code=broker_code)

    async def _request_token(self, shape: str) -> str:
        if shape == 'envelope':
            body: Dict[str, Any] = {'dataHeader': _EMPTY_HOST,
                                    'dataBody': {'appKey': self.app_key, 'appSecret': self.app_secret, 'grantType': 'client_credentials'}}
        else:
            body = {'grant_type': 'client_credentials', 'appKey': self.app_key, 'appSecret': self.app_secret}
        status, text = await self.post_json(f'{self.base_url}{KBSEC_TOKEN_PATH}', body)
        if not 200 <= status < 300:
            message = f'KB증권 토큰 발급 오류: {status} {text[:300]}'
            if status == 429:
                raise RateLimitExceeded(message)
            # KB 는 자격증명 오류(E021 등)도 HTTP 500 과 봉투의 processCode 로 준다. 업무 코드가 없는 5xx 만 일시 장애다.
            broker_code = _process_code_of(text)
            if status >= 500 and broker_code is None:
                raise ExchangeNotAvailable(message)
            raise AuthenticationError(message, broker_code=broker_code)
        try:
            parsed = json.loads(text)
        except ValueError:
            raise ValueError(f'KB증권 토큰 응답이 JSON 이 아님: {body_for_error(text)}') from None
        # 봉투 응답(dataBody.access_token)과 평면 응답(access_token)을 모두 받는다.
        data_body = _get(parsed, 'dataBody')
        payload = parsed if data_body is None else data_body
        access_token = _get(payload, 'access_token')
        if access_token is None:
            access_token = _get(payload, 'accessToken')
        if not access_token:
            # KB 는 발급 거절을 HTTP 200 과 빈 토큰, 실패 봉투(`processFlag B`)로도 준다.
            header = _get(parsed, 'dataHeader')
            broker_code = _process_code_of(text) if is_kbsec_business_error(header if isinstance(header, dict) else None) else None
            raise AuthenticationError(f'KB증권 토큰 응답에 access_token 없음: {body_for_error(text)}', broker_code=broker_code)
        expires_in = _get(payload, 'expires_in')
        valid_expiry = isinstance(expires_in, (int, float)) and not isinstance(expires_in, bool) and expires_in > 0
        ttl_ms = expires_in * 1000 if valid_expiry else KBSEC_TOKEN_DEFAULT_TTL_MS
        # 수명이 안전 여유의 두 배보다 짧으면(KB 는 만료 직전에 3초, 1초를 준다) 여유를 수명의 절반으로 줄인다.
        short_lived = ttl_ms <= KBSEC_TOKEN_SAFETY_MARGIN_MS * 2
        expires_at = _now_ms() + (math.floor(ttl_ms / 2) if short_lived else ttl_ms - KBSEC_TOKEN_SAFETY_MARGIN_MS)
        self.cached_token = {'accessToken': access_token, 'expiresAt': expires_at}
        # 저장소 쓰기도 기다린다. 수명이 짧거나 남은 수명이 없는 토큰은 저장하지 않는다(다른 프로세스가 곧 만료될 토큰을 가져다 쓴다).
        store = self.store_of()
        ttl_sec = math.floor((expires_at - _now_ms()) / 1000)
        if store is not None and ttl_sec > 0 and not short_lived:
            try:
                await maybe_await(store.set(self.store_key, fn.json_stringify(self.cached_token), ttl_sec * 1000))
            except Exception:
                logger.warning('[KBSecAuth] 토큰 저장소 쓰기 실패 (메모리 캐시는 유효)', exc_info=True)
        logger.info('[KBSecAuth] 접근 토큰 발급 완료: shape=%s expiresInSec=%s', shape, math.floor(ttl_ms / 1000))
        return access_token


# 통합 인자로 고를 수 없어 주문 `params` 로 바꾸게 열어 둔 필드. 주문 유형, 시장시간 구분, 거래소 라우팅이다. TS 판 `KBSEC_ORDER_OVERRIDABLE` 와 같다.
KBSEC_ORDER_OVERRIDABLE = ('ordr_ccd', 'mkt_tm_clsf', 'sor_ordr_ccd', 'frgn_ordr_typ_cd')


class kbsec(Exchange, ImplicitAPI):

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        # 발급한 토큰을 들고 있는 인증 객체. 앱키나 시크릿이 바뀌면 다시 만든다.
        self._auth: Optional[KbsecAuth] = None
        self._auth_identity = ''
        # 해외 종목의 KB 거래소코드(`krx_cd`). 심볼마다 한 번 찾아 둔다. NYSE 종목이 섞여 있어 `NAS` 로 고정하면 안 된다.
        self._us_exchange_cache: Dict[str, str] = {}
        # NXT 에 상장돼 있지 않다고 확인한 국내 종목. SOR 주문이 L545 로 거부되면 넣고, 다음 주문부터 KRX 로 바로 보낸다.
        self._nxt_ineligible: Set[str] = set()
        # 조회일자 되감기 캐시(시장별, 그 시장 날짜별). 연휴에 호출마다 같은 실패를 되풀이하지 않게 한다. 국내와 해외는 날짜 축이 달라 따로 둔다.
        self._business_date_backoff: Dict[str, Dict[str, Any]] = {'KR': {'day': '', 'steps': 0}, 'US': {'day': '', 'steps': 0}}
        # 해외 체결조회(SPQM2103) 영구 실패.
        self._overseas_fills_unavailable = False
        # 평가금액 산출용 현재가 캐시(종목코드 → 가격·조회 시각).
        self._holding_price_cache: Dict[str, Dict[str, Any]] = {}
        self._holding_fields_logged = False
        # 해외 잔고 TR 이 영구 실패했는가(권한 없음 등 업무 오류). 반복 호출은 계정 제한 사유라 다시 부르지 않는다.
        self._overseas_holdings_unavailable = False
        # 일시 오류 뒤 해외 잔고를 다시 부르기 전까지 기다리는 시각(epoch ms). 0 이면 대기 없음.
        self._overseas_holdings_retry_at = 0
        # 해외 보유 행을 실제로 읽은 적이 있는가. 한 번 참이 되면 내려가지 않는 이력이다. 이 값이 참이면 뒤의 응답이 종목 그리드 없이 와도
        # 미보유로 읽는다. 빈 행이나 예수금 그리드만 온 응답으로는 켜지 않는다. 이력이 넓으면 뒤 응답의 필드 이름 불일치를 덮는다.
        self._overseas_grid_seen = False
        # 원마켓 증거금(SPQM3390) 영구 실패. 미신청 계좌는 다시 물어도 답이 같다.
        self._one_market_unavailable = False
        # 일시 오류 뒤 원마켓 증거금을 다시 부르기 전까지 기다리는 시각(epoch ms). 0 이면 대기 없음.
        self._one_market_retry_at = 0
        self._one_market_notice_logged = False
        # 심볼 없는 `fetch_open_orders` 가 미국 조회의 영구 실패를 건너뛰었다고 이미 알렸는지. 인스턴스당 한 번만 알린다.
        self._us_open_orders_skip_logged = False
        # 확장 조회 TR 의 영구 실패 래치. 키는 대문자 TR 코드, 값은 그 TR 이 처음 받은 오류다. 계정 상태를 뜻하는 코드(`KBSEC_PERMANENT_FAILURE_CODES`:
        # I446, H049)로 거절당하면 같은 인스턴스는 그 TR 을 요청 없이 같은 오류로 거절한다. 다시 물어도 답이 같고, KB 는 잘못된 조회의 과도한 반복을
        # 계정 제한 사유로 든다. 영구 실패가 아닌 오류(연결 끊김, 시간 초과, 5xx, 토큰 무효, 요청 값 오류)는 걸지 않는다. 기존 메서드와 주문 TR 에는
        # 걸지 않고, 확장 조회가 `_call_tr(..., True)` 로 부를 때만 쓴다. 기존 TR 별 래치(`_overseas_holdings_unavailable` 등)는 실패를 삼키는 보조 조회용이라 따로 있다.
        #
        # 키는 TR 단위다. 한 입력 조합으로 영구 실패하면 같은 TR 의 다른 입력도 막힌다. 새 인스턴스를 만들면 풀린다.
        self._tr_latch: Dict[str, ExchangeError] = {}
        super().__init__(config)

    def describe(self) -> Dict[str, Any]:
        return self.deep_extend(super().describe(), {
            'id': 'kbsec',
            'name': 'KB증권',
            'countries': ['KR'],
            'version': 'v1',
            'rateLimit': RATE_LIMIT_MS,
            'timeout': READ_TIMEOUT_MS,
            'orderTimeout': ORDER_TIMEOUT_MS,
            # 옮긴 통합 메서드만 True 다. 키는 TypeScript 판과 같다.
            'has': {
                'ws': False,
                'watchTicker': False,
                'watchTrades': False,
                'watchOrderBook': False,
                'watchOrders': False,
                'spot': True,
                'margin': False,
                'swap': False,
                'future': False,
                'option': False,
                'sandbox': False,
                'fetchMarkets': False,
                'fetchCurrencies': 'emulated',
                'fetchTicker': True,
                'fetchTickers': False,
                'fetchOrderBook': True,
                # 국내만 지원한다. 해외 차트는 15분 지연 시세라 `NotSupported` 다.
                'fetchOHLCV': True,
                'fetchBalance': True,
                'createOrder': True,
                'createLimitOrder': True,
                'createMarketOrder': True,
                'createTriggerOrder': True,
                'editOrder': True,
                'cancelOrder': True,
                # 미체결 조회로 받은 주문을 하나씩 취소한다. 국내만 지원한다.
                'cancelAllOrders': 'emulated',
                'fetchOrder': True,
                'fetchOrders': True,
                'fetchOpenOrders': True,
                'fetchClosedOrders': True,
                'fetchCanceledOrders': True,
                'fetchMyTrades': True,
                'fetchTrades': True,
                # KB 에 수수료 조회 TR 이 없어 공시 요율로 추정한다.
                'fetchTradingFee': 'emulated',
                'fetchStatus': False,
                'fetchTime': False,
                # 주식 고유. 장운영상태 TR 로 전·기준·익영업일을 받아 휴장일 캘린더를 채운다.
                'fetchMarketCalendar': True,
                'fetchInvestorTrading': True,
                'createMarketBuyOrderWithCost': True,
                'createConditionalOrder': False,
            },
            'urls': {
                'api': {'private': KBSEC_API_BASE},
                'www': 'https://openapi.kbsec.com',
                'doc': ['https://openapi.kbsec.com', 'https://github.com/kbsecurities/kb-openapi'],
            },
            'requiredCredentials': {'apiKey': True, 'secret': True, 'uid': False},
            'timeframes': dict(KBSEC_TIMEFRAMES),
            'fees': {
                'trading': {'tierBased': False, 'percentage': True},
            },
            # 국내 호가단위는 가격대별이라 종목 정밀도로 적지 않는다.
            'precisionMode': TICK_SIZE,
            'exceptions': {'exact': kbsec_exact_exceptions()},
            'options': {
                # 해외 시장가 매수를 대체하는 지정가에 더하는 버퍼. 상한일 뿐 비용이 아니다(체결은 호가에서 일어난다).
                'marketableLimitBuffer': 0.005,
                # 국내 체결 확정 조회 예산. 5회 × 1초다. KRX 는 현재가 지정가라도 체결이 몇 초 뒤에 잡히는 일이 흔하고, KB 는 반복 조회를 계정
                # 제한 사유로 들므로 짧은 간격으로 자주 부르는 것보다 1초 간격이 안전하다. 해외는 공용 기본값을 쓴다.
                'domesticConfirmBudget': {'attempts': 5, 'intervalMs': 1000},
                # 접수 뒤 체결 확정 조회의 예산 `{'attempts', 'intervalMs'}`. 사전이거나 사전을 돌려주는 함수다. 국내와 해외 기본값을 모두 이긴다.
                'confirmBudget': None,
                # 켜고 끄는 옵션은 불리언이거나 불리언을 돌려주는 함수(코루틴 함수도 받는다)다. 기본은 꺼짐이다.
                # 정규장 안의 국내 주문을 SOR(KRX·NXT 가운데 유리한 쪽)로 보낸다. 정규장 밖 주문은 세션 게이트가 `MarketClosed` 로 막는다.
                'nxtRouting': None,
                # 종가 동시호가(국내 15:20~15:30, 미국 15:50~16:00 ET)의 신규 매수를 막는다. 시장이 받는 주문이라 기본은 꺼짐이다.
                'blockAuctionBuys': None,
                # 토큰을 여러 프로세스가 나눠 쓰는 저장소(BrokerTokenStore). 없으면 프로세스 메모리 캐시만 쓴다.
                'tokenStore': None,
                # 국내 종목 유형과 해외 종목의 상장 거래소를 알려 주는 KIS 마스터 데이터(`kis_master_data` 참고). 없으면 빈 데이터라
                # 해외 주문은 거래소 미상으로 막힌다.
                'masterData': None,
                # 연속조회 페이지 상한. 호출 급증을 막는 값이지 정상 한도가 아니다.
                'holdingsMaxPages': 20,
                # 정산 연속조회 페이지 상한.
                'settlementMaxPages': 20,
                # 계좌원장 연속조회 페이지 상한. 기간이 길면 걸릴 수 있고, 걸리면 `truncated` 로 알린다(기간을 좁혀 다시 부른다).
                'ledgerMaxPages': 20,
                # 조회일자 되감기 상한. 연휴를 덮되 날짜와 무관한 실패를 끝없이 다시 부르지 않는다.
                'businessDateMaxBackoff': 5,
                # 잔고 평가에 쓰는 현재가 캐시 시간(ms).
                'holdingPriceTtl': 60_000,
                # 결제대기 매도 보정용 체결내역 조회 창(영업일 수). KRX 는 T+2 결제라 T·T+1·T+2 세 영업일이다.
                'settlementLookbackDays': 3,
                # 일시 오류 뒤 같은 TR 을 다시 부르기까지의 대기(ms). 영구 오류는 래치라 이 값과 무관하다.
                'transientRetryCooldown': 5 * 60 * 1000,
                # 원마켓(통합증거금) 계좌의 미국 주식 매수여력을 원화 환산분으로 보강한다. 불리언이거나 불리언을 돌려주는 함수다. 기본은 꺼짐이다.
                # 켜면 `fetch_balance` 가 원화환산 외화예수금을 `usdKrwRate` 로 환산한 USD 를 싣는다.
                'krwIntegratedMargin': None,
                # 원마켓 환산에 쓰는 환율 조회 함수. 1달러당 원화를 돌려주는 함수(코루틴 함수도 받는다)다. 없으면 환산을 하지 못한다.
                'usdKrwRate': None,
            },
        })

    # ============ 요청 ============

    def _base_url(self) -> str:
        api = self.urls.get('api')
        if isinstance(api, str):
            return api
        private = _get(api, 'private')
        return KBSEC_API_BASE if private is None else private

    def _host_addr(self) -> Dict[str, str]:
        """TR 본문 `dataHeader` 에 싣는 호스트 주소. `options['hostAddr']` 로 준 값을 쓰고, 빠진 값만 이 호스트에서 모은다."""
        given = self.safe_dict(self.options, 'hostAddr', {})
        auto = kbsec_host_addr()
        return {'ipAddr': self.safe_string(given, 'ipAddr') or auto['ipAddr'], 'macAddr': self.safe_string(given, 'macAddr') or auto['macAddr']}

    def _get_auth(self) -> KbsecAuth:
        """앱키·시크릿에 묶인 인증 객체. 토큰 캐시와 발급 락이 여기 있다."""
        identity = f'{self.apiKey}\u0000{self.secret}'
        if self._auth is None or identity != self._auth_identity:
            base_url = self._base_url()
            # 발급 요청 안에서 주소가 막히면 그 `BadRequest` 가 다른 본문 형태로 넘어가는 실패가 되어 `AuthenticationError` 로 바뀐다. 먼저 확인한다.
            assert_secure_url(self.id, base_url, self.options.get('allowInsecureUrl') is True)
            self._auth = KbsecAuth(self.apiKey or '', self.secret or '', base_url, self._post_json, self.get_token_store)
            self._auth_identity = identity
        return self._auth

    async def _post_json(self, url: str, body: Any) -> Tuple[int, str]:
        """토큰 발급·폐기 요청. `fetch` 를 거치지 않아 `handle_errors` 가 끼지 않고, verbose 로그에 시크릿이 든 본문이 찍히지 않는다.
        리다이렉트를 따르지 않고, 연결 실패는 `NetworkError`, 시간 초과는 `RequestTimeout` 이다. 상태 코드와 본문을 그대로 돌려준다."""
        response = await self.http_request('POST', url, {'Content-Type': 'application/json'}, self.json(body), AUTH_TIMEOUT_MS)
        return response.status_code, response.content.decode('utf-8', errors='replace')

    async def authenticate(self, path: str, api: ApiName, method: str, params: Dict[str, Any], headers: Optional[Dict[str, str]],
                     body: Str) -> None:
        """비공개 호출 앞에서 토큰을 준비해 요청 헤더에 싣는다. 소문자 `bearer` 다(공식 예제 기준이며 대문자는 거부된 사례가 있다)."""
        try:
            token = await self._get_auth().get_access_token()
        except BaseError:
            raise
        except Exception as e:
            raise AuthenticationError(f'{self.id} 토큰을 받지 못했다: {e}') from e
        if headers is not None:
            headers['Authorization'] = f'bearer {token}'

    def sign(self, path: str, api: ApiName = 'private', method: str = 'POST', params: Optional[Dict[str, Any]] = None,
             headers: Optional[Dict[str, str]] = None, body: Str = None) -> Dict[str, Any]:
        """TR 요청을 만든다. 본문은 스펙의 입력 필드를 모두 채운 `{dataHeader, dataBody}` 봉투다(일부만 보내면 KB 가 거부한다)."""
        params = {} if params is None else params
        return {
            'url': f'{self._base_url()}{KBSEC_TR_PATH_PREFIX}{path.lower()}',
            'method': 'POST',
            'headers': self.extend({'Content-Type': 'application/json', 'appKey': self.apiKey or ''}, headers),
            # 빈 주소면 KB 가 TR 을 거부한다(`kbsec_host_addr` 참고).
            'body': self.json({'dataHeader': self._host_addr(), 'dataBody': fill_tr_inputs(path, params)}),
        }

    async def fetch2(self, path: str, api: ApiName = 'private', method: str = 'POST', params: Optional[Dict[str, Any]] = None,
               headers: Optional[Dict[str, str]] = None, body: Str = None, config: Optional[Dict[str, Any]] = None) -> Any:
        """토큰이 무효인 응답(401, `I445`)을 받으면 토큰을 회전하고 한 번만 다시 보낸다. 그 뒤에도 토큰 실패면 차단기에 센다.
        I445 는 증권사가 처리하기 전에 거절한 것이라 주문 TR 도 다시 보낸다."""
        # 주문이면 첫 시도와 재시도가 한 토큰 준비 마감을 나눠 쓴다. I445 뒤의 회전이 길어져 주문이 뒤늦게 나가지 않게 한다.
        return await self._fetch_with_token_recovery(path, api, method, params, headers, body, self._with_order_token_until(config), True)

    async def _fetch_with_token_recovery(self, path: str, api: ApiName, method: str, params: Optional[Dict[str, Any]],
                                   headers: Optional[Dict[str, str]], body: Str, config: Optional[Dict[str, Any]],
                                   allow_retry: bool) -> Any:
        tr_code = path.upper()
        # 차단기가 열려 있으면 KB 를 부르지 않는다. 근거는 `kbsec_token_breaker`.
        throw_if_token_breaker_open(self.apiKey, tr_code)
        # 요청마다 새 헤더 사전을 쓴다. `authenticate` 가 여기에 토큰을 싣고, 실패했을 때 어느 토큰이었는지 여기서 읽는다.
        request_headers: Dict[str, str] = dict(headers or {})
        try:
            response = await super().fetch2(path, api, method, params, request_headers, body, config)
        except Exception as error:
            token_failed = isinstance(error, AuthenticationError) and error.detail == KBSEC_ERROR_DETAIL['TOKEN_INVALID']
            if not token_failed:
                # 응답을 읽고 던진 오류(업무 거절)는 토큰이 통했다는 뜻이므로 차단기를 푼다. 전송 실패는 아무것도 알려 주지 않는다.
                # 토큰을 싣지 못한 요청(발급 거절)은 TR 을 보내지 않았으므로 풀지 않는다.
                if isinstance(error, ExchangeError) and 'Authorization' in request_headers:
                    record_kbsec_call_ok(self.apiKey)
                raise
            if not allow_retry:
                # 폐기와 회전까지 하고도 토큰 실패면 이쪽에서 쓸 수단이 다 떨어진 상태다.
                record_token_failure(self.apiKey, tr_code, KBSEC_ERROR_DETAIL['TOKEN_INVALID'])
                raise
            logger.warning('[kbsec] 토큰 실패 — 재발급 후 1회 재시도: trCode=%s', tr_code)
        else:
            record_kbsec_call_ok(self.apiKey)
            return response
        # 회전은 `except` 밖에서 한다. 안에서 하면 회전이나 재시도의 오류에 첫 토큰 실패가 원인 사슬로 붙는다.
        # 무효화가 끝나기 전에 다시 보내면 방금 무효로 판정한 토큰을 캐시에서 다시 읽으므로 회전을 끝까지 기다린다.
        failed_token = re.sub(r'^bearer ', '', request_headers.get('Authorization') or '', flags=re.IGNORECASE)
        if (config or {}).get('order') is True:
            await self._within_order_token_deadline(self._get_auth().rotate_after_token_failure(failed_token), f'{method} {path}',
                                                   (config or {}).get('orderTokenUntil'))
        else:
            await self._get_auth().rotate_after_token_failure(failed_token)
        return await self._fetch_with_token_recovery(path, api, method, params, headers, body, config, False)

    def handle_errors(self, code: int, reason: str, url: str, method: str, headers: Dict[str, str], body: str, response: Any,
                      request_headers: Optional[Dict[str, str]], request_body: Str) -> Optional[bool]:
        """응답 봉투를 오류로 옮긴다. 상태 코드와 무관하게 봉투가 정본이다. 봉투가 없는 비-2xx 는 `httpExceptions` 표가 받는다."""
        header = self.safe_dict(response, 'dataHeader')
        tr_code = url.split('/')[-1].upper()
        if is_kbsec_business_error(header):
            process_code = (self.safe_string(header, 'processCode') or '').strip()
            process_message = (self.safe_string(header, 'processMessage') or '').strip()
            feedback = f'KB증권 업무 오류 ({tr_code}): {process_message} [processCode={process_code}]'
            broker_code = process_code or None
            self.throw_exactly_matched_exception(self.exceptions.get('exact'), process_code, feedback, detail=kbsec_error_detail(process_code),
                                                 broker_code=broker_code)
            raise ExchangeError(feedback, broker_code=broker_code)
        if is_kbsec_token_failure(code, header):
            broker_code = (self.safe_string(header, 'processCode') or '').strip() or None
            raise AuthenticationError(f'{self.id} {method} {url_for_error(url)} {code} 토큰이 무효다', detail=KBSEC_ERROR_DETAIL['TOKEN_INVALID'],
                                      broker_code=broker_code)
        if 200 <= code < 300 and response is None:
            raise BadResponse(f'KB증권 응답이 JSON 이 아님 ({tr_code}): {body_for_error(body)}')
        return None

    async def _call_tr(self, tr_code: str, data_body: Optional[Dict[str, Any]] = None, latch: bool = False) -> Dict[str, Any]:
        """TR 을 부르고 봉투에서 `dataBody` 를 꺼낸다. 오류는 `handle_errors` 가 던진다.

        `latch` 가 참이면 영구 실패 래치(`_tr_latch`)를 쓴다. 이 TR 이 이미 영구 실패로 거절당했으면 요청 없이 그 오류를 다시 던지고, 이번에 영구 실패로
        거절당하면 그 오류를 기억한다. 확장 조회만 켠다.
        """
        key = tr_code.strip().upper()
        if latch:
            latched = self._tr_latch.get(key)
            if latched is not None:
                raise latched
        method = getattr(self, 'private_post_' + tr_code.lower(), None)
        if method is None:
            raise NotSupported(f'{self.id} 에 없는 TR 이다: {tr_code}')
        try:
            response = await method({} if data_body is None else data_body)
            return self.safe_dict(response, 'dataBody', {}) or {}
        except ExchangeError as err:
            if latch and self._is_permanent_fills_failure(err):
                self._tr_latch[key] = err
                logger.warning('[kbsec] 조회가 계정 상태로 거절됐다 — 이 인스턴스는 이 TR 을 요청 없이 같은 오류로 거절한다(반복 호출은 계정 제한 사유): trCode=%s err=%s', key, err)
            raise

    # ============ 종목 ============

    def market(self, symbol: Str) -> MarketInterface:
        """종목. 종목 목록 TR 을 쓰지 않고 심볼 모양으로 만든다. `005930/KRW`·`005930` 은 국내, 그 밖은 미국이다.
        `markets` 에 넣어 둔 종목이 있으면 그것을 먼저 찾는다."""
        if symbol is None:
            raise ArgumentsRequired(f'{self.id} market() requires a symbol argument')
        known = (self.markets or {}).get(symbol)
        if known is not None:
            return known
        id = self.stock_ticker(kbsec_base_symbol(symbol)).upper()
        if id == '':
            raise BadSymbol(f'{self.id} does not have market symbol {symbol}')
        country = kbsec_market_of(id)
        quote = 'KRW' if country == 'KR' else 'USD'
        base = self.common_stock_code(id)
        return self.safe_market_structure({
            'id': id,
            'symbol': f'{base}/{quote}',
            'base': base,
            'quote': quote,
            'baseId': id,
            'quoteId': quote,
            'type': 'spot',
            'spot': True,
            'margin': False,
            'swap': False,
            'future': False,
            'option': False,
            'active': True,
            'contract': False,
            # 주식은 주 단위다. 국내 호가단위는 가격대별이라 가격 정밀도는 적지 않는다.
            'precision': {'amount': 1, 'price': None},
            'info': {'country': country},
            'options': {'country': country},
        })

    def _is_us(self, market: MarketInterface) -> bool:
        return _get(market.get('options'), 'country') == 'US'

    def _domestic_security_type(self, market: MarketInterface) -> Str:
        """국내 종목의 증권 유형(`STOCK`, `ETF` 등). `options['masterData']` 에 없으면 `None` 이다."""
        stock = get_krx_stock_by_code(master_data_of(self.options), market['id'] or '')
        return None if stock is None else stock.get('securityType')

    def _is_kosdaq(self, market: MarketInterface) -> bool:
        """`options['masterData']` 가 코스닥 종목이라고 알려 주는가. 통합차트의 시장구분(`mkt_clsf`)을 고를 때 쓴다."""
        stock = get_krx_stock_by_code(master_data_of(self.options), market['id'] or '')
        return stock is not None and stock.get('market') == 'KOSDAQ'

    def price_to_precision(self, symbol: Str, price: Any) -> Str:
        """가격을 호가 단위에 맞춘 문자열. 국내는 가격대별 호가 단위 표(`krx_tick_size`)로 반올림하고, `options['masterData']` 가 주식이 아니라고
        알려 주면 표가 달라 그대로 돌려준다. 미국은 부모 클래스를 따른다. 주문 경로는 이 메서드로 가격을 바꾸지 않는다."""
        if price is None:
            return None
        market = self.market(symbol)
        if self._is_us(market):
            return super().price_to_precision(symbol, price)
        security_type = self._domestic_security_type(market)
        if security_type is not None and security_type != 'STOCK':
            return self.number_to_string(price)
        return decimal_to_precision(price, ROUND, get_krx_tick_size(fn.js_number(price)), TICK_SIZE, NO_PADDING)

    def _assert_krx_tick_aligned(self, market: MarketInterface, price: Num, method: str, label: str = 'price') -> None:
        """국내 지정가가 호가 단위 표에 맞지 않으면 요청 전에 `InvalidOrder` 다. KB 는 종목 유형을 알려 주는 경로가 없어 `options['masterData']` 가
        주식(`STOCK`)이라고 알려 줄 때만 호가 단위 표로 검사한다. 종목 유형을 모르거나 주식이 아니어도 국내 가격은 원 단위 정수라, 소수가 있으면
        `InvalidOrder` 다. 주문 본문은 정수로 반올림해 싣기 때문에, 이 검사가 없으면 70050.5 원이 70051 원으로 바뀌어 나간다."""
        if price is None or self._is_us(market):
            return
        what = '' if label == 'price' else f'{label} '
        if self._domestic_security_type(market) == 'STOCK':
            violation = krx_tick_violation(price)
            if violation is not None:
                raise InvalidOrder(f"{self.id} {method}() {what}{violation} ({market['symbol']})", detail=KRX_TICK_INVALID_DETAIL)
            return
        value = fn.js_number(price)
        if not (math.isfinite(value) and float(value).is_integer()):
            raise InvalidOrder(f"{self.id} {method}() {what}국내 가격은 원 단위 정수다: {fn.js_string(price)} ({market['symbol']})",
                               detail=KRX_TICK_INVALID_DETAIL)

    async def fetch_investor_trading(self, symbol: str, since: Int = None, limit: Int = None,
                               params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """종목별 투자자 매매동향(`IVU10430`)을 하루 단위로 준다. 세 증권사 공통 모양이다. 국내만 지원한다.
        개인, 외국인, 기관의 값을 싣고, 등락률과 거래량, 나머지 10개 투자자 유형은 `info` 의 원문에 있다.
        기본은 오늘(KST) 하루, 순매수(`trd_clsf='1'`), 금액 기준(`amt_q_clsf='1'`)이다. `since` 와 `params['until']` 로 기간을 넓힌다.
        `params` 로 `trd_clsf`(1 순매수, 2 매수, 3 매도)나 `amt_q_clsf`(1 금액, 2 수량)를 덮어쓰면 세 투자자 필드도 그 값이 된다.
        금액은 백만 원 단위이고 원으로 바꾸지 않는다. 실계좌(2026-09-28) 5영업일의 모든 투자자 유형에서 순매수 대금 ÷ (순매수 수량 × 종가)가 약 1e-6 이었다."""
        until, query = self.handle_until_param('fetchInvestorTrading', limit, {} if params is None else params)
        market = self.market(symbol)
        if self._is_us(market):
            raise NotSupported(f'{self.id} fetchInvestorTrading() 는 국내 종목만 지원한다: {symbol}')
        today = kst_ymd(self.milliseconds())
        body = await self._call_tr(KBSEC_TR['INVESTOR_TRADING'], self.extend({
            'excg_clsf': '1',
            'is_cd': market['id'],
            'strt_dt': today if since is None else kst_ymd(since),
            'end_dt': today if until is None else kst_ymd(until),
            'amt_q_clsf': '1',
            'trd_clsf': '1',
            'acml_clsf': '0',
        }, query))
        return self.limit_rows([self.extend(self.kst_stamp(pick_str(row, 'dt')), {
            'date': pick_str(row, 'dt'),
            'close': pick_num(row, 'cls_prc'),
            'change': pick_num(row, 'bdy_cmpr'),
            'individual': pick_num(row, 'indv'),
            'foreign': pick_num(row, 'fgnr'),
            'institution': pick_num(row, 'ogn'),
            'info': row,
        }) for row in pick_array(body)], since, limit)

    def _security_info_market(self, symbol: str) -> MarketInterface:
        """종목기본정보(`SIQM4900`)를 물을 국내 종목. 해외 종목은 요청 없이 `NotSupported` 다."""
        market = self.market(symbol)
        if self._is_us(market):
            raise NotSupported(f'{self.id} fetchStocks() 는 국내 종목만 지원한다: {symbol}')
        return market

    async def _fetch_security_info(self, symbol: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """종목기본정보(`SIQM4900`) 원문 한 행. `fetch_stocks`·`fetch_trading_restriction` 이 함께 쓴다. 국내만 지원한다."""
        market = self._security_info_market(symbol)
        return await self._call_tr(KBSEC_TR['SECURITY_INFO'], self.extend({'stnd_is_cd': market['id']}, params))

    async def fetch_stocks(self, symbols: List[str], params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """종목 상세(이름·유형). 종목마다 요청을 하나씩 보낸다(KB API 에 여러 종목을 한 번에 묻는 방법이 없다). 국내만 지원한다.

        TypeScript 판은 요청을 동시에 보내고(`Promise.all`) 이 판은 같은 순서로 차례로 보낸다. 실패의 모양은 TypeScript 판과 같다. 한 종목이
        실패해도 나머지 종목의 요청은 보내고, 그 뒤 오류를 던진다. 요청 전에 막힌 종목(해외 종목 등)의 오류가 응답 오류보다 먼저다."""
        params = {} if params is None else params
        markets: List[Tuple[str, MarketInterface]] = []
        rejected: Optional[Exception] = None
        for symbol in symbols:
            try:
                markets.append((symbol, self._security_info_market(symbol)))
            except Exception as err:
                rejected = rejected or err
        stocks: List[Dict[str, Any]] = []
        failed: Optional[Exception] = None
        for symbol, market in markets:
            try:
                row = await self._call_tr(KBSEC_TR['SECURITY_INFO'], self.extend({'stnd_is_cd': market['id']}, params))
            except Exception as err:
                failed = failed or err
                continue
            stocks.append({
                'symbol': symbol,
                'standardCode': pick_str(row, 'stnd_is_cd') or None,
                'shortCode': pick_str(row, 'shrt_is_cd') or None,
                'name': pick_str(row, 'hngl_is_nm') or None,
                'shortName': pick_str(row, 'hngl_shrt_nm') or None,
                'englishName': pick_str(row, 'eng_is_nm') or None,
                'typeName': pick_str(row, 'is_typ_nm') or None,
                'detailTypeName': pick_str(row, 'is_dtl_typ_nm') or None,
                'info': row,
            })
        error = rejected or failed
        if error is not None:
            raise error
        return stocks

    async def fetch_trading_restriction(self, symbol: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """매매제한·위험등급. `fetch_stocks` 와 같은 TR(`SIQM4900`)을 다시 부른다. 국내만 지원한다."""
        row = await self._fetch_security_info(symbol, {} if params is None else params)
        return {
            'tradingRestriction': pick_str(row, 'trd_rstn_clsf_nm') or None,
            'tradingRestrictionStart': pick_str(row, 'trd_rstn_strt_dt') or None,
            'tradingRestrictionEnd': pick_str(row, 'trd_rstn_end_dt') or None,
            'depositWithdrawalRestriction': pick_str(row, 'io_rstn_clsf_nm') or None,
            'riskGradeCode': pick_str(row, 'rsk_grd_clsf_cd') or None,
            'riskGradeName': pick_str(row, 'rsk_grd_nm') or None,
            'info': row,
        }

    async def fetch_stock_warnings(self, symbol: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """`fetch_trading_restriction` 의 옛 이름이다(다음 판에서 지운다). `fetch_stock_warnings` 는 토스증권의 유의사항 조회 이름으로 남는다."""
        self._warn_deprecated('kbsec.fetchStockWarnings()', 'fetchTradingRestriction()')
        return await self.fetch_trading_restriction(symbol, params)

    async def fetch_foreign_brokers(self, symbol: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """당일 주요 외국계 거래원(`IVU10420`). 종목 하나의 매도 상위와 매수 상위 외국계 거래원을 줄마다 짝지어 준다. 국내만 지원한다.
        거래소 구분(`excg_clsf`)은 다른 국내 조회처럼 KRX(`1`)로 보내고 `params` 로 바꿀 수 있다(`0` 통합, `2` NXT).
        응답에 순위 필드가 없어 줄 순서를 그대로 둔다. 매도와 매수 거래원이 모두 빈 줄은 거른다."""
        market = self.market(symbol)
        if self._is_us(market):
            raise NotSupported(f'{self.id} fetchForeignBrokers() 는 국내 종목만 지원한다: {symbol}')
        body = await self._call_tr(KBSEC_TR['FOREIGN_BROKERS'], self.extend({'excg_clsf': '1', 'is_cd': market['id']}, params or {}))

        def flow(row: Dict[str, Any], side: str) -> Dict[str, Any]:
            return {
                'code': pick_str(row, f'{side}_scrts_cmpny1'),
                'name': pick_str(row, f'{side}_scrts_cmpny_nm1'),
                'quantity': pick_num(row, f'{side}_q1'),
                'change': pick_num(row, f'{side}_incrs_dcrs1'),
                'ratio': pick_num(row, f'{side}_rt1_p2'),
            }

        rows = [{'sell': flow(row, 's'), 'buy': flow(row, 'b'), 'info': row} for row in pick_array(body)]
        return [r for r in rows if r['sell']['code'] != '' or r['sell']['name'] != '' or r['buy']['code'] != '' or r['buy']['name'] != '']

    async def fetch_program_trading_trend(self, symbol: str, limit: Int = None, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """종목별 프로그램매매 추이(`IVU10450`). 국내만 지원한다.
        기간구분(`prd_clsf`)은 공식 예제대로 시간별(`1`)이고 `params` 로 일별(`2`)로 바꿀 수 있다. 금액수량구분(`amt_q_clsf`)도 예제대로 금액(`1`)이다.
        응답은 두 구분과 관계없이 금액과 수량 필드를 모두 준다. 조회건수(`inq_cnt`)는 설명이 없어 `limit` 을 줄 때만 채운다."""
        market = self.market(symbol)
        if self._is_us(market):
            raise NotSupported(f'{self.id} fetchProgramTradingTrend() 는 국내 종목만 지원한다: {symbol}')
        body = await self._call_tr(KBSEC_TR['PROGRAM_TRADING_TREND'], self.extend({
            'excg_clsf': '1', 'is_cd': market['id'], 'amt_q_clsf': '1', 'prd_clsf': '1', 'inq_cnt': '' if limit is None else fn.js_string(limit),
        }, params or {}))
        return [self.extend(self.kst_stamp(pick_str(row, 'dt'), pick_str(row, 'tm')), {
            'date': pick_str(row, 'dt'),
            'time': pick_str(row, 'tm'),
            'exchange': pick_str(row, 'excg_cd'),
            'price': pick_num(row, 'now_prc'),
            'change': pick_num(row, 'bdy_cmpr'),
            'percentage': pick_num(row, 'up_dwn_r_p2'),
            'volume': pick_num(row, 'acml_vlm'),
            'netBuyAmount': pick_num(row, 'nt_b_amt'),
            'netBuyAmountChange': pick_num(row, 'nt_b_amt_incrs_dcrs'),
            'sellAmount': pick_num(row, 's_amt'),
            'buyAmount': pick_num(row, 'b_amt'),
            'netBuyQuantity': pick_num(row, 'nt_b_q'),
            'netBuyQuantityChange': pick_num(row, 'nt_b_q_incrs_dcrs'),
            'sellQuantity': pick_num(row, 's_q'),
            'buyQuantity': pick_num(row, 'b_q'),
            'info': row,
        }) for row in pick_array(body)]

    async def fetch_market_overview(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """시장종합(`IVSA0070`). 입력이 없다. 코스피와 코스닥의 등락 종목 수, 차익과 비차익 순매수, 그리고 그리드 네 개(지수, 파생상품,
        해외 지표, 투자자별 순매수)를 한 번에 준다.

        그리드끼리 전일대비 같은 필드 이름을 같이 쓰므로, 순서가 아니라 저마다 있는 필드(`indx_id`, `nstmt_agr_q`, `symbl_cd`, `invstr_cd`)로 고른다.
        전일대비는 다른 KB 조회처럼 원문 값이고, 전일대비구분코드(`bdy_cmpr_ccd`)는 `info` 에 남는다.
        증시 주변 자금 부분(`cs_dpst_5` 등)은 `fetch_market_fund_flow` 가 따로 있어 옮기지 않고 `info` 에 둔다."""
        body = await self._call_tr(KBSEC_TR['MARKET_OVERVIEW'], dict(params or {}))

        def breadth(prefix: str) -> Dict[str, Any]:
            return {
                'upperLimit': pick_num(body, f'{prefix}_ulmt_is_c'),
                'advancing': pick_num(body, f'{prefix}_up_is_c'),
                'unchanged': pick_num(body, f'{prefix}_unchng_is_c'),
                'declining': pick_num(body, f'{prefix}_dwn_is_c'),
                'lowerLimit': pick_num(body, f'{prefix}_llmt_is_c'),
            }

        def grid(field: str) -> List[Dict[str, Any]]:
            return pick_grid(body, lambda first: field in first)['rows']

        return {
            'queriedAt': pick_str(body, 'inq_dy_tm'),
            'kospi': breadth('kspi'),
            'kosdaq': breadth('ksdq'),
            'arbitrageNetBuy': pick_num(body, 'mprft_nt_b'),
            'nonArbitrageNetBuy': pick_num(body, 'nmp_nt_b'),
            'indices': [{
                'id': pick_str(row, 'indx_id'),
                'name': pick_str(row, 'indx_nm'),
                'value': pick_num(row, 'now_indx_p2'),
                'change': pick_num(row, 'bdy_cmpr_p2'),
                'percentage': pick_num(row, 'up_dwn_r_p2'),
                'volume': pick_num(row, 'vlm'),
                'tradingValue': pick_num(row, 'dl_tw_amt'),
                'info': row,
            } for row in grid('indx_id')],
            'derivatives': [{
                'code': pick_str(row, 'is_cd'),
                'name': pick_str(row, 'is_nm'),
                'price': pick_num(row, 'now_prc_p2'),
                'change': pick_num(row, 'bdy_cmpr_p2'),
                'percentage': pick_num(row, 'up_dwn_r_p2'),
                'volume': pick_num(row, 'vlm'),
                'openInterest': pick_num(row, 'nstmt_agr_q'),
                'info': row,
            } for row in grid('nstmt_agr_q')],
            'globals': [{
                'code': pick_str(row, 'symbl_cd'),
                'name': pick_str(row, 'symbl_nm'),
                'price': pick_num(row, 'now_prc'),
                'change': pick_num(row, 'bdy_cmpr_p2'),
                'percentage': pick_num(row, 'up_dwn_r_p2'),
                'dateTime': pick_str(row, 'dt_tm'),
                'info': row,
            } for row in grid('symbl_cd')],
            'investors': [{
                'code': pick_str(row, 'invstr_cd'),
                'name': pick_str(row, 'invstr_clsf_nm'),
                'kospi': pick_num(row, 'kspi_nt_b'),
                'kosdaq': pick_num(row, 'ksdq_nt_b'),
                'futures': pick_num(row, 'fts_nt_b'),
                'callOptions': pick_num(row, 'call_opt_nt_b'),
                'putOptions': pick_num(row, 'put_opt_nt_b'),
                'starFutures': pick_num(row, 'star_fts_nt_b'),
                'stockFutures': pick_num(row, 'stk_fts_nt_b'),
                'info': row,
            } for row in grid('invstr_cd')],
            'info': body,
        }

    async def fetch_rankings(self, type: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """종목 순위. 국내만 지원한다. `FLUCTUATION`(등락률상위), `VOLUME`(거래량상위), `PROGRAM_TRADING`(프로그램매매상위),
        `TRADING_VALUE`(거래대금상위), `OPEN_CHANGE_RATE`(시가대비등락률상위), `EXTENDED_HOURS_CHANGE_RATE`(기간외등락률순위),
        `SURGE_PLUNGE`(급등/급락 상위) 일곱 가지를 받고, 나머지는 `NotSupported` 다.

        `EXTENDED_HOURS_CHANGE_RATE`(`IVS11190`)는 사용 중단 예정이다. KB증권이 2026-09-16 공지로 이 TR 의 이용 중지를 알렸고 API 카탈로그에서도
        빠졌다. 부르면 경고 로그를 남기고, 다음 판에서 지운다.

        - 등락률상위(`IVU10240`)의 정렬구분(`srt_clsf`) 기본값은 상승율(`1`)이다.
        - 프로그램매매상위(`IVS10920`)는 조회건수(`inq_cnt`) 하나만 입력받는다. 거래소·시장 구분 없이 KRX 전체를 준다.
        - 거래대금상위(`IVU10210`)는 거래소·시장·당일전일·조회건수·정렬구분을 공식 예제 기본값(KRX, 전체, 당일, 10건, `1`)대로 쓴다.
          `srt_clsf`(정렬구분) 명세의 설명 칸에 "1:당일, 2:전일"이 붙어 있는데, 필드 이름 자체는 "정렬구분(1:상위, 2:하위)"이라
          다른 필드(`thdy_bdy_clsf`)의 설명이 잘못 붙은 것으로 보인다(사유 미상). 예제 실행값(`1`)만 그대로 썼다.
        - 시가대비등락률상위(`IVS10910`)의 정렬구분(`srt_clsf`) 기본값은 상승(`1`)이다. 거래소 구분 없이 KRX 통합으로 준다.
        - 기간외등락률순위(`IVS11190`)는 시장·정렬구분(상승율)·당일전일·조회건수를 공식 예제 기본값대로 쓴다. 응답에 순위 필드가
          없어(명세에 없음) 배열 순서(1부터)를 순위로 쓴다. `srt_clsf` 대로 이미 정렬된 응답이라는 전제다.
        - 급등/급락 상위(`IVU10270`)의 등락구분(`up_dwn_ccd`) 기본값은 급등(`1`)이고, `params['up_dwn_ccd']` 를 `'2'` 로 주면 급락이다.
          기준시간구분(`minute_dy_ccd`)은 공식 예제대로 "분전"(`1`)을 쓴다. 기준시간단위(`minute_dy_unt`)는 공식 예제도 빈 값이라
          그대로 둔다. 서버가 몇 분전을 기본으로 잡는지는 명세에 없다. 응답에 순위 필드가 없어(명세에 없음) 배열 순서(1부터)를 순위로 쓴다."""
        params = {} if params is None else params
        ranking = KBSEC_RANKINGS.get(type) if isinstance(type, str) else None
        if ranking is None:
            raise NotSupported(f'{self.id} fetchRankings() 는 {fn.js_string(type)} 랭킹을 지원하지 않는다')
        tr_key, defaults, volume_key, rank_by_order = ranking
        if type == 'EXTENDED_HOURS_CHANGE_RATE':
            logger.warning("[kbsec] fetchRankings('EXTENDED_HOURS_CHANGE_RATE') 는 사용 중단 예정이다. KB증권이 2026-09-16 공지로 IVS11190 의 이용 중지를 알렸다. "
                           '다음 판에서 지운다')
        body = await self._call_tr(KBSEC_TR[tr_key], self.extend(defaults, params))
        return [{
            'rank': index + 1 if rank_by_order else pick_num(row, 'rnk'),
            'symbol': f"{pick_str(row, 'is_cd')}/KRW",
            'name': pick_str(row, 'is_nm'),
            'last': pick_num(row, 'now_prc'),
            'change': pick_num(row, 'bdy_cmpr'),
            'percentage': pick_num(row, 'up_dwn_r_p2'),
            'volume': pick_num(row, volume_key),
            'info': row,
        } for index, row in enumerate(pick_array(body))]

    async def fetch_exchange_rates(self, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """환율 종가 전체(`IVA60190`). 입력 없이 전 통화를 준다. `close` 는 종가 기준이지 실시간이 아니다(필드명 `cls_prc_p4`)."""
        body = await self._call_tr(KBSEC_TR['EXCHANGE_RATES'], {} if params is None else params)
        return [{
            'currency': pick_str(row, 'crncy_cd'),
            'countryName': pick_str(row, 'ntn_nm'),
            'currencyName': pick_str(row, 'crncy_cd_nm'),
            'close': pick_num(row, 'cls_prc_p4'),
            'change': pick_num(row, 'bdy_cmpr_p4'),
            'percentage': pick_num(row, 'bdy_cmpr_r_p2'),
            'info': row,
        } for row in pick_array(body)]

    async def fetch_world_indices(self, scope: str = 'MAJOR', params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """세계지수(`IVA60140`). 대륙 범위(`lnd_clsf`)는 공식 예제와 같은 기본값(주요지수, `MAJOR`)을 쓴다. `AMERICA`, `EUROPE`, `ASIA` 도 받는다."""
        scope = 'MAJOR' if scope is None else scope
        body = await self._call_tr(KBSEC_TR['WORLD_INDICES'], self.extend({'lnd_clsf': _code_of(KBSEC_WORLD_INDEX_SCOPE_CODE, scope)}, params or {}))
        return [{
            'countryName': pick_str(row, 'ntn_nm'),
            'code': pick_str(row, 'is_cd'),
            'name': pick_str(row, 'is_cd_nm'),
            'close': pick_num(row, 'cls_prc_p2'),
            'change': pick_num(row, 'bdy_cmpr_p2'),
            'percentage': pick_num(row, 'bdy_cmpr_r_p2'),
            'info': row,
        } for row in pick_array(body)]

    async def fetch_company_profile(self, symbol: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """종목 기업개요(`IVM10050`). 국내 종목만 지원한다. 응답이 종목 하나짜리 단일 객체라 목록으로 감싸지 않는다.
        PER(`per`)는 명세상 다른 지표와 달리 문자 타입이다(사유 미상). 숫자로 못 읽으면 0 이고, 원본은 `info['per']` 에 있다."""
        market = self.market(symbol)
        body = await self._call_tr(KBSEC_TR['COMPANY_PROFILE'], self.extend({'is_cd': market['id']}, params or {}))
        return {
            'capital': pick_num(body, 'cptl_amt'),
            'sharesOutstanding': pick_num(body, 'lstng_stk_c'),
            'marketCap': pick_num(body, 'opn_prc_tl_amt'),
            'dividendYield': pick_num(body, 'dvdnd_yld_p2'),
            'per': pick_num(body, 'per'),
            'pbr': pick_num(body, 'pbr_p2'),
            'eps': pick_num(body, 'eps_p2'),
            'bps': pick_num(body, 'bps_p2'),
            'foreignHoldingRate': pick_num(body, 'fgnr_hld_sgrvt_p2'),
            'info': body,
        }

    async def fetch_market_fund_flow(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """증시주변자금동향(`IVA10370`). 입력 없이 최신 하루치를 준다. 응답이 목록이 아니라 단일 객체다(`fetch_company_profile` 과 같다).
        응답 48개 필드 가운데 고객예탁금, 미수금, 신용잔고, 선물예수금만 정리했다. 나머지(채권 수익율 10종과 각 전일대비)는 `info` 에만 남긴다."""
        body = await self._call_tr(KBSEC_TR['MARKET_FUND_FLOW'], {} if params is None else params)
        return self.extend(self.kst_stamp(pick_str(body, 'dt')), {
            'date': pick_str(body, 'dt'),
            'customerDeposit': pick_num(body, 'cs_dpst'),
            'customerDepositChange': pick_num(body, 'cs_dpst_cmpr_amt'),
            'receivables': pick_num(body, 'rcvamt'),
            'receivablesChange': pick_num(body, 'rcvamt_cmpr_amt'),
            'creditBalance': pick_num(body, 'crdt_blnc'),
            'creditBalanceChange': pick_num(body, 'crdt_blnc_cmpr_amt'),
            'futuresDeposit': pick_num(body, 'fts_tfnd'),
            'futuresDepositChange': pick_num(body, 'fts_tfnd_cmpr_amt'),
            'info': body,
        })

    async def fetch_new_high_low(self, type: str, count: Any = 10, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """신고가/신저가(`IVU10550`, 국내만). `type` 은 `HIGH` 나 `LOW` 다. 기준(`std_clsf`)·기간(`prd_clsf`)·돌파(`excd_clsf`)는 공식 예제 기본값
        (고저 기준·전일·일시돌파)을 쓴다. 거래소·시장 범위를 바꾸려면 `params` 로 넘긴다."""
        count = 10 if count is None else count
        body = await self._call_tr(KBSEC_TR['NEW_HIGH_LOW'], self.extend({
            'excg_clsf': '1', 'mkt_clsf': '1', 'inq_cnt': fn.js_string(count), 'nw_stk_lw_ccd': _code_of(KBSEC_HIGH_LOW_TYPE_CODE, type),
            'std_clsf': '1', 'prd_clsf': '1', 'excd_clsf': '1',
        }, params or {}))
        return [{
            'symbol': f"{pick_str(row, 'is_cd')}/KRW",
            'name': pick_str(row, 'is_nm'),
            'last': pick_num(row, 'now_prc'),
            'change': pick_num(row, 'bdy_cmpr'),
            'percentage': pick_num(row, 'up_dwn_r_p2'),
            'volume': pick_num(row, 'vlm'),
            'high': pick_num(row, 'hgh_prc'),
            'low': pick_num(row, 'lw_prc'),
            'info': row,
        } for row in pick_array(body)]

    async def fetch_investor_ranking(self, investor: str, type: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """외국인·기관매매상위(`IVU10020`, 국내만). 거래소·시장·기간은 공식 예제 기본값(KRX, 코스닥, 전일)을 쓴다.
        `investor` 는 투자자구분(`FOREIGNER`, `INSTITUTION`, `INDIVIDUAL` 등 14가지), `type` 은 순위구분(`BUY`, `SELL`, `HOLDING_UP`, `HOLDING_DOWN`,
        `CONSECUTIVE_BUY`, `CONSECUTIVE_SELL`)이다. `netQuantity`(`nt_b_s_q`)의 방향은 `type` 을 따른다. 27개 응답 필드 가운데 뜻이 명확한 것만
        정리했다(나머지는 `info`)."""
        body = await self._call_tr(KBSEC_TR['INVESTOR_RANKING'], self.extend({
            'excg_clsf': '1', 'mkt_clsf': '1', 'invstr_ccd': _code_of(KBSEC_INVESTOR_CODE, investor), 'prd_clsf': '1',
            'rnk_clsf': _code_of(KBSEC_INVESTOR_RANKING_TYPE_CODE, type),
        }, params or {}))
        return [{
            'symbol': f"{pick_str(row, 'shrt_is_cd')}/KRW",
            'name': pick_str(row, 'is_nm'),
            'last': pick_num(row, 'now_prc'),
            'change': pick_num(row, 'bdy_cmpr'),
            'percentage': pick_num(row, 'bdy_cmpr_r_p2'),
            'volume': pick_num(row, 'vlm'),
            'netQuantity': pick_num(row, 'nt_b_s_q'),
            'holdingRate': pick_num(row, 'hld_rt_p2'),
            'info': row,
        } for row in pick_array(body)]

    async def fetch_theme_groups(self, theme_code: Str = None, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """테마그룹(`IVS11430`). 테마마다 지수, 전일대비, 시가총액, 거래량, 테마종목수를 준다. 국내만 지원한다.
        테마코드(`thm_cd`)는 설명이 없는 선택 입력이라 비워 보내고, `theme_code` 를 주면 그 값을 보낸다. 비웠을 때 어느 테마를 주는지는 명세에 없다.
        전일대비(`bdy_cmpr_p2`)는 원문 값이고 전일대비구분코드(`bdy_cmpr_ccd`)는 `info` 에 있다. 거래대금(`dl_tw_amt`)은 백만원 단위다."""
        body = await self._call_tr(KBSEC_TR['THEME_GROUPS'], self.extend({'thm_cd': '' if theme_code is None else theme_code}, params or {}))
        return [{
            'code': pick_str(row, 'thm_cd'),
            'name': pick_str(row, 'thm_nm'),
            'index': pick_num(row, 'indx_p2'),
            'change': pick_num(row, 'bdy_cmpr_p2'),
            'percentage': pick_num(row, 'bdy_cmpr_up_dwn_r_p2'),
            'marketCap': pick_num(row, 'opn_prc_tl_amt'),
            'marketCapChange': pick_num(row, 'opn_prc_tl_amt_bdy_cmpr'),
            'volume': pick_num(row, 'vlm'),
            'tradingValue': pick_num(row, 'dl_tw_amt'),
            'stockCount': pick_num(row, 'thm_is_c'),
            'info': row,
        } for row in pick_array(body)]

    async def fetch_sector_ranking(self, market: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """업종랭킹(`IVM30010`). 시장구분(`mkt_clsf`)은 설명대로 코스피(`KOSPI`) `1`, 코스닥(`KOSDAQ`) `2` 를 보내고, 다른 시장은 요청 없이
        `NotSupported` 다. 명세는 필드가 같은 그리드 둘을 적지만, 실계좌 응답은 머리 레코드 하나(시장 지수)와 업종 지수 배열이었다.
        머리 레코드는 `market`, 배열은 `sectors` 로 옮긴다."""
        code = _code_of(KBSEC_SECTOR_MARKET_CODE, market)
        if code is None:
            raise NotSupported(f'{self.id} fetchSectorRanking() 는 {fn.js_string(market)} 시장을 지원하지 않는다')
        body = await self._call_tr(KBSEC_TR['RANK_SECTOR'], self.extend({'mkt_clsf': code}, params or {}))
        return {
            'market': kbsec_sector_index(kbsec_raw_fields(body)),
            'sectors': [kbsec_sector_index(row) for row in pick_array(body)],
            'info': body,
        }

    async def fetch_overseas_rankings(self, type: str, exchange: str = 'NASDAQ', limit: Any = 10,
                                      params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """미국 종목 순위. `type` 에 따라 거래량상위(`GSA10150`), 시가총액상위(`GSA10170`), 신고/신저(`GSS10180`), 해외시세분석(`GSA10600`) 가운데
        하나를 부른다. `VOLUME`, `MARKET_CAP`, `NEW_HIGH`, `NEW_LOW` 와 해외시세분석의 `CHANGE_RATE`, `WEEK52_HIGH`, `WEEK52_LOW`, `PER`, `EPS`,
        `DIVIDEND_YIELD`, `TRADING_VALUE` 를 받는다. 종목건수(`is_cnt`)는 `limit`(기본 10)이다. `exchange` 는 `NASDAQ`, `NYSE`, `AMEX` 이고,
        해외시세분석 순위만 `ALL`(미국 전체)도 받는다.

        - 거래량상위와 신고/신저의 기준일(`std_dy`)은 예시 입력대로 전일(`01`)이다. 해외시세분석의 순위(`rnk`)는 상위(`1`)이고 하위는 `params['rnk'] = '2'` 다.
        - 신고/신저의 구분(`clsf`)은 명세가 엇갈린다(한글명 `1` 신고·`2` 신저, 설명 열 `0` 신고·`1` 신저). 예시 응답이 `1` 로 오른 종목을 받았으므로
          `NEW_HIGH` 는 `1`, `NEW_LOW` 는 `2` 를 보낸다. 돌파구분(`clsf2`)은 예시 입력의 `0` 이다. 실계좌로는 확인하지 못했다.

        순위(`rank`)는 응답에 순위 필드가 없어 배열 순서(1부터)를 쓴다."""
        params = {} if params is None else params
        limit = 10 if limit is None else limit
        count = fn.js_string(limit)
        analysis = _code_of(_KBSEC_US_ANALYSIS_CLSF, type)
        if analysis is not None:
            frex = _code_of(_KBSEC_US_ANALYSIS_EXCHANGE_CODE, exchange)
            if frex is None:
                raise BadRequest(f'{self.id} fetchOverseasRankings() 의 거래소는 ALL, NASDAQ, NYSE, AMEX 가운데 하나다: {fn.js_string(exchange)}')
            tr_code = KBSEC_TR['MARKET_ANALYSIS_US']
            request: Dict[str, Any] = {'frex_clsf': frex, 'clsf': analysis, 'rnk': '1', 'is_cnt': count}
        else:
            krx = None if exchange == 'ALL' else _code_of(_KBSEC_US_EXCHANGE_CODE, exchange)
            if krx is None:
                raise BadRequest(f"{self.id} fetchOverseasRankings('{fn.js_string(type)}') 의 거래소는 NASDAQ, NYSE, AMEX 가운데 하나다: {fn.js_string(exchange)}")
            if type == 'VOLUME':
                tr_code = KBSEC_TR['RANK_VOLUME_US']
                request = {'krx_cd': krx, 'std_dy': '01', 'vlm': '', 'is_cnt': count}
            elif type == 'MARKET_CAP':
                tr_code = KBSEC_TR['RANK_MARKET_CAP_US']
                request = {'krx_cd': krx, 'is_cnt': count}
            elif type in ('NEW_HIGH', 'NEW_LOW'):
                tr_code = KBSEC_TR['NEW_HIGH_LOW_US']
                request = {'krx_cd': krx, 'clsf': '1' if type == 'NEW_HIGH' else '2', 'clsf2': '0', 'std_dy': '01', 'vlm': '', 'is_cnt': count}
            else:
                raise NotSupported(f'{self.id} fetchOverseasRankings() 는 {fn.js_string(type)} 순위를 지원하지 않는다')
        body = await self._call_tr(tr_code, self.extend(request, params))
        rows = pick_grid(body, lambda first: 'is_cd' in first)['rows']
        return [{
            'rank': index + 1,
            'symbol': f"{pick_str(row, 'is_cd')}/USD",
            'exchange': pick_str(row, 'krx_cd'),
            'name': pick_str(row, 'hngl_is_nm'),
            'englishName': pick_str(row, 'eng_is_nm'),
            'last': pick_num(row, 'now_prc_p4', 'cls_prc_now_prc_p4'),
            'change': pick_num(row, 'bdy_cmpr_p4'),
            'percentage': pick_num(row, 'up_dwn_r_p2'),
            'volume': pick_num(row, 'thdy_vlm', 'vlm'),
            'info': row,
        } for index, row in enumerate(rows)]

    async def fetch_holidays(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """미국 공휴일관리(`SPAM2508`). 처리구분은 설명대로 조회(`4`)를 보낸다(공식 예제는 `1`). ISO코드는 설명에 있는 미국(`US`)만 보낸다.
        종료일자(`end_dt`)는 필수 입력이라 `params['until']`(ms)의 한국 날짜를 보내고, 없으면 오늘이다. 등록일자와 공휴일구분코드처럼 설명이 없는
        선택 입력은 비워 보낸다. 행의 월, 영업일, 공휴일, 결제일 필드는 형식이 명세에 없어 원문으로 준다. 결과는 `{'fields', 'rows'}` 다."""
        until, query = self.handle_until_param('fetchHolidays', None, {} if params is None else params)
        body = await self._call_tr(KBSEC_TR['HOLIDAYS_US'], self.extend({
            'hndl_clsf': '4', 'iso_cd': 'US', 'dr_dt': '', 'end_dt': kst_ymd(self.milliseconds() if until is None else until), 'nxt_bsnss_dy': '',
            'nxt_stlmt_dt': '', 'hldy_ccd': '', 'frgn_stk_ordr_psbl_f': '',
        }, query))
        return {
            'fields': kbsec_raw_fields(body),
            'rows': [{
                'month': pick_str(row, 'mm'),
                'businessDay': pick_str(row, 'bsnss_dy'),
                'holiday': pick_str(row, 'hldy'),
                'settlementDay': pick_str(row, 'stmt_dy'),
                'nextBusinessDay': pick_str(row, 'nxt_bsnss_dy'),
                'nextSettlementDate': pick_str(row, 'nxt_stlmt_dt'),
                'overseasOrderable': pick_str(row, 'frgn_stk_ordr_psbl_f'),
                'info': row,
            } for row in pick_array(body)],
        }

    # ============ 시세 ============

    async def _call_us_quote(self, base: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """해외 현재가 응답. 거래소코드를 후보 순서대로 시도해 현재가가 나온 응답을 돌려준다. 못 찾으면 `None`."""
        cached = self._us_exchange_cache.get(base)
        candidates = KBSEC_US_EXCHANGES if cached is None else (cached,)
        for krx_code in candidates:
            row = await self._call_tr(KBSEC_TR['QUOTE_US'], self.extend({'krx_cd': krx_code, 'is_cd': base}, params))
            if pick_num(row, 'now_prc_p4') > 0:
                self._us_exchange_cache[base] = krx_code
                return row
        return None

    async def fetch_ticker(self, symbol: str, params: Optional[Dict[str, Any]] = None) -> Ticker:
        params = {} if params is None else params
        market = self.market(symbol)
        market_id = market['id'] or ''
        if self._is_us(market):
            row = await self._call_us_quote(market_id, params)
            if row is None:
                raise NullResponse(f'{self.id} fetchTicker() {symbol} 해외 현재가 없음 — 거래소코드 전 계열 미매칭')
        else:
            # 국내 현재가 입력은 `excg_clsf`(0 통합, 1 KRX, 2 NXT)와 `shrt_cd`(단축코드)다. `is_cd` 를 보내면 "해당자료가 없습니다"가 온다.
            row = await self._call_tr(KBSEC_TR['QUOTE_KR'], self.extend({'excg_clsf': '1', 'shrt_cd': market_id}, params))
        ticker = self.parse_ticker(row, market)
        if ticker['last'] is None:
            raise NullResponse(f'{self.id} fetchTicker() {symbol} 현재가를 읽지 못했다 — 응답 필드 대조 필요')
        return ticker

    def parse_ticker(self, ticker: Dict[str, Any], market: Market = None) -> Ticker:
        """해외는 필드가 국내와 다르다(`_p4` 계열). 국내는 장 밖에서 `now_prc` 가 0 으로 오므로 양수인 첫 후보를 골라 종가로 넘어간다."""
        symbol = None if market is None else market['symbol']
        if market is not None and self._is_us(market):
            result = self.safe_ticker({
                'symbol': symbol,
                'timestamp': None,
                'datetime': None,
                'last': pick_positive_num(ticker, 'now_prc_p4'),
                'bid': pick_num(ticker, 'b_askprc_p4'),
                'ask': pick_num(ticker, 's_askprc_p4'),
                'high': pick_num(ticker, 'hgh_prc_p4'),
                'low': pick_num(ticker, 'lw_prc_p4'),
                'open': pick_num(ticker, 'opn_prc_p4'),
                'percentage': pick_num(ticker, 'up_dwn_r_p2'),
                # 거래량 필드가 없으면 비운다. 0 으로 오면 0 이다.
                'baseVolume': pick_optional_num(ticker, 'vlm', 'bdy_vlm'),
                'info': ticker,
            }, market)
        else:
            result = self.safe_ticker({
                'symbol': symbol,
                'timestamp': None,
                'datetime': None,
                # `krx_rgmk_clpr`(KRX 정규장 종가)은 2026-09-18 공지로 더해진 필드라 실측하지 못해 종가 뒤에 둔다. `expct_ccls_prc`(예상체결가)는
                # 2026-09-03 공지로 호가(`IVU10070`)에서만 빠졌고 현재가(`IVU10140`) 명세에는 남아 있다.
                'last': pick_positive_num(ticker, 'now_prc', 'bdy_cls_prc', 'krx_bdy_clpr', 'krx_rgmk_clpr', 'expct_ccls_prc'),
                'bid': pick_num(ticker, 'b_sq1_askprc'),
                'ask': pick_num(ticker, 's_sq1_askprc'),
                'high': pick_num(ticker, 'hgh_prc'),
                'low': pick_num(ticker, 'lw_prc'),
                'open': pick_num(ticker, 'opn_prc'),
                'percentage': pick_num(ticker, 'up_dwn_r_p2'),
                'baseVolume': pick_optional_num(ticker, 'acml_vlm', 'bdy_vlm'),
                'info': ticker,
            }, market)
        # 등락률은 `up_dwn_r_p2` 다. 보합이면 0 이 정상 값인데 `safe_ticker` 는 0 을 비우고 시가와 종가로 다시 계산하므로 KB 가 준 값으로 되돌린다.
        if 'up_dwn_r_p2' in ticker:
            result['percentage'] = pick_num(ticker, 'up_dwn_r_p2')
        return result

    async def fetch_order_book(self, symbol: str, limit: Int = None, params: Optional[Dict[str, Any]] = None) -> OrderBook:
        """호가. 매수는 가격 내림차순, 매도는 오름차순이다. 호가가 하나도 없으면 `NullResponse` 다."""
        params = {} if params is None else params
        market = self.market(symbol)
        market_id = market['id'] or ''
        is_us = self._is_us(market)
        if is_us:
            krx_code = self._us_exchange_cache.get(market_id, KBSEC_US_EXCHANGES[0])
            row = await self._call_tr(KBSEC_TR['ORDERBOOK_US'], self.extend({'krx_cd': krx_code, 'is_cd': market_id}, params))
        else:
            row = await self._call_tr(KBSEC_TR['ORDERBOOK_KR'], self.extend({'is_cd': market_id, 'ovtm_mkt_clsf': '1'}, params))
        # 국내는 가격 `b{N}_aprc`·`s{N}_aprc`, 잔량 `b_pstn_b{N}_aprc_q`·`s_pstn_s{N}_aprc_q` 다.
        # 해외는 가격 `b_askprc{N}_p4`·`s_askprc{N}_p4`, 잔량 `b_askprc_q{N}`·`s_askprc_q{N}` 이다.
        bids: List[List[float]] = []
        asks: List[List[float]] = []
        for i in range(1, 11):
            bid_price = pick_num(row, f'b_askprc{i}_p4') if is_us else pick_num(row, f'b{i}_aprc')
            bid_size = pick_num(row, f'b_askprc_q{i}') if is_us else pick_num(row, f'b_pstn_b{i}_aprc_q')
            if bid_price > 0:
                bids.append([bid_price, bid_size])
            ask_price = pick_num(row, f's_askprc{i}_p4') if is_us else pick_num(row, f's{i}_aprc')
            ask_size = pick_num(row, f's_askprc_q{i}') if is_us else pick_num(row, f's_pstn_s{i}_aprc_q')
            if ask_price > 0:
                asks.append([ask_price, ask_size])
        if not bids and not asks:
            raise NullResponse(f'{self.id} fetchOrderBook() {symbol} 호가가 하나도 없다')
        book = self.parse_order_book({'bids': bids, 'asks': asks}, market['symbol'], None)
        if limit is not None:
            book['bids'] = book['bids'][:limit]
            book['asks'] = book['asks'][:limit]
        return book

    async def fetch_ohlcv(self, symbol: str, timeframe: str = '1m', since: Int = None, limit: Int = None,
                    params: Optional[Dict[str, Any]] = None) -> List[List[Num]]:
        """봉. 국내만 지원한다. 명세(`IVS11560`)의 필드 이름으로 읽으며, 실계좌로 검증한 적은 없다. 해외 차트(`GSC10060`)는 15분 지연 시세라
        지연 봉을 공통 메서드에 섞지 않으려고 `NotSupported` 를 던진다.
        시장구분(`mkt_clsf`)은 `options['masterData']` 로 코스닥 종목임을 알면 `'1'`, 그 밖에는 코스피(`'0'`)로 보낸다. `params['mkt_clsf']` 가 있으면 그 값을 쓴다.

        `since` 가 있으면 `since` 부터 `limit`(기본 100) 개이고, 없으면 가장 최근 `limit` 개다. `params['until']`(ms)은 그 시각까지의 봉만 남긴다.
        명세의 시작일(`strt_dy`)은 뜻을 확인하지 못해 비워 보낸다. 대신 지금부터 `since`(또는 `until`)까지 덮을 만큼 최근 봉을 받아 거른다.
        조회건수 상한(9999)으로도 `since` 까지 닿지 못하면 경고 로그를 남기고 받은 가장 오래된 봉부터 돌려준다."""
        timeframe = '1m' if timeframe is None else timeframe
        params = {} if params is None else params
        market = self.market(symbol)
        if self._is_us(market):
            raise NotSupported(f'{self.id} fetchOHLCV() 는 국내 종목만 지원한다: 해외 차트는 15분 지연 시세다')
        chrt_clsf, minute = kbsec_chart_params(timeframe)
        wanted = 100 if limit is None else limit
        until = self.safe_integer(params, 'until')
        query = self.omit(params, 'until')

        # 조회는 가장 최근 봉부터 개수로만 하므로, 지금부터 그 시각까지 들어가는 봉 수를 달력 시간으로 넉넉히 센다.
        def bars_since(start: int) -> int:
            return math.ceil((self.milliseconds() - start) / kbsec_bar_ms(timeframe)) + 1

        count = wanted
        if since is not None:
            count = max(wanted, bars_since(since))
        elif until is not None:
            count = wanted + max(0, bars_since(until))
        count = min(count, KBSEC_CHART_MAX)
        body = await self._call_tr(KBSEC_TR['CHART_KR'], self.extend({
            'info_ccd': '1',  # 원주가
            'mkt_clsf': '1' if self._is_kosdaq(market) else '0',  # 명세: 0 KOSPI, 1 KOSDAQ
            'chrt_clsf': chrt_clsf,
            'minute_tck_indx': minute,
            'is_cd': market['id'],
            'inq_clsf': '2',  # 데이터 수로 조회
            'inq_cnt': kbsec_num(count),
        }, query))
        received = pick_array(body)
        rows = [row for row in received if kbsec_candle_timestamp(pick_str(row, 'dt'), pick_str(row, 'tm')) is not None]
        # 일·주·월봉은 KB 가 현지 자정(00:00 KST)으로 주므로 기간 첫날의 00:00 UTC 로 옮긴다(`candle_period_utc_ms`). 규칙은 보낸 차트구분으로 고른다.
        period = KBSEC_CHART_PERIOD.get(chrt_clsf)
        candles = [[candle_period_utc_ms(cast(int, candle[0]), period, 'KR'), *candle[1:]] if period is not None else candle
                   for candle in self.parse_ohlcvs(rows, market, timeframe)]
        candles = [candle for candle in candles if until is None or cast(int, candle[0]) <= until]
        oldest = candles[0][0] if candles else None
        if since is not None and len(received) >= count and oldest is not None and oldest > since:
            logger.warning('[kbsec] 봉 조회건수 상한에 닿아 since 까지 받지 못했다. 받은 가장 오래된 봉부터 돌려준다 '
                           '(symbol=%s, timeframe=%s, since=%s, oldest=%s, count=%s)', market['symbol'], timeframe, since, oldest, count)
        return self.filter_by_since_limit(candles, since, wanted, 0)

    def parse_ohlcv(self, ohlcv: Any, market: Market = None) -> List[Num]:
        return [
            kbsec_candle_timestamp(pick_str(ohlcv, 'dt'), pick_str(ohlcv, 'tm')),
            pick_num(ohlcv, 'opn_prc_p2'),
            pick_num(ohlcv, 'hgh_prc_p2'),
            pick_num(ohlcv, 'lw_prc_p2'),
            pick_num(ohlcv, 'cls_prc_p2'),
            pick_num(ohlcv, 'vlm'),
        ]

    async def fetch_overseas_candles(self, symbol: str, chart_type: str = 'day', limit: Int = None,
                                     params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """해외 차트(`GSC10060`). 봉의 일자와 시간은 미국 동부 현지 시각이라(실계좌 확인) `timestamp` 를 UTC 로 채우고 원문도 함께 준다.
        실계좌의 시세구분(`mrkt_prc_clsf`)은 `15분지연` 이었다. 차트구분(`chart_type`)은 `tick`, `minute`, `day`, `week`, `month`, `year` 이고
        설명대로 틱 `1`, 분 `2`, 일 `3`, 주 `4`, 월 `5`, 년 `6` 을 보낸다. 레코드수는 `limit`(기본 100, 최대 5000)이다.
        거래소코드(`krx_cd`)는 `fetch_trades` 처럼 현재가 조회로 찾은 값을 쓴다. 묶음과 수정주가사용여부는 공식 예제처럼 비워 보내고,
        검색시작일은 설명대로 기본값인 빈값을, 설명이 없는 구분(`clsf`)도 빈값을 보낸다. 바꾸려면 `params` 로 준다.
        일·주·월·연봉은 KB 가 현지 자정(00:00 ET)으로 주므로 기간 첫날의 00:00 UTC 로 옮긴다(`candle_period_utc_ms`). 일자나 시각을 읽을 수
        없는 봉은 지어낸 시각으로 채우지 않고 버린다. 결과는 `{'fields', 'candles'}` 다."""
        chart_type = 'day' if chart_type is None else chart_type
        market = self.market(symbol)
        if not self._is_us(market):
            raise NotSupported(f'{self.id} fetchOverseasCandles() 는 해외 종목만 지원한다(국내는 fetchOHLCV): {symbol}')
        chrt_clsf = _code_of(KBSEC_OVERSEAS_CHART_CODE, chart_type)
        if chrt_clsf is None:
            raise NotSupported(f'{self.id} fetchOverseasCandles() 는 {fn.js_string(chart_type)} 차트를 지원하지 않는다')
        base = market['id'] or ''
        if self._us_exchange_cache.get(base) is None:
            await self._call_us_quote(base, {})
        body = await self._call_tr(KBSEC_TR['CHART_US'], self.extend({
            'krx_cd': self._us_exchange_cache.get(base, KBSEC_US_EXCHANGES[0]),
            'is_cd': base,
            'chrt_clsf': chrt_clsf,
            'bndl': '',
            'mdfy_stk_prc_use_f': '',
            'rcrd_c': kbsec_num(min(100 if limit is None else limit, KBSEC_OVERSEAS_CHART_MAX)),
            'srch_strt_dy': '',
            'clsf': '',
        }, params or {}))
        period = _code_of(KBSEC_OVERSEAS_CHART_PERIOD, chart_type)

        def stamp(row: Dict[str, Any]) -> Optional[int]:
            ms = kbsec_us_candle_timestamp(pick_str(row, 'dt'), pick_str(row, 'tm'))
            return candle_period_utc_ms(ms, period, 'US') if ms is not None and period is not None else ms

        rows = [row for row in pick_array(body) if stamp(row) is not None]
        return {
            'fields': kbsec_raw_fields(body),
            'candles': [self.extend(self.ms_stamp(stamp(row)), {
                'date': pick_str(row, 'dt'),
                'time': pick_str(row, 'tm'),
                'open': pick_num(row, 'opn_prc_p4'),
                'high': pick_num(row, 'hgh_prc_p4'),
                'low': pick_num(row, 'lw_prc_p4'),
                'close': pick_num(row, 'cls_prc_p4'),
                'volume': pick_num(row, 'vlm'),
                'tradingValue': pick_num(row, 'dl_tw_amt'),
                'info': row,
            }) for row in rows],
        }

    async def fetch_trades(self, symbol: str, since: Int = None, limit: Int = None,
                     params: Optional[Dict[str, Any]] = None) -> List[Trade]:
        """시간대별 체결 내역. 국내(`IVU10080`)와 해외(`GSA10020`)를 종목 국가로 가른다.

        국내는 체결가, 체결수량, 체결시각만 채운다. 방향(매도매수구분, `sell_buy_ccd`)과 체결 ID 는 코드값 의미를 확정할 근거가 없어(명세에 설명 없음)
        채우지 않고, `info` 에 원본이 남아 있다. 체결 행에는 시각(`ccls_tm`, HHMMSS)만 있어서, 일봉(`fetch_ohlcv`)을 한 번 더 받아 거래량이 있는
        가장 최근 영업일을 가장 새 체결의 날짜로 쓴다. 날짜가 바뀐 행부터 비우는 규칙은 한국투자증권과 같다(`kst_trade_timestamps`).
        행은 새 것부터 온다. 명세에는 없지만 실계좌(2026-09-28) 30행에서 시각이 앞 행보다 늦어진 적이 없었다.
        결과는 한국투자증권처럼 오래된 것부터 둔다. `limit` 은 조회건수(`inq_cnt`)로 보내고 결과에도 적용한다(`since` 가 없으면 가장 최근 것이다).
        `since` 를 주면 `timestamp` 가 빈 행은 빠진다.

        해외는 체결구분(`ccls_clsf`, `1` 매수자체결, `2` 매도자체결)이 명세에 있어 `side` 를 채운다. 시각은 한국 시각 변환 필드(`kor_dt`·`kor_tm`)를
        쓴다(국내와 달리 여러 날짜를 한 번에 준다). 거래소코드(`krx_cd`)는 `fetch_ticker` 가 쓰는 캐시를 그대로 쓰고, 없으면 먼저 현재가 조회로 채운다."""
        params = {} if params is None else params
        market = self.market(symbol)
        if self._is_us(market):
            return await self._fetch_overseas_trades_timeline(market, since, limit, params)
        body = await self._call_tr(KBSEC_TR['TRADES_TIMELINE_KR'], self.extend({
            'excg_clsf': '1', 'is_cd': market['id'], 'ovtm_mkt_clsf': '0', 'inq_cnt': kbsec_num(30 if limit is None else limit),
        }, params))
        rows = pick_array(body)
        if len(rows) == 0:
            return []
        stamps = kst_trade_timestamps([pick_str(row, 'ccls_tm') for row in rows], await self._last_traded_date(market), self.milliseconds())
        trades = [self.safe_trade({
            'info': row,
            'id': None,
            'order': None,
            'timestamp': timestamp,
            'datetime': self.iso8601(timestamp),
            'symbol': market['symbol'],
            'type': None,
            'side': None,
            'takerOrMaker': None,
            'price': pick_num(row, 'ccls_prc'),
            'amount': pick_num(row, 'ccls_q'),
            'cost': None,
            'fee': None,
        }, market) for row, timestamp in zip(rows, stamps)]
        trades.reverse()
        return self.filter_by_since_limit(trades, since, limit, 'timestamp', since is None)

    async def _last_traded_date(self, market: MarketInterface) -> Str:
        """거래량이 있는 가장 최근 영업일(`YYYYMMDD`). 일봉을 받지 못했거나 최근 30개에 그런 날이 없으면 `None` 이다.
        통합차트의 시장구분은 코스피(`0`)가 기본이고, `options['masterData']` 가 코스닥 종목이라고 알려 주면 코스닥(`1`)으로 조회한다."""
        symbol = market['symbol']
        try:
            candles = await self.fetch_ohlcv(symbol, '1d', None, 30, {'mkt_clsf': '1'} if self._is_kosdaq(market) else {})
        except Exception as err:
            logger.warning('[kbsec] fetch_trades 의 날짜를 정할 일봉을 받지 못해 체결 시각을 비운다 (symbol=%s, err=%s)', symbol, err)
            return None
        days = [cast(int, candle[0]) for candle in candles if (candle[5] or 0) > 0]
        return kst_ymd(max(days)) if days else None

    async def _fetch_overseas_trades_timeline(self, market: MarketInterface, since: Int, limit: Int, params: Dict[str, Any]) -> List[Trade]:
        base = market['id'] or ''
        if self._us_exchange_cache.get(base) is None:
            await self._call_us_quote(base, {})
        krx_code = self._us_exchange_cache.get(base, KBSEC_US_EXCHANGES[0])
        body = await self._call_tr(KBSEC_TR['TRADES_TIMELINE_US'], self.extend({
            'krx_cd': krx_code, 'is_cd': base, 'rcrd_c': kbsec_num(30 if limit is None else limit),
        }, params))
        trades: List[Trade] = []
        for row in pick_array(body):
            timestamp = kbsec_candle_timestamp(pick_str(row, 'kor_dt'), pick_str(row, 'kor_tm'))
            ccls_clsf = pick_str(row, 'ccls_clsf')
            trades.append(self.safe_trade({
                'info': row,
                'id': None,
                'order': None,
                'timestamp': timestamp,
                'datetime': self.iso8601(timestamp),
                'symbol': market['symbol'],
                'type': None,
                'side': 'buy' if ccls_clsf == '1' else 'sell' if ccls_clsf == '2' else None,
                'takerOrMaker': None,
                'price': pick_num(row, 'now_prc_p4'),
                'amount': pick_num(row, 'ccls_q'),
                'cost': None,
                'fee': None,
            }, market))
        return trades if since is None else [trade for trade in trades if (trade['timestamp'] or 0) >= since]

    # ============ 수수료 ============

    async def fetch_trading_fee(self, symbol: str, params: Optional[Dict[str, Any]] = None) -> TradingFeeInterface:
        """위탁수수료율의 추정이다. KB 에 수수료 조회 TR 이 없어 공시 요율의 근사를 돌려준다(`info['estimated']` 가 `True`).
        국내 매도(`params['side']` 가 `'sell'`)는 시행일별 증권거래세를 더한 실효율이다."""
        market = self.market(symbol)
        side = 'sell' if (params or {}).get('side') == 'sell' else 'buy'
        rate = kbsec_estimated_fee_rate('US' if self._is_us(market) else 'KR', side)
        return {'info': {'estimated': True, 'side': side}, 'symbol': market['symbol'], 'maker': rate, 'taker': rate, 'percentage': True,
                'tierBased': False}

    # ============ 휴장일 ============

    async def fetch_market_calendar(self, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """국내 휴장일을 날짜별 개장 여부로 돌려준다. 장운영상태(`SZQM0771`)가 주는 전영업일, 기준영업일, 익영업일을 열린 날로 보고, 그 사이의
        평일을 닫힌 날로 넓힌다. KB 는 이 세 날짜 밖은 알려 주지 않으므로 넓히는 범위가 앞뒤 며칠이다.
        세 증권사 공통 모양이다. `params['market']` 은 `'KR'`(기본)만 받고, `'US'` 는 요청 없이 `NotSupported` 다."""
        if self._calendar_market(params) == 'US':
            raise NotSupported(f'{self.id} fetchMarketCalendar() 는 국내 휴장일만 준다')
        body = await self._call_tr(KBSEC_TR['MARKET_STATUS'], self.omit(params or {}, 'market'))
        open_dates = [date for date in (pick_str(body, 'bfr_bsns_dt'), pick_str(body, 'std_bsnss_dt'), pick_str(body, 'next_biz_dt')) if date != '']
        return expand_business_days(open_dates)

    async def refresh_market_calendar(self) -> bool:
        """`fetch_market_calendar` 의 결과를 공용 휴장일 캘린더(`market_calendar`)에 넣는다. 장 시간 판정이 이 캘린더를 읽는다. 장 시간 판정을
        주문 밖에서 쓰면 시작할 때 한 번 직접 부른다. 6시간 안에 성공한 호출은 다시 하지 않는다.
        신선한 캘린더가 있으면 `True` 다. 자격증명이 없으면 부르지 않고 `False` 다. 호출에 실패해도 던지지 않는다."""
        if self.apiKey is None or self.secret is None:
            return False
        return await refresh_shared_market_calendar('KR', self.fetch_market_calendar, CALENDAR_TTL_MS)

    # ============ 주문 ============

    async def fetch_marketable_buy_price(self, symbol: str) -> float:
        """해외 시장가 매수를 대체하는 체결 가능 지정가. 매도호가(없으면 현재가)에 `options['marketableLimitBuffer']` 를 더해 센트 단위로 올린다.
        미국 주식 호가단위는 $1 이상 구간에서 $0.01 이라 4자리로 보내면 단위 위반이고, 올림이라 늘 호가 이상이다(내림하면 크로스가 안 돼 미체결로 남는다).
        호가를 못 구하면 던진다. 가격 없는 주문은 거부되고 KB 는 잘못된 호출 반복을 계정 제한 사유로 들므로 보내지 않는다."""
        try:
            ticker: Optional[Ticker] = await self.fetch_ticker(symbol)
        except Exception as err:
            logger.warning('[kbsec] 해외 시장가 매수 대체용 호가 조회 실패: symbol=%s err=%s', symbol, err)
            ticker = None
        ask = None if ticker is None else ticker.get('ask')
        last = None if ticker is None else ticker.get('last')
        # JavaScript 의 `ask || last` 와 같다. 매도호가가 없거나 0(또는 NaN)이면 현재가다.
        reference = ask if _js_truthy(ask) else last
        if reference is None or not math.isfinite(reference) or reference <= 0:
            raise ExchangeError('KB 해외 시장가 매수는 지정가 대체가 필요한데 호가를 조회하지 못했다')
        price = math.ceil(reference * (1 + self.options['marketableLimitBuffer']) * 100) / 100
        logger.info('[kbsec] 해외 시장가 매수 → 체결 가능 지정가 대체: symbol=%s ask=%s last=%s limitPrice=%s', symbol, ask, last, price)
        return price

    async def _session_block_reason(self, base: str, side: Optional[str]) -> Optional[str]:
        """주문 게이트. 판정은 공용 술어(`market_session_block_reason`)에 맡긴다. `side` 를 주면 `blockAuctionBuys` 의 동시호가 매수 차단도 건다."""
        block_auction_buys = await self.is_option_enabled('blockAuctionBuys') if side is not None else False
        return market_session_block_reason('kbsec', base, self.milliseconds(), master_data_of(self.options), side, block_auction_buys)

    def _merge_kbsec_order_params(self, method: str, request: Dict[str, Any], params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """주문·정정·취소 요청에 `params` 를 합친다. 주문 유형, 시장시간, 라우팅(`KBSEC_ORDER_OVERRIDABLE`)만 바꿀 수 있다."""
        return self._merge_order_params(method, request, params, KBSEC_ORDER_OVERRIDABLE)

    async def create_order(self, symbol: str, type: str, side: str, amount: float, price: Num = None,
                           params: Optional[Dict[str, Any]] = None) -> Order:
        """주문을 낸다. `type` 은 `limit`·`market`, `side` 는 `buy`·`sell` 이다.

        - 장 시간 밖이면 요청을 보내지 않고 `MarketClosed` 를 던진다. 국내는 판정 전에 휴장일 캘린더를 받는다(`refresh_market_calendar`).
        - 국내는 주 단위다. 수량은 내림하고(`8.87` 은 `8`), 1주 미만이면 `InvalidOrder` 다.
        - KB 해외는 시장가 매수를 받지 않는다. 매도호가에 버퍼를 더한 지정가(체결 가능 지정가, `fetch_marketable_buy_price`)로 바꿔 보낸다.
          지정가가 호가보다 높으면 체결은 호가에서 일어나므로 버퍼는 상한일 뿐 비용이 아니다. 호가를 못 구하면 보내지 않는다.
        - 접수 뒤에는 체결 조회로 체결가와 수량을 확정한다. 확정하지 못하면 `order['info']['fillConfirmed']` 가 `False` 이고 `filled` 는 비어 있다.
        - `params['fractional']` 이 참이면 소수점 주문이다(체결 확정을 하지 않는다). 국내 매수는 금액 기준이라 `params['cost']`(원화)가 필수다.
          없거나 1 미만이면 요청 없이 `InvalidOrder` 다. 매도는 수량 기준이고 `params['sellAll'] is True` 면 전량매도로 보낸다. 미국은 시장가 매도만
          받는다(`SKAM2201`, 수량 기준). 미국 소수점 매수는 `NotSupported` 이고 `create_market_buy_order_with_cost` 로 낸다.
        - `params['sor']` 는 국내 라우팅(`K` KRX, `N` NXT, `S` SOR)이다. 생략하면 `options['nxtRouting']` 을 따른다.
        - 조건 인자는 받지 않는다. `params` 에 `triggerPrice`·`stopPrice`·`stopLossPrice`·`takeProfitPrice`·`stopLoss`·`takeProfit` 가 있으면
          요청 없이 `NotSupported` 다. 스탑지정가는 `create_trigger_order` 로 낸다.

        시간 초과나 연결 끊김은 `OrderOutcomeUnknown` 이다. 다시 보내지 말고 `fetch_my_trades` 로 접수 여부를 확인한다.
        """
        params = {} if params is None else params
        amount, price = cast(float, fn.decimal_to_float(amount)), cast(Optional[float], fn.decimal_to_float(price))
        market = self.market(symbol)
        # 조건 주문 인자는 어떤 요청보다 먼저 거른다(세션 게이트의 휴장일 조회도 요청이다).
        for key in UNSUPPORTED_CONDITIONAL_PARAMS:
            if self.safe_value(params, key) is not None:
                raise NotSupported(f'{self.id} createOrder() does not support {key} (conditional orders): 조건 인자는 받지 않는다. '
                                   '스탑지정가는 createTriggerOrder() 로 낸다')
        self.check_order_arguments(market, type, side, amount, price, params)
        if type == 'limit':
            self._assert_krx_tick_aligned(market, price, 'createOrder')
        is_kr = not self._is_us(market)
        base = market['id'] or ''
        fractional = params.get('fractional') is True
        sor_override = self.safe_string(params, 'sor')
        extra = self.omit(params, ['fractional', 'sor', 'timeInForce', 'postOnly', 'reduceOnly', 'clientOrderId', 'cost'])
        # 미국 소수점 매도는 시장가(유사시장가)만 연다. 지정가를 조용히 시장가로 보내지 않는다.
        if fractional and not is_kr and type != 'market':
            raise NotSupported(f'{self.id} createOrder() 의 미국 소수점 주문은 시장가 매도만 지원한다 (type {type}): {symbol}')

        # 세션 게이트. 거래시간 밖 주문은 KB 로 보내지 않고 `MarketClosed` 로 막는다.
        if is_kr:
            await self.refresh_market_calendar()
        closed = await self._session_block_reason(base, side)
        if closed is not None:
            logger.info('[kbsec] 거래시간 외 주문 차단: symbol=%s side=%s reason=%s', symbol, side, closed)
            raise MarketClosed(closed)

        if fractional:
            return await self._create_fractional_order(market, side, amount, params)

        effective_price = price
        is_market = type == 'market'
        # 해외 시장가 매수는 KB 가 받지 않는다(`시장가주문은 매도만 가능합니다`, G474). 매도는 시장가로 나가므로 청산 경로는 그대로다.
        # 패시브 지정가(최우선 매수호가)로 걸지 않는다. 미체결로 남으면 매수 시점이 지나가 "주문은 나갔는데 안 산" 상태가 된다.
        if not is_kr and side == 'buy' and is_market:
            effective_price = await self.fetch_marketable_buy_price(symbol)
            is_market = False
        is_limit = not is_market

        # 증권사에 실제로 나가는 수량은 내림값이다. 이 값이 본문, 체결 조회, 반환값의 정본이다.
        submitted_qty = math.floor(amount)
        # 주 단위 주문은 1주 미만이면 수량이 0 으로 나가 거부된다(`주문수량을 확인하십시오`, 2329). 거부될 주문은 보내지 않는다.
        if submitted_qty < 1:
            raise InvalidOrder(f'{self.id} 1주 미만 주문 불가 (수량 {fn.js_string(amount)}). 미국 소수점 주문은 params.fractional 을 준다',
                               detail=KBSEC_ERROR_DETAIL['QUANTITY_INVALID'])

        if is_kr:
            tr_code = KBSEC_TR['BUY_KR'] if side == 'buy' else KBSEC_TR['SELL_KR']
            jb_clsf = KBSEC_ORDER_SIDE_KR['BUY'] if side == 'buy' else KBSEC_ORDER_SIDE_KR['SELL']

            async def send(sor: str) -> Dict[str, Any]:
                return await self._call_tr(tr_code, self._merge_kbsec_order_params('create_order', build_kr_order_body(
                    base, jb_clsf, amount=submitted_qty, price=effective_price, is_limit=is_limit, sor=sor), extra))

            # `nxtRouting` 옵션이 켜져 있으면 SOR 에 맡긴다(KRX·NXT 가운데 유리한 쪽). 꺼져 있으면 KRX 고정이다.
            # NXT 미상장 종목이라고 이미 확인했으면 왕복을 건너뛴다.
            want_sor = sor_override is None and await self.is_option_enabled('nxtRouting') and base not in self._nxt_ineligible
            first_sor = sor_override if sor_override is not None else KBSEC_SOR['SOR'] if want_sor else KBSEC_SOR['KRX']
            try:
                response = await send(first_sor)
                resend = False
            except ExchangeError as err:
                # NXT 미상장 종목(우선주 등)은 SOR 로 나가면 통째로 거부된다. 증권사가 사유와 조치를 그대로 알려 준다(`KRX로 주문해주세요`).
                # 업무 거부라 주문은 접수되지 않았고, 다시 보내도 중복 주문이 되지 않는다.
                if not want_sor or err.detail != KBSEC_ERROR_DETAIL['NXT_INELIGIBLE']:
                    raise
                resend = True
            if resend:
                # 한 번 확인한 종목은 인스턴스 수명 동안 기억해 다음 주문부터 KRX 로 바로 보낸다.
                self._nxt_ineligible.add(base)
                logger.warning('[kbsec] NXT 미상장 — KRX 로 재주문 (이후 이 종목은 KRX 직행): symbol=%s side=%s qty=%s', symbol, side, submitted_qty)
                response = await send(KBSEC_SOR['KRX'])
        else:
            response = await self._call_tr(KBSEC_TR['ORDER_US'], self._merge_kbsec_order_params('create_order', {
                'trd_dl_ccd': KBSEC_ORDER_SIDE_US['BUY'] if side == 'buy' else KBSEC_ORDER_SIDE_US['SELL'],
                'is_cd': base,
                'frgn_ordr_typ_cd': KBSEC_ORDER_TYPE_US['LIMIT'] if is_limit else KBSEC_ORDER_TYPE_US['MARKET'],
                # 국내와 같은 이유로 내림이다. `kbsec_num` 은 반올림이라 요청 수량보다 많이 살 수 있다.
                'frgn_ordr_q': kbsec_num(submitted_qty),
                'frgn_ordr_prc_p4': kbsec_num(0 if effective_price is None else effective_price, 4) if is_limit else '0',
            }, extra))
        order_id = pick_str(response, 'ordr_no', 'odno')
        logger.info('[kbsec] %s 주문 접수: symbol=%s side=%s amount=%s submittedQty=%s orderId=%s', '국내' if is_kr else '해외', symbol, side, amount,
                    submitted_qty, order_id)
        return await self._confirmed_order(order_id, market, side, 'limit' if is_limit else 'market', submitted_qty, effective_price, response)

    async def create_trigger_order(self, symbol: str, type: str, side: str, amount: float, price: Num = None, trigger_price: Num = None,
                                   params: Optional[Dict[str, Any]] = None) -> Order:
        """스탑지정가 주문을 낸다. 조건가격(`trigger_price`)에 닿으면 `price` 지정가 주문이 된다. 국내(`ordr_ccd='S0'`)와 해외
        (`frgn_ordr_typ_cd='C'`) 모두 지정가만 지원한다. 시장가 트리거(해외 명세의 `B`)는 실계좌로 확인하지 않아 쓰지 않는다.
        `price` 와 `trigger_price` 둘 다 필요하다. 장 시간 밖이면 `create_order` 와 같이 요청 없이 `MarketClosed` 다.
        국내는 `params` 를 본문에 싣지 않고, 해외는 본문에 합친다."""
        params = {} if params is None else params
        amount = cast(float, fn.decimal_to_float(amount))
        price, trigger_price = cast(Optional[float], fn.decimal_to_float(price)), cast(Optional[float], fn.decimal_to_float(trigger_price))
        if trigger_price is None:
            raise ArgumentsRequired(f'{self.id} createTriggerOrder() 는 triggerPrice 인자가 필요하다')
        if price is None:
            raise ArgumentsRequired(f'{self.id} createTriggerOrder() 는 price 인자가 필요하다(스탑지정가는 지정가만 지원한다)')
        market = self.market(symbol)
        base = market['id'] or ''
        is_kr = not self._is_us(market)
        self.check_order_arguments(market, 'limit', side, amount, price, params)
        self._assert_krx_tick_aligned(market, price, 'createTriggerOrder')
        self._assert_krx_tick_aligned(market, trigger_price, 'createTriggerOrder', 'triggerPrice')

        if is_kr:
            await self.refresh_market_calendar()
        closed = await self._session_block_reason(base, side)
        if closed is not None:
            logger.info('[kbsec] 거래시간 외 주문 차단: symbol=%s side=%s reason=%s', symbol, side, closed)
            raise MarketClosed(closed)

        submitted_qty = math.floor(amount)
        if submitted_qty < 1:
            raise InvalidOrder(f'{self.id} 1주 미만 주문 불가 (수량 {fn.js_string(amount)})', detail=KBSEC_ERROR_DETAIL['QUANTITY_INVALID'])

        if is_kr:
            tr_code = KBSEC_TR['BUY_KR'] if side == 'buy' else KBSEC_TR['SELL_KR']
            response = await self._call_tr(tr_code, build_kr_order_body(
                base, KBSEC_ORDER_SIDE_KR['BUY'] if side == 'buy' else KBSEC_ORDER_SIDE_KR['SELL'], amount=submitted_qty, price=price, is_limit=True,
                override={'ordr_ccd': KBSEC_ORDER_TYPE_KR['STOP_LIMIT'], 'stpd_prc': kbsec_num(trigger_price)}))
        else:
            response = await self._call_tr(KBSEC_TR['ORDER_US'], self.extend({
                'trd_dl_ccd': KBSEC_ORDER_SIDE_US['BUY'] if side == 'buy' else KBSEC_ORDER_SIDE_US['SELL'],
                'is_cd': base,
                'frgn_ordr_typ_cd': KBSEC_ORDER_TYPE_US['STOP_LIMIT'],
                'frgn_ordr_q': kbsec_num(submitted_qty),
                'frgn_ordr_prc_p4': kbsec_num(price, 4),
                'frgn_stp_prc_p4': kbsec_num(trigger_price, 4),
            }, params))
        order_id = pick_str(response, 'ordr_no', 'odno')
        logger.info('[kbsec] %s 스탑지정가 주문 접수: symbol=%s side=%s amount=%s submittedQty=%s price=%s triggerPrice=%s orderId=%s',
                    '국내' if is_kr else '해외', symbol, side, amount, submitted_qty, price, trigger_price, order_id)
        return await self._confirmed_order(order_id, market, side, 'limit', submitted_qty, price, response)

    async def _confirmed_order(self, order_id: str, market: MarketInterface, side: str, type: str, quantity: float, price: Optional[float],
                               response: Dict[str, Any]) -> Order:
        """접수된 주문의 실체결을 확정해 주문으로 만든다. 접수 응답에는 체결 정보가 없어 계좌 체결내역에서 주문번호로 찾는다.
        확정하지 못하면 `filled`·`average` 를 비워 둔다(주문 자체는 접수됐다). 값을 지어내지 않고 `info['fillConfirmed']` 를 `False` 로 둔다.

        확정 폴링이 전량 체결(종료 상태)을 보지 못하고 예산을 다 쓰면 `info['orderOpen']` 이 `True` 다. 주문이 증권사에 아직 열려 있을 수 있다는 뜻이고
        `filled` 가 일부여도 그렇다. 체결을 일부 확정했으면 `info['remainingQuantity']` 가 남은 수량이다. 확정하지 못했으면 남은 수량을 모르므로 비운다.
        전량 체결을 확인했으면 두 필드 모두 없다. 취소하거나 추적하는 것은 호출한 쪽이다."""
        is_kr = not self._is_us(market)
        fee_currency = 'KRW' if is_kr else 'USD'
        draft: Dict[str, Any] = {
            'id': None if order_id == NO_ORDER_ID else order_id,
            'timestamp': self.milliseconds(),
            'symbol': market['symbol'],
            'type': type,
            'side': side,
            'price': price,
            'amount': quantity,
            'status': 'open',
            'trades': [],
        }

        def unconfirmed() -> Order:
            return self.safe_order(self.extend(draft, {'info': self.extend(response, {'fillConfirmed': False, 'orderOpen': True})}), market)

        if order_id == NO_ORDER_ID:
            return unconfirmed()

        async def fetch_trades() -> List[Dict[str, Any]]:
            return cast(List[Dict[str, Any]], await self.fetch_my_trades(market['symbol']))

        # 국내만 드물고 긴 예산을 쓴다. 해외는 공용 기본값이다. `options['confirmBudget']` 이 있으면 둘 다 이긴다.
        budget = self.get_confirm_budget(self.options.get('domesticConfirmBudget') if is_kr else None)
        confirmation = await confirm_execution_detailed('[kbsec]', order_id, 'kbsec', trade_list_probe(fetch_trades, order_id, quantity, fee_currency),
                                                        budget=budget, requested_qty=quantity)
        matched = confirmation['snapshot']
        if matched is None:
            return unconfirmed()

        # 체결수량은 주문수량을 넘을 수 없다. 넘는다면 체결 행 해석이 틀린 것이다(같은 체결을 두 번 셌거나 연속 행을 엉뚱한 주문에 귀속시킨 경우).
        # 상한이 없으면 실제보다 많은 수량으로 포지션이 열린다.
        filled = min(matched['filled'], quantity)
        clamped = filled != matched['filled']
        if clamped:
            logger.warning('[kbsec] 체결수량이 주문수량을 초과해 상한으로 자름 — 체결 행 해석 대조 필요: orderId=%s symbol=%s reported=%s requested=%s',
                           order_id, market['symbol'], matched['filled'], quantity)

        # 자른 경우 체결금액도 같이 자른다. 수량과 금액이 어긋나면 평단이 틀어진다.
        def product(a: float, b: Num) -> float:
            return fn.js_number(Precise.string_mul(fn.number_to_string(a), fn.number_to_string(0 if b is None else b)) or 0)

        if clamped:
            cost = product(filled, matched['average'])
        else:
            cost = matched['amount'] if matched['amount'] is not None else product(matched['filled'], matched['average'])
        logger.info('[kbsec] 실체결 확정: orderId=%s symbol=%s side=%s requestedPrice=%s actualPrice=%s actualQty=%s deviationBps=%s',
                    order_id, market['symbol'], side, price, matched['average'], filled, fill_deviation_bps(price, matched['average']))
        return self.safe_order(self.extend(draft, {
            'status': 'closed' if filled >= quantity else 'open',
            'filled': filled,
            'remaining': max(0, quantity - filled),
            'average': matched['average'] if matched['average'] is not None else price,
            'cost': cost,
            'fee': {'cost': matched['fee'], 'currency': fee_currency if matched.get('feeCurrency') is None else matched['feeCurrency']}
            if matched['fee'] is not None else None,
            # 예산이 끝날 때까지 전량 체결을 보지 못했으면 남은 수량은 아직 증권사에 걸려 있을 수 있다(`orderOpen`, `remainingQuantity`).
            'info': self.extend(response, {'fillConfirmed': True}) if confirmation['settled']
            else self.extend(response, {'fillConfirmed': True, 'orderOpen': True, 'remainingQuantity': max(0, quantity - filled)}),
        }), market)

    async def create_market_buy_order_with_cost(self, symbol: str, cost: float, params: Optional[Dict[str, Any]] = None) -> Order:
        """미국 주식 시장가 매수를 금액으로 낸다. 소수점매도/매수주문(`SKAM2201`)을 금액 기준(`amt_q_clsf='0'`)으로 부른다.
        이 TR 은 `SKAM2101` 과 주문유형코드 값이 달라 시장가(`1`)가 없고 유사시장가(`E`)를 쓴다. 금액은 내림해 보낸다.
        체결 확정은 하지 않는다(다른 소수점 주문과 같다). `order['info']['fillConfirmed']` 는 늘 `False` 다.
        국내 종목은 요청 없이 `NotSupported`, 장 시간 밖이면 요청 없이 `MarketClosed` 다."""
        params = {} if params is None else params
        cost = cast(float, fn.decimal_to_float(cost))
        market = self.market(symbol)
        if not self._is_us(market):
            raise NotSupported(f'{self.id} createMarketBuyOrderWithCost() 는 미국 종목만 지원한다: {symbol}')
        if cost is None or not cost > 0:
            raise ArgumentsRequired(f'{self.id} createMarketBuyOrderWithCost() requires a cost argument above 0')

        closed = await self._session_block_reason(market['id'] or '', 'buy')
        if closed is not None:
            logger.info('[kbsec] 거래시간 외 주문 차단: symbol=%s cost=%s reason=%s', symbol, cost, closed)
            raise MarketClosed(closed)

        # 실제로 나가는 금액은 내림값이다(소수점 아래는 버린다). `ordr_amt` 가 소수 0자리 필드라 반올림하면 초과 주문이 나간다.
        submitted_cost = math.floor(cost)
        response = await self._call_tr(KBSEC_TR['FRAC_ORDER_US'], self.extend({
            'frgn_krx_ccd': 'US',
            'trd_dl_ccd': KBSEC_ORDER_SIDE_US['BUY'],
            'is_cd': market['id'],
            'amt_q_clsf': '0',  # 0 금액, 1 수량
            'tv_s_est_f': '',
            'frgn_ordr_typ_cd': 'E',  # 2 지정가, E 유사시장가
            'crncy_ccd': '1',  # 0 원화, 1 외화(USD)
            'ordr_amt': kbsec_num(submitted_cost),
            'dcml_ordr_q_p6': '',
            'frgn_ordr_prc_p4': '',
            'spclz_ordr_ccd': '33',  # 소수점매매주문(소수점매매-금액기준)
            'cpn_cd': '',
            'cutn_mtr_cnfr_f': '',
        }, params))
        order_id = pick_str(response, 'ordr_no', 'odno')
        logger.info('[kbsec] 금액 기준 시장가 매수: symbol=%s cost=%s submittedCost=%s orderId=%s', symbol, cost, submitted_cost, order_id)
        return self.safe_order({
            'id': None if order_id == NO_ORDER_ID else order_id,
            'timestamp': self.milliseconds(),
            'symbol': market['symbol'],
            'type': 'market',
            'side': 'buy',
            'cost': submitted_cost,
            'status': 'open',
            'trades': [],
            'info': self.extend(response, {'fillConfirmed': False, 'fractional': True}),
        }, market)

    async def _create_fractional_order(self, market: MarketInterface, side: str, amount: float, params: Dict[str, Any]) -> Order:
        """소수점 주문. 체결 확정은 하지 않는다. 국내는 아래와 같고, 미국은 **수량 기준 매도만** 받는다(`_create_overseas_fractional_sell`). 미국 매수는
        금액 기준이라 `create_market_buy_order_with_cost` 로 낸다.
        국내: KB 규격은 소수점주문기준구분코드(`dcml_ordr_std_ccd`, `1` 금액, `2` 수량)를 필수로 받는다. 비우면 `수량으로 구매는 불가능합니다`(J626)로 거절된다.

        - 매수는 금액 기준만 보낸다. `params['cost']`(원화)를 내림해 `ordr_amt` 로 보낸다. 없거나 유한한 양수가 아니거나 내림값이 1 미만이면 요청 없이 `InvalidOrder` 다.
          반환 주문은 수량을 모르므로 `amount` 가 비고 `cost` 에 보낸 금액이 든다.
        - 매도는 수량 기준이다. 수량은 `ordr_q_p6`(`_p6` 접미사가 소수 6자리를 뜻한다)로 보낸다. `params['sellAll'] is True` 면 전량매도(`tv_s_est_f: '1'`)다.
          `ordr_amt` 는 규격상 필수 표기지만 수량 기준 예시가 없어 빈 값을 유지한다. 실계좌 미검증.
        - 규격에 없어 확인하지 못한 것: `ordr_amt` 단위, 최소 주문 금액, 주문 가능 시간."""
        if self._is_us(market):
            if side == 'buy':
                raise NotSupported(f"{self.id} 미국 소수점 매수는 createOrder 가 아니라 createMarketBuyOrderWithCost(금액 기준)로 낸다: {market['symbol']}")
            return await self._create_overseas_fractional_sell(market, amount, params)
        if side == 'buy':
            cost = fn.safe_number(params, 'cost')
            submitted_cost = math.floor(cost) if cost is not None and math.isfinite(cost) else 0
            if submitted_cost < 1:
                raise InvalidOrder(f'{self.id} 국내 소수점 매수는 금액 기준이다. params.cost(원화, 1 이상)가 필요하다 (cost {cost})')
            response = await self._call_tr(KBSEC_TR['FRAC_BUY_KR'], {
                'is_cd': market['id'],
                'ordr_q_p6': '',
                'ordr_amt': kbsec_num(submitted_cost),
                'dcml_ordr_std_ccd': KBSEC_FRACTIONAL_STD['AMOUNT'],
            })
            order_id = pick_str(response, 'ordr_no', 'odno')
            logger.info('[kbsec] 소수점 주문(금액 기준): symbol=%s side=%s cost=%s submittedCost=%s orderId=%s', market['symbol'], side, cost, submitted_cost, order_id)
            return self.safe_order({
                'id': None if order_id == NO_ORDER_ID else order_id,
                'timestamp': self.milliseconds(),
                'symbol': market['symbol'],
                'type': 'market',
                'side': side,
                'cost': submitted_cost,
                'status': 'open',
                'trades': [],
                'info': self.extend(response, {'fillConfirmed': False, 'fractional': True}),
            }, market)
        sell_all = params.get('sellAll') is True
        response = await self._call_tr(KBSEC_TR['FRAC_SELL_KR'], {
            'is_cd': market['id'],
            'ordr_q_p6': kbsec_num(amount, 6),
            'ordr_amt': '',  # 규격상 필수 표기지만 수량 기준 예시가 없어 빈 값 유지. 실계좌 미검증.
            'dcml_ordr_std_ccd': KBSEC_FRACTIONAL_STD['QUANTITY'],
            'tv_s_est_f': '1' if sell_all else '0',  # 0 일부매도, 1 전량매도
        })
        order_id = pick_str(response, 'ordr_no', 'odno')
        logger.info('[kbsec] 소수점 주문: symbol=%s side=%s amount=%s sellAll=%s orderId=%s', market['symbol'], side, amount, sell_all, order_id)
        return self.safe_order({
            'id': None if order_id == NO_ORDER_ID else order_id,
            'timestamp': self.milliseconds(),
            'symbol': market['symbol'],
            'type': 'market',
            'side': side,
            'amount': amount,
            'status': 'open',
            'trades': [],
            'info': self.extend(response, {'fillConfirmed': False, 'fractional': True}),
        }, market)

    async def _create_overseas_fractional_sell(self, market: MarketInterface, amount: float, params: Dict[str, Any]) -> Order:
        """미국 소수점 시장가 매도(수량 기준). 소수점매도/매수주문(`SKAM2201`)을 수량 기준(`amt_q_clsf='1'`)으로 부른다. `create_order(symbol, 'market', 'sell',
        amount, None, {'fractional': True})` 가 부르고, 거래 시간 판정은 호출한 `create_order` 가 이미 했다(매수 `create_market_buy_order_with_cost` 와 같은 판정).
        국내 소수점 매도(`SSAM5762`)와 같은 모양이다. `params['sellAll'] is True` 면 전량매도(`tv_s_est_f: '1'`), 아니면 일부매도(`'0'`)다.
        반환 주문은 수량 기준이라 `amount` 가 있다. 체결 확정은 하지 않는다(`info['fillConfirmed']` 는 `False`).

        본문은 명세 설명을 따른다: 해외거래소 `US`, 매매구분 `01`(매도), 금액수량구분 `1`(수량), 해외주문유형 `E`(유사시장가), 통화 `1`(USD), 특화주문구분 `34`(수량기준).
        주문금액(`ordr_amt`)은 필수 표기지만 수량 기준 예시가 없어 국내 매도처럼 빈 값이다. **실계좌에서 확인하지 못했다.**

        소수점주문수량(`dcml_ordr_q_p6`)은 소수점 아래 6자리 문자열이다(`'0.143500'`, `'2.140000'`). 6자리 아래는 **버린다**(반올림이 아니다). 10^6 을 곱한 정수가 아니다.
        문자열 기준으로 버려 부동소수 오차가 자리를 바꾸지 않는다. **실계좌 접수는 확인하지 못했다.**
        국내 소수점 매도(`ordr_q_p6`)는 반올림이라 다르다. 버린 수량이 0 이고 `sellAll` 이 아니면 요청 없이 `InvalidOrder` 다(0 수량 주문을 보내지 않는다).
        반환 주문의 `amount` 는 실제로 보낸(버린) 수량이다. `params` 는 본문에 합치지 않는다.
        """
        sell_all = params.get('sellAll') is True
        quantity = decimal_to_precision(fn.number_to_string(amount), TRUNCATE, 6, DECIMAL_PLACES, PAD_WITH_ZERO)
        sent_amount = float(quantity)
        if not sell_all and not sent_amount > 0:
            raise InvalidOrder(f'{self.id} 미국 소수점 매도 수량 {fn.js_string(amount)} 은 소수점 6자리로 버리면 0 이다. 요청을 보내지 않았다',
                               detail=KBSEC_ERROR_DETAIL['QUANTITY_INVALID'])
        response = await self._call_tr(KBSEC_TR['FRAC_ORDER_US'], {
            'frgn_krx_ccd': 'US',
            'trd_dl_ccd': KBSEC_ORDER_SIDE_US['SELL'],
            'is_cd': market['id'],
            'amt_q_clsf': '1',  # 0 금액, 1 수량
            'tv_s_est_f': '1' if sell_all else '0',  # 0 일부매도, 1 전량매도
            'frgn_ordr_typ_cd': 'E',  # 2 지정가, E 유사시장가
            'crncy_ccd': '1',  # 0 원화, 1 외화(USD)
            'ordr_amt': '',  # 규격상 필수 표기지만 수량 기준 예시가 없어 빈 값 유지. 실계좌 미검증.
            'dcml_ordr_q_p6': quantity,
            'frgn_ordr_prc_p4': '',
            'spclz_ordr_ccd': '34',  # 소수점매매주문(소수점매매-수량기준)
            'cpn_cd': '',
            'cutn_mtr_cnfr_f': '',
        })
        order_id = pick_str(response, 'ordr_no', 'odno')
        logger.info('[kbsec] 미국 소수점 주문(수량 기준 매도): symbol=%s amount=%s sellAll=%s orderId=%s', market['symbol'], sent_amount, sell_all, order_id)
        return self.safe_order({
            'id': None if order_id == NO_ORDER_ID else order_id,
            'timestamp': self.milliseconds(),
            'symbol': market['symbol'],
            'type': 'market',
            'side': 'sell',
            'amount': sent_amount,
            'status': 'open',
            'trades': [],
            'info': self.extend(response, {'fillConfirmed': False, 'fractional': True}),
        }, market)

    async def edit_order(self, id: str, symbol: str, type: str, side: str, amount: Num = None, price: Num = None,
                         params: Optional[Dict[str, Any]] = None) -> Order:
        """정정주문. 취소 후 재접수보다 체결 순위를 덜 잃는다(원주문 시각 일부 승계).

        - 정정하면 주문번호가 바뀐다. 이후 취소는 새 번호(`order['id']`)로 한다. 옛 번호로 취소하면 주문이 살아남는다.
        - 국내는 원주문과 같은 라우팅으로 보낸다(SOR 주문을 KRX 로 정정하면 거부된다). 미체결 목록 행의 `sor_ordr_ccd` 가 정본이다.
        - `amount` 는 ccxt 와 같이 정정 뒤 주문의 총수량(체결분 포함)이다. 국내는 주면 미체결 목록으로 체결 수량과 잔량의 합과 대조하고, 같을 때만
          잔량 전부를 정정한다. 다르면 정정 요청 없이 `NotSupported` 다. 조회가 실패하면 던진다. 해외는 원주문의 체결 수량을 믿을 만한 조회로
          확인할 수 없어 `amount` 를 주면 요청 없이 `NotSupported` 다.
        - 국내 전부정정은 수량을 0 으로 보낸다. 잔량 일부만 새 가격으로 옮기는 일부정정은 `params['partial']` 이 `True` 일 때만 보내고
          (`crct_clsf: '1'`), 이때 `amount` 는 옮길 수량이다.
        - 해외 정정은 잔량 전부의 가격만 바꾼다(`SKAM2102` 에 수량 필드가 없다). 일부정정은 `NotSupported` 다.
        - `price` 가 필요하다. 빼면 요청 없이 `ArgumentsRequired` 다(빼고 보내면 단가 `0` 이 나간다).
        - 장 시간 밖이면 원주문 조회와 정정 요청을 보내지 않고 `MarketClosed` 다. `create_order` 와 같은 시간표이고, 정정은 신규 진입이 아니라서
          `blockAuctionBuys` 의 동시호가 매수 차단은 걸지 않는다.
        - `params` 는 취소처럼 본문에 합친다(`partial` 은 빼고). 라이브러리가 채운 필드를 다른 값으로 바꾸려 하면 `BadRequest` 이고, 조건 인자
          (`triggerPrice`, `stopPrice` 등)는 `create_order` 처럼 요청 없이 `NotSupported` 다.
        """
        params = {} if params is None else params
        amount, price = cast(Optional[float], fn.decimal_to_float(amount)), cast(Optional[float], fn.decimal_to_float(price))
        market = self.market(symbol)
        base = market['id'] or ''
        # 조건 인자는 어떤 요청보다 먼저 거른다. 본문에 합치면 조건 없이 가격만 바뀐다.
        for key in UNSUPPORTED_CONDITIONAL_PARAMS:
            if self.safe_value(params, key) is not None:
                raise NotSupported(f'{self.id} editOrder() does not support {key} (conditional orders): 조건 인자는 받지 않는다. 정정은 가격만 바꾼다')
        # 정정은 단가를 바꾸는 주문이다. 가격을 빼면 단가 '0' 이 나가므로 원주문 라우팅 조회를 포함해 어떤 요청보다 먼저 막는다.
        if price is None:
            raise ArgumentsRequired(f'{self.id} editOrder() requires a price argument')
        is_partial = params.get('partial') is True
        if is_partial and amount is None:
            raise ArgumentsRequired(f'{self.id} editOrder() 의 일부정정(params.partial)에는 옮길 수량 amount 가 필요하다')
        extra = self.omit(params, 'partial')
        if self._is_us(market):
            if is_partial:
                raise NotSupported(f'{self.id} editOrder() 의 일부정정(params.partial)은 해외 주문에서 지원하지 않는다(해외 정정은 가격만 바꾼다)')
            # 해외 원주문의 체결 수량은 체결내역과 체결현황을 맞춰 추정해야 한다. 체결 반영이 늦으면 잔량을 크게 잡으므로 amount 를 대조하지 않고 막는다.
            if amount is not None:
                raise NotSupported(f'{self.id} editOrder() 는 해외 주문의 amount 를 받지 않는다. 원주문의 체결 수량을 믿을 만한 조회로 확인할 수 없다. '
                                   'amount 를 빼면 잔량 전부의 가격만 정정하고, 수량을 바꾸려면 취소한 뒤 다시 주문한다')
            await self._assert_edit_session_open(symbol, base, False)
            response = await self._call_tr(KBSEC_TR['AMEND_CANCEL_US'], self._merge_kbsec_order_params('edit_order', {
                'is_cd': base,
                'orgn_ordr_no': id,
                # 해외 TR(SKAM2102)의 구분 필드는 `crct_cncl_clsf` 다(국내의 `crct_clsf` 가 아니다). 스펙 밖 키는 구분이 빈 값으로 나간다.
                'crct_cncl_clsf': '1',
                'frgn_ordr_prc_p4': kbsec_num(price, 4),
            }, extra))
            return self._edited_order(response, market, price, None)
        self._assert_krx_tick_aligned(market, price, 'editOrder')
        await self._assert_edit_session_open(symbol, base, True)
        if not is_partial and amount is not None:
            # 수량을 대조하므로 원주문 조회 실패를 발주 정책으로 덮지 않고 던진다.
            original = await self._find_open_order(id, symbol)
            assert_whole_remaining_edit(self.id, id, amount, original)
            sor = pick_str(original.get('info') or {}, 'sor_ordr_ccd') or await self._default_order_sor(symbol)
        else:
            sor = await self._resolve_order_sor(id, symbol)
        response = await self._call_tr(KBSEC_TR['AMEND_KR'], self._merge_kbsec_order_params('edit_order', build_kr_order_body(
            base, KBSEC_ORDER_SIDE_KR['AMEND'], amount=amount if is_partial else 0, price=price, sor=sor,
            override={'crct_clsf': '1' if is_partial else '2', 'orgn_ordr_no': id}), extra))
        new_id = pick_str(response, 'ordr_no', 'odno')
        logger.info('[kbsec] 정정주문 — 주문번호가 바뀌었다: orderId=%s newOrderId=%s symbol=%s price=%s sor=%s partial=%s', id, new_id, symbol, price, sor,
                    is_partial)
        # 일부정정은 옮긴 수량, 전부정정은 대조한 총수량을 싣는다. `amount` 없이 부른 전부정정의 수량은 이 응답으로 알 수 없어 싣지 않는다.
        return self._edited_order(response, market, price, amount)

    async def _assert_edit_session_open(self, symbol: str, ticker: str, is_kr: bool) -> None:
        """정정 게이트. `create_order` 와 같은 판정이고, 방향을 넘기지 않아 동시호가 매수 차단은 걸지 않는다. 국내는 휴장일 캘린더를 먼저 받는다."""
        if is_kr:
            await self.refresh_market_calendar()
        closed = await self._session_block_reason(ticker, None)
        if closed is not None:
            logger.info('[kbsec] 거래시간 외 정정 차단: symbol=%s reason=%s', symbol, closed)
            raise MarketClosed(closed)

    def _edited_order(self, response: Dict[str, Any], market: MarketInterface, price: Num, amount: Num) -> Order:
        id = pick_str(response, 'ordr_no', 'odno')
        return self.safe_order({
            'id': None if id == NO_ORDER_ID else id,
            'timestamp': self.milliseconds(),
            'symbol': market['symbol'],
            'type': 'limit',
            'price': price,
            'amount': amount,
            'status': 'open',
            'trades': [],
            'info': response,
        }, market)

    async def _resolve_order_sor(self, order_id: str, symbol: str) -> str:
        """원주문이 어느 라우팅으로 나갔는지. 정정과 취소에 그대로 싣는다. 미체결 목록 행의 `sor_ordr_ccd` 를 정본으로 본다.
        못 찾으면(이미 체결, 조회 실패) 발주 때와 같은 정책으로 되짚는다. 같은 인스턴스 안에서는 `nxtRouting` 옵션과 NXT 캐시가 그대로라 같은 값이 나온다."""
        try:
            found = next((order for order in await self.fetch_open_orders(symbol) if order.get('id') == order_id), None)
            sor = pick_str((found or {}).get('info') or {}, 'sor_ordr_ccd')
            if sor != '':
                return sor
        except Exception as err:
            logger.warning('[kbsec] 원주문 라우팅 조회 실패 — 발주 정책으로 폴백: orderId=%s symbol=%s err=%s', order_id, symbol, err)
        return await self._default_order_sor(symbol)

    async def _default_order_sor(self, symbol: str) -> str:
        """발주 때와 같은 라우팅 정책(`nxtRouting` 옵션과 NXT 미상장 캐시)."""
        if await self.is_option_enabled('nxtRouting') and kbsec_base_symbol(symbol) not in self._nxt_ineligible:
            return KBSEC_SOR['SOR']
        return KBSEC_SOR['KRX']

    async def _find_open_order(self, order_id: str, symbol: str) -> Order:
        """정정할 국내 원주문을 미체결 목록에서 찾는다. 조회가 실패하면 던지고, 목록에 없으면 `OrderNotFound` 다."""
        found = next((order for order in await self.fetch_open_orders(symbol) if order.get('id') == order_id), None)
        if found is None:
            raise OrderNotFound(f'{self.id} editOrder() 미체결 주문을 찾지 못했다: {order_id} ({symbol})')
        return found

    async def cancel_order(self, id: str, symbol: Str = None, params: Optional[Dict[str, Any]] = None) -> Order:
        """주문 취소(전부 취소). `symbol` 이 필요하다. 이미 체결되거나 취소된 주문은 KB 가 거부하므로 그 오류를 그대로 던진다. 호출하는 쪽이
        그것을 "이미 사라진 주문"으로 볼지 실패로 볼지 정한다. 국내는 원주문의 라우팅(`params['sor_ordr_ccd']`, 없으면 미체결 목록)을 싣는다.
        장 시간 게이트는 거치지 않는다. `params` 는 본문에 합친다."""
        params = {} if params is None else params
        if symbol is None:
            raise ArgumentsRequired(f'{self.id} cancelOrder() requires a symbol argument')
        market = self.market(symbol)
        if not self._is_us(market):
            # 원주문의 라우팅(SOR)을 싣는다. 정정과 같이 SOR 주문을 KRX 로 취소하면 거부될 수 있다.
            given_sor = self.safe_string(params, 'sor_ordr_ccd')
            sor = given_sor if given_sor is not None else await self._resolve_order_sor(id, symbol)
            response = await self._call_tr(KBSEC_TR['CANCEL_KR'], self._merge_kbsec_order_params('cancel_order', build_kr_order_body(
                market['id'] or '', KBSEC_ORDER_SIDE_KR['CANCEL'], sor=sor,
                override={'crct_clsf': '2', 'orgn_ordr_no': id}), params))  # 2 전부취소
        else:
            response = await self._call_tr(KBSEC_TR['AMEND_CANCEL_US'], self._merge_kbsec_order_params('cancel_order', {
                'is_cd': market['id'],
                'orgn_ordr_no': id,
                'crct_cncl_clsf': '2',
            }, params))
        logger.info('[kbsec] 주문 취소: orderId=%s symbol=%s', id, symbol)
        return self.safe_order({'id': id, 'symbol': market['symbol'], 'status': 'canceled', 'trades': [], 'info': response}, market)

    async def cancel_all_orders(self, symbol: Str = None, params: Optional[Dict[str, Any]] = None) -> List[Order]:
        """미체결 주문을 모두 취소한다(종목을 주면 그 종목만). 국내와 미국 미체결이 모두 대상이다(`fetch_open_orders`). 미국 일반 주문은 `cancel_order` 의 미국 경로(`SKAM2102`)로,
        미국 소수점 주문(`info['fractional'] is True`)은 `cancel_overseas_fractional_order`(`SKAM2202`)로 취소한다.
        `params['market']`(`'KR'`, `'US'`)으로 한쪽만 취소할 수 있다.

        **순서.** 심볼과 `params['market']` 이 없으면 국내 미체결을 먼저 조회해 모두 취소한 **뒤에** 미국 미체결을 조회한다. 해외 조회 실패가 국내 취소를 막지 않게 하려는 순서다.
        국내 미체결 조회가 실패하면 아무것도 취소하지 않고 던진다. 미국 조회가 영구 실패 코드(I446, H049)로 거절되면 국내 결과만 돌려준다(`fetch_open_orders` 와 같다).
        그 밖의 오류로 미국 조회가 던지면 국내 취소는 이미 끝난 상태에서 그 오류를 던진다. 던지기 전에 국내 취소 결과 요약(건수, 실패 건수)을 warn 로그로 남긴다.
        미국을 명시한 호출(미국 심볼, `params['market'] = 'US'`)은 영구 실패도 던진다.

        취소를 시도한 주문마다 미체결 조회로 받은 주문을 항목으로 돌려준다.
        취소된 항목은 `status: 'canceled'` 이고 취소 응답 원문이 `info['cancelResponse']` 에 있다. 실패한 항목은 `status: 'open'` 이고
        `info['cancelError']`(메시지)와 `info['cancelErrorDetail']`(오류의 `detail`)이 있다. 일부가 실패해도 던지지 않는다."""
        params = {} if params is None else params
        market = None if symbol is None else self.market(symbol)
        scope = self._open_orders_scope(market, params)
        tr = self.omit(params, 'market')
        results: List[Order] = []
        if scope['kr']:
            results.extend(await self._cancel_open_orders(await self._fetch_domestic_open_orders(market, tr)))
        if scope['us']:
            try:
                overseas = await self._fetch_us_open_orders_or_skip(market, params, tr)
            except Exception as err:
                if scope['kr']:
                    failed = len([order for order in results if order.get('status') == 'open'])
                    logger.warning('[kbsec] 국내 미체결 취소를 마친 뒤 미국 미체결 조회가 실패했다 — 국내 취소 결과 요약: attempted=%s canceled=%s failed=%s err=%s',
                                   len(results), len(results) - failed, failed, err)
                raise
            results.extend(await self._cancel_open_orders(overseas))
        return results

    async def _cancel_open_orders(self, open_orders: List[Order]) -> List[Order]:
        """미체결 주문을 하나씩 취소하고 주문마다 결과를 돌려준다. 실패는 던지지 않고 `info['cancelError']` 로 싣는다."""
        results: List[Order] = []
        for order in open_orders:
            try:
                if order.get('id') is None:
                    raise ArgumentsRequired(f'{self.id} cancelAllOrders() 미체결 행에 주문번호가 없어 취소하지 못했다')
                order_info = order.get('info') or {}
                if order_info.get('fractional') is True:
                    # 미국 소수점 주문은 일반 취소(SKAM2102)로 취소되지 않는다.
                    canceled = await self.cancel_overseas_fractional_order(cast(str, order['id']), cast(str, order.get('symbol')))
                else:
                    # 목록 행의 라우팅을 넘겨 주문마다 미체결 목록을 다시 조회하지 않는다.
                    sor = pick_str(order_info, 'sor_ordr_ccd')
                    canceled = await self.cancel_order(cast(str, order['id']), order.get('symbol'), {'sor_ordr_ccd': sor} if sor != '' else {})
                results.append(cast(Order, self.extend(order, {'status': 'canceled',
                                                               'info': self.extend(order.get('info'), {'cancelResponse': canceled.get('info')})})))
            except Exception as err:
                logger.warning('[kbsec] 주문 취소 실패: orderId=%s err=%s', order.get('id'), err)
                info = self.extend(order.get('info'), {'cancelError': str(err), 'cancelErrorDetail': getattr(err, 'detail', None)})
                results.append(cast(Order, self.extend(order, {'info': info})))
        return results

    async def cancel_fractional_order(self, order: Dict[str, Any], side: str, params: Optional[Dict[str, Any]] = None) -> Order:
        """국내 소수점 주문을 취소한다(`SSAM5764`). **실계좌에서 확인하지 못했다.** 통합 `cancel_order` 가 아니다. 통합 `cancel_order` 와 `cancel_all_orders` 는
        국내 소수점 주문을 취소하지 않는다(`cancel_all_orders` 는 미체결 조회 `SSQM2341` 의 온주 주문만 본다). 미국 소수점 주문은 `cancel_all_orders` 가 취소한다.

        `order` 는 `fetch_fractional_orders`(`SSQM5475`)가 돌려준 행이다. 그 행의 원문(`info`)에서 원주문 키를 읽는다 — 주문일자(`ordr_dt`),
        국내주식소수점매매업무구분코드(`dmstc_stk_dcml_trd_jb_ccd`), 주문회차(`ordr_sqc`), 수익증권종목코드(`bnf_is_cd`), 국내주식소수점주문일련번호
        (`dmstc_stk_dcml_ordr_sq`), 전량매도설정여부(`tv_s_est_f`). 종목코드(`is_cd`)는 행의 `is_cd`, 없으면 단축종목코드(`shrt_is_cd`)다.
        매매거래구분코드(`trd_dl_ccd`)는 행에 없어서 `side`(`buy` 는 `02`, `sell` 은 `01`)로 정한다. 행 대신 그 원문 사전을 줘도 된다. 행의 방향은 `side` 와
        대조하지 않는다(출력의 기타매매구분코드 `etc_trd_ccd` 는 값의 뜻이 명세에 없다). `side` 는 호출자가 행에서 확인해 정확히 줘야 한다.
        필수 키(주문일자, 주문회차, 수익증권종목코드, 주문일련번호, 종목코드, 전량매도설정여부)가 하나라도 비면 요청 없이 `ArgumentsRequired` 다.
        전량매도설정여부(`tv_s_est_f`)가 행에서 비어 오면 `side` 가 `buy` 일 때 `'0'`(일부매도)으로 보낸다(매수에는 전량매도가 없다). `sell` 이면 `params['tv_s_est_f']` 로
        줄 수 있고, 그것도 없으면 `ArgumentsRequired` 다.

        소수점주문기준구분코드(`dcml_ordr_std_ccd`)는 라이브러리가 값을 정하지 않고 비워 보낸다. `params['dcml_ordr_std_ccd']` 로 줄 수 있다. 주문 TR(SSAM5762/5763)에서는
        이 값을 비우면 J626 으로 거절된 실측이 있다. 취소에도 필요한지는 명세에 없다 — 거절되면 주문 때 쓴 값을 `params['dcml_ordr_std_ccd']` 로 준다.

        명세에 같은 이름이 두 번 나오는 입력(`dmstc_stk_dcml_trd_jb_ccd`, `ordr_sqc`)은 JSON 본문에 한 번만 보낸다(공식 콘솔 본문과 같다). 나머지 선택 입력은 비워 보낸다.
        `params` 는 라이브러리가 채운 키를 다른 값으로 덮을 수 없다(`BadRequest`).

        주문 경로다. 재시도하지 않고, 시간 초과나 연결 끊김은 `OrderOutcomeUnknown` 이다. 다시 보내지 말고 `fetch_fractional_orders` 로 확인한다.
        거래 시간 판정(`MarketClosed`)과 휴장일 캘린더 조회는 하지 않는다. 명세에 취소를 받는 시간대가 없고, `cancel_order` 와 `cancel_reserved_order` 에도 그런 제한이 없다.
        장 밖에도 취소 요청은 한 번 나가고 KB 가 거절하면 그 오류를 던진다.
        반환은 `status: 'canceled'` 인 통합 `Order` 이고 취소 응답 원문이 `info` 에 있다. `id` 는 원주문번호(`ordr_no`)다. 행에 없으면 비어 있다.
        """
        method = 'cancelFractionalOrder'
        params = {} if params is None else params
        if not isinstance(order, dict):
            raise ArgumentsRequired(f'{self.id} {method}() requires an order argument (fetchFractionalOrders 가 돌려준 행)')
        trade_code = self._kbsec_code(method, 'side', side, {'buy': '02', 'sell': '01'})
        info = order.get('info')
        source: Dict[str, Any] = info if isinstance(info, dict) else order
        is_cd = pick_str(source, 'is_cd') or kbsec_normalize_code(pick_str(source, 'shrt_is_cd'))
        original = {
            'ordr_dt': pick_str(source, 'ordr_dt'),
            'dmstc_stk_dcml_trd_jb_ccd': pick_str(source, 'dmstc_stk_dcml_trd_jb_ccd'),
            'ordr_sqc': pick_str(source, 'ordr_sqc'),
            'bnf_is_cd': pick_str(source, 'bnf_is_cd'),
            'dmstc_stk_dcml_ordr_sq': pick_str(source, 'dmstc_stk_dcml_ordr_sq'),
            'tv_s_est_f': pick_str(source, 'tv_s_est_f') or ('0' if side == 'buy' else pick_str(params, 'tv_s_est_f')),
        }
        missing = [key for key in ('ordr_dt', 'ordr_sqc', 'bnf_is_cd', 'dmstc_stk_dcml_ordr_sq', 'tv_s_est_f') if original[key] == '']
        if is_cd == '':
            missing.append('is_cd')
        if len(missing) > 0:
            raise ArgumentsRequired(f"{self.id} {method}() 원주문 행에 필수 키가 없다: {', '.join(missing)}")
        market = self.market(is_cd)
        if self._is_us(market):
            raise NotSupported(f'{self.id} {method}() 는 국내 소수점 주문만 취소한다: {is_cd}')

        response = await self._call_tr(KBSEC_TR['FRAC_CANCEL_KR'], self._merge_kbsec_order_params('cancel_fractional_order', self.extend({
            'is_cd': is_cd}, original, {'trd_dl_ccd': trade_code}), params))
        order_id = order.get('id')
        order_no = pick_str(source, 'ordr_no') or (order_id.strip() if isinstance(order_id, str) else '')
        logger.info('[kbsec] 국내 소수점 주문 취소 접수: symbol=%s orderNo=%s', market['symbol'], order_no)
        return self.safe_order({
            'id': None if order_no == '' else order_no, 'symbol': market['symbol'], 'side': side, 'status': 'canceled', 'trades': [], 'info': response,
        }, market)

    async def cancel_overseas_fractional_order(self, id: str, symbol: str, params: Optional[Dict[str, Any]] = None) -> Order:
        """미국 소수점 주문을 취소한다(`SKAM2202`). **실계좌에서 확인하지 못했다.** 이 TR 은 정정도 받지만 정정은 노출하지 않는다(취소만 가능하다고 명세에 적혀 있다).
        해외거래소구분(`frgn_krx_ccd`)은 설명의 `US`, 정정취소구분(`crct_cncl_clsf`)은 설명의 `2`(취소), 자동취소구분(`at_cncl_clsf`)은 설명의 `0`(고정값)이다.
        공식 예제는 뒤 둘을 `1` 로 보내지만 설명을 따랐다. 원주문번호(`orgn_ordr_no`)에 `id` 를 넣고 특화주문구분은 비워 보낸다.
        `symbol` 은 미국 종목인지 확인하는 데만 쓴다(국내 종목이면 요청 없이 `NotSupported`). 거래 시간 판정(`MarketClosed`)은 하지 않는다. 명세에 취소를 받는 시간대가 없고
        `cancel_order` 에도 그런 제한이 없다. 장 밖에도 취소 요청은 한 번 나간다. `params` 는 라이브러리가 채운 키를 다른 값으로 덮을 수 없다.

        주문 경로다. 재시도하지 않고, 시간 초과나 연결 끊김은 `OrderOutcomeUnknown` 이다. 반환은 `status: 'canceled'` 인 통합 `Order` 이고 `id` 는 원주문번호다.
        """
        method = 'cancelOverseasFractionalOrder'
        if id is None or fn.js_string(id).strip() == '':
            raise ArgumentsRequired(f'{self.id} {method}() requires an id argument')
        market = self.market(symbol)
        if not self._is_us(market):
            raise NotSupported(f'{self.id} {method}() 는 미국 종목만 지원한다: {symbol}')

        order_id = fn.js_string(id).strip()
        response = await self._call_tr(KBSEC_TR['FRAC_CANCEL_US'], self._merge_kbsec_order_params('cancel_overseas_fractional_order', {
            'frgn_krx_ccd': 'US',
            'crct_cncl_clsf': '2',  # 2 취소(취소만 가능)
            'orgn_ordr_no': order_id,
            'spclz_ordr_ccd': '',
            'at_cncl_clsf': '0',  # 0 고정값
        }, params))
        logger.info('[kbsec] 해외 소수점 주문 취소 접수: symbol=%s orderId=%s', symbol, id)
        return self.safe_order({'id': order_id, 'symbol': market['symbol'], 'status': 'canceled', 'trades': [], 'info': response}, market)

    # ============ 주문·체결 조회 ============

    def _is_permanent_fills_failure(self, err: BaseException) -> bool:
        """이 인스턴스에서 해외 체결 조회를 영구히 멈출 실패인가. 계정 상태를 뜻하는 코드(`KBSEC_PERMANENT_FAILURE_CODES`: I446, H049)만 해당한다.
        그 밖의 실패는 이번 확인만 실패로 둔다. 코드 없는 업무 오류, 조회일자 거절(2854), 페이지 상한 초과(`BadResponse`)도 영구가 아니다.
        보유 조회와 원마켓 증거금이 쓰는 `_is_permanent_failure` 와 달리 `ExchangeError` 전체를 영구로 보지 않는다. 확장 조회의 TR 래치도 쓴다."""
        return isinstance(err, ExchangeError) and err.broker_code is not None and err.broker_code.strip() in KBSEC_PERMANENT_FAILURE_CODES

    def _is_permanent_failure(self, err: BaseException) -> bool:
        """이 인스턴스에서 다시 불러도 답이 같은 영구 실패인가. KB 가 응답으로 거절한 업무 오류(권한 없음 I446, 미신청 H049 등)만 해당한다.
        연결 끊김, 시간 초과, 5xx, 토큰 차단기, 토큰 무효(I445, 재발급으로 풀린다)는 영구 실패가 아니다."""
        return isinstance(err, ExchangeError) and not (isinstance(err, AuthenticationError) and err.detail == KBSEC_ERROR_DETAIL['TOKEN_INVALID'])

    async def _collect_tr_pages(self, tr_code: str, request: Dict[str, Any], parse: Callable[[Dict[str, Any]], Any], max_pages: Optional[int] = None,
                                rows_of: Callable[[Dict[str, Any]], List[Dict[str, Any]]] = pick_array,
                                key_field: str = 'nxt_key', latch: bool = False) -> Dict[str, Any]:
        """다음키(`nxt_key`)가 있는 목록 TR 을 끝까지 읽어 `{'rows', 'truncated'}` 로 돌려준다. 첫 페이지만 보면 2페이지 이후 행이 빠진다.

        - 다음키가 빈 값이면 멈춘다(KB 는 마지막 페이지에 공백을 주고, `pick_str` 가 잘라 낸다).
        - 같은 다음키가 되풀이되면 그 페이지는 버리고 `truncated` 로 표시한다. 담으면 같은 행이 두 번 들어간다.
        - 페이지 상한은 `max_pages`(기본 `options['holdingsMaxPages']`)다. 상한에 걸리면 `truncated` 로 표시한다.
        - 호출하는 쪽이 `request` 에 넣은 다음키는 무시하고 처음부터 읽는다. 다음키 필드는 `key_field`(기본 `nxt_key`)다.
        - 행은 첫 배열에서 읽는다. 그리드가 둘 이상인 TR 은 `rows_of` 로 행 그리드를 고른다.

        조회 실패는 그대로 던진다(빈 목록으로 삼키지 않는다). `latch` 는 `_call_tr` 의 영구 실패 래치를 쓸지다.
        """
        page_limit: int = self.options['holdingsMaxPages'] if max_pages is None else max_pages
        base = self.omit(request, key_field)
        rows: List[Any] = []
        next_key = ''
        truncated = False
        for page in range(page_limit):
            # 연속구분(`cn_clsf`)을 받는 TR 은 둘째 페이지부터 `1`(연속)을 보낸다.
            continued = {'cn_clsf': KBSEC_CONT_NEXT} if next_key != '' and 'cn_clsf' in base else {}
            body = await self._call_tr(tr_code, self.extend(base, continued, {key_field: next_key}), latch)
            page_rows = [parse(row) for row in rows_of(body)]
            prev_key = next_key
            next_key = pick_str(body, key_field)
            if next_key != '' and next_key == prev_key:
                truncated = True
                break
            rows.extend(page_rows)
            if next_key == '':
                break
            if page == page_limit - 1:
                truncated = True
        return {'rows': rows, 'truncated': truncated}

    async def _call_on_business_date(self, call: Callable[[str], Awaitable[Any]], country: str = 'KR') -> Any:
        """조회일자를 KB 영업일로 맞춰 부른다. 주말·휴장일에는 조회 전체가 거부된다(`주문일자가 현재일자보다 큽니다`, 2854).

        주말은 `kbsec_business_date_kst` 가 되감는다. 남는 것은 표에 없는 공휴일이라, 2854 를 만나면 한 칸씩 더 되감아 다시 부른다
        (상한 `options['businessDateMaxBackoff']`). 처음 칸이 아닌 칸에서 성공하면 모르는 휴장일이라 WARN 을 남기고, 되감은 칸 수를 그날 하루 캐시한다.
        2854 가 아닌 오류는 그대로 던진다. 날짜와 무관한 실패를 날짜 탓으로 삼키지 않는다. 해외 조회(`US`)는 미국 현지 날짜로 되감는다.
        """
        today = et_ymd(self.milliseconds()) if country == 'US' else kst_ymd(self.milliseconds())
        if self._business_date_backoff[country]['day'] != today:
            self._business_date_backoff[country] = {'day': today, 'steps': 0}
        start_steps = self._business_date_backoff[country]['steps']
        last_err: Optional[BaseException] = None
        for steps in range(start_steps, self.options['businessDateMaxBackoff'] + 1):
            now = self.milliseconds()
            ordr_dt = kbsec_business_date_us_eastern(steps, now) if country == 'US' else kbsec_business_date_kst(steps, now)
            try:
                result = await call(ordr_dt)
            except ExchangeError as err:
                if err.detail != KBSEC_ERROR_DETAIL['FUTURE_QUERY_DATE']:
                    raise
                last_err = err
                continue
            # 새로 되감았을 때만 WARN 을 남긴다. 캐시가 맞은 경우는 조용히 지나간다.
            if steps != start_steps:
                logger.warning('[kbsec] 조회일자를 영업일보다 더 되감아 성공 — 미등록 휴장일로 보임: ordrDt=%s steps=%s country=%s', ordr_dt, steps, country)
                self._business_date_backoff[country] = {'day': today, 'steps': steps}
            return result
        # 한 칸도 부르지 않았다. 상한을 오늘 이미 되감은 칸 수보다 작게 줬을 때다.
        if last_err is None:
            raise BadRequest(f"{self.id} 조회일자를 영업일로 맞추지 못했다: options.businessDateMaxBackoff({self.options['businessDateMaxBackoff']})가 "
                             f'오늘 되감은 칸 수({start_steps})보다 작다')
        raise last_err

    async def _fetch_domestic_order_rows(self, ccls_clsf: str, market: Optional[MarketInterface], date: Str,
                                         params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """국내 주문·체결 목록(`SSQM2341`)의 행을 모든 페이지 읽는다. 날짜를 주지 않으면 가장 최근 영업일이다.
        목록이 페이지 상한(`holdingsMaxPages`)에서 잘리면 일부만 돌려주지 않고 던진다. 빠진 주문은 취소 누락이나 재주문으로 이어진다."""

        async def request(ordr_dt: str) -> Dict[str, Any]:
            return await self._collect_tr_pages(KBSEC_TR['TRADES_KR'], self.extend({
                'inq_clsf': KBSEC_INQ_STOCK,  # 주식
                'ccls_clsf': ccls_clsf,  # 구분 필드를 비우면 거부된다(`체결구분을 확인하십시오`, 8654)
                'ordr_dt': ordr_dt,
                'is_cd': '' if market is None else market['id'] or '',
                'cn_clsf': KBSEC_CONT_FIRST,
            }, params), lambda row: row)

        result = await request(date) if date is not None else await self._call_on_business_date(request)
        if result['truncated']:
            raise BadResponse(f"{self.id} 주문·체결 목록({KBSEC_TR['TRADES_KR']})이 페이지 상한(holdingsMaxPages)에서 잘렸다. 일부만 돌려주지 않는다")
        return result['rows']

    def _orders_from_rows(self, rows: List[Dict[str, Any]], market: Optional[MarketInterface], limit: Int) -> List[Order]:
        """주문·체결 목록 행을 주문 단위로 묶는다. 이 TR 은 한 행이 한 체결이고, 분할체결의 둘째 체결부터는 주문번호를 지운 연속 행으로 온다.
        헤더 행이 주문 하나를 열고 뒤따르는 연속 행의 체결을 그 주문에 더한다. 헤더 없이 온 연속 행은 귀속할 곳이 없어 버린다."""
        groups: List[Dict[str, Any]] = []
        for row in rows:
            fill = parse_kbsec_domestic_fill_row(row)
            if not fill['continuation']:
                groups.append({'header': row, 'filled': fill['filledQty'], 'cost': fill['cost']})
            elif groups:
                groups[-1]['filled'] += fill['filledQty']
                groups[-1]['cost'] += fill['cost']
        orders = [self._parse_order_group(group['header'], group['filled'], group['cost'], market) for group in groups]
        matched = orders if market is None else [order for order in orders if order['symbol'] == market['symbol']]
        return matched if limit is None else matched[:limit]

    async def fetch_open_orders(self, symbol: Str = None, since: Int = None, limit: Int = None,
                                params: Optional[Dict[str, Any]] = None) -> List[Order]:
        """미체결 주문. 국내는 계좌별주문체결조회(`SSQM2341`)에서 체결구분 `미체결` 로 뽑는다. 이 TR 은 미체결이 0건이면 플래그 `B` 와 1861 로 주는데,
        그것은 빈 결과로 받는다. 미국은 해외 체결현황(`SPQM2204`)을 체결구분 `2`(미체결)로, 거래구분을 일반(`1`)과 소수점(`2`)으로 두 번 불러 `open` 주문으로 돌려준다
        (이유와 판정은 `_fetch_overseas_open_orders`). 소수점 주문은 `info['fractional'] is True` 다.
        모든 페이지를 읽고, 국내는 분할체결 행을 주문 단위로 묶는다.

        - `symbol` 이 미국 종목이면 미국만, 국내 종목이면 국내만 조회한다. 없으면 국내와 미국을 합쳐 돌려준다(국내 먼저).
        - `params['market']` 이 `'KR'` 이면 국내만, `'US'` 이면 미국만 조회한다(대소문자 무관). 이 키는 TR 로 보내지 않는다. 그 밖의 값이나 `symbol` 의 시장과 어긋나는 값은
          요청 없이 `BadRequest` 다. 나머지 `params` 는 부르는 TR 본문에 합친다. TR 마다 다른 키는 `params['market']` 으로 한쪽만 불러 보낸다.
        - **해외 조회가 실패하면 전체가 실패한다**(국내 결과만 돌려주지 않는다). 국내만 필요하면 `params['market'] = 'KR'` 을 준다. 예외가 하나 있다. 심볼도 `params['market']` 도 없이
          불렀는데 미국 조회가 영구 실패 코드(I446 권한 없음, H049 미신청)로 거절되면(래치된 재발 포함) 던지지 않고 국내 결과만 돌려주고, 인스턴스당 한 번 warn 로그를 남긴다
          (해외 권한이 없는 계좌에는 미국 미체결이 있을 수 없다). 미국을 명시한 호출(미국 심볼, `params['market'] = 'US'`)과 영구 실패가 아닌 오류는 던진다. 해외 연속조회가 페이지 상한
          (`holdingsMaxPages`)에서 잘려도 일부만 돌려주지 않고 `BadResponse` 다. 해외 "자료 없음"(1861, 2149)은 빈 결과다(전역 규칙).
        - 미국 조회 기간은 `fetch_order` 의 미국 경로와 같이 최근 사흘이다(미국 현지 일자, `fetch_overseas_order_status`). 그보다 오래된 미체결은 이 조회에 나오지 않는다.
          미국 소수점 주문은 `cancel_order` 가 취소하지 못하므로 `cancel_all_orders` 가 `info['fractional'] is True` 인 주문을 `cancel_overseas_fractional_order` 로 보낸다.
        - 미국 심볼로 불렀을 때 단축종목코드가 빈 미체결 행이 있으면 요청한 종목인지 알 수 없어 `BadResponse` 다.
        - 미국 주문의 `timestamp` 는 채우지 않는다. 주문시간(`ordr_tm`)의 시간대가 명세에 없다. 원문은 `info` 에 있다.

        `since` 는 적용하지 않는다. 명세에는 행마다 주문일자(`ordr_dt`)와 주문시간(`ordr_tm`)이 있지만 실응답에 오는지 확인하지 못했고, 오지 않거나 형식이 다르면
        `timestamp` 가 비는데 기본 필터는 `timestamp` 가 없는 항목을 전부 버린다. 미체결은 빠지면 위험한 목록이라 시각을 모르는 항목을 거르지 않고 전부 돌려준다.
        `symbol` 과 `limit` 은 그대로 적용한다(`limit` 은 합친 목록에 건다).
        """
        params = {} if params is None else params
        market = None if symbol is None else self.market(symbol)
        scope = self._open_orders_scope(market, params)
        tr = self.omit(params, 'market')
        domestic = await self._fetch_domestic_open_orders(market, tr) if scope['kr'] else []
        overseas = await self._fetch_us_open_orders_or_skip(market, params, tr) if scope['us'] else []
        orders = domestic + overseas
        return orders if limit is None else orders[:limit]

    async def _fetch_domestic_open_orders(self, market: Optional[MarketInterface], tr: Dict[str, Any]) -> List[Order]:
        """국내 미체결(`SSQM2341`, 체결구분 미체결)을 주문 단위로 묶어 돌려준다."""
        return self._orders_from_rows(await self._fetch_domestic_order_rows(KBSEC_CCLS_PENDING, market, None, tr), market, None)

    async def _fetch_us_open_orders_or_skip(self, market: Optional[MarketInterface], params: Dict[str, Any], tr: Dict[str, Any]) -> List[Order]:
        """미국 미체결을 부른다. 심볼도 `params['market']` 도 없는(어느 시장인지 정하지 않은) 호출에서 영구 실패 코드(`_is_permanent_fills_failure`: I446, H049)로 거절되면
        던지지 않고 빈 목록이다. 해외 권한이 없는 계좌에는 미국 미체결이 있을 수 없어서다. 이때 인스턴스당 한 번만 warn 로그를 남긴다.
        미국을 명시한 호출(미국 심볼, `params['market'] = 'US'`)과 영구 실패가 아닌 오류는 그대로 던진다."""
        try:
            return await self._fetch_overseas_open_orders(market, tr)
        except Exception as err:
            unspecified = market is None and self.safe_string(params, 'market') is None
            if not unspecified or not self._is_permanent_fills_failure(err):
                raise
            if not self._us_open_orders_skip_logged:
                self._us_open_orders_skip_logged = True
                logger.warning('[kbsec] 미국 미체결 조회가 계정 상태(권한 없음·미신청)로 거절돼 국내 결과만 돌려준다 — 이 인스턴스는 미국 미체결을 다시 묻지 않는다: err=%s', err)
            return []

    def _open_orders_scope(self, market: Optional[MarketInterface], params: Dict[str, Any]) -> Dict[str, bool]:
        """`fetch_open_orders` 가 어느 시장을 부를지. `params['market']` 과 `symbol` 의 시장이 어긋나면 요청 없이 `BadRequest` 다."""
        requested = self.safe_string(params, 'market')
        wanted = None if requested is None else requested.upper()
        if wanted is not None and wanted != 'KR' and wanted != 'US':
            raise BadRequest(f"{self.id} fetchOpenOrders() 의 params.market 은 'KR' 이나 'US' 다: {requested}")
        symbol_side = None if market is None else 'US' if self._is_us(market) else 'KR'
        if symbol_side is not None and wanted is not None and wanted != symbol_side:
            raise BadRequest(f"{self.id} fetchOpenOrders() 의 params.market({wanted}) 이 symbol({None if market is None else market['symbol']}) 의 시장과 다르다")
        only = symbol_side if symbol_side is not None else wanted
        return {'kr': only is None or only == 'KR', 'us': only is None or only == 'US'}

    async def _fetch_overseas_open_orders(self, market: Optional[MarketInterface], params: Dict[str, Any]) -> List[Order]:
        """미국 미체결 주문. 해외 체결현황(`SPQM2204`)을 체결구분 `2`(미체결)로 부르고 `open` 주문으로 옮긴다.

        **거래구분(`dl_clsf`) `1`(일반거래)과 `2`(소수점거래)로 두 번 부른다.** 명세는 입력 거래구분만 일반과 소수점을 가른다(0 전체, 1 일반, 2 소수점). 출력의 소수점 여부
        필드(`dcml_dl_f`)는 값의 뜻이 명세에 없어 쓰지 않는다. 입력으로 가르면 어느 행이 소수점 주문인지 정해지고, 소수점 행은 `info['fractional'] = True` 를 달아
        `cancel_all_orders` 가 소수점 취소 TR(`SKAM2202`)로 보낼 수 있다(일반 취소 `SKAM2102` 는 소수점 주문을 취소하지 못한다). 일반 행은 `info['fractional'] = False` 다.

        - 일반 행은 미체결수량(`nccls_q_p6`)이 0 보다 큰 것만 `open` 이다.
        - 소수점 행도 잔량이 0 보다 크면 `open` 이다. 잔량이 0 이어도 주문수량이 0 이고 외화주문금액(`fcrncy_ordr_amt`)이 0 보다 크면(금액 기준 주문) `open` 으로 남기고
          `cost` 에 그 금액을 싣는다. 체결구분 2(미체결)로 조회한 결과이기 때문이다.

        기간은 `fetch_order` 의 미국 경로와 같은 최근 사흘이다. 연속조회는 `fetch_overseas_order_status` 가 끝까지 따라가고, 상한에서 잘리면 일부만 돌려주지 않고 던진다.
        종목(`market`)을 주면 단축종목코드(`shrt_is_cd`)가 그 티커인 행만 남긴다(SPQM2204 입력에 티커가 없다). 이때 미체결 행의 단축종목코드가 비어 있으면
        그 행이 요청한 종목인지 알 수 없다. 빈 목록으로 "미체결 없음"이라 답하면 중복 주문이 나므로 `BadResponse` 를 던진다. 종목 없이 부르면 그런 행을 `symbol` 없이 돌려준다.
        취소에 필요한 값은 `id`(주문번호 `ordr_no`)와 `symbol`(단축종목코드 `shrt_is_cd` 의 티커)이다. 티커가 비어 오는 행은 `symbol` 이 비어 취소할 수 없다."""
        lookback_ms = 3 * 24 * 60 * 60 * 1000
        since = self.milliseconds() - lookback_ms
        orders: List[Order] = []
        for fractional in (False, True):
            result = await self.fetch_overseas_order_status(since, self.extend(params, {'ccls_clsf': '2', 'dl_clsf': '2' if fractional else '1'}))
            if result['truncated']:
                raise BadResponse(f"{self.id} 해외 체결현황({KBSEC_TR['ORDER_STATUS_US']})이 페이지 상한(holdingsMaxPages)에서 잘렸다. 일부만 돌려주지 않는다")
            for row in result['rows']:
                order_amount = pick_num(row['info'], 'fcrncy_ordr_amt') if fractional else 0
                amount_based = fractional and not row['remainingQuantity'] > 0 and row['quantity'] == 0 and order_amount > 0
                if not row['remainingQuantity'] > 0 and not amount_based:
                    continue
                ticker = '' if row['shortCode'] == '' else self.market(row['shortCode'])['id'] or ''
                if market is not None and ticker == '':
                    raise BadResponse(f"{self.id} 미국 미체결 행({row['id']})의 단축종목코드가 비어 {market['symbol']} 의 주문인지 알 수 없다. 빈 목록으로 답하지 않는다")
                if market is not None and ticker != market['id']:
                    continue
                row_market = market if ticker == '' else self.market(ticker)
                order_type = pick_str(row['info'], 'frgn_ordr_typ_cd')
                has_fill = row['filledQuantity'] > 0 and row['filledPrice'] > 0
                orders.append(self.safe_order({
                    'info': self.extend(row['info'], {'fractional': fractional}),
                    'id': None if row['id'] == '' else row['id'],
                    'symbol': None if row_market is None else row_market['symbol'],
                    'type': 'limit' if order_type == KBSEC_ORDER_TYPE_US['LIMIT'] else 'market' if order_type == KBSEC_ORDER_TYPE_US['MARKET'] else None,
                    'side': row['side'],
                    'status': 'open',
                    'price': row['price'] if row['price'] > 0 else None,
                    'amount': None if amount_based else row['quantity'],
                    'filled': row['filledQuantity'],
                    'remaining': None if amount_based else row['remainingQuantity'],
                    'cost': order_amount if amount_based else row['filledQuantity'] * row['filledPrice'] if has_fill else 0,
                    'average': row['filledPrice'] if has_fill else None,
                    'trades': [],
                }, row_market))
        return orders

    async def fetch_orders(self, symbol: Str = None, since: Int = None, limit: Int = None,
                           params: Optional[Dict[str, Any]] = None) -> List[Order]:
        """국내 전체 주문(체결+미체결+취소). 계좌별주문체결조회(`SSQM2341`)에서 체결구분 전체로 뽑아 주문 단위로 묶는다. 해외는 지원하지 않는다.

        `since` 는 적용하지 않는다. 행의 주문 시각(`ordr_dt`, `ordr_tm`)이 오지 않거나 형식이 다르면 `timestamp` 가 비고, `since` 를 그대로 넘기면 기본 필터가 그 주문을 전부 버린다(`fetch_open_orders` 와 같은 이유).
        `params['date']`(`YYYYMMDD`)를 주면 그 영업일을 조회한다.
        """
        params = {} if params is None else params
        market = None if symbol is None else self.market(symbol)
        if market is not None and self._is_us(market):
            raise NotSupported(f'{self.id} fetchOrders() 는 국내 종목만 지원한다')
        rows = await self._fetch_domestic_order_rows(KBSEC_CCLS_ALL, market, self.safe_string(params, 'date'), self.omit(params, 'date'))
        return self._orders_from_rows(rows, market, limit)

    async def fetch_closed_orders(self, symbol: Str = None, since: Int = None, limit: Int = None,
                                  params: Optional[Dict[str, Any]] = None) -> List[Order]:
        """국내 종료 주문(전량 체결, 취소). 전체 주문(`fetch_orders`)에서 `open` 이 아닌 주문만 돌려준다. 체결 내역 자체(행 단위 단가·수량)는
        `fetch_my_trades` 로 본다. 해외는 지원하지 않는다. `since` 를 적용하지 않는 이유는 `fetch_orders` 와 같다."""
        orders = await self.fetch_orders(symbol, None, None, params)
        closed = [order for order in orders if order['status'] != 'open']
        return closed if limit is None else closed[:limit]

    async def fetch_canceled_orders(self, symbol: Str = None, since: Int = None, limit: Int = None,
                                    params: Optional[Dict[str, Any]] = None) -> List[Order]:
        """국내 취소 주문. 전체 주문(`fetch_orders`)에서 `canceled` 인 주문만 돌려준다. 남은 수량 없이 덜 체결된 주문이 `canceled` 라
        일부 체결 뒤 취소한 주문도 여기에 든다. `limit` 은 거른 뒤에 적용한다. 해외는 지원하지 않는다. `since` 를 적용하지 않는 이유는 `fetch_orders` 와 같다."""
        orders = await self.fetch_orders(symbol, None, None, params)
        canceled = [order for order in orders if order['status'] == 'canceled']
        return canceled if limit is None else canceled[:limit]

    def parse_order(self, order: Dict[str, Any], market: Market = None) -> Order:
        """국내 주문·체결 목록(`SSQM2341`)의 행 하나를 주문으로 옮긴다. 분할체결 연속 행을 묶은 주문은 `fetch_orders` 가 만든다."""
        fill = parse_kbsec_domestic_fill_row(order)
        return self._parse_order_group(order, fill['filledQty'], fill['cost'], market)

    def _parse_order_group(self, header: Dict[str, Any], filled: float, cost: float, market: Market) -> Order:
        """헤더 행과 그 주문의 체결 합계로 주문을 만든다. 필드 이름은 `kbsec_fill_row` 가 정본이다.
        `timestamp` 는 행의 `ordr_dt`(8자리 숫자)와 `ordr_tm`(6자리 숫자, 올바른 시각)이 둘 다 있을 때만 한국 시각으로 채운다. 명세에는 두 필드가 있으나 실응답에
        오는지 실계좌로 확인하지 못했다. 하나라도 형식이 다르거나 없으면 비운다.
        상태는 미체결수량(`nccls_q`)으로 정한다. 남았으면 `open`, 전량 체결이면 `closed`, 남지 않았는데 덜 체결됐으면 `canceled`(전부나 일부 취소)다.
        미체결수량 필드가 없으면 취소를 가릴 수 없어 체결 수량만 본다."""
        fill = parse_kbsec_domestic_fill_row(header)
        quantity = fill['orderQty']
        knows_unfilled = 'nccls_q' in header
        remaining = fill['unfilledQty'] if knows_unfilled else max(0, quantity - filled)
        fully_filled = quantity > 0 and filled >= quantity
        status = 'closed' if fully_filled else 'open' if remaining > 0 or not knows_unfilled else 'canceled'
        # `A005930` 을 그대로 두면 심볼 필터가 맞지 않고 취소가 해외 TR 로 잘못 넘어간다. 종목코드를 정규화해 심볼로 옮긴다.
        symbol = self.market(fill['symbol'])['symbol'] if fill['symbol'] != '' else None if market is None else market['symbol']
        # 주문 시각은 주문일자(`ordr_dt`, 8자리 숫자)와 주문시간(`ordr_tm`, 6자리 숫자)이 둘 다 형식에 맞을 때만 채운다. 하나라도 아니면 비운다(자정으로 채우지 않는다).
        stamp = self.ms_stamp(kbsec_strict_kst_timestamp(pick_str(header, 'ordr_dt'), pick_str(header, 'ordr_tm')))
        return self.safe_order({
            'info': header,
            'id': None if fill['orderId'] == '' else fill['orderId'],
            'timestamp': stamp['timestamp'],
            'datetime': stamp['datetime'],
            'symbol': symbol,
            'type': 'market' if pick_str(header, 'ordr_ccd') == KBSEC_ORDER_TYPE_KR['MARKET'] else 'limit',
            'side': fill['side'],
            'status': status,
            'price': pick_num(header, 'ordr_uprc'),
            'amount': quantity,
            'filled': filled,
            'remaining': 0 if fully_filled else remaining,
            'cost': cost,
            'average': cost / filled if filled > 0 and cost > 0 else None,
            'trades': [],
        }, market)

    async def fetch_order(self, id: str, symbol: Str = None, params: Optional[Dict[str, Any]] = None) -> Order:
        """주문 한 건. 국내는 체결내역과 같은 날의 전체 주문 목록(`SSQM2341` 체결구분 0)에서 주문을 찾아 `fetch_orders` 와 같은 규칙으로
        상태를 정한다. 미체결수량이 남았으면 `open`, 전량 체결이면 `closed`, 남지 않았는데 덜 체결됐으면 `canceled` 다. 체결수량과 금액은 체결내역의 합이다.
        미국은 체결내역과 해외 체결현황(`SPQM2204`, 최근 사흘)을 함께 보고 잔량으로 상태를 정한다. 어디에도 없을 때만 `OrderNotFound` 다.

        `params['date']`(`YYYYMMDD`)를 주면 그날의 체결내역을 조회하고 실패를 던진다(국내는 한국 날짜, 미국은 미국 현지 날짜). 국내는 주문 목록도 그날을 조회한다.
        생략하면 가장 최근 영업일이다. 지난 날짜의 목록에 그날 끝까지 남은 미체결수량이 오는지는 실계좌로 확인하지 못했다. 온다면 그 주문은 `open` 이다.
        """
        params = {} if params is None else params
        if symbol is None:
            raise ArgumentsRequired(f'{self.id} fetchOrder() requires a symbol argument')
        market = self.market(symbol)
        trades = [trade for trade in await self.fetch_my_trades(symbol, None, None, params) if trade['order'] == id]

        # 체결 행의 수량과 금액은 문자열로 더한다. 부동소수로 더하면 잡음이 남는다.
        def total(values: List[Any]) -> float:
            acc = '0'
            for value in values:
                acc = Precise.string_add(acc, self.number_to_string(0 if value is None else value))
            return fn.js_number(acc)

        filled = total([trade['amount'] for trade in trades])
        cost = total([trade['cost'] for trade in trades])
        trade_info = [trade['info'] for trade in trades]
        if self._is_us(market):
            return await self._overseas_order_of(id, market, trades, filled, cost)
        # 주문 목록도 체결내역과 같은 날을 조회한다. 다른 날의 목록에서 같은 주문번호를 찾으면 다른 주문을 합친다.
        rows = await self._fetch_domestic_order_rows(KBSEC_CCLS_ALL, market, self.safe_string(params, 'date'))
        order = next((row for row in self._orders_from_rows(rows, market, None) if row['id'] == id), None)
        if order is None and len(trades) == 0:
            raise OrderNotFound(f'{self.id} fetchOrder() {symbol} 주문 {id} 을 체결내역과 주문 목록에서 찾지 못했다')
        if order is None:
            return self.safe_order({
                'id': id, 'symbol': market['symbol'], 'status': 'closed', 'side': trades[0]['side'], 'filled': filled, 'cost': cost,
                'average': cost / filled if filled > 0 else None, 'trades': [], 'info': {'trades': trade_info},
            }, market)
        # 상태와 잔량은 목록의 헤더 행(`_parse_order_group`)으로 정해 `fetch_orders` 와 같게 둔다. 체결수량과 금액은 이 주문의 체결내역 합계가 정본이다.
        return self.safe_order(self.extend(order, {
            'filled': filled, 'cost': cost, 'average': cost / filled if filled > 0 else None, 'trades': [],
        }), market)

    async def _overseas_order_of(self, id: str, market: MarketInterface, trades: List[Trade], filled: float, cost: float) -> Order:
        """미국 주문 한 건. 체결내역에 없어도 해외 체결현황에 있으면 미체결이나 취소로 돌려준다. 둘 다 없을 때만 `OrderNotFound` 다."""
        lookback_ms = 3 * 24 * 60 * 60 * 1000
        rows = (await self.fetch_overseas_order_status(self.milliseconds() - lookback_ms))['rows']
        status = next((row for row in rows if row['id'] == id), None)
        if status is None and len(trades) == 0:
            raise OrderNotFound(f"{self.id} fetchOrder() {market['symbol']} 주문 {id} 을 체결내역과 해외 체결현황에서 찾지 못했다")
        trade_info = [trade['info'] for trade in trades]
        if status is None:
            return self.safe_order({
                'id': id, 'symbol': market['symbol'], 'status': 'closed', 'side': trades[0]['side'], 'filled': filled, 'cost': cost,
                'average': cost / filled if filled > 0 else None, 'trades': [], 'info': {'trades': trade_info},
            }, market)
        # 체결내역이 비었으면(조회 날짜가 다른 경우) 체결현황의 체결수량과 체결가를 쓴다.
        total_filled = filled if trades else status['filledQuantity']
        total_cost = cost if trades else status['filledQuantity'] * status['filledPrice']
        amount = status['quantity']
        remaining = status['remainingQuantity']
        order_status = ('open' if remaining > 0
                        else 'closed' if amount > 0 and total_filled >= amount
                        else 'rejected' if status['rejectReason'] != '' else 'canceled')
        return self.safe_order({
            'id': id, 'symbol': market['symbol'], 'status': order_status, 'side': (trades[0]['side'] if trades else None) or status['side'],
            'amount': amount, 'filled': total_filled, 'remaining': remaining, 'price': status['price'] if status['price'] > 0 else None,
            'cost': total_cost, 'average': total_cost / total_filled if total_filled > 0 and total_cost > 0 else None,
            'trades': [], 'info': {'status': status['info'], 'trades': trade_info},
        }, market)

    async def fetch_overseas_order_status(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """해외 체결현황(`SPQM2204`). 해외 주문번호별주문내역(`SPQM1818`)과 같은 주문 목록에 단축종목코드를 더 준다. 결과는 `{'rows', 'truncated'}` 다.

        시작과 종료 주문일자가 필수 입력이라 `since` 가 없으면 던진다. 날짜는 미국 현지 일자이고, 끝은 `params['until']`, 없으면 오늘이다.
        체결구분, 매매구분, 거래구분은 설명된 전체(`0`, `99`, `0`)를 보낸다. 해외거래소구분, ISO코드, 원화통합증거금신청여부,
        다이렉트인덱싱여부는 설명이 없어 비워 보낸다. 미체결만 보려면 `params['ccls_clsf']` 를 `2` 로 준다. 연속조회는 끝까지 따라가고,
        상한(`holdingsMaxPages`)에 걸리면 `truncated` 로 알린다. 방향(`side`)은 기타매매구분코드(`etc_trd_ccd`)의 `01` 매도, `02` 매수로 채운다.

        영구 실패(`_is_permanent_fills_failure`: I446, H049)면 이 인스턴스는 이 TR 을 다시 부르지 않고 같은 오류로 거절한다(`_tr_latch`). 입력(`dl_clsf` 등)과 관계없이 TR 단위다.
        """
        params = {} if params is None else params
        if since is None:
            raise ArgumentsRequired(f'{self.id} fetchOverseasOrderStatus() 는 since 인자가 필요하다(시작 주문일자가 필수 입력이다)')
        until = self.safe_integer(params, 'until')
        date_from = et_ymd(since)
        date_to = et_ymd(self.milliseconds() if until is None else until)

        def parse(row: Dict[str, Any]) -> Dict[str, Any]:
            return {
                'date': pick_str(row, 'ordr_dt'),
                'time': pick_str(row, 'ordr_tm'),
                'id': pick_str(row, 'ordr_no'),
                'originalId': pick_str(row, 'orgn_ordr_no'),
                'standardCode': pick_str(row, 'stnd_is_cd'),
                'shortCode': pick_str(row, 'shrt_is_cd'),
                'side': KBSEC_OVERSEAS_ORDER_SIDE.get(pick_str(row, 'etc_trd_ccd')),
                'name': pick_str(row, 'shrt_is_nm'),
                'statusName': pick_str(row, 'ordr_st_nm'),
                'orderTypeName': pick_str(row, 'ordr_clsf_nm'),
                'currency': pick_str(row, 'crncy_cd'),
                'quantity': pick_num(row, 'frgn_ordr_q_p6'),
                'price': pick_num(row, 'frgn_ordr_prc_p6'),
                'filledQuantity': pick_num(row, 'ccls_q_p6'),
                'filledPrice': pick_num(row, 'frgn_ccls_prc_p6'),
                'remainingQuantity': pick_num(row, 'nccls_q_p6'),
                'rejectReason': pick_str(row, 'rfsl_rsn'),
                'info': row,
            }

        result = await self._collect_tr_pages(KBSEC_TR['ORDER_STATUS_US'], self.extend({
            'strt_ordr_dt': date_from, 'end_ordr_dt': date_to, 'ccls_clsf': '0', 'frgn_krx_ccd': '', 'trd_clsf': '99', 'stnd_is_cd': '', 'iso_cd': '',
            'krw_unty_mgn_rqst_f': '', 'dl_clsf': '0', 'drid_f': '',
        }, self.omit(params, 'until')), parse, None, pick_array, 'nxt_key', True)
        if result['truncated']:
            logger.warning('[kbsec] 해외 체결현황 연속조회가 잘렸다 — 기간을 좁혀 다시 불러야 한다: rows=%s from=%s to=%s', len(result['rows']), date_from, date_to)
        return result

    async def fetch_my_trades(self, symbol: Str = None, since: Int = None, limit: Int = None,
                              params: Optional[Dict[str, Any]] = None) -> List[Trade]:
        """체결내역. 계좌 체결내역을 종목 단위로 준다(`symbol` 이 필요하다). 국내는 `SSQM2341`, 해외는 `SPQM2103` 이고 모든 페이지를 읽는다.

        조회일자는 세 가지다. `params['date']`(`YYYYMMDD`)를 주면 그날만 조회한다. `since` 를 주면 그 날짜부터 오늘까지 영업일마다 조회한다(최대 31일).
        둘 다 없으면 가장 최근 영업일이다. 날짜는 국내가 한국 날짜, 미국이 미국 현지 날짜다. 체결 시각이 모든 행에 오는 것이 아니라서 `since` 는 날짜 단위로만 적용된다.

        국내 체결의 `timestamp` 는 체결통지시간(`ccls_ntc_tm`)이 숫자 6자리일 때만 채운다(`parse_trade`). 해외 체결은 채우지 않는다.

        분할체결은 식별자를 지운 연속 행으로 온다. 이 메서드가 그 행을 앞 헤더에 귀속시키므로 주문번호(`trade['order']`)별로 `amount` 를 더하면 체결수량이다.
        단가가 0 인 체결은 체결가를 모르므로 버린다. 체결 id 는 `주문번호#조회일자#순번` 이다(`_fill_rows_to_trades`).
        """
        params = {} if params is None else params
        if symbol is None:
            raise ArgumentsRequired(f'{self.id} fetchMyTrades() requires a symbol argument')
        market = self.market(symbol)
        country = 'US' if self._is_us(market) else 'KR'
        explicit_date = self.safe_string(params, 'date')
        dates = [explicit_date] if explicit_date is not None else None if since is None else self._trade_dates_since(since, country)
        if country == 'US':
            return await self._fetch_overseas_trades(market, dates, limit)

        async def request(ordr_dt: str) -> List[Dict[str, Any]]:
            return await self._fetch_domestic_order_rows(KBSEC_CCLS_FILLED, market, ordr_dt)

        async def dated(ordr_dt: str) -> Dict[str, Any]:
            return {'date': ordr_dt, 'rows': await request(ordr_dt)}

        # 날짜를 주지 않으면 되감아 고른 영업일을 체결 id 에 넣어야 하므로, 조회한 날짜를 행과 함께 돌려받는다.
        if dates is None:
            return self._fill_rows_to_trades([await self._call_on_business_date(dated)], market, limit)
        days: List[Dict[str, Any]] = []
        for date in dates:
            days.append({'date': date, 'rows': await self._on_date_skipping_holiday(date, request, len(dates) > 1)})
        return self._fill_rows_to_trades(days, market, limit)

    def _trade_dates_since(self, since: int, country: str) -> List[str]:
        """`since` 의 날짜부터 오늘까지의 평일(`YYYYMMDD`). 국내는 한국 날짜, 해외는 미국 현지 날짜다. 31일을 넘으면 던진다."""

        def date_of(at: int) -> datetime.date:
            ymd = et_ymd(at) if country == 'US' else kst_ymd(at)
            return datetime.date(int(ymd[0:4]), int(ymd[4:6]), int(ymd[6:8]))

        start = date_of(since)
        end = date_of(self.milliseconds())
        if (end - start).days > 31:
            raise BadRequest(f'{self.id} fetchMyTrades() 는 since 부터 31일까지만 조회한다. 기간을 나눠 부른다')
        dates: List[str] = []
        day = start
        while day <= end:
            if day.weekday() < 5:
                dates.append(f'{day.year:04d}{day.month:02d}{day.day:02d}')
            day += datetime.timedelta(days=1)
        return dates

    async def _on_date_skipping_holiday(self, date: str, call: Callable[[str], Awaitable[List[Dict[str, Any]]]],
                                        skip_holiday: bool) -> List[Dict[str, Any]]:
        """날짜 하나를 조회한다. 여러 날을 도는 중이면 휴장일 거부(2854)는 그날만 건너뛴다. 하루만 조회하면 그대로 던진다."""
        try:
            return await call(date)
        except ExchangeError as err:
            if skip_holiday and err.detail == KBSEC_ERROR_DETAIL['FUTURE_QUERY_DATE']:
                return []
            raise

    async def _fetch_overseas_trades(self, market: MarketInterface, dates: Optional[List[str]], limit: Int) -> List[Trade]:
        """해외 체결내역(`SPQM2103`). 응답 필드는 공식 스펙 이름(`ccls_q_p6`·`frgn_ccls_prc_p6`·`dl_clsf_nm`)이 먼저이고 국내 이름은 폴백이다.
        체결구분은 비우면 거부되므로 명시한다(`1` 은 명세상 전체이고 체결 시각이 빈 행이 섞여 온다). 조회일자는 미국 현지 날짜이고, 날짜를 주지 않으면 미국 날짜 기준 가장 최근 영업일이다.
        모든 페이지를 읽고, 페이지 상한에서 잘리면 던진다.

        영구 실패(`_is_permanent_fills_failure`: I446, H049)면 이 인스턴스에서는 다시 부르지 않는다(반복 실패는 계정 제한 사유). 그 밖의 실패는 이번
        호출만 던지고 다음 호출은 다시 부른다. `I742`(아직 체결내역 없음)는 오류가 아니라 빈 결과다(`kbsec_envelope`). 해외 체결 확정이
        실패해도 주문 자체는 접수된 상태다.
        """
        if self._overseas_fills_unavailable:
            raise ExchangeError(f'{self.id} 해외 체결 조회가 이 인스턴스에서 영구 실패해 다시 부르지 않는다')
        try:
            async def request(ordr_dt: str) -> List[Dict[str, Any]]:
                result = await self._collect_tr_pages(KBSEC_TR['ORDERS_US'], {
                    'ccls_clsf': KBSEC_CCLS_FILLED,  # 값 `1` 은 SPQM2103 명세에서 "전체"다(2 체결, 3 미체결). 비우면 거부된다. 체결 수량이 0 인 행은 `kbsec_resolve_fills` 가 체결로 내지 않는다
                    'ordr_dt': ordr_dt,
                    'is_cd': market['id'],
                }, lambda row: row)
                if result['truncated']:
                    raise BadResponse(f"{self.id} 해외 체결 목록({KBSEC_TR['ORDERS_US']})이 페이지 상한(holdingsMaxPages)에서 잘렸다. 일부만 돌려주지 않는다")
                return result['rows']

            async def dated(ordr_dt: str) -> Dict[str, Any]:
                return {'date': ordr_dt, 'rows': await request(ordr_dt)}

            # 날짜를 주지 않으면 되감아 고른 영업일을 체결 id 에 넣어야 하므로, 조회한 날짜를 행과 함께 돌려받는다.
            days: List[Dict[str, Any]] = []
            if dates is None:
                days.append(await self._call_on_business_date(dated, 'US'))
            else:
                for date in dates:
                    days.append({'date': date, 'rows': await self._on_date_skipping_holiday(date, request, len(dates) > 1)})
            trades = self._fill_rows_to_trades(days, market, limit)
            rows = [row for day in days for row in day['rows']]
            if rows and not trades:
                logger.warning('[kbsec] 해외 체결 행은 있으나 전부 걸러짐 — 응답 필드명 불일치: rows=%s rowKeys=%s', len(rows), list(rows[0])[:40])
            return trades
        except Exception as err:
            permanent = self._is_permanent_fills_failure(err)
            if permanent:
                self._overseas_fills_unavailable = True
            logger.warning('[kbsec] 해외 체결 조회 실패 — 권한 없음(I446)·미신청(H049)이면 이 인스턴스에서 재시도하지 않고, 그 밖의 실패는 이번 확인만 실패로 둔다: '
                           'symbol=%s trCode=%s latched=%s err=%s', market['symbol'], KBSEC_TR['ORDERS_US'], permanent, err)
            raise

    def _fill_rows_to_trades(self, days: List[Dict[str, Any]], market: MarketInterface, limit: Int) -> List[Trade]:
        """체결 행을 체결 건별 `Trade` 로 옮긴다. `days` 는 조회일자(`date`, `YYYYMMDD`, 국내는 한국 날짜, 미국은 미국 현지 날짜)와 그날 받은 행(`rows`)이다.
        필드 이름은 `kbsec_fill_row` 가 정본이다.

        - 한 행이 한 체결이라 수량은 그대로 쓴다. 분할체결 연속 행은 식별자가 비어 오므로 `kbsec_resolve_fills` 로 헤더 행에 귀속시킨다.
          귀속은 조회일자 안에서만 한다. 다른 날의 연속 행을 앞날의 주문에 붙이면 그 주문의 순번이 겹친다.
        - 종목 필터는 귀속 뒤에 건다. 앞에서 걸면 다른 종목의 헤더 행이 사라지고 식별자 없는 연속 행이 엉뚱한 헤더에 붙는다.
          요청이 이미 종목 단위라 코드가 비어 온 행은 걸러 내지 않는다. 다른 종목이 분명한 행만 뺀다.
        - 단가 0 인 체결은 버린다. 수량만 있고 단가가 없으면 확정된 것처럼 보이는 추측이 만들어진다.
        - 체결 id 는 `주문번호#조회일자#순번` 이다. 순번은 그날 그 주문의 체결을 행 순서대로 센 번호라서 조회 범위(`since`, `params['date']`)가 달라도 같다.
          조회일자를 넣었으므로 KB 가 주문번호를 날마다 새로 매겨도 다른 날의 체결과 겹치지 않는다. `trade['order']` 는 주문번호 그대로다(`create_order`, `fetch_order` 의 id).
          같은 주문의 새 체결이 그 주문의 행 가운데 어디에 붙는지는 실계좌로 확인하지 못했다. 앞에 붙는다면 그날 체결이 더 생길 때 먼저 받은 체결의 순번이 밀린다.
        """
        base = market['id'] or ''
        parse = parse_kbsec_overseas_fill_row if self._is_us(market) else parse_kbsec_domestic_fill_row
        rows = [row for day in days for row in day['rows']]
        parsed_days = [(day['date'], [parse(row) for row in day['rows']]) for day in days]
        warn_if_fill_totals_inconsistent([parsed for _, day in parsed_days for parsed in day], rows, f"체결내역 {market['symbol']}")
        fill_days = [(date, [fill for fill in kbsec_resolve_fills(parsed) if base == '' or fill['symbol'] == '' or fill['symbol'] == base])
                     for date, parsed in parsed_days]
        trades: List[Trade] = []
        for date, fills in fill_days:
            counts: Dict[str, int] = {}
            for fill in fills:
                index = counts.get(fill['orderId'], 0)
                counts[fill['orderId']] = index + 1
                if not fill['price'] > 0:
                    warn_fill_without_price(rows[0] if rows else {}, market['symbol'] or '')
                    continue
                trades.append(self.parse_trade(self.extend(fill, {'date': date, 'index': index}), market))
        side_known = len([fill for _, fills in fill_days for fill in fills if fill['side'] is not None])
        warn_if_fill_side_unreadable(rows, side_known, f"체결내역 {market['symbol']}")
        # 행 순서가 체결 순서다. `parse_trades` 는 시각·id 로 다시 정렬하는데, 체결 시각이 비는 행이 있어 id 문자열 순서로 섞이게 둘 수 없다.
        return trades[-limit:] if limit is not None else trades

    def parse_trade(self, trade: Dict[str, Any], market: Market = None) -> Trade:
        """`kbsec_resolve_fills` 의 체결 건 하나(조회일자 `date` 와 순번 `index` 를 더한 것)를 체결로 옮긴다. id 는 `주문번호#조회일자#순번` 이고,
        순번은 그날 그 주문 안에서 센다.

        체결 시각(`timestamp`, `datetime`)은 국내 체결만 채우고, 아래 조건이 모두 맞을 때만이다.

        - 명세 이름은 체결통지시간(`ccls_ntc_tm`, 6자)이고 **실계좌에서 형식을 확인하지 못했다.** 숫자 6자리(시 24 미만, 분과 초 60 미만)일 때만 읽는다.
          공백, 빈 값, 자릿수가 다른 값은 비운다. 자정으로 채우지 않는다. 분할체결의 연속 행은 같은 주문의 앞 행 시각을 물려받는다(`kbsec_resolve_fills`).
        - 날짜는 행의 주문일자(`ordr_dt`)가 숫자 8자리면 그것이고, 아니면 그 행을 조회한 일자(`date`)다.
        - **해외 체결(`ccls_ttm`, 8자)은 채우지 않는다.** 8자리의 뜻과 시간대(한국인지 미국 현지인지)가 명세에 없다. 지어낸 시각을 넣지 않는다.
        """
        order_date = trade.get('orderDate') or ''
        row_date = order_date if re.fullmatch(r'[0-9]{8}', order_date) is not None else trade['date']
        stamp = self.ms_stamp(kbsec_strict_kst_timestamp(row_date, trade.get('time')))
        return self.safe_trade({
            'id': f"{trade['orderId']}#{trade['date']}#{trade['index']}",
            'info': trade,
            'timestamp': stamp['timestamp'],
            'datetime': stamp['datetime'],
            'order': trade['orderId'],
            'symbol': None if market is None else market['symbol'],
            'type': None,
            'side': trade['side'],
            'takerOrMaker': None,
            'price': trade['price'],
            'amount': trade['qty'],
            'cost': trade['cost'],
            'fee': None,
        }, market)

    # ============ 잔고 ============

    async def fetch_balance(self, params: Optional[Dict[str, Any]] = None) -> Balances:
        """통화와 보유 종목의 잔고. 현금은 통화 키(`KRW`, `USD`), 보유 종목은 `market['base']` 키(종목 코드)이며 `total` 이 수량이다. 평균 단가·평가금액·종목명은
        각 항목의 `info` 에 있다(`averagePrice`, `marketValue`, `name`, `quoteCurrency`). 미국 티커 `USD` 처럼 현금 코드와 같은 티커는 `commonStockCodes` 의
        통합 코드(`ProShares Ultra Semiconductors`)가 키다. 표에 없는 티커가 현금 키와 겹치면 한쪽을 덮어쓰지 않고 `NotSupported` 를 던진다. KB증권은
        보유와 현금을 나눠 받는 인자가 없어서, 그런 계좌는 `commonStockCodes` 에 그 티커를 더해야 잔고를 조회할 수 있다.

        예수금을 읽지 못하면 던진다. 보유를 일부만 읽었으면 던지지 않고 `info['readStatus']` 가 `PARTIAL`, 못 읽은 시장(`KR`, `US`)이
        `info['unreadMarkets']` 다. 이때 그 시장에서 목록에 없는 종목은 미보유가 아니라 미확인이다.

        - 국내(`KR`): 계좌자산평가(`SSQM2952`)가 국내 행을 주면 읽은 것이다. 실패해서 보유주식(`SSQM1801`) 경로로 내려갔는데 그 행이 전부
          걸러졌거나, 종목코드를 못 읽어 버린 행이 있거나, 연속조회가 상한에서 잘렸거나, 계좌자산평가가 실패했는데 보유주식도 비었으면 못 읽은 것이다.
          계좌자산평가가 성공했는데 국내 행이 없고 보유주식도 비었으면 두 조회가 모두 "보유 없음"이라 읽은 것으로 본다.
        - 해외(`US`): 이번 조회가 성공했고 응답 모양을 알아봤으면 보유가 0 건이어도 읽은 것이다. 종목 그리드가 왔거나(빈 행만 와도),
          예수금 그리드(`tfnd`)가 왔거나, 예전에 보유 행을 읽은 적이 있으면 알아본 것이다. 두 그리드 밖의 배열이 있거나, 종목코드나 수량을
          읽지 못한 보유 행이 있으면 못 읽은 것이다. 이름이 어긋난 종목 그리드를 "보유 없음"으로 읽지 않으려는 것이다.

        `USD` 항목은 해외 잔고평가(`SPQM2226`)의 통화별 예수금 그리드에서 온다(예수금·주문가능금액). 그 그리드를 못 읽었으면 `USD` 항목이 없다.
        없다는 것은 0 이 아니라 모른다는 뜻이다. 미국 시장은 읽었는데 달러 행을 가리지 못해 `USD` 항목이 없으면 `info['unreadCurrencies']` 에 `USD` 가 있다.
        예수금 그리드의 행이 모두 빈 행이면 외화 예수금이 없으므로 `USD` 의 `total` 은 0 이다. 원마켓 계좌는 달러 예수금 없이 원화로 미국 주식을 사므로
        이때 `free` 는 0 이 아니라 모르는 값이라 비운다. 0 으로 두면 호출하는 쪽의 잔액 검사가 원화로 살 수 있는 미국 매수를 모두 막는다.
        `readStatus` 는 보유의 완전성만 알리므로 이때도 `COMPLETE` 일 수 있다. `options['krwIntegratedMargin']` 이 켜져 있고 원화환산 외화예수금이 있으면
        그것을 환율(`options['usdKrwRate']`)로 환산한 USD 가 우선한다.

        `free` 는 지금 주문에 쓸 수 있는 양, `total` 은 정산 뒤 계좌에 남을 양, `used` 는 `total − free` 다(ccxt 정의). 모르는 값은 비운다.

        - 국내 보유: `free` 는 주문가능수량(`ordr_psbl_q`)이다. 해외 보유는 매도 가능 수량을 읽지 않아 `free` 가 비어 있다.
        - `KRW`: `free` 는 주문가능현금이다. 예수금 TR 의 어느 필드가 계좌 현금인지 확인하지 못해 `total` 과 `used` 는 비어 있다. 예수금 원문은 `balances['info']['deposit']` 에 있다.
        - `USD`: `free` 는 주문가능금액(`ordr_psbl_amt_p2`), `total` 은 예수금(`tfnd`)이다. 주문가능금액이 예수금보다 크면 `total` 과 `used` 를 비운다.
          원화를 환산한 USD(`krwIntegratedMargin`)는 달러 예수금이 아니라서 `free` 만 있다.
        """
        # 여러 TR 을 부르지만 `params` 는 기준이 되는 예수금 조회에만 합친다.
        deposit = await self._call_tr(KBSEC_TR['DEPOSIT'], dict(params or {}))
        # 실측 필드: ordr_psbl_csh(주문가능현금) · ordr_std_dpstn_csh(주문기준예수금)
        krw_fields = ('ordr_psbl_csh', 'ordr_std_dpstn_csh', 'do_psbl_csh')
        # 후보 필드가 모두 없으면 0 이 아니라 모르는 것이다. 0 으로 두면 "예수금 없음"과 섞인다.
        if not any(key in deposit for key in krw_fields):
            raise BadResponse(f"{self.id} fetchBalance() 예수금 응답에 주문가능현금 필드가 없다 ({KBSEC_TR['DEPOSIT']})")
        krw = pick_num(deposit, *krw_fields)

        # 원마켓(통합증거금) 계좌는 달러 예수금이 0 이어도 원화로 미국 주식을 산다. `krwIntegratedMargin` 옵션이 켜져 있으면 원화환산 외화 예수금을
        # USD 로 환산해 라벨과 값의 축을 맞춘다. USD 라벨에 원화 값을 담지 않는다.
        one_market_usd: Optional[Dict[str, Any]] = None
        if await self.is_option_enabled('krwIntegratedMargin'):
            margin = await self.fetch_one_market_margin()
            if margin is not None and margin['krwEquivalentForeign'] > 0:
                usd_krw = await self._usd_krw_rate()
                usd_equivalent = margin['krwEquivalentForeign'] / usd_krw if usd_krw > 0 else 0
                if usd_equivalent > 0:
                    logger.info('[kbsec] 원마켓 — 원화환산 외화예수금을 USD 로 환산해 합산: krwEquivalentForeign=%s usdKrw=%s usdEquivalent=%.2f',
                                margin['krwEquivalentForeign'], usd_krw, usd_equivalent)
                    # 이 값은 별도 달러 자금이 아니라 원화 예수금의 증거금 환산치다. `sourceCurrency` 로 자금 풀을 밝혀서 호출하는 쪽이
                    # KRW 항목과 이 항목을 같은 풀로 두 번 더하지 않게 한다.
                    one_market_usd = {'amount': usd_equivalent, 'sourceCurrency': 'KRW', 'krwEquivalent': margin['krwEquivalentForeign']}
            elif not self._one_market_notice_logged:
                # 옵션을 켰는데 USD 항목이 안 생기는 경우가 있다. 안 남기면 "켰는데 왜 그대로냐"를 로그로 확인할 방법이 없다.
                # `margin` 이 없으면 계좌가 원마켓 미신청(H049)이다. 코드로 만들 수 있는 매수여력이 아니라 사람이 할 일이다.
                self._one_market_notice_logged = True
                logger.warning('[kbsec] krwIntegratedMargin 옵션은 켜졌는데 USD 매수여력이 안 생겼다 — marginSeen=false 면 계좌가 원마켓 미신청(H049)이다. '
                               '인스턴스당 1회만 남긴다: marginSeen=%s krwEquivalentForeign=%s',
                               margin is not None, None if margin is None else margin['krwEquivalentForeign'])

        # 1순위는 계좌자산평가(`SSQM2952`)다. 실보유수량·매입평균가·평가금액을 명시적으로 주므로 추정이 없다. 실패하면 보유주식 경로로 내려간다.
        # 잔고가 조용히 0 이 되는 것이 이 클래스에서 가장 피해가 큰 실패 모드라, 검증 안 된 경로로 통째로 갈아타지 않는다.
        asset_eval = await self._fetch_domestic_holdings_from_asset_eval()
        if asset_eval['status'] == 'ok':
            domestic = {'rows': asset_eval['rows'], 'read': asset_eval['complete']}
        else:
            domestic = await self._fetch_domestic_holdings_from_holding_rows(asset_eval['status'] == 'failed')
        overseas = await self._fetch_overseas_holdings()

        return self.parse_balance({'krw': krw, 'deposit': deposit, 'holdings': domestic['rows'] + overseas['rows'], 'domesticRead': domestic['read'],
                                   'overseas': overseas, 'oneMarketUsd': one_market_usd})

    def parse_balance(self, response: Dict[str, Any]) -> Balances:
        """`fetch_balance` 가 모은 예수금, 보유 행, 해외 조회 결과를 잔고로 옮긴다. 보유 종목 키가 현금 키와 겹치면 `NotSupported` 다."""
        overseas = response['overseas']
        unread_markets: List[str] = []
        if response.get('domesticRead') is False:
            unread_markets.append('KR')
        if not overseas['read']:
            unread_markets.append('US')
        unread_currencies: List[str] = []
        result: Dict[str, Any] = {
            'info': {
                'readStatus': 'COMPLETE' if len(unread_markets) == 0 else 'PARTIAL',
                'unreadMarkets': unread_markets,
                'unreadCurrencies': unread_currencies,
                'deposit': response['deposit'],
            },
            'timestamp': None,
            'datetime': None,
        }
        result['KRW'] = {'free': response['krw'], 'used': None, 'total': None, 'info': None}
        usd_cash = overseas['usdCash']
        one_market_usd = response.get('oneMarketUsd')
        if one_market_usd is not None:
            result['USD'] = {'free': one_market_usd['amount'], 'used': None, 'total': None, 'info': one_market_usd}
        elif usd_cash is not None:
            # 첫 그리드: `tfnd`(예수금), `ordr_psbl_amt_p2`(주문가능금액). 예수금에서 주문가능금액을 뺀 만큼을 묶인 금액으로 본다.
            deposit = self.number_to_string(pick_num(usd_cash, 'tfnd'))
            free = self.number_to_string(pick_num(usd_cash, 'ordr_psbl_amt_p2'))
            result['USD'] = {'free': free, 'used': None, 'total': None if Precise.string_gt(free, deposit) else deposit, 'info': usd_cash}
        elif overseas['noForeignCash']:
            # 예수금 그리드가 빈 행뿐이면 달러 예수금은 0 이다. 주문에 쓸 수 있는 양은 원마켓 여부에 달려 이 조회로는 모른다.
            result['USD'] = {'free': None, 'used': None, 'total': 0, 'info': None}
        # 미국 시장을 읽었는데 달러 예수금 행을 가리지 못하면 USD 항목이 없다. 0 이 아니라 모르는 것이라 따로 밝힌다.
        # 미국 시장을 못 읽었으면 `unreadMarkets` 가 이미 알린다.
        if overseas['read'] and 'USD' not in result:
            unread_currencies.append('USD')
        held: Dict[str, Any] = {}
        for holding in response['holdings']:
            held[self.common_stock_code(holding['code'])] = {
                'free': holding.get('orderableQuantity'),
                'used': None,
                'total': holding['quantity'],
                'info': {
                    'quoteCurrency': holding['quoteCurrency'],
                    'averagePrice': holding.get('averagePrice'),
                    'marketValue': holding['marketValue'],
                    'name': holding.get('name'),
                },
            }
        for code, entry in held.items():
            # 겹친 키에 대입하면 현금이 알림 없이 보유 수량으로 바뀐다.
            if result.get(code) is not None:
                raise NotSupported(f'{self.id} fetchBalance() 보유 종목 {code} 가 현금 {code} 와 키가 같아 한 잔고에 담을 수 없다. '
                                   'KB증권은 보유 종목과 현금을 나눠 받는 인자가 없다. commonStockCodes 에 그 티커의 통합 코드를 더한다')
            result[code] = entry
        return self.safe_balance(result)

    async def _fetch_domestic_holdings_from_asset_eval(self) -> Dict[str, Any]:
        """국내 보유 — 계좌자산평가(`SSQM2952`). 실보유수량은 `ec_q` 다. `hld_q`(결제완료)는 판 주식을 T+2 동안 들고 있고 `ordr_psbl_q`(주문가능)는
        미체결 매도주문에 물리면 줄어서, 둘 다 단독으로는 보유량이 아니다. 매도 후 결제대기 종목은 `ec_q=0` 으로 와서 추정 없이 걸러진다.

        결과는 `{'status': 'ok', 'rows', 'complete'}` 이거나 `{'status': 'empty'}`(성공했지만 국내 행이 없음), `{'status': 'failed'}`(조회 실패)다.
        `ok` 가 아니면 호출부가 보유주식(`SSQM1801`) 경로로 떨어진다.
        """
        try:
            # A=통합시세. KRX 만 보면 NXT 체결분 현재가가 빈다.
            rows = pick_array(await self._call_tr(KBSEC_TR['ASSET_EVAL'], {'excg_mktpr_ccd': 'A'}))
        except Exception as err:
            logger.warning('[kbsec] 계좌자산평가 조회 실패 — 보유주식 경로로 폴백: err=%s', err)
            return {'status': 'failed'}
        if len(rows) == 0:
            return {'status': 'empty'}

        out: List[Dict[str, Any]] = []
        domestic_rows = 0
        # 버린 보유: 종목코드 없이 수량이 있는 행, 수량 필드가 없는 국내 행. 합계 행처럼 코드와 수량이 모두 없는 행은 세지 않는다.
        dropped_holdings = 0
        for row in rows:
            code = kbsec_normalize_code(pick_str(row, 'is_cd', 'shrt_cd', 'is_no', 'stnd_is_cd'))
            if code == '':
                if pick_num(row, 'ec_q') > 0:
                    dropped_holdings += 1
                continue
            # 해외는 이 경로의 범위가 아니다. `SPQM2226` 이 담당하므로 여기서 읽으면 중복 계상된다.
            if kbsec_market_of(code) != 'KR':
                continue
            domestic_rows += 1
            if 'ec_q' not in row:
                dropped_holdings += 1
                continue
            quantity = pick_num(row, 'ec_q')
            if quantity <= 0:
                continue  # 매도 후 결제대기 등 — 실보유 0
            out.append({
                'code': code,
                'quantity': quantity,
                'orderableQuantity': kbsec_number_of(row.get('ordr_psbl_q')),
                'quoteCurrency': 'KRW',
                'averagePrice': pick_positive_num(row, 'byng_avr_prc') or None,
                # 평가금액은 KB 가 준 것을 그대로 쓴다. 종목마다 현재가를 다시 묻지 않는다.
                'marketValue': pick_positive_num(row, 'val_amt') or quantity * pick_positive_num(row, 'now_prc'),
                'name': pick_str(row, 'is_nm') or None,
            })
        if domestic_rows == 0:
            logger.warning('[kbsec] 계좌자산평가에 국내 행이 없다 — 보유주식 경로로 폴백: rows=%s rowKeys=%s', len(rows), list(rows[0])[:40])
            return {'status': 'empty'}
        if dropped_holdings > 0:
            logger.warning('[kbsec] 계좌자산평가에서 종목코드나 수량을 읽지 못한 보유 행이 있다 — 국내를 못 읽은 시장으로 표시: droppedHoldings=%s',
                           dropped_holdings)
        return {'status': 'ok', 'rows': out, 'complete': dropped_holdings == 0}

    async def _fetch_domestic_holdings_from_holding_rows(self, primary_failed: bool) -> Dict[str, Any]:
        """국내 보유 — 보유주식(`SSQM1801`) 경로. 계좌자산평가가 국내 행을 주지 않았을 때만 쓴다. 결과의 `read` 는 국내 보유를 빠짐없이 읽었는가다.
        `primary_failed` 는 계좌자산평가가 실패(예외)했는가다. 그때 이 경로마저 비면 "보유 없음"이라고 말할 근거가 없다."""
        fetched = await self._fetch_holding_rows()
        holding_rows: List[Dict[str, Any]] = fetched['rows']
        truncated = fetched['truncated']
        dropped = 0
        # 결제대기 매도 보정은 `gnrl_q > ordr_psbl_q` 인 행이 하나라도 있을 때만 조회한다. 그 부등호가 성립할 때에만 `max()` 가 `gnrl_q` 를
        # 채택하고, 그 값에만 아직 결제되지 않은 매도분이 섞일 수 있다.
        needs_settlement_adjust = any(pick_num(row, 'gnrl_q') > pick_num(row, 'ordr_psbl_q') for row in holding_rows)
        sold_pending = await self._fetch_pending_sold_qty() if needs_settlement_adjust else None

        out: List[Dict[str, Any]] = []
        for row in holding_rows:
            # `A` 접두를 벗기지 않으면 해외 종목으로 오판해 원화 평가액이 달러로 읽힌다. 조회계 TR 은 종목코드를 `shrt_cd` 로 주는 전례가 있어
            # 1순위로 둔다.
            code = kbsec_normalize_code(pick_str(row, 'shrt_cd', 'is_cd', 'is_no', 'stnd_is_cd'))
            quantity = self._adjust_for_pending_sale(code, row, sold_pending)
            if code == '' or quantity <= 0:
                # 행이 조용히 사라지면 호출하는 쪽에서 "외부에서 팔렸다"와 구분되지 않는다(목록에 없음 = 보유 0). 버릴 때는 흔적을 남긴다.
                logger.warning('[kbsec] 보유 행을 버렸다 — 종목코드 없음 또는 수량 0: code=%s keys=%s', code or None, list(row)[:12])
                if code == '':
                    dropped += 1
                continue
            average_price = pick_num(row, 'pchs_avg_prc', 'avg_prc') or None
            out.append({
                'code': code,
                'quantity': quantity,
                'orderableQuantity': kbsec_number_of(row.get('ordr_psbl_q')),
                'quoteCurrency': 'KRW' if kbsec_market_of(code) == 'KR' else 'USD',
                'averagePrice': average_price,
                # 수량을 평가금액 자리에 넣으면 보유가 통째로 사라진다. 평가금액은 수량 × 현재가다.
                'marketValue': await self._evaluate_holding(code, quantity, average_price),
                # KB 가 종목명을 직접 준다(`is_nm`). 표시하는 쪽이 마스터를 역조회할 필요가 없다.
                'name': pick_str(row, 'is_nm') or None,
            })
        self._log_holding_fields_once(holding_rows[0] if holding_rows else None)
        # 행은 왔는데 전부 걸러진 경우 — 필드명 불일치가 원인일 가능성이 높다. 값이 아니라 키만 남긴다.
        all_filtered = len(holding_rows) > 0 and len(out) == 0
        if all_filtered:
            logger.warning('[kbsec] 보유주식 행은 있으나 전부 걸러짐 — 종목코드/수량 필드명 불일치: rows=%s rowKeys=%s',
                           len(holding_rows), list(holding_rows[0])[:40])
        read = not truncated and dropped == 0 and not all_filtered and not (primary_failed and len(holding_rows) == 0)
        if not read:
            logger.warning('[kbsec] 국내 보유를 다 읽지 못했다 — readStatus PARTIAL, unreadMarkets 에 KR: primaryFailed=%s rows=%s kept=%s dropped=%s '
                           'truncated=%s', primary_failed, len(holding_rows), len(out), dropped, truncated)
        return {'rows': out, 'read': read}

    async def _fetch_overseas_holdings(self) -> Dict[str, Any]:
        """해외 보유 종목과 USD 예수금 — `SPQM2226`(잔고평가조회). 결과는 `{'rows', 'usdCash', 'noForeignCash', 'read'}` 다.
        `noForeignCash` 는 통화별 예수금 그리드가 왔고 그 행이 모두 빈 행이며 알아보지 못한 배열이 없다는 뜻(외화 예수금 없음)이고,
        `read` 는 이번 조회가 성공했고 응답 모양을 알아봤는가다.

        이 TR 은 배열이 둘이다. 통화별 예수금이 앞에 오고 종목별 보유가 뒤에 오므로 첫 배열을 집으면 보유가 0 건이 된다. 종목코드가 있는 배열을
        명시적으로 고른다. 수량(`frgn_hld_q_p6`)과 현재가(`now_prc_p4`)가 한 행에 있어 수량 × 현재가가 외화 평가금액이다(`krw_val_amt` 는
        원화 환산이라 `quoteCurrency: 'USD'` 와 단위가 어긋나서 쓰지 않는다).

        권한이 없거나 업무 오류면 그 뒤로 부르지 않는다. 국내 잔고는 그대로 반환하므로 이 실패가 잔고 조회 전체를 실패시키지 않는다.
        """
        unread: Dict[str, Any] = {'rows': [], 'usdCash': None, 'noForeignCash': False, 'read': False}
        if self._overseas_holdings_unavailable:
            return unread
        # 일시 오류 직후에는 호출 빈도를 제한한다. 이 구간의 빈 결과는 "보유 없음"이 아니라 "안 물어봤다"이며, `read: False` 가 그 사실을 전한다.
        if self.milliseconds() < self._overseas_holdings_retry_at:
            return unread
        try:
            body = await self._call_tr(KBSEC_TR['HOLDINGS_US'], {
                'std_crncy_f': KBSEC_STD_CURRENCY_FOREIGN,
                'exch_r_aplc_f': KBSEC_EXCH_RATE_MARKET,
                'fee_clsf': KBSEC_FEE_EXCLUDED,
                'srt_clsf': '1',
                'cn_f': '',
                'nxt_key': '',
            })
            grid = pick_holding_grid(body)
            rows: List[Dict[str, Any]] = grid['rows']
            seen = grid['seen']
            cash_rows = pick_cash_grid(body)
            usd_cash = next((row for row in cash_rows if is_usd_cash_row(row)), None)
            empty_rows = len([row for row in cash_rows if is_empty_cash_row(row)])
            # 빈 행만 왔으면 가릴 달러 행이 없는 것이다. 외화 예수금이 없는 계좌는 조회할 때마다 이 모양이라 경고하지 않는다.
            no_foreign_cash = len(cash_rows) > 0 and empty_rows == len(cash_rows)
            if len(cash_rows) > 0 and usd_cash is None and not no_foreign_cash:
                # 통화구분명과 행별 기준환율(공개 환율)은 금액이 아니라 남긴다. 예수금과 주문가능금액은 남기지 않고 빈 행의 수만 센다.
                # 달러 예수금이 있을 때 행 모양을 보고 `is_usd_cash_row` 를 고치려는 진단이다.
                logger.warning('[kbsec] 해외 예수금 그리드에 USD 행이 없다 — currencyNames 가 받은 통화구분명이다: trCode=%s currencyNames=%s '
                               'standardRates=%s emptyRows=%s', KBSEC_TR['HOLDINGS_US'], [row.get('crncy_clsf_nm') for row in cash_rows],
                               [row.get('std_exch_r') for row in cash_rows], empty_rows)
            out: List[Dict[str, Any]] = []
            # 버린 이유를 세어서 남긴다. "종목코드가 비었다", "수량을 못 읽었다", "수량이 0 이다"는 원인도 조치도 다르다.
            dropped_no_code = 0
            dropped_no_quantity = 0
            dropped_zero_qty = 0
            # 보유를 잃은 행의 수. 이 행이 있으면 다 읽었다고 하지 않는다.
            dropped_holdings = 0
            # 수량 후보 중 실제로 0 이 아니었던 필드 이름만 모은다. 알아야 하는 것은 보유 수량이 아니라 어느 필드가 보유수량인가다.
            non_zero_qty_fields: List[str] = []
            for row in rows:
                code = kbsec_normalize_code(pick_str(row, 'is_cd'))
                quantity = kbsec_number_of(row.get('frgn_hld_q_p6'))
                if code == '' or quantity is None or quantity <= 0:
                    if code == '':
                        dropped_no_code += 1
                    elif quantity is None:
                        dropped_no_quantity += 1
                    else:
                        dropped_zero_qty += 1
                    for key in OVERSEAS_QTY_CANDIDATES:
                        if pick_num(row, key) > 0 and key not in non_zero_qty_fields:
                            non_zero_qty_fields.append(key)
                    # 종목코드 없이 수량이 있는 행, 종목코드는 있는데 수량을 숫자로 못 읽은 행(필드 없음, 빈 값)은 보유를 잃은 것이다.
                    # 뒤의 행을 수량 0 으로 두면 수량 필드 이름이 어긋났을 때 보유가 0 건으로 읽힌다. 수량이 숫자 0 인 행은 보유 0 이다.
                    if (any(pick_num(row, key) > 0 for key in OVERSEAS_QTY_CANDIDATES) if code == '' else quantity is None):
                        dropped_holdings += 1
                    continue
                price = pick_num(row, 'now_prc_p4')
                out.append({
                    'code': code,
                    'quantity': quantity,
                    'quoteCurrency': 'USD',
                    'averagePrice': pick_num(row, 'byng_avr_prc_p4') or None,
                    'marketValue': quantity * price if price > 0 else 0,
                    'name': pick_str(row, 'is_nm') or None,
                })
            if dropped_holdings > 0 or (len(out) == 0 and dropped_zero_qty > 0):
                logger.warning('[kbsec] 해외 보유 행에서 종목코드나 수량을 읽지 못했다 — 해외를 못 읽은 시장으로 표시: rows=%s droppedNoCode=%s '
                               'droppedNoQuantity=%s droppedZeroQty=%s nonZeroQtyFields=%s arrays=%s rowKeys=%s' if dropped_holdings > 0
                               else '[kbsec] 해외 보유 행이 전부 수량 0 이다 — nonZeroQtyFields 로 수량 필드 확인: rows=%s droppedNoCode=%s '
                               'droppedNoQuantity=%s droppedZeroQty=%s nonZeroQtyFields=%s arrays=%s rowKeys=%s',
                               len(rows), dropped_no_code, dropped_no_quantity, dropped_zero_qty, non_zero_qty_fields, seen,
                               list(rows[0])[:40] if rows else [])
            if len(out) > 0:
                # 보유 행을 실제로 읽었다. 이 이력은 뒤의 응답이 종목 그리드 없이 와도 미보유로 읽게 한다.
                self._overseas_grid_seen = True
                logger.info('[kbsec] 해외 보유 조회 완료: trCode=%s holdings=%s', KBSEC_TR['HOLDINGS_US'], len(out))
            # 응답 모양을 알아봤으면 보유 0 건도 읽은 것이다. 뽑은 두 그리드 밖에 배열이 있으면 이름이 어긋난 종목 그리드일 수 있어
            # 이력이 있어도 못 읽은 것이다. `crncy_clsf_nm` 은 종목 그리드에도 있어서, 예수금 그리드는 그 그리드에만 있는 `tfnd` 로 알아본다.
            unknown = unknown_grids(body, [rows, cash_rows])
            cash_grid_read = 'tfnd' in (cash_rows[0] if cash_rows else {})
            read = dropped_holdings == 0 and len(unknown) == 0 and (len(rows) > 0 or self._overseas_grid_seen or cash_grid_read)
            if len(unknown) > 0:
                logger.warning('[kbsec] 해외 잔고 응답에 알아보지 못한 배열이 있다 — 필드명 불일치일 수 있어 해외를 못 읽은 시장으로 표시'
                               '(unknownArrays 로 확인): trCode=%s unknownArrays=%s', KBSEC_TR['HOLDINGS_US'], unknown)
            elif not read and len(rows) == 0:
                logger.warning('[kbsec] 해외 잔고 응답에 배열이 없다 — 권한/파라미터 확인: trCode=%s arrays=%s' if len(seen) == 0
                               else '[kbsec] 해외 잔고에서 종목 그리드도 예수금 그리드(tfnd)도 알아보지 못했다 — arrays 로 확인: trCode=%s arrays=%s',
                               KBSEC_TR['HOLDINGS_US'], seen)
            # 호출이 예외 없이 끝났다. 직전의 실패 상태를 푼다(자가 치유).
            self._overseas_holdings_retry_at = 0
            # 알아보지 못한 배열이 있으면 이름이 어긋난 예수금 그리드일 수 있어 외화 예수금이 없다고 하지 않는다.
            return {'rows': out, 'usdCash': usd_cash, 'noForeignCash': no_foreign_cash and len(unknown) == 0, 'read': read}
        except Exception as err:
            permanent = self._is_permanent_failure(err)
            if permanent:
                self._overseas_holdings_unavailable = True
            else:
                self._overseas_holdings_retry_at = self.milliseconds() + self.options['transientRetryCooldown']
            logger.warning('[kbsec] 해외 잔고 조회 실패(업무 오류) — 이 인스턴스에서 재시도하지 않는다(반복 실패는 계정 제한 사유): trCode=%s latched=%s err=%s'
                           if permanent else '[kbsec] 해외 잔고 조회 실패(일시 오류) — 냉각 후 재시도한다: trCode=%s latched=%s err=%s',
                           KBSEC_TR['HOLDINGS_US'], permanent, err)
            return unread

    def _log_holding_fields_once(self, row: Optional[Dict[str, Any]]) -> None:
        """보유주식 응답의 키 목록을 인스턴스당 한 번 남긴다. 값이 아니라 키만 찍는 것은 보유 종목·수량이 민감 정보이기 때문이다."""
        if self._holding_fields_logged or row is None:
            return
        self._holding_fields_logged = True
        logger.info('[kbsec] 보유주식 응답 필드 목록 — 평가금액 필드 확정용 프로브: trCode=%s rowKeys=%s', KBSEC_TR['HOLDINGS'], list(row)[:40])

    async def _evaluate_holding(self, code: str, quantity: float, average_price: Optional[float] = None) -> float:
        """보유 종목의 평가금액(수량 × 현재가, `quoteCurrency` 단위). 현재가를 못 얻으면 매입평균가로 대체하고(과거 원가 기준임을 로그로 남긴다),
        그것도 없으면 0 이다. 수량을 금액 자리에 넣는 것은 틀린 값이라 값이 없다고 말하는 편이 낫다."""
        price = await self._holding_price(code)
        if price > 0:
            return quantity * price
        if average_price is not None and average_price > 0:
            logger.debug('[kbsec] 현재가 미확보 — 평가금액을 매입원가로 대체: code=%s', code)
            return quantity * average_price
        logger.warning('[kbsec] 평가금액 산출 불가 — 현재가·매입평균가 모두 없음: code=%s', code)
        return 0

    async def _holding_price(self, code: str) -> float:
        """평가용 현재가. 잔고 조회를 잇달아 불러도 종목마다 TR 을 다시 부르지 않도록 TTL(`options['holdingPriceTtl']`) 동안 캐시한다."""
        cached = self._holding_price_cache.get(code)
        if cached is not None and self.milliseconds() - cached['at'] < self.options['holdingPriceTtl']:
            return cached['price']
        price: float = 0
        try:
            price = (await self.fetch_ticker(code))['last'] or 0
        except Exception as err:
            logger.debug('[kbsec] 평가용 현재가 조회 실패: code=%s err=%s', code, err)
        if price > 0:
            self._holding_price_cache[code] = {'price': price, 'at': self.milliseconds()}
        return price

    async def _fetch_holding_rows(self) -> Dict[str, Any]:
        """보유주식(`SSQM1801`) 행을 연속조회로 끝까지 읽는다. 결과는 `{'rows', 'truncated'}` 이고, 0건이면 근거를 남긴다.

        이 TR 이 0건인 원인은 확정하지 못했다. 후보는 `inq_clsf` 값(`1=주식` 은 체결조회 TR 기준이고 이 TR 의 뜻은 미확인)과 `mkt_tm_ccd` 다.
        그래서 후보 조합을 순서대로 시도하고 무엇이 통했는지 로그로 남긴다.

        연속조회(`nxt_key`)를 끝까지 따라간다. 첫 페이지만 보면 2페이지 이후 보유가 목록에서 사라지고, 목록에서 빠진 종목은 "보유 0"이라
        호출하는 쪽이 외부 청산으로 읽는다.
        """
        attempts = [
            {'inq_clsf': KBSEC_INQ_STOCK, 'mkt_tm_ccd': KBSEC_SESSION_REGULAR},
            {'inq_clsf': KBSEC_INQ_ALL, 'mkt_tm_ccd': KBSEC_SESSION_REGULAR},
        ]
        max_pages = self.options['holdingsMaxPages']
        # 0건일 때 남길 근거로 마지막 응답을 기억한다.
        last_raw: Dict[str, Any] = {}

        def rows_of(body: Dict[str, Any]) -> List[Dict[str, Any]]:
            nonlocal last_raw
            last_raw = body
            return pick_array(body)

        for i, attempt in enumerate(attempts):
            result = await self._collect_tr_pages(KBSEC_TR['HOLDINGS'], attempt, lambda row: row, max_pages, rows_of)
            rows = result['rows']
            if result['truncated']:
                # 상한에 걸려 중단했다. 조용히 자르면 그 종목들이 청산으로 읽힌다.
                logger.error('[kbsec] 보유주식 연속조회 상한 도달 — 목록이 잘렸다(청산 오판 위험): pages=%s rows=%s', max_pages, len(rows))
            if len(rows) > 0:
                if i > 0:
                    logger.warning('[kbsec] 보유주식 — 기본 조합은 0건, 대체 조합에서 조회됨 (조합 고정 필요): attempt=%s params=%s rows=%s',
                                   i, attempt, len(rows))
                return result
        logger.warning('[kbsec] 보유주식 0건 — 응답에 배열이 없거나 비어 있다(파라미터/필드명 확인 필요): attempts=%s topLevelKeys=%s',
                       len(attempts), list(last_raw)[:20])
        return {'rows': [], 'truncated': False}

    def _adjust_for_pending_sale(self, code: str, row: Dict[str, Any], sold_pending: Optional[Dict[str, float]]) -> float:
        """보유수량에서 결제대기 매도분을 뺀 값. `qty = max(ordr_psbl_q, max(gnrl_q, ordr_psbl_q) - 결제대기매도)` 다.

        `ordr_psbl_q`(매도가능)를 하한으로 두는 것이 이 식의 안전성 전부다. 브로커가 지금 팔 수 있다고 말한 수량보다 적게 보고하는 일은
        없다. 조회 창이 실제 결제 지연보다 넓어 이미 결제된 매도를 한 번 더 빼더라도 수량이 음수가 되지 않는다.

        ======================== ======== =========== ============ ====
        상황                     gnrl_q   ordr_psbl_q 결제대기매도 결과
        ======================== ======== =========== ============ ====
        미결제 매수              0        21          0            21
        전량 매도 후 결제대기    5        0           5            0
        일부 매도(8 중 3)        8        5           3            5
        대용담보/미체결 매도주문 10       0           0            10
        ======================== ======== =========== ============ ====

        마지막 행이 `max()` 를 유지해야 하는 이유다. 매도 체결이 없으면 아무것도 빼지 않는다.
        """
        raw = kbsec_holding_quantity(row)
        sold = (sold_pending or {}).get(code, 0) if code != '' else 0
        if not sold > 0:
            return raw
        sellable = pick_num(row, 'ordr_psbl_q')
        adjusted = max(sellable, raw - sold)
        if adjusted != raw:
            logger.warning('[kbsec] 결제대기 매도분 차감 — 보유수량 보정(T+2): code=%s name=%s gnrlQ=%s ordrPsblQ=%s pendingSold=%s before=%s after=%s',
                           code, pick_str(row, 'is_nm') or None, pick_num(row, 'gnrl_q'), sellable, sold, raw, adjusted)
        return adjusted

    async def _fetch_pending_sold_qty(self) -> Optional[Dict[str, float]]:
        """결제대기 매도 수량(종목코드별 합계). 보유수량에서 빼기 위한 제3의 축이다.

        보유주식 TR 의 두 필드로는 뜻이 다른 두 상태가 같은 모양으로 온다. `gnrl_q>0 · ordr_psbl_q=0` 은 (1) 대용담보·미체결 매도주문이면
        보유가 있고 (2) 매도 체결 뒤 결제대기면 보유가 0 이다. 구분할 축이 이 TR 안에 없어 체결내역(`SSQM2341`)에서 가져온다.

        조회 실패는 `None` 이다. 호출부가 보정을 포기하고 종전 값을 쓴다. 과다보고(판 것을 있다고 함)는 표시 오류로 끝나지만 과소보고
        (있는 것을 없다고 함)는 외부 청산 오판과 재매수라는 실손실을 낸다. 실패는 언제나 안전한 쪽으로 처리한다.
        """
        try:
            out: Dict[str, float] = {}
            for steps in range(self.options['settlementLookbackDays']):
                ordr_dt = kbsec_business_date_kst(steps, self.milliseconds())
                try:
                    result = await self._collect_tr_pages(KBSEC_TR['TRADES_KR'], {
                        'inq_clsf': KBSEC_INQ_STOCK,  # 주식
                        'ccls_clsf': KBSEC_CCLS_FILLED,  # 값 `1` 은 SPQM2103 명세에서 "전체"다(2 체결, 3 미체결). 비우면 거부된다. 체결 수량이 0 인 행은 `kbsec_resolve_fills` 가 체결로 내지 않는다(8654)
                        'ordr_dt': ordr_dt,
                        'cn_clsf': KBSEC_CONT_FIRST,
                    }, lambda row: row)
                    # 잘리면 빼야 할 매도가 덜 빠진다. 과다보고 쪽이라 보정은 계속하고 기록만 남긴다.
                    if result['truncated']:
                        logger.warning('[kbsec] 결제대기 매도 조회가 페이지 상한에서 잘렸다: ordrDt=%s rows=%s', ordr_dt, len(result['rows']))
                    rows: List[Dict[str, Any]] = result['rows']
                except ExchangeError as err:
                    # `kbsec_business_date_kst` 의 휴장일 표에 없는 휴장일에는 조회일자가 KB 영업일보다 앞서 거부된다. 그 날짜 하나만
                    # 건너뛰고 나머지 영업일은 계속 본다. 통째로 포기하면 공휴일마다 보정이 조용히 꺼진다.
                    if err.detail == KBSEC_ERROR_DETAIL['FUTURE_QUERY_DATE']:
                        logger.debug('[kbsec] 결제대기 매도 조회 — 휴장일 건너뜀: ordrDt=%s', ordr_dt)
                        continue
                    raise
                parsed = [parse_kbsec_domestic_fill_row(row) for row in rows]
                # 한 행 = 한 체결이라 그대로 더한다. 분할체결 연속 행은 식별자가 비어 오므로 먼저 헤더 행에 귀속시킨다.
                warn_if_fill_totals_inconsistent(parsed, rows, '결제대기 매도 조회')
                fills = kbsec_resolve_fills(parsed)
                for fill in fills:
                    # 귀속에 실패한 행(헤더 없이 온 연속 행)은 남의 주문에 붙이느니 빼지 않는다.
                    if fill['orderId'] == '':
                        continue
                    # 방향이 확실히 매도인 것만 뺀다. 빼는 쪽으로 틀리면 과소보고다.
                    if fill['side'] != 'sell':
                        continue
                    if fill['symbol'] == '' or not fill['qty'] > 0:
                        continue
                    out[fill['symbol']] = out.get(fill['symbol'], 0) + fill['qty']
                # 방향 판독 여부는 귀속 뒤로 센다. 연속 행은 원래 방향이 비어 오므로 원본 행으로 세면 정상 응답에도 경고가 뜬다.
                warn_if_fill_side_unreadable(rows, len([fill for fill in fills if fill['side'] is not None]), '결제대기 매도 조회')
            return out
        except Exception as err:
            logger.warning('[kbsec] 결제대기 매도 조회 실패 — 보유수량 보정 생략(종전값 사용): err=%s', err)
            return None

    async def _usd_krw_rate(self) -> float:
        """1달러당 원화. `options['usdKrwRate']` 가 없으면 환율을 알 수 없어 던진다. 조회가 실패해도 던진다."""
        source = self.options.get('usdKrwRate')
        if source is None:
            raise ArgumentsRequired(f'{self.id} 원마켓 환산에는 options.usdKrwRate 가 필요하다')
        return await maybe_await(source())

    async def fetch_one_market_margin(self) -> Optional[Dict[str, Any]]:
        """원마켓 계좌증거금(`SPQM3390`) — 원화·원화환산 외화 예수금과 주문증거금 현황. 통합증거금 계좌의 실제 여력을 보려면 예수금 TR 만으로는 부족하다.
        결과는 `{'krwDeposit', 'krwEquivalentForeign', 'orderMarginSum', 'totalDeposit', 'withdrawable'}` 다.

        이 조회는 잔고 조회를 돕는 보조 조회라 실패해도 던지지 않고 `None` 을 돌려준다. 영구 실패(미신청 계좌 등)는 이 인스턴스에서 다시
        부르지 않는다. 잔고 조회가 종목마다 불릴 수 있어 래치가 없으면 실패가 종목 수만큼 곱해지고, 미신청 계좌는 다시 물어도 답이 같다.
        """
        if self._one_market_unavailable or self.milliseconds() < self._one_market_retry_at:
            return None
        try:
            body = await self._call_tr(KBSEC_TR['ONEMARKET_MARGIN'], {})
            return {
                'krwDeposit': pick_num(body, 'krw_tfnd'),
                'krwEquivalentForeign': pick_num(body, 'krw_exch_fcrncy_tfnd'),
                'orderMarginSum': pick_num(body, 'ordr_mgn_sum'),
                'totalDeposit': pick_num(body, 'tfnd_tl_amt'),
                'withdrawable': pick_num(body, 'do_psbl_amt'),
            }
        except Exception as err:
            permanent = self._is_permanent_failure(err)
            if permanent:
                self._one_market_unavailable = True
            else:
                self._one_market_retry_at = self.milliseconds() + self.options['transientRetryCooldown']
            logger.warning('[kbsec] 원마켓 증거금 조회 실패 — 영구 실패면 이 인스턴스에서 재시도하지 않는다(반복 실패는 계정 제한 사유): latched=%s err=%s',
                           permanent, err)
            return None

    # ============ 계좌 확장 조회 ============

    def _today_kst(self) -> str:
        """인스턴스 시계(`milliseconds()`)로 본 오늘의 한국 날짜 `YYYYMMDD`."""
        return kst_ymd(self.milliseconds())

    async def fetch_buyable_amount(self, symbol: Str = None, params: Optional[Dict[str, Any]] = None) -> Optional[float]:
        """국내 매수주문가능금액(원, `SSQM1802`). 예수금만 보면 미수·증거금 규칙이 빠져 주문가능액을 과대평가하므로 KB 가 계산한 값을 그대로 쓴다.
        값이 없거나 0 이하면 `None` 이다."""
        body = await self._call_tr(KBSEC_TR['BUYABLE_KR'], self.extend({
            'is_no': kbsec_base_symbol(symbol) if symbol is not None else '',
            'bnd_mktio_ccd': '1',
        }, params))
        amount = pick_num(body, 'ordr_psbl_csh')
        return amount if amount > 0 else None

    async def fetch_overseas_buyable_amount(self, symbol: str, price: Num = None) -> Optional[Dict[str, Any]]:
        """해외 매수여력(`SKQM2106`). 원마켓(통합증거금)을 지원한다. 결과는 `{'amount', 'quoteCurrency', 'maxQuantity'}` 다.

        KB 원마켓플러스는 원화로 미국 주식을 사서 매수여력이 두 갈래로 온다. `fcrncy_ordr_psbl_amt`(외화 주문가능금액)와
        `krw_exch_unty_ordr_psbl_amt`(원화환산 통합 주문가능금액)다. `krwIntegratedMargin` 옵션이 켜져 있으면 통합 기준을 쓰고, 꺼져 있으면 순수
        외화만 본다. `fcrncy_unty_ordr_psbl_amt_p2` 의 `unty` 는 통합이라 원화를 환산해 더한 값이므로, 옵션을 꺼도 통합 금액이 USD 로 둔갑하지 않게
        이 값은 순수 외화로 쓰지 않는다.

        `quoteCurrency` 로 어느 통화 기준인지 함께 돌려준다. 통화를 모른 채 숫자만 받으면 원화 금액을 달러로 오해해 수량이 ~1,400배가 된다.
        여력이 없으면 `None` 이다.
        """
        price = cast(Optional[float], fn.decimal_to_float(price))
        body = await self._call_tr(KBSEC_TR['ONEMARKET_BUYABLE'], {
            'crncy_cd': '',
            'iso_cd': '',
            'stnd_is_cd': self.stock_ticker(kbsec_base_symbol(symbol)),
            'frgn_ordr_prc_p4': kbsec_num(price, 4) if price is not None else '',
            'ordr_prc': kbsec_num(price, 4) if price is not None else '',
        })
        use_krw = await self.is_option_enabled('krwIntegratedMargin')
        krw = pick_num(body, 'krw_exch_unty_ordr_psbl_amt', 'krw_exch_fcrncy_ordr_psbl_amt')
        usd_cash = pick_num(body, 'fcrncy_ordr_psbl_amt')
        usd_unified = pick_num(body, 'fcrncy_unty_ordr_psbl_amt_p2')
        amount = (krw if krw > 0 else usd_unified) if use_krw else usd_cash
        if amount <= 0:
            return None
        return {
            'amount': amount,
            'quoteCurrency': 'KRW' if use_krw and krw > 0 else 'USD',
            'maxQuantity': pick_num(body, 'ordr_psbl_q', 'ordr_psbl_q1', 'ordr_psbl_q2'),
        }

    async def fetch_one_market_buying_power(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """원마켓플러스 주문가능금액 현황(`SKQM3350`). 입력이 없다. 원화 기준 머리 금액과 통화별 외화 금액(`currencies`)을 함께 준다. 실계좌 응답의
        통화 행 10개 중 4개는 통화코드가 빈 채움 행이라 거른다. 종목과 가격을 정해 묻는 조회는 `fetch_overseas_buyable_amount`(`SKQM2106`)다."""
        body = await self._call_tr(KBSEC_TR['ONEMARKET_BUYABLE_ALL'], self.extend({}, params))
        return {
            'domesticOrderable': pick_num(body, 'dmstc_orgn_ordr_psbl_amt'),
            'domesticProvidedKrw': pick_num(body, 'dmstc_ofr_use_psbl_krw_amt'),
            'domesticOtherCurrencyUsed': pick_num(body, 'dmstc_otr_crncy_use_amt'),
            'foreignDepositInKrw': pick_num(body, 'fcr_tfnd_krw_exch_amt'),
            'unsettledOverseasInKrw': pick_num(body, 'frsk_ust_sum_krw_amt'),
            'exchangeOrderMarginKrw': pick_num(body, 'exch_mny_trgt_krw_ordr_mgn'),
            'currencies': [{
                'currency': pick_str(row, 'crncy_cd'),
                'country': pick_str(row, 'ntn_nm'),
                'deposit': pick_num(row, 'fcrncy_tfnd'),
                'usable': pick_num(row, 'fcrncy_use_psbl_amt_p2'),
                'unifiedOrderable': pick_num(row, 'fcrncy_unty_ordr_psbl_amt_p2'),
                'receivableOrderable': pick_num(row, 'fcrncy_rcvbl_ordr_psbl_amt_p2'),
                'info': row,
            } for row in pick_array(body) if pick_str(row, 'crncy_cd') != ''],
            'info': body,
        }

    async def fetch_overseas_orderable_amount(self, symbol: str, price: Num = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """해외 주문가능금액(`SPQM2106`). 원마켓이 아닌 계좌용 조회이고, 원마켓 계좌는 `fetch_overseas_buyable_amount` 를 쓴다. 해외 종목만 지원한다
        (국내 종목은 요청 없이 `NotSupported`). 해외주문가격(`frgn_ordr_prc_p4`)은 `price` 를 주면 보낸다. 통화코드와 ISO코드는 공식 예제처럼 비워
        보내고, 설명이 없는 적용환율과 주문가격(`ordr_prc`)도 비워 보낸다."""
        price = cast(Optional[float], fn.decimal_to_float(price))
        market = self.market(symbol)
        if not self._is_us(market):
            raise NotSupported(f'{self.id} fetchOverseasOrderableAmount() 는 해외 종목만 지원한다: {symbol}')
        body = await self._call_tr(KBSEC_TR['BUYABLE_US'], self.extend({
            'crncy_cd': '',
            'stnd_is_cd': market['id'],
            'iso_cd': '',
            'frgn_ordr_prc_p4': kbsec_num(price, 4) if price is not None else '',
            'aplc_exch_r': '',
            'ordr_prc': '',
        }, params))
        return {
            'foreignAmount': pick_num(body, 'fcrncy_ordr_psbl_amt'),
            'krwAmount': pick_num(body, 'krw_ordr_psbl_amt'),
            'maxQuantity': pick_num(body, 'ordr_psbl_q'),
            'fullMarginQuantity': pick_num(body, 'pcnt100_ordr_psbl_q'),
            'price': pick_num(body, 'frgn_ordr_prc_p4'),
            'marginRate': pick_num(body, 'is_mgn_r_p4'),
            'appliedMarginRate': pick_num(body, 'aplc_mgn_r_p4'),
            'info': body,
        }

    async def fetch_unrealized_pnl(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """평가손익 조회(`SSQM0006`, 국내만). 결과는 `{'rows', 'truncated'}` 다. 조회구분(`inq_clsf`)과 매매구분(`trd_clsf`) 둘 다 명세에 "전체" 코드값이
        있어(`2`·`00`) 그 값을 기본으로 쓴다. 공식 예제는 신용(`1`)·자기융자(`1`)만 좁혀 보여 주지만 잔고 전체를 보는 것이 이 메서드의 목적에 맞다.
        연속조회는 끝까지 따라간다(상한 `options['holdingsMaxPages']`)."""
        result = await self._collect_tr_pages(KBSEC_TR['UNREALIZED_PNL'], self.extend({
            'inq_clsf': '2', 'spclz_ordr_ccd': '', 'trd_clsf': '00', 'act_cd': '', 'is_cd': '',
        }, params), lambda row: {
            'symbol': f"{kbsec_normalize_code(pick_str(row, 'is_cd'))}/KRW",
            'name': pick_str(row, 'is_nm'),
            'quantity': pick_num(row, 'ec_q'),
            'averagePrice': pick_num(row, 'avr_uprc'),
            'last': pick_num(row, 'now_prc'),
            'unrealizedPnl': pick_num(row, 'val_pl_amt'),
            'info': row,
        })
        if result['truncated']:
            logger.warning('[kbsec] 평가손익 연속조회가 잘렸다 — 목록에 없는 종목은 0이 아니라 미확인이다: rows=%s', len(result['rows']))
        return result

    async def fetch_fractional_holdings(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """국내주식 소수점 매매 보유잔고(`SSQM5472`). `create_order` 의 `params['fractional']` 로 산 소수점 보유를 읽는다. 결과는 `{'rows', 'truncated'}` 다.

        업무구분코드(`jb_ccd`)는 명세 설명이 "고정"이고 값이 없어 공식 예제의 `1` 을 쓴다. 기준일자(`std_dt`)는 선택 입력이라 비워 보낸다. 비웠을 때
        서버가 어느 날짜를 기준으로 삼는지는 명세에 없으니, 날짜를 정하려면 `params['std_dt']` 로 넘긴다. 연속조회는 끝까지 따라간다
        (상한 `options['holdingsMaxPages']`).
        """
        result = await self._collect_tr_pages(KBSEC_TR['FRAC_HOLDINGS_KR'], self.extend({
            'jb_ccd': '1', 'is_cd': '', 'std_dt': '', 'hd_pin_no': '',
        }, params), lambda row: {
            'symbol': f"{kbsec_normalize_code(pick_str(row, 'is_cd', 'iso_cd'))}/KRW",
            'name': pick_str(row, 'is_nm'),
            'quantity': pick_num(row, 'hld_q'),
            'orderableQuantity': pick_num(row, 'ordr_psbl_q'),
            'averagePrice': pick_num(row, 'avr_uprc'),
            'cost': pick_num(row, 'byng_amt'),
            'marketValue': pick_num(row, 'val_amt'),
            'unrealizedPnl': pick_num(row, 'val_pl'),
            'unrealizedPnlRate': pick_num(row, 'val_pl_r'),
            'info': row,
        })
        if result['truncated']:
            logger.warning('[kbsec] 소수점 보유 연속조회가 잘렸다 — 목록에 없는 종목은 보유 0이 아니라 미확인이다: rows=%s', len(result['rows']))
        return result

    async def fetch_overseas_fractional_holdings(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """해외 소수점 보유잔고(`SPQM5472`). 국내 `fetch_fractional_holdings` 의 해외 짝이다. 결과는 `{'rows', 'truncated'}` 다.

        원화외화구분코드(`krw_fcrncy_ccd`)는 설명된 값 중 외화(`2`)를 보낸다. 해외 정산 조회처럼 금액을 외화 축으로 받고, 행마다 통화코드를
        `currency` 로 돌려준다. 거래소 구분(`frgn_krx_ccd`)과 기준일자(`std_dt`)는 설명이 없는 선택 입력이라 비워 보낸다. 연속조회는 끝까지
        따라간다(상한 `options['holdingsMaxPages']`).
        """
        def parse(row: Dict[str, Any]) -> Dict[str, Any]:
            currency = pick_str(row, 'crncy_cd')
            return {
                'symbol': f"{kbsec_normalize_code(pick_str(row, 'is_cd'))}/{currency or 'USD'}",
                'name': pick_str(row, 'is_nm'),
                'quantity': pick_num(row, 'hld_q'),
                'orderableQuantity': pick_num(row, 'ordr_psbl_q'),
                'averagePrice': pick_num(row, 'avr_uprc'),
                'cost': pick_num(row, 'byng_amt'),
                'marketValue': pick_num(row, 'val_amt'),
                'unrealizedPnl': pick_num(row, 'val_pl'),
                'unrealizedPnlRate': pick_num(row, 'val_pl_r'),
                'currency': currency,
                'info': row,
            }

        result = await self._collect_tr_pages(KBSEC_TR['FRAC_HOLDINGS_US'], self.extend({
            'is_cd': '', 'frgn_krx_ccd': '', 'std_dt': '', 'krw_fcrncy_ccd': '2',
        }, params), parse)
        if result['truncated']:
            logger.warning('[kbsec] 해외 소수점 보유 연속조회가 잘렸다 — 목록에 없는 종목은 보유 0이 아니라 미확인이다: rows=%s', len(result['rows']))
        return result

    async def fetch_fractional_buyable_amount(self, symbol: str, amount: Num = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """소수점 주문가능금액. 국내 종목은 `SSQN5472`, 미국 종목은 `SPQN5472` 를 부른다. `amount`(주문금액)를 주면 그 금액으로 살 수 있는
        예상 수량과 예상 수수료가 함께 온다. 주문금액은 소수점 아래를 버린다(`create_market_buy_order_with_cost` 와 같다).

        미국 쪽 입력은 이 TR 명세에 설명이 없어, 같은 필드를 쓰는 짝 주문 TR(`SKAM2201`) 명세의 값을 따른다. 거래소 `US`, 금액 기준
        (`amt_q_clsf=0`), 외화(`crncy_ccd=1`, USD), 유사시장가(`frgn_ordr_typ_cd=E`)다. 국내의 100%주문가능금액(`pcnt100_ordr_psbl_amt`)과 미국의
        원화환산 통합주문가능금액은 `info` 에 남는다.
        """
        amount = cast(Optional[float], fn.decimal_to_float(amount))
        market = self.market(symbol)
        # JavaScript `Math.floor` 는 무한대와 NaN 을 그대로 두고 `kbsec_num` 이 `'0'` 으로 바꾼다. Python `math.floor` 는 그 값에 던지므로 거른다.
        ordr_amt = '' if amount is None else kbsec_num(math.floor(amount) if math.isfinite(amount) else amount)

        def common(body: Dict[str, Any]) -> Dict[str, Any]:
            return {
                'expectedQuantity': pick_num(body, 'expct_stk_q_p6'),
                'feeRate': pick_num(body, 'fee_r_p10'),
                'referencePrice': pick_num(body, 'val_sprc_p8'),
                'info': body,
            }

        if not self._is_us(market):
            body = await self._call_tr(KBSEC_TR['FRAC_BUYABLE_KR'], self.extend({'is_cd': market['id'], 'ordr_amt': ordr_amt}, params))
            return self.extend({'amount': pick_num(body, 'mx_ordr_psbl_amt'), 'currency': 'KRW', 'expectedFee': pick_num(body, 'expct_fee')}, common(body))
        body = await self._call_tr(KBSEC_TR['FRAC_BUYABLE_US'], self.extend({
            'is_cd': market['id'], 'frgn_krx_ccd': 'US', 'ordr_amt': ordr_amt, 'dcml_ordr_q_p6': '', 'amt_q_clsf': '0', 'crncy_ccd': '1',
            'frgn_ordr_typ_cd': 'E', 'frgn_ordr_prc_p4': '',
        }, params))
        return self.extend({'amount': pick_num(body, 'fcrncy_unty_ordr_psbl_amt_p2'), 'currency': 'USD', 'expectedFee': pick_num(body, 'fcrncy_fee_p2')},
                           common(body))

    async def fetch_fractional_trades(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """국내 소수점 매매내역(`SSQM5765`). 결과는 `{'rows', 'truncated'}` 다. 주문구분(`ordr_clsf`)과 매매구분(`trd_clsf`)은 설명된 전체(`0`)를 보낸다.
        매매일자는 설명이 없는 선택 입력이라 `since` 를 줄 때만 채우고(끝은 `params['until']`, 없으면 오늘), 없으면 비워 보낸다.
        방향은 매매거래구분코드(`trd_dl_ccd`)를 `01` 매도, `02` 매수로 옮긴다(`SSAM5764` 명세의 설명). 그 밖의 값은 `unknown` 이다."""
        params = {} if params is None else params
        until = self.safe_integer(params, 'until')
        date_from = kst_ymd(since) if since is not None else ''
        date_to = kst_ymd(until) if until is not None else (self._today_kst() if since is not None else '')
        result = await self._collect_tr_pages(KBSEC_TR['FRAC_TRADES_KR'], self.extend({
            'ordr_clsf': '0', 'trd_clsf': '0', 'trd_strt_dt': date_from, 'trd_end_dt': date_to, 'is_cd': '',
        }, self.omit(params, 'until')), lambda row: self.extend(self.kst_stamp(pick_str(row, 'trd_dt')), {
            'date': pick_str(row, 'trd_dt'),
            'acceptNo': pick_str(row, 'acpt_no'),
            'symbol': f"{kbsec_normalize_code(pick_str(row, 'is_cd'))}/KRW",
            'name': pick_str(row, 'is_nm'),
            'side': _kbsec_two_digit_side(pick_str(row, 'trd_dl_ccd')),
            'orderAmount': pick_num(row, 'ordr_amt'),
            'orderQuantity': pick_num(row, 'dmstc_stk_dcml_ordr_q_p6'),
            'orderPrice': pick_num(row, 'ordr_prc'),
            'filledQuantity': pick_num(row, 'dmstc_stk_dcml_ccls_q_p6'),
            'filledPrice': pick_num(row, 'ccls_prc'),
            'filledAmount': pick_num(row, 'ccls_amt'),
            'fee': pick_num(row, 'fee'),
            'tax': pick_num(row, 'dl_tx'),
            'settledAmount': pick_num(row, 'ec_amt'),
            'rejectReason': pick_str(row, 'rfsl_rsn'),
            'info': row,
        }))
        if result['truncated']:
            logger.warning('[kbsec] 소수점 매매내역 연속조회가 잘렸다 — 기간을 좁혀 다시 불러야 한다: rows=%s from=%s to=%s', len(result['rows']), date_from, date_to)
        return result

    async def fetch_fractional_orders(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """국내 온주/소수점 주문체결내역(`SSQM5475`). 소수점 서비스로 낸 주문을 온주(1주 단위) 부분까지 함께 준다. 결과는 `{'rows', 'truncated'}` 다.

        매매구분(`trd_clsf`)은 설명된 전체(`99`), 주문상태(`ordr_st`)와 거래구분(`dl_clsf`)은 설명된 전체(`0`)를 보낸다. 조회일자는 필수라 `since` 가
        없으면 오늘 하루다(끝은 `params['until']`, 없으면 오늘). 출력에 매매구분 코드가 없어 방향은 매매구분명(`sideName`) 원문으로만 준다.
        기간별 매수·매도 합계(`prd_pr_*_sum`)는 옮기지 않는다.

        주문시간(`ordr_tm`)은 명세가 8자인데 6자리 숫자일 때만 읽으므로 8자로 오면 `timestamp` 가 빈다(전에는 그날 자정으로 채웠다).
        """
        params = {} if params is None else params
        until = self.safe_integer(params, 'until')
        date_to = kst_ymd(until) if until is not None else self._today_kst()
        date_from = kst_ymd(since) if since is not None else date_to
        result = await self._collect_tr_pages(KBSEC_TR['FRAC_ORDERS_KR'], self.extend({
            'inq_strt_dt': date_from, 'inq_end_dt': date_to, 'trd_clsf': '99', 'is_cd': '', 'ordr_st': '0', 'dl_clsf': '0',
        }, self.omit(params, 'until')), lambda row: self.extend(
            # 명세의 주문시간(`ordr_tm`)은 8자다. 6자리 숫자(`HHMMSS`)가 아니면 시각을 읽지 않는다(8자리를 `HHMMSSss` 로 풀 근거가 없다).
            # 읽지 못하면 그날 0시로 채우지 않고 비운다. 원문은 `time` 에 있다.
            self.ms_stamp(kbsec_strict_kst_timestamp(pick_str(row, 'ordr_dt'), pick_str(row, 'ordr_tm'))), {
            'date': pick_str(row, 'ordr_dt'),
            'time': pick_str(row, 'ordr_tm'),
            'id': pick_str(row, 'ordr_no'),
            'originalId': pick_str(row, 'orgn_ordr_no'),
            'symbol': f"{kbsec_normalize_code(pick_str(row, 'shrt_is_cd', 'stnd_is_cd'))}/KRW",
            'name': pick_str(row, 'hngl_shrt_nm'),
            'dealType': pick_str(row, 'dl_clsf'),
            'sideName': pick_str(row, 'trd_clsf_nm'),
            'orderAmount': pick_num(row, 'krw_ordr_amt'),
            'orderQuantity': pick_num(row, 'ordr_q_p6'),
            'orderPrice': pick_num(row, 'ordr_prc_p4'),
            'filledQuantity': pick_num(row, 'dcml_ccls_q_p6'),
            'filledPrice': pick_num(row, 'ccls_prc_p4'),
            'filledAmount': pick_num(row, 'ccls_amt', 'ccls_amt_p3'),
            'fee': pick_num(row, 'fee', 'fee_p4'),
            'remainingQuantity': pick_num(row, 'nccls_q'),
            'result': pick_str(row, 'hndl_rslt'),
            'rejectReason': pick_str(row, 'rfsl_rsn_cntnt'),
            'info': row,
        }))
        if result['truncated']:
            logger.warning('[kbsec] 소수점 주문체결내역 연속조회가 잘렸다 — 기간을 좁혀 다시 불러야 한다: rows=%s from=%s to=%s', len(result['rows']), date_from,
                           date_to)
        return result

    async def fetch_overseas_fractional_orders(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """해외 소수점 주문접수내역(`SPQN5473`, 주문 화면용). 기간 입력이 없는 TR 이다. 결과는 `{'rows', 'truncated'}` 다.
        매매구분(`trd_clsf`)은 설명된 전체(`99`), 주문상태(`ordr_st`)는 설명된 전체(`3`)를 보낸다. 거래소 구분과 특화주문구분은 설명이 없어
        비워 보낸다. 방향은 매매구분 코드(`01` 매도, `02` 매수)를 옮기고, 통화는 행마다 `currency` 로 준다."""
        def parse(row: Dict[str, Any]) -> Dict[str, Any]:
            currency = pick_str(row, 'crncy_cd')
            return {
                'date': pick_str(row, 'ordr_dt'),
                'time': pick_str(row, 'acpt_tm'),
                'acceptNo': pick_str(row, 'acpt_no'),
                'symbol': f"{kbsec_normalize_code(pick_str(row, 'shrt_is_cd'))}/{currency or 'USD'}",
                'name': pick_str(row, 'is_nm'),
                'side': _kbsec_two_digit_side(pick_str(row, 'trd_clsf')),
                'currency': currency,
                'amount': pick_num(row, 'fcrncy_ordr_amt'),
                'quantity': pick_num(row, 'ordr_q'),
                'price': pick_num(row, 'frgn_ordr_prc_p4'),
                'fee': pick_num(row, 'fee'),
                'statusCode': pick_str(row, 'ordr_st'),
                'result': pick_str(row, 'hndl_rslt'),
                'info': row,
            }

        result = await self._collect_tr_pages(KBSEC_TR['FRAC_ORDERS_US'], self.extend({
            'trd_clsf': '99', 'is_cd': '', 'frgn_krx_ccd': '', 'ordr_st': '3', 'spclz_ordr_ccd': '',
        }, params), parse)
        if result['truncated']:
            logger.warning('[kbsec] 해외 소수점 주문접수내역 연속조회가 잘렸다: rows=%s', len(result['rows']))
        return result

    async def fetch_overseas_fractional_order_history(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """해외 소수점 주문접수내역(`SPQM5473`). 주문 화면용 `fetch_overseas_fractional_orders`(`SPQN5473`)와 달리 매매일자, 체결 결과와 요약 그리드를
        준다. 결과는 `{'rows', 'truncated'}` 다.

        부점구분, 지점번호, 조회구분은 설명의 고정값(`1`, `999`, `1`)을 보낸다(공식 예제는 지점번호를 비운다). 주문상태, 매매구분, 원화외화구분은
        설명된 전체(`3`, `99`, `0`)를 보낸다. 합계구분, 해외거래소구분, 관리자사번은 설명이 없어 비워 보낸다. 매매일자도 설명이 없는 선택 입력이라
        `since` 를 줄 때만 `fetch_overseas_orders` 처럼 미국 현지 일자로 채운다(끝은 `params['until']`, 없으면 오늘). 행은 접수번호(`acpt_no`)가 있는
        그리드에서 읽고, 요약 그리드는 내보내지 않는다. 연속조회는 끝까지 따라가고, 상한(`holdingsMaxPages`)에 걸리면 `truncated` 로 알린다.
        """
        params = {} if params is None else params
        until = self.safe_integer(params, 'until')
        date_from = et_ymd(since) if since is not None else ''
        date_to = et_ymd(until) if until is not None else (et_ymd(self.milliseconds()) if since is not None else '')
        result = await self._collect_tr_pages(KBSEC_TR['FRAC_ORDER_HISTORY_US'], self.extend({
            'dprt_clsf': '1', 'brn_no': '999', 'inq_clsf': '1', 'sum_clsf': '', 'ordr_st': '3', 'trd_strt_dt': date_from, 'trd_end_dt': date_to,
            'trd_clsf': '99', 'krw_fcrncy_ccd': '0', 'is_cd': '', 'frgn_krx_ccd': '', 'mngr_eno': '',
        }, self.omit(params, 'until')), lambda row: {
            'date': pick_str(row, 'trd_dt'),
            'acceptNumber': pick_str(row, 'acpt_no'),
            'shortCode': pick_str(row, 'shrt_is_cd'),
            'standardCode': pick_str(row, 'stnd_is_cd'),
            'name': pick_str(row, 'is_nm'),
            'currency': pick_str(row, 'crncy_cd'),
            'sideName': pick_str(row, 'trd_clsf_nm'),
            'orderStatus': pick_str(row, 'ordr_st'),
            'processStatus': pick_str(row, 'hndl_st'),
            'quantity': pick_num(row, 'ordr_q'),
            'filledQuantity': pick_num(row, 'ccls_q'),
            'acceptTime': pick_str(row, 'ordr_acpt_tm'),
            'info': row,
        }, None, lambda body: pick_grid(body, lambda first: 'acpt_no' in first)['rows'])
        if result['truncated']:
            logger.warning('[kbsec] 해외 소수점 주문접수내역 연속조회가 잘렸다 — 기간을 좁혀 다시 불러야 한다: rows=%s from=%s to=%s', len(result['rows']),
                           date_from, date_to)
        return result

    # ============ 예약주문 ============

    async def create_reserved_order(self, symbol: str, type: str, side: str, amount: float, price: Num = None,
                                    params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """예약주문을 접수한다. 국내는 `SSAM0831`, 미국은 `SPAO2104` 다. 라이브 미검증이라 실계좌에서 최소 수량으로 먼저 확인할 것.
        결과는 `{'id', 'symbol', 'side', 'type', 'amount', 'price', 'info'}` 다. 접수 응답에 예약주문번호가 없으면 `id` 를 비운다.

        예약주문은 장 밖에서 걸어 두는 주문이라 거래시간 차단(`MarketClosed`)을 적용하지 않는다. 수량은 내림하고 1주 미만이면 요청 없이
        `InvalidOrder` 다. 국내는 지정가(`00`)와 시장가(`03`)만, 미국은 지정가(`2`)만 받는다. 미국 시장가는 주문가격이 필수 입력인데 시장가일 때
        보낼 값이 명세에 없어 요청 없이 `NotSupported` 다. 신용유형은 현금(`00`)이다. 기간예약(`strt_dt`·`end_dt`), 시간 지정 같은 설명 없는
        선택 입력은 비워 보내고 `params` 로 채울 수 있다. 두 TR 모두 엔드포인트 표에 주문(`order`)으로 적혀 있어 실패해도 다시 보내지 않고,
        시간 초과·연결 끊김은 `OrderOutcomeUnknown` 이다.
        """
        amount, price = cast(float, fn.decimal_to_float(amount)), cast(Optional[float], fn.decimal_to_float(price))
        market = self.market(symbol)
        base = market['id'] or ''
        is_kr = not self._is_us(market)
        if type != 'limit' and type != 'market':
            raise NotSupported(f'{self.id} createReservedOrder() 는 지정가와 시장가만 지원한다: {type}')
        if not is_kr and type == 'market':
            raise NotSupported(f'{self.id} 미국 예약주문은 지정가만 지원한다(시장가의 주문가격 값이 명세에 없다)')
        self.check_order_arguments(market, type, side, amount, price, params)
        # JavaScript `Math.floor` 는 무한대를 그대로 둔다. Python `math.floor` 는 무한대에 던지므로 거른다(`check_order_arguments` 가 NaN 은 막는다).
        submitted_qty = math.floor(amount) if math.isfinite(amount) else amount
        if submitted_qty < 1:
            raise InvalidOrder(f'{self.id} 예약주문은 1주 미만을 낼 수 없다 (수량 {amount})', detail=KBSEC_ERROR_DETAIL['QUANTITY_INVALID'])
        is_limit = type == 'limit'
        order_price = 0 if price is None else price
        if is_kr:
            response = await self._call_tr(KBSEC_TR['RESERVED_ORDER_KR'], self.extend({
                'ordr_jb_clsf': KBSEC_ORDER_SIDE_KR['BUY'] if side == 'buy' else KBSEC_ORDER_SIDE_KR['SELL'],
                'is_cd': base,
                'ordr_uprc': kbsec_num(order_price) if is_limit else '',
                'ordr_q': kbsec_num(submitted_qty),
                'ordr_ccd': KBSEC_ORDER_TYPE_KR['LIMIT'] if is_limit else KBSEC_ORDER_TYPE_KR['MARKET'],
                'crdt_typ_cd': KBSEC_CREDIT_CASH,
                'ln_dt': '', 'cncl_ordr_no': '', 'tv_rv_ccd': '', 'strt_dt': '', 'end_dt': '', 'mkt_tm_ccd': '',
            }, params))
        else:
            response = await self._call_tr(KBSEC_TR['RESERVED_ORDER_US'], self.extend({
                'is_cd': base,
                'trd_dl_ccd': KBSEC_ORDER_SIDE_US['BUY'] if side == 'buy' else KBSEC_ORDER_SIDE_US['SELL'],
                'ordr_typ_cd': KBSEC_ORDER_TYPE_US['LIMIT'],
                'ordr_q': kbsec_num(submitted_qty),
                'frgn_ordr_prc_p4': kbsec_num(order_price, 4),
                'strt_tm': '', 'end_tm': '', 'ovtm_ordr_ccd': '', 'bskt_ordr_no': '', 'frgn_stp_prc_p4': '',
            }, params))
        order_id = pick_str(response, 'ordr_no' if is_kr else 'rsrv_ordr_no')
        logger.info('[kbsec] %s 예약주문 접수: symbol=%s side=%s type=%s submittedQty=%s price=%s id=%s', '국내' if is_kr else '해외', symbol, side, type,
                    submitted_qty, price, order_id)
        return {
            'id': None if order_id == '' else order_id,
            'symbol': market['symbol'],
            'side': 'buy' if side == 'buy' else 'sell',
            'type': type,
            'amount': submitted_qty,
            'price': price if is_limit else None,
            'info': response,
        }

    async def cancel_reserved_order(self, id: str, symbol: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """미국 예약주문을 취소한다(`SPAO2106`). 라이브 미검증이다. 국내 예약주문을 취소하는 TR 은 명세에 없어 요청 없이 `NotSupported` 다.
        결과는 `{'id', 'reservedOrderId', 'info'}` 이고 `id` 는 취소 접수의 주문번호다(없으면 비운다). 종목코드(필수)와 취소주문번호
        (`cncl_ordr_no`)에 예약주문번호를 넣고, 설명이 없는 나머지 입력은 비워 보낸다. 주문 TR 이라 다시 보내지 않는다."""
        market = self.market(symbol)
        if not self._is_us(market):
            raise NotSupported(f'{self.id} 국내 예약주문 취소 TR 이 명세에 없다')
        response = await self._call_tr(KBSEC_TR['RESERVED_CANCEL_US'], self.extend({
            'is_cd': market['id'], 'trd_clsf': '', 'ordr_typ': '', 'ordr_q': '', 'frgn_ordr_prc_p4': '', 'cncl_ordr_no': id,
        }, params))
        order_no = pick_str(response, 'ordr_no')
        logger.info('[kbsec] 해외 예약주문 취소 접수: symbol=%s reservedOrderId=%s orderNo=%s', symbol, id, order_no)
        return {'id': None if order_no == '' else order_no, 'reservedOrderId': id, 'info': response}

    async def fetch_reserved_order_results(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """국내 예약주문 처리 결과(`SSQM0831`). 결과는 `{'rows', 'truncated'}` 다. 매매구분, 처리구분, 전량잔량구분은 설명된 전체(`0`)를 보낸다.
        주문일자는 필수라 `since` 가 없으면 오늘이다. 종료일자는 선택 입력이라 `params['until']` 이나 `since` 가 있을 때만 채운다(없으면 오늘)."""
        params = {} if params is None else params
        until = self.safe_integer(params, 'until')
        date_from = kst_ymd(since) if since is not None else self._today_kst()
        date_to = kst_ymd(until) if until is not None else (self._today_kst() if since is not None else '')
        result = await self._collect_tr_pages(KBSEC_TR['RESERVED_RESULTS_KR'], self.extend({
            'ordr_dt': date_from, 'trd_clsf': '0', 'hndl_clsf': '0', 'tv_rv_ccd': '0', 'end_dt': date_to, 'is_cd': '',
        }, self.omit(params, 'until')), lambda row: self.extend(self.kst_stamp(pick_str(row, 'ordr_dt')), {
            'date': pick_str(row, 'ordr_dt'),
            'sequence': pick_str(row, 'sq'),
            'symbol': f"{kbsec_normalize_code(pick_str(row, 'is_no'))}/KRW",
            'name': pick_str(row, 'is_nm'),
            'sideName': pick_str(row, 'ordr_clsf_nm'),
            'orderTypeCode': pick_str(row, 'ordr_ccd'),
            'quantity': pick_num(row, 'ordr_q'),
            'price': pick_num(row, 'ordr_uprc'),
            'orderId': pick_str(row, 'ordr_no'),
            'orderedName': pick_str(row, 'ordr_f_nm'),
            'message': pick_str(row, 'msg'),
            'info': row,
        }))
        if result['truncated']:
            logger.warning('[kbsec] 예약주문 처리 결과 연속조회가 잘렸다: rows=%s from=%s to=%s', len(result['rows']), date_from, date_to)
        return result

    async def fetch_reserved_orders(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """국내 예약주문 접수 목록(`SSQM0834`). 결과는 `{'rows', 'truncated'}` 다. 처리구분은 설명된 고정값(`1`), 선택구분은 설명된 일반예약주문(`1`),
        조회구분은 설명된 전체(`3`)를 보낸다. 기간은 선택 입력이라 `since` 를 줄 때만 채운다(끝은 `params['until']`, 없으면 오늘)."""
        params = {} if params is None else params
        until = self.safe_integer(params, 'until')
        date_from = kst_ymd(since) if since is not None else ''
        date_to = kst_ymd(until) if until is not None else (self._today_kst() if since is not None else '')
        result = await self._collect_tr_pages(KBSEC_TR['RESERVED_ORDERS_KR'], self.extend({
            'hndl_clsf': '1', 'chc_clsf': '1', 'inq_clsf': '3', 'strt_dt': date_from, 'end_dt': date_to, 'is_cd': '',
        }, self.omit(params, 'until')), lambda row: self.extend({
            'sequence': pick_str(row, 'sq'),
            'symbol': f"{kbsec_normalize_code(pick_str(row, 'is_no'))}/KRW",
            'name': pick_str(row, 'is_nm'),
            'side': _kbsec_two_digit_side(pick_str(row, 'trd_dl_ccd')),
            'sideName': pick_str(row, 'trd_ccd_nm'),
            'quantity': pick_num(row, 'ordr_q'),
            'price': pick_num(row, 'ordr_uprc'),
            'reservationTypeName': pick_str(row, 'tv_rv_ccd_nm'),
            'cancelName': pick_str(row, 'cncl_clsf_nm'),
            'registeredDate': pick_str(row, 'rgst_dt'),
        }, self.kst_stamp(pick_str(row, 'ordr_dt')), {
            'orderDate': pick_str(row, 'ordr_dt'),
            'info': row,
        }))
        if result['truncated']:
            logger.warning('[kbsec] 예약주문 접수 목록 연속조회가 잘렸다: rows=%s from=%s to=%s', len(result['rows']), date_from, date_to)
        return result

    async def fetch_overseas_reserved_orders(self, symbol: Str = None, since: Int = None,
                                             params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """미국 예약주문 목록(`SPQO2105`). 결과는 `{'rows', 'truncated'}` 다. 예약일자(`rsrv_dt`)는 `since` 의 한국 날짜이고 없으면 비워 보낸다.
        `symbol` 을 주면 표준종목코드(`stnd_is_cd`)로 거른다. 매매구분과 원화통합증거금신청여부는 비워 보내고 `params` 로 채울 수 있다.
        연속키(`cn_key`)로 `options['holdingsMaxPages']` 쪽까지 받는다. **라이브 미검증**이다. `cancel_reserved_order` 의 취소주문번호로
        이 목록의 예약주문일련번호(`id`)를 넣으면 되는지는 명세에 없어 확인하지 못했다."""
        params = {} if params is None else params
        code = ''
        if symbol is not None:
            market = self.market(symbol)
            if not self._is_us(market):
                raise BadRequest(f'{self.id} fetchOverseasReservedOrders() 는 미국 종목만 받는다: {symbol}')
            code = cast(str, market['id'])
        date = kst_ymd(since) if since is not None else ''

        def parse(row: Dict[str, Any]) -> Dict[str, Any]:
            side_name = pick_str(row, 'trd_clsf')
            return {
                'id': pick_str(row, 'rsrv_ordr_sq'),
                'symbol': f"{pick_str(row, 'is_no')}/USD",
                'name': pick_str(row, 'is_nm'),
                'side': 'buy' if side_name == '매수' else 'sell' if side_name == '매도' else 'unknown',
                'sideName': side_name,
                'orderTypeName': pick_str(row, 'ordr_typ_nm'),
                'quantity': pick_num(row, 'ordr_q'),
                'price': pick_num(row, 'frgn_ordr_prc_p4'),
                'stopPrice': pick_num(row, 'frgn_stp_prc_p4'),
                'reservedTime': pick_str(row, 'rsrv_tm'),
                'canceledTime': pick_str(row, 'cncl_tm'),
                'message': pick_str(row, 'msg'),
                'info': row,
            }

        result = await self._collect_tr_pages(KBSEC_TR['RESERVED_ORDERS_US'], self.extend({
            'rsrv_dt': date, 'stnd_is_cd': code, 'trd_clsf': '', 'krw_unty_mgn_rqst_f': '',
        }, params), parse, key_field='cn_key')
        if result['truncated']:
            logger.warning('[kbsec] 미국 예약주문 목록 연속조회가 잘렸다: rows=%s date=%s', len(result['rows']), date)
        return result

    # ============ 거래 상세, 권리, 해외 주문내역 ============

    async def fetch_ledger_entry_detail(self, date: str, sequence: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """거래 한 건의 상세(`SWQM2412`). `fetch_account_ledger` 행의 일자(`date`)와 거래일련번호(`sequence`)를 넣어 부른다.

        출력에 그리드 표지(`grid_cnt` 등)가 없어 한 건짜리 응답으로 읽는다. 목록을 주는 KB TR 은 모두 그리드 표지가 있고, 표지가 없는
        `SWQN2302` 는 한 건짜리였다. 거래일련번호와 거래종류 필드가 둘 다 응답에 없으면 0 을 채운 빈 거래를 만들지 않고 `BadResponse` 를 던진다.
        """
        body = await self._call_tr(KBSEC_TR['LEDGER_DETAIL'], self.extend({'inq_dt': date, 'dl_sq': sequence}, params))
        if 'dl_sq' not in body and 'dl_knd_cd' not in body:
            raise BadResponse(f"{self.id} 거래내역상세 응답에 거래일련번호와 거래종류 필드가 없다 ({KBSEC_TR['LEDGER_DETAIL']})")
        return {
            'sequence': pick_str(body, 'dl_sq'),
            'kindCode': pick_str(body, 'dl_knd_cd'),
            'kindName': pick_str(body, 'dl_knd_nm'),
            'code': pick_str(body, 'is_no'),
            'name': pick_str(body, 'is_nm'),
            'quantity': pick_num(body, 'dl_q'),
            'price': pick_num(body, 'uprc_p4'),
            'amount': pick_num(body, 'dl_amt'),
            'fee': pick_num(body, 'fee'),
            'tax': pick_num(body, 'dl_tx'),
            'settledAmount': pick_num(body, 'ec_amt'),
            'summary': pick_str(body, 'smry'),
            'cashBalance': pick_num(body, 'tfnd_tdy_ra'),
            'info': body,
        }

    async def fetch_corporate_actions(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """계좌 권리 발생 내역(`SRQM3051`). 배당, 유상증자, 무상증자 같은 권리의 배정과 지급을 준다. 결과는 `{'rows', 'truncated'}` 다.
        권리구분(`rgt_clsf`)은 설명된 전체(`0`)를 보낸다. 시작일자는 설명이 없는 선택 입력이라 `since` 를 줄 때만 채운다."""
        date_from = kst_ymd(since) if since is not None else ''
        result = await self._collect_tr_pages(KBSEC_TR['CORPORATE_ACTIONS'], self.extend({
            'strt_dt': date_from, 'rgt_clsf': '0', 'is_cd': '',
        }, params), lambda row: self.extend(self.kst_stamp(pick_str(row, 'bss_dt')), {
            'baseDate': pick_str(row, 'bss_dt'),
            'symbol': f"{kbsec_normalize_code(pick_str(row, 'is_cd'))}/KRW",
            'name': pick_str(row, 'is_nm'),
            'rightName': pick_str(row, 'rgt_ccd_nm'),
            'quantity': pick_num(row, 'hld_q'),
            'allocatedQuantity': pick_num(row, 'alct_q'),
            'rightRatio': pick_num(row, 'rgt_rt'),
            'issuePrice': pick_num(row, 'isng_prc'),
            'cashPaymentDate': pick_str(row, 'csh_py_dt'),
            'stockDate': pick_str(row, 'stck_io_stck_dt'),
            'expectedDividend': pick_num(row, 'dvdnd_expt_amt'),
            'confirmedDividend': pick_num(row, 'dvdnd_dfnt_amt'),
            'info': row,
        }))
        if result['truncated']:
            logger.warning('[kbsec] 권리 발생 내역 연속조회가 잘렸다: rows=%s from=%s', len(result['rows']), date_from)
        return result

    async def fetch_overseas_orders(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """해외 주문내역(`SPQM1818`, 주문번호별). 체결과 미체결 주문을 함께 준다. 결과는 `{'rows', 'truncated'}` 다.

        체결구분과 거래구분은 설명된 전체(`0`), 매매구분은 설명된 전체(`99`), 원화통합증거금신청여부는 설명된 외화(`0`)를 보낸다. 주문일자는
        설명이 없는 선택 입력이라 `since` 를 줄 때만 미국 현지 일자로 채운다(끝은 `params['until']`, 없으면 오늘). 해외 정산 조회(`SPQM2205`)가
        미국 현지 일자로 확인됐다. 시작시간과 종료시간은 설명이 없어 비워 보낸다(공식 예제의 `090000` 은 시간 필터다). 응답에 티커가 없어
        표준종목코드를 원문으로 주고, 주문상태도 이름만 오므로 원문으로 준다. 미체결만 보려면 `params['ccls_clsf']` 를 `2` 로 준다.
        """
        params = {} if params is None else params
        until = self.safe_integer(params, 'until')
        date_from = et_ymd(since) if since is not None else ''
        date_to = et_ymd(until) if until is not None else (et_ymd(self.milliseconds()) if since is not None else '')
        result = await self._collect_tr_pages(KBSEC_TR['ORDER_HISTORY_US'], self.extend({
            'strt_ordr_dt': date_from, 'end_ordr_dt': date_to, 'ccls_clsf': '0', 'frgn_krx_ccd': '', 'trd_clsf': '99', 'stnd_is_cd': '', 'iso_cd': '',
            'krw_unty_mgn_rqst_f': '0', 'start_tm': '', 'end_tm': '', 'dl_clsf': '0',
        }, self.omit(params, 'until')), lambda row: {
            'date': pick_str(row, 'ordr_dt'),
            'time': pick_str(row, 'ordr_tm'),
            'id': pick_str(row, 'ordr_no'),
            'originalId': pick_str(row, 'orgn_ordr_no'),
            'standardCode': pick_str(row, 'stnd_is_cd'),
            'name': pick_str(row, 'is_nm'),
            'statusName': pick_str(row, 'ordr_st_nm'),
            'orderTypeName': pick_str(row, 'ordr_clsf_nm'),
            'currency': pick_str(row, 'crncy_cd'),
            'quantity': pick_num(row, 'frgn_ordr_q_p6'),
            'price': pick_num(row, 'frgn_ordr_prc_p6'),
            'filledQuantity': pick_num(row, 'ccls_q_p6'),
            'filledPrice': pick_num(row, 'frgn_ccls_prc_p6'),
            'remainingQuantity': pick_num(row, 'nccls_q_p6'),
            'rejectReason': pick_str(row, 'rfsl_rsn'),
            'info': row,
        })
        if result['truncated']:
            logger.warning('[kbsec] 해외 주문내역 연속조회가 잘렸다 — 기간을 좁혀 다시 불러야 한다: rows=%s from=%s to=%s', len(result['rows']), date_from, date_to)
        return result

    async def fetch_account_ledger(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """계좌원장 거래내역(`SWQA2301`, 위탁·금융상품·저축 계좌). 입금·출금·입고·출고·매수·매도를 날짜 범위로 준다. 결과는 `{'rows', 'truncated'}` 다.

        ccxt `fetch_ledger` 로 옮기지 않는다. 원장 항목의 `type`(trade·transaction·fee)과 `direction`(in·out)을 채우려면 적요유형코드(`smry_typ_cd`)·
        거래유형코드(`dl_typ_cd`)의 뜻을 알아야 하는데 명세에 없고, 한글 적요명을 문자열로 가르는 것은 추측이다.

        입력은 세 규칙으로 채운다. 필수 입력 조회구분(`inq_clsf`)은 공식 예제값 `1`, 설명이 있는 선택 입력은 설명대로(입금~매도 여섯 플래그
        `1:설정`, 정렬 `1:과거순`), 설명이 없는 선택 입력(`dl_md_ccd` 거래매체구분코드, `onl_prt_ccd`, `md_isnc_tno`, `crdt_crd_isnc_info`,
        `isng_bl_at_trsns_xcl_f`)은 비워 보낸다. 필터일 수 있는 값을 예제대로 채우면 일부 거래가 조용히 빠질 수 있고, 비워서 거부되면 오류로
        드러난다. 거래구분(`dl_clsf`, `1:간편거래로 출력`)은 필드가 줄 수 있어 비운다.

        기간은 한국 날짜 단위다. `since` 가 있으면 그날부터, 없으면 오늘 하루치다. 끝은 `params['until']`(ms)이 있으면 그날, 없으면 오늘이다.
        연속조회 상한은 `options['ledgerMaxPages']` 이고, 걸리면 `truncated` 가 참이다(기간을 좁혀 다시 부른다).
        """
        return await self._fetch_ledger_rows(KBSEC_TR['LEDGER'], {'dl_clsf': ''}, since, params)

    async def fetch_cma_ledger(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """CMA 계좌원장 거래내역(`SWQB2301`). 입력 규칙과 기간, 연속조회는 `fetch_account_ledger` 와 같다. 다른 점은 셋이다.
        거래구분(`dl_clsf`) 입력이 없다. 설명이 없는 선택 입력 현금자산이자입금제외여부(`csh_asts_itst_i_amt_xcl_f`)가 하나 더 있어 비워 보낸다.
        출력의 거래단가가 `dl_uprc` 가 아니라 `uprc`(단가)다."""
        return await self._fetch_ledger_rows(KBSEC_TR['LEDGER_CMA'], {'csh_asts_itst_i_amt_xcl_f': ''}, since, params)

    async def _fetch_ledger_rows(self, tr_code: str, tr_fields: Dict[str, Any], since: Int, params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """두 계좌원장 TR(`SWQA2301`·`SWQB2301`)의 공통 조회. `tr_fields` 는 TR 마다 다른 입력이다."""
        params = {} if params is None else params
        until = self.safe_integer(params, 'until')
        end_dt = kst_ymd(until) if until is not None else self._today_kst()
        strt_dt = kst_ymd(since) if since is not None else end_dt
        result = await self._collect_tr_pages(tr_code, self.extend({
            'inq_clsf': '1',
            'inq_clsf1': '1', 'inq_clsf2': '1', 'inq_clsf3': '1', 'inq_clsf4': '1', 'inq_clsf5': '1', 'inq_clsf6': '1',
            'strt_dt': strt_dt, 'end_dt': end_dt, 'is_no': '', 'strt_no': '', 'srt_clsf': '1',
            'dl_md_ccd': '', 'md_isnc_tno': '', 'crdt_crd_isnc_info': '', 'onl_prt_ccd': '', 'isng_bl_at_trsns_xcl_f': '',
        }, tr_fields, self.omit(params, 'until')), lambda row: self.extend(self.kst_stamp(pick_str(row, 'dl_dt')), {
            'date': pick_str(row, 'dl_dt'),
            'sequence': pick_str(row, 'dl_sq'),
            'summary': pick_str(row, 'smry_nm'),
            'standardCode': pick_str(row, 'stnd_is_cd'),
            'name': pick_str(row, 'is_nm'),
            'quantity': pick_num(row, 'q'),
            'price': pick_num(row, 'dl_uprc', 'uprc'),
            'amount': pick_num(row, 'dl_amt'),
            'settledAmount': pick_num(row, 'ec_amt'),
            'fee': pick_num(row, 'fee'),
            'cashBalance': pick_num(row, 'tfnd_blnc'),
            'info': row,
        }), self.options['ledgerMaxPages'])
        if result['truncated']:
            logger.warning('[kbsec] 계좌원장 연속조회가 잘렸다 — 기간을 좁혀 다시 불러야 한다: trCode=%s rows=%s strtDt=%s endDt=%s', tr_code, len(result['rows']),
                           strt_dt, end_dt)
        return result

    async def fetch_withdrawable_amount(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """익일·익익일 출금가능금액(`SWQN2302`). 매도대금이 결제되는 날을 기준으로 출금할 수 있는 금액이다.

        구분코드(`ccd`)는 명세에 설명이 있는 값 `1`(익일·익익일 예수금 포함)을 보낸다. 다른 값의 뜻은 명세에 없다. 출금가능금액 두 필드가 응답에
        모두 없으면 0 을 돌려주지 않고 `BadResponse` 를 던진다. 0 이면 "출금할 돈이 없다"와 "모른다"가 섞인다.
        """
        body = await self._call_tr(KBSEC_TR['WITHDRAWABLE'], self.extend({'ccd': '1'}, params))
        if 'ndy_o_amt_psbl_amt' not in body and 'nxt2_dy_o_amt_psbl_amt' not in body:
            raise BadResponse(f"{self.id} 출금가능금액 응답에 익일·익익일 출금가능금액 필드가 없다 ({KBSEC_TR['WITHDRAWABLE']})")
        return {
            'nextDay': pick_num(body, 'ndy_o_amt_psbl_amt'),
            'dayAfterNext': pick_num(body, 'nxt2_dy_o_amt_psbl_amt'),
            'deposit': pick_num(body, 'tfnd_amt'),
            'nextDayDeposit': pick_num(body, 'ndy_tfnd_amt'),
            'dayAfterNextDeposit': pick_num(body, 'nxt2_dy_tfnd_amt'),
            'info': body,
        }

    async def fetch_deposit_details(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """예수금 상세(`SWQM2302`). 증거금, 대용, 담보, 대출, 미수 금액 100여 필드를 한 레코드로 준다. 응답을 원문(`{'fields', 'grids', 'info'}`)으로
        돌려준다. 대용총액(`sbt_tl_amt`)이 한 레코드에 두 번 있어서 JSON 에는 한 값만 남고, 어느 쪽이 남는지 명세로 가를 수 없다.
        익일·익익일 출금가능금액만 필요하면 `fetch_withdrawable_amount` 를 쓴다."""
        return kbsec_raw_response(await self._call_tr(KBSEC_TR['DEPOSIT_DETAIL'], self.extend({}, params)))

    async def fetch_one_market_margin_usage(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """글로벌원마켓 증거금사용현황(`SPQN3390`). 응답을 원문(`{'fields', 'grids', 'info'}`)으로 돌려준다. 결제일자별 출금액 필드와 증거금구분별
        그리드가 같은 이름(`iso_cd`, `prt_clsf`, `o_amt1`~`o_amt4`)을 쓰는데, 그리드 경계와 데이터1~4(`data1`~`data4`)의 뜻이 명세에 없다."""
        return kbsec_raw_response(await self._call_tr(KBSEC_TR['ONEMARKET_MARGIN_USAGE'], self.extend({}, params)))

    async def fetch_one_market_settlement_detail(self, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """원마켓플러스 매매정산현황 상세(`SKQO3390`). 항목명과 항목데이터1~4로 된 표다. 항목데이터가 무엇인지 명세에 없어 원문 문자열(`values`)로 준다."""
        body = await self._call_tr(KBSEC_TR['ONEMARKET_SETTLEMENT_DETAIL'], self.extend({}, params))
        return [{
            'index': pick_str(row, 'idx'),
            'isoCode': pick_str(row, 'iso_cd'),
            'currency': pick_str(row, 'crncy_cd'),
            'name': pick_str(row, 'item_hngl_nm'),
            'englishName': pick_str(row, 'item_eng_nm'),
            'values': [pick_str(row, key) for key in ('item_data1', 'item_data2', 'item_data3', 'item_data4')],
            'info': row,
        } for row in pick_array(body)]

    async def fetch_account_summary(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """총 잔고 조회(`SSQM0005`). 계좌마다 평가액, 예수금액, 출금가능금액을 준다. 결과는 `{'rows', 'truncated'}` 다. 조회구분은 설명대로
        계좌정보(`3`)를 보낸다(공식 예제는 `1`). 상품그룹코드는 설명된 전체(`00`)를, 체결결제구분은 공식 예제처럼 체결기준(`1`)을 보낸다. 출력 이름과
        같은 입력 세 개(`tl_val_amt` 등)는 비워 보낸다. 응답 머리의 총액은 내보내지 않는다. 연속조회에서 페이지별 합계인지 전체 합계인지 명세에 없다."""
        result = await self._collect_tr_pages(KBSEC_TR['ACCOUNT_SUMMARY'], self.extend({
            'inq_clsf': '3', 'tl_val_amt': '', 'tl_tfnd_amt': '', 'tl_o_amt_psbl_amt': '', 'gds_grp_cd': '00', 'ccls_stmt_clsf': '1',
        }, params), lambda row: {
            'accountNumber': pick_str(row, 'ac_no'),
            'nickname': pick_str(row, 'ac_ncknm'),
            'productTypeCode': pick_str(row, 'gds_typ_cd'),
            'productTypeName': pick_str(row, 'gds_typ_dtls_nm'),
            'statusCode': pick_str(row, 'gds_st_ccd'),
            'valuation': pick_num(row, 'val_amt'),
            'deposit': pick_num(row, 'tfnd_amt'),
            'withdrawable': pick_num(row, 'o_amt_psbl_amt'),
            'dayAfterNextDeposit': pick_num(row, 'nxt2_dy_tfnd'),
            'lastTradeDate': pick_str(row, 'fnl_dl_dt'),
            'info': row,
        })
        if result['truncated']:
            logger.warning('[kbsec] 총 잔고 연속조회가 잘렸다: rows=%s', len(result['rows']))
        return result

    async def fetch_realtime_asset_valuation(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """주식자산평가 실시간(`SSQN2952`). 거래소시세구분은 설명대로 통합(`A`)을 보낸다(공식 예제는 `1`). 같은 이름의 입력을 계좌자산평가(`SSQM2952`)가
        A, K, N 으로 받는 것은 실계좌로 확인했다. 특화주문구분은 설명에 퇴직연금 코드(51, 52)만 있어 일반 계좌로 부를 때는 비워 보낸다. 합계구분은
        공식 예제처럼 합산(`1`)을, 익익일예수금제외여부는 공식 예제처럼 빈값을 보낸다. 종목코드는 설명이 없는 선택 입력이라 비워 보낸다."""
        body = await self._call_tr(KBSEC_TR['ASSET_EVAL_REALTIME'], self.extend({
            'is_cd': '', 'sum_clsf': '1', 'spclz_ordr_ccd': '', 'nxt2_dy_tfnd_xcl_f': '', 'excg_mktpr_ccd': 'A',
        }, params))
        return {
            'realizedPnlToday': pick_num(body, 'thdy_rlztn_pl'),
            'purchaseAmount': pick_num(body, 'byng_amt_sum'),
            'creditLoan': pick_num(body, 'tl_crdt_ln_amt'),
            'nextDayDeposit': pick_num(body, 'ndy_tfnd'),
            'dayAfterNextDeposit': pick_num(body, 'nxt2_dy_tfnd'),
            'holdings': [{
                'shortCode': pick_str(row, 'shrt_is_cd'),
                'standardCode': pick_str(row, 'stnd_is_cd'),
                'name': pick_str(row, 'is_nm'),
                'creditTypeName': pick_str(row, 'crdt_typ_nm'),
                'quantity': pick_num(row, 'blnc_q_p6'),
                'orderableQuantity': pick_num(row, 'ordr_psbl_q_p6'),
                'averagePrice': pick_num(row, 'byng_avr_prc'),
                'purchaseAmount': pick_num(row, 'byng_amt'),
                'price': pick_num(row, 'now_prc'),
                'valuation': pick_num(row, 'val_amt'),
                'unrealizedPnl': pick_num(row, 'val_pl'),
                'returnRate': pick_num(row, 'val_yld'),
                'info': row,
            } for row in pick_array(body)],
            'info': body,
        }

    async def fetch_integrated_balance(self, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """종합계좌 잔고현황(`SSQM2932`, 종합위탁계좌와 신연금저축계좌). 조회구분은 설명의 계좌별(`1`), 유가증권구분은 설명된 전체(`0`)를 보낸다.
        채권평가방법은 공식 예제처럼 빈 값을 보낸다. 설명이 없는 거래소시세구분(`excg_mktpr_ccd`)은 실계좌에서 공식 예제값 `1` 과 형제 TR 의
        통합(`A`)이 모두 받아들여졌고 결과가 같아서, 형제 TR 과 맞춰 `A` 를 보낸다. 종목코드가 빈 행은 보유가 아니라서 거른다."""
        body = await self._call_tr(KBSEC_TR['INTEGRATED_BALANCE'], self.extend({
            'inq_clsf': '1', 'scrts_ccd': '0', 'bnd_val_wy_cd': '', 'excg_mktpr_ccd': 'A',
        }, params))
        return {
            'valuation': pick_num(body, 'val_amt_sum'),
            'purchaseAmount': pick_num(body, 'byng_amt_sum'),
            'pnl': pick_num(body, 'pl_amt_sum'),
            'deposit': pick_num(body, 'tfnd'),
            'orderableCash': pick_num(body, 'ordr_psbl_csh'),
            'withdrawable': pick_num(body, 'o_amt_psbl_amt'),
            'holdings': [{
                'code': pick_str(row, 'is_cd'),
                'name': pick_str(row, 'is_nm'),
                'productType': pick_str(row, 'gds_typ'),
                'kind': pick_str(row, 'clsf'),
                'currency': pick_str(row, 'crncy_cd'),
                'quantity': pick_num(row, 'blnc_q_p6'),
                'orderableQuantity': pick_num(row, 'ordr_psbl_q_p6'),
                'averagePrice': pick_num(row, 'byng_avr_prc'),
                'price': pick_num(row, 'now_prc'),
                'valuation': pick_num(row, 'val_amt'),
                'pnl': pick_num(row, 'pl_amt'),
                'returnRate': pick_num(row, 'yld'),
                'info': row,
            } for row in pick_array(body) if pick_str(row, 'is_cd') != ''],
            'info': body,
        }

    async def fetch_coupons(self, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """개인별 쿠폰(`SZQM6019`). 수수료 혜택 같은 쿠폰의 금액과 유효기간을 읽는다.

        상태구분(`st_clsf`)은 설명이 없는 선택 입력이라 비워 보낸다. 공식 예시값 `1` 이 어느 상태를 고르는지 모르므로, 예시값을 따르면 다른 상태의
        쿠폰이 조용히 빠질 수 있다. 대표고객번호(`rprst_cs_no`)는 "계좌 또는 고객번호 필수"지만 계좌가 앱키에 묶이므로 비워 보낸다. 연속조회 키가
        없는 TR 이라 한 번만 부른다. 쿠폰코드와 쿠폰명이 모두 빈 행은 쿠폰이 아니라서 거른다.
        """
        body = await self._call_tr(KBSEC_TR['COUPONS'], self.extend({'rprst_cs_no': '', 'st_clsf': ''}, params))
        return [{
            'code': pick_str(row, 'cpn_cd'),
            'name': pick_str(row, 'cpn_isng_nm'),
            'statusCode': pick_str(row, 'st_clsf'),
            'amount': pick_num(row, 'amt'),
            'remainingDays': pick_num(row, 'rmd_dy_c'),
            'startDate': pick_str(row, 'strt_dt'),
            'endDate': pick_str(row, 'end_dt'),
            'usedDate': pick_str(row, 'use_dt'),
            'applicableProduct': pick_str(row, 'cpn_aplc_psbl_gds_nm'),
            'info': row,
        } for row in pick_array(body) if pick_str(row, 'cpn_cd') != '' or pick_str(row, 'cpn_isng_nm') != '']

    async def fetch_realized_pnl(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """기간매매손익현황(`SSQM2392`). 주문일자와 종목 단위로 매매손익, 제비용, 순손익을 읽는다. 결과는 `{'rows', 'truncated'}` 다.

        입력은 모두 설명이 없는 선택 입력이다. 주문일자는 `since` 를 주면 한국 날짜로 바꿔 보내고, 끝은 `params['until']`, 없으면 오늘이다.
        `since` 가 없으면 두 날짜를 비워 보낸다. 그때 KB 가 어느 기간을 주는지는 명세에 없다. 조회구분(`inq_clsf`)은 예시값 `1` 이 무엇을
        고르는지 몰라 비워 보낸다. 출력 이름과 같은 입력 세 개(`trd_pl` 등)와 종목번호(`is_no`)도 비워 보낸다.

        응답 머리의 합계(매매손익, 제비용, 순손익)는 내보내지 않는다. 연속조회에서 페이지별 합계인지 기간 전체 합계인지 명세에 없다.
        연속조회는 끝까지 따라가고, 상한(`holdingsMaxPages`)에 걸리면 `truncated` 로 알린다.
        """
        params = {} if params is None else params
        until = self.safe_integer(params, 'until')
        date_from = kst_ymd(since) if since is not None else ''
        date_to = kst_ymd(until) if until is not None else (self._today_kst() if since is not None else '')
        result = await self._collect_tr_pages(KBSEC_TR['PNL_PERIOD'], self.extend({
            'is_no': '', 'ordr_dt_from': date_from, 'ordr_dt_to': date_to, 'trd_svrl_cst': '', 'trd_pl': '', 'trd_nt_pl': '', 'inq_clsf': '',
        }, self.omit(params, 'until')), lambda row: self.extend(self.kst_stamp(pick_str(row, 'ordr_dt')), {
            'date': pick_str(row, 'ordr_dt'),
            'symbol': f"{kbsec_normalize_code(pick_str(row, 'is_no'))}/KRW",
            'name': pick_str(row, 'is_nm'),
            'quantity': pick_num(row, 'ccls_q'),
            'buyQuantity': pick_num(row, 'b_q'),
            'buyPrice': pick_num(row, 'byng_prc'),
            'sellPrice': pick_num(row, 's_prc'),
            'pnl': pick_num(row, 'trd_pl'),
            'costs': pick_num(row, 'trd_svrl_cst'),
            'netPnl': pick_num(row, 'trd_nt_pl'),
            'creditType': pick_str(row, 'crdt_typ_nm'),
            'info': row,
        }))
        if result['truncated']:
            logger.warning('[kbsec] 기간매매손익 연속조회가 잘렸다 — 기간을 좁혀 다시 불러야 한다: rows=%s from=%s to=%s', len(result['rows']), date_from, date_to)
        return result

    def _realized_pnl_request(self, method: str, md_clsf: str, since: Int, params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """실현손익 조회(`SSQM2442`, `SSQM2443`)의 공통 입력. 시작일자를 검사하고 한국 날짜로 기간을 채운다."""
        if since is None:
            raise ArgumentsRequired(f'{self.id} {method}() 는 since 인자가 필요하다(조회 시작일자가 필수 입력이다)')
        params = {} if params is None else params
        until = self.safe_integer(params, 'until')
        return self.extend({
            'inq_strt_dt': kst_ymd(since),
            'inq_end_dt': kst_ymd(until) if until is not None else self._today_kst(),
            'md_clsf': md_clsf,
        }, self.omit(params, 'until'))

    async def fetch_realized_pnl_daily(self, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """일자별실현손익상세(`SSQM2442`, 국내). 결과는 `{'rows', 'truncated'}` 다. 필수 입력 매체구분(`md_clsf`, 1 오프라인, 2 온라인, 3 지점)은
        공식 예제값 `1` 을 보낸다. 실계좌(2026-09-24)에서 1, 2, 3 의 첫 페이지 행과 머리 합계가 모두 같아 행을 거르는 값이 아니었다.
        `params['md_clsf']` 로 바꿀 수 있다. 조회 시작일자와 종료일자가 필수라 `since` 가 없으면 요청 없이 `ArgumentsRequired` 다. 날짜는 한국
        날짜이고, 끝은 `params['until']`, 없으면 오늘이다. 종목코드는 설명이 없는 선택 입력이라 비워 보낸다. 응답 머리의 합계는 내보내지 않는다."""
        request = self.extend({'is_cd': ''}, self._realized_pnl_request('fetchRealizedPnlDaily', '1', since, params))
        result = await self._collect_tr_pages(KBSEC_TR['PNL_DAILY'], request, lambda row: self.extend(self.kst_stamp(pick_str(row, 'trd_dt')), {
            'date': pick_str(row, 'trd_dt'),
            'shortCode': pick_str(row, 'shrt_is_cd'),
            'standardCode': pick_str(row, 'stnd_is_cd'),
            'name': pick_str(row, 'is_nm'),
            'creditTypeCode': pick_str(row, 'crdt_typ_cd'),
            'tradeTypeCode': pick_str(row, 'trd_dl_ccd'),
            'quantity': pick_num(row, 'ccls_q'),
            'price': pick_num(row, 'ccls_uprc'),
            'buyPrice': pick_num(row, 'b_uprc'),
            'sellAmount': pick_num(row, 's_amt'),
            'buyAmount': pick_num(row, 'b_amt'),
            'fee': pick_num(row, 'fee'),
            'tax': pick_num(row, 'svrl_tx'),
            'realizedPnl': pick_num(row, 'rlztn_pl'),
            'returnRate': pick_num(row, 'yld'),
            'info': row,
        }))
        if result['truncated']:
            logger.warning('[kbsec] 일자별실현손익 연속조회가 잘렸다 — 기간을 좁혀 다시 불러야 한다: rows=%s from=%s to=%s', len(result['rows']),
                           request.get('inq_strt_dt'), request.get('inq_end_dt'))
        return result

    async def fetch_realized_pnl_by_symbol(self, media: str, since: Int = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """종목별기간실현손익(`SSQM2443`, 국내). 종목 단위 기간 합계라 개별 매매로 나눌 수 없다. 결과는 `{'rows', 'truncated'}` 다. 기간과 연속조회는
        `fetch_realized_pnl_daily` 와 같다. 매체구분(`OFFLINE`, `ONLINE`, `BRANCH`)은 기본값 없이 호출하는 쪽이 고르고, 모르는 값이면 요청 없이
        `NotSupported` 다. 권한이 없는 계정에서는 I446 을 준다."""
        md_clsf = _code_of(KBSEC_MEDIA_CLASS_CODE, media)
        if md_clsf is None:
            raise NotSupported(f'{self.id} fetchRealizedPnlBySymbol() 는 {media} 매체구분을 지원하지 않는다')
        request = self._realized_pnl_request('fetchRealizedPnlBySymbol', md_clsf, since, params)
        result = await self._collect_tr_pages(KBSEC_TR['PNL_BY_SYMBOL'], request, lambda row: {
            'code': pick_str(row, 'is_cd'),
            'shortCode': pick_str(row, 'shrt_is_cd'),
            'name': pick_str(row, 'is_nm'),
            'realizedPnl': pick_num(row, 'rlztn_pl'),
            'pnlRate': pick_num(row, 'pl_r'),
            'sellQuantity': pick_num(row, 'thdy_s_q'),
            'sellPrice': pick_num(row, 's_ccls_uprc'),
            'sellAmount': pick_num(row, 's_amt'),
            'sellFee': pick_num(row, 's_fee'),
            'sellTax': pick_num(row, 's_svrl_tx'),
            'buyAveragePrice': pick_num(row, 'b_avr_uprc'),
            'buyAmount': pick_num(row, 'b_amt'),
            'buyFee': pick_num(row, 'b_fee'),
            'info': row,
        })
        if result['truncated']:
            logger.warning('[kbsec] 종목별기간실현손익 연속조회가 잘렸다 — 기간을 좁혀 다시 불러야 한다: rows=%s from=%s to=%s', len(result['rows']),
                           request.get('inq_strt_dt'), request.get('inq_end_dt'))
        return result

    # ============ 정산 ============

    async def fetch_domestic_settlements(self, trade_date_kst: str) -> Dict[str, Any]:
        """국내 하루치 정산 행(`SSQM2121`, 계좌별매매가정산현황). KB 가 실제로 청구한 국내 매매비용(위탁수수료·거래세·농특세)의 정본이다.

        조회 실패와 정산 없음을 같은 값으로 돌려주지 않는다. 성공은 `{'ok': True, 'rows', 'truncated'}`, 실패는 `{'ok': False, 'error'}` 이고
        `ok` 가 참이고 `rows` 가 빈 것만 정상적인 0건이다. 실패를 빈 목록으로 삼키면 호출하는 쪽이 "그날 매매가 없었나 보다"로 읽는다.

        매도(`1`)와 매수(`2`)를 따로 부른다. 명세에는 `9: 전체` 가 있지만 실응답이 잘린 부분집합이고, 그 잘림이 연속조회처럼 보인다(그 키를
        되보내면 같은 행이 그대로 다시 온다). 매도·매수는 각각 완결된다. 행은 `kbsec_settlement_row` 가 정규화하고, 연속 행 귀속과 묶음 검산을 거친다.

        `trade_date_kst` 는 매매일자 `YYYYMMDD`(한국 날짜)다.
        """
        raw: List[Dict[str, Any]] = []
        truncated = False
        for side in (KBSEC_SETTLE_TRD_CLSF['SELL'], KBSEC_SETTLE_TRD_CLSF['BUY']):
            page = await self._fetch_settlement_side(trade_date_kst, side)
            if not page['ok']:
                return page
            raw.extend(page['rows'])
            truncated = truncated or page['truncated']
        # 연속 행 귀속과 묶음 단위 검산. `clsf=1` 은 한 종목을 단가마다 쪼개고 비용을 마지막 행에만 싣는다. 행 단위로 보면 비용을 든 행이 버려진다.
        resolved = kbsec_resolve_settlement_rows(raw)
        if resolved['inconsistent'] > 0:
            logger.warning('[kbsec] 정산 묶음 검산 실패 — 필드 대조 필요(그 묶음은 버렸다): tradeDateKst=%s inconsistent=%s kept=%s', trade_date_kst,
                           resolved['inconsistent'], len(resolved['rows']))
        if resolved['orphaned'] > 0:
            logger.warning('[kbsec] 주인 없는 정산 연속 행 — 귀속할 헤더가 없어 버렸다: tradeDateKst=%s orphaned=%s', trade_date_kst, resolved['orphaned'])
        return {'ok': True, 'rows': resolved['rows'], 'truncated': truncated}

    async def _fetch_settlement_side(self, trade_date_kst: str, trd_clsf: str) -> Dict[str, Any]:
        """한 매매구분의 하루치 정산 행. 연속조회는 `_collect_tr_pages` 를 따른다. 같은 키가 또 오면 그 페이지를 버리고 잘렸다고 표시한다."""
        try:
            result = await self._collect_tr_pages(KBSEC_TR['SETTLEMENT_KR'], {
                'trd_dt': trade_date_kst,
                'clsf': KBSEC_SETTLE_CLSF['BY_PRICE'],
                'trd_clsf': trd_clsf,
                # KB 공식 예제가 결제일자에 매매일자와 같은 값을 넣는다. 실측상 필터가 아니다. 빈 값으로 보내도 같은 행 수가 온다.
                'stmt_dt': trade_date_kst,
            }, parse_kbsec_domestic_settlement_row, self.options['settlementMaxPages'], pick_settlement_grid)
        except Exception as err:
            logger.warning('[kbsec] 국내 정산 조회 실패 — 추정치를 유지한다(0건 아님): tradeDateKst=%s trdClsf=%s err=%s', trade_date_kst, trd_clsf, err)
            return {'ok': False, 'error': str(err)}
        if result['truncated']:
            logger.warning('[kbsec] 정산이 잘렸다 — 그룹 합계가 모자랄 수 있다: tradeDateKst=%s trdClsf=%s rows=%s', trade_date_kst, trd_clsf, len(result['rows']))
        return {'ok': True, 'rows': result['rows'], 'truncated': result['truncated']}

    async def fetch_overseas_settlements(self, start_date_us: str, end_date_us: str) -> Dict[str, Any]:
        """해외 구간 정산 행(`SPQM2205`, 매매가정산현황). 결과 모양은 `fetch_domestic_settlements` 와 같고 행은 USD 축이다. 국내와 호출 모양이 다르다.

        1. 구간 조회다. `strt_ordr_dt`~`end_ordr_dt` 라 하루씩 부를 이유가 없다.
        2. 전체(`99`)를 한 번에 부른다. 국내 `9` 는 잘린 부분집합이지만 해외 `99` 는 정상 완결한다.
        3. 매매구분이 두 자리다(`99`/`01`/`02`). 국내의 `9` 를 보내면 1861(조회할 자료가 없습니다)이 와서 거부가 "거래 없음"과 똑같아 보인다.

        통화 축은 외화(USD)다. 원화 축은 같은 행을 환산해 주지만 세금 필드를 채우지 않는다. USD 가 아닌 행과 검산에 실패한 묶음은 버린다.
        `start_date_us`·`end_date_us` 는 시작·종료 주문일자 `YYYYMMDD` 로, 미국 현지 일자다.
        """
        try:
            # 같은 키가 또 오면 앞 페이지와 같은 내용이다. `_collect_tr_pages` 는 그 페이지를 버린다. 담으면 비용이 몇 배로 부풀고 완주한 것처럼 보인다.
            result = await self._collect_tr_pages(KBSEC_TR['SETTLEMENT_US'], {
                'strt_ordr_dt': start_date_us,
                'end_ordr_dt': end_date_us,
                # 거래소·종목·ISO 는 비워 전체를 받는다(명세상 선택 필드).
                'frgn_krx_ccd': '',
                'trd_clsf': KBSEC_OVERSEAS_SETTLE_TRD_CLSF['ALL'],
                'stnd_is_cd': '',
                'iso_cd': '',
                # 합계 입력칸. 조회에는 빈 값으로 보낸다.
                's_stmt_amt_sum_p4': '',
                'b_stmt_amt_sum_p4': '',
                'tl_s_ccls_q_p6': '',
                'tl_b_ccls_q_p6': '',
                'fcrncy_fee_p4': '',
                'krw_unty_mgn_rqst_f': KBSEC_OVERSEAS_SETTLE_FX_AXIS['FOREIGN'],
                'dl_clsf': KBSEC_OVERSEAS_SETTLE_DL_CLSF['ALL'],
            }, parse_kbsec_overseas_settlement_row, self.options['settlementMaxPages'], pick_overseas_settlement_grid)
        except Exception as err:
            logger.warning('[kbsec] 해외 정산 조회 실패 — 추정치를 유지한다(0건 아님): startDateUs=%s endDateUs=%s err=%s', start_date_us, end_date_us, err)
            return {'ok': False, 'error': str(err)}
        resolved = kbsec_resolve_overseas_settlement_rows(result['rows'])
        if resolved['inconsistent'] > 0:
            logger.warning('[kbsec] 해외 정산 묶음 검산 실패 — 필드 대조 필요(그 묶음은 버렸다): startDateUs=%s endDateUs=%s inconsistent=%s kept=%s',
                           start_date_us, end_date_us, resolved['inconsistent'], len(resolved['rows']))
        if resolved['foreignCurrency'] > 0:
            logger.warning('[kbsec] 해외 정산에 USD 아닌 행이 있다 — 축이 다른 금액이라 버렸다: startDateUs=%s endDateUs=%s foreignCurrency=%s', start_date_us,
                           end_date_us, resolved['foreignCurrency'])
        if result['truncated']:
            logger.warning('[kbsec] 해외 정산이 잘렸다 — 그룹 합계가 모자랄 수 있다: startDateUs=%s endDateUs=%s rows=%s', start_date_us, end_date_us,
                           len(resolved['rows']))
        # 원화 축 — aplc_exch_r(적용환율)은 원화 축에서만 0 아닌 값으로 온다(#5783 실측). 세금 필드는
        # 채우지 않으므로 fx 만 뽑아 외화 행에 덧댄다. 조회가 실패하면 fx 0(모름)으로 진행한다.
        try:
            fx_result = await self._collect_tr_pages(KBSEC_TR['SETTLEMENT_US'], {
                'strt_ordr_dt': start_date_us,
                'end_ordr_dt': end_date_us,
                'frgn_krx_ccd': '',
                'trd_clsf': KBSEC_OVERSEAS_SETTLE_TRD_CLSF['ALL'],
                'stnd_is_cd': '',
                'iso_cd': '',
                's_stmt_amt_sum_p4': '',
                'b_stmt_amt_sum_p4': '',
                'tl_s_ccls_q_p6': '',
                'tl_b_ccls_q_p6': '',
                'fcrncy_fee_p4': '',
                'krw_unty_mgn_rqst_f': KBSEC_OVERSEAS_SETTLE_FX_AXIS['KRW'],
                'dl_clsf': KBSEC_OVERSEAS_SETTLE_DL_CLSF['ALL'],
            }, parse_kbsec_overseas_settlement_row, self.options['settlementMaxPages'], pick_overseas_settlement_grid)
            attached = kbsec_attach_overseas_applied_fx(resolved['rows'], fx_result['rows'])
            if attached > 0:
                logger.info('[kbsec] 해외 정산 행에 적용환율(aplc_exch_r)을 덧대었다: startDateUs=%s endDateUs=%s attached=%s',
                            start_date_us, end_date_us, attached)
        except Exception as err:
            logger.warning('[kbsec] 해외 정산 원화 축 조회 실패 — 적용환율 없이 진행한다: startDateUs=%s endDateUs=%s err=%s',
                           start_date_us, end_date_us, err)
        return {'ok': True, 'rows': resolved['rows'], 'truncated': result['truncated']}

    # ============ 확장 조회 ============

    def _kbsec_code(self, method: str, name: str, value: Any, table: Dict[str, str]) -> str:
        """확장 조회의 코드 인자를 명세의 코드로 바꾼다. 값이 없으면 요청 없이 `ArgumentsRequired`, 표에 없는 값이면 요청 없이 `BadRequest` 다.
        코드를 기본값으로 정하지 않는다. 명세는 이 입력들의 예제값을 비워 두거나 뜻과 다르게 채웠다."""
        if value is None:
            raise ArgumentsRequired(f'{self.id} {method}() requires {name}')
        if not isinstance(value, str) or value not in table:
            raise BadRequest(f"{self.id} {method}() {name} 값을 지원하지 않는다: {fn.js_string(value)} ({', '.join(table)})")
        return table[value]

    def _overseas_pnl_codes(self, method: str, options: Optional[Dict[str, Any]]) -> Dict[str, str]:
        """해외 매매손익이 받는 세 필수 입력(증거금구분·기준통화·환율적용)의 코드."""
        if options is None:
            raise ArgumentsRequired(f'{self.id} {method}() requires marginType, currencyBasis and exchangeRate')
        return {
            'margin': self._kbsec_code(method, 'marginType', options.get('marginType'), KBSEC_MARGIN_TYPE_CODE),
            'currency': self._kbsec_code(method, 'currencyBasis', options.get('currencyBasis'), KBSEC_CURRENCY_BASIS_CODE),
            'rate': self._kbsec_code(method, 'exchangeRate', options.get('exchangeRate'), KBSEC_EXCHANGE_RATE_BASIS_CODE),
        }

    async def fetch_overseas_stock_master(self, symbol: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """해외 종목 마스터(`SIAM4983`, 종목관리). 응답 필드는 ISO코드, SEDOL, 해외거래소, 통화, 호가단위, 매매단위, 소수점매매 여부, 매매제한이다.

        `symbol` 은 통합 심볼(`NVDA/USD`)이나 티커다. 공식 샘플의 입력은 표준종목코드(`stnd_is_cd`) 한 필드이고 그 자리에 **티커**를 넣는다(실계좌에서 확인하지 못했다).
        없으면 요청 전에 `ArgumentsRequired`, 국내 종목이면 `NotSupported` 다. `params` 로 입력표의 다른 필드를 더 줄 수 있다(입력 이름에 드는 키만 문자열로 보내고
        나머지는 버리고 경고한다). `stnd_is_cd` 는 `symbol` 로 정하므로 `params` 로 덮지 못한다. 값이 전부 빈 행은 거르고, 걸러낸 뒤 행이 없으면 빈 목록이다.
        행의 `code` 는 출력의 `symbl_is_cd`(티커)를 먼저 읽는다. `standardCode` 는 출력의 `stnd_is_cd`(예 `US67066G1040`)다. `fractional` 은 `dcml_trd_f` 원문이다 —
        값의 뜻이 명세에 없다. 공식 샘플에서 소수점 매매가 되는 종목이 `'1'` 이었고, 빈 행의 값은 공백 1자다. 이 메서드의 결과로 `fetch_markets` 나 `has` 를 채우지 않는다.
        """
        params = {} if params is None else params
        if symbol is None or fn.js_string(symbol).strip() == '':
            raise ArgumentsRequired(f'{self.id} fetchOverseasStockMaster() requires a symbol argument')
        market = self.market(symbol)
        if not self._is_us(market):
            raise NotSupported(f'{self.id} fetchOverseasStockMaster() 는 미국 종목만 지원한다: {symbol}')
        inputs = KBSEC_TR_INPUTS[KBSEC_TR['MASTER_OVERSEAS']]
        request: Dict[str, Any] = {}
        ignored: List[str] = []
        for key, value in params.items():
            if key == 'stnd_is_cd':
                continue
            if key not in inputs:
                ignored.append(key)
            elif value is not None:
                request[key] = fn.js_string(value)
        if len(ignored) > 0:
            logger.warning('[kbsec] 종목관리 입력 필드 이름에 없는 params 키를 보내지 않았다: trCode=%s ignored=%s', KBSEC_TR['MASTER_OVERSEAS'], ignored)
        request['stnd_is_cd'] = market['id']
        body = await self._call_tr(KBSEC_TR['MASTER_OVERSEAS'], request, True)
        grid = pick_grid(body, lambda first: 'shrt_is_cd' in first or 'stnd_is_cd' in first)
        out: List[Dict[str, Any]] = []
        for row in drop_blank_rows(KBSEC_TR['MASTER_OVERSEAS'], grid['rows']):
            code = pick_str(row, 'symbl_is_cd', 'shrt_is_cd')
            currency = pick_str(row, 'dl_crncy_cd', 'crncy_cd')
            out.append({
                'symbol': f'{code}/USD' if code != '' and currency == 'USD' else None,
                'code': code,
                'standardCode': pick_str(row, 'stnd_is_cd'),
                'name': pick_str(row, 'hngl_is_nm'),
                'englishName': pick_str(row, 'eng_is_nm'),
                'exchange': pick_str(row, 'frex_cd', 'frgn_stk_krx_cd'),
                'currency': currency,
                'fractional': pick_str(row, 'dcml_trd_f'),
                'info': row,
            })
        return out

    async def fetch_total_asset_valuation(self, query: Dict[str, Any], params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """총 자산평가 내역(`SSQM0009`). 조회구분(`inquiryBy`), 조회기준(`basis`), 유가증권구분(`securities`)이 모두 필수 입력이고 명세에 기본값이 없어 하나라도
        빠지면 요청 없이 `ArgumentsRequired` 다. 상장폐지종목제외여부(`lstng_dscnt_is_xcl_f`)와 설명이 없는 입력은 비워 보낸다. 조회일자는 `date`(ms)를 주면 한국 날짜로 보낸다.

        머리 필드와 행을 읽는다. 고객명, 계좌번호, 계좌별명은 통합 필드로 올리지 않고 `info` 에만 둔다. 연속키가 없어 한 번만 부른다.
        실계좌(2026-09-24)에서 이 계좌는 API 권한이 없었다(I446). 권한이 있는 계좌에서 확인하지 못했고, 고객이 조회구분에 무엇을 보내야 하는지 명세에 없다.
        """
        method = 'fetchTotalAssetValuation'
        if query is None:
            raise ArgumentsRequired(f'{self.id} {method}() requires inquiryBy, basis and securities')
        date = query.get('date')
        body = await self._call_tr(KBSEC_TR['ASSET_VALUATION_TOTAL'], self.extend({
            'inq_clsf': self._kbsec_code(method, 'inquiryBy', query.get('inquiryBy'), KBSEC_INQUIRY_BY_CODE),
            'inq_std_clsf': self._kbsec_code(method, 'basis', query.get('basis'), KBSEC_VALUATION_BASIS_CODE),
            'scrts_ccd': self._kbsec_code(method, 'securities', query.get('securities'), KBSEC_VALUATION_SECURITIES_CODE),
            'inq_dt': kst_ymd(date) if date is not None else '',
            'lstng_dscnt_is_xcl_f': '',
        }, params), True)
        return {
            'date': pick_str(body, 'inq_dt'),
            'time': pick_str(body, 'inq_micro_ttm'),
            'customerGradeName': pick_str(body, 'cs_grd_nm'),
            'investmentProfileName': pick_str(body, 'cs_invst_dspstn_nm'),
            'recommendableName': pick_str(body, 'invst_rcmnd_psbl_f_nm'),
            'infoProvisionName': pick_str(body, 'info_ofr_clsf_nm'),
            'title': pick_str(body, 'title'),
            'rows': [{
                'code': pick_str(row, 'is_cd'),
                'name': pick_str(row, 'is_nm'),
                'productTypeName': pick_str(row, 'gds_typ_dtls_nm'),
                'securitiesKindName': pick_str(row, 'scrts_knd_nm'),
                'quantity': pick_num(row, 'blnc_q'),
                'averagePrice': pick_num(row, 'byng_avr_prc_p6'),
                'purchaseAmount': pick_num(row, 'byng_amt'),
                'valuationAmount': pick_num(row, 'val_amt'),
                'price': pick_num(row, 'now_prc_p6'),
                'pnl': pick_num(row, 'val_pl'),
                'pnlRate': pick_num(row, 'val_yld_p2'),
                'weight': pick_num(row, 'val_sgrvt_p2'),
                'info': row,
            } for row in pick_array(body)],
            'info': body,
        }

    async def fetch_holding_quantities(self, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """국내 보유주식별 수량(`SSQM1801`). 내부 잔고 조회가 쓰는 호출과 같다 — 조회구분 `1`, 시장시간구분 `1`(정규시장)이고, 다음키(`nxt_key`)를 끝까지 따라간다.
        주문가능수량(`orderable`)과 일반수량(`general`)만 주고, 두 값의 관계(매도 뒤 결제대기 등)는 해석하지 않는다. 해석은 `fetch_balance` 가 한다.
        연속조회가 상한(`options['holdingsMaxPages']`)에 걸려 목록이 잘렸으면 일부만 돌려주지 않고 `BadResponse` 다.
        `params` 는 요청 본문에 합친다(기본 입력을 덮을 수 있다).
        """
        def parse(row: Dict[str, Any]) -> Dict[str, Any]:
            code = kbsec_normalize_code(pick_str(row, 'is_no'))
            return {
                'symbol': f'{code}/KRW',
                'code': code,
                'name': pick_str(row, 'is_nm'),
                'orderable': pick_num(row, 'ordr_psbl_q'),
                'general': pick_num(row, 'gnrl_q'),
                'info': row,
            }

        result = await self._collect_tr_pages(KBSEC_TR['HOLDINGS'], self.extend({
            'inq_clsf': KBSEC_INQ_STOCK, 'mkt_tm_ccd': KBSEC_SESSION_REGULAR,
        }, params), parse, None, pick_array, 'nxt_key', True)
        if result['truncated']:
            raise BadResponse(f"{self.id} 보유주식 연속조회가 상한(options.holdingsMaxPages)에 걸려 목록이 잘렸다({len(result['rows'])}행). 일부만 돌려주지 않는다")
        return result['rows']

    async def fetch_overseas_pnl_today(self, date: int, options: Dict[str, Any], params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """해외 당일매매손익(`SPQM2206`). `date`(ms)를 **미국 현지 일자**로 바꿔 보낸다(해외 정산 `SPQM2205` 와 같은 날짜 변환).

        증거금구분(`marginType`), 기준통화(`currencyBasis`), 환율적용(`exchangeRate`)은 필수이고 기본값이 없다. 빠지면 요청 없이 `ArgumentsRequired` 다.
        **금액의 통화는 `currencyBasis` 가 정한다.** 종목 행에 통화코드가 없고 통화로 환산하지 않으므로 결과에 `currencyBasis` 를 함께 싣는다.
        거래구분은 `tradeType` 이고 기본은 전체다. 해외거래소구분코드와 표준종목코드는 비워 보내 전체를 받는다.

        응답에 같은 필드 이름을 가진 그리드가 여럿이라 첫 배열을 집지 않는다. 종목 행은 `shrt_is_cd` 가 있는 그리드에서, 시장별 그리드는 통화코드는
        있고 종목코드는 없는 그리드에서 읽는다. 값이 전부 빈 행은 거르고 경고한다(실계좌 2026-09-24 에 매매가 없는 날 I749 와 빈 행 89개가 왔다).
        머리(`summary`)와 시장별 그리드(`markets`)는 원문이고 첫 쪽 기준이다. 연속조회는 끝까지 따라가고 상한에 걸리면 `truncated` 다.
        실계좌에서 값이 있는 응답을 확인하지 못했다(그날은 매매가 없었다).
        """
        params = {} if params is None else params
        method = 'fetchOverseasPnlToday'
        if date is None:
            raise ArgumentsRequired(f'{self.id} {method}() requires a date argument')
        codes = self._overseas_pnl_codes(method, options)
        trade_type_option = options.get('tradeType')
        trade_type = self._kbsec_code(method, 'tradeType', trade_type_option if trade_type_option is not None else 'all', KBSEC_PNL_TRADE_TYPE_CODE)
        first: Dict[str, Any] = {}

        def rows_of(body: Dict[str, Any]) -> List[Dict[str, Any]]:
            first.setdefault('body', body)
            return pick_grid(body, lambda head: 'shrt_is_cd' in head)['rows']

        result = await self._collect_tr_pages(KBSEC_TR['PNL_TODAY_US'], self.extend({
            'ordr_dt': et_ymd(date),
            'frgn_krx_ccd': '',
            'stnd_is_cd': '',
            'std_crncy_f': codes['currency'],
            'exch_r_aplc_f': codes['rate'],
            'frgn_stk_mgn_ccd': codes['margin'],
            'dl_clsf': trade_type,
        }, params), lambda row: row, None, rows_of, 'nxt_key', True)
        head = first.get('body') or {}
        rows: List[Dict[str, Any]] = []
        for row in drop_blank_rows(KBSEC_TR['PNL_TODAY_US'], result['rows']):
            code = pick_str(row, 'shrt_is_cd')
            rows.append({
                'symbol': f'{code}/USD' if code != '' and pick_str(row, 'frgn_krx_ccd') == 'US' else None,
                'code': code,
                'name': pick_str(row, 'shrt_is_nm'),
                'quantity': pick_num(row, 'ccls_q_p6'),
                'price': pick_num(row, 'frgn_ccls_prc_p6'),
                'averagePrice': pick_num(row, 'byng_avr_prc_p6'),
                'pnl': pick_num(row, 'fcrncy_pl_amt_p2'),
                'info': row,
            })
        return {
            'currencyBasis': options.get('currencyBasis'),
            'marginType': options.get('marginType'),
            'summary': kbsec_raw_fields(head),
            'markets': pick_grid(head, lambda grid: 'crncy_cd' in grid and 'shrt_is_cd' not in grid)['rows'],
            'rows': rows,
            'truncated': result['truncated'],
            'info': head,
        }

    async def fetch_overseas_pnl_period(self, since: int, until: int, options: Dict[str, Any], params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """해외 기간별매매손익(`SPQM2207`). `since`와 `until`(ms)을 **미국 현지 일자**로 바꿔 보낸다. 둘 다 필수다.
        필수 입력(증거금구분, 기준통화, 환율적용)과 금액의 통화는 `fetch_overseas_pnl_today` 와 같다. 거래구분(`dl_clsf`)은 명세에 설명이 없어 `tradeType` 을
        주지 않으면 비워 보낸다. 주면 `SPQM2206` 설명의 코드표(0 전체, 1 일반, 2 소수점)를 쓴다. 이 TR 에서 그 뜻인지는 확인하지 못했다.

        행(일자·시장별)은 주문일자(`ordr_dt`)가 있는 그리드에서 읽고, 시장별 합계 그리드는 `markets` 에 원문으로 둔다. 값이 전부 빈 행은 거르고 경고한다.
        **I749(해외주식 매매손익 내역이 없습니다)가 업무 오류(`processFlag B`)로 오면 빈 결과로 보지 않고 그대로 던진다.** 실계좌(2026-09-24)에서 체결이 93건
        있는 30일 구간을 입력을 바꿔 여섯 번 불러도 모두 이 오류였고, 어떤 입력이 행을 주는지 확인하지 못했다.
        """
        params = {} if params is None else params
        method = 'fetchOverseasPnlPeriod'
        if since is None:
            raise ArgumentsRequired(f'{self.id} {method}() requires a since argument')
        if until is None:
            raise ArgumentsRequired(f'{self.id} {method}() requires an until argument')
        codes = self._overseas_pnl_codes(method, options)
        trade_type_option = options.get('tradeType')
        trade_type = self._kbsec_code(method, 'tradeType', trade_type_option, KBSEC_PNL_TRADE_TYPE_CODE) if trade_type_option is not None else ''
        first: Dict[str, Any] = {}

        def rows_of(body: Dict[str, Any]) -> List[Dict[str, Any]]:
            first.setdefault('body', body)
            return pick_grid(body, lambda head: 'ordr_dt' in head)['rows']

        result = await self._collect_tr_pages(KBSEC_TR['PNL_PERIOD_US'], self.extend({
            'strt_ordr_dt': et_ymd(since),
            'end_ordr_dt': et_ymd(until),
            'frgn_krx_ccd': '',
            'stnd_is_cd': '',
            'std_crncy_f': codes['currency'],
            'exch_r_aplc_f': codes['rate'],
            'frgn_stk_mgn_ccd': codes['margin'],
            'dl_clsf': trade_type,
        }, params), lambda row: row, None, rows_of, 'nxt_key', True)
        head = first.get('body') or {}
        rows = [{
            'date': pick_str(row, 'ordr_dt'),
            'marketName': pick_str(row, 'mkt_clsf_nm'),
            'exchange': pick_str(row, 'frgn_krx_ccd'),
            'currency': pick_str(row, 'crncy_cd'),
            'buyCost': pick_num(row, 'b_svcst1_p2'),
            'sellCost': pick_num(row, 's_svcst1_p2'),
            'tax': pick_num(row, 'frgn_dl_tx_p4'),
            'tradePnl': pick_num(row, 'fcrncy_trd_pl_sum_p2'),
            'profitPnl': pick_num(row, 'fcrncy_prft_pl_sum_p2'),
            'info': row,
        } for row in drop_blank_rows(KBSEC_TR['PNL_PERIOD_US'], result['rows'])]
        return {
            'currencyBasis': options.get('currencyBasis'),
            'marginType': options.get('marginType'),
            'summary': kbsec_raw_fields(head),
            'markets': pick_grid(head, lambda grid: 'crncy_cd' in grid and 'ordr_dt' not in grid)['rows'],
            'rows': rows,
            'truncated': result['truncated'],
            'info': head,
        }

    async def _on_order_date(self, since: Int, request: Callable[[str], Awaitable[Any]]) -> Any:
        """조회일자를 정해 `request` 를 부른다. `since` 가 있으면 그 한국 날짜로, 없으면 KB 영업일 기준 오늘로 부른다(휴장일이면 `_call_on_business_date` 가 되감는다)."""
        return await request(kst_ymd(since)) if since is not None else await self._call_on_business_date(request)

    def _domestic_symbol_of(self, raw: str) -> Optional[str]:
        """국내 종목 코드(표준종목코드·ISIN 도 받는다)를 통합 심볼로. 국내 종목 모양이 아니면 `None` 이다."""
        code = kbsec_normalize_code(raw)
        return f'{code}/KRW' if code != '' and kbsec_market_of(code) == 'KR' else None

    async def fetch_order_execution_status(self, since: Int = None, options: Optional[Dict[str, Any]] = None,
                                           params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """주문체결현황(`SSQM0832`). 체결, 미체결, 전체를 `options['filter']`(기본 전체)로, 조회 범위를 `options['scope']`(기본 전체)로 고른다. 조회일자는 `since`(ms)의 한국
        날짜이고 없으면 한국 영업일 기준 오늘이다. 연속구분(`cn_clsf`)은 첫 쪽 `0`, 다음 쪽부터 `1` 이고 다음키(`nxt_key`)로 끝까지 따라간다(상한에 걸리면 `truncated`).
        결과는 `{'rows', 'truncated'}` 다.

        행은 원문(`info`)과 뜻이 분명한 필드(주문번호, 종목, 방향, 수량, 가격)다. 통합 미체결 조회(`fetch_open_orders`)는 이 TR 을 쓰지 않는다(`SSQM2341` 이다).
        권한이 없는 계정은 I446 이다(실계좌 2026-09-24). 첫 I446 뒤에는 이 인스턴스가 요청 없이 같은 오류를 다시 던진다.
        """
        method = 'fetchOrderExecutionStatus'
        options = {} if options is None else options
        params = {} if params is None else params
        filter_option, scope_option = options.get('filter'), options.get('scope')
        ccd = self._kbsec_code(method, 'filter', filter_option if filter_option is not None else 'all', KBSEC_EXECUTION_FILTER_CODE)
        inq_ccd = self._kbsec_code(method, 'scope', scope_option if scope_option is not None else 'all', KBSEC_EXECUTION_SCOPE_CODE)

        def parse(row: Dict[str, Any]) -> Dict[str, Any]:
            # 주문시간이 6자리 숫자(`HHMMSS`)가 아니면 그날 0시로 채우지 않고 비운다.
            return self.extend(self.ms_stamp(kbsec_strict_kst_timestamp(pick_str(row, 'ordr_dt'), pick_str(row, 'ordr_tm'))), {
                'id': pick_str(row, 'ordr_no'),
                'symbol': self._domestic_symbol_of(pick_str(row, 'stnd_is_cd')),
                'name': pick_str(row, 'hngl_shrt_nm'),
                'side': _kbsec_two_digit_side(pick_str(row, 'trd_dl_ccd')),
                'amount': pick_num(row, 'ordr_q'),
                'filled': pick_num(row, 'tl_ccls_q'),
                'remaining': pick_num(row, 'nccls_q'),
                'price': pick_num(row, 'ordr_uprc'),
                'average': pick_num(row, 'mkti_ccls_uprc'),
                'info': row,
            })

        async def request(ordr_dt: str) -> Dict[str, Any]:
            return await self._collect_tr_pages(KBSEC_TR['ORDERS_KR'], self.extend({
                'ccd': ccd, 'inq_ccd': inq_ccd, 'cn_clsf': KBSEC_CONT_FIRST, 'ordr_dt': ordr_dt,
            }, params), parse, None, pick_array, 'nxt_key', True)

        return cast(Dict[str, Any], await self._on_order_date(since, request))

    async def fetch_realtime_order_executions(self, since: Int = None, options: Optional[Dict[str, Any]] = None,
                                              params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """실시간 주식 체결·미체결(`SSQM0833`). `options` 의 `filter`(기본 전체), `side`(기본 전체), `sort`(기본 내림차순)와 종목(`symbol`, 국내만, 없으면 전체)을 고른다.
        조회일자는 `since`(ms)의 한국 날짜이고 없으면 한국 영업일 기준 오늘이다. 특화주문구분(`spclz_ordr_ccd`, 퇴직연금 계좌용)과 주문번호는 비워 보낸다.

        **연속키가 없어 한 번만 부른다. 결과가 잘려도 알 수 없다.** 머리(`summary`)의 총주문수량, 총체결수량과 행의 합을 맞춰 보는 것은 호출하는 쪽이 한다.
        권한이 없는 계정은 I446 이다(실계좌 2026-09-24). 첫 I446 뒤에는 이 인스턴스가 요청 없이 같은 오류를 다시 던진다.
        """
        method = 'fetchRealtimeOrderExecutions'
        options = {} if options is None else options
        params = {} if params is None else params
        filter_option, side_option, sort_option = options.get('filter'), options.get('side'), options.get('sort')
        ccls = self._kbsec_code(method, 'filter', filter_option if filter_option is not None else 'all', KBSEC_REALTIME_FILTER_CODE)
        trd = self._kbsec_code(method, 'side', side_option if side_option is not None else 'all', KBSEC_REALTIME_SIDE_CODE)
        srt = self._kbsec_code(method, 'sort', sort_option if sort_option is not None else 'desc', KBSEC_REALTIME_SORT_CODE)
        is_cd = ''
        if options.get('symbol') is not None:
            market = self.market(options['symbol'])
            if self._is_us(market):
                raise NotSupported(f"{self.id} {method}() 는 국내 종목만 지원한다: {options['symbol']}")
            is_cd = market['id'] or ''

        async def request(ordr_dt: str) -> Dict[str, Any]:
            return await self._call_tr(KBSEC_TR['REALTIME_EXECUTIONS_KR'], self.extend({
                'is_cd': is_cd, 'ccls_clsf': ccls, 'trd_clsf': trd, 'srt_clsf': srt, 'ordr_dt': ordr_dt, 'ordr_no': '', 'spclz_ordr_ccd': '',
            }, params), True)

        body = cast(Dict[str, Any], await self._on_order_date(since, request))
        return {
            'summary': kbsec_raw_fields(body),
            'rows': [{
                'id': pick_str(row, 'ordr_no'),
                'originalId': pick_str(row, 'orgn_ordr_no'),
                'symbol': self._domestic_symbol_of(pick_str(row, 'is_cd')),
                'name': pick_str(row, 'is_nm'),
                'side': _kbsec_two_digit_side(pick_str(row, 'trd_dl_ccd')),
                'amount': pick_num(row, 'ordr_q'),
                'price': pick_num(row, 'ordr_prc'),
                'filled': pick_num(row, 'ccls_q'),
                'filledPrice': pick_num(row, 'ccls_prc'),
                'remaining': pick_num(row, 'nccls_rv'),
                'time': pick_str(row, 'ordr_ttm'),
                'info': row,
            } for row in pick_array(body)],
            'info': body,
        }

    async def fetch_currency_deposits(self, options: Dict[str, Any], params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """계좌예수금변동현황(`SPQM2220`). 통화별 외화예수금과 익일·익익일·익익익일 예수금을 준다. 환율적용(`exchangeRate`)이 필수이고 기본값이 없다
        (명세의 예제값이 비어 있다). 빠지면 요청 없이 `ArgumentsRequired` 다. 통화별 그리드는 `fcrncy_ndy_tfnd_p2` 가 있는 그리드에서 읽고, 머리의 배열이 아닌
        필드는 `summary` 원문이다. 연속키가 없어 한 번만 부른다. 실계좌(2026-09-24)에서 이 계좌는 API 권한이 없었다(I446). 값이 있는 응답을 확인하지 못했다.
        """
        method = 'fetchCurrencyDeposits'
        if options is None:
            raise ArgumentsRequired(f'{self.id} {method}() requires exchangeRate')
        body = await self._call_tr(KBSEC_TR['DEPOSIT_CHANGES_US'], self.extend({
            'exch_r_aplc_f': self._kbsec_code(method, 'exchangeRate', options.get('exchangeRate'), KBSEC_EXCHANGE_RATE_BASIS_CODE),
        }, params), True)
        return {
            'summary': kbsec_raw_fields(body),
            'rows': [{
                'currency': pick_str(row, 'crncy_cd'),
                'deposit': pick_num(row, 'fcrncy_tfnd'),
                'depositD1': pick_num(row, 'fcrncy_ndy_tfnd_p2'),
                'depositD2': pick_num(row, 'fcrncy_nxt_ndy_tfnd_p2'),
                'depositD3': pick_num(row, 'fcrncy_nxt_nxt_ndy_tfnd_p2'),
                'settlement': pick_num(row, 'fcrncy_stmt_amt'),
                'info': row,
            } for row in pick_grid(body, lambda head: 'fcrncy_ndy_tfnd_p2' in head)['rows']],
            'info': body,
        }

    async def fetch_overseas_balance_valuation(self, options: Dict[str, Any], params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """계좌잔고 평가(통화별예수금, `SPQO2226`). 기준통화(`currencyBasis`)와 환율적용(`exchangeRate`)이 필수이고 기본값이 없다. 빠지면 요청 없이
        `ArgumentsRequired` 다. **금액의 통화는 `currencyBasis` 가 정하며** 결과에 함께 싣는다. 연속여부(`cn_f`)는 비워 보낸다.
        통화별 그리드는 `crncy_clsf_nm` 이 있는 그리드에서 읽고, 머리의 배열이 아닌 필드(총자산 환산평가금액 등)는 `summary` 원문이다. 연속키가 없어 한 번만 부른다.
        `fetch_balance` 가 쓰는 `SPQM2226` 과 별개 TR 이고 `fetch_balance` 는 이 TR 을 부르지 않는다. 실계좌(2026-09-24)에서 이 계좌는 API 권한이 없었다(I446).
        """
        method = 'fetchOverseasBalanceValuation'
        if options is None:
            raise ArgumentsRequired(f'{self.id} {method}() requires currencyBasis and exchangeRate')
        body = await self._call_tr(KBSEC_TR['BALANCE_VALUATION_US'], self.extend({
            'std_crncy_f': self._kbsec_code(method, 'currencyBasis', options.get('currencyBasis'), KBSEC_CURRENCY_BASIS_CODE),
            'exch_r_aplc_f': self._kbsec_code(method, 'exchangeRate', options.get('exchangeRate'), KBSEC_EXCHANGE_RATE_BASIS_CODE),
            'cn_f': '',
        }, params), True)
        return {
            'currencyBasis': options.get('currencyBasis'),
            'summary': kbsec_raw_fields(body),
            'rows': [{
                'currencyName': pick_str(row, 'crncy_clsf_nm'),
                'deposit': pick_num(row, 'tfnd'),
                'margin': pick_num(row, 'mgn_p2'),
                'orderable': pick_num(row, 'ordr_psbl_amt_p2'),
                'withdrawable': pick_num(row, 'o_amt_psbl_amt_p2'),
                'depositValuation': pick_num(row, 'tfnd_val_amt'),
                'exchangeRate': pick_num(row, 'std_exch_r'),
                'info': row,
            } for row in pick_grid(body, lambda head: 'crncy_clsf_nm' in head)['rows']],
            'info': body,
        }

    # 생성자가 붙이는 camelCase 별칭을 타입 검사기에 알린다. 빠지거나 남는 줄은 test_base.py 가 잡는다.
    if TYPE_CHECKING:
        handleErrors = handle_errors
        priceToPrecision = price_to_precision
        fetchInvestorTrading = fetch_investor_trading
        fetchStocks = fetch_stocks
        fetchTradingRestriction = fetch_trading_restriction
        fetchStockWarnings = fetch_stock_warnings
        fetchForeignBrokers = fetch_foreign_brokers
        fetchProgramTradingTrend = fetch_program_trading_trend
        fetchMarketOverview = fetch_market_overview
        fetchRankings = fetch_rankings
        fetchExchangeRates = fetch_exchange_rates
        fetchWorldIndices = fetch_world_indices
        fetchCompanyProfile = fetch_company_profile
        fetchMarketFundFlow = fetch_market_fund_flow
        fetchNewHighLow = fetch_new_high_low
        fetchInvestorRanking = fetch_investor_ranking
        fetchThemeGroups = fetch_theme_groups
        fetchSectorRanking = fetch_sector_ranking
        fetchOverseasRankings = fetch_overseas_rankings
        fetchHolidays = fetch_holidays
        fetchTicker = fetch_ticker
        parseTicker = parse_ticker
        fetchOrderBook = fetch_order_book
        fetchOHLCV = fetch_ohlcv
        parseOHLCV = parse_ohlcv
        fetchOverseasCandles = fetch_overseas_candles
        fetchTrades = fetch_trades
        fetchTradingFee = fetch_trading_fee
        fetchMarketCalendar = fetch_market_calendar
        refreshMarketCalendar = refresh_market_calendar
        fetchOpenOrders = fetch_open_orders
        fetchOrders = fetch_orders
        fetchClosedOrders = fetch_closed_orders
        fetchCanceledOrders = fetch_canceled_orders
        parseOrder = parse_order
        fetchOrder = fetch_order
        fetchOverseasOrderStatus = fetch_overseas_order_status
        fetchMyTrades = fetch_my_trades
        parseTrade = parse_trade
        fetchBalance = fetch_balance
        parseBalance = parse_balance
        fetchOneMarketMargin = fetch_one_market_margin
        fetchBuyableAmount = fetch_buyable_amount
        fetchOverseasBuyableAmount = fetch_overseas_buyable_amount
        fetchOneMarketBuyingPower = fetch_one_market_buying_power
        fetchOverseasOrderableAmount = fetch_overseas_orderable_amount
        fetchUnrealizedPnl = fetch_unrealized_pnl
        fetchFractionalHoldings = fetch_fractional_holdings
        fetchOverseasFractionalHoldings = fetch_overseas_fractional_holdings
        fetchFractionalBuyableAmount = fetch_fractional_buyable_amount
        fetchFractionalTrades = fetch_fractional_trades
        fetchFractionalOrders = fetch_fractional_orders
        fetchOverseasFractionalOrders = fetch_overseas_fractional_orders
        fetchOverseasFractionalOrderHistory = fetch_overseas_fractional_order_history
        createReservedOrder = create_reserved_order
        cancelReservedOrder = cancel_reserved_order
        fetchReservedOrderResults = fetch_reserved_order_results
        fetchReservedOrders = fetch_reserved_orders
        fetchOverseasReservedOrders = fetch_overseas_reserved_orders
        fetchLedgerEntryDetail = fetch_ledger_entry_detail
        fetchCorporateActions = fetch_corporate_actions
        fetchOverseasOrders = fetch_overseas_orders
        fetchAccountLedger = fetch_account_ledger
        fetchCmaLedger = fetch_cma_ledger
        fetchWithdrawableAmount = fetch_withdrawable_amount
        fetchDepositDetails = fetch_deposit_details
        fetchOneMarketMarginUsage = fetch_one_market_margin_usage
        fetchOneMarketSettlementDetail = fetch_one_market_settlement_detail
        fetchAccountSummary = fetch_account_summary
        fetchRealtimeAssetValuation = fetch_realtime_asset_valuation
        fetchIntegratedBalance = fetch_integrated_balance
        fetchCoupons = fetch_coupons
        fetchRealizedPnl = fetch_realized_pnl
        fetchRealizedPnlDaily = fetch_realized_pnl_daily
        fetchRealizedPnlBySymbol = fetch_realized_pnl_by_symbol
        fetchDomesticSettlements = fetch_domestic_settlements
        fetchOverseasSettlements = fetch_overseas_settlements
        fetchOverseasStockMaster = fetch_overseas_stock_master
        fetchTotalAssetValuation = fetch_total_asset_valuation
        fetchHoldingQuantities = fetch_holding_quantities
        fetchOverseasPnlToday = fetch_overseas_pnl_today
        fetchOverseasPnlPeriod = fetch_overseas_pnl_period
        fetchOrderExecutionStatus = fetch_order_execution_status
        fetchRealtimeOrderExecutions = fetch_realtime_order_executions
        fetchCurrencyDeposits = fetch_currency_deposits
        fetchOverseasBalanceValuation = fetch_overseas_balance_valuation
        fetchMarketableBuyPrice = fetch_marketable_buy_price
        createOrder = create_order
        createTriggerOrder = create_trigger_order
        createMarketBuyOrderWithCost = create_market_buy_order_with_cost
        editOrder = edit_order
        cancelOrder = cancel_order
        cancelAllOrders = cancel_all_orders
        cancelFractionalOrder = cancel_fractional_order
        cancelOverseasFractionalOrder = cancel_overseas_fractional_order
