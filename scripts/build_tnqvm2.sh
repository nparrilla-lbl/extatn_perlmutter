module purge
module load PrgEnv-gnu gcc-native cmake python cudatoolkit/12.2 craype-accel-nvidia80
export CRAYPE_LINK_TYPE=dynamic

export INSTALL_ROOT=/pscratch/sd/n/nparr1/tnqvm-stack-install
export EXATN_DIR=$INSTALL_ROOT/exatn
export XACC_DIR=$INSTALL_ROOT/xacc

# Ensure correct runtime/libs first:
export LD_LIBRARY_PATH="$EXATN_DIR/lib:$XACC_DIR/lib:$(dirname $(g++ -print-file-name=libstdc++.so.6)):${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$XACC_DIR:${PYTHONPATH:-}"

cd /pscratch/sd/n/nparr1/src/tnqvm-stack/tnqvm
rm -rf build
mkdir build
cd build

cmake .. \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=cc \
  -DCMAKE_CXX_COMPILER=CC \
  -DCMAKE_Fortran_COMPILER=ftn \
  -DCMAKE_INSTALL_PREFIX="$INSTALL_ROOT/tnqvm" \
  -DXACC_DIR="$XACC_DIR" \
  -DEXATN_DIR="$EXATN_DIR" \
  -DBUILD_TESTING=OFF \
  -DTNQVM_BUILD_TESTS=OFF
cmake --build . -j 16
cmake --install .
