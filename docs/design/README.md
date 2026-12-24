# 초기 기획·설계 (2026-11-02 ~ 11-10)

작성: INFRA · 아키텍트 · PM

프로젝트 초기에 시스템 구조와 화면을 설계한 문서다. 이후 구현하면서 바뀐 부분이 있어, 지금 시스템은 루트 README와 `fds/README.md`를 기준으로 한다.

| 파일 | 날짜 | 내용 |
|---|---|---|
| [cryptodive_fds_explainer.png](cryptodive_fds_explainer.png) | 10월 말 | 프로젝트 초기 이름(CryptoDive) 때 만든 이상거래 개념 요약. 예시 룰 3개와 가상 거래 기반 구상 |
| [20261102_project_plan_v7.4.pdf](20261102_project_plan_v7.4.pdf) | 11/02 | 상세 기획서. 6단계 로드맵, 탐지 시나리오와 근거, 기술 매핑(Kafka·Spark·MongoDB·ClickHouse·AWS·K3s), MVP 우선순위 |
| [20261102_visual_guide.pdf](20261102_visual_guide.pdf) | 11/02 | 기획서를 그림과 비유로 풀어 쓴 팀원용 해설서 |
| [e2e_architecture_initial.png](e2e_architecture_initial.png) | 11월 초 | 초기 E2E 데이터 흐름 (거래 생성 → 게이트웨이·Redis → Kafka → Spark → MongoDB·ClickHouse → 관제) |
| [20261110_admin_ui_mockups.png](20261110_admin_ui_mockups.png) | 11/10 | 관제 화면 시안. 경보 목록·사건 상세·자금 흐름·집계 대시보드·송금 화면을 레퍼런스와 비교한 다크·라이트 시안 |

## 최종 구현과 달라진 점

- 봇 1,000명, 입구 판정 0.5 ms 같은 수치는 초기 목표다. 실측값은 루트 README 2-3·2-4에 있다.
- 거래 데이터는 봇 시뮬레이터만이 아니라 이더리움 메인넷 USDT 실거래를 함께 쓴다.
- ALB·Ingress, S3 Data Lake, NetworkX 그래프 분석은 PoC 범위에서 빠졌다. AWS 구성은 nginx + k3s 앱 노드와 프라이빗 데이터 노드다(루트 README 2-4).
