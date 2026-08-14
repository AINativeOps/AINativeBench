#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
CASE_SPEC="${1:-001}"
TRACE_BASE="${TRACE_BASE:-${HOME}/bench-traces}"
APP=sql-assistant; NS=sql-assistant
JOB_YAML="${SCRIPT_DIR}/k8s/job-orchestrator.yaml"
TRACE_DIR="${TRACE_BASE}/${APP}"
mkdir -p "$TRACE_DIR"
kubectl delete job orchestrator-single-case-mysql-ephemeral-job -n "$NS" --ignore-not-found 2>/dev/null || true
JOB_TMP=$(mktemp)
sed 's|/<trace-path>|${TRACE_BASE}|g' "$JOB_YAML" > "$JOB_TMP"
sed -i 's/value: "001"/value: "'${CASE_SPEC}'"/' "$JOB_TMP"
kubectl create -f "$JOB_TMP" -n "$NS"
rm -f "$JOB_TMP"
echo "Waiting for completion..."
kubectl wait --for=condition=complete job/orchestrator-single-case-mysql-ephemeral-job -n "$NS" --timeout=600s
echo "=== Trace output ==="
find "$TRACE_DIR" -type f -ls 2>/dev/null || echo "(no trace files yet)"
echo "PASS"
