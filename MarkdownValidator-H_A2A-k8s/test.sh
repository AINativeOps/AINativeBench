#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
APP=markdown-validator; NS=markdown-validator
JOB_YAML="${SCRIPT_DIR}/k8s/job.yaml"
TRACE_DIR="${HOME}/bench-traces/${APP}"
mkdir -p "$TRACE_DIR"
kubectl delete job markdown-validator-job -n "$NS" --ignore-not-found 2>/dev/null || true
kubectl create -f "$JOB_YAML" -n "$NS"
echo "Waiting for completion..."
kubectl wait --for=condition=complete job/markdown-validator-job -n "$NS" --timeout=600s
echo "=== Trace output ==="
find "$TRACE_DIR" -type f -ls 2>/dev/null || echo "(no trace files yet)"
echo "PASS"
