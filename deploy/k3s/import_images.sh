#!/usr/bin/env bash
# ==============================================================================
# k3s 이미지 넣기 (앱 노드)
# Docker Compose로 빌드한 이미지를 저장해 k3s containerd 에 바로 넣는다
# ==============================================================================
set -euo pipefail

IMAGES=(
  "aegis-gateway:latest"
  "aegis-spark:latest"
  "aegis-collector:latest"
  "nginx:1.27-alpine"
)
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

echo "=== [1/2] Saving and tagging built images ==="
# 필요하면 docker compose 로 빌드한 이미지 이름을 맞춘다
docker tag aegis-fds-gateway:latest aegis-gateway:latest 2>/dev/null || true
docker tag aegis-fds-spark:latest aegis-spark:latest 2>/dev/null || true
# 수집기는 docker compose 에 없어 여기서 빌드한다 (빌드 기준 = 저장소 루트)
docker build -f "${REPO_ROOT}/collector/Dockerfile" -t aegis-collector:latest "${REPO_ROOT}"

for img in "${IMAGES[@]}"; do
  if docker image inspect "${img}" >/dev/null 2>&1; then
    echo "Exporting and importing: ${img}..."
    docker save "${img}" | sudo k3s ctr images import -
  else
    echo "Warning: Image ${img} not found locally in Docker daemon."
  fi
done

echo "=== [2/2] Verifying imported images in K3s containerd ==="
sudo k3s ctr images ls | grep -E "aegis|nginx"
echo "Image import completed successfully."
