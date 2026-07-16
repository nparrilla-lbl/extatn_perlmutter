#!/usr/bin/env bash
# scripts/build_xacc.sh <config-file>

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib/common.sh"
load_config "${1:?Usage: build_xacc.sh <config-file>}"

REPO_DIR="$SRC_ROOT/xacc"
BUILD_DIR="$REPO_DIR/build"
MARKER="$INSTALL_ROOT/xacc/.built"

clone_or_update "https://github.com/ORNL-QCI/xacc.git" "$REPO_DIR"

if already_built "$MARKER"; then exit 0; fi

mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"

cmake .. \
    -DCMAKE_C_COMPILER="$CC" \
    -DCMAKE_CXX_COMPILER="$CXX" \
    -DCMAKE_INSTALL_PREFIX="$INSTALL_ROOT/xacc" \
    -DXACC_BUILD_TESTS=OFF \
    "${CMAKE_EXTRA_ARGS[@]}"

make -j"$(nproc)" install
mark_built "$MARKER"
log "XACC installed to $INSTALL_ROOT/xacc"
