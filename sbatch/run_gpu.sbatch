#!/bin/bash
#SBATCH -A nstaff
#SBATCH -C gpu
#SBATCH -q debug
#SBATCH -N 2
#SBATCH --ntasks-per-node=1
#SBATCH --gpus-per-node=1
#SBATCH --gpus-per-task=1
#SBATCH --gpu-bind=single:1
#SBATCH -c 16
#SBATCH -t 00:30:00
#SBATCH -J tnqvm-exatn-gpu

# Submit from repo root: sbatch sbatch/run_gpu.sbatch
REPO_ROOT="$SLURM_SUBMIT_DIR"
CONFIG="$REPO_ROOT/config/perlmutter-gpu.env"

source "$REPO_ROOT/scripts/lib/common.sh"
load_config "$CONFIG"

export PYTHONPATH="$INSTALL_ROOT/xacc:${PYTHONPATH:-}"
export LD_LIBRARY_PATH="$INSTALL_ROOT/xacc/lib:$INSTALL_ROOT/exatn/lib:${LD_LIBRARY_PATH:-}"

export LIBGOMP_PATH=$(find /opt/cray/pe/gcc -iname "libgomp.so.1" 2>/dev/null | head -1)
#export LD_PRELOAD="$LIBGOMP_PATH"
export LD_LIBRARY_PATH="$(dirname $LIBGOMP_PATH):$LD_LIBRARY_PATH"

#N_QUBITS="${N_QUBITS:-10}"

srunsrun --mpi=pmix python3 "$REPO_ROOT/example/brickwork_1C_no_noise.py" #--n-qubits "$N_QUBITS"
