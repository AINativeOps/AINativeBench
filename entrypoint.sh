#!/usr/bin/env bash
# =============================================================================
# AINativeBench Docker Entrypoint
# =============================================================================
# Usage:
#   docker run <image> <PROJECT_NAME> [COMMAND...]
#
# Examples:
#   docker run <image> SQLAssistant-MCP                    # runs python test.py
#   docker run <image> SQLAssistant-MCP python test.py --log
#   docker run <image> SQLAssistant-MCP python scoring.py
#   docker run <image> --list                              # list all projects
#   docker run <image> --help                              # show help
# =============================================================================

set -euo pipefail

APP_DIR="/app"

# All valid project directories (auto-detected)
list_projects() {
    echo "Available benchmark projects:"
    echo "============================================"
    for d in "${APP_DIR}"/*/; do
        if [ -f "${d}pyproject.toml" ]; then
            echo "  $(basename "$d")"
        fi
    done
    echo "============================================"
}

show_help() {
    echo "AINativeBench Docker Runner"
    echo ""
    echo "Usage:"
    echo "  docker run [docker-opts] <image> <PROJECT> [COMMAND...]"
    echo ""
    echo "Arguments:"
    echo "  PROJECT     Name of the benchmark project directory"
    echo "  COMMAND     Command to run (default: python test.py)"
    echo ""
    echo "Options:"
    echo "  --list      List all available projects"
    echo "  --help      Show this help message"
    echo ""
    echo "Examples:"
    echo "  docker run --env-file .env ainativebench SQLAssistant-MCP"
    echo "  docker run --env-file .env ainativebench SQLAssistant-A2A python test.py --log"
    echo "  docker run --env-file .env ainativebench BookWriter-MCP python scoring.py"
    echo ""
    list_projects
}

# Handle flags
case "${1:-}" in
    --help|-h|"")
        show_help
        exit 0
        ;;
    --list|-l)
        list_projects
        exit 0
        ;;
esac

PROJECT="$1"
shift

PROJECT_DIR="${APP_DIR}/${PROJECT}"

# Validate project
if [ ! -d "${PROJECT_DIR}" ]; then
    echo "ERROR: Project '${PROJECT}' not found at ${PROJECT_DIR}"
    echo ""
    list_projects
    exit 1
fi

if [ ! -f "${PROJECT_DIR}/pyproject.toml" ]; then
    echo "ERROR: '${PROJECT}' does not contain a pyproject.toml"
    exit 1
fi

echo "=========================================="
echo " AINativeBench: ${PROJECT}"
echo "=========================================="

cd "${PROJECT_DIR}"

# Start Xvfb for projects that need a display (GameBuilder uses pygame)
case "${PROJECT}" in
    GameBuilder*|gamebuilder*)
        echo "[entrypoint] Starting Xvfb virtual display for pygame..."
        Xvfb :99 -screen 0 1024x768x24 &
        export DISPLAY=:99
        sleep 1
        ;;
esac

# Copy .env from /app/.env into project dir if not already present
if [ -f "/app/.env" ] && [ ! -f "${PROJECT_DIR}/.env" ]; then
    cp /app/.env "${PROJECT_DIR}/.env"
    echo "[entrypoint] Copied /app/.env -> ${PROJECT_DIR}/.env"
fi

# Default command: python test.py
if [ $# -eq 0 ]; then
    set -- uv run python test.py
fi

echo "[entrypoint] Running: $*"
echo "=========================================="

exec "$@"
