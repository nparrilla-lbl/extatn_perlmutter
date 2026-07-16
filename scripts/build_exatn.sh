#!/usr/bin/env bash
# scripts/build_exatn.sh <config-file>

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib/common.sh"
load_config "${1:?Usage: build_exatn.sh <config-file>}"

module load PrgEnv-gnu
module load gcc-native

export MKLROOT="/opt/intel/oneapi/mkl/2023.2.0"

echo "DEBUG: MKLROOT=${MKLROOT:-UNSET}  GNU_VERSION=${GNU_VERSION:-UNSET}"

REPO_DIR="$SRC_ROOT/exatn"
BUILD_DIR="$REPO_DIR/build"
MARKER="$INSTALL_ROOT/exatn/.built"

clone_or_update "https://github.com/ORNL-QCI/exatn.git" "$REPO_DIR"

sed -i 's|set(BLAS_PATH ${PATH_INTEL_ROOT}/mkl/lib/intel64)|set(BLAS_PATH $ENV{MKLROOT}/lib/intel64)|' "$REPO_DIR/CMakeLists.txt"

if already_built "$MARKER"; then exit 0; fi

mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"

CMAKE_ARGS=(
    -DCMAKE_CXX_FLAGS="-Wno-error=deprecated-declarations -Wno-error=maybe-uninitialized"
    -DCMAKE_C_COMPILER="$CC"
    -DCMAKE_CXX_COMPILER="$CXX"
    -DCMAKE_Fortran_COMPILER="$FC"
    -DCMAKE_BUILD_TYPE=Release
    -DMPI_LIB="$MPI_LIB"
    -DBLAS_LIB=MKL
    -DBLAS_PATH="$MKLROOT/lib/intel64"
    -DPATH_INTEL_ROOT=/opt/intel/oneapi
    -DGPU_CUDA="$GPU_CUDA"
    -DCMAKE_INSTALL_PREFIX="$INSTALL_ROOT/exatn"
    -DMPI_ROOT_DIR="$MPI_ROOT_DIR"
    -DOpenMP_C_FLAGS=-fopenmp
    -DOpenMP_C_LIB_NAMES=gomp
    -DOpenMP_CXX_FLAGS=-fopenmp
    -DOpenMP_CXX_LIB_NAMES=gomp
    -DOpenMP_gomp_LIBRARY="$(cc -print-file-name=libgomp.so)"
    -DCMAKE_DISABLE_FIND_PACKAGE_Python=TRUE
)

if [[ "$GPU_CUDA" == "CUDA" ]]; then
    CMAKE_ARGS+=(-DCUDA_ARCH_BIN="$CUDA_ARCH_BIN")
fi

cmake .. "${CMAKE_ARGS[@]}" "${CMAKE_EXTRA_ARGS[@]}"

make -j"$(nproc)" install
mark_built "$MARKER"
log "ExaTN installed to $INSTALL_ROOT/exatn"
