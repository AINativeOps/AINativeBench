#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Building markdownvalidator image ==="
sudo docker build --no-cache -t markdownvalidator:latest .
echo "Done"
