#!/bin/bash

# Deploy script for Markdown Validator to Kubernetes

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
K8S_DIR="${PROJECT_DIR}/k8s"

NAMESPACE="markdown-validator"
IMAGE_TAG="${IMAGE_TAG:-latest}"
DOCKER_REGISTRY="${DOCKER_REGISTRY:-}"
DOCKERHUB_USER="${DOCKERHUB_USER:-agenticops}"
for arg in "$@"; do
    case $arg in
        --tag=*) IMAGE_TAG="${arg#*=}" ;;
        --registry=*) DOCKER_REGISTRY="${arg#*=}" ;;
        --user=*) DOCKERHUB_USER="${arg#*=}" ;;
    esac
done

IMAGE_PREFIX="${DOCKERHUB_USER}/markdown-validator"
if [ -n "${DOCKER_REGISTRY}" ]; then
    IMAGE_PREFIX="${DOCKER_REGISTRY}/${IMAGE_PREFIX}"
fi

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Markdown Validator Deploy Script${NC}"
echo -e "${GREEN}========================================${NC}"
echo -e "${BLUE}Image Prefix: ${IMAGE_PREFIX}  Tag: ${IMAGE_TAG}${NC}"
echo ""

apply_manifest() {
    echo -e "${BLUE}Applying $2...${NC}"
    kubectl apply -f "$1" && echo -e "${GREEN}✓ Applied $2${NC}" || { echo -e "${RED}✗ Failed: $2${NC}"; exit 1; }
    echo ""
}

apply_manifest "${K8S_DIR}/namespace.yaml" "Namespace"
apply_manifest "${K8S_DIR}/configmap.yaml" "ConfigMap"
apply_manifest "${K8S_DIR}/secret.yaml" "Secret"
echo -e "${YELLOW}⚠ Remember to update the secret with your actual API keys!${NC}"
echo ""

apply_manifest "${K8S_DIR}/deployment.yaml" "Markdown Validator Deployment"
kubectl wait --for=condition=ready pod -l "app=markdown-validator" -n "${NAMESPACE}" --timeout=180s || true

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Deployment completed!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "To check pods:  kubectl get pods -n ${NAMESPACE}"
echo ""
echo "To run one case:"
echo -e "${YELLOW}  kubectl -n ${NAMESPACE} delete job markdown-validator-job --ignore-not-found${NC}"
echo -e "${YELLOW}  kubectl create -f ${K8S_DIR}/job.yaml${NC}"
echo -e "${YELLOW}  kubectl logs -n ${NAMESPACE} job/markdown-validator-job -f${NC}"
echo ""
echo "To run multiple cases: bash scripts/run_cases.sh 001 002 003"
echo ""
