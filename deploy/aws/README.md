# AWS 배포

AWS 배포는 두 가지 구성으로 진행했다. 현재 구성은 **v2 (앱 노드 k3s + 데이터 노드 Docker Compose, 2노드)**이고, v1 단일 노드는 1차 침지(2026-11-21~22)에 썼다.

| 구성 | 템플릿 | 노드 | 쓰임 |
|---|---|---|---|
| **v2 (현재)** | [`aegis-poc-v2.yaml`](aegis-poc-v2.yaml) | 앱 노드 `m5.xlarge` (Ubuntu 22.04, k3s) + 데이터 노드 `m5.2xlarge` (Amazon Linux 2023, Docker Compose) | 2차 침지, 무중단 시험, 시연 |
| v1 | [`aegis-poc.yaml`](aegis-poc.yaml) | 단일 노드 `m5.2xlarge` (Ubuntu 22.04, Docker Compose) | 1차 침지 (수집 25시간 43분) |

구성도와 검증 결과는 팀 전체 README [AWS 배포와 운영 검증](../../docs/TEAM_README.md#aws-배포와-운영-검증)에 있다.

## 1. v2 구성 (앱 노드 + 데이터 노드)

| 노드 | 위치 | 실행 | 구성 요소 |
|---|---|---|---|
| 앱 노드 | 퍼블릭 서브넷 `10.30.1.0/24` | k3s | nginx, gateway ×2, collector, publisher, spark, alert-consumer, Prometheus·Grafana |
| 데이터 노드 | 프라이빗 서브넷 `10.30.2.0/24`, 고정 사설 IP `10.30.2.10` | Docker Compose ([`deploy/data/docker-compose.data.yml`](../data/docker-compose.data.yml)) | MongoDB(rs0), Redis(AOF), Kafka, ClickHouse |

### 보안

- 보안 그룹은 등록한 IP(`/32`, 최대 3곳)에서 80·443·8080만 받는다. 22 포트는 열지 않는다.
- 서버 접속은 SSM Session Manager로만 한다. 데이터 노드는 NAT 없이 SSM 인터페이스 엔드포인트 3개(ssm·ssmmessages·ec2messages)로 접속한다.
- 데이터 노드의 패키지와 앱 이미지는 S3 게이트웨이 엔드포인트로 받는다.
- nginx는 `/admin`, `/grafana`에 Basic Auth를 걸고 `/docs`(Swagger)를 막는다. 관리자 키는 nginx가 안에서 붙여 브라우저에 노출하지 않는다.
- 비밀값은 `.env`에만 두고 k3s에는 Secret(`aegis-env`)으로 넣는다. 레포에는 올리지 않는다.

### 배포 순서

1. **스택 생성**: CloudFormation에 `aegis-poc-v2.yaml`을 올리고 `AllowedCidr1`에 관리자 IP(`/32`)를 넣는다. `AppInstanceType` m5.xlarge, `DataInstanceType` m5.2xlarge. 출력의 `DeployBucketName`(코드 묶음·이미지 보관)을 확인한다.
2. **데이터 노드**: SSM으로 접속해 `deploy/data/docker-compose.data.yml`로 Mongo·Redis·Kafka·ClickHouse를 띄운다. Kafka 토픽은 같은 Compose가 만든다(토픽당 파티션 3, 복제 1).
3. **앱 노드 이미지**: 배포할 커밋을 묶어 S3에 올리고, 앱 노드에서 내려받아 이미지를 빌드한 뒤 [`deploy/k3s/import_images.sh`](../k3s/import_images.sh)로 k3s에 넣는다.
4. **앱 노드 배포**: `.env`로 Secret을 만들고(`kubectl -n aegis create secret generic aegis-env --from-env-file=.env`), [`deploy/k3s/`](../k3s/) 매니페스트를 파일 번호 순서대로 적용한다(`00` → `02` → `10`~`16`). ConfigMap의 데이터 노드 주소는 `10.30.2.10`이다.
5. **모니터링**: Prometheus·Grafana는 [`deploy/k3s/monitoring-values.yaml`](../k3s/monitoring-values.yaml)로 올리고, 무중단 시험용 대시보드와 패치는 [`deploy/k3s/demo/`](../k3s/demo/)에 있다.

배포 중 서버에서만 바꾼 설정과 레포 반영 내역은 [`docs/AWS_DEPLOY_CHANGES_20261129.md`](../../docs/AWS_DEPLOY_CHANGES_20261129.md)에 정리했다.

### 운영 메모

- 탄력적 IP를 쓰지 않아 인스턴스를 중지했다 켜면 앱 노드 공인 IP가 바뀐다. 접속 장소가 바뀌면 보안 그룹의 허용 IP도 바꾼다.
- 쓰지 않을 때는 두 인스턴스를 **중지**한다(종료하지 않는다). EBS에 데이터가 남는다.
- 자원 기록: 앱 노드 [`deploy/k3s/record_app_stats.sh`](../k3s/record_app_stats.sh), 데이터 노드 [`deploy/data/record_data_stats.sh`](../data/record_data_stats.sh). Mongo·ClickHouse 건수 대조: [`deploy/data/check_reconciliation.sh`](../data/check_reconciliation.sh).

## 2. v1 구성 (단일 노드, 1차 침지)

단일 EC2(`m5.2xlarge`)에 전체 서비스를 Docker Compose로 올린 구성이다. 1차 침지에서 Kafka·ClickHouse의 순간 CPU 상승을 확인해, 앱과 데이터를 나누는 v2로 옮겼다.

| 파일 | 내용 |
|---|---|
| [`aegis-poc.yaml`](aegis-poc.yaml) | VPC·서브넷·보안 그룹(등록 IP만 80·443·8080, 22 미개방)·SSM 프로파일·S3 배포 버킷 |
| [`setup_ec2.sh`](setup_ec2.sh) | Docker, 스왑, 수집기 의존성 설치 |
| [`deploy.sh`](deploy.sh) | nginx Basic Auth 생성, 관제 웹 빌드, 컨테이너 기동, Kafka 토픽 생성, 화이트리스트 시드 |
| [`aegis-collector.service`](aegis-collector.service) | 수집기 systemd 서비스 |
| [`record_stats.sh`](record_stats.sh) | 5분 간격 컨테이너 자원 기록 (`soak_stats.csv`) |
| [`swap_key.sh`](swap_key.sh) | 수집기 공급자 키 교체 (수집기만 재시작) |
| [`nginx.conf`](nginx.conf) | 리버스 프록시·Basic Auth 설정 |

1차 침지 결과: [`docs/AWS_SOAK_TEST_20261121_REPORT.md`](../../docs/tests/soak/20261121_aws_soak1/AWS_SOAK_TEST_20261121_REPORT.md)
