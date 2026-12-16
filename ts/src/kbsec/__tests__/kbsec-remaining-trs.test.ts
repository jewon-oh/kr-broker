/**
 * @fileoverview KB증권 확장 조회·주문 11종 — 이전에 공개 메서드가 없던 공식 TR 을 연결한 것이다.
 *
 * 조회 9종: `fetchOverseasStockMaster`(SIAM4983) · `fetchTotalAssetValuation`(SSQM0009) · `fetchHoldingQuantities`(SSQM1801) ·
 * `fetchOverseasPnlToday`(SPQM2206) · `fetchOverseasPnlPeriod`(SPQM2207) · `fetchOrderExecutionStatus`(SSQM0832) ·
 * `fetchRealtimeOrderExecutions`(SSQM0833) · `fetchCurrencyDeposits`(SPQM2220) · `fetchOverseasBalanceValuation`(SPQO2226).
 * 주문 2종: `cancelFractionalOrder`(SSAM5764) · `cancelOverseasFractionalOrder`(SKAM2202).
 *
 * 메서드마다 요청 본문, 반환값, 필수 인자가 빠졌을 때 요청 0회, 영구 실패(I446) 래치를 본다. 주문 2종은 시간 초과가 `OrderOutcomeUnknown` 이고 요청 1회다.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

const { mockFetch } = vi.hoisted(() => ({ mockFetch: vi.fn() }));
global.fetch = mockFetch as unknown as typeof fetch;

import { kbsec } from '../../kbsec';
import { ArgumentsRequired, BadRequest, BadResponse, ExchangeError, NotSupported, OrderOutcomeUnknown, PermissionDenied } from '../../base/errors';
import { KBSEC_ORDER_TR_CODES, KBSEC_TR } from '../kbsec-types';
import { KBSEC_TR_INPUTS } from '../kbsec-tr-inputs';
import { __resetKbsecTokenBreaker, resetMarketCalendar } from '../../testing';
import { KIS_MASTER_FIXTURE } from '../../__tests__/support/kis-master-fixture';
import { CREDS, bizError, calledTrs, envelope, routeTr, tokenOk, trBody } from './support/kbsec-fetch';

/** 2026-09-22(화) 10:00 KST — KRX 정규장. 미국은 같은 날 21:00 ET 전이라 닫힌 시각이다(9/21 21:00 ET 는 장 마감 뒤). */
const KR_REGULAR = new Date('2026-09-22T01:00:00Z');
/** 2026-09-22(화) 10:00 ET — 미국 정규장. KRX 는 닫혔다. */
const US_REGULAR = new Date('2026-09-22T14:00:00Z');

const CALENDAR = { bfr_bsns_dt: '20260921', std_bsnss_dt: '20260922', next_biz_dt: '20260923' };

const newExchange = (options: Record<string, unknown> = {}) => new kbsec({
    ...CREDS, rateLimit: 0, options: { masterData: KIS_MASTER_FIXTURE, ...options },
});

/** 응답 없이 시간 초과로 끝나는 요청. 주문 TR 에만 건다. */
const timeoutFor = (tr: string, rest: (url: string) => unknown) => {
    mockFetch.mockImplementation(async (url: string) => {
        if (String(url).includes('/oauth2/token')) return tokenOk();
        if (String(url).endsWith(`/api/v1/${tr.toLowerCase()}`)) throw Object.assign(new Error('timed out'), { name: 'TimeoutError' });
        return rest(String(url));
    });
};

const emptyRoute = (url: string) => (url.endsWith(`/api/v1/${KBSEC_TR.MARKET_STATUS.toLowerCase()}`)
    ? envelope({ processFlag: 'A', processCode: '0011' }, CALENDAR)
    : envelope({ processFlag: 'A', processCode: '0011' }, {}));

const requestsTo = (tr: string): number => calledTrs(mockFetch).filter((t) => t === tr.toLowerCase()).length;

beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(KR_REGULAR);
    mockFetch.mockReset();
    __resetKbsecTokenBreaker();
    resetMarketCalendar();
});
afterEach(() => {
    vi.useRealTimers();
});

describe('배선', () => {
    it('조회 9종은 조회 TR 이고 취소 2종은 주문 TR 이다', () => {
        for (const tr of [
            KBSEC_TR.MASTER_OVERSEAS, KBSEC_TR.ASSET_VALUATION_TOTAL, KBSEC_TR.HOLDINGS, KBSEC_TR.PNL_TODAY_US, KBSEC_TR.PNL_PERIOD_US,
            KBSEC_TR.ORDERS_KR, KBSEC_TR.REALTIME_EXECUTIONS_KR, KBSEC_TR.DEPOSIT_CHANGES_US, KBSEC_TR.BALANCE_VALUATION_US,
        ]) {
            expect(KBSEC_ORDER_TR_CODES.has(tr), tr).toBe(false);
        }
        expect(KBSEC_ORDER_TR_CODES.has(KBSEC_TR.FRAC_CANCEL_KR)).toBe(true);
        expect(KBSEC_ORDER_TR_CODES.has(KBSEC_TR.FRAC_CANCEL_US)).toBe(true);
    });

    it('해외 종목 마스터의 입력표는 원본 121개 필드를 이름 하나씩으로 줄인 61개다', () => {
        expect(KBSEC_TR_INPUTS.SIAM4983!).toHaveLength(61);
        expect(new Set(KBSEC_TR_INPUTS.SIAM4983!).size).toBe(61);
        expect(KBSEC_TR_INPUTS.SIAM4983!.some((name) => name.startsWith('o_'))).toBe(false);
    });
});

describe('fetchOverseasStockMaster (SIAM4983)', () => {
    const row = { stnd_is_cd: 'US0000000001', symbl_is_cd: 'AAPL', iso_cd: 'US', hngl_is_nm: '애플', eng_is_nm: 'APPLE INC', frex_cd: 'NAS', dl_crncy_cd: 'USD', dcml_trd_f: '1' };
    const blank = { stnd_is_cd: '', symbl_is_cd: '', iso_cd: '', hngl_is_nm: '', eng_is_nm: '', frex_cd: '', dl_crncy_cd: '', dcml_trd_f: ' ' };

    it('stnd_is_cd 에 티커를 보내고, params 는 입력 필드 이름에 드는 키만 더하며 stnd_is_cd 는 덮지 못한다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.MASTER_OVERSEAS]: { Record1: [row] } });

        await newExchange().fetchOverseasStockMaster('AAPL/USD', { iso_cd: 840, bogus: 'x', stnd_is_cd: 'OTHER' });

        const body = trBody(mockFetch, KBSEC_TR.MASTER_OVERSEAS).dataBody;
        expect(Object.keys(body)).toEqual([...KBSEC_TR_INPUTS.SIAM4983!]);
        expect(body.stnd_is_cd).toBe('AAPL');
        expect(body.iso_cd).toBe('840');
        expect(body).not.toHaveProperty('bogus');
        expect(Object.entries(body).filter(([, value]) => value !== '').map(([key]) => key)).toEqual(['stnd_is_cd', 'iso_cd']);
    });

    it('티커만 줘도 받고, 심볼이 없으면 요청 없이 ArgumentsRequired, 국내 종목이면 NotSupported 다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.MASTER_OVERSEAS]: { Record1: [row] } });

        await newExchange().fetchOverseasStockMaster('AAPL');
        expect(trBody(mockFetch, KBSEC_TR.MASTER_OVERSEAS).dataBody.stnd_is_cd).toBe('AAPL');
        mockFetch.mockClear();
        await expect(newExchange().fetchOverseasStockMaster(undefined as never)).rejects.toThrow(ArgumentsRequired);
        await expect(newExchange().fetchOverseasStockMaster('')).rejects.toThrow(ArgumentsRequired);
        await expect(newExchange().fetchOverseasStockMaster('005930/KRW')).rejects.toThrow(NotSupported);
        expect(calledTrs(mockFetch)).toEqual([]);
    });

    it('행을 옮기고 값이 전부 빈 행은 거른다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.MASTER_OVERSEAS]: { grid_cnt: '2', Record1: [row, blank] } });

        const rows = await newExchange().fetchOverseasStockMaster('AAPL/USD');

        expect(rows).toHaveLength(1);
        expect(rows[0]).toMatchObject({
            symbol: 'AAPL/USD', code: 'AAPL', standardCode: 'US0000000001', name: '애플', englishName: 'APPLE INC', exchange: 'NAS', currency: 'USD', fractional: '1',
        });
        expect(rows[0]!.info).toEqual(row);
    });

    it('1861(자료 없음)과 빈 행만 오면 빈 배열이다 — 조회 실패가 아니다', async () => {
        mockFetch.mockImplementation(async (url: string) => String(url).includes('/oauth2/token')
            ? tokenOk()
            : envelope({ processFlag: 'A', processCode: '1861', processMessage: '조회할 자료가 없습니다.' }, { Record1: [blank, blank] }));

        await expect(newExchange().fetchOverseasStockMaster('AAPL/USD')).resolves.toEqual([]);
    });

    it('통화가 USD 가 아니면 symbol 을 채우지 않는다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.MASTER_OVERSEAS]: { Record1: [{ ...row, dl_crncy_cd: 'HKD' }] } });

        const rows = await newExchange().fetchOverseasStockMaster('AAPL/USD');

        expect(rows[0]!.symbol).toBeUndefined();
        expect(rows[0]!.currency).toBe('HKD');
    });
});

describe('fetchTotalAssetValuation (SSQM0009)', () => {
    const query = { inquiryBy: 'customer', basis: 'account', securities: 'stockAndGold' } as const;

    it('조회구분·기준·유가증권구분을 명세의 코드로 보낸다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.ASSET_VALUATION_TOTAL]: { Record1: [] } });

        await newExchange().fetchTotalAssetValuation({ ...query, date: Date.UTC(2026, 8, 21, 16, 0) });

        expect(trBody(mockFetch, KBSEC_TR.ASSET_VALUATION_TOTAL).dataBody).toEqual({
            inq_clsf: '3', emp_no: '', inq_std_clsf: '2', sum_cd: '', q_typ: '', scrts_ccd: '9', inq_dt: '20260922', inq_micro_ttm: '', lstng_dscnt_is_xcl_f: '',
        });
    });

    it('세 코드가 모두 매핑된다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.ASSET_VALUATION_TOTAL]: { Record1: [] } });

        await newExchange().fetchTotalAssetValuation({ inquiryBy: 'manager', basis: 'product', securities: 'stock' });
        expect(trBody(mockFetch, KBSEC_TR.ASSET_VALUATION_TOTAL).dataBody).toMatchObject({ inq_clsf: '1', inq_std_clsf: '1', scrts_ccd: '1', inq_dt: '' });
        await newExchange().fetchTotalAssetValuation({ inquiryBy: 'solicitor', basis: 'productTypeTotal', securities: 'gold' });
        expect(trBody(mockFetch, KBSEC_TR.ASSET_VALUATION_TOTAL).dataBody).toMatchObject({ inq_clsf: '2', inq_std_clsf: '3', scrts_ccd: '2' });
        await newExchange().fetchTotalAssetValuation({ inquiryBy: 'customer', basis: 'accountTotal', securities: 'derivatives' });
        expect(trBody(mockFetch, KBSEC_TR.ASSET_VALUATION_TOTAL).dataBody).toMatchObject({ inq_clsf: '3', inq_std_clsf: '4', scrts_ccd: '3' });
    });

    it('필수 인자가 하나라도 없으면 요청 없이 ArgumentsRequired 다', async () => {
        const exchange = newExchange();
        await expect(exchange.fetchTotalAssetValuation(undefined as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchTotalAssetValuation({ basis: 'account', securities: 'stock' } as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchTotalAssetValuation({ inquiryBy: 'customer', securities: 'stock' } as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchTotalAssetValuation({ inquiryBy: 'customer', basis: 'account' } as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchTotalAssetValuation({ ...query, securities: 'bond' } as never)).rejects.toThrow(BadRequest);
        expect(mockFetch).not.toHaveBeenCalled();
    });

    it('머리와 행을 옮기되 고객명과 계좌번호는 통합 필드로 올리지 않는다', async () => {
        routeTr(mockFetch, {
            [KBSEC_TR.ASSET_VALUATION_TOTAL]: {
                inq_dt: '20260922', inq_micro_ttm: '100000000000', cs_grd_nm: '일반', cs_invst_dspstn_nm: '안정형', invst_rcmnd_psbl_f_nm: '가능',
                info_ofr_clsf_nm: '제공', title: '총자산', grid_cnt: '1',
                Record1: [{
                    old_ac_no: 'FAKE-OLD-AC', cs_nm: '가명', ac_ncknm: '별명', is_cd: '005930', is_nm: '삼성전자', gds_typ_dtls_nm: '주식',
                    scrts_knd_nm: '보통주', blnc_q: '3', byng_avr_prc_p6: '70000.000000', byng_amt: '210000', val_amt: '216000', now_prc_p6: '72000.000000',
                    val_pl: '6000', val_yld_p2: '2.86', val_sgrvt_p2: '100.00',
                }],
            },
        });

        const result = await newExchange().fetchTotalAssetValuation(query);

        expect(result).toMatchObject({
            date: '20260922', time: '100000000000', customerGradeName: '일반', investmentProfileName: '안정형', recommendableName: '가능',
            infoProvisionName: '제공', title: '총자산',
        });
        expect(result.rows[0]).toMatchObject({
            code: '005930', name: '삼성전자', productTypeName: '주식', securitiesKindName: '보통주', quantity: 3, averagePrice: 70000, purchaseAmount: 210000,
            valuationAmount: 216000, price: 72000, pnl: 6000, pnlRate: 2.86, weight: 100,
        });
        expect(Object.keys(result.rows[0]!)).not.toContain('customerName');
        expect(JSON.stringify(Object.keys(result.rows[0]!))).not.toMatch(/accountNo|nickname|cs_nm/);
        expect(result.rows[0]!.info).toMatchObject({ cs_nm: '가명', old_ac_no: 'FAKE-OLD-AC' });
        expect(result.info).toHaveProperty('title', '총자산');
    });
});

describe('fetchHoldingQuantities (SSQM1801)', () => {
    it('내부 잔고 조회와 같은 기본 입력(조회구분 1, 정규시장 1)으로 부르고 다음키를 끝까지 따라간다', async () => {
        const pages: Record<string, unknown> = {
            '': { nxt_key: 'K2', Record1: [{ is_no: 'A005930', is_nm: '삼성전자', ordr_psbl_q: '3', gnrl_q: '5' }] },
            K2: { nxt_key: '', Record1: [{ is_no: '247540', is_nm: '에코프로비엠', ordr_psbl_q: '0', gnrl_q: '2' }] },
        };
        routeTr(mockFetch, { [KBSEC_TR.HOLDINGS]: (body: Record<string, unknown>) => pages[String(body.nxt_key)] });

        const rows = await newExchange().fetchHoldingQuantities();

        expect(requestsTo(KBSEC_TR.HOLDINGS)).toBe(2);
        expect(trBody(mockFetch, KBSEC_TR.HOLDINGS).dataBody).toEqual({
            inq_clsf: '1', is_no: '', mkt_tm_ccd: '1', spclz_ordr_ccd: '', act_cd: '', nxt_key: 'K2',
        });
        expect(rows).toMatchObject([
            { symbol: '005930/KRW', code: '005930', name: '삼성전자', orderable: 3, general: 5 },
            { symbol: '247540/KRW', code: '247540', name: '에코프로비엠', orderable: 0, general: 2 },
        ]);
        expect(rows[0]!.info).toMatchObject({ is_no: 'A005930' });
    });

    it('연속조회가 상한에 걸리면 일부만 돌려주지 않고 BadResponse 다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.HOLDINGS]: { nxt_key: 'K9', Record1: [{ is_no: '005930', is_nm: '삼성전자', ordr_psbl_q: '1', gnrl_q: '1' }] } });

        await expect(newExchange({ holdingsMaxPages: 1 }).fetchHoldingQuantities()).rejects.toThrow(BadResponse);
    });
});

describe('fetchOverseasPnlToday (SPQM2206)', () => {
    const options = { marginType: 'krw', currencyBasis: 'foreign', exchangeRate: 'standard' } as const;
    /** 같은 필드 이름을 가진 그리드가 둘이다 — 시장별(앞)과 종목별(뒤). */
    const body = {
        ac_nm: '가명', fcrncy_pl_amt_p2: '12.34', nxt_key: '',
        Record1: [{ dl_mkt_ccd: '1', mkt_clsf_nm: '미국', crncy_cd: 'USD', fcrncy_trd_pl_sum_p2: '12.34', nxt_svcst_sum_p4: '0.5000' }],
        Record2: [{
            dl_mkt_ccd: '1', mkt_clsf_nm: '미국', frgn_krx_ccd: 'US', frgn_krx_clsf_nm: '미국', stnd_is_cd: 'US0000000001', shrt_is_cd: 'AAPL', shrt_is_nm: 'APPLE',
            byng_avr_prc_p6: '180.000000', ccls_q_p6: '2.000000', frgn_ccls_prc_p6: '190.000000', fcrncy_pl_amt_p2: '20.00', dcml_dl_f: 'Y', b_yld: '5.55',
        }],
    };

    it('날짜를 미국 현지 일자로 바꾸고 필수 코드와 거래구분 전체(0)를 보낸다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.PNL_TODAY_US]: body });

        // 2026-09-22 01:00Z 는 한국 9/22 10:00 이지만 미국 동부로는 9/21 21:00 이다.
        await newExchange().fetchOverseasPnlToday(KR_REGULAR.getTime(), options);

        expect(trBody(mockFetch, KBSEC_TR.PNL_TODAY_US).dataBody).toEqual({
            ordr_dt: '20260921', frgn_krx_ccd: '', stnd_is_cd: '', iso_cd: '', std_crncy_f: '1', exch_r_aplc_f: '2',
            fcrncy_pl_amt_p2: '', fcrncy_pl_amt_sum_p2: '', nxt_svcst_sum_p4: '', b_svcst1_p2: '', s_svcst1_p2: '', fcrncy_trd_pl_sum_p2: '',
            tl_krw_val_pl_amt: '', frgn_stk_mgn_ccd: '1', dl_clsf: '0', nxt_key: '',
        });
    });

    it('거래구분과 증거금·기준통화·환율 코드가 매핑된다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.PNL_TODAY_US]: body });
        const exchange = newExchange();

        await exchange.fetchOverseasPnlToday(KR_REGULAR.getTime(), { marginType: 'foreign', currencyBasis: 'krw', exchangeRate: 'exchangeSell', tradeType: 'fractional' });
        expect(trBody(mockFetch, KBSEC_TR.PNL_TODAY_US).dataBody).toMatchObject({ frgn_stk_mgn_ccd: '2', std_crncy_f: '2', exch_r_aplc_f: '1', dl_clsf: '2' });
        await exchange.fetchOverseasPnlToday(KR_REGULAR.getTime(), { ...options, tradeType: 'normal' });
        expect(trBody(mockFetch, KBSEC_TR.PNL_TODAY_US).dataBody).toMatchObject({ dl_clsf: '1' });
    });

    it('종목 그리드는 shrt_is_cd 가 있는 배열에서 고르고 시장별 그리드와 머리는 원문으로 둔다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.PNL_TODAY_US]: body });

        const result = await newExchange().fetchOverseasPnlToday(KR_REGULAR.getTime(), options);

        expect(result.currencyBasis).toBe('foreign');
        expect(result.marginType).toBe('krw');
        expect(result.rows).toHaveLength(1);
        expect(result.rows[0]).toMatchObject({ symbol: 'AAPL/USD', code: 'AAPL', name: 'APPLE', quantity: 2, price: 190, averagePrice: 180, pnl: 20 });
        expect(result.markets).toEqual(body.Record1);
        expect(result.summary).toMatchObject({ ac_nm: '가명', fcrncy_pl_amt_p2: '12.34' });
        expect(result.summary).not.toHaveProperty('Record1');
        expect(result.truncated).toBe(false);
    });

    it('값이 전부 빈 행은 거르고 행이 없으면 빈 배열이다(조회 실패가 아니다)', async () => {
        const blank = { dl_mkt_ccd: '', shrt_is_cd: '', shrt_is_nm: '', ccls_q_p6: '' };
        mockFetch.mockImplementation(async (url: string) => String(url).includes('/oauth2/token')
            ? tokenOk()
            : envelope({ processFlag: 'A', processCode: 'I749', processMessage: '해외주식 매매손익 내역이 없습니다.' }, { nxt_key: '', Record1: [blank, blank, blank] }));

        const result = await newExchange().fetchOverseasPnlToday(KR_REGULAR.getTime(), options);

        expect(result.rows).toEqual([]);
    });

    it('필수 인자가 없으면 요청 없이 ArgumentsRequired 다', async () => {
        const exchange = newExchange();
        await expect(exchange.fetchOverseasPnlToday(undefined, options)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasPnlToday(KR_REGULAR.getTime(), undefined as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasPnlToday(KR_REGULAR.getTime(), { currencyBasis: 'foreign', exchangeRate: 'standard' } as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasPnlToday(KR_REGULAR.getTime(), { marginType: 'krw', exchangeRate: 'standard' } as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasPnlToday(KR_REGULAR.getTime(), { marginType: 'krw', currencyBasis: 'foreign' } as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasPnlToday(KR_REGULAR.getTime(), { ...options, tradeType: 'everything' } as never)).rejects.toThrow(BadRequest);
        expect(mockFetch).not.toHaveBeenCalled();
    });
});

describe('fetchOverseasPnlPeriod (SPQM2207)', () => {
    const options = { marginType: 'foreign', currencyBasis: 'krw', exchangeRate: 'exchangeSell' } as const;
    const body = {
        ac_nm: '가명', tl_krw_val_pl_amt: '1000', nxt_key: '',
        Record1: [{ crncy_cd: 'USD', dl_mkt_ccd: '1', mkt_clsf_nm: '미국', fcrncy_trd_pl_sum_p2: '7.00' }],
        Record2: [{
            ordr_dt: '20260918', dl_mkt_ccd: '1', mkt_clsf_nm: '미국', frgn_krx_ccd: 'US', crncy_cd: 'USD', b_svcst1_p2: '0.10', s_svcst1_p2: '0.20',
            frgn_dl_tx_p4: '0.0100', fcrncy_trd_pl_sum_p2: '7.00', fcrncy_prft_pl_sum_p2: '6.70',
        }],
    };

    it('두 날짜를 미국 현지 일자로 바꾸고 거래구분은 주지 않으면 비운다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.PNL_PERIOD_US]: body });

        await newExchange().fetchOverseasPnlPeriod(Date.UTC(2026, 8, 1, 3, 0), KR_REGULAR.getTime(), options);

        expect(trBody(mockFetch, KBSEC_TR.PNL_PERIOD_US).dataBody).toEqual({
            strt_ordr_dt: '20260831', end_ordr_dt: '20260921', frgn_krx_ccd: '', stnd_is_cd: '', iso_cd: '', std_crncy_f: '2', exch_r_aplc_f: '1',
            frgn_stk_mgn_ccd: '2', dl_clsf: '', nxt_key: '',
        });
    });

    it('거래구분을 주면 코드로 보낸다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.PNL_PERIOD_US]: body });

        await newExchange().fetchOverseasPnlPeriod(Date.UTC(2026, 8, 1, 3, 0), KR_REGULAR.getTime(), { ...options, tradeType: 'normal' });

        expect(trBody(mockFetch, KBSEC_TR.PNL_PERIOD_US).dataBody).toMatchObject({ dl_clsf: '1' });
    });

    it('행은 ordr_dt 가 있는 그리드에서, 시장별 그리드는 원문으로 읽는다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.PNL_PERIOD_US]: body });

        const result = await newExchange().fetchOverseasPnlPeriod(Date.UTC(2026, 8, 1, 3, 0), KR_REGULAR.getTime(), options);

        expect(result.currencyBasis).toBe('krw');
        expect(result.marginType).toBe('foreign');
        expect(result.rows).toHaveLength(1);
        expect(result.rows[0]).toMatchObject({
            date: '20260918', marketName: '미국', exchange: 'US', currency: 'USD', buyCost: 0.1, sellCost: 0.2, tax: 0.01, tradePnl: 7, profitPnl: 6.7,
        });
        expect(result.markets).toEqual(body.Record1);
        expect(result.summary).toMatchObject({ tl_krw_val_pl_amt: '1000' });
    });

    it('I749 가 업무 오류(processFlag B)로 오면 빈 결과로 삼키지 않고 그대로 던진다', async () => {
        mockFetch.mockImplementation(async (url: string) => String(url).includes('/oauth2/token')
            ? tokenOk()
            : bizError('해외주식 매매손익 내역이 없습니다.', 'I749'));

        const error = await newExchange().fetchOverseasPnlPeriod(Date.UTC(2026, 8, 1, 3, 0), KR_REGULAR.getTime(), options).then(() => null, (e: unknown) => e) as ExchangeError;

        expect(error).toBeInstanceOf(ExchangeError);
        expect(error.brokerCode).toBe('I749');
    });

    it('필수 인자가 없으면 요청 없이 ArgumentsRequired 다', async () => {
        const exchange = newExchange();
        const at = KR_REGULAR.getTime();
        await expect(exchange.fetchOverseasPnlPeriod(undefined, at, options)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasPnlPeriod(at, undefined, options)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasPnlPeriod(at, at, undefined as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasPnlPeriod(at, at, { currencyBasis: 'krw', exchangeRate: 'standard' } as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasPnlPeriod(at, at, { marginType: 'krw', exchangeRate: 'standard' } as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasPnlPeriod(at, at, { marginType: 'krw', currencyBasis: 'krw' } as never)).rejects.toThrow(ArgumentsRequired);
        expect(mockFetch).not.toHaveBeenCalled();
    });
});

describe('fetchOrderExecutionStatus (SSQM0832)', () => {
    const row = {
        ordr_dt: '20260922', ordr_tm: '093000', ordr_no: '0000000011', stnd_is_cd: 'KR7005930003', hngl_shrt_nm: '삼성전자', trd_dl_ccd: '02', ordr_q: '10',
        tl_ccls_q: '4', nccls_q: '6', ordr_uprc: '70000', mkti_ccls_uprc: '69900',
    };

    it('기본은 전체·전체이고 조회일자는 한국 영업일 기준 오늘이다. 첫 쪽의 연속구분은 0 이다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.ORDERS_KR]: { nxt_key: '', Record1: [] } });

        await newExchange().fetchOrderExecutionStatus();

        expect(trBody(mockFetch, KBSEC_TR.ORDERS_KR).dataBody).toEqual({
            ccd: '1', inq_ccd: '9', cn_clsf: '0', is_typ_ccd: '', ordr_no: '', ordr_dt: '20260922', s_ccls_amt: '', b_ccls_amt: '', ccls_uprc: '',
            stnd_is_no: '', nxt_key: '', trd_clsf: '',
        });
    });

    it('filter 와 scope 가 코드로 매핑되고 since 는 그 한국 날짜로 보낸다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.ORDERS_KR]: { nxt_key: '', Record1: [] } });
        const exchange = newExchange();

        await exchange.fetchOrderExecutionStatus(Date.UTC(2026, 8, 20, 16, 0), { filter: 'filled', scope: 'elw' });
        expect(trBody(mockFetch, KBSEC_TR.ORDERS_KR).dataBody).toMatchObject({ ccd: '2', inq_ccd: '3', ordr_dt: '20260921' });
        await exchange.fetchOrderExecutionStatus(undefined, { filter: 'open', scope: 'stock' });
        expect(trBody(mockFetch, KBSEC_TR.ORDERS_KR).dataBody).toMatchObject({ ccd: '3', inq_ccd: '1' });
        await exchange.fetchOrderExecutionStatus(undefined, { scope: 'bond' });
        expect(trBody(mockFetch, KBSEC_TR.ORDERS_KR).dataBody).toMatchObject({ ccd: '1', inq_ccd: '2' });
        await exchange.fetchOrderExecutionStatus(undefined, { scope: 'general' });
        expect(trBody(mockFetch, KBSEC_TR.ORDERS_KR).dataBody).toMatchObject({ inq_ccd: '6' });
    });

    it('다음키를 따라가며 둘째 쪽부터 연속구분을 1 로 보내고 행을 옮긴다', async () => {
        routeTr(mockFetch, {
            [KBSEC_TR.ORDERS_KR]: (body: Record<string, unknown>) => (body.nxt_key === ''
                ? { nxt_key: 'N2', Record1: [row] }
                : { nxt_key: '', Record1: [{ ...row, ordr_no: '0000000012', trd_dl_ccd: '01' }] }),
        });

        const result = await newExchange().fetchOrderExecutionStatus();

        const bodies = mockFetch.mock.calls
            .filter((c) => String(c[0]).endsWith(`/api/v1/${KBSEC_TR.ORDERS_KR.toLowerCase()}`))
            .map((c) => JSON.parse((c[1] as { body: string }).body).dataBody as Record<string, unknown>);
        expect(bodies.map((b) => [b.cn_clsf, b.nxt_key])).toEqual([['0', ''], ['1', 'N2']]);
        expect(result.truncated).toBe(false);
        expect(result.rows).toMatchObject([
            { id: '0000000011', symbol: '005930/KRW', name: '삼성전자', side: 'buy', amount: 10, filled: 4, remaining: 6, price: 70000, average: 69900, timestamp: Date.UTC(2026, 8, 22, 0, 30) },
            { id: '0000000012', side: 'sell' },
        ]);
        expect(result.rows[0]!.info).toEqual(row);
    });

    it('통합 미체결 조회(fetchOpenOrders)는 이 TR 을 쓰지 않는다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.TRADES_KR]: { nxt_key: '', Record1: [] } });

        await newExchange().fetchOpenOrders('005930/KRW');

        expect(calledTrs(mockFetch)).not.toContain(KBSEC_TR.ORDERS_KR.toLowerCase());
    });

    it('잘못된 filter 는 요청 없이 BadRequest 다', async () => {
        await expect(newExchange().fetchOrderExecutionStatus(undefined, { filter: 'cancelled' as never })).rejects.toThrow(BadRequest);
        expect(mockFetch).not.toHaveBeenCalled();
    });
});

describe('fetchRealtimeOrderExecutions (SSQM0833)', () => {
    it('기본은 전체·전체·내림차순이다. 종목과 주문번호, 특화주문구분은 비운다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.REALTIME_EXECUTIONS_KR]: { Record1: [] } });

        await newExchange().fetchRealtimeOrderExecutions();

        expect(trBody(mockFetch, KBSEC_TR.REALTIME_EXECUTIONS_KR).dataBody).toEqual({
            is_cd: '', ccls_clsf: '2', trd_clsf: '0', srt_clsf: '0', ordr_dt: '20260922', ordr_no: '', spclz_ordr_ccd: '',
        });
    });

    it('filter·side·sort·symbol 이 코드로 매핑된다. 체결구분의 값 순서는 SSQM0832 와 다르다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.REALTIME_EXECUTIONS_KR]: { Record1: [] } });

        await newExchange().fetchRealtimeOrderExecutions(Date.UTC(2026, 8, 20, 16, 0), { filter: 'open', side: 'sell', sort: 'asc', symbol: '005930/KRW' });

        expect(trBody(mockFetch, KBSEC_TR.REALTIME_EXECUTIONS_KR).dataBody).toMatchObject({
            is_cd: '005930', ccls_clsf: '0', trd_clsf: '1', srt_clsf: '1', ordr_dt: '20260921',
        });
        await newExchange().fetchRealtimeOrderExecutions(undefined, { filter: 'filled', side: 'buy' });
        expect(trBody(mockFetch, KBSEC_TR.REALTIME_EXECUTIONS_KR).dataBody).toMatchObject({ ccls_clsf: '1', trd_clsf: '2' });
    });

    it('머리를 원문으로, 행을 옮긴다', async () => {
        routeTr(mockFetch, {
            [KBSEC_TR.REALTIME_EXECUTIONS_KR]: {
                tl_ordr_q: '10', ttl_ccls_q: '4', tl_s_ccls_amt: '0', tl_b_ccls_amt: '279600', tl_nccls_q: '6', grid_cnt1: '1',
                Record1: [{
                    ordr_no: '0000000011', is_cd: 'A005930', is_nm: '삼성전자', trd_dl_ccd: '02', ordr_q: '10', ordr_prc: '70000', ccls_q: '4', ccls_prc: '69900',
                    nccls_rv: '6', orgn_ordr_no: '0000000001', ordr_ttm: '093000',
                }],
            },
        });

        const result = await newExchange().fetchRealtimeOrderExecutions();

        expect(result.summary).toMatchObject({ tl_ordr_q: '10', ttl_ccls_q: '4', tl_b_ccls_amt: '279600', tl_nccls_q: '6' });
        expect(result.summary).not.toHaveProperty('Record1');
        expect(result.rows).toMatchObject([{
            id: '0000000011', originalId: '0000000001', symbol: '005930/KRW', name: '삼성전자', side: 'buy', amount: 10, price: 70000, filled: 4, filledPrice: 69900,
            remaining: 6, time: '093000',
        }]);
    });

    it('미국 종목은 요청 없이 NotSupported 이고 잘못된 코드 인자는 BadRequest 다', async () => {
        await expect(newExchange().fetchRealtimeOrderExecutions(undefined, { symbol: 'AAPL/USD' })).rejects.toThrow(NotSupported);
        await expect(newExchange().fetchRealtimeOrderExecutions(undefined, { side: 'both' as never })).rejects.toThrow(BadRequest);
        expect(mockFetch).not.toHaveBeenCalled();
    });
});

describe('cancelFractionalOrder (SSAM5764)', () => {
    /** `fetchFractionalOrders` 행의 모양. 원문(`info`)에 원주문 키가 있다. */
    const fractionalRow = {
        id: '0000000044',
        info: {
            ordr_dt: '20260922', ordr_no: '0000000044', dmstc_stk_dcml_trd_jb_ccd: '10', ordr_sqc: '7', bnf_is_cd: '005930', dmstc_stk_dcml_ordr_sq: '900001',
            tv_s_est_f: '0', shrt_is_cd: 'A005930', stnd_is_cd: 'KR7005930003', trd_clsf_nm: '매수',
        },
    };

    it('원주문 행의 키를 읽어 매매거래구분을 side 로 정해 보낸다. 같은 이름의 입력은 한 번만 보낸다', async () => {
        mockFetch.mockImplementation(async (url: string) => String(url).includes('/oauth2/token') ? tokenOk() : emptyRoute(String(url)));
        routeTr(mockFetch, { [KBSEC_TR.MARKET_STATUS]: CALENDAR, [KBSEC_TR.FRAC_CANCEL_KR]: { ordr_dt: '20260922', ordr_sqc: '7' } });

        const order = await newExchange().cancelFractionalOrder(fractionalRow, 'buy');

        const sent = mockFetch.mock.calls.find((c) => String(c[0]).endsWith('/api/v1/ssam5764'))![1] as { body: string };
        // 본문 문자열에서 같은 키가 두 번 나오지 않는다.
        expect(sent.body.match(/"ordr_sqc"/g)).toHaveLength(1);
        expect(sent.body.match(/"dmstc_stk_dcml_trd_jb_ccd"/g)).toHaveLength(1);
        expect(trBody(mockFetch, KBSEC_TR.FRAC_CANCEL_KR).dataBody).toEqual({
            is_cd: '005930', ordr_q_p6: '', ordr_amt: '', spclz_ordr_ccd: '', dcml_ordr_std_ccd: '', rsv_typ_ordr_f: '', rsv_typ_ordr_acpt_dt: '',
            rsv_typ_ordr_sq: '', rsv_typ_ordr_sqc: '', rsv_amt: '', acpt_sq: '', cpn_cd: '', tv_s_est_f: '0', dmstc_stk_dcml_trd_jb_ccd: '10',
            ordr_sqc: '7', dmstc_stk_dcml_evnt_ccd: '', ordr_dt: '20260922', bnf_is_cd: '005930', trd_dl_ccd: '02', dmstc_stk_dcml_ordr_sq: '900001',
        });
        expect(order).toMatchObject({ id: '0000000044', symbol: '005930/KRW', side: 'buy', status: 'canceled' });
        expect(order.info).toEqual({ ordr_dt: '20260922', ordr_sqc: '7' });
    });

    it('매도 취소는 매매거래구분 01 이고 행 대신 원문 사전을 줘도 된다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.MARKET_STATUS]: CALENDAR, [KBSEC_TR.FRAC_CANCEL_KR]: {} });

        await newExchange().cancelFractionalOrder(fractionalRow.info, 'sell');

        expect(trBody(mockFetch, KBSEC_TR.FRAC_CANCEL_KR).dataBody).toMatchObject({ trd_dl_ccd: '01', is_cd: '005930', ordr_dt: '20260922' });
    });

    it.each(['ordr_dt', 'ordr_sqc', 'bnf_is_cd', 'dmstc_stk_dcml_ordr_sq', 'shrt_is_cd'])('원주문 키 %s 가 비면 요청 없이 ArgumentsRequired 다', async (key) => {
        const info = { ...fractionalRow.info, [key]: '' };

        await expect(newExchange().cancelFractionalOrder({ info }, 'buy')).rejects.toThrow(ArgumentsRequired);
        expect(mockFetch).not.toHaveBeenCalled();
    });

    it('행이나 side 가 없으면 요청 없이 ArgumentsRequired 다', async () => {
        await expect(newExchange().cancelFractionalOrder(undefined as never, 'buy')).rejects.toThrow(ArgumentsRequired);
        await expect(newExchange().cancelFractionalOrder(fractionalRow, undefined as never)).rejects.toThrow(ArgumentsRequired);
        await expect(newExchange().cancelFractionalOrder(fractionalRow, 'hold' as never)).rejects.toThrow(BadRequest);
        expect(mockFetch).not.toHaveBeenCalled();
    });

    it('params 가 라이브러리가 채운 키를 다른 값으로 덮으려 하면 요청 없이 BadRequest 다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.MARKET_STATUS]: CALENDAR });

        await expect(newExchange().cancelFractionalOrder(fractionalRow, 'buy', { is_cd: '000660' })).rejects.toThrow(BadRequest);
        expect(requestsTo(KBSEC_TR.FRAC_CANCEL_KR)).toBe(0);
    });

    it('장 시간 밖(KST 23:00)에도 캘린더 조회 없이 취소 요청을 한 번 보낸다', async () => {
        vi.setSystemTime(US_REGULAR); // KST 23:00
        routeTr(mockFetch, { [KBSEC_TR.MARKET_STATUS]: CALENDAR, [KBSEC_TR.FRAC_CANCEL_KR]: {} });

        const order = await newExchange().cancelFractionalOrder(fractionalRow, 'buy');

        expect(order.status).toBe('canceled');
        expect(calledTrs(mockFetch)).toEqual([KBSEC_TR.FRAC_CANCEL_KR.toLowerCase()]);
    });

    it('행의 전량매도설정여부가 비어 있고 side 가 buy 면 0(일부매도)으로 보낸다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.FRAC_CANCEL_KR]: {} });

        await newExchange().cancelFractionalOrder({ info: { ...fractionalRow.info, tv_s_est_f: '' } }, 'buy');

        expect(trBody(mockFetch, KBSEC_TR.FRAC_CANCEL_KR).dataBody).toMatchObject({ tv_s_est_f: '0', trd_dl_ccd: '02' });
    });

    it('행의 전량매도설정여부가 비어 있고 side 가 sell 이면 params.tv_s_est_f 로 줄 수 있고, 없으면 요청 없이 ArgumentsRequired 다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.FRAC_CANCEL_KR]: {} });
        const row = { info: { ...fractionalRow.info, tv_s_est_f: '' } };

        await expect(newExchange().cancelFractionalOrder(row, 'sell')).rejects.toThrow(ArgumentsRequired);
        expect(mockFetch).not.toHaveBeenCalled();

        await newExchange().cancelFractionalOrder(row, 'sell', { tv_s_est_f: '1' });
        expect(trBody(mockFetch, KBSEC_TR.FRAC_CANCEL_KR).dataBody).toMatchObject({ tv_s_est_f: '1', trd_dl_ccd: '01' });
    });

    it('행에 값이 있으면 params.tv_s_est_f 로 바꿀 수 없다(BadRequest)', async () => {
        await expect(newExchange().cancelFractionalOrder(fractionalRow, 'sell', { tv_s_est_f: '1' })).rejects.toThrow(BadRequest);
        expect(mockFetch).not.toHaveBeenCalled();
    });

    it('소수점주문기준구분코드는 기본이 빈 값이고, params.dcml_ordr_std_ccd 로 주면 본문에 실린다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.FRAC_CANCEL_KR]: {} });

        await newExchange().cancelFractionalOrder(fractionalRow, 'buy');
        expect(trBody(mockFetch, KBSEC_TR.FRAC_CANCEL_KR).dataBody.dcml_ordr_std_ccd).toBe('');

        await newExchange().cancelFractionalOrder(fractionalRow, 'buy', { dcml_ordr_std_ccd: '1' });
        expect(trBody(mockFetch, KBSEC_TR.FRAC_CANCEL_KR).dataBody.dcml_ordr_std_ccd).toBe('1');
    });

    it('시간 초과면 다시 보내지 않고 OrderOutcomeUnknown 이다. 요청은 한 번이다', async () => {
        timeoutFor(KBSEC_TR.FRAC_CANCEL_KR, emptyRoute);

        const error = await newExchange({ maxRetriesOnFailure: 3 }).cancelFractionalOrder(fractionalRow, 'buy').then(() => null, (e: unknown) => e) as OrderOutcomeUnknown;

        expect(error).toBeInstanceOf(OrderOutcomeUnknown);
        expect(error.retryable).toBe(false);
        expect(requestsTo(KBSEC_TR.FRAC_CANCEL_KR)).toBe(1);
    });

    it('통합 cancelOrder 는 이 TR 을 쓰지 않는다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.MARKET_STATUS]: CALENDAR, [KBSEC_TR.TRADES_KR]: { nxt_key: '', Record1: [] } });

        await newExchange().cancelOrder('1', '005930/KRW').catch(() => undefined);

        expect(calledTrs(mockFetch)).not.toContain(KBSEC_TR.FRAC_CANCEL_KR.toLowerCase());
    });
});

describe('cancelOverseasFractionalOrder (SKAM2202)', () => {
    beforeEach(() => {
        vi.setSystemTime(US_REGULAR);
    });

    it('미국(US)·취소(2)·자동취소 고정값(0)과 원주문번호를 보낸다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.FRAC_CANCEL_US]: { ordr_no: '0000000099' } });

        const order = await newExchange().cancelOverseasFractionalOrder('0000000055', 'AAPL/USD');

        expect(trBody(mockFetch, KBSEC_TR.FRAC_CANCEL_US).dataBody).toEqual({
            frgn_krx_ccd: 'US', crct_cncl_clsf: '2', orgn_ordr_no: '0000000055', spclz_ordr_ccd: '', at_cncl_clsf: '0',
        });
        expect(order).toMatchObject({ id: '0000000055', symbol: 'AAPL/USD', status: 'canceled' });
        expect(order.info).toEqual({ ordr_no: '0000000099' });
    });

    it('국내 종목은 요청 없이 NotSupported, 주문번호가 비면 ArgumentsRequired 다', async () => {
        await expect(newExchange().cancelOverseasFractionalOrder('0000000055', '005930/KRW')).rejects.toThrow(NotSupported);
        await expect(newExchange().cancelOverseasFractionalOrder('', 'AAPL/USD')).rejects.toThrow(ArgumentsRequired);
        await expect(newExchange().cancelOverseasFractionalOrder(undefined as never, 'AAPL/USD')).rejects.toThrow(ArgumentsRequired);
        expect(mockFetch).not.toHaveBeenCalled();
    });

    it('params 가 라이브러리가 채운 키를 다른 값으로 덮으려 하면 요청 없이 BadRequest 다', async () => {
        await expect(newExchange().cancelOverseasFractionalOrder('0000000055', 'AAPL/USD', { crct_cncl_clsf: '1' })).rejects.toThrow(BadRequest);
        expect(mockFetch).not.toHaveBeenCalled();
    });

    it('미국 장 시간 밖(22:00 ET)에도 취소 요청을 한 번 보낸다', async () => {
        vi.setSystemTime(new Date('2026-09-23T02:00:00Z')); // 22:00 ET
        routeTr(mockFetch, { [KBSEC_TR.FRAC_CANCEL_US]: { ordr_no: '0000000099' } });

        const order = await newExchange().cancelOverseasFractionalOrder('0000000055', 'AAPL/USD');

        expect(order.status).toBe('canceled');
        expect(calledTrs(mockFetch)).toEqual([KBSEC_TR.FRAC_CANCEL_US.toLowerCase()]);
    });

    it('시간 초과면 다시 보내지 않고 OrderOutcomeUnknown 이다. 요청은 한 번이다', async () => {
        timeoutFor(KBSEC_TR.FRAC_CANCEL_US, emptyRoute);

        const error = await newExchange({ maxRetriesOnFailure: 3 }).cancelOverseasFractionalOrder('0000000055', 'AAPL/USD').then(() => null, (e: unknown) => e) as OrderOutcomeUnknown;

        expect(error).toBeInstanceOf(OrderOutcomeUnknown);
        expect(error.retryable).toBe(false);
        expect(requestsTo(KBSEC_TR.FRAC_CANCEL_US)).toBe(1);
    });
});

describe('fetchCurrencyDeposits (SPQM2220)', () => {
    const body = {
        ordr_psbl_amt: '100', crncy_cd: 'USD', fcrncy_tfnd: '50.00', aplc_exch_r2_p4: '1400.0000', grid_cnt1: '2',
        Record1: [
            { crncy_cd: 'USD', fcrncy_tfnd: '50.00', fcrncy_ndy_tfnd_p2: '51.00', fcrncy_nxt_ndy_tfnd_p2: '52.00', fcrncy_nxt_nxt_ndy_tfnd_p2: '53.00', fcrncy_stmt_amt: '1.00' },
        ],
    };

    it('환율적용 코드를 보내고 통화별 행과 머리를 옮긴다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.DEPOSIT_CHANGES_US]: body });

        const result = await newExchange().fetchCurrencyDeposits({ exchangeRate: 'exchangeSell' });

        expect(trBody(mockFetch, KBSEC_TR.DEPOSIT_CHANGES_US).dataBody).toEqual({ exch_r_aplc_f: '1' });
        expect(result.rows).toMatchObject([{ currency: 'USD', deposit: 50, depositD1: 51, depositD2: 52, depositD3: 53, settlement: 1 }]);
        expect(result.summary).toMatchObject({ ordr_psbl_amt: '100', aplc_exch_r2_p4: '1400.0000' });
        expect(result.summary).not.toHaveProperty('Record1');
        await newExchange().fetchCurrencyDeposits({ exchangeRate: 'standard' });
        expect(trBody(mockFetch, KBSEC_TR.DEPOSIT_CHANGES_US).dataBody).toEqual({ exch_r_aplc_f: '2' });
    });

    it('환율적용이 없으면 요청 없이 ArgumentsRequired 다', async () => {
        await expect(newExchange().fetchCurrencyDeposits(undefined as never)).rejects.toThrow(ArgumentsRequired);
        await expect(newExchange().fetchCurrencyDeposits({} as never)).rejects.toThrow(ArgumentsRequired);
        expect(mockFetch).not.toHaveBeenCalled();
    });
});

describe('fetchOverseasBalanceValuation (SPQO2226)', () => {
    const body = {
        tl_asts_exch_val_amt: '1000', tl_tfnd_exch_val_amt: '100', tl_scrts_exch_val_amt: '900', krw_tfnd: '5', grid_cnt2: '1',
        Record1: [{ crncy_clsf_nm: 'USD', tfnd: '50.00', mgn_p2: '1.00', ordr_psbl_amt_p2: '49.00', o_amt_psbl_amt_p2: '48.00', tfnd_val_amt: '70000', std_exch_r: '1400.00' }],
    };

    it('기준통화와 환율적용 코드를 보내고 연속여부는 비운다', async () => {
        routeTr(mockFetch, { [KBSEC_TR.BALANCE_VALUATION_US]: body });

        const result = await newExchange().fetchOverseasBalanceValuation({ currencyBasis: 'krw', exchangeRate: 'standard' });

        expect(trBody(mockFetch, KBSEC_TR.BALANCE_VALUATION_US).dataBody).toEqual({
            std_crncy_f: '2', exch_r_aplc_f: '2', tl_asts_exch_val_amt: '', tl_tfnd_exch_val_amt: '', tl_scrts_exch_val_amt: '', tl_krw_val_amt: '',
            tl_krw_val_pl_amt: '', cn_f: '',
        });
        expect(result.currencyBasis).toBe('krw');
        expect(result.summary).toMatchObject({ tl_asts_exch_val_amt: '1000', krw_tfnd: '5' });
        expect(result.rows).toMatchObject([{
            currencyName: 'USD', deposit: 50, margin: 1, orderable: 49, withdrawable: 48, depositValuation: 70000, exchangeRate: 1400,
        }]);
        await newExchange().fetchOverseasBalanceValuation({ currencyBasis: 'foreign', exchangeRate: 'exchangeSell' });
        expect(trBody(mockFetch, KBSEC_TR.BALANCE_VALUATION_US).dataBody).toMatchObject({ std_crncy_f: '1', exch_r_aplc_f: '1' });
    });

    it('둘 중 하나라도 없으면 요청 없이 ArgumentsRequired 다', async () => {
        const exchange = newExchange();
        await expect(exchange.fetchOverseasBalanceValuation(undefined as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasBalanceValuation({ exchangeRate: 'standard' } as never)).rejects.toThrow(ArgumentsRequired);
        await expect(exchange.fetchOverseasBalanceValuation({ currencyBasis: 'krw' } as never)).rejects.toThrow(ArgumentsRequired);
        expect(mockFetch).not.toHaveBeenCalled();
    });

    it('fetchBalance 는 이 TR 을 부르지 않는다', async () => {
        routeTr(mockFetch, {});

        await newExchange().fetchBalance().catch(() => undefined);

        expect(calledTrs(mockFetch)).not.toContain(KBSEC_TR.BALANCE_VALUATION_US.toLowerCase());
    });
});

describe('영구 실패 래치 — 첫 I446 뒤에는 요청 없이 같은 오류를 다시 던진다', () => {
    const at = KR_REGULAR.getTime();
    const cases: [string, string, (exchange: kbsec) => Promise<unknown>][] = [
        ['fetchOverseasStockMaster', KBSEC_TR.MASTER_OVERSEAS, (e) => e.fetchOverseasStockMaster('AAPL/USD')],
        ['fetchTotalAssetValuation', KBSEC_TR.ASSET_VALUATION_TOTAL, (e) => e.fetchTotalAssetValuation({ inquiryBy: 'customer', basis: 'account', securities: 'stock' })],
        ['fetchHoldingQuantities', KBSEC_TR.HOLDINGS, (e) => e.fetchHoldingQuantities()],
        ['fetchOverseasPnlToday', KBSEC_TR.PNL_TODAY_US, (e) => e.fetchOverseasPnlToday(at, { marginType: 'krw', currencyBasis: 'foreign', exchangeRate: 'standard' })],
        ['fetchOverseasPnlPeriod', KBSEC_TR.PNL_PERIOD_US, (e) => e.fetchOverseasPnlPeriod(at, at, { marginType: 'krw', currencyBasis: 'foreign', exchangeRate: 'standard' })],
        ['fetchOrderExecutionStatus', KBSEC_TR.ORDERS_KR, (e) => e.fetchOrderExecutionStatus()],
        ['fetchRealtimeOrderExecutions', KBSEC_TR.REALTIME_EXECUTIONS_KR, (e) => e.fetchRealtimeOrderExecutions()],
        ['fetchCurrencyDeposits', KBSEC_TR.DEPOSIT_CHANGES_US, (e) => e.fetchCurrencyDeposits({ exchangeRate: 'standard' })],
        ['fetchOverseasBalanceValuation', KBSEC_TR.BALANCE_VALUATION_US, (e) => e.fetchOverseasBalanceValuation({ currencyBasis: 'foreign', exchangeRate: 'standard' })],
    ];

    it.each(cases)('%s — 두 번째 호출은 요청 없이 같은 오류다', async (_name, tr, call) => {
        mockFetch.mockImplementation(async (url: string) => String(url).includes('/oauth2/token') ? tokenOk() : bizError('API 사용 권한이 없습니다.', 'I446'));
        const exchange = newExchange();

        const first = await call(exchange).then(() => null, (e: unknown) => e) as PermissionDenied;
        const before = requestsTo(tr);
        const second = await call(exchange).then(() => null, (e: unknown) => e) as PermissionDenied;

        expect(first).toBeInstanceOf(PermissionDenied);
        expect(first.brokerCode).toBe('I446');
        expect(before).toBe(1);
        expect(second).toBe(first);
        expect(requestsTo(tr)).toBe(1);
    });

    it('래치는 인스턴스별이다 — 다른 인스턴스는 다시 묻는다', async () => {
        mockFetch.mockImplementation(async (url: string) => String(url).includes('/oauth2/token') ? tokenOk() : bizError('API 사용 권한이 없습니다.', 'I446'));

        await newExchange().fetchCurrencyDeposits({ exchangeRate: 'standard' }).catch(() => undefined);
        await newExchange().fetchCurrencyDeposits({ exchangeRate: 'standard' }).catch(() => undefined);

        expect(requestsTo(KBSEC_TR.DEPOSIT_CHANGES_US)).toBe(2);
    });

    it('H049(미신청 계좌)도 계정 상태라 걸린다', async () => {
        mockFetch.mockImplementation(async (url: string) => String(url).includes('/oauth2/token') ? tokenOk() : bizError('글로벌원마켓 미신청계좌입니다', 'H049'));
        const exchange = newExchange();

        await exchange.fetchCurrencyDeposits({ exchangeRate: 'standard' }).catch(() => undefined);
        await exchange.fetchCurrencyDeposits({ exchangeRate: 'standard' }).catch(() => undefined);

        expect(requestsTo(KBSEC_TR.DEPOSIT_CHANGES_US)).toBe(1);
    });

    it('영구 실패가 아닌 오류(코드 없는 업무 오류)는 걸지 않는다 — 다음 호출은 다시 묻는다', async () => {
        mockFetch.mockImplementation(async (url: string) => String(url).includes('/oauth2/token') ? tokenOk() : bizError('알 수 없는 오류', '9999'));
        const exchange = newExchange();

        await exchange.fetchCurrencyDeposits({ exchangeRate: 'standard' }).catch(() => undefined);
        await exchange.fetchCurrencyDeposits({ exchangeRate: 'standard' }).catch(() => undefined);

        expect(requestsTo(KBSEC_TR.DEPOSIT_CHANGES_US)).toBe(2);
    });

    it('한 TR 의 래치가 다른 TR 을 막지 않는다', async () => {
        mockFetch.mockImplementation(async (url: string) => {
            if (String(url).includes('/oauth2/token')) return tokenOk();
            return String(url).endsWith(`/api/v1/${KBSEC_TR.DEPOSIT_CHANGES_US.toLowerCase()}`)
                ? bizError('API 사용 권한이 없습니다.', 'I446')
                : envelope({ processFlag: 'A', processCode: '0011' }, { Record1: [] });
        });
        const exchange = newExchange();

        await exchange.fetchCurrencyDeposits({ exchangeRate: 'standard' }).catch(() => undefined);
        await expect(exchange.fetchOverseasBalanceValuation({ currencyBasis: 'foreign', exchangeRate: 'standard' })).resolves.toBeDefined();
    });

    it('기존 메서드에는 걸지 않는다 — fetchOneMarketMarginUsage 는 I446 뒤에도 다시 묻는다', async () => {
        mockFetch.mockImplementation(async (url: string) => String(url).includes('/oauth2/token') ? tokenOk() : bizError('API 사용 권한이 없습니다.', 'I446'));
        const exchange = newExchange();

        await exchange.fetchOneMarketMarginUsage().catch(() => undefined);
        await exchange.fetchOneMarketMarginUsage().catch(() => undefined);

        expect(requestsTo(KBSEC_TR.ONEMARKET_MARGIN_USAGE)).toBe(2);
    });
});
