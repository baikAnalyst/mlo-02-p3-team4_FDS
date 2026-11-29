# AWS 배포 중 변경 사항 정리 (11/27~11/29)

**대상**: AWS v2 (앱 노드 k3s + 데이터 노드 Docker Compose), 배포 기준 커밋 `41f0359`
**작성**: 백선영 (SA · INFRA)

배포와 검증 중에 서버에서 직접 고친 내용을 정리했다. 1·2절은 의도적으로 바꾼 4가지, 3절은 11/29 서버 설정과 레포 YAML을 대조한 결과다. 모두 레포에 반영하는 것을 원칙으로 한다.

## 1. 요약

| # | 변경 | 위치 | 왜 바꿨나 | 결과 | 날짜 |
| --- | --- | --- | --- | --- | --- |
| 1 | Spark hostPath 마운트 제거 | `deploy/k3s` spark Deployment | Spark가 새 이미지가 아니라 서버 폴더의 옛 코드를 읽어 L2 기준이 5만으로 돌았다 | L2 기준 10만 적용, L2 사건에서 Spark 재계산 일치 확인 | 11/27 |
| 2 | 봇 L6 시나리오에 기준선 거래 추가 | `bots/run_bots.py` 128행 | L6는 과거 기록이 없는 새 지갑을 판정하지 않는데, 봇 지갑은 매번 새 지갑이었다 | L6 사건 생성, Spark 재계산 일치 | 11/27 |
| 3 | `L5_EXPOSURE=confirmed` | `deploy/k3s` spark Deployment env | 실데이터 자동 동결 지갑의 거래 상대가 L5로 연쇄 탐지되어 사건이 L5로 도배됐다 | 변경 후 실데이터 L5 연쇄 중단 | 11/29 |
| 4 | gateway 종료 유예 45초 · preStop 5초 | `deploy/k3s/demo/gateway-recovery-patch.yaml` | 파드가 꺼질 때 처리 중인 요청을 끝내고 내려가게 하기 위해서다 | 무중단 시험에서 요청 893건 중 실패 0건 | 11/29 |

## 2. 상세

### 2-1. Spark hostPath 마운트 제거

- **증상**: 10만 USDT 기준으로 이미지를 다시 빌드해 배포했는데도 L2가 5만 기준으로 동작했다. Spark 파드 안의 코드 주석에 옛 기준(5만)이 남아 있었다.
- **원인**: Spark Deployment가 서버의 `/home/ubuntu/aegis-fds/fds/spark`, `/fds/common`을 hostPath로 마운트하고 있었다. 마운트가 이미지 안의 코드를 덮어써서 옛 코드가 실행됐다.
- **조치**: 두 hostPath 마운트를 제거하고 이미지 안의 코드를 쓰게 했다.
- **확인**: 파드 안 코드가 10만 기준으로 바뀌었고, AWS에서 L2 110,000 USDT 분할 송금이 자동 동결되며 Spark 재계산 결과가 일치(MATCH)했다.

### 2-2. 봇 L6 시나리오 기준선 거래

- **증상**: L6(급격한 활동 증가) 봇을 돌려도 사건이 생기지 않았다.
- **원인**: L6는 "최근 창"의 거래 수를 그보다 앞선 "과거" 거래 수와 비교한다. 과거 기록이 하나도 없으면 비교 기준이 없어 판정하지 않는다(전체 건수 − 최근 창 건수 ≤ 0이면 건너뜀). 봇 지갑은 매번 새로 만들어 과거 기록이 0건이었다.
- **조치**: 기준선 거래 1건을 먼저 보내고, 310초 뒤에 3초 간격으로 22건을 몰아 보낸다.
  - 시연 설정에서 최근 창은 5분(300초)이다. 기준선 1건이 최근 창 밖, 즉 "과거"로 분류되도록 300초에 Spark 배치 여유 10초를 더해 310초로 했다.
  - 22건은 약 1분 안에 모두 최근 창에 들어간다. 판정 조건(최근 창 20건 이상, 과거 대비 10배 이상)을 넘는다.
- **확인**: AWS에서 L6 사건이 생성됐고 Spark 재계산이 일치했다.

```python
+ [("tx", w("L6", "A"), w("L6", "B"), 100, 200, 310)] + [("tx", w("L6", "A"), w("L6", "B"), 100, 200, 3)] * 22)
```

### 2-3. `L5_EXPOSURE=confirmed`

- **증상**: 관제 화면의 사건 대부분이 L5(위험 지갑 접촉)라 봇 사건이 묻혔다. 30분 동안 사건 106건 중 96건이 L5였고, 그중 87건이 실데이터 지갑이었다.
- **원인**: `L5_EXPOSURE=all`은 블랙리스트뿐 아니라 시스템이 자동 동결한 지갑(L1·L2·L8)의 거래 상대까지 위험 접촉으로 본다. 실데이터에서 자동 동결이 생기면 거래가 많은 상대 지갑(거래소·서비스 지갑으로 추정)이 연쇄로 잡혔다.
- **조치**: `L5_EXPOSURE=confirmed`로 바꿔 블랙리스트처럼 확정된 위험 지갑과의 접촉만 판정하게 했다. 코드는 바꾸지 않고 코드에 이미 있는 설정값을 골랐다.
- **확인**: 변경 후 Spark 로그에 `"l5_exposure": "confirmed"`가 찍혔고, 메인넷 L2 자동 동결이 생겨도 상대 지갑의 L5 연쇄가 더 생기지 않았다. 남은 L5는 봇의 블랙리스트 접촉 시나리오뿐이다.
- **되돌리기**: `L5_EXPOSURE=all`로 바꾸면 된다.

### 2-4. gateway 종료 유예 · preStop

- **목적**: 배포나 재시작으로 gateway 파드가 꺼질 때, 새 요청은 남은 파드로 넘기고 처리 중인 요청은 끝낸 뒤 내려가게 한다.
- **설정**: 종료 유예(terminationGracePeriodSeconds) 45초, 종료 전 대기(preStop) 5초. 무중단 시험 스크립트가 적용한다.
- **확인**: 2026-11-29 무중단 시험. 90초 동안 초당 10건을 보내며 15초 시점에 gateway 파드 1개를 정상 종료했다. 요청 893건 중 실패 0건, 교체 파드 Ready 8.05초, 승인 응답 p95 10.8 ms.

## 3. 서버 실제 설정과 레포 YAML 대조 (2026-11-29 `kubectl diff`)

앱 노드에서 배포 폴더(`41f0359`)의 `deploy/k3s/*.yaml`과 실행 중인 설정을 대조했다. 웹 소스는 서버에서 바뀌지 않았다(압축 해제 후 `web/dist` 빌드만 수행). 서버에서만 바뀐 파일은 `bots/run_bots.py` 하나다.

`kubectl diff`는 다른 방법(`kubectl set env`, `patch`)으로 넣은 필드를 차이로 보여 주지 않는다. 그래서 spark의 `L5_EXPOSURE`와 gateway의 종료 설정은 실제 설정을 따로 조회해 확인했다.

| # | 파일 | 서버 실제 설정 | 레포 파일 | 반영 |
| --- | --- | --- | --- | --- |
| 1 | `15-spark-deployment.yaml` | `L5_EXPOSURE=confirmed`, `PYTHONPATH=/app`, hostPath 없음 | `L5_EXPOSURE`·`PYTHONPATH` 없음, hostPath 없음 | 두 env를 레포에 추가 |
| 2 | `10-gateway-deployment.yaml` | 종료 유예 45초, preStop 5초 | 기본 파일에는 없고 `demo/gateway-recovery-patch.yaml`에만 있음 | 기본 파일에 합친다 |
| 3 | `02-configmap.yaml` `/grafana/` | `proxy_pass http://mon-grafana.monitoring.svc.cluster.local;` (경로 유지) + WebSocket 헤더 | `proxy_pass …:80/;` (끝에 `/` → `/grafana/` 접두어 제거) | 서버 설정으로 바꾼다. Grafana가 `serve_from_sub_path: true`라 접두어를 지우면 접속이 깨질 수 있다(추정, 서버 설정은 11/29 접속 확인) |
| 4 | `02-configmap.yaml` 관리자 API | `include /etc/nginx/admin_key.inc;` 있음 | 엔코아 main에서는 `/api/v1/admin/` location에 있음 (11/30 확인) | 변경 없음 |
| 5 | `16-collector-deployment.yaml` | 녹화 옵션 `--record data/onchain`, `PYTHONPATH=/app`, 녹화 폴더 hostPath(`/home/ubuntu/aegis-fds/data`), **수집기 코드 hostPath(`/home/ubuntu/aegis-fds/collector`)**, 이미지 `repair-20261124` | 녹화 옵션·볼륨 없음, 이미지 `latest` | 녹화 옵션·`PYTHONPATH`·녹화 폴더를 레포에 추가. 코드 hostPath는 넣지 않고 이미지 안 코드를 쓰게 한다 |
| 6 | `collector/collector_alchemy.py` | `bots.rate_control` import 없음 (301줄) | `from bots.rate_control import record_real_ingress`를 조건 없이 import | 수집기 이미지 안에 `bots` 폴더가 없어(`/app`: app, collector, common, data) 레포 코드로 이미지를 만들면 시작 시 import 오류가 날 수 있다(추정). import를 선택적으로(없으면 건너뜀) 바꾸거나 서버 코드로 맞춘다 |
| 7 | gateway·workers·spark·collector | 이미지 태그 `41f0359`, collector는 `repair-20261124` | `latest` | 배포 시 태그를 붙인 차이. 문서에 기록만 한다 |
| 8 | `02-configmap.yaml` | `R05_LIMIT_USDT` 없음(코드 기본값 100,000 사용), 로그인 창 문구 "Aegis demo" | `R05_LIMIT_USDT: "100000"`, 파드 식별 헤더 숨김, 문구 변경 | 레포 쪽이 최신. 그대로 둔다 |

## 4. 레포에 넣지 않는 것

| 항목 | 이유 |
| --- | --- |
| 로컬 재배포 YAML의 collector `replicas: 0`, `/grafana` 503 | AWS 실제 설정과 다르다. AWS에서는 collector가 돌았고 `/grafana/`는 Basic Auth 뒤에서 접속됐다 |
| nginx Basic Auth 비밀번호, API 키 | 비밀값. 서버 Secret에만 둔다 |
| 서버 IP, AWS 계정 ID, 인스턴스 ID | 공개 레포에 넣지 않는다 |

## 5. 남은 확인

- 3절 3번(`/grafana/`)과 6번(수집기 import)은 12/01 서버를 켤 때 실제로 적용해 접속·기동을 확인한다.
