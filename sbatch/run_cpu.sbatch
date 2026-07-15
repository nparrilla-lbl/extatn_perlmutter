#!/bin/bash
#SBATCH -A __YOUR_PROJECT__
#SBATCH -C cpu
#SBATCH -q regular
#SBATCH -N 2
#SBATCH --ntasks-per-node=8
#SBATCH -t 00:30:00
#SBATCH -J tnqvm-exatn-cpu

REPO_ROOT="$SLURM_SUBMIT_DIR"
CONFIG="$REPO_ROOT/config/perlmutter-cpu.env"

source "$REPO_ROOT/scripts/lib/common.sh"
load_config "$CONFIG"

export PYTHONPATH="$INSTALL_ROOT/xacc:${PYTHONPATH:-}"
export LD_LIBRARY_PATH="$INSTALL_ROOT/xacc/lib:$INSTALL_ROOT/exatn/lib:${LD_LIBRARY_PATH:-}"

N_QUBITS="${N_QUBITS:-24}"

srun --ntasks=$((SLURM_JOB_NUM_NODES * 8)) --ntasks-per-node=8 \
     python3 "$REPO_ROOT/examples/ghz_distributed.py" --n-qubits "$N_QUBITS"