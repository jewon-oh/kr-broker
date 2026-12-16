"""KB 응답 행의 한국 날짜와 시각을 엄격하게 읽는다. TypeScript 판 `ts/src/kbsec/kbsec-time.ts` 와 같다.

`kst_timestamp_of`(`kr_broker.base.exchange`)는 시각이 비었거나 읽히지 않으면 그날 0시를 돌려준다. 시각이 없는 행에서 자정을 만들면
거짓 시각이 되므로, 이 도우미는 날짜와 시각이 **둘 다 형식에 맞을 때만** 값을 돌려주고 아니면 `None` 이다.
"""

import re
from typing import Optional

from kr_broker.base.exchange import kst_timestamp_of

_YMD = re.compile(r'[0-9]{8}')
_HMS = re.compile(r'[0-9]{6}')


def kbsec_strict_kst_timestamp(ymd: Optional[str], hms: Optional[str]) -> Optional[int]:
    """한국 날짜(`YYYYMMDD`, 숫자 8자리)와 시각(`HHMMSS`, 숫자 6자리)을 UTC 밀리초로 바꾼다.

    - 날짜가 숫자 8자리가 아니거나 달력에 없는 날짜면 `None` 이다.
    - 시각이 숫자 6자리가 아니거나 범위(시 24 미만, 분과 초 60 미만)를 넘으면 `None` 이다.
      앞의 0 이 빠진 값(`93000`)을 채워 읽지 않는다. 자릿수가 다른 값(8자리 `HHMMSSss` 로 보이는 값 포함)을 해석할 근거가 명세에 없다.
    - 비었거나 값이 없으면 `None` 이다. 날짜만으로 자정을 만들지 않는다.
    """
    if ymd is None or hms is None:
        return None
    if _YMD.fullmatch(ymd) is None or _HMS.fullmatch(hms) is None:
        return None
    if int(hms[0:2]) >= 24 or int(hms[2:4]) >= 60 or int(hms[4:6]) >= 60:
        return None
    return kst_timestamp_of(ymd, hms)
