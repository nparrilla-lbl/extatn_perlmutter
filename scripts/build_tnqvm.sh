#!/usr/bin/env bash
# scripts/build_tnqvm.sh <config-file>

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib/common.sh"
load_config "${1:?Usage: build_tnqvm.sh <config-file>}"


REPO_DIR="$SRC_ROOT/tnqvm"
BUILD_DIR="$REPO_DIR/build"
MARKER="$INSTALL_ROOT/tnqvm.built"
XACC_PLUGIN_DIR="$INSTALL_ROOT/xacc/plugins"

clone_or_update "https://github.com/ORNL-QCI/tnqvm.git" "$REPO_DIR" 0

if already_built "$MARKER"; then
    if find "$XACC_PLUGIN_DIR" -maxdepth 1 -type f -name 'libtnqvm*' 2>/dev/null | grep -q .; then
        exit 0
    fi
    warn "TNQVM marker exists, but no TNQVM plugin was found in $XACC_PLUGIN_DIR. Rebuilding."
fi

mkdir -p "$BUILD_DIR" "$XACC_PLUGIN_DIR"
cd "$BUILD_DIR"

cmake .. \
    -DCMAKE_C_COMPILER="$CC" \
    -DCMAKE_CXX_COMPILER="$CXX" \
    -DCMAKE_INSTALL_PREFIX="$INSTALL_ROOT/xacc" \
    -DXACC_DIR="$INSTALL_ROOT/xacc" \
    -DEXATN_DIR="$INSTALL_ROOT/exatn" \
    -DTNQVM_BUILD_EXATN=FALSE \
    -DTNQVM_BUILD_TESTS=OFF \
    -DExaTN_DIR="$INSTALL_ROOT/exatn"  \
 "${CMAKE_EXTRA_ARGS[@]}"

make -j"$(nproc)" install

if ! find "$XACC_PLUGIN_DIR" -maxdepth 1 -type f -name 'libtnqvm*' 2>/dev/null | grep -q .; then
    die "TNQVM plugin install did not produce a libtnqvm library in $XACC_PLUGIN_DIR"
fi

mark_built "$MARKER"
log "TNQVM plugin installed into $XACC_PLUGIN_DIR"#!/usr/bin/env bash
#####
