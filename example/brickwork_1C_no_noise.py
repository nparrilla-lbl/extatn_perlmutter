#!/usr/bin/env python3
"""
Brickwork magic-circuit benchmark on TNQVM (exatn-dm / exatn-pmps), NO NOISE.

- Same circuit style as your original script:
  * n qubits
  * initial H layer
  * per-cycle random single-qubit Clifford sequences
  * brickwork CZ pattern with alternating offset
  * random T-like magic layer via Rz(pi/4)
  * explicit I on idle qubits
  * final measurement on all qubits

- For each backend visitor:
  * executes exact noiseless simulation
  * extracts full density matrix
  * converts diagonal to probability vector
  * saves results and timing
"""

import time
import json
import random
import numpy as np
from pathlib import Path

import xacc

# =========================
# Config
# =========================
RESULTS_DIR = Path("results")
RESULTS_DIR.mkdir(exist_ok=True)

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

N_QUBITS = 20
N_CYCLES = 1
TOTAL_MAGIC_GATES = 20
MAGIC_PER_CYCLE = TOTAL_MAGIC_GATES // N_CYCLES

# Keep both to mirror your original flow:
#VISITORS_TO_RUN = ["exatn-dm", "exatn-pmps"]
VISITORS_TO_RUN = ["exatn-pmps"]

# =========================
# Circuit generation
# =========================
CLIFFORD_SEQUENCES = [
    ["H"], ["X"], ["Y"], ["Z"], ["S"], ["H", "S"], ["S", "H"],
    ["H", "S", "H"], ["S", "S"], ["X", "S"], ["Y", "S"], ["Z", "S"],
    ["H", "X"], ["H", "Y"], ["H", "Z"], ["H", "S", "S"],
]

def random_clifford_seq():
    return random.choice(CLIFFORD_SEQUENCES)

def generate_brickwork_circuit(n_qubits=N_QUBITS, n_cycles=N_CYCLES, magic_per_cycle=MAGIC_PER_CYCLE):
    lines = ["__qpu__ void brickwork(qbit q) {"]
    gate_names_used = set()
    two_qubit_pairs = set()

    # Initial layer
    for i in range(n_qubits):
        lines.append(f"    H(q[{i}]);")
        gate_names_used.add("H")

    # Cycles
    for cyc in range(n_cycles):
        # Random 1Q Clifford-ish layer
        for i in range(n_qubits):
            for g in random_clifford_seq():
                lines.append(f"    {g}(q[{i}]);")
                gate_names_used.add(g)

        # Brickwork CZ
        offset = cyc % 2
        pairs = [(i, i + 1) for i in range(offset, n_qubits - 1, 2)]
        for (c, t) in pairs:
            lines.append(f"    CZ(q[{c}],q[{t}]);")
            two_qubit_pairs.add((c, t))

        # Magic gates + explicit idle
        magic_qubits = random.sample(range(n_qubits), min(magic_per_cycle, n_qubits))
        idle_qubits = [q for q in range(n_qubits) if q not in magic_qubits]

        for i in magic_qubits:
            lines.append(f"    Rz(q[{i}], {np.pi/4});")
            gate_names_used.add("Rz")

        for i in idle_qubits:
            lines.append(f"    I(q[{i}]);")
            gate_names_used.add("I")

    # Final measurements
    #for i in range(n_qubits):
    #    lines.append(f"    Measure(q[{i}]);")

    lines.append("}")
    return "\n".join(lines), gate_names_used, two_qubit_pairs


# =========================
# Helpers
# =========================
def density_matrix_diag_to_prob_vector(dm_flat, n_qubits):
    dim = 2 ** n_qubits
    dm = np.array([complex(re, im) for re, im in dm_flat]).reshape(dim, dim)
    probs = np.real(np.diag(dm))
    # numerical cleanup:
    probs[probs < 0] = 0.0
    s = probs.sum()
    if s > 0:
        probs /= s
    return probs


# =========================
# Backend run
# =========================
def run_backend_noiseless(visitor, xasm_src, n_qubits, shots=4096):
    xasm = xacc.getCompiler("xasm")
    qpu = xacc.getAccelerator("tnqvm", {"tnqvm-visitor": visitor}) # , "shots": shots})
    q = xacc.qalloc(n_qubits)

    ir = xasm.compile(xasm_src, qpu)
    program = ir.getComposite("brickwork")

    t0 = time.perf_counter()
    qpu.execute(q, program)
    duration = time.perf_counter() - t0

    #counts = q.getMeasurementCounts()
    #probs = np.zeros(2**n_qubits)
    #total = sum(counts.values())
    #for b, c in counts.items():
    #    probs[int(b, 2)] = c / total if total else 0.0

    return {
        "backend": visitor,
        "duration_sec": duration,
        "n_qubits": n_qubits,
        #"shots": shots,
        #"raw_counts": counts,
        #"probabilities": probs,
    }

# =========================
# Main
# =========================
def main():
    xacc.Initialize()

    print("=" * 70)
    print(f"Generating NOISELESS brickwork circuit (n={N_QUBITS}, cycles={N_CYCLES}, magic_gates={TOTAL_MAGIC_GATES})")
    print("=" * 70)

    xasm_src, gate_names_used, two_qubit_pairs = generate_brickwork_circuit()
    print(f"[circuit] gates used: {gate_names_used}")
    print(f"[circuit] two-qubit pairs: {sorted(two_qubit_pairs)}")

    all_results = {}
    results_file = RESULTS_DIR / "benchmark_noiseless_results.json"
    if results_file.exists():
        all_results = json.loads(results_file.read_text())

    for visitor in VISITORS_TO_RUN:
        print(f"\n--- Running noiseless {visitor} ---")
        try:
            result = run_backend_noiseless(visitor, xasm_src, N_QUBITS)
            print(f"[{visitor}] duration = {result['duration_sec']:.2f}s")

            #raw_file = RESULTS_DIR / f"{visitor}_noiseless_raw.npz"
            #np.savez(raw_file, probabilities=result["probabilities"])
            #print(f"[save] Raw probabilities -> {raw_file}")

            #summary = {k: v for k, v in result.items() if k != "probabilities"}
            summary = dict(result)
            all_results[visitor] = summary
            results_file.write_text(json.dumps(all_results, indent=2))

        except Exception as e:
            print(f"[{visitor}] FAILED with Python exception: {e}")
            all_results[visitor] = {"status": "failed", "error": str(e)}
            results_file.write_text(json.dumps(all_results, indent=2))

    print(f"\n[save] Final results written to {results_file}")
    xacc.Finalize()


if __name__ == "__main__":
    main()
