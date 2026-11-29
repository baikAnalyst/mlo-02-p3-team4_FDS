# 작업 기록 (2026-11-18 ~ 11-22)

작성: INFRA · 아키텍트 · PM

로컬 통합 검증부터 AWS 구축까지의 작업 기록이다. PDF는 팀원이 읽기 쉽게 쓴 정리이고, `CHANGES_local-lab_1118-1122.md`는 같은 기간의 코드 변경을 전/후로 적은 기술 기록이다.

| 파일 | 날짜 | 내용 |
|---|---|---|
| [20261119_worklog.pdf](20261119_worklog.pdf) | 11/19 | 메인넷 실데이터 로컬 E2E 검증. 관제 화면 실데이터 연결, STR 초안, L5 과다 검토 사건 원인과 조치 (캡처: [`docs/tests/local_e2e/20261119/`](../tests/local_e2e/20261119/README.md)) |
| [20261119_role_changes.pdf](20261119_role_changes.pdf) | 11/19 | 담당별 변경 정리 (11/18 점검 → 11/19 상태, 다음 주 할 일) |
| [20261122_worklog.pdf](20261122_worklog.pdf) | 11/20~22 | 리플레이 A/B 실험 4회, CloudFormation AWS 구축, 1차 침지 시작, k3s 2노드 전환 결정 |
| [20261122_role_changes.pdf](20261122_role_changes.pdf) | 11/22 | 담당별 변경 정리 (11/19 → 11/22) |
| [CHANGES_local-lab_1118-1122.md](CHANGES_local-lab_1118-1122.md) | 11/18~22 | 코드 변경 전/후, 리플레이 A/B 실험 전체 수치표(8절) |

## 리플레이 A/B 실험 (11/20)

결과 요약은 [`docs/tests/replay_ab/20261120/`](../tests/replay_ab/20261120/README.md)에 정리했다. 전체 수치표는 [CHANGES 8절](CHANGES_local-lab_1118-1122.md)에 있다.
