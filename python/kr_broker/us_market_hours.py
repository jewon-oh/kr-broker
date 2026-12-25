"""NYSE·NASDAQ 정규장(09:30~16:00 ET)과 시장 단계. TypeScript 판 `ts/src/us-market-hours.ts` 와 같다.

미 동부 시각은 TypeScript 판(`Intl` 의 `America/New_York`)처럼 IANA 시간대 자료(`zoneinfo`)로 구해 서머타임을 따른다.
시간대 자료가 없는 환경(tzdata 가 없는 Windows 등)에서는 2007년부터의 미국 서머타임 규칙(3월 둘째 일요일 ~ 11월 첫째 일요일)으로 계산한다.
휴장일은 증권사 캘린더(`market_calendar`)가 알려 준 날짜만 안다. 시각 인자는 UTC 밀리초이고, 생략하면 지금이다.
"""

import calendar
import datetime
import logging
from typing import Any, Dict, NamedTuple, Optional, Sequence

from kr_broker.base import functions as fn
from kr_broker.market_calendar import is_market_closed_day

logger = logging.getLogger('kr_broker')

MARKET_OPEN_HOUR_ET = 9
MARKET_OPEN_MINUTE_ET = 30
MARKET_CLOSE_HOUR_ET = 16
MARKET_CLOSE_MINUTE_ET = 0
# 시초가 동시호가(09:25 ET)와 종가 동시호가(15:50 ET) 시작.
PRE_AUCTION_OPEN_HOUR_ET = 9
PRE_AUCTION_OPEN_MINUTE_ET = 25
CLOSING_AUCTION_OPEN_HOUR_ET = 15
CLOSING_AUCTION_OPEN_MINUTE_ET = 50

# 종가 동시호가는 마감 10분 전에 시작한다(평소 15:50 ET).
CLOSING_AUCTION_LEAD_MIN = 10

# 조기 폐장일(정규장이 13:00 ET 에 끝나는 날)과 마감 시각(자정부터의 분). 키는 ET 달력 날짜 `YYYYMMDD` 다. 표에 없는 날은 16:00 ET 마감이다.
# 연도마다 거래소 공지를 보고 손으로 더한다. 종가 동시호가는 이 날도 마감 10분 전(12:50 ET)에 시작하는 것으로 본다.
# 출처: NYSE Group «2026, 2027 and 2028 Holiday and Early Closings Calendar»(2025-12-23 공개). NYSE Group 시장만 다루는 공지다.
# Nasdaq 의 조기 폐장일은 이 공지에 없다. NYSE 와 같은 날로 보고 같은 표를 쓴다(Nasdaq 공지로 따로 확인하지 못했다).
# 20261127(금) 추수감사절 다음 날, 20261224(목) 크리스마스 이브. 2026-07-03(금)은 독립기념일 대체 휴장이라 조기 폐장이 아니다.
# 20271126(금) 추수감사절 다음 날. 출처: NYSE Group «2027, 2028 and 2029 Holiday and Early Closings Calendar»(2026-12-22 공개)
# https://ir.theice.com/press/news-details/2026/NYSE-Group-Announces-2027-2028-and-2029-Holiday-and-Early-Closings-Calendar/default.aspx
US_EARLY_CLOSE_DAYS: Dict[str, Dict[str, Any]] = {
    '20261127': {'closeMin': 13 * 60, 'note': '추수감사절 다음 날(13:00 ET 조기 폐장)'},
    '20261224': {'closeMin': 13 * 60, 'note': '크리스마스 이브(13:00 ET 조기 폐장)'},
    '20271126': {'closeMin': 13 * 60, 'note': '추수감사절 다음 날(13:00 ET 조기 폐장)'},
}

_ET_ZONE_NAME = 'America/New_York'
_EPOCH_UTC = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)
_MISSING = object()
_et_zone = _MISSING


class EtWallClock(NamedTuple):
    """미 동부 벽시계 시각. `weekday` 는 TypeScript 판처럼 0=일요일 … 6=토요일이다."""
    year: int
    month: int
    day: int
    hour: int
    minute: int
    weekday: int


def _zone():
    """`America/New_York` 시간대. 시간대 자료가 없으면 `None`(처음 한 번 경고한다)."""
    global _et_zone
    if _et_zone is _MISSING:
        try:
            from zoneinfo import ZoneInfo
            _et_zone = ZoneInfo(_ET_ZONE_NAME)
        except Exception:
            logger.warning('[us-market-hours] 시간대 자료(%s)가 없어 미국 서머타임 규칙으로 동부 시각을 계산한다', _ET_ZONE_NAME)
            _et_zone = None
    return _et_zone


def _nth_sunday(year: int, month: int, nth: int) -> int:
    first_weekday = datetime.date(year, month, 1).weekday()  # 월요일 0 … 일요일 6
    return 1 + (6 - first_weekday) % 7 + 7 * (nth - 1)


def _rule_offset(utc: datetime.datetime) -> datetime.timedelta:
    """시간대 자료가 없을 때 쓰는 동부 시각의 UTC 편차. 서머타임은 3월 둘째 일요일 02:00 EST ~ 11월 첫째 일요일 02:00 EDT 다."""
    year = utc.year
    start = datetime.datetime(year, 3, _nth_sunday(year, 3, 2), 7, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(year, 11, _nth_sunday(year, 11, 1), 6, tzinfo=datetime.timezone.utc)
    return datetime.timedelta(hours=-4 if start <= utc < end else -5)


def _to_et_wall_clock(now_ms: int) -> EtWallClock:
    utc = _EPOCH_UTC + datetime.timedelta(milliseconds=now_ms)
    zone = _zone()
    et = utc.astimezone(zone) if zone is not None else (utc + _rule_offset(utc)).replace(tzinfo=None)
    return EtWallClock(et.year, et.month, et.day, et.hour, et.minute, (et.weekday() + 1) % 7)


def et_ymd(now_ms: int) -> str:
    """UTC 밀리초의 미국 동부(ET) 날짜 `YYYYMMDD`. 미국 거래일을 요청에 적을 때 쓴다."""
    et = _to_et_wall_clock(now_ms)
    return f'{et.year:04d}{et.month:02d}{et.day:02d}'


def _is_us_holiday(et: EtWallClock) -> bool:
    """그 동부 날짜가 휴장일인가. 증권사 캘린더가 알려 준 날짜만 안다."""
    if et.weekday in (0, 6):
        return False
    return is_market_closed_day('US', f'{et.year}{et.month:02d}{et.day:02d}')


def us_regular_session_of(ymd: str) -> Dict[str, Any]:
    """ET 날짜 `YYYYMMDD` 의 정규장 시각 `{'preAuctionMin', 'openMin', 'closingAuctionMin', 'closeMin', 'earlyClose'?}`(자정부터의 분).
    표(`US_EARLY_CLOSE_DAYS`)에 있으면 그 날의 마감 시각이고 없으면 평소 시각이다. 휴장 여부는 보지 않는다."""
    early = US_EARLY_CLOSE_DAYS.get(ymd)
    close_min = early['closeMin'] if early is not None else MARKET_CLOSE_HOUR_ET * 60 + MARKET_CLOSE_MINUTE_ET
    session: Dict[str, Any] = {
        'preAuctionMin': PRE_AUCTION_OPEN_HOUR_ET * 60 + PRE_AUCTION_OPEN_MINUTE_ET,
        'openMin': MARKET_OPEN_HOUR_ET * 60 + MARKET_OPEN_MINUTE_ET,
        'closingAuctionMin': close_min - CLOSING_AUCTION_LEAD_MIN,
        'closeMin': close_min,
    }
    if early is not None:
        session['earlyClose'] = early['note']
    return session


def _et_ymd_of(et: EtWallClock) -> str:
    return f'{et.year:04d}{et.month:02d}{et.day:02d}'


def _hhmm(minutes: int) -> str:
    return f'{minutes // 60:02d}:{minutes % 60:02d}'


def get_us_market_phase(now_ms: Optional[int] = None) -> str:
    """미국 시장 단계: `'pre-auction'`(09:25~09:30 ET), `'open'`(09:30~15:50), `'closing-auction'`(15:50~16:00), `'closed'`.
    프리·애프터마켓은 `'closed'` 다."""
    et = _to_et_wall_clock(fn.milliseconds() if now_ms is None else now_ms)
    if et.weekday in (0, 6):
        return 'closed'
    if _is_us_holiday(et):
        return 'closed'
    minutes = et.hour * 60 + et.minute
    session = us_regular_session_of(_et_ymd_of(et))
    if minutes < session['preAuctionMin'] or minutes >= session['closeMin']:
        return 'closed'
    if minutes < session['openMin']:
        return 'pre-auction'
    if minutes < session['closingAuctionMin']:
        return 'open'
    return 'closing-auction'


def us_auction_buy_block_reason(now_ms: int, side: Optional[str]) -> Optional[str]:
    """종가 동시호가(15:50~16:00 ET)의 신규 매수를 막는 사유. 매수가 아니거나 동시호가가 아니면 `None`.
    `options['blockAuctionBuys']` 가 켜졌을 때만 쓴다."""
    if side != 'buy' or get_us_market_phase(now_ms) != 'closing-auction':
        return None
    session = us_regular_session_of(_et_ymd_of(_to_et_wall_clock(now_ms)))
    return (f"종가 동시호가 ({_hhmm(session['closingAuctionMin'])}-{_hhmm(session['closeMin'])} ET, {format_et_wall_clock(now_ms)})"
            ' — 신규 매수 진입 금지 (options.blockAuctionBuys)')


def us_order_block_reason(now_ms: int, side: Optional[str] = None, block_auction_buys: bool = False,
                          sessions: Sequence[str] = ('regular',)) -> Optional[str]:
    """미국 주문을 지금 막는 사유. 보내도 되면 `None`. 세 증권사가 같은 시각에 같은 판정을 내도록 한 곳에 둔다.
    `sessions` 는 주문을 받는 세션(`'regular'` 정규장 09:30~16:00 ET, `'opening-auction'` 시초가 동시호가 09:25~09:30 ET)이다.
    동시호가 신규 매수 차단은 `block_auction_buys` 를 켰을 때만 건다."""
    phase = get_us_market_phase(now_ms)
    open_ = ('regular' in sessions and phase in ('open', 'closing-auction')) or ('opening-auction' in sessions and phase == 'pre-auction')
    if not open_:
        return f'미국장 정규장 외 ({format_et_wall_clock(now_ms)}, phase={phase})'
    return us_auction_buy_block_reason(now_ms, side) if block_auction_buys else None


def get_time_until_us_market_open(now_ms: Optional[int] = None) -> int:
    """다음 미국 정규장 개장(09:30 ET)까지의 밀리초. 정규장이나 동시호가 중이면 0. 14일 안에 개장을 못 찾으면 0 이다.

    라이브러리 안에서 쓰지 않는다. 다음 판에서 지운다.
    """
    now = fn.milliseconds() if now_ms is None else now_ms
    if get_us_market_phase(now) != 'closed':
        return 0
    et_now = _to_et_wall_clock(now)
    for i in range(14):
        # i일 뒤 동부 날짜. 정오 UTC 를 기준으로 삼아 서머타임과 상관없이 연·월·일·요일을 구한다.
        anchor = datetime.datetime(et_now.year, et_now.month, et_now.day, 12) + datetime.timedelta(days=i)
        weekday = (anchor.weekday() + 1) % 7
        if weekday in (0, 6):
            continue
        if _is_us_holiday(EtWallClock(anchor.year, anchor.month, anchor.day, 12, 0, weekday)):
            continue
        open_utc_ms = et_wall_clock_to_utc_ms(anchor.year, anchor.month, anchor.day, MARKET_OPEN_HOUR_ET, MARKET_OPEN_MINUTE_ET)
        if open_utc_ms <= now:
            continue
        return open_utc_ms - now
    return 0


def et_wall_clock_to_utc_ms(year: int, month: int, day: int, hour: int, minute: int) -> int:
    """동부 벽시계 시각을 UTC 밀리초로 바꾼다. 그 시각을 UTC 로 가정했을 때의 동부 시각과의 차이만큼 되돌린다(한 번 역산)."""
    as_if_utc = calendar.timegm((year, month, day, hour, minute, 0, 0, 0, 0)) * 1000
    et = _to_et_wall_clock(as_if_utc)
    et_as_if_utc = calendar.timegm((et.year, et.month, et.day, et.hour, et.minute, 0, 0, 0, 0)) * 1000
    return as_if_utc - (et_as_if_utc - as_if_utc)


def format_et_wall_clock(now_ms: Optional[int] = None) -> str:
    """로그용 동부 벽시계 문자열(`2026-03-25 10:30 ET`)."""
    et = _to_et_wall_clock(fn.milliseconds() if now_ms is None else now_ms)
    return f'{et.year}-{et.month:02d}-{et.day:02d} {et.hour:02d}:{et.minute:02d} ET'
