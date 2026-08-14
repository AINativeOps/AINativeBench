#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

NS=markdown-validator
K8S_DIR="${SCRIPT_DIR}/k8s"

# Apply Namespace first
if [ -f "$K8S_DIR/namespace.yaml" ]; then
    kubectl apply -f "$K8S_DIR/namespace.yaml" && echo "  Applied namespace.yaml"
fi

echo "=== Deploying to ${NS} ==="

[ -f "$K8S_DIR/secret.yaml" ] && kubectl apply -f "$K8S_DIR/secret.yaml" -n "$NS" && echo "  Applied secret.yaml"
[ -f "$K8S_DIR/configmap.yaml" ] && kubectl apply -f "$K8S_DIR/configmap.yaml" -n "$NS" && echo "  Applied configmap.yaml"
[ -f "$K8S_DIR/deployment.yaml" ] && kubectl apply -f "$K8S_DIR/deployment.yaml" -n "$NS" && echo "  Applied deployment.yaml"
[ -f "$K8S_DIR/service.yaml" ] && kubectl apply -f "$K8S_DIR/service.yaml" -n "$NS" && echo "  Applied service.yaml"

kubectl rollout restart deployment -n "$NS" 2>/dev/null || true

echo ""
echo "=== Waiting for pods ready ==="
kubectl wait --for=condition=ready pod -l app=markdown-validator -n "$NS" --timeout=120s 2>/dev/null || true
kubectl get pods -n "$NS"
