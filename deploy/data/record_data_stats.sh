#!/usr/bin/env bash
# 데이터 노드 컨테이너 자원 기록 (Docker Compose)
# - 목적: 침지 동안 Mongo·Redis·Kafka·ClickHouse 자원을 5분마다 기록
# - 출력: ~/data_soak_stats.csv
# 실행: cron 또는 백그라운드로 5분마다 (데이터 노드)
set -euo pipefail

CSV_FILE="${HOME}/data_soak_stats.csv"

# 파일이 없으면 머리글을 쓴다
if [ ! -f "${CSV_FILE}" ]; then
  echo "timestamp,container_id,container_name,cpu_percent,mem_usage,mem_limit,net_io,block_io" > "${CSV_FILE}"
fi

TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')

docker stats --no-stream --format \
  "${TIMESTAMP},{{.ID}},{{.Name}},{{.CPUPerc}},{{.MemUsage}},{{.MemPerc}},{{.NetIO}},{{.BlockIO}}" >> "${CSV_FILE}"
