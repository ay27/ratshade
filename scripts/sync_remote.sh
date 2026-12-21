#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${REPO_ROOT}/.env.local"

if [[ -f "${ENV_FILE}" ]]; then
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
fi

REMOTE_HOST="${RATSHADE_REMOTE_HOST:?Set RATSHADE_REMOTE_HOST in .env.local or environment}"
REMOTE_DIR="${RATSHADE_REMOTE_DIR:?Set RATSHADE_REMOTE_DIR in .env.local or environment}"

ssh -o BatchMode=yes "${REMOTE_HOST}" "mkdir -p '${REMOTE_DIR}'"
rsync -avz --delete \
  --exclude '.git' \
  --exclude 'bazel-*' \
  --exclude '.env.local' \
  --exclude 'bench/fixtures' \
  --exclude 'out' \
  --exclude 'target' \
  --exclude '__pycache__' \
  --exclude '.DS_Store' \
  "${REPO_ROOT}/" "${REMOTE_HOST}:${REMOTE_DIR}/"
