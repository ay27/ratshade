#!/bin/sh
set -eu

# Installer for ratshade prebuilt release binaries (currently x86_64-linux).

DEFAULT_REPO="ay27/ratshade"
ASSET_NAME="ratshade-linux-x86_64"
CHECKSUMS_NAME="SHA256SUMS.txt"

VERSION="latest"
INSTALL_DIR=""
DIR_SET=0
REPO="$DEFAULT_REPO"
TMP_DIR=""
STAGING_BIN=""

cleanup() {
    if [ -n "$STAGING_BIN" ] && [ -e "$STAGING_BIN" ]; then
        rm -f "$STAGING_BIN"
    fi
    if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
        rm -rf "$TMP_DIR"
    fi
}

trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

err() {
    printf 'error: %s\n' "$*" >&2
}

usage() {
    cat <<'EOF'
Usage: install.sh [OPTIONS]

Download, verify (SHA-256), and install the ratshade CLI binary from GitHub Releases.

Options:
  --version <vX.Y.Z|latest>  Release tag to install (default: latest)
  --dir <install_dir>        Installation directory (default: /usr/local/bin if writable or root, else ~/.local/bin)
  --repo <owner/repo>        GitHub repository hosting releases (default: ay27/ratshade)
  -h, --help                 Show this help message and exit

Note:
  Prebuilt binaries currently support x86_64-linux only while upstream Rattle
  multi-platform targets are tracked.
EOF
}

require_value() {
    opt="$1"
    if [ "$#" -lt 2 ] || [ -z "$2" ]; then
        err "missing value for ${opt}"
        exit 1
    fi
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --version)
            if [ "$#" -lt 2 ]; then
                err "missing value for --version"
                exit 1
            fi
            VERSION="$2"
            shift 2
            ;;
        --version=*)
            VERSION="${1#--version=}"
            shift
            ;;
        --dir)
            if [ "$#" -lt 2 ]; then
                err "missing value for --dir"
                exit 1
            fi
            INSTALL_DIR="$2"
            DIR_SET=1
            shift 2
            ;;
        --dir=*)
            INSTALL_DIR="${1#--dir=}"
            DIR_SET=1
            shift
            ;;
        --repo)
            if [ "$#" -lt 2 ]; then
                err "missing value for --repo"
                exit 1
            fi
            REPO="$2"
            shift 2
            ;;
        --repo=*)
            REPO="${1#--repo=}"
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        --)
            shift
            if [ "$#" -gt 0 ]; then
                err "unexpected argument: $1"
                exit 1
            fi
            ;;
        -*)
            err "unknown option: $1 (try --help)"
            exit 1
            ;;
        *)
            err "unexpected argument: $1 (try --help)"
            exit 1
            ;;
    esac
done

require_value "--version" "$VERSION"
require_value "--repo" "$REPO"
case "$REPO" in
    */*)
        case "$REPO" in
            *[[:space:]]*|/*|*/)
                err "invalid --repo '${REPO}': expected owner/repo"
                exit 1
                ;;
        esac
        ;;
    *)
        err "invalid --repo '${REPO}': expected owner/repo"
        exit 1
        ;;
esac

if [ "$DIR_SET" -eq 1 ]; then
    require_value "--dir" "$INSTALL_DIR"
fi

OS="$(uname -s)"
ARCH="$(uname -m)"

case "$OS" in
    Linux) ;;
    *)
        err "unsupported platform: ${OS}/${ARCH}. Prebuilt ratshade binaries currently support x86_64-linux only while upstream Rattle multi-platform targets are tracked."
        exit 1
        ;;
esac

case "$ARCH" in
    x86_64|amd64) ;;
    *)
        err "unsupported architecture: ${OS}/${ARCH}. Prebuilt ratshade binaries currently support x86_64-linux only while upstream Rattle multi-platform targets are tracked."
        exit 1
        ;;
esac

if [ "$DIR_SET" -eq 0 ]; then
    if { [ -d /usr/local/bin ] && [ -w /usr/local/bin ]; } || [ "$(id -u)" -eq 0 ]; then
        INSTALL_DIR="/usr/local/bin"
    else
        if [ -z "${HOME:-}" ]; then
            err "HOME is not set; please specify --dir <install_dir>"
            exit 1
        fi
        INSTALL_DIR="${HOME}/.local/bin"
    fi
fi

if command -v curl >/dev/null 2>&1; then
    DOWNLOADER="curl"
elif command -v wget >/dev/null 2>&1; then
    DOWNLOADER="wget"
else
    err "neither curl nor wget is available to download release artifacts"
    exit 1
fi

if command -v sha256sum >/dev/null 2>&1; then
    HASHER="sha256sum"
elif command -v shasum >/dev/null 2>&1; then
    HASHER="shasum"
else
    err "neither sha256sum nor shasum is available to verify SHA-256 checksums"
    exit 1
fi

download() {
    url="$1"
    dest="$2"
    if [ "$DOWNLOADER" = "curl" ]; then
        curl -fsSL -o "$dest" "$url"
    else
        wget -qO "$dest" "$url"
    fi
}

compute_sha256() {
    file="$1"
    if [ "$HASHER" = "sha256sum" ]; then
        sha256sum "$file" | awk '{print $1}'
    else
        shasum -a 256 "$file" | awk '{print $1}'
    fi
}

if [ "$VERSION" = "latest" ]; then
    BASE_URL="https://github.com/${REPO}/releases/latest/download"
else
    BASE_URL="https://github.com/${REPO}/releases/download/${VERSION}"
fi

BIN_URL="${BASE_URL}/${ASSET_NAME}"
SUMS_URL="${BASE_URL}/${CHECKSUMS_NAME}"

TMP_DIR="$(mktemp -d 2>/dev/null || mktemp -d -t ratshade_install)"

printf 'Downloading %s (%s)...\n' "$ASSET_NAME" "$VERSION"
if ! download "$BIN_URL" "${TMP_DIR}/${ASSET_NAME}"; then
    err "failed to download ${BIN_URL}"
    exit 1
fi

if ! download "$SUMS_URL" "${TMP_DIR}/${CHECKSUMS_NAME}"; then
    err "failed to download ${SUMS_URL}"
    exit 1
fi

EXPECTED_SHA="$(awk -v asset="$ASSET_NAME" '
    {
        sub(/\r$/, "")
        name = $2
        if (name == asset || name == "*" asset || name == "./" asset) {
            print $1
            exit
        }
    }
' "${TMP_DIR}/${CHECKSUMS_NAME}" | LC_ALL=C tr 'A-F' 'a-f')"

case "$EXPECTED_SHA" in
    ""|*[!0-9a-f]*)
        err "could not find a valid SHA-256 checksum for ${ASSET_NAME} in ${CHECKSUMS_NAME}"
        exit 1
        ;;
esac

if [ "${#EXPECTED_SHA}" -ne 64 ]; then
    err "invalid SHA-256 length for ${ASSET_NAME} in ${CHECKSUMS_NAME}"
    exit 1
fi

ACTUAL_SHA="$(compute_sha256 "${TMP_DIR}/${ASSET_NAME}" | LC_ALL=C tr 'A-F' 'a-f')"
if [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
    err "SHA-256 mismatch for ${ASSET_NAME}: expected ${EXPECTED_SHA}, got ${ACTUAL_SHA}"
    exit 1
fi

mkdir -p "$INSTALL_DIR"
STAGING_BIN="${INSTALL_DIR}/.ratshade.tmp.$$"
cp "${TMP_DIR}/${ASSET_NAME}" "$STAGING_BIN"
chmod 0755 "$STAGING_BIN"
mv -f "$STAGING_BIN" "${INSTALL_DIR}/ratshade"
STAGING_BIN=""

printf 'Installed ratshade (%s) to %s/ratshade (SHA-256 verified).\n' "$VERSION" "$INSTALL_DIR"
case ":${PATH:-}:" in
    *":${INSTALL_DIR}:"*) ;;
    *)
        printf 'Note: %s is not in PATH. Add it to your shell profile to run `ratshade` directly.\n' "$INSTALL_DIR"
        ;;
esac
