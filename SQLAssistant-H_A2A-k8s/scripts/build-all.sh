#!/bin/bash

# Build script for SQL Assistant Docker images
# This script builds all Docker images for the SQL Assistant application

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

# Registry / repository configuration
DOCKER_REGISTRY="${DOCKER_REGISTRY:-}"
DOCKERHUB_USER="${DOCKERHUB_USER:-agenticops}"
IMAGE_PREFIX="${DOCKERHUB_USER}/sql-assistant"
IMAGE_TAG="${IMAGE_TAG:-latest}"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}SQL Assistant Docker Build Script${NC}"
echo -e "${GREEN}========================================${NC}"
echo -e "${BLUE}Docker Hub User: ${DOCKERHUB_USER}${NC}"
echo -e "${BLUE}Image Tag: ${IMAGE_TAG}${NC}"
echo ""

# Function to build a single image
build_image() {
    local dockerfile=$1
    local image_name=$2
    local description=$3

    local repository="${IMAGE_PREFIX}-${image_name}"
    if [ -n "${DOCKER_REGISTRY}" ]; then
        repository="${DOCKER_REGISTRY}/${repository}"
    fi
    local full_image="${repository}:${IMAGE_TAG}"

    echo -e "${YELLOW}Building ${description}...${NC}"
    docker build -f "${PROJECT_DIR}/${dockerfile}" -t "${full_image}" "${PROJECT_DIR}/"

    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Successfully built ${full_image}${NC}"
    else
        echo -e "${RED}✗ Failed to build ${full_image}${NC}"
        exit 1
    fi
    echo ""
}

# Function to push a single image
push_image() {
    local image_name=$1
    local description=$2

    local repository="${IMAGE_PREFIX}-${image_name}"
    if [ -n "${DOCKER_REGISTRY}" ]; then
        repository="${DOCKER_REGISTRY}/${repository}"
    fi
    local full_image="${repository}:${IMAGE_TAG}"

    echo -e "${YELLOW}Pushing ${description}...${NC}"
    docker push "${full_image}"

    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Successfully pushed ${full_image}${NC}"
    else
        echo -e "${RED}✗ Failed to push ${full_image}${NC}"
        exit 1
    fi
    echo ""
}

# Parse arguments
PUSH=false
for arg in "$@"; do
    case $arg in
        --push)
            PUSH=true
            ;;
        --user=*)
            DOCKERHUB_USER="${arg#*=}"
            IMAGE_PREFIX="${DOCKERHUB_USER}/sql-assistant"
            ;;
        --registry=*)
            DOCKER_REGISTRY="${arg#*=}"
            ;;
        --tag=*)
            IMAGE_TAG="${arg#*=}"
            ;;
    esac
done

# Build all images
build_image "Dockerfile.mcp-server" "mcp-server" "MCP Server"
build_image "Dockerfile.sql-generation" "sql-generation" "SQL Generation Service"
build_image "Dockerfile.compliance-checker" "compliance-checker" "Compliance Checker Service"
build_image "Dockerfile.result-interpreter" "result-interpreter" "Result Interpreter Service"
build_image "Dockerfile.orchestrator" "orchestrator" "Orchestrator"

# Push images if requested
if [ "$PUSH" = true ]; then
    echo -e "${BLUE}========================================${NC}"
    echo -e "${BLUE}Pushing images to Docker Hub${NC}"
    echo -e "${BLUE}========================================${NC}"
    echo ""

    push_image "mcp-server" "MCP Server"
    push_image "sql-generation" "SQL Generation Service"
    push_image "compliance-checker" "Compliance Checker Service"
    push_image "result-interpreter" "Result Interpreter Service"
    push_image "orchestrator" "Orchestrator"
fi

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}All images built successfully!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "Built images:"
docker images | grep "${IMAGE_PREFIX}" || echo "No images found"
echo ""
echo -e "${YELLOW}Usage:${NC}"
echo "  Build only:     ./scripts/build-all.sh"
echo "  Build and push: ./scripts/build-all.sh --push"
echo "  Custom user:    ./scripts/build-all.sh --user=your-username"
echo "  Custom tag:     ./scripts/build-all.sh --tag=v1"
echo "  Private registry: ./scripts/build-all.sh --registry=registry.example.com --tag=v1"
echo ""
echo -e "${YELLOW}To deploy to Kubernetes, run:${NC}"
echo "  ./scripts/deploy.sh --tag=${IMAGE_TAG}"
