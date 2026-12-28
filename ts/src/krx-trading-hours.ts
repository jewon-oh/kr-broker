/**
 * @fileoverview KRX 거래시간 유틸리티(세 증권사 공용)
 * @description 한국 주식시장(KRX) 정규장 시간 체크
 *
 * KRX 정규장: 09:00 ~ 15:30 (KST). 대학수학능력시험일처럼 개장·마감이 달라지는 날은 `KRX_SPECIAL_SESSION_DAYS` 표가 안다(표에 없는 날은 평소 시각이다)
 * - KRX 애프터마켓: 16:00 ~ 20:00. 2026-09-14 에 시간외 단일가(16:00~18:00)를 대신해 생겼다. `isKrxAfterMarketOpen` 참조
 * - 주말/휴장일: 휴장. 휴장일은 공용 캘린더(`market-calendar.ts`)가 아는 날만 막는다
 *
 * NXT(넥스트레이드) 확장 세션: 프리 08:00~08:50 / 애프터 15:30~20:00 —
 * 정규장 밖 확장 거래는 `getNxtSession` / `isNxtExtendedTradable` 참조.
 */

import { KST_OFFSET_MS } from './broker-time';
import { isMarketClosedDay } from './market-calendar';

// ============ 상수 ============

/** 정규장 시작 시간 (시) */
const MARKET_OPEN_HOUR = 9;
/** 정규장 시작 시간 (분) */
const MARKET_OPEN_MINUTE = 0;
/** 정규장 종료 시간 (시) */
const MARKET_CLOSE_HOUR = 15;
/** 정규장 종료 시간 (분) */
const MARKET_CLOSE_MINUTE = 30;

// ============ 특수 거래일 ============

/** 하루의 KRX 정규장 시각(자정부터의 분). */
export interface KrxRegularSession {
    /** 시초가 결정 동시호가 시작. */
    preAuctionMin: number;
    /** 정규장 개장. */
    openMin: number;
    /** 종가 결정 동시호가 시작. */
    closingAuctionMin: number;
    /** 정규장 마감. */
    closeMin: number;
    /** 평소와 다른 날이면 그 사유. 평소 시각이면 비어 있다. */
    special?: string | undefined;
}

/** 시초가 동시호가는 개장 30분 전, 종가 동시호가는 마감 10분 전에 시작한다(평소 08:30·15:20). */
const PRE_AUCTION_LEAD_MIN = 30;
const CLOSING_AUCTION_LEAD_MIN = 10;

/**
 * 정규장 개장·마감 시각이 평소(09:00~15:30)와 다른 날. 키는 KST 달력 날짜 `YYYYMMDD` 다.
 *
 * 표에 없는 날은 평소 시각이다. 연도마다 거래소 공지를 보고 손으로 더한다(규칙으로 계산하지 않는다).
 *
 * - `20261119` 2027학년도 대학수학능력시험일(2026-11-19 목). 정규장이 10:00~16:30 으로 한 시간씩 늦다.
 *   출처: 한국거래소의 수능일 거래시간 변경 공지(2026-11-05). 공지 원문은 열람하지 못했고, 같은 날 보도(뉴스핌, 뉴스웨이)가 전한 내용을 따랐다.
 *   유가증권·코스닥·코넥스 정규장 10:00~16:30, 장 개시 전 시간외 종가매매 09:30~09:40(평소 08:30~08:40). 이 표는 동시호가를 개장·마감과 같은
 *   폭(한 시간)으로 늦춘다. 시초가 동시호가 09:30~10:00, 종가 동시호가 16:20~16:30 으로 읽는다. 공지가 동시호가 시각을 따로 적었는지는 확인하지 못했다.
 *   NXT(넥스트레이드)의 수능일 시각은 여기서 다루지 않는다. 아래 `getNxtSession` 은 평소 시각 그대로다.
 * - `20270104` 2027년 연초 개장일(2027-01-04 월). 개장만 한 시간 늦어 정규장이 10:00~15:30 이다. 마감은 평소 시각이다.
 *   출처: 한국거래소 KIND 의 2027년 연초 개장일 거래시간 변경 공지(2026-12-16).
 *   https://kind.krx.co.kr/external/2026/12/17/000119/20261216003059/99303.htm
 *   장 개시 전 시간외 종가매매는 09:30~09:40 으로 순연되고, 장 종료 후 시간외시장(애프터마켓 16:00~20:00)은 평소와 같다. 이 표는 시초가 동시호가를
 *   개장 30분 전(09:30)부터로 읽는다. 공지에는 동시호가 시각이 따로 없다. NXT(넥스트레이드)의 그날 시각은 아래 `NXT_SPECIAL_SESSION_DAYS` 에 있다.
 */
export const KRX_SPECIAL_SESSION_DAYS: Readonly<Record<string, { openMin: number; closeMin: number; note: string }>> = {
    '20261119': { openMin: 10 * 60, closeMin: 16 * 60 + 30, note: '대학수학능력시험일(개장·마감 1시간 연기)' },
    '20270104': { openMin: 10 * 60, closeMin: 15 * 60 + 30, note: '연초 개장일(개장 1시간 연기)' },
};

/** KST 달력 날짜 `YYYYMMDD` 의 정규장 시각. 표(`KRX_SPECIAL_SESSION_DAYS`)에 있으면 그 시각이고 없으면 평소 시각이다. 휴장 여부는 보지 않는다. */
export function krxRegularSessionOf(ymd: string): KrxRegularSession {
    const special = Object.prototype.hasOwnProperty.call(KRX_SPECIAL_SESSION_DAYS, ymd) ? KRX_SPECIAL_SESSION_DAYS[ymd] : undefined;
    const openMin = special?.openMin ?? MARKET_OPEN_HOUR * 60 + MARKET_OPEN_MINUTE;
    const closeMin = special?.closeMin ?? MARKET_CLOSE_HOUR * 60 + MARKET_CLOSE_MINUTE;
    return {
        preAuctionMin: openMin - PRE_AUCTION_LEAD_MIN,
        openMin,
        closingAuctionMin: closeMin - CLOSING_AUCTION_LEAD_MIN,
        closeMin,
        ...(special !== undefined ? { special: special.note } : {}),
    };
}

/** `now+KST_OFFSET` 으로 만든 KST-shifted Date 의 달력 날짜 `YYYYMMDD`. */
function kstYmd(kstShiftedDate: Date): string {
    return String(kstShiftedDate.getUTCFullYear())
        + String(kstShiftedDate.getUTCMonth() + 1).padStart(2, '0')
        + String(kstShiftedDate.getUTCDate()).padStart(2, '0');
}

/** 자정부터의 분을 `H:MM` 으로. 사유 문자열에 쓴다. */
function clockOf(minutes: number): string {
    return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}`;
}

// ============ 공개 API ============

/**
 * KRX 정규장 거래 가능 시간인지 확인
 *
 * 체크 항목:
 * 1. 주말 여부 (토/일 = 휴장)
 * 2. 휴장일 여부 (공용 캘린더의 `isMarketClosedDay`)
 * 3. 정규장 시간 (09:00 ~ 15:30 KST. 수능일처럼 표(`KRX_SPECIAL_SESSION_DAYS`)에 있는 날은 그 날의 시각)
 *
 * @returns { tradable, reason } — 거래 가능 여부 + 사유
 *
 * @deprecated 라이브러리 안에서 쓰지 않는다. `checkKRXTradingHoursAt(now)` 를 쓴다. 다음 판에서 지운다.
 */
export function checkKRXTradingHours(): { tradable: boolean; reason?: string } {
    return checkKRXTradingHoursAt(new Date());
}

// ============ KRX 시장 단계 인식 ============

/**
 * KRX 정규장의 세부 단계 — 동시호가 시간대는 호가 처리 방식이 다름.
 *
 * - `pre-auction` (08:30-09:00 KST): 시초가 결정 동시호가. 주문 수집만 (미체결).
 * - `open` (09:00-15:20 KST): 정규 매매 시간.
 * - `closing-auction` (15:20-15:30 KST): 종가 결정 동시호가. 시장가 주문 시
 * 실제 체결 가격이 예상과 크게 다를 수 있어 신규 진입 금지 권장.
 * - `closed`: 정규장 외 (주말/공휴일 포함).
 */
export type KrxMarketPhase = 'pre-auction' | 'open' | 'closing-auction' | 'closed';

/** 종가 결정 동시호가 시작 (15:20 KST). 평소 시각이고 NXT 세션(`getNxtSession`)이 쓴다. 정규장 판정은 `krxRegularSessionOf` 가 날짜별로 정한다. */
const CLOSING_AUCTION_OPEN_HOUR = 15;
const CLOSING_AUCTION_OPEN_MINUTE = 20;

/**
 * `now` 기준 KRX 시장 단계 반환.
 * 주말/공휴일 → `closed`. 신규 진입 가드는 `open` 단계만 허용 권장.
 */
export function getKrxMarketPhase(now: Date = new Date()): KrxMarketPhase {
    const kstWall = new Date(now.getTime() + KST_OFFSET_MS);

    // 주말 / 공휴일 → closed
    if (kstWall.getUTCDay() === 0 || kstWall.getUTCDay() === 6) return 'closed';
    if (isKRXHolidayUTC(kstWall)) return 'closed';

    const minutes = kstWall.getUTCHours() * 60 + kstWall.getUTCMinutes();
    const session = krxRegularSessionOf(kstYmd(kstWall));

    if (minutes < session.preAuctionMin || minutes >= session.closeMin) return 'closed';
    if (minutes < session.openMin) return 'pre-auction';
    if (minutes < session.closingAuctionMin) return 'open';
    return 'closing-auction';
}

// ============ 다음 개장까지의 시간 ============

/**
 * `now` 기준 다음 KRX 개장(09:00 KST, 휴장일 skip)까지의 밀리초.
 *
 * @param now 현재 시각. 미지정 시 `new Date()`
 * @returns ms (음수 없음). 지금 거래 가능하면 0
 */
export function getTimeUntilKrxOpen(now: Date = new Date()): number {
    // 현재가 KRX 거래 가능 시간이면 0 — 호출자는 max(intervalMs, 0)로 처리
    if (checkKRXTradingHoursAt(now).tradable) return 0;

    // 날짜(KST 자정의 UTC ms)별 개장 시각. 수능일처럼 개장이 늦은 날은 그 날의 시각이다.
    const dayMs = 24 * 60 * 60 * 1000;
    const openMsOf = (dayStartMs: number): number =>
        dayStartMs + krxRegularSessionOf(kstYmd(new Date(dayStartMs + KST_OFFSET_MS))).openMin * 60_000;

    // 1) 오늘 개장 시각의 UTC ms 계산
    const nowKstWall = new Date(now.getTime() + KST_OFFSET_MS);
    let dayStart = Date.UTC(nowKstWall.getUTCFullYear(), nowKstWall.getUTCMonth(), nowKstWall.getUTCDate()) - KST_OFFSET_MS;
    let candidate = openMsOf(dayStart);

    // 2) 이미 지났으면 다음 날로
    if (candidate <= now.getTime()) {
        dayStart += dayMs;
        candidate = openMsOf(dayStart);
    }

    // 3) 주말/휴일 skip (최대 14일 안전 루프)
    for (let i = 0; i < 14; i++) {
        const candKst = new Date(dayStart + KST_OFFSET_MS);
        const day = candKst.getUTCDay();
        if (day === 0 || day === 6 || isKRXHolidayUTC(candKst)) {
            dayStart += dayMs;
            candidate = openMsOf(dayStart);
            continue;
        }
        break;
    }

    return Math.max(0, candidate - now.getTime());
}

/**
 * KRX 거래 가능 시간 체크 — **유일 구현**.
 *
 * 모든 필드 비교는 `getUTC*` 로 한다: `now+9h` 의 wall-clock 이 곧 KST 라, 프로세스가
 * 어느 타임존에서 돌든 같은 답이 나온다.
 *
 * 사유 문자열은 `tradingHoursBlockReason` 을 거쳐 주문을 막는 오류 메시지에 그대로 실린다.
 */
export function checkKRXTradingHoursAt(now: Date): { tradable: boolean; reason?: string } {
    const kstWall = new Date(now.getTime() + KST_OFFSET_MS);
    if (kstWall.getUTCDay() === 0 || kstWall.getUTCDay() === 6) {
        return { tradable: false, reason: '주말 — KRX 휴장' };
    }
    const holiday = krxHolidayMmdd(kstWall);
    if (holiday) {
        return { tradable: false, reason: `공휴일 — KRX 휴장 (${holiday})` };
    }
    const hours = kstWall.getUTCHours();
    const mins = kstWall.getUTCMinutes();
    const minutes = hours * 60 + mins;
    const { openMin, closeMin } = krxRegularSessionOf(kstYmd(kstWall));
    const clock = `${hours}:${String(mins).padStart(2, '0')} KST`;
    if (minutes < openMin) {
        return {
            tradable: false,
            reason: `장 개장 전 (현재: ${clock}, 개장: ${clockOf(openMin)})`,
        };
    }
    if (minutes >= closeMin) {
        return {
            tradable: false,
            reason: `장 마감 (현재: ${clock}, 마감: ${clockOf(closeMin)})`,
        };
    }
    return { tradable: true };
}

/** 휴장일이면 `MMDD`, 아니면 `null`. 인자는 `now+KST_OFFSET` 으로 만든 KST-shifted Date. */
function krxHolidayMmdd(kstShiftedDate: Date): string | null {
    const weekday = kstShiftedDate.getUTCDay();
    if (weekday === 0 || weekday === 6) return null;
    const mmdd = String(kstShiftedDate.getUTCMonth() + 1).padStart(2, '0')
        + String(kstShiftedDate.getUTCDate()).padStart(2, '0');
    const ymd = String(kstShiftedDate.getUTCFullYear()) + mmdd;
    return isMarketClosedDay('KR', ymd) ? mmdd : null;
}

/**
 * KRX 휴장일 여부.
 * 인자는 `now+KST_OFFSET` 으로 만든 KST-shifted Date 이고, UTC 메서드만 써서 시스템 시간대와 무관하게 동작한다.
 */
function isKRXHolidayUTC(kstShiftedDate: Date): boolean {
    return krxHolidayMmdd(kstShiftedDate) !== null;
}

// ============ NXT (넥스트레이드) 확장 세션 ============

/**
 * NXT(대체거래소) 세션 — KRX 정규장(09:00~15:30) 밖에서도 NXT 상장 종목(일부)이 거래됨.
 *
 * - `pre-market` (08:00~08:50 KST): 프리마켓 단일가. 지정가 계열만.
 * - `pre-pause` (08:50~09:00 KST): NXT 정지 — 주문 접수만, 미체결.
 * - `main` (09:00~15:20 KST): 메인마켓 연속매매. KRX 정규장과 병행 → SOR 최선집행 대상.
 * - `krx-closing-auction` (15:20~15:30 KST): KRX 종가 동시호가 동안 NXT 정지.
 * - `after-market` (15:30~20:00 KST): 애프터마켓. 15:30~15:40 개시 단일가 → 이후 연속.
 * 지정가/최유리/최우선만 허용(시장가 불가), 가격제한 ±30% 전일 기준.
 * - `closed`: 그 외 시간 + 주말/공휴일.
 *
 * 정규장 관련 상수(09:00·15:20·15:30)는 위 `MARKET_*` / `CLOSING_AUCTION_*` 를 재사용.
 */
export type NxtSession =
    | 'pre-market'
    | 'pre-pause'
    | 'main'
    | 'krx-closing-auction'
    | 'after-market'
    | 'closed';

/** NXT 프리마켓 시작 (08:00 KST) */
const NXT_PRE_OPEN_HOUR = 8;
const NXT_PRE_OPEN_MINUTE = 0;
/** NXT 프리마켓 종료 = 매칭 정지 시작 (08:50 KST) */
const NXT_PRE_CLOSE_HOUR = 8;
const NXT_PRE_CLOSE_MINUTE = 50;
/**
 * NXT 의 오전 시각이 평소(프리마켓 08:00~08:50, 메인마켓 09:00)와 다른 날. 키는 KST 달력 날짜 `YYYYMMDD` 이고 `mainOpenMin` 은 자정부터의 분이다.
 * 여기 있는 날은 프리마켓이 없고, 메인마켓이 열리기 전은 `closed` 다. 15:20 부터는 평소와 같다. 표에 없는 날은 평소 시각이다.
 *
 * - `20270104` 2027년 연초 개장일(2027-01-04 월). 프리마켓을 열지 않고 메인마켓을 10:00:30 에 연다. 평소 메인마켓(09:00:30)처럼 30초는 버리고 10:00 으로 둔다.
 *   애프터마켓은 평소와 같다. 출처: 넥스트레이드 발표(2026-12-17)를 전한 보도. 공지 원문은 열람하지 못했다.
 *   https://biz.newdaily.co.kr/site/data/html/2026/12/17/2026121750183.html
 */
export const NXT_SPECIAL_SESSION_DAYS: Readonly<Record<string, { mainOpenMin: number; note: string }>> = {
    '20270104': { mainOpenMin: 10 * 60, note: '연초 개장일(프리마켓 없음, 메인마켓 1시간 연기)' },
};

/** NXT 애프터마켓 종료 (20:00 KST) */
const NXT_AFTER_CLOSE_HOUR = 20;
const NXT_AFTER_CLOSE_MINUTE = 0;

/**
 * `now` 기준 NXT 세션 단계 반환.
 * 주말/공휴일 → `closed`. 표(`NXT_SPECIAL_SESSION_DAYS`)에 있는 날은 프리마켓이 없다. 시각 비교는 `getKrxMarketPhase` 와 동일하게 `now+KST_OFFSET`
 * 의 UTC 필드로 수행 → 시스템 TZ 무관.
 */
export function getNxtSession(now: Date = new Date()): NxtSession {
    const kstWall = new Date(now.getTime() + KST_OFFSET_MS);

    if (kstWall.getUTCDay() === 0 || kstWall.getUTCDay() === 6) return 'closed';
    if (isKRXHolidayUTC(kstWall)) return 'closed';

    const minutes = kstWall.getUTCHours() * 60 + kstWall.getUTCMinutes();
    const preOpen = NXT_PRE_OPEN_HOUR * 60 + NXT_PRE_OPEN_MINUTE;                        // 08:00
    const prePause = NXT_PRE_CLOSE_HOUR * 60 + NXT_PRE_CLOSE_MINUTE;                     // 08:50
    const mainOpen = MARKET_OPEN_HOUR * 60 + MARKET_OPEN_MINUTE;                         // 09:00
    const mainClose = CLOSING_AUCTION_OPEN_HOUR * 60 + CLOSING_AUCTION_OPEN_MINUTE;      // 15:20
    const afterOpen = MARKET_CLOSE_HOUR * 60 + MARKET_CLOSE_MINUTE;                      // 15:30
    const afterClose = NXT_AFTER_CLOSE_HOUR * 60 + NXT_AFTER_CLOSE_MINUTE;               // 20:00

    const ymd = kstYmd(kstWall);
    const special = Object.prototype.hasOwnProperty.call(NXT_SPECIAL_SESSION_DAYS, ymd) ? NXT_SPECIAL_SESSION_DAYS[ymd] : undefined;
    if (minutes < (special?.mainOpenMin ?? preOpen)) return 'closed';
    if (special !== undefined && minutes < mainClose) return 'main';
    if (minutes < prePause) return 'pre-market';
    if (minutes < mainOpen) return 'pre-pause';
    if (minutes < mainClose) return 'main';
    if (minutes < afterOpen) return 'krx-closing-auction';
    if (minutes < afterClose) return 'after-market';
    return 'closed';
}

/**
 * NXT 확장 거래(정규장 밖) 가능 시간인지 — 주문 라우팅 게이트용.
 *
 * 프리마켓(08:00~08:50) 또는 애프터마켓(15:30~20:00) 이면 `true`.
 * 정규장(09:00~15:30)·정지(08:50~09:00, 15:20~15:30)·휴장은 `false`
 * — 정규장은 기존 KRX 경로가 처리하므로 확장 라우팅 대상이 아님.
 */
export function isNxtExtendedTradable(now: Date = new Date()): boolean {
    const session = getNxtSession(now);
    return session === 'pre-market' || session === 'after-market';
}

/** KRX 애프터마켓 시작 (16:00 KST) */
const KRX_AFTER_OPEN_HOUR = 16;
/** KRX 애프터마켓 종료 (20:00 KST) */
const KRX_AFTER_CLOSE_HOUR = 20;

/**
 * KRX 애프터마켓(16:00~20:00 KST)이 열려 있는지. 한국투자증권 2026-09-09 공지대로 2026-09-14 에 시간외 단일가를 대신해 생겼다.
 * 주말과 휴장일은 닫혀 있다. 수능일처럼 정규장 시각이 바뀌는 날의 애프터마켓 시각은 확인하지 못해 평소 시각으로 판정한다.
 */
export function isKrxAfterMarketOpen(now: Date = new Date()): boolean {
    const kstWall = new Date(now.getTime() + KST_OFFSET_MS);
    if (kstWall.getUTCDay() === 0 || kstWall.getUTCDay() === 6) return false;
    if (isKRXHolidayUTC(kstWall)) return false;
    const minutes = kstWall.getUTCHours() * 60 + kstWall.getUTCMinutes();
    return minutes >= KRX_AFTER_OPEN_HOUR * 60 && minutes < KRX_AFTER_CLOSE_HOUR * 60;
}

// ============ 주문 게이트 ============

/**
 * KRX 주문 게이트가 여는 세션. `regular` 는 KRX 정규장(09:00~15:30), `nxt` 는 NXT 프리마켓·메인마켓·애프터마켓, `krx-after` 는
 * KRX 애프터마켓(16:00~20:00)이다.
 */
export type KrxOrderSession = 'regular' | 'nxt' | 'krx-after';

/** KRX 주문 게이트의 입력. */
export interface KrxOrderGate {
    /** 판정 시각. 증권사 클래스는 인스턴스 시계(`new Date(this.milliseconds())`)를 넘긴다. */
    now: Date;
    /** 신규 주문의 방향. 정정처럼 신규 진입이 아닌 주문은 비운다. */
    side?: string | undefined;
    /** 종가 동시호가(15:20~15:30)의 신규 매수를 막는다. 시장 규칙이 아니라 진입 정책이라 기본은 `false` 다. */
    blockAuctionBuys?: boolean | undefined;
    /** 주문을 받는 세션. 하나라도 열려 있으면 보낸다. 기본은 정규장만이다. */
    sessions?: readonly KrxOrderSession[] | undefined;
}

/**
 * 종가 동시호가(15:20~15:30)의 신규 매수를 막는 사유. 매수가 아니거나 동시호가가 아니면 `null`.
 *
 * KRX 는 이 시간에도 호가를 받는다(시장 규칙으로 막히는 주문이 아니다). 단일가라 시장가 체결가가 예상과 크게 다를 수 있어 진입을
 * 피하려는 호출하는 쪽의 정책이므로, 증권사 클래스는 `options.blockAuctionBuys` 가 켜졌을 때만 이 판정을 건다.
 */
export function krxAuctionBuyBlockReason(now: Date, side: string | undefined): string | null {
    if (side !== 'buy' || getKrxMarketPhase(now) !== 'closing-auction') return null;
    const { closingAuctionMin, closeMin } = krxRegularSessionOf(kstYmd(new Date(now.getTime() + KST_OFFSET_MS)));
    const hhmm = (minutes: number): string => `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`;
    return `종가 동시호가 (${hhmm(closingAuctionMin)}-${hhmm(closeMin)}) — 신규 매수 진입 금지 (options.blockAuctionBuys)`;
}

/**
 * KRX 주문을 지금 막는 사유. 보내도 되면 `null`. 세 증권사가 같은 시각에 같은 판정을 내도록 한 곳에 둔다.
 *
 * 시장 규칙(정규장·NXT 세션, 휴장일)은 늘 판정한다. 휴장일은 공용 캘린더가 아는 날만 막으므로 호출하는 쪽이 캘린더를 먼저 받는다.
 * 동시호가 신규 매수 차단은 `blockAuctionBuys` 를 켰을 때만 건다.
 */
export function krxOrderBlockReason(gate: KrxOrderGate): string | null {
    const { now, side, blockAuctionBuys = false, sessions = ['regular'] } = gate;
    const regular = sessions.includes('regular') ? checkKRXTradingHoursAt(now) : undefined;
    const nxt = sessions.includes('nxt') ? getNxtSession(now) : undefined;
    const nxtOpen = nxt === 'pre-market' || nxt === 'main' || nxt === 'after-market';
    const krxAfterOpen = sessions.includes('krx-after') && isKrxAfterMarketOpen(now);
    if (regular?.tradable !== true && !nxtOpen && !krxAfterOpen) {
        if (regular === undefined && nxt === undefined) return 'KRX 애프터마켓 거래시간 외 (16:00~20:00)';
        if (regular === undefined) return `NXT 거래시간 외 (session=${nxt ?? 'closed'})`;
        return nxt === undefined ? `거래시간 외: ${regular.reason}` : `거래시간 외: ${regular.reason} (NXT session=${nxt})`;
    }
    return blockAuctionBuys ? krxAuctionBuyBlockReason(now, side) : null;
}

// ============ 영업일 판정 ============

/**
 * KST 달력 날짜(`YYYYMMDD`)가 **KRX 영업일**인지 — 주말도 휴장일도 아니면 true.
 *
 * 위의 시간대 판정과 달리 **시각을 보지 않는다.** 정산·결제처럼 하루 단위로 세는 로직이
 * 쓴다. 장 마감 뒤에도 그날은 여전히 영업일이다.
 *
 * 휴장일은 증권사 캘린더 API 가 알려 준 값(`market-calendar.ts`)으로 판정한다. 캘린더를 받지
 * 못한 날짜는 주말만 걸러지므로, 휴장일이 영업일로 세어져 날짜 간격이 실제보다 좁게 나온다.
 * 어댑터가 캘린더를 받고 있는지는 `marketCalendarStatus('KR')` 로 확인한다.
 *
 * @param ymd KST 달력 날짜 `YYYYMMDD`. 형식이 어긋나면 false.
 */
export function isKrxBusinessDayKst(ymd: string): boolean {
    if (!/^\d{8}$/.test(ymd)) return false;
    const year = Number(ymd.slice(0, 4));
    const month = Number(ymd.slice(4, 6));
    const day = Number(ymd.slice(6, 8));
    // UTC 로 만든 뒤 `getUTC*` 로 읽는다 — 이 파일의 다른 판정과 같은 관례라 시스템 TZ 와 무관하다.
    const asUtc = new Date(Date.UTC(year, month - 1, day));
    // 존재하지 않는 날짜(`20260231`)는 롤오버되므로 되짚어 확인한다.
    if (asUtc.getUTCFullYear() !== year || asUtc.getUTCMonth() !== month - 1 || asUtc.getUTCDate() !== day) {
        return false;
    }
    const weekday = asUtc.getUTCDay();
    if (weekday === 0 || weekday === 6) return false;
    return !isKRXHolidayUTC(asUtc);
}
