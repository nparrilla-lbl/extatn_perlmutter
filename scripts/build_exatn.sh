#!/usr/bin/env bash
# scripts/build_exatn.sh <config-file>

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib/common.sh"
load_config "${1:?Usage: build_exatn.sh <config-file>}"

REPO_DIR="$SRC_ROOT/exatn"
BUILD_DIR="$REPO_DIR/build"
MARKER="$INSTALL_ROOT/exatn/.built"

clone_or_update "https://github.com/ORNL-QCI/exatn.git" "$REPO_DIR"

if already_built "$MARKER"; then exit 0; fi

mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"

CMAKE_ARGS=(
    -DCMAKE_C_COMPILER="$CC"
    -DCMAKE_CXX_COMPILER="$CXX"
    -DCMAKE_Fortran_COMPILER="$FC"
    -DCMAKE_BUILD_TYPE=Release
    -DMPI_LIB="$MPI_LIB"
    -DBLAS_LIB="$BLAS_LIB"
    -DGPU_CUDA="$GPU_CUDA"
    -DCMAKE_INSTALL_PREFIX="$INSTALL_ROOT/exatn"
)

if [[ "$GPU_CUDA" == "CUDA" ]]; then
    CMAKE_ARGS+=(-DCUDA_ARCH_BIN="$CUDA_ARCH_BIN")
fi

cmake .. "${CMAKE_ARGS[@]}" "${CMAKE_EXTRA_ARGS[@]}"

make -j"$(nproc)" install
mark_built "$MARKER"
log "ExaTN installed to $INSTALL_ROOT/exatn"