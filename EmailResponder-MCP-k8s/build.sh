#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Building emailresponder image ==="
sudo docker build --no-cache -t emailresponder:latest .
echo "Done"
