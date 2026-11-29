"""R05(단일 고액 송금)와 L2(쪼개서 대량 송금)가 같은 금액 기준을 쓰는지, 기준 경계에서 맞게 판정하는지 확인한다.

- 목적: 게이트웨이(R05)와 Spark(L2)의 기준값이 어긋나 한쪽만 걸리는 빈틈이 없는지 오프라인으로 확인
- 입력: fds/common의 R05_LIMIT_USDT·WHALE_LIMIT_USDT, fds/spark/config.py의 L2_MIN_DAY_SUM (환경 변수 R05_LIMIT_USDT로 바꿔 볼 수 있다)
- 출력: 모두 맞으면 "PASS ..." 한 줄, 틀리면 AssertionError
- 처리/규칙:
  1) 세 기준값이 같은지 확인
  2) R05: 기준보다 0.000001 적으면 통과, 기준과 같거나 크면 보류
  3) L2: 하루 합계가 기준보다 0.000001 적으면 안 걸리고, 기준 이상이면 걸린다. 한 건이 기준 이상이면 L2가 아니다(R05 몫)
- 하지 않는 것: DB·Redis·API 연결 (보류·화이트리스트 함수는 가짜로 바꿔 끼운다)

실행: python -I scripts/verify_amount_limits.py  (레포 루트, 프로젝트 가상환경)
"""
import asyncio
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'fds'))
sys.path.insert(0, str(ROOT/'fds/spark'))
from common.keys import R05_LIMIT_USDT, WHALE_LIMIT_USDT
from app import holds
import config
import rules


async def verify_r05():
    calls = []
    async def whitelist(*args):
        return False
    async def hold(*args):
        calls.append(args)
        return True
    original = holds.is_whitelisted, holds.hold_sender
    holds.is_whitelisted, holds.hold_sender = whitelist, hold
    try:
        limit = Decimal(R05_LIMIT_USDT)
        req = SimpleNamespace(from_address='BOT-R05-BOUNDARY')
        assert await holds._check_r05(None, req, limit-Decimal('0.000001')) is None
        assert calls == []
        for amount in [limit, limit+Decimal('0.000001')]:
            decision = await holds._check_r05(None, req, amount)
            assert decision is not None
        assert len(calls) == 2
    finally:
        holds.is_whitelisted, holds.hold_sender = original


def verify_l2():
    now = datetime.now(timezone.utc)
    limit = Decimal(WHALE_LIMIT_USDT)
    row = {'_id':'BOT-L2-BOUNDARY', 'day_hashes':['boundary'], 'day_first':now,
           'day_last':now, 'day_count':3, 'day_max':limit*Decimal('0.4')}
    assert rules.l2(dict(row, day_sum=limit-Decimal('0.000001')), now) is None
    for total in [limit, limit*Decimal('1.1')]:
        alert = rules.l2(dict(row, day_sum=total), now)
        assert alert and alert['rule_id'] == 'L2'
        assert alert['criteria']['min_day_sum'] == R05_LIMIT_USDT
        assert alert['criteria']['each_below'] == R05_LIMIT_USDT
    assert rules.l2(dict(row, day_sum=limit*2, day_max=limit), now) is None


if __name__ == '__main__':
    assert R05_LIMIT_USDT == WHALE_LIMIT_USDT == config.L2_MIN_DAY_SUM
    assert holds.WHALE_LIMIT == Decimal(WHALE_LIMIT_USDT)
    asyncio.run(verify_r05())
    verify_l2()
    print(f'PASS R05·L2 공통 기준과 금액 경계 확인: {R05_LIMIT_USDT} USDT')
