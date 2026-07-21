# examples/ghz_distributed.py — larger circuit meant to be run under srun across nodes/GPUs
import argparse
import time
import csv
import os
from collections import Counter

import xacc

parser = argparse.ArgumentParser()
parser.add_argument("--n-qubits", type=int, default=24)
parser.add_argument("--buffer-gb", type=int, default=2)
parser.add_argument("--shots", type=int, default=1024)
parser.add_argument("--outdir", type=str, default="results")
parser.add_argument("--csv-log", type=str, default="ghz_sweep_results.csv")
args = parser.parse_args()

os.makedirs(args.outdir, exist_ok=True)

xacc.set_verbose(True)

qpu = xacc.getAccelerator('tnqvm', {
    'tnqvm-visitor': 'exatn',
    'exatn-buffer-size-gb': args.buffer_gb,
    'shots': args.shots
})

n = args.n_qubits
measure_lines = "\n".join(f"Measure(q[{i}]);" for i in range(n))

xacc.qasm(f'''
.compiler xasm
.circuit ghz
.qbit q
H(q[0]);
for (int i = 0; i < {n - 1}; i++) {{
  CX(q[i], q[i+1]);
}}
{measure_lines}
''')
program = xacc.getCompiled('ghz')

buffer = xacc.qalloc(n)

start = time.time()
qpu.execute(buffer, program)
elapsed = time.time() - start

print(buffer)

# ---------------------------------------------------------------------------
# Measurement counts (may be empty if this visitor only supports analytic
# expectation values rather than shot-based sampling)
# ---------------------------------------------------------------------------
counts = buffer.getMeasurementCounts()
total = sum(counts.values())

if total == 0:
    print("\n⚠ This ExaTN visitor build only computes analytic expectation "
          "values (no shot-based sampling) — Measurements will always be empty.")
    info = buffer.getInformation()
    print(f"exp-val-z: {info.get('exp-val-z', 'N/A')}")
    fidelity_proxy = None
else:
    print(f"\n{'Bitstring':<{n + 2}}Count   Probability  Histogram")
    for bitstring, count in sorted(counts.items(), key=lambda x: -x[1]):
        prob = count / total
        bar = "█" * int(prob * 50)
        print(f"{bitstring:<{n + 2}}{count:<8}{prob:<12.4f}{bar}")

    ideal_states = {"0" * n, "1" * n}
    correct = sum(c for bs, c in counts.items() if bs in ideal_states)
    fidelity_proxy = correct / total
    print(f"\nGHZ fidelity proxy (fraction in |0...0> or |1...1>): {fidelity_proxy:.4f}")

print(f"Execution time: {elapsed:.3f}s for n_qubits={n}, buffer={args.buffer_gb}GB, shots={args.shots}")

# ---------------------------------------------------------------------------
# Matplotlib histograms (saved to file — headless-safe backend for SLURM)
# Only generated if we actually got measurement counts back.
# ---------------------------------------------------------------------------
if total > 0:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Full bitstring histogram — only readable for small n; cap it to avoid
    # generating an unreadable plot with 2^n possible bars.
    if n <= 10:
        labels = list(counts.keys())
        values = list(counts.values())

        plt.figure(figsize=(max(6, len(labels) * 0.4), 5))
        plt.bar(labels, values, color="steelblue")
        plt.xticks(rotation=90)
        plt.xlabel("Measured bitstring")
        plt.ylabel("Counts")
        plt.title(f"GHZ({n}) measurement distribution ({args.shots} shots)")
        plt.tight_layout()
        bitstring_outfile = os.path.join(args.outdir, f"ghz_{n}q_bitstring_hist.png")
        plt.savefig(bitstring_outfile, dpi=150)
        plt.close()
        print(f"Saved bitstring histogram to {bitstring_outfile}")
    else:
        print(f"Skipping full bitstring histogram (n={n} too large for 2^n bars); "
              f"see Hamming-weight histogram instead.")

    # Hamming-weight histogram — scales fine to large n
    weight_counts = Counter()
    for bs, c in counts.items():
        weight_counts[bs.count('1')] += c

    plt.figure(figsize=(8, 5))
    plt.bar(list(weight_counts.keys()), list(weight_counts.values()), color="darkorange")
    plt.xlabel("Hamming weight (number of 1s)")
    plt.ylabel("Counts")
    plt.title(f"GHZ({n}) Hamming weight distribution ({args.shots} shots)")
    plt.tight_layout()
    weight_outfile = os.path.join(args.outdir, f"ghz_{n}q_weight_hist.png")
    plt.savefig(weight_outfile, dpi=150)
    plt.close()
    print(f"Saved Hamming-weight histogram to {weight_outfile}")
else:
    print("Skipping histograms — no measurement data available from this visitor.")

# ---------------------------------------------------------------------------
# CSV log — append one row per run, useful for scaling sweeps across srun jobs
# ---------------------------------------------------------------------------
csv_path = os.path.join(args.outdir, args.csv_log)
write_header = not os.path.exists(csv_path)
with open(csv_path, "a", newline="") as f:
    writer = csv.writer(f)
    if write_header:
        writer.writerow(["n_qubits", "buffer_gb", "shots", "elapsed_sec", "fidelity_proxy"])
    writer.writerow([
        n, args.buffer_gb, args.shots, f"{elapsed:.4f}",
        f"{fidelity_proxy:.6f}" if fidelity_proxy is not None else "N/A"
    ])

print(f"Logged run to {csv_path}")
