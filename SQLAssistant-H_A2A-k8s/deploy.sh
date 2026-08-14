#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

NAMESPACE=sql-assistant
K8S_DIR="${SCRIPT_DIR}/k8s"

# Apply Namespace first
if [ -f "$K8S_DIR/namespace.yaml" ]; then
    kubectl apply -f "$K8S_DIR/namespace.yaml" && echo "  Applied namespace.yaml"
fi

echo "=== Deploying to ${NAMESPACE} ==="

# Apply Secret first (copy from secret.example.yaml and fill in real values)
if [ -f "$K8S_DIR/secret.yaml" ]; then
    kubectl apply -f "$K8S_DIR/secret.yaml" -n "$NAMESPACE" 2>/dev/null || true
    echo "  Applied secret.yaml"
fi

# Apply ConfigMap
if [ -f "$K8S_DIR/configmap.yaml" ]; then
    kubectl apply -f "$K8S_DIR/configmap.yaml" -n "$NAMESPACE" && echo "  Applied configmap.yaml"
fi

# Apply Deployments and Services
if [ -d "$K8S_DIR" ]; then
    for f in "$K8S_DIR"/deployment-*.yaml "$K8S_DIR"/service-*.yaml; do
        [ -f "$f" ] && kubectl apply -f "$f" -n "$NAMESPACE" && echo "  Applied $(basename $f)"
    done
fi

echo ""
echo "=== Restarting deployments ==="
kubectl rollout restart deployment -n "$NAMESPACE"

echo ""
echo "=== Waiting for all pods ready ==="
kubectl get pods -n "$NAMESPACE" --no-headers 2>/dev/null | awk '!/Running|Completed/{print $1}' | xargs -r kubectl delete pod -n "$NAMESPACE" --force --grace-period=0 2>/dev/null || true

until ! kubectl get pods -n "$NAMESPACE" 2>/dev/null | grep -v NAME | grep -v '1/1.*Running' | grep -v Terminating | grep -v Completed | grep -q .; do
    sleep 2
done

echo ""
echo "=== All pods ready ==="
kubectl get pods -n "$NAMESPACE"
