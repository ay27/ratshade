#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${REPO_ROOT}/.env.local"

if [[ -f "${ENV_FILE}" ]]; then
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
fi

REMOTE_HOST="${RATSHADE_REMOTE_HOST:?Set RATSHADE_REMOTE_HOST in .env.local or environment}"
REMOTE_CONTAINER="${RATSHADE_REMOTE_CONTAINER:-ratshade-dev}"
REMOTE_WORKSPACE="${RATSHADE_REMOTE_WORKSPACE:-/workspace/ratshade}"

usage() {
  cat <<'EOF'
Usage:
  scripts/remote_build.sh status                 Show Rattle bootstrap process & log tail
  scripts/remote_build.sh exec <cmd...>          Run command inside remote container in /workspace/ratshade
  scripts/remote_build.sh bazel <bazel args...>  Run bazel inside remote container in /workspace/ratshade
EOF
}

if [[ $# -lt 1 ]]; then
  usage >&2
  exit 1
fi

sub="$1"
shift

case "${sub}" in
  status)
    ssh -o BatchMode=yes "${REMOTE_HOST}" "
      echo '=== CONTAINER ==='
      docker ps --filter name=${REMOTE_CONTAINER} --format '{{.Names}} {{.Status}}'
      echo '=== PROCS ==='
      docker exec ${REMOTE_CONTAINER} ps -ef | grep -E 'bootstrap|cargo|rustc|antt|rattle' | grep -v grep || echo '(none running)'
      echo '=== BOOTSTRAP LOG TAIL ==='
      docker exec ${REMOTE_CONTAINER} tail -n 30 /workspace/logs/bootstrap.log 2>/dev/null || echo '(no log yet)'
    "
    ;;
  bazel)
    ssh -o BatchMode=yes "${REMOTE_HOST}" \
      "docker exec -w '${REMOTE_WORKSPACE}' '${REMOTE_CONTAINER}' bash -lc 'export PATH=/workspace/.cargo/bin:/usr/local/bin:/usr/bin:/bin; export RUSTUP_HOME=/workspace/.rustup CARGO_HOME=/workspace/.cargo XDG_CACHE_HOME=/workspace/.cache HOME=/workspace/.home; bazel $(printf "%q " "$@")'"
    ;;
  exec)
    if [[ $# -lt 1 ]]; then
      usage >&2
      exit 1
    fi
    ssh -o BatchMode=yes "${REMOTE_HOST}" \
      "docker exec -w '${REMOTE_WORKSPACE}' '${REMOTE_CONTAINER}' bash -lc 'export PATH=/workspace/.cargo/bin:/usr/local/bin:/usr/bin:/bin; export RUSTUP_HOME=/workspace/.rustup CARGO_HOME=/workspace/.cargo XDG_CACHE_HOME=/workspace/.cache HOME=/workspace/.home; $(printf "%q " "$@")'"
    ;;
  *)
    usage >&2
    exit 1
    ;;
esac
