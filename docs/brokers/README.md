<!-- 이 문서는 생성물입니다. 손으로 고치지 않습니다. `docs/coverage/`의 자료를 고친 뒤 `pnpm docs:gen`을 실행합니다. -->

# 증권사별 지원 현황

> 이 문서는 생성물입니다. 손으로 고치지 않습니다. `docs/coverage/`의 자료를 고친 뒤 `pnpm docs:gen`을 실행합니다.

세 증권사의 공식 API를 라이브러리가 얼마나 지원하는지 정리한 문서입니다.

증권사별 상세 표는 다음 문서에 있습니다.

- [한국투자증권(`kis`)](kis.md)
- [토스증권(`toss`)](toss.md)
- [KB증권(`kbsec`)](kbsec.md)

## 표기 규칙

### 기능 표의 값

| 값 | 뜻 |
|---|---|
| ✅ 지원 | 증권사가 지원하는 시장에서 모두 구현했습니다. |
| ⚠️ 부분 | 시장이나 조건에 제한이 있습니다. 제한 내용은 제약 열에 적었습니다. |
| 🔁 대체 | 증권사 API에 같은 조회가 없어서 다른 조회 결과로 만든 값입니다. ccxt의 `emulated`입니다. |
| ➖ 증권사 없음 | 증권사의 공식 API 목록에 같은 기능이 없습니다. |
| ❌ 미구현 | 증권사에는 API가 있지만 라이브러리가 아직 구현하지 않았습니다. |
| ❓ 미검증 | 구현했지만 실호출로 확인하지 못한 시장이나 조건이 있습니다. |

`부분`과 `미검증` 조건이 함께 있으면 `부분`으로 적습니다. 제약 열은 증권사별로 나누어 적습니다.

### 공식 API 항목의 상태

| 값 | 뜻 |
|---|---|
| 통합(`integrated`) | ccxt 통합 메서드가 응답의 주된 출처입니다. |
| 확장(`extended`) | 전용 공개 메서드가 응답을 반환합니다. |
| 암묵(`implicit`) | `api` 트리에만 있고 `privateGet...` 같은 암묵 메서드로 직접 호출합니다. 공개 메서드는 없습니다. |
| 내부(`internal`) | 다른 메서드가 내부에서만 호출합니다. |
| 미구현(`missing`) | 연결하지 않았습니다. |

### 검증 수준

| 값 | 뜻 |
|---|---|
| `real` | 실계좌 응답으로 확인했습니다. |
| `sandbox` | 모의투자 서버 응답으로 확인했습니다. |
| `spec-only` | 공식 명세나 예제만 보고 구현했고 호출 기록을 확인하지 못했습니다. 미구현 API에도 `spec-only`를 적습니다. |
| `unverified` | 구현했지만 명세나 예제와 어긋나 동작을 의심합니다. |

### 그 밖의 표기

- 시장은 국내(KR)와 미국(US)으로 적습니다.
- 메서드 이름은 ccxt 표준 camelCase 이름을 정본으로 씁니다.
- 제안 유형 `통합`은 ccxt 통합 메서드에 넣을 수 있다는 뜻입니다.
- 제안 유형 `확장`은 전용 메서드가 필요하다는 뜻입니다.
- 제안 유형 `params 확대`는 기존 메서드의 `params`를 늘린다는 뜻입니다.
- 제안 유형 `watch*`는 ccxt Pro 방식의 구독 메서드를 뜻합니다.
- 실계좌 검증은 만든 사람이 가진 계좌로 확인한 범위까지만 했습니다.

## 기능별 지원

같은 기능을 세 증권사가 어떻게 지원하는지 비교한 표입니다. 각 값의 뜻은 [표기 규칙](#표기-규칙)에 있습니다.

### 시세

| 기능 | `kis` | `toss` | `kbsec` | 제약 |
|---|---|---|---|---|
| 현재가 `fetchTicker` | ✅ | ✅ | ✅ | `kis` 미국은 `masterData`가 필요합니다.<br>`toss` `last`와 `close`만 채웁니다. |
| 여러 종목 현재가 `fetchTickers` | ✅ | ✅ | ➖ | `kis` 한 번에 최대 30종목입니다. 국내만 지원하고 NXT 확장세션 시세는 섞지 않습니다.<br>`toss` 종목 지정이 필요합니다. 200건씩 나누어 호출합니다.<br>`kbsec` 여러 종목을 한 번에 조회하는 API가 없습니다. |
| 호가 `fetchOrderBook` | ⚠️ | ✅ | ✅ | `kis` 국내만 지원합니다. 미국 호가 API는 미구현입니다.<br>`toss` 무효 호가를 거르고 `limit`은 클라이언트에서 자릅니다. |
| 최근 체결 `fetchTrades` | ⚠️ | ✅ | ✅ | `kis` 국내만 지원합니다. 체결에 날짜가 없어 호출마다 일봉을 한 번 더 조회하고, 거래량이 있는 가장 최근 거래일을 날짜로 붙입니다. 날짜가 바뀌는 행부터는 시각을 비웁니다. 방향과 체결 id가 없습니다.<br>`toss` 당일 최근 체결을 최대 50건 받습니다. 방향과 체결 id가 없습니다.<br>`kbsec` 국내는 체결에 날짜가 없어 호출마다 일봉을 한 번 더 조회하고, 거래량이 있는 가장 최근 거래일을 날짜로 붙입니다. 코스닥 종목은 `options.masterData`로 시장을 알아야 일봉을 코스닥으로 조회합니다. 날짜가 바뀌는 행부터는 시각을 비웁니다. 방향은 채우지 않습니다. 해외는 체결구분으로 방향을 채웁니다. |
| 캔들 `fetchOHLCV` | ✅ | ⚠️ | ⚠️ | `kis` 야후 파이낸스에서 받습니다. 미국 일봉이 비면 한국투자증권 API로 받습니다.<br>`toss` 1분봉과 일봉만 받습니다. 미국은 확인하지 못했습니다.<br>`kbsec` 국내만 지원합니다. 코스닥 종목은 `options.masterData`로 시장을 알면 코스닥으로 조회하고, 모르면 `params.mkt_clsf`에 `'1'`을 줍니다. 해외 차트는 실계좌에서 15분 지연 시세라 `fetchOverseasCandles`로 따로 줍니다. |
| 종목 목록 `fetchMarkets` | ✅ | ✅ | ❌ | `kis` `masterData`가 필요합니다.<br>`toss` `taker`와 `maker`는 시장별 기본 위탁수수료율입니다.<br>`kbsec` 해외 종목은 `fetchOverseasStockMaster`(`SIAM4983`)로 종목 단위로만 조회하고 종목 목록은 없습니다. 국내 종목 목록 API는 확인 불가입니다. |
| 통화 목록 `fetchCurrencies` | 🔁 | 🔁 | 🔁 | `kis` 통화 목록 API가 없어 종목에서 만든 목록(`currencies`)을 돌려줍니다.<br>`toss` 통화 목록 API가 없어 종목에서 만든 목록(`currencies`)을 돌려줍니다.<br>`kbsec` 통화 목록 API가 없어 종목에서 만든 목록(`currencies`)을 돌려줍니다. |
| 실시간 시세 `createPriceStream` | ⚠️ | ⚠️ | ➖ | `kis` 미국은 지연 체결만 받습니다.<br>`toss` 체결·호가·본인 주문·본인 조건주문 이벤트를 모두 지원합니다(`createPriceStream`). 호가 구독 초기 스냅샷은 없어 REST로 먼저 조회해야 합니다.<br>`kbsec` 웹소켓 API가 없습니다. |
| 실시간(ccxt Pro) | ⚠️ | ⚠️ | ➖ | `kis` 미국은 지연 체결과 10단계 호가를 받습니다. `watchOrders`는 `options.htsId`가 필요합니다. 같은 앱키와 접속키로 다른 연결이 있으면 새 연결이 끊깁니다.<br>`toss` `watchTicker`는 체결 가격만 채웁니다.<br>`kbsec` 웹소켓 API가 없습니다. |

### 계좌

| 기능 | `kis` | `toss` | `kbsec` | 제약 |
|---|---|---|---|---|
| 잔고 `fetchBalance` | ✅ | ✅ | ✅ |  |
| 수수료율 `fetchTradingFee` | ✅ | ✅ | 🔁 | `kis` 고정 요율표를 사용합니다.<br>`toss` 조회한 뒤 24시간 캐시합니다.<br>`kbsec` 공시 요율로 추정합니다. |
| 매수 가능 금액 | ⚠️ | ✅ | ✅ | `kis` 국내 주문 가능 현금만 `fetchBalance`에 담습니다.<br>`toss` `fetchBalance`에 담습니다.<br>`kbsec` `fetchBuyableAmount`와 `fetchOverseasBuyableAmount`로 조회합니다. |
| 청구된 수수료와 거래세 | ⚠️ | ➖ | ✅ | `kis` 국내만 지원합니다(`fetchDomesticSettlements`). 해외 기간손익 API는 아직 구현하지 않았습니다.<br>`toss` 정산 조회 API가 없습니다. 주문 상세에 수수료와 세금이 있습니다.<br>`kbsec` `fetchDomesticSettlements`와 `fetchOverseasSettlements`로 조회합니다. |
| 계좌 목록 `fetchAccounts` | ➖ | ✅ | ➖ | `kis` 공식 API 목록에 계좌 목록 조회가 없습니다. 계좌번호는 `uid`로 직접 줍니다.<br>`toss` ccxt `Account` 모양으로 돌려주고 계좌 통화(`code`)는 비어 있습니다.<br>`kbsec` 공식 API 목록에 계좌 목록 조회가 없습니다. TR이 계좌번호를 받지 않습니다. |
| 토큰 발급 | ❌ | ✅ | ❌ | `kis` 토큰 발급 API(`POST /oauth2/tokenP`)는 요청 앞에서 자동으로 부르고 `signIn` 공개 메서드는 없습니다.<br>`toss` 토큰을 강제로 새로 발급합니다. 이전 토큰이 무효가 되고 같은 앱키를 쓰는 다른 프로세스에도 영향을 줍니다.<br>`kbsec` 토큰은 요청 앞에서 자동으로 준비하고 `signIn` 공개 메서드는 없습니다. |

### 주문

| 기능 | `kis` | `toss` | `kbsec` | 제약 |
|---|---|---|---|---|
| 지정가와 시장가 `createOrder` | ⚠️ | ✅ | ✅ | `kis` 미국은 지정가만 받습니다. 실전 시장가는 장마감지정가로 나갑니다. |
| 소수점 주문 | ➖ | ⚠️ | ⚠️ | `kis` 공식 API 목록에 소수점 주문이 없습니다.<br>`toss` 미국만 지원합니다. 매도는 수량 기준(`createOrder`), 매수는 금액 기준(`createMarketBuyOrderWithCost`)만 됩니다.<br>`kbsec` 국내는 매수는 금액 기준(`params.cost` 원화 필수), 매도는 수량 기준으로 냅니다. 해외(미국)는 금액 기준 시장가 매수(`createMarketBuyOrderWithCost`)와 수량 기준 시장가 매도(`createOrder`의 `params.fractional`)만 됩니다. 취소는 통합 `cancelOrder`가 아니라 `cancelFractionalOrder`와 `cancelOverseasFractionalOrder`로 하고, 주문 내역은 `fetchFractionalOrders`로 읽습니다. |
| 금액 기준 매수 `createMarketBuyOrderWithCost` | ➖ | ⚠️ | ⚠️ | `kis` 공식 API 목록에 금액 주문이 없습니다.<br>`toss` 미국 시장가 매수만 지원합니다.<br>`kbsec` 미국 시장가 매수만 지원합니다. |
| 조건과 트리거 주문 `createTriggerOrder` | ⚠️ | ❓ | ⚠️ | `kis` 국내만 지원합니다. 스탑지정가로 냅니다(지정가만, `order-cash`에 조건가격 `CNDT_PRIC`을 실어 보냅니다). 해외는 대응하는 API를 찾지 못해 `NotSupported`를 던집니다.<br>`toss` `createTriggerOrder`나 `createOrder`의 `triggerPrice`로 냅니다. 국내 종목은 테스트로 확인했고 미국은 확인하지 못했습니다.<br>`kbsec` 국내·해외 모두 스탑지정가로 냅니다(지정가만, `price`·`triggerPrice` 둘 다 필수입니다). 해외 명세엔 스톱시장가(`B`)도 있으나 아직 안 씁니다. |
| 정정 `editOrder` | ✅ | ✅ | ⚠️ | `kis` 정정 구분(RVSE_CNCL_DVSN_CD=01)으로 취소와 같은 엔드포인트를 씁니다. `amount`는 정정 뒤 총수량이고, 미체결 조회로 대조한 뒤 잔량 전부를 정정합니다. 국내 일부정정은 `params.partial: true`로 냅니다.<br>`toss` 잔량 전부를 새 가격으로 정정합니다. 국내는 주문 상세로 읽은 잔량을 수량으로 싣고, 일부 체결된 주문은 `NotSupported`입니다. 미국은 가격만 정정합니다. `amount`는 정정 뒤 총수량입니다. 조건주문 정정(`params.trigger: true`)은 조건 전체를 다시 보내는 재설정이라 새 conditionalOrderId가 발급됩니다.<br>`kbsec` 국내는 `amount`(정정 뒤 총수량)를 미체결 목록과 대조한 뒤 전부정정하고, 일부정정은 `params.partial: true`로 냅니다. 미국은 잔량 전부의 가격만 정정하고 `amount`를 주면 `NotSupported`입니다. `price`가 없으면 요청 전에 `ArgumentsRequired`를 던집니다. |
| 취소 `cancelOrder` | ✅ | ✅ | ✅ | `toss` 조건 주문은 `params.trigger`로 취소합니다.<br>`kbsec` 전량 취소만 씁니다. |
| 전체 취소 `cancelAllOrders` | 🔁 | 🔁 | 🔁 | `kis` 미국은 실전만 지원합니다.<br>`kbsec` 국내와 미국 미체결을 모두 취소합니다. 미국 소수점 주문은 소수점 취소 TR로 보내고 국내 소수점 주문은 취소하지 않습니다. `params.market`으로 한쪽만 고릅니다. |
| 정규장 밖 주문 | ⚠️ | ✅ | ❌ | `kis` 국내만 지원합니다. `options.nxtRouting`이 필요합니다.<br>`toss` 국내는 `options.nxtRouting`이 필요하고 시장가는 현재가 지정가로 바꿉니다. 미국은 정수 수량의 지정가만 받고, `options.usExtendedLimit`을 켜면 시장가를 지정가로 바꿉니다.<br>`kbsec` 주문 TR이 시간외 시장을 받지만 세션 검사가 정규장 밖 주문을 막습니다. |

### 주문 조회

| 기능 | `kis` | `toss` | `kbsec` | 제약 |
|---|---|---|---|---|
| 주문 조회 `fetchOrder` | ✅ | ✅ | ⚠️ | `kbsec` 미국은 최근 사흘의 주문만 찾습니다. |
| 주문 목록 `fetchOrders` | ✅ | ➖ | ⚠️ | `toss` 주문 목록 API는 상태(OPEN, CLOSED)를 지정해야 합니다.<br>`kbsec` 국내만 지원합니다. `since`는 적용하지 않습니다. 주문의 `timestamp`는 주문일자와 주문시간이 형식에 맞을 때만 채웁니다. |
| 미체결 `fetchOpenOrders` | ⚠️ | ✅ | ⚠️ | `kis` 미국은 실전만 지원합니다.<br>`toss` 미체결 조건 주문은 100건씩 최대 10쪽(1,000건)까지 받습니다.<br>`kbsec` 심볼 없이 부르면 국내와 미국을 합쳐 돌려주고 국내만은 `params.market`을 `'KR'`로 줍니다. 미국은 최근 사흘이고 요청이 두 번(일반, 소수점) 나갑니다. 해외 권한이 없는 계좌는 국내 결과만 돌려줍니다. `since`는 적용하지 않습니다. |
| 종료 주문 `fetchClosedOrders` | 🔁 | ✅ | ⚠️ | `kis` `fetchOrders` 결과에서 체결 완료만 고릅니다.<br>`toss` 전량 체결만 돌려줍니다. 100건씩 최대 10쪽을 받습니다.<br>`kbsec` 국내만 지원합니다. `since`는 적용하지 않습니다. 주문의 `timestamp`는 주문일자와 주문시간이 형식에 맞을 때만 채웁니다. 체결 내역 상세는 `fetchMyTrades`로 봅니다. |
| 취소 주문 `fetchCanceledOrders` | 🔁 | ✅ | ⚠️ | `kis` `fetchOrders` 결과에서 취소 주문만 고릅니다. 미국 주문은 취소 표시가 없어 나오지 않습니다.<br>`toss` `fetchClosedOrders`와 같은 조회에서 취소 주문과 정정으로 대체된 주문을 고릅니다.<br>`kbsec` 국내만 지원합니다. `fetchOrders` 결과에서 취소 주문만 고릅니다. `since`는 적용하지 않습니다. 주문의 `timestamp`는 주문일자와 주문시간이 형식에 맞을 때만 채웁니다. |
| 체결 내역 `fetchMyTrades` | ✅ | 🔁 | ✅ | `kis` `fee`가 비어 있습니다.<br>`toss` 주문 목록 API로 만듭니다. 주문 하나가 거래 하나이고 수량은 누적 체결 수량이라, 같은 id 는 덮어써야 합니다.<br>`kbsec` 국내 체결의 `timestamp`는 체결통지시간이 6자리 숫자일 때만 채우고 해외 체결은 채우지 않습니다. `since`는 날짜 단위로만 적용합니다. |
| 입출금·거래 원장 `fetchLedger` | ❌ | ❓ | ❌ | `kis` 입출금과 거래를 한데 돌려주는 원장 API를 찾지 못했습니다.<br>`toss` 매매, 입출금, 환전, 배당, 이자, 이체를 거래 내역 API로 받습니다. 100건씩 최대 10쪽까지 받고, 거래마다 고유 id가 없어 `id`는 비어 있습니다.<br>`kbsec` 입출금과 거래를 한데 돌려주는 원장 API를 찾지 못했습니다. |

### 시장 정보

| 기능 | `kis` | `toss` | `kbsec` | 제약 |
|---|---|---|---|---|
| 휴장일 `fetchMarketCalendar` | ⚠️ | ✅ | ⚠️ | `kis` 국내만, 실전만 지원합니다. `params.market`이 `US`면 `NotSupported`입니다.<br>`toss` 세션 시각 원본은 `fetchMarketSessions`로 받습니다.<br>`kbsec` 국내만 지원합니다. `params.market`이 `US`면 `NotSupported`입니다. |
| 종목 정보 `fetchStocks` | ✅ | ✅ | ✅ | `kis` 해외 종목은 지원하지 않습니다. `BadSymbol`을 던집니다.<br>`toss` 200종목을 초과해도 나누어 호출하지 않습니다.<br>`kbsec` 국내만 지원합니다. 해외 종목코드로도 조회되는지는 명세에 없어 확인 불가입니다. |
| 거래정지와 경고 `fetchStockWarnings` | ➖ | ✅ | ➖ | `kis` 토스증권과 같은 유의사항 목록이 없습니다. VI 발동 기록은 `fetchVolatilityInterruptions`로, 정리매매와 단기과열 여부, 시장경고 구분은 `fetchStockStatus`로 받습니다.<br>`kbsec` 토스증권과 같은 유의사항 목록이 없습니다. 종목 하나의 매매제한과 위험등급은 `fetchTradingRestriction`으로 받습니다. |
| 투자자별 매매동향 `fetchInvestorTrading` | ⚠️ | ➖ | ⚠️ | `kis` 국내만 지원합니다. 개인, 외국인, 기관계의 순매수 대금을 싣고 매수·매도 값은 `info`에 있습니다.<br>`toss` 종목 단위 API가 거래대금 없이 주식 수만 줘서 공통 모양(순매수 대금)으로 옮기지 않습니다. 순매수 수량은 `fetchStockInvestorTrading` 원문에 있고, 시장 단위 대금은 `fetchMarketInvestorTrading`으로 받습니다.<br>`kbsec` 국내만 지원합니다. 13개 투자자 유형 가운데 개인, 외국인, 기관을 싣고 나머지는 `info`에 있습니다. |
| 종목 랭킹 `fetchRankings` | ⚠️ | ✅ | ⚠️ | `kis` 국내와 해외, ELW 순위 46종을 받습니다. 종류마다 공식 엔드포인트가 따로 있습니다.<br>`kbsec` 국내 순위 7종(등락률, 거래량, 프로그램매매, 거래대금, 시가대비 등락률, 시간외 등락률, 급등락)을 받습니다. |

### 판단 근거

값을 정하는 데 판단이 들어간 셀입니다.

| 기능 | 증권사 | 값 | 판단 근거 |
|---|---|---|---|
| 최근 체결 | `kis` | 부분 | 미국은 해외주식 체결추이 API가 한국 시각(HHMMSS)만 주고 미국 장이 한국 자정을 넘어서 날짜를 정할 수 없어, 요청 없이 `NotSupported`를 던집니다. 이 API는 확장 메서드 `fetchOverseasTradeTicks`로 씁니다. 국내 체결 행이 새 것부터 온다는 순서는 예제와 명세에 적혀 있지 않지만, 실계좌(2026-09-28)에서 확인했습니다. |
| 종목 목록 | `kbsec` | 미구현 | `loadMarkets()`가 요청 없이 끝나고 심볼 형식으로 종목을 판별합니다. 해외 종목 마스터 `SIAM4983`은 확장 메서드 `fetchOverseasStockMaster`가 티커 하나씩 조회합니다. 실계좌에서 입력 없이 부르면 빈 행만 와서 전 종목 목록으로 쓸 수 없고, 이 결과로 `fetchMarkets`를 채우지 않아 미구현으로 적었습니다. |
| 지정가와 시장가 | `kis` | 부분 | 알려진 한계에 미국 시장가 주문이 장마감지정가(LOC) 주문으로 나간다고 적혀 있어 지원이 아니라 부분으로 적었습니다. |
| 소수점 주문 | `kis` | 증권사 없음 | 공식 예제 저장소의 examples_llm 334개에서 소수점 주문을 찾지 못했습니다. 포털 원문은 로그인 없이 읽지 못해 확인 불가입니다. |
| 금액 기준 매수 | `kis` | 증권사 없음 | 공식 예제 저장소의 examples_llm 334개에서 금액으로 주문하는 API를 찾지 못했습니다. 포털 원문은 로그인 없이 읽지 못해 확인 불가입니다. |
| 금액 기준 매수 | `kbsec` | 부분 | 소수점매도/매수주문(SKAM2201)을 금액 기준(amt_q_clsf='0')으로 부릅니다. 이 TR의 주문유형코드는 SKAM2101과 다른 코드표를 써서 유사시장가(E)만 씁니다. 수량 기준 매도는 `createOrder`의 `params.fractional`로 냅니다. |
| 주문 목록 | `toss` | 증권사 없음 | 주문 목록 API `GET /orders`는 `status`가 필수입니다. 상태를 나누지 않는 전체 목록 API가 없다고 판단해 증권사 없음으로 적었습니다. 라이브러리는 `fetchOpenOrders`와 `fetchClosedOrders`로 나눠 제공합니다. |
| 취소 주문 | `kis` | 대체 | 국내는 취소 여부(`cncl_yn`)가 `Y`인 주문만 취소로 봅니다. 일부 체결 뒤 취소한 주문도 여기에 듭니다. 미국 주문체결내역에는 취소 표시가 없어 상태가 비어 있습니다. 그래서 빈 결과가 미국 주문에 취소가 없다는 뜻은 아닙니다. |
| 취소 주문 | `kbsec` | 부분 | 남은 수량 없이 덜 체결된 주문을 취소로 봅니다. 일부 체결 뒤 취소한 주문도 여기에 듭니다. |

## 공식 API 커버리지

공식 API 대비 지원 비율은 `kis` 100.0%(334/334), `toss` 100.0%(47/47), `kbsec` 100.0%(98/98)입니다. 통합 메서드나 확장 메서드로 호출하는 API만 집계했습니다.

| 구분 | 공식 API 수 | 통합 | 확장 | 암묵과 내부 | 미구현 | 통합과 확장 기준 | 암묵과 내부 포함 기준 |
|---|---:|---:|---:|---:|---:|---:|---:|
| [`kis`](kis.md) | 334 | 19 | 315 | 0 | 0 | 100.0% (334/334) | 100.0% (334/334) |
| [`toss`](toss.md) | 47 | 21 | 26 | 0 | 0 | 100.0% (47/47) | 100.0% (47/47) |
| [`kbsec`](kbsec.md) | 98 | 21 | 77 | 0 | 0 | 100.0% (98/98) | 100.0% (98/98) |

웹소켓 채널도 API 1개로 집계합니다. 카테고리별 수치는 증권사별 문서에 있습니다.
