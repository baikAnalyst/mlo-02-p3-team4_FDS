#!/usr/bin/env bash
# 앱 노드 파드 자원 기록 (k3s)
# - 목적: 침지 동안 앱 파드 자원을 5분마다 기록
# - 출력: ~/app_soak_stats.csv
# 실행: cron 또는 백그라운드로 5분마다 (앱 노드)
set -euo pipefail

CSV_FILE="${HOME}/app_soak_stats.csv"

# 파일이 없으면 머리글을 쓴다
if [ ! -f "${CSV_FILE}" ]; then
  echo "timestamp,namespace,pod,cpu_cores,memory_bytes" > "${CSV_FILE}"
fi

TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')

# k3s kubectl 찾기
K8S="sudo k3s kubectl"
if command -v kubectl >/dev/null 2>&1; then
  K8S="kubectl"
fi

${K8S} top pods -n aegis --no-headers 2>/dev/null | while read -r pod cpu mem; do
  echo "${TIMESTAMP},aegis,${pod},${cpu},${mem}" >> "${CSV_FILE}"
done
