/**
 * @fileoverview `kbsec` — 국내 체결·주문 시각, 미국 미체결(`fetchOpenOrders`·`cancelAllOrders`), 미국 소수점 매도(`createOrder` + `fractional`).
 *
 * 요청 본문이 바뀌거나 새로 생긴 경로의 케이스는 공용 요청 픽스처(`test/static/request/kbsec.json`)에도 있다. 여기는 그 밖의 경계를 본다.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

const { mockFetch } = vi.hoisted(() => ({ mockFetch: vi.fn() }));
global.fetch = mockFetch as unknown as typeof fetch;

import { kbsec } from '../../kbsec';
import { BadRequest, BadResponse, ExchangeError, InvalidOrder, MarketClosed, NotSupported, OrderOutcomeUnknown, PermissionDenied } from '../../base/errors';
import { KBSEC_TR } from '../kbsec-types';
import { kbsecResolveFills, parseKbsecDomesticFillRow, parseKbsecOverseasFillRow } from '../kbsec-fill-row';
import { kbsecStrictKstTimestamp } from '../kbsec-time';
import { logger } from '../../logger';
import { __resetKbsecTokenBreaker, resetMarketCalendar } from '../../testing';
import { KIS_MASTER_FIXTURE } from '../../__tests__/support/kis-master-fixture';
import { CREDS, calledTrs, jsonOk, routeTr, tokenOk, trBody } from './support/kbsec-fetch';

/** 2026-08-19(수) 10:00 ET — NYSE 정규장이고 한국은 23:00 이다. */
const US_REGULAR = new Date('2026-08-19T14:00:00Z');
/** 2026-08-19(수) 10:00 KST — 미국은 장 밖이다. */
const KR_REGULAR = new Date('2026-08-19T01:00:00Z');

const newExchange = (options: Record<string, unknown> = {}) => new kbsec({ ...CREDS, rateLimit: 0, options: { masterData: KIS_MASTER_FIXTURE, ...options } });
const TR_STATUS = KBSEC_TR.ORDER_STATUS_US;
/** SPQM2204 를 거래구분(`dl_clsf`) 입력별로 다르게 답하게 한다. 일반은 `1`, 소수점은 `2` 다. */
const byDeal = (general: Record<string, unknown>[], fractional: Record<string, unknown>[] = []) =>
    (body: Record<string, unknown>) => ({ Record1: body.dl_clsf === '2' ? fractional : general });
const dealsSent = (): unknown[] => mockFetch.mock.calls
    .filter(c => String(c[0]).endsWith(`/api/v1/${TR_STATUS.toLowerCase()}`))
    .map(c => (JSON.parse((c[1] as { body: string }).body) as { dataBody: { dl_clsf: string } }).dataBody.dl_clsf);

beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(US_REGULAR);
    mockFetch.mockReset();
    __resetKbsecTokenBreaker();
    resetMarketCalendar();
});
afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
});

describe('kbsecStrictKstTimestamp', () => {
    it('숫자 6자리의 올바른 시각과 숫자 8자리 날짜일 때만 읽는다', () => {
        expect(kbsecStrictKstTimestamp('20260922', '093012')).toBe(Date.UTC(2026, 8, 22, 0, 30, 12));
        expect(kbsecStrictKstTimestamp('20260922', '000000')).toBe(Date.UTC(2026, 8, 21, 15, 0, 0));
    });

    it.each([
        ['20260922', ''], ['20260922', '      '], ['20260922', '93012'], ['20260922', '09301500'], ['20260922', '240000'], ['20260922', '096000'],
        ['20260922', '093060'], ['20260922', '09:30:1'], ['', '093012'], ['2026092', '093012'], ['20260931', '093012'], ['00000000', '093012'],
    ])('%s %s 는 자정으로 채우지 않고 undefined 다', (ymd, hms) => {
        expect(kbsecStrictKstTimestamp(ymd, hms)).toBeUndefined();
    });
});

describe('A. 체결 시각 — kbsecResolveFills 의 상속', () => {
    const header = { ordr_no: 'H1', stnd_is_no: 'A005930', trd_dl_ccd_nm: '현금매수', ordr_q: '6', tl_ccls_q: '1', ccls_uprc: '70000', ccls_ntc_tm: '093012', ordr_dt: '20260922' };
    const cont = (over: Record<string, unknown> = {}) => ({ ordr_no: '0000000000', stnd_is_no: ' ', trd_dl_ccd_nm: ' ', ordr_q: '0', tl_ccls_q: '2', ccls_uprc: '70000', ccls_ntc_tm: '      ', ordr_dt: '        ', ...over });
    const resolve = (rows: Record<string, unknown>[]) => kbsecResolveFills(rows.map(parseKbsecDomesticFillRow));

    it('연속 행의 시각과 날짜가 비면 앞 행 값을 물려받고, 자기 값이 있으면 그 값이 이어진다', () => {
        const fills = resolve([header, cont(), cont({ ccls_ntc_tm: '093500' }), cont()]);
        expect(fills.map(f => f.time)).toEqual(['093012', '093012', '093500', '093500']);
        expect(fills.map(f => f.orderDate)).toEqual(['20260922', '20260922', '20260922', '20260922']);
    });

    it('헤더 행은 앞 주문의 시각을 물려받지 않고, 앞 행도 비면 비운다', () => {
        const fills = resolve([header, { ...header, ordr_no: 'H2', ccls_ntc_tm: '      ', ordr_dt: '' }, cont()]);
        expect(fills.map(f => f.time)).toEqual(['093012', undefined, undefined]);
        expect(fills.map(f => f.orderDate)).toEqual(['20260922', undefined, undefined]);
    });

    it('해외 체결(ccls_ttm 8자)은 시각을 싣지 않는다', () => {
        const fills = kbsecResolveFills([parseKbsecOverseasFillRow({ ordr_no: 'U1', is_cd: 'AAPL', dl_clsf_nm: '매수', ccls_q_p6: '1', frgn_ccls_prc_p6: '200', ccls_ttm: '09301500', ordr_ttm: '093000' })]);
        expect(fills).toHaveLength(1);
        expect(fills[0]).not.toHaveProperty('time');
    });
});

describe('C. fetchOpenOrders — 미국 미체결', () => {
    const usRow = (over: Record<string, unknown> = {}) => ({
        ordr_dt: '20260819', ordr_tm: '093000', ordr_no: 'U1', shrt_is_cd: 'AAPL', etc_trd_ccd: '02', frgn_ordr_typ_cd: '2',
        frgn_ordr_q_p6: '5.000000', frgn_ordr_prc_p6: '220.000000', ccls_q_p6: '0.000000', frgn_ccls_prc_p6: '0.000000', nccls_q_p6: '5.000000', ...over,
    });

    it('미체결수량이 0 인 행은 빼고 timestamp 는 채우지 않으며 원문을 info 에 둔다', async () => {
        routeTr(mockFetch, { [TR_STATUS]: byDeal([usRow(), usRow({ ordr_no: 'U2', nccls_q_p6: '0.000000' })]) });

        const orders = await newExchange().fetchOpenOrders('AAPL/USD');

        expect(orders).toHaveLength(1);
        expect((orders[0]!.info as { fractional: boolean }).fractional).toBe(false);
        expect(orders[0]).toMatchObject({ id: 'U1', symbol: 'AAPL/USD', side: 'buy', status: 'open', amount: 5, remaining: 5, filled: 0, price: 220, type: 'limit' });
        expect(orders[0]!.timestamp).toBeUndefined();
        expect(orders[0]!.datetime).toBeUndefined();
        expect((orders[0]!.info as { ordr_tm: string }).ordr_tm).toBe('093000');
    });

    it('체결구분 2 와 최근 사흘(미국 현지 일자)을 보내고 params.market 은 본문에 싣지 않는다', async () => {
        routeTr(mockFetch, { [TR_STATUS]: { Record1: [] } });

        await newExchange().fetchOpenOrders(undefined, undefined, undefined, { market: 'US', extra: 'x' });

        expect(calledTrs(mockFetch)).toEqual([TR_STATUS.toLowerCase(), TR_STATUS.toLowerCase()]);
        expect(dealsSent()).toEqual(['1', '2']);
        const body = trBody(mockFetch, TR_STATUS).dataBody;
        expect(body).toMatchObject({ ccls_clsf: '2', strt_ordr_dt: '20260816', end_ordr_dt: '20260819', extra: 'x' });
        expect(body).not.toHaveProperty('market');
    });

    it('params.market KR 은 국내만 부른다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.TRADES_KR]: { Record1: [] } });

        await newExchange().fetchOpenOrders(undefined, undefined, undefined, { market: 'KR' });

        expect(calledTrs(mockFetch)).toEqual([KBSEC_TR.TRADES_KR.toLowerCase()]);
        expect(trBody(mockFetch, KBSEC_TR.TRADES_KR).dataBody).not.toHaveProperty('market');
    });

    it('잘못된 market 값과 symbol 시장과 어긋나는 값은 요청 없이 BadRequest 다', async () => {
        await expect(newExchange().fetchOpenOrders(undefined, undefined, undefined, { market: 'JP' })).rejects.toThrow(BadRequest);
        await expect(newExchange().fetchOpenOrders('005930/KRW', undefined, undefined, { market: 'US' })).rejects.toThrow(BadRequest);
        await expect(newExchange().fetchOpenOrders('AAPL/USD', undefined, undefined, { market: 'KR' })).rejects.toThrow(BadRequest);
        expect(calledTrs(mockFetch)).toEqual([]);
    });

    it('미국 조회가 실패하면 국내 결과만 돌려주지 않고 던진다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.TRADES_KR]: { Record1: [] }, [TR_STATUS]: '조회할 수 없습니다' });

        await expect(newExchange().fetchOpenOrders()).rejects.toThrow(ExchangeError);
    });

    it('미국 조회가 페이지 상한에서 잘리면 일부만 돌려주지 않고 BadResponse 다', async () => {
        mockFetch.mockImplementation(async (url: string, init?: { body?: string }) => {
            if (String(url).includes('/oauth2/token')) return tokenOk();
            const key = (JSON.parse(init?.body ?? '{}') as { dataBody?: { nxt_key?: string } }).dataBody?.nxt_key ?? '';
            return jsonOk({ nxt_key: `K${key.length}`, Record1: [usRow()] });
        });

        await expect(newExchange({ holdingsMaxPages: 2 }).fetchOpenOrders('AAPL/USD')).rejects.toThrow(BadResponse);
    });

    it('미국 "자료 없음"(1861)은 빈 결과다', async () => {
        mockFetch.mockImplementation(async (url: string) => (String(url).includes('/oauth2/token')
            ? tokenOk()
            : { ok: true, status: 200, text: async () => JSON.stringify({ dataHeader: { processFlag: 'B', processCode: '1861' }, dataBody: {} }) }));

        await expect(newExchange().fetchOpenOrders('AAPL/USD')).resolves.toEqual([]);
    });

    it('국내 미체결의 주문 시각은 ordr_dt 와 ordr_tm 이 둘 다 맞을 때만 채우고, since 는 여전히 적용하지 않는다', async () => {
        const row = (no: string, over: Record<string, unknown>) => ({ ordr_no: no, stnd_is_no: 'A005930', trd_dl_ccd_nm: '현금매수', ordr_q: '1', tl_ccls_q: '0', nccls_q: '1', ordr_uprc: '70000', ordr_ccd: '00', ...over });
        routeTr(mockFetch, {
            [KBSEC_TR.TRADES_KR]: { Record1: [row('K1', { ordr_dt: '20260819', ordr_tm: '091500' }), row('K2', { ordr_dt: '20260819', ordr_tm: '      ' }), row('K3', {})] },
        });

        const orders = await newExchange().fetchOpenOrders('005930/KRW', Date.now() + 86_400_000);

        expect(orders.map(o => o.id)).toEqual(['K1', 'K2', 'K3']);
        expect(orders.map(o => o.timestamp)).toEqual([Date.UTC(2026, 7, 19, 0, 15, 0), undefined, undefined]);
        expect(orders[0]!.datetime).toBe('2026-08-19T00:15:00.000Z');
    });
});

describe('C. cancelAllOrders — 미국 미체결도 취소한다', () => {
    const krRow = { ordr_no: 'K1', stnd_is_no: 'A005930', trd_dl_ccd_nm: '현금매수', ordr_q: '1', tl_ccls_q: '0', nccls_q: '1', ordr_uprc: '70000', ordr_ccd: '00', sor_ordr_ccd: 'K' };
    const usRow = (no: string, tick: string, over: Record<string, unknown> = {}) => ({ ordr_no: no, shrt_is_cd: tick, etc_trd_ccd: '02', frgn_ordr_q_p6: '1.000000', frgn_ordr_prc_p6: '10.000000', nccls_q_p6: '1.000000', ccls_q_p6: '0.000000', ...over });

    it('국내와 미국 미체결을 각자 경로로 취소하고, 미국 취소는 원주문번호와 티커를 SKAM2102 에 보낸다', async () => {
        routeTr(mockFetch, {
            [KBSEC_TR.TRADES_KR]: { Record1: [krRow] }, [TR_STATUS]: byDeal([usRow('U1', 'AAPL')]),
            [KBSEC_TR.CANCEL_KR]: { ordr_no: 'C1' }, [KBSEC_TR.AMEND_CANCEL_US]: { ordr_no: 'C2' },
        });

        const results = await newExchange().cancelAllOrders();

        expect(results.map(o => [o.id, o.symbol, o.status])).toEqual([['K1', '005930/KRW', 'canceled'], ['U1', 'AAPL/USD', 'canceled']]);
        expect(trBody(mockFetch, KBSEC_TR.AMEND_CANCEL_US).dataBody).toMatchObject({ is_cd: 'AAPL', orgn_ordr_no: 'U1', crct_cncl_clsf: '2' });
        expect((results[1]!.info as { cancelResponse: unknown }).cancelResponse).toEqual({ ordr_no: 'C2' });
    });

    it('미국 취소 하나가 거절돼도 던지지 않고 그 주문은 open 과 cancelError 로 돌려준다(계약 8)', async () => {
        routeTr(mockFetch, {
            [KBSEC_TR.TRADES_KR]: { Record1: [] }, [TR_STATUS]: byDeal([usRow('U1', 'AAPL'), usRow('U2', 'MSFT')]),
            [KBSEC_TR.AMEND_CANCEL_US]: (body: Record<string, unknown>) => (body.orgn_ordr_no === 'U2' ? '취소할 수 없는 주문입니다' : { ordr_no: 'C2' }),
        });

        const results = await newExchange().cancelAllOrders();

        expect(results.map(o => o.status)).toEqual(['canceled', 'open']);
        expect((results[1]!.info as { cancelError: string }).cancelError).toContain('취소할 수 없는 주문입니다');
    });

    it('주문번호가 없는 미체결 행은 취소 요청 없이 cancelError 로 돌려준다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.TRADES_KR]: { Record1: [] }, [TR_STATUS]: byDeal([usRow('', 'AAPL')]) });

        const results = await newExchange().cancelAllOrders(undefined, { market: 'US' });

        expect(results).toHaveLength(1);
        expect(results[0]!.status).toBe('open');
        expect((results[0]!.info as { cancelError: string }).cancelError).toContain('주문번호');
        expect(calledTrs(mockFetch)).not.toContain(KBSEC_TR.AMEND_CANCEL_US.toLowerCase());
    });

    it('국내 미체결을 먼저 취소하고 그 뒤에 미국 미체결을 조회한다', async () => {
        routeTr(mockFetch, {
            [KBSEC_TR.TRADES_KR]: { Record1: [krRow] }, [TR_STATUS]: byDeal([usRow('U1', 'AAPL')]),
            [KBSEC_TR.CANCEL_KR]: { ordr_no: 'C1' }, [KBSEC_TR.AMEND_CANCEL_US]: { ordr_no: 'C2' },
        });

        await newExchange().cancelAllOrders();

        const status = TR_STATUS.toLowerCase();
        expect(calledTrs(mockFetch)).toEqual([KBSEC_TR.TRADES_KR.toLowerCase(), KBSEC_TR.CANCEL_KR.toLowerCase(), status, status, KBSEC_TR.AMEND_CANCEL_US.toLowerCase()]);
    });

    it('국내 미체결 조회가 실패하면 아무것도 취소하지 않고 던진다(미국도 부르지 않는다)', async () => {
        routeTr(mockFetch, { [KBSEC_TR.TRADES_KR]: '조회 실패', [TR_STATUS]: byDeal([usRow('U1', 'AAPL')]) });

        await expect(newExchange().cancelAllOrders()).rejects.toThrow(ExchangeError);
        expect(calledTrs(mockFetch)).toEqual([KBSEC_TR.TRADES_KR.toLowerCase()]);
    });

    it('미국 조회가 영구 실패가 아닌 오류로 던지면 국내 취소는 이미 끝난 상태에서 그 오류를 던지고, 던지기 전에 국내 취소 요약을 warn 으로 남긴다', async () => {
        const warn = vi.spyOn(logger, 'warn').mockImplementation(() => undefined);
        routeTr(mockFetch, {
            [KBSEC_TR.TRADES_KR]: { Record1: [krRow, { ...krRow, ordr_no: 'K2' }] }, [TR_STATUS]: '조회 실패',
            [KBSEC_TR.CANCEL_KR]: (body: Record<string, unknown>) => (body.orgn_ordr_no === 'K2' ? '취소할 수 없는 주문입니다' : { ordr_no: 'C1' }),
        });

        await expect(newExchange().cancelAllOrders()).rejects.toThrow(ExchangeError);

        expect(calledTrs(mockFetch).filter(tr => tr === KBSEC_TR.CANCEL_KR.toLowerCase())).toHaveLength(2);
        const summary = warn.mock.calls.find(([, message]) => String(message).includes('국내 취소 결과 요약'));
        expect(summary?.[0]).toMatchObject({ attempted: 2, canceled: 1, failed: 1 });
    });

    it('미국 조회가 영구 실패 코드(I446)로 거절되면 국내 결과만 돌려준다. 미국을 명시했으면 던진다', async () => {
        const denied = (): unknown => ({ ok: true, status: 200, text: async () => JSON.stringify({ dataHeader: { processFlag: 'B', processCode: 'I446', processMessage: 'API 사용 권한이 없습니다.' }, dataBody: {} }) });
        mockFetch.mockImplementation(async (url: string) => {
            const u = String(url);
            if (u.includes('/oauth2/token')) return tokenOk();
            if (u.endsWith(`/api/v1/${TR_STATUS.toLowerCase()}`)) return denied();
            if (u.endsWith(`/api/v1/${KBSEC_TR.TRADES_KR.toLowerCase()}`)) return jsonOk({ Record1: [krRow] });
            return jsonOk({ ordr_no: 'C1' });
        });
        const exchange = newExchange();

        const results = await exchange.cancelAllOrders();
        expect(results.map(o => [o.id, o.status])).toEqual([['K1', 'canceled']]);

        await expect(exchange.cancelAllOrders(undefined, { market: 'US' })).rejects.toThrow(PermissionDenied);
        await expect(exchange.cancelAllOrders('AAPL/USD')).rejects.toThrow(PermissionDenied);
    });

    it('미국 소수점 미체결(info.fractional)은 SKAM2102 가 아니라 SKAM2202 로 취소하고, 일반 주문은 SKAM2102 로 취소한다', async () => {
        routeTr(mockFetch, {
            [TR_STATUS]: byDeal([usRow('U1', 'AAPL')], [usRow('F1', 'AAPL', { nccls_q_p6: '0.500000', frgn_ordr_q_p6: '0.500000' })]),
            [KBSEC_TR.AMEND_CANCEL_US]: { ordr_no: 'C2' }, [KBSEC_TR.FRAC_CANCEL_US]: { ordr_no: 'C3' },
        });

        const results = await newExchange().cancelAllOrders(undefined, { market: 'US' });

        expect(results.map(o => [o.id, o.status])).toEqual([['U1', 'canceled'], ['F1', 'canceled']]);
        expect(trBody(mockFetch, KBSEC_TR.AMEND_CANCEL_US).dataBody).toMatchObject({ orgn_ordr_no: 'U1' });
        expect(trBody(mockFetch, KBSEC_TR.FRAC_CANCEL_US).dataBody).toMatchObject({ frgn_krx_ccd: 'US', crct_cncl_clsf: '2', orgn_ordr_no: 'F1' });
        expect(calledTrs(mockFetch).filter(tr => tr === KBSEC_TR.AMEND_CANCEL_US.toLowerCase())).toHaveLength(1);
        expect((results[1]!.info as { cancelResponse: unknown }).cancelResponse).toEqual({ ordr_no: 'C3' });
    });

    it('소수점 취소가 거절돼도 던지지 않고 그 주문은 open 과 cancelError 로 돌려준다(계약 8)', async () => {
        routeTr(mockFetch, {
            [TR_STATUS]: byDeal([], [usRow('F1', 'AAPL')]), [KBSEC_TR.FRAC_CANCEL_US]: '취소할 수 없는 주문입니다',
        });

        const results = await newExchange().cancelAllOrders(undefined, { market: 'US' });

        expect(results.map(o => o.status)).toEqual(['open']);
        expect((results[0]!.info as { cancelError: string }).cancelError).toContain('취소할 수 없는 주문입니다');
    });
});

describe('F1·F2·F4. 미국 미체결 — 소수점 구별, 영구 실패, 티커 없는 행', () => {
    const row = (over: Record<string, unknown> = {}) => ({
        ordr_dt: '20260819', ordr_tm: '093000', ordr_no: 'U1', shrt_is_cd: 'AAPL', etc_trd_ccd: '01', frgn_ordr_typ_cd: 'E',
        frgn_ordr_q_p6: '0.500000', frgn_ordr_prc_p6: '0.000000', ccls_q_p6: '0.000000', frgn_ccls_prc_p6: '0.000000', nccls_q_p6: '0.500000', fcrncy_ordr_amt: '0.00', ...over,
    });
    const denied = () => ({ ok: true, status: 200, text: async () => JSON.stringify({ dataHeader: { processFlag: 'B', processCode: 'I446', processMessage: 'API 사용 권한이 없습니다.' }, dataBody: {} }) });
    const deniedRoute = () => mockFetch.mockImplementation(async (url: string) => {
        const u = String(url);
        if (u.includes('/oauth2/token')) return tokenOk();
        if (u.endsWith(`/api/v1/${TR_STATUS.toLowerCase()}`)) return denied();
        return jsonOk({ Record1: [] });
    });

    it('거래구분 1(일반)과 2(소수점)로 두 번 부르고, 소수점 행에만 info.fractional 이 true 다', async () => {
        routeTr(mockFetch, { [TR_STATUS]: byDeal([row({ ordr_no: 'G1' })], [row({ ordr_no: 'F1' })]) });

        const orders = await newExchange().fetchOpenOrders('AAPL/USD');

        expect(dealsSent()).toEqual(['1', '2']);
        expect(orders.map(o => [o.id, (o.info as { fractional: boolean }).fractional])).toEqual([['G1', false], ['F1', true]]);
        expect((orders[1]!.info as { ordr_no: string }).ordr_no).toBe('F1');
    });

    it('소수점 행은 잔량이 0 이어도 주문수량 0 에 외화주문금액이 있으면(금액 기준) open 이고 cost 에 그 금액이 실린다', async () => {
        const amountBased = row({ ordr_no: 'F2', frgn_ordr_q_p6: '0.000000', nccls_q_p6: '0.000000', fcrncy_ordr_amt: '10.50' });
        const done = row({ ordr_no: 'F3', frgn_ordr_q_p6: '0.200000', ccls_q_p6: '0.200000', frgn_ccls_prc_p6: '200.000000', nccls_q_p6: '0.000000', fcrncy_ordr_amt: '40.00' });
        const empty = row({ ordr_no: 'F4', frgn_ordr_q_p6: '0.000000', nccls_q_p6: '0.000000', fcrncy_ordr_amt: '0.00' });
        routeTr(mockFetch, { [TR_STATUS]: byDeal([], [amountBased, done, empty]) });

        const orders = await newExchange().fetchOpenOrders();

        expect(orders.map(o => o.id)).toEqual(['F2']);
        expect(orders[0]).toMatchObject({ status: 'open', cost: 10.5, symbol: 'AAPL/USD', side: 'sell' });
    });

    it('일반 행은 잔량이 0 이면 금액이 있어도 open 이 아니다', async () => {
        routeTr(mockFetch, { [TR_STATUS]: byDeal([row({ ordr_no: 'G1', frgn_ordr_q_p6: '0.000000', nccls_q_p6: '0.000000', fcrncy_ordr_amt: '10.50' })]) });

        await expect(newExchange().fetchOpenOrders()).resolves.toEqual([]);
    });

    it('심볼도 market 도 없이 불렀는데 미국이 영구 실패(I446)로 거절되면 국내 결과만 돌려주고 warn 은 인스턴스당 한 번이며, 래치로 요청도 한 번이다', async () => {
        const warn = vi.spyOn(logger, 'warn').mockImplementation(() => undefined);
        deniedRoute();
        const exchange = newExchange();

        await expect(exchange.fetchOpenOrders()).resolves.toEqual([]);
        await expect(exchange.fetchOpenOrders()).resolves.toEqual([]);

        expect(dealsSent()).toEqual(['1']);   // 첫 호출의 일반 조회만 나가고 래치가 걸려 이후에는 요청이 없다
        expect(warn.mock.calls.filter(([, message]) => String(message).includes('국내 결과만 돌려준다'))).toHaveLength(1);
    });

    it('미국을 명시한 호출(미국 심볼, market US)은 영구 실패를 던지고, 래치된 뒤에도 요청 없이 던진다', async () => {
        deniedRoute();
        const exchange = newExchange();

        await expect(exchange.fetchOpenOrders('AAPL/USD')).rejects.toThrow(PermissionDenied);
        await expect(exchange.fetchOpenOrders(undefined, undefined, undefined, { market: 'US' })).rejects.toThrow(PermissionDenied);
        await expect(exchange.fetchOpenOrders('AAPL/USD')).rejects.toThrow(PermissionDenied);

        expect(dealsSent()).toEqual(['1']);
    });

    it('영구 실패가 아닌 오류(알 수 없는 업무 오류, 네트워크)는 심볼 없이 불러도 던진다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.TRADES_KR]: { Record1: [] }, [TR_STATUS]: '조회할 수 없습니다' });
        await expect(newExchange().fetchOpenOrders()).rejects.toThrow(ExchangeError);

        mockFetch.mockReset();
        mockFetch.mockImplementation(async (url: string) => {
            if (String(url).includes('/oauth2/token')) return tokenOk();
            if (String(url).endsWith(`/api/v1/${TR_STATUS.toLowerCase()}`)) throw new TypeError('fetch failed');
            return jsonOk({ Record1: [] });
        });
        await expect(newExchange({ maxRetriesOnFailure: 0 }).fetchOpenOrders()).rejects.toThrow();
    });

    it('래치는 TR 단위라 같은 인스턴스의 fetchOverseasOrderStatus 도 막고, 새 인스턴스는 푼다', async () => {
        deniedRoute();
        const exchange = newExchange();
        await exchange.fetchOpenOrders();

        await expect(exchange.fetchOverseasOrderStatus(Date.now())).rejects.toThrow(PermissionDenied);
        expect(dealsSent()).toHaveLength(1);

        mockFetch.mockClear();
        routeTr(mockFetch, { [TR_STATUS]: { Record1: [] } });
        await expect(newExchange().fetchOpenOrders()).resolves.toEqual([]);
        expect(dealsSent()).toEqual(['1', '2']);
    });

    it('미국 심볼로 불렀는데 미체결 행의 단축종목코드가 비어 있으면 BadResponse 다(빈 목록으로 답하지 않는다)', async () => {
        routeTr(mockFetch, { [TR_STATUS]: byDeal([row({ ordr_no: 'U9', shrt_is_cd: '' })]) });

        await expect(newExchange().fetchOpenOrders('AAPL/USD')).rejects.toThrow(BadResponse);
    });

    it('단축종목코드가 빈 행이 미체결이 아니면(잔량 0) 심볼 필터에 걸리지 않는다', async () => {
        routeTr(mockFetch, { [TR_STATUS]: byDeal([row({ ordr_no: 'U9', shrt_is_cd: '', nccls_q_p6: '0.000000' })]) });

        await expect(newExchange().fetchOpenOrders('AAPL/USD')).resolves.toEqual([]);
    });

    it('심볼 없이 부르면 단축종목코드가 빈 행을 symbol 없이 그대로 돌려준다', async () => {
        routeTr(mockFetch, { [TR_STATUS]: byDeal([row({ ordr_no: 'U9', shrt_is_cd: '' })]) });

        const orders = await newExchange().fetchOpenOrders(undefined, undefined, undefined, { market: 'US' });

        expect(orders).toHaveLength(1);
        expect(orders[0]!.id).toBe('U9');
        expect(orders[0]!.symbol).toBeUndefined();
    });
});

describe('D. 미국 소수점 매도', () => {
    const sell = (amount: number, params: Record<string, unknown> = {}, ex = newExchange()) =>
        ex.createOrder('AAPL/USD', 'market', 'sell', amount, undefined, { fractional: true, ...params });

    it('SKAM2201 을 수량 기준 매도로 정확히 한 번 부른다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.FRAC_ORDER_US]: { ordr_no: 'F1' } });

        const order = await sell(0.5);

        expect(calledTrs(mockFetch)).toEqual([KBSEC_TR.FRAC_ORDER_US.toLowerCase()]);
        expect(trBody(mockFetch, KBSEC_TR.FRAC_ORDER_US).dataBody).toEqual({
            frgn_krx_ccd: 'US', trd_dl_ccd: '01', is_cd: 'AAPL', amt_q_clsf: '1', tv_s_est_f: '0', frgn_ordr_typ_cd: 'E', crncy_ccd: '1', ordr_amt: '',
            dcml_ordr_q_p6: '0.500000', frgn_ordr_prc_p4: '', spclz_ordr_ccd: '34', cpn_cd: '', cutn_mtr_cnfr_f: '',
        });
        expect(order).toMatchObject({ id: 'F1', type: 'market', side: 'sell', amount: 0.5, status: 'open' });
        expect((order.info as { fillConfirmed: boolean; fractional: boolean })).toMatchObject({ fillConfirmed: false, fractional: true });
    });

    it('sellAll 이면 전량매도(1)다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.FRAC_ORDER_US]: { ordr_no: 'F1' } });
        await sell(2, { sellAll: true });
        expect(trBody(mockFetch, KBSEC_TR.FRAC_ORDER_US).dataBody).toMatchObject({ tv_s_est_f: '1', dcml_ordr_q_p6: '2.000000' });
    });

    // 6자리 아래는 버린다. 0.29 는 이진수로 0.28999999999999998 이라 곱셈 기반 버림은 0.28 이 된다.
    it.each([
        [0.1435, '0.143500'], [2.14, '2.140000'], [0.29, '0.290000'], [0.1234567, '0.123456'], [0.9999999, '0.999999'], [12, '12.000000'], [1.1, '1.100000'],
    ])('수량 %s 는 %s 로 보낸다(버림, 반올림 아님)', async (amount, expected) => {
        routeTr(mockFetch, { [KBSEC_TR.FRAC_ORDER_US]: { ordr_no: 'F1' } });
        await sell(amount);
        expect(trBody(mockFetch, KBSEC_TR.FRAC_ORDER_US).dataBody.dcml_ordr_q_p6).toBe(expected);
    });

    it('6자리로 버린 수량이 0 이면 sellAll 이 아닐 때 요청 없이 InvalidOrder 다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.FRAC_ORDER_US]: { ordr_no: 'F1' } });

        await expect(sell(1e-7)).rejects.toThrow(InvalidOrder);
        await expect(sell(0.0000009)).rejects.toThrow(InvalidOrder);
        expect(calledTrs(mockFetch)).toEqual([]);
    });

    it('sellAll 이면 버린 수량이 0 이어도 보내고, 반환 amount 는 보낸(버린) 수량이다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.FRAC_ORDER_US]: { ordr_no: 'F1' } });

        const order = await sell(1e-7, { sellAll: true });
        expect(trBody(mockFetch, KBSEC_TR.FRAC_ORDER_US).dataBody).toMatchObject({ tv_s_est_f: '1', dcml_ordr_q_p6: '0.000000' });
        expect(order.amount ?? 0).toBe(0);   // safeOrder 는 0 수량을 비운다

        const truncated = await sell(0.1234567);
        expect(trBody(mockFetch, KBSEC_TR.FRAC_ORDER_US).dataBody.dcml_ordr_q_p6).toBe('0.123456');
        expect(truncated.amount).toBe(0.123456);
    });

    it('정규장 밖이면 요청을 하나도 보내지 않고 MarketClosed 다', async () => {
        vi.setSystemTime(KR_REGULAR);
        routeTr(mockFetch, {});

        await expect(sell(0.5)).rejects.toThrow(MarketClosed);
        expect(calledTrs(mockFetch)).toEqual([]);
    });

    it('연결이 끊기면 OrderOutcomeUnknown 이고 다시 보내지 않는다', async () => {
        let sent = 0;
        mockFetch.mockImplementation(async (url: string) => {
            if (String(url).includes('/oauth2/token')) return tokenOk();
            if (String(url).endsWith(`/api/v1/${KBSEC_TR.FRAC_ORDER_US.toLowerCase()}`)) sent++;
            throw Object.assign(new TypeError('fetch failed'), { cause: { code: 'ECONNRESET' } });
        });

        await expect(sell(0.5, {}, newExchange({ maxRetriesOnFailure: 3, maxRetriesOnFailureDelay: 0 }))).rejects.toThrow(OrderOutcomeUnknown);
        expect(sent).toBe(1);
    });

    it('업무 오류는 그대로 던진다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.FRAC_ORDER_US]: '거절' });
        await expect(sell(0.5)).rejects.toThrow(ExchangeError);
    });

    it('지정가 매도와 매수는 요청 없이 NotSupported 다', async () => {
        routeTr(mockFetch, {});
        const ex = newExchange();

        await expect(ex.createOrder('AAPL/USD', 'limit', 'sell', 0.5, 150, { fractional: true })).rejects.toThrow(NotSupported);
        await expect(ex.createOrder('AAPL/USD', 'market', 'buy', 0.5, undefined, { fractional: true })).rejects.toThrow(NotSupported);
        expect(calledTrs(mockFetch)).toEqual([]);
    });
});
