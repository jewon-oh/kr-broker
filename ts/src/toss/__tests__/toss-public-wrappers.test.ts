/**
 * @fileoverview 토큰 발급·환율 조회·계좌 목록의 공개 메서드(`signIn`·`fetchExchangeRate`·`fetchAccounts`).
 */

import { describe, expect, it } from 'vitest';

import { BadResponse } from '../../base';
import { errorReply, installFakeToss, jsonOk, makeToss, tokenOk, type FakeRequest } from './support/toss-fake';

describe('fetchAccounts', () => {
    const rows = [
        { accountNo: '000-00-0000', accountSeq: 9, accountType: 'BROKERAGE' },
        { accountNo: '111-11-1111', accountSeq: 12, accountType: 'PENSION' },
    ];

    it('GET /accounts 를 계좌 헤더 없이 부르고 ccxt Account 모양으로 돌려준다', async () => {
        const fake = installFakeToss({ 'GET /api/v1/accounts': jsonOk(rows) });
        const accounts = await makeToss({ uid: undefined }).fetchAccounts();
        expect(accounts).toEqual([
            { id: '9', type: 'BROKERAGE', code: undefined, info: rows[0] },
            { id: '12', type: 'PENSION', code: undefined, info: rows[1] },
        ]);
        const sent = fake.requestsTo('GET /api/v1/accounts');
        expect(sent).toHaveLength(1);
        expect(sent[0]!.headers['X-Tossinvest-Account']).toBeUndefined();
        expect(sent[0]!.headers.Authorization).toBe('Bearer access-token-1');
    });

    it('빈 목록은 빈 배열이다', async () => {
        installFakeToss({ 'GET /api/v1/accounts': jsonOk([]) });
        expect(await makeToss().fetchAccounts()).toEqual([]);
    });

    it('목록이 아닌 응답과 accountSeq 가 없는 행은 던진다', async () => {
        installFakeToss({ 'GET /api/v1/accounts': jsonOk({ items: [] }) });
        await expect(makeToss().fetchAccounts()).rejects.toBeInstanceOf(BadResponse);
        installFakeToss({ 'GET /api/v1/accounts': jsonOk([{ accountType: 'BROKERAGE' }]) });
        await expect(makeToss().fetchAccounts()).rejects.toBeInstanceOf(BadResponse);
    });

    it('요청이 실패하면 빈 목록이 아니라 던진다', async () => {
        installFakeToss({ 'GET /api/v1/accounts': errorReply(500, 'internal-error') });
        await expect(makeToss().fetchAccounts()).rejects.toThrow();
    });

    it('내부 loadAccountSeq 는 그대로 첫 계좌 순번을 uid 로 쓴다', async () => {
        installFakeToss({ 'GET /api/v1/accounts': jsonOk(rows), 'GET /api/v1/buying-power': jsonOk({ currency: 'KRW', cashBuyingPower: '1' }) });
        const toss = makeToss({ uid: undefined });
        await toss.fetchBalance({ currency: 'KRW' });
        expect(toss.uid).toBe('9');
    });
});

describe('fetchExchangeRate', () => {
    it('기본은 USD/KRW 쿼리로 부르고 숫자 환율과 원문 info 를 돌려준다', async () => {
        const fake = installFakeToss({ 'GET /api/v1/exchange-rate': jsonOk({ rate: '1385.5' }) });
        const result = await makeToss().fetchExchangeRate();
        expect(result).toEqual({ baseCurrency: 'USD', quoteCurrency: 'KRW', rate: 1385.5, info: { rate: '1385.5' } });
        const sent = fake.requestsTo('GET /api/v1/exchange-rate');
        expect(sent).toHaveLength(1);
        expect(sent[0]!.query.get('baseCurrency')).toBe('USD');
        expect(sent[0]!.query.get('quoteCurrency')).toBe('KRW');
    });

    it('params 로 통화를 바꾼다', async () => {
        const fake = installFakeToss({ 'GET /api/v1/exchange-rate': jsonOk({ rate: '9.1' }) });
        const result = await makeToss().fetchExchangeRate({ baseCurrency: 'JPY' });
        expect(fake.requestsTo('GET /api/v1/exchange-rate')[0]!.query.get('baseCurrency')).toBe('JPY');
        expect(result.baseCurrency).toBe('JPY');
        expect(result.rate).toBe(9.1);
    });

    it('rate 가 없거나 숫자가 아니면 던진다', async () => {
        installFakeToss({ 'GET /api/v1/exchange-rate': jsonOk({}) });
        await expect(makeToss().fetchExchangeRate()).rejects.toBeInstanceOf(BadResponse);
        installFakeToss({ 'GET /api/v1/exchange-rate': jsonOk({ rate: 'n/a' }) });
        await expect(makeToss().fetchExchangeRate()).rejects.toBeInstanceOf(BadResponse);
    });

    it('요청이 실패하면 옵션 폴백 없이 던진다', async () => {
        installFakeToss({ 'GET /api/v1/exchange-rate': errorReply(500, 'internal-error') });
        await expect(makeToss({ options: { usdKrwRate: async () => 1000 } }).fetchExchangeRate()).rejects.toThrow();
    });
});

describe('signIn', () => {
    it('POST /oauth2/token 을 폼 본문으로 보내고 토큰 값 없이 만료 정보를 돌려준다', async () => {
        const fake = installFakeToss({}, tokenOk('fake-token-a', 3600));
        const result = await makeToss().signIn();
        expect(result).toEqual({ tokenType: 'Bearer', expiresIn: 3600, info: {} });
        expect(JSON.stringify(result)).not.toContain('fake-token-a');
        const sent = fake.requestsTo('POST /oauth2/token');
        expect(sent).toHaveLength(1);
        expect(sent[0]!.headers['Content-Type']).toBe('application/x-www-form-urlencoded');
        const form = new URLSearchParams(sent[0]!.rawBody);
        expect(form.get('grant_type')).toBe('client_credentials');
        expect(form.get('client_id')).toBe('toss-client-id-123456');
    });

    it('이미 토큰이 있어도 다시 발급하고, 다음 요청은 새 토큰을 쓴다', async () => {
        let issued = 0;
        const fake = installFakeToss(
            { 'GET /api/v1/exchange-rate': jsonOk({ rate: '1400' }) },
            () => tokenOk(`fake-token-${++issued}`),
        );
        const toss = makeToss();
        await toss.fetchExchangeRate();
        expect(fake.requestsTo('GET /api/v1/exchange-rate')[0]!.headers.Authorization).toBe('Bearer fake-token-1');
        await toss.signIn();
        await toss.fetchExchangeRate();
        expect(fake.requestsTo('POST /oauth2/token')).toHaveLength(2);
        const auth = fake.requestsTo('GET /api/v1/exchange-rate').map((r: FakeRequest) => r.headers.Authorization);
        expect(auth).toEqual(['Bearer fake-token-1', 'Bearer fake-token-2']);
    });

    it('토큰 저장소의 토큰도 새 것으로 바꾼다', async () => {
        const data = new Map<string, string>();
        const store = {
            get: async (k: string) => data.get(k) ?? null,
            set: async (k: string, v: string) => { data.set(k, v); },
            delete: async (k: string) => { data.delete(k); },
            deleteIfAccessTokenEquals: async (k: string) => data.delete(k),
            tryLock: async () => true,
            unlock: async () => undefined,
        };
        let issued = 0;
        installFakeToss({}, () => tokenOk(`fake-token-${++issued}`));
        const toss = makeToss({ options: { tokenStore: store } });
        await toss.signIn();
        await toss.signIn();
        const stored = [...data.values()].map((v) => (JSON.parse(v) as { accessToken: string }).accessToken);
        expect(stored).toEqual(['fake-token-2']);
    });

    it('발급이 거절되면 던지고, 토큰이 없는 응답도 던진다', async () => {
        installFakeToss({}, errorReply(401, 'invalid-client'));
        await expect(makeToss().signIn()).rejects.toThrow();
        installFakeToss({}, { status: 200, body: { token_type: 'Bearer' } });
        await expect(makeToss().signIn()).rejects.toThrow();
    });
});
