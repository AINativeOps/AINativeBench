#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
JOB_YAML="${JOB_YAML:-$ROOT_DIR/k8s/job-orchestrator-single-case-mysql-ephemeral.yaml}"
JOB_NAME="${JOB_NAME:-orchestrator-single-case-mysql-ephemeral-job}"
NAMESPACE="${NAMESPACE:-sql-assistant}"
DRY_RUN=false
TAIL_LOGS=true
PYTHON_BIN="${PYTHON_BIN:-}"

usage() {
  cat <<'EOF'
Usage:
  scripts/run_cases.sh [--dry-run] [--no-logs] CASE_SPEC [CASE_SPEC ...]

Examples:
  scripts/run_cases.sh 001 002 003
  scripts/run_cases.sh 001:0 002:1
  scripts/run_cases.sh --dry-run 001 002

Env overrides:
  JOB_YAML    Path to the Job manifest
  JOB_NAME    Kubernetes Job name
  NAMESPACE   Kubernetes namespace
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    --no-logs)
      TAIL_LOGS=false
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    --)
      shift
      break
      ;;
    -*)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
    *)
      break
      ;;
  esac
done

if [[ $# -lt 1 ]]; then
  usage >&2
  exit 1
fi

if [[ ! -f "$JOB_YAML" ]]; then
  echo "Job manifest not found: $JOB_YAML" >&2
  exit 1
fi

if [[ -z "$PYTHON_BIN" ]]; then
  if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
  elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
  else
    echo "Neither python3 nor python is available in PATH" >&2
    exit 1
  fi
fi

render_job_yaml() {
  local case_spec="$1"
  CASE_SPEC_VALUE="$case_spec" "$PYTHON_BIN" - "$JOB_YAML" <<'PY'
import os
import sys
from pathlib import Path

job_yaml = Path(sys.argv[1]).read_text()
case_spec = os.environ["CASE_SPEC_VALUE"]
lines = job_yaml.splitlines()
out = []
i = 0
while i < len(lines):
    line = lines[i]
    out.append(line)
    if line.strip() == "- name: CASE_SPEC":
        i += 1
        if i >= len(lines):
            raise SystemExit("Malformed YAML: CASE_SPEC value line missing")
        indent = lines[i][: len(lines[i]) - len(lines[i].lstrip())]
        out.append(f'{indent}value: "{case_spec}"')
    i += 1
print("\n".join(out) + "\n", end="")
PY
}

for case_spec in "$@"; do
  echo "============================================================"
  echo "Running case spec: $case_spec"
  echo "Namespace: $NAMESPACE"
  echo "Job: $JOB_NAME"
  echo "Manifest: $JOB_YAML"
  echo "============================================================"

  if [[ "$DRY_RUN" == true ]]; then
    render_job_yaml "$case_spec" | sed -n '1,120p'
    continue
  fi

  kubectl delete job -n "$NAMESPACE" "$JOB_NAME" --ignore-not-found

  local_rendered="$(mktemp)"
  trap 'rm -f "$local_rendered"' RETURN
  render_job_yaml "$case_spec" > "$local_rendered"

  kubectl create -f "$local_rendered"
  kubectl wait --for=condition=complete "job/$JOB_NAME" -n "$NAMESPACE" --timeout=1800s

  if [[ "$TAIL_LOGS" == true ]]; then
    kubectl logs -n "$NAMESPACE" "job/$JOB_NAME"
  fi

  rm -f "$local_rendered"
  trap - RETURN
done
