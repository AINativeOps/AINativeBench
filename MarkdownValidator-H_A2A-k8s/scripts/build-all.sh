#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
DOCKER_REGISTRY="${DOCKER_REGISTRY:-}"
DOCKERHUB_USER="${DOCKERHUB_USER:-agenticops}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
PUSH=false
for arg in "$@"; do
  case $arg in
    --push) PUSH=true ;;
    --user=*) DOCKERHUB_USER="${arg#*=}" ;;
    --registry=*) DOCKER_REGISTRY="${arg#*=}" ;;
    --tag=*) IMAGE_TAG="${arg#*=}" ;;
  esac
done
img="${DOCKERHUB_USER}/markdown-validator:${IMAGE_TAG}"
[[ -n "$DOCKER_REGISTRY" ]] && img="${DOCKER_REGISTRY}/${img}"
echo "=== Building markdown-validator ==="
docker build -f "$PROJECT_DIR/Dockerfile" -t "$img" "$PROJECT_DIR/"
[[ "$PUSH" == true ]] && docker push "$img"
echo "=== Done ==="
