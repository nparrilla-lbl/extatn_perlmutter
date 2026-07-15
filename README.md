# tnqvm-exatn-hpc

Automated build + run scripts for TNQVM (tensor-network quantum simulator)
with the ExaTN distributed backend, on both local workstations and NERSC
Perlmutter.

## Quick start (local)

    ./scripts/install.sh config/local.env

## Quick start (Perlmutter, GPU)

    salloc -N 1 -C gpu -q interactive -t 01:00:00 -A <project>
    ./scripts/install.sh config/perlmutter-gpu.env

## Quick start (Perlmutter, CPU-only)

    salloc -N 1 -C cpu -q interactive -t 01:00:00 -A <project>
    ./scripts/install.sh config/perlmutter-cpu.env

Builds are idempotent — rerunning `install.sh` skips anything already
built. Force a rebuild of a stage with `FORCE_REBUILD=1`, or wipe
everything with `./scripts/clean.sh <config-file>`.

## Running the distributed example on Perlmutter

    # edit the -A account line in the sbatch script first
    sbatch sbatch/run_gpu.sbatch          # 2 nodes x 4 GPUs = 8 ranks
    sbatch sbatch/run_cpu.sbatch          # CPU-only variant

Override qubit count: `N_QUBITS=28 sbatch sbatch/run_gpu.sbatch`.

## Layout

- `config/*.env` — one file per target platform; edit these, not the scripts.
- `scripts/` — build orchestration (`install.sh` runs xacc -> exatn -> tnqvm).
- `sbatch/` — Slurm batch scripts for Perlmutter, source the matching config.
- `examples/` — minimal (`bell_test.py`) and distributed (`ghz_distributed.py`) circuits.
- `verify/smoke_test.sh` — single-process sanity check run automatically after install.