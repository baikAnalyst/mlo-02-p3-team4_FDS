#!/usr/bin/env bash
# v1 단일 노드(1차 침지) 컨테이너 자원 기록
# - 목적: 침지 동안 컨테이너별 CPU·메모리를 5분(300초)마다 기록
# - 출력: ~/soak_stats.csv (UTC·KST 시각 함께 기록)
# - 처리: docker stats --no-stream 결과를 한 줄씩 덧붙인다
# 실행: nohup bash deploy/aws/record_stats.sh > ~/soak_stats_runner.log 2>&1 &

set -euo pipefail

OUTPUT_FILE="${HOME}/soak_stats.csv"
INTERVAL_SECONDS=300

# 파일이 없거나 비어 있으면 CSV 머리글을 쓴다
if [ ! -s "$OUTPUT_FILE" ]; then
    echo "timestamp_utc,timestamp_kst,container_name,cpu_perc,mem_usage,mem_limit,mem_perc,net_in,net_out,block_in,block_out,pids" > "$OUTPUT_FILE"
fi

echo "=================================================================="
echo " Aegis-FDS Soak Test Resource Monitor Started"
echo " Target Output : $OUTPUT_FILE"
echo " Poll Interval : ${INTERVAL_SECONDS}s (5 minutes)"
echo " Press [Ctrl+C] to stop."
echo "=================================================================="

trap 'echo "[$(date -u +"%Y-%m-%dT%H:%M:%SZ")] Monitor stopped."; exit 0' SIGINT SIGTERM

while true; do
    TS_UTC=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    TS_KST=$(TZ="Asia/Seoul" date +"%Y-%m-%d %H:%M:%S" 2>/dev/null || date +"%Y-%m-%d %H:%M:%S")

    # docker stats 결과를 구분자 있는 줄로 받는다
    # 원본 형식: Container | Name | CPUPerc | MemUsage | MemPerc | NetIO | BlockIO | PIDs
    STATS=$(docker stats --no-stream --format "{{.Name}},{{.CPUPerc}},{{.MemUsage}},{{.MemPerc}},{{.NetIO}},{{.BlockIO}},{{.PIDs}}" 2>/dev/null || true)

    if [ -n "$STATS" ]; then
        while IFS= read -r line; do
            if [ -n "$line" ]; then
                # 줄 형식: Name,CPUPerc,MemUsage / MemLimit,MemPerc,NetIn / NetOut,BlockIn / BlockOut,PIDs
                # 필요하면 단위·공백을 정리한다
                IFS=',' read -r c_name c_cpu c_mem c_memp c_net c_blk c_pids <<< "$line"

                # 메모리 사용량 / 한도 분리
                mem_u=$(echo "$c_mem" | awk -F '/' '{print $1}' | tr -d ' ')
                mem_l=$(echo "$c_mem" | awk -F '/' '{print $2}' | tr -d ' ')

                # 네트워크 입출력 분리
                net_i=$(echo "$c_net" | awk -F '/' '{print $1}' | tr -d ' ')
                net_o=$(echo "$c_net" | awk -F '/' '{print $2}' | tr -d ' ')

                # 디스크 입출력 분리
                blk_i=$(echo "$c_blk" | awk -F '/' '{print $1}' | tr -d ' ')
                blk_o=$(echo "$c_blk" | awk -F '/' '{print $2}' | tr -d ' ')

                echo "${TS_UTC},${TS_KST},${c_name},${c_cpu},${mem_u},${mem_l},${c_memp},${net_i},${net_o},${blk_i},${blk_o},${c_pids}" >> "$OUTPUT_FILE"
            fi
        done <<< "$STATS"
    fi

    sleep "$INTERVAL_SECONDS"
done
