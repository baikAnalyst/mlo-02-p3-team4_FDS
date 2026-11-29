#!/usr/bin/env bash
# 데이터 노드 건수 대조
# - 목적: Mongo transfers 와 ClickHouse transfers 건수를 비교하고 outbox 밀림을 확인
# - 출력: 화면에 두 저장소 건수와 outbox 대기 건수
# - 하지 않는 것: 데이터 수정
# 실행: bash deploy/data/check_reconciliation.sh  (데이터 노드)
set -euo pipefail

echo "===================================================================="
echo " Aegis-FDS Data Reconciliation Check ($(date '+%Y-%m-%d %H:%M:%S'))"
echo "===================================================================="

# 1. MongoDB 승인 거래 수
MONGO_COUNT=$(docker exec aegis-mongo mongosh --quiet --eval '
  db.getSiblingDB("aegis").transfers.countDocuments({status: "ACCEPTED"})
' | tr -d '[:space:]')

# 2. MongoDB outbox 대기 수
OUTBOX_PENDING=$(docker exec aegis-mongo mongosh --quiet --eval '
  db.getSiblingDB("aegis").outbox_events.countDocuments({publish_state: "PENDING"})
' | tr -d '[:space:]')

# 3. ClickHouse 승인 거래 수
CH_COUNT=$(docker exec aegis-clickhouse clickhouse-client --query '
  SELECT count() FROM aegis.transfers WHERE status = "ACCEPTED"
' | tr -d '[:space:]')

echo "MongoDB transfers (ACCEPTED) : ${MONGO_COUNT}"
echo "ClickHouse transfers (ACCEPTED): ${CH_COUNT}"
echo "MongoDB Outbox PENDING events : ${OUTBOX_PENDING}"
echo "--------------------------------------------------------------------"

DIFF=$((MONGO_COUNT - CH_COUNT))
echo "Discrepancy (Mongo - ClickHouse): ${DIFF}"

if [ "${DIFF}" -eq 0 ] && [ "${OUTBOX_PENDING}" -eq 0 ]; then
  echo ">>> STATUS: PERFECT RECONCILIATION (0 lag, 0 dropped events)"
elif [ "${OUTBOX_PENDING}" -gt 0 ]; then
  echo ">>> STATUS: IN-FLIGHT (Outbox is actively publishing ${OUTBOX_PENDING} pending events)"
else
  echo ">>> STATUS: DISCREPANCY DETECTED (${DIFF} events mismatch)"
fi
echo "===================================================================="
