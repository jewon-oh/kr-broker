/**
 * @fileoverview KB 응답 행의 한국 날짜와 시각을 엄격하게 읽는다.
 *
 * `kstTimestampOf`(`base/Exchange.ts`)는 시각이 비었거나 읽히지 않으면 그날 0시를 돌려준다. 시각이 없는 행에서 자정을 만들면
 * 거짓 시각이 되므로, 이 도우미는 날짜와 시각이 **둘 다 형식에 맞을 때만** 값을 돌려주고 아니면 `undefined` 다.
 */

import { kstTimestampOf } from '../base/Exchange';

/**
 * 한국 날짜(`YYYYMMDD`, 숫자 8자리)와 시각(`HHMMSS`, 숫자 6자리)을 UTC 밀리초로 바꾼다.
 *
 * - 날짜가 숫자 8자리가 아니거나 달력에 없는 날짜면 `undefined` 다.
 * - 시각이 숫자 6자리가 아니거나 범위(시 24 미만, 분과 초 60 미만)를 넘으면 `undefined` 다.
 *   앞의 0 이 빠진 값(`93000`)을 채워 읽지 않는다. 자릿수가 다른 값(8자리 `HHMMSSss` 로 보이는 값 포함)을 해석할 근거가 명세에 없다.
 * - 비었거나 값이 없으면 `undefined` 다. 날짜만으로 자정을 만들지 않는다.
 */
export function kbsecStrictKstTimestamp(ymd: string | undefined, hms: string | undefined): number | undefined {
    if (ymd === undefined || hms === undefined) return undefined;
    if (!/^\d{8}$/.test(ymd) || !/^\d{6}$/.test(hms)) return undefined;
    if (Number(hms.slice(0, 2)) >= 24 || Number(hms.slice(2, 4)) >= 60 || Number(hms.slice(4, 6)) >= 60) return undefined;
    return kstTimestampOf(ymd, hms);
}
