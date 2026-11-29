"""AWS 녹화 파일 형식의 입력을 실제 리플레이 코드로 다시 흘려, 걸러내기와 변환이 맞는지 확인한다.

- 목적: bots/replay_golden.py가 AWS에서 받은 녹화 파일을 그대로 입력으로 쓸 수 있는지 확인
- 입력: 임시로 만든 녹화 4행 (금액 0, removed 표시, 정상 2건)
- 출력: 모두 맞으면 "PASS ..." 한 줄, 틀리면 AssertionError
- 처리/규칙:
  1) --inspect-only는 HTTP를 한 번도 보내지 않는다
  2) 금액 0과 removed 행은 빼고 2건만 보낸다
  3) tx_hash는 회차 접두어를 섞은 해시로 바꿔 같은 녹화를 다시 돌려도 중복 거래가 되지 않게 한다
  4) 금액은 그대로, 거래 시각은 지금 시각으로 보낸다
- 하지 않는 것: 실제 게이트웨이 호출 (HTTP는 가짜로 바꿔 끼운다)

실행: python -I scripts/verify_replay_input.py  (레포 루트, 프로젝트 가상환경)
"""
import hashlib
import importlib.util
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('replay', ROOT/'bots/replay_golden.py')
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)

with tempfile.TemporaryDirectory() as directory:
    fixture = Path(directory)/'aws-recording.jsonl'
    rows = [dict(tx_hash='original', log_index=i, **{'from':'0xREAL','to':'0xDEST'},
        amount=amount, block=123, collected_at='2026-11-24T08:18:26Z', removed=removed)
        for i, amount, removed in [(0,0,False),(1,200,True),(2,40000,False),(3,60000,False)]]
    fixture.write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf-8')
    argv = ['replay_golden.py','--input',str(fixture),'--round-prefix','BACKUP_VERIFY']
    with patch.object(sys,'argv',argv+['--inspect-only']), patch.object(replay.requests,'Session') as session:
        replay.main()
        session.assert_not_called()
    with patch.object(sys,'argv',argv), patch.object(replay.requests,'Session') as factory, \
         patch.object(replay,'get_gateway_key',return_value='test-only'), patch.object(replay.time,'sleep'):
        factory.return_value.post.return_value = SimpleNamespace(status_code=200)
        replay.main()
        calls = factory.return_value.post.call_args_list
        assert len(calls)==2
        for call,row in zip(calls,rows[2:]):
            body = call.kwargs['json']
            salt = f"BACKUP_VERIFY_{row['tx_hash']}_{row['log_index']}"
            assert body['tx_hash']=='0x'+hashlib.sha256(salt.encode()).hexdigest()
            assert body['amount']==row['amount']
            assert abs((datetime.now(timezone.utc)-replay.parse_iso(body['timestamp'])).total_seconds())<10
print('PASS AWS 녹화 입력, 금액 0·removed 제외, 현재 시각, 회차별 해시 (가짜 HTTP만 사용)')
