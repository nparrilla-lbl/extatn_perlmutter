#!/usr/bin/env bash
# scripts/lib/common.sh — shared helpers, sourced by every build script

set -euo pipefail

log()   { echo -e "\033[1;34m[tnqvm-stack]\033[0m $*"; }
warn()  { echo -e "\033[1;33m[tnqvm-stack][WARN]\033[0m $*"; }
die()   { echo -e "\033[1;31m[tnqvm-stack][ERROR]\033[0m $*" >&2; exit 1; }

# Load a config/*.env file and export everything it defines
load_config() {
    local cfg="$1"
    [[ -f "$cfg" ]] || die "Config file not found: $cfg"
    # shellcheck disable=SC1090
    source "$cfg"
    export PLATFORM CC CXX FC MPI_LIB MPI_ROOT_DIR BLAS_LIB GPU_CUDA CUDA_ARCH_BIN SRC_ROOT INSTALL_ROOT

    if [[ "${CRAYPE_DYNAMIC:-0}" == "1" ]]; then
        export CRAYPE_LINK_TYPE=dynamic
        log "CRAYPE_LINK_TYPE=dynamic set (required for XACC plugin dlopen on Cray)"
    fi

    if [[ -n "${MODULES:-}" ]] && [[ ${#MODULES[@]} -gt 0 ]]; then
        log "Loading modules: ${MODULES[*]}"
        module purge
        for m in "${MODULES[@]}"; do
            module load "$m"
        done
    fi

    mkdir -p "$SRC_ROOT" "$INSTALL_ROOT"
}

# Clone a repo if it doesn't exist yet, otherwise fetch/pull latest
clone_or_update() {
    local url="$1" dest="$2" recursive="${3:-1}"
    if [[ -d "$dest/.git" ]]; then
        log "Updating existing clone: $dest"
        git -C "$dest" pull --ff-only
        [[ "$recursive" == "1" ]] && git -C "$dest" submodule update --init --recursive
    else
        log "Cloning $url -> $dest"
        if [[ "$recursive" == "1" ]]; then
            git clone --recursive "$url" "$dest"
        else
            git clone "$url" "$dest"
        fi
    fi
    return 0
}

# Skip build if marker file exists, unless FORCE_REBUILD=1
already_built() {
    local marker="$1"
    if [[ -f "$marker" && "${FORCE_REBUILD:-0}" != "1" ]]; then
        log "Already built ($marker exists). Set FORCE_REBUILD=1 to rebuild."
        return 0
    fi
    return 1
}

mark_built() {
    touch "$1"
    log "Marked built: $1"
}
