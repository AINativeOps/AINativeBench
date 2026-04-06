#!/bin/bash

# Deploy script for SQL Assistant to Kubernetes
# This script deploys all components to the Kubernetes cluster

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Get the script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
K8S_DIR="${PROJECT_DIR}/k8s"

# Namespace
NAMESPACE="sql-assistant"
IMAGE_TAG="${IMAGE_TAG:-latest}"
DOCKER_REGISTRY="${DOCKER_REGISTRY:-}"
DOCKERHUB_USER="${DOCKERHUB_USER:-agenticops}"
for arg in "$@"; do
    case $arg in
        --tag=*)
            IMAGE_TAG="${arg#*=}"
            ;;
        --registry=*)
            DOCKER_REGISTRY="${arg#*=}"
            ;;
        --user=*)
            DOCKERHUB_USER="${arg#*=}"
            ;;
    esac
done

IMAGE_PREFIX="${DOCKERHUB_USER}/sql-assistant"
if [ -n "${DOCKER_REGISTRY}" ]; then
    IMAGE_PREFIX="${DOCKER_REGISTRY}/${IMAGE_PREFIX}"
fi

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}SQL Assistant Kubernetes Deploy Script${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "${BLUE}Image Prefix: ${IMAGE_PREFIX}${NC}"
echo -e "${BLUE}Image Tag: ${IMAGE_TAG}${NC}"
echo -e "${BLUE}MySQL Storage: ephemeral (no PVC)${NC}"
echo ""

# Function to apply a Kubernetes manifest
apply_manifest() {
    local file=$1
    local description=$2

    echo -e "${BLUE}Applying ${description}...${NC}"
    kubectl apply -f "${file}"

    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Successfully applied ${description}${NC}"
    else
        echo -e "${RED}✗ Failed to apply ${description}${NC}"
        exit 1
    fi
    echo ""
}

# Function to wait for pods to be ready
wait_for_pods() {
    local label=$1
    local timeout=${2:-300}

    echo -e "${YELLOW}Waiting for pods with label ${label} to be ready...${NC}"
    kubectl wait --for=condition=ready pod -l "${label}" -n "${NAMESPACE}" --timeout="${timeout}s"
    echo -e "${GREEN}✓ Pods are ready${NC}"
    echo ""
}

# Step 1: Create namespace
echo -e "${BLUE}Step 1: Creating namespace...${NC}"
apply_manifest "${K8S_DIR}/namespace.yaml" "Namespace"

# Step 2: Create ConfigMap
echo -e "${BLUE}Step 2: Creating ConfigMap...${NC}"
apply_manifest "${K8S_DIR}/configmap.yaml" "ConfigMap"

# Step 3: Create Secret
echo -e "${BLUE}Step 3: Creating Secret...${NC}"
apply_manifest "${K8S_DIR}/secret.yaml" "Secret"
echo -e "${YELLOW}⚠ Remember to update the secret with your actual API keys!${NC}"
echo ""

# Step 4: Deploy MySQL
echo -e "${BLUE}Step 4: Deploying MySQL...${NC}"
apply_manifest "${K8S_DIR}/service-mysql.yaml" "MySQL Service"
apply_manifest "${K8S_DIR}/deployment-mysql.yaml" "MySQL Deployment"

echo -e "${YELLOW}Waiting for MySQL to be ready (this may take a minute)...${NC}"
wait_for_pods "app=mysql" 300

# Step 5: Deploy application services
echo -e "${BLUE}Step 5: Deploying application services...${NC}"
apply_manifest "${K8S_DIR}/service-mcp.yaml" "MCP Server Service"
apply_manifest "${K8S_DIR}/deployment-mcp.yaml" "MCP Server Deployment"
kubectl -n "${NAMESPACE}" set image deployment/mcp-server \
    mcp-server="${IMAGE_PREFIX}-mcp-server:${IMAGE_TAG}"

apply_manifest "${K8S_DIR}/service-sql-gen.yaml" "SQL Generation Service"
apply_manifest "${K8S_DIR}/deployment-sql-gen.yaml" "SQL Generation Deployment"
kubectl -n "${NAMESPACE}" set image deployment/sql-generation \
    sql-generation="${IMAGE_PREFIX}-sql-generation:${IMAGE_TAG}"

apply_manifest "${K8S_DIR}/service-compliance.yaml" "Compliance Checker Service"
apply_manifest "${K8S_DIR}/deployment-compliance.yaml" "Compliance Checker Deployment"
kubectl -n "${NAMESPACE}" set image deployment/compliance-checker \
    compliance-checker="${IMAGE_PREFIX}-compliance-checker:${IMAGE_TAG}"

apply_manifest "${K8S_DIR}/service-result.yaml" "Result Interpreter Service"
apply_manifest "${K8S_DIR}/deployment-result.yaml" "Result Interpreter Deployment"
kubectl -n "${NAMESPACE}" set image deployment/result-interpreter \
    result-interpreter="${IMAGE_PREFIX}-result-interpreter:${IMAGE_TAG}"

echo -e "${YELLOW}Waiting for application services to be ready...${NC}"
kubectl wait --for=condition=ready pod -l "app=mcp-server" -n "${NAMESPACE}" --timeout=180s || true
kubectl wait --for=condition=ready pod -l "app=sql-generation" -n "${NAMESPACE}" --timeout=180s || true
kubectl wait --for=condition=ready pod -l "app=compliance-checker" -n "${NAMESPACE}" --timeout=180s || true
kubectl wait --for=condition=ready pod -l "app=result-interpreter" -n "${NAMESPACE}" --timeout=180s || true

# Summary
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Deployment completed successfully!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "To check the status of your pods:"
echo -e "${YELLOW}  kubectl get pods -n ${NAMESPACE}${NC}"
echo ""
echo "To view logs:"
echo -e "${YELLOW}  kubectl logs -n ${NAMESPACE} -l app=mcp-server --tail=50${NC}"
echo -e "${YELLOW}  kubectl logs -n ${NAMESPACE} -l app=sql-generation --tail=50${NC}"
echo -e "${YELLOW}  kubectl logs -n ${NAMESPACE} -l app=compliance-checker --tail=50${NC}"
echo -e "${YELLOW}  kubectl logs -n ${NAMESPACE} -l app=result-interpreter --tail=50${NC}"
echo ""
echo "To run one benchmark case with ephemeral MySQL tables:"
echo -e "${YELLOW}  Edit CASE_SPEC in ${K8S_DIR}/job-orchestrator-single-case-mysql-ephemeral.yaml${NC}"
echo -e "${YELLOW}  kubectl -n ${NAMESPACE} delete job orchestrator-single-case-mysql-ephemeral-job --ignore-not-found${NC}"
echo -e "${YELLOW}  kubectl create -f ${K8S_DIR}/job-orchestrator-single-case-mysql-ephemeral.yaml${NC}"
echo -e "${YELLOW}  kubectl logs -n ${NAMESPACE} job/orchestrator-single-case-mysql-ephemeral-job -f${NC}"
echo ""
echo "To run multiple cases serially:"
echo -e "${YELLOW}  bash scripts/run_cases.sh 001 002 003${NC}"
echo ""
echo "To port-forward and test a service:"
echo -e "${YELLOW}  kubectl port-forward -n ${NAMESPACE} svc/mcp-server-service 8123:8123${NC}"
echo ""
