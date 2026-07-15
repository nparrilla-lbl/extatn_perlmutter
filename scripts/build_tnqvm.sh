#!/usr/bin/env bash
# scripts/build_tnqvm.sh <config-file>

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib/common.sh"
load_config "${1:?Usage: build_tnqvm.sh <config-file>}"

REPO_DIR="$SRC_ROOT/tnqvm"
BUILD_DIR="$REPO_DIR/build"
MARKER="$INSTALL_ROOT/tnqvm.built"   # TNQVM installs plugin into xacc's plugin dir, no separate prefix

clone_or_update "https://github.com/ORNL-QCI/tnqvm.git" "$REPO_DIR" 0

if already_built "$MARKER"; then exit 0; fi

mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"

cmake .. \
    -DCMAKE_C_COMPILER="$CC" \
    -DCMAKE_CXX_COMPILER="$CXX" \
    -DXACC_DIR="$INSTALL_ROOT/xacc" \
    -DEXATN_DIR="$INSTALL_ROOT/exatn" \
    -DTNQVM_BUILD_TESTS=OFF \
    "${CMAKE_EXTRA_ARGS[@]}"

make -j"$(nproc)" install
mark_built "$MARKER"
log "TNQVM plugin installed into $INSTALL_ROOT/xacc/plugins"