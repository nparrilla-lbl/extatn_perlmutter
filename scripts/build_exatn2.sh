#!/usr/bin/env bash
# scripts/build_exatn.sh <config-file>
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib/common.sh"
load_config "${1:?Usage: build_exatn.sh <config-file>}"

# -----------------------------
# Modules: clean GNU + CUDA path
# -----------------------------
module purge || true
module load PrgEnv-gnu
module load gcc-native
module load cmake
module load cudatoolkit/12.2
module load craype-accel-nvidia80
module load python

export CRAYPE_LINK_TYPE=dynamic

# Optional: if your config defines these, keep them; else sane defaults
: "${GPU_CUDA:=CUDA}"
: "${CUDA_ARCH_BIN:=80}"
: "${MPI_ROOT_DIR:=/opt/cray/pe/mpich/9.0.1/ofi/gnu/12.3}"

# Keep GCC-native libstdc++ first to avoid GLIBCXX mismatch at runtime/install
export LD_LIBRARY_PATH="$(dirname "$(g++ -print-file-name=libstdc++.so.6)"):${LD_LIBRARY_PATH:-}"

echo "[build_exatn] CC=${CC:-cc}"
echo "[build_exatn] CXX=${CXX:-CC}"
echo "[build_exatn] FC=${FC:-ftn}"
echo "[build_exatn] MPI_ROOT_DIR=${MPI_ROOT_DIR}"
echo "[build_exatn] GPU_CUDA=${GPU_CUDA}, CUDA_ARCH_BIN=${CUDA_ARCH_BIN}"
echo "[build_exatn] INSTALL_ROOT=${INSTALL_ROOT}"

REPO_DIR="$SRC_ROOT/exatn"
BUILD_DIR="$REPO_DIR/build"
MARKER="$INSTALL_ROOT/exatn/.built"

clone_or_update "https://github.com/ORNL-QCI/exatn.git" "$REPO_DIR"

if already_built "$MARKER"; then
  log "ExaTN already built at $INSTALL_ROOT/exatn (marker found)."
  exit 0
fi

mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"

# Clean stale cache when changing toolchains/modules
rm -f CMakeCache.txt

export MKLROOT=/opt/intel/oneapi/mkl/2023.2.0

CMAKE_ARGS=(
  -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_C_COMPILER="${CC:-cc}"
  -DCMAKE_CXX_COMPILER="${CXX:-CC}"
  -DCMAKE_Fortran_COMPILER="${FC:-ftn}"
  -DCMAKE_INSTALL_PREFIX="$INSTALL_ROOT/exatn"
  -DMPI_LIB=MPICH
  -DMPI_ROOT_DIR=/opt/cray/pe/mpich/9.0.1/ofi/gnu/12.3
  -DGPU_CUDA="$GPU_CUDA"
  -DCUDA_ARCH_BIN="$CUDA_ARCH_BIN"

  -DMPI_ROOT_DIR="$MPI_ROOT_DIR"

  -DBLAS_LIB=MKL \
  -DBLAS_PATH=$MKLROOT/lib/intel64 \
  -DPATH_INTEL_ROOT=/opt/intel/oneapi

  -DCMAKE_DISABLE_FIND_PACKAGE_Python=TRUE

  # Keep warnings from breaking build in some Cray envs
  -DCMAKE_CXX_FLAGS="-Wno-error=deprecated-declarations -Wno-error=maybe-uninitialized"
)

echo "[build_exatn] cmake .. ${CMAKE_ARGS[*]} ${CMAKE_EXTRA_ARGS:-}"
cmake .. "${CMAKE_ARGS[@]}" ${CMAKE_EXTRA_ARGS:-}

echo "[build_exatn] building..."
cmake --build . -j"$(nproc)"

echo "[build_exatn] installing..."
cmake --install .

mark_built "$MARKER"
log "ExaTN installed to $INSTALL_ROOT/exatn"

# Quick ABI sanity check:
echo "[build_exatn] libstdc++ used by g++:"
g++ -print-file-name=libstdc++.so.6 || true
strings "$(g++ -print-file-name=libstdc++.so.6)" | grep -E "GLIBCXX_3.4.29|GLIBCXX_3.4.32" || true
