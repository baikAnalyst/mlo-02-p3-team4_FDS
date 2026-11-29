"""봇 거래를 실데이터와 1:1 비율로 섞는 속도 조절기가 정해진 대로 동작하는지 확인한다.

- 목적: 실데이터가 들어온 만큼만 봇 거래를 보내고, 실데이터가 끊기면 봇도 멈추는지 오프라인으로 확인
- 입력: bots/rate_control.py(RealRateGate, record_real_ingress), bots/run_bots.py (임시 폴더의 상태 파일 사용)
- 출력: 모두 맞으면 "PASS ..." 한 줄, 틀리면 AssertionError
- 처리/규칙:
  1) 실데이터 1건당 봇 1건 허용, 몰려 들어와도 간격을 두고 내보낸다
  2) 실데이터가 2초 넘게 안 들어오면 봇 전부 중지
  3) 끊긴 동안 쌓인 몫을 재개 때 한꺼번에 내보내지 않는다
  4) 실데이터 수는 게이트웨이가 판정한 응답(200·201·403·429)만 센다
  5) 비율은 0 초과 1 이하만 허용
  6) L2 시나리오는 송금마다 허가를 받은 뒤 보낸다
- 하지 않는 것: 실제 게이트웨이 호출, 실제 대기(sleep)

실행: python -I scripts/verify_mix_rate.py  (레포 루트, 프로젝트 가상환경)
"""
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bots.rate_control import RealRateGate, record_real_ingress


def main():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)/'state.json'
        now = [100.0]
        def write(count):
            path.write_text(json.dumps({'real_count':count,'updated_at':now[0]}), encoding='utf-8')
        gate = RealRateGate(path, clock=lambda:now[0])
        assert not gate.try_acquire()
        # 실데이터 1건당 봇 1건 허용 (실데이터 100건 → 봇 100건)
        for count in range(1, 101):
            now[0] += .1
            write(count)
            assert gate.try_acquire()
            assert not gate.try_acquire()
        assert gate.sent == 100

        # 실데이터 10건이 한꺼번에 들어와도 봇 10건은 간격을 두고 나간다
        now[0] += .1
        write(110)  # 10 * 1.0 = 10 permits
        for _ in range(10):
            assert gate.try_acquire()
            assert not gate.try_acquire()  # min_interval 경과 전 즉시 재호출 시 False (페이싱)
            now[0] += 0.05
        assert not gate.try_acquire()  # 허가 10건을 다 썼다
        assert gate.sent == 110

        # 3. 실데이터 중단/지연 검사 (2초 초과 stale feed 시 봇 전면 중지)
        now[0] += 3
        assert not gate.try_acquire()

        # 4. 장애 복구 후 재개 시 백로그 폭발(catch-up burst) 방지
        write(1000)
        assert not gate.try_acquire()  # 단절 중 쌓인 과거 백로그는 버스트로 방출하지 않음

        # 새 실데이터가 들어오면 1:1 비율로 다시 시작
        now[0] += .1
        write(1001)
        assert gate.try_acquire()
        now[0] += .1
        write(1002)
        assert gate.try_acquire()
        assert gate.sent == 112
        with patch.dict(os.environ, {'MIX_RATE_STATE':str(path)}):
            for status in (0, 401, 422, 500):
                record_real_ingress(status)
            assert json.loads(path.read_text())['real_count'] == 1002
            for status in (200,201,403,429):
                record_real_ingress(status)
            assert json.loads(path.read_text())['real_count'] == 1006
        for ratio in (0, -1, 1.1):
            try:
                RealRateGate(path, ratio=ratio)
            except ValueError:
                pass
            else:
                raise AssertionError('invalid ratio accepted')
        # 속도 조절 시나리오는 거래 시각을 만들기 전에 허가부터 받는다
        spec = importlib.util.spec_from_file_location('mix_bots', ROOT/'bots/run_bots.py')
        bots = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bots)
        class Gate:
            count = 0
            def wait(self):
                self.count += 1
        fake = Gate()
        cfg = {'pacer':fake}
        with patch.object(bots, 'post', return_value=(200,'')), patch.object(bots, 'OUT_DIR',Path(directory)), \
             patch.object(bots, 'CSV_PATH',Path(directory)/'bots.csv'), patch.object(bots.time,'sleep') as sleep:
            bots.run_one(cfg, 'L2', 2, False, paced=True)
            assert fake.count == 3
            sleep.assert_not_called()
    print('PASS 1:1 속도 조절, 실데이터 끊김 시 중지, 밀린 몫 몰아 보내기 없음, 응답 코드 필터, L2 속도 조절')


if __name__ == '__main__':
    main()
