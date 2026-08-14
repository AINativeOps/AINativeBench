#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
APP=sql-assistant; NS=sql-assistant
JOB_YAML="${SCRIPT_DIR}/k8s/job-orchestrator.yaml"
TRACE_DIR="${HOME}/bench-traces/${APP}"
mkdir -p "$TRACE_DIR"
kubectl delete job orchestrator-single-case-mysql-ephemeral-job -n "$NS" --ignore-not-found 2>/dev/null || true
kubectl create -f "$JOB_YAML" -n "$NS"
echo "Waiting for completion..."
kubectl wait --for=condition=complete job/orchestrator-single-case-mysql-ephemeral-job -n "$NS" --timeout=600s
echo "=== Trace output ==="
find "$TRACE_DIR" -type f -ls 2>/dev/null || echo "(no trace files yet)"
echo "PASS"
