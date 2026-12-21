#!/usr/bin/env bash
set -euo pipefail

# Download public complex 3D test meshes and generate a 500k-tri binary PLY torus
# into a gitignored fixtures directory (default: bench/fixtures).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUT_DIR="${1:-${REPO_ROOT}/bench/fixtures}"
BASE_URL="https://raw.githubusercontent.com/alecjacobson/common-3d-test-models/master/data"

mkdir -p "${OUT_DIR}"

models=(
  "stanford-bunny.obj"
  "nefertiti.obj"
  "armadillo.obj"
  "xyzrgb_dragon.obj"
)

for name in "${models[@]}"; do
  dest="${OUT_DIR}/${name}"
  if [[ -s "${dest}" ]]; then
    echo "exists: ${dest} ($(stat -c%s "${dest}" 2>/dev/null || stat -f%z "${dest}") bytes)"
  else
    echo "downloading: ${name}"
    curl -fsSL --retry 3 --retry-delay 2 "${BASE_URL}/${name}" -o "${dest}.tmp"
    mv "${dest}.tmp" "${dest}"
    echo "saved: ${dest} ($(stat -c%s "${dest}" 2>/dev/null || stat -f%z "${dest}") bytes)"
  fi
done

torus_dest="${OUT_DIR}/torus_500k.ply"
if [[ -s "${torus_dest}" ]]; then
  echo "exists: ${torus_dest} ($(stat -c%s "${torus_dest}" 2>/dev/null || stat -f%z "${torus_dest}") bytes)"
else
  python3 "${SCRIPT_DIR}/gen_mesh.py" \
    --shape torus \
    --format ply-bin \
    --triangles 500000 \
    --out "${torus_dest}"
fi
