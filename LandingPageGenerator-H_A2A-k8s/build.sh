#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

NAMESPACE=landing-page
IMAGE_PREFIX=agenticops/landing-page

echo "=== Building ${NAMESPACE} base image ==="
sudo docker build --no-cache -f Dockerfile.base -t landing-page-base:latest .

echo ""
echo "=== Building service images ==="
for f in Dockerfile.*; do
    [ "$f" = "Dockerfile.base" ] && continue
    name="${f#Dockerfile.}"
    sudo docker build --no-cache -f "$f" -t "${IMAGE_PREFIX}-${name}:latest" .
    echo "  ${IMAGE_PREFIX}-${name}:latest done"
done

echo ""
echo "=== All images built ==="
sudo docker images | grep "${IMAGE_PREFIX}" | head -10
