#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Building gamebuilder image ==="
sudo docker build --no-cache -t gamebuilder:latest .
echo "Done"
