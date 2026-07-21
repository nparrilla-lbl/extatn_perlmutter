#!/usr/bin/env python3
"""
Brickwork magic-circuit benchmark on TNQVM (exatn-pmps / exatn-dm),
using the OFFICIAL XACC noise-model generator classes.

NOISE MODEL DESIGN NOTE:
-------------------------
exatn-dm's internal SVD-based tensor decomposition has a hard-coded
index-volume limit that gets exceeded whenever a genuine 4x4 (joint
2-qubit) Kraus channel is applied on a circuit this size (n=10,
8 cycles).

FIX: rather than registering a single 4x4 joint Kraus channel on a
2-qubit gate, we exploit the `noise_qubits` field supported by
JsonNoiseModel (TNQVM's NoiseModel.hpp / JSON noise-model plugin):
each `ChannelKrausOp` inside a `GateNoise` entry can carry its own
`noise_qubits` list, which may be a STRICT SUBSET of the gate's own
`register_location`. The C++ parser sizes each channel's matrix
against its OWN `noise_qubits` count (not the gate's), so declaring
two single-qubit-sized (2x2) `ChannelKrausOp`s -- each scoped via
`noise_qubits` to just one physical qubit -- inside ONE `GateNoise`
entry keyed to the full 2-qubit gate (register_location=[c, t],
matching the real gate-lookup key "CZ_c_t") gives us:

  - Correct gate-key binding (matches gate.bits() lookup in
    JsonNoiseModel::getNoiseChannels, so the noise actually fires).
  - Every individual Kraus matrix stays 2x2, avoiding exatn-dm's
    4x4 SVD-folding code path.
  - Physically equivalent to a product-form 2-qubit depolarizing
    channel (kron(A, I) + kron(I, B) applied independently), matching
    the pattern shown in TNQVM's own noise-model notebook.
"""

import time
import json
import random
import numpy as np
from pathlib import Path

import xacc

RESULTS_DIR = Path("results")
RESULTS_DIR.mkdir(exist_ok=True)

SEED = 42
random.seed(SEED)
np.random.seed(SEED)


# =========================================================================
# 0. OFFICIAL XACC noise-model generator classes
#    (from TNQVM's noise-model-generation notebook)
# =========================================================================
class XaccJSONEncoder(json.JSONEncoder):
    """
    JSON encoder for NumPy arrays and complex numbers.
    Encodes:
        complex numbers z as lists [z.real, z.imag]
        numpy.ndarrays as nested lists.
    """
    def default(self, obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, complex):
            return [obj.real, obj.imag]
        if hasattr(obj, "to_dict"):
            return obj.to_dict()
        return super().default(obj)


def clean_nones(value):
    """Recursively remove all None values from dicts/lists."""
    if isinstance(value, list):
        return [clean_nones(x) for x in value if x is not None]
    elif isinstance(value, dict):
        return {key: clean_nones(val) for key, val in value.items() if val is not None}
    else:
        return value


def json_serialize(obj):
    return json.loads(json.dumps(clean_nones(obj), cls=XaccJSONEncoder))


class ChannelKrausOp:
    """
    Represents a noise channel in terms of Kraus operators.
    Args:
        matrix: list of Kraus ops (square matrices) representing a
                noise channel. Must satisfy the CPTP condition.
        noise_qubits (List[String]): qubits that this operator acts on.
                If None, applies on the full set of gate qubits
                (register_location of the enclosing GateNoise).
    """
    def __init__(self, matrix, noise_qubits=None):
        self.matrix = matrix
        self.noise_qubits = noise_qubits

    def to_dict(self):
        kraus = {
            "matrix": list(self.matrix),
            "noise_qubits": self.noise_qubits,
        }
        return json_serialize(kraus)


class GateNoise:
    """
    Represents noise ops (as a list of Kraus operators) associated
    with a quantum gate.
    Args:
        name (string): gate name
        register_location (List[String]): gate qubits (register labels)
        noise_kraus_ops (List[ChannelKrausOp]): list of noise channels
    """
    def __init__(self, name, register_location, noise_kraus_ops):
        self.name = name
        self.register_location = register_location
        self.noise_kraus_ops = noise_kraus_ops

    def to_dict(self):
        gate_noise = {
            "gate_name": self.name,
            "register_location": self.register_location,
            "noise_channels": self.noise_kraus_ops,
        }
        return json_serialize(gate_noise)


class ReadoutError:
    """
    Represents the error in measuring qubits, via
    prob_meas0_prep1 (P(0|1)) and prob_meas1_prep0 (P(1|0)).
    Args:
        register_location (String): qubit label
        prob_meas0_prep1: Prob(0|1)
        prob_meas1_prep0: Prob(1|0)
    """
    def __init__(self, register_location, prob_meas0_prep1, prob_meas1_prep0):
        self.register_location = register_location
        self.prob_meas0_prep1 = prob_meas0_prep1
        self.prob_meas1_prep0 = prob_meas1_prep0

    def to_dict(self):
        gate_noise = {
            "register_location": self.register_location,
            "prob_meas0_prep1": self.prob_meas0_prep1,
            "prob_meas1_prep0": self.prob_meas1_prep0,
        }
        return json_serialize(gate_noise)


class NoiseModel:
    """
    Represents a noise model as a list of gate noise specifications.
    Args:
        gate_noise (List[GateNoise]): list of gate noise specs
        bit_order: 'MSB' or 'LSB'
        readout_errors (List[ReadoutError]): list of readout errors
    """
    def __init__(self, gate_noise, bit_order="MSB", readout_errors=None):
        self.gate_noise = gate_noise
        self.bit_order = bit_order
        self.readout_errors = readout_errors

    def to_dict(self):
        noise_model = {
            "gate_noise": self.gate_noise,
            "bit_order": self.bit_order,
            "readout_errors": self.readout_errors,
        }
        return json_serialize(noise_model)


# =========================================================================
# 1. Noise channel primitives (all single-qubit / 2x2 Kraus matrices)
# =========================================================================
sx = np.array([[0, 1], [1, 0]], dtype=complex)
sy = np.array([[0, -1j], [1j, 0]], dtype=complex)
sz = np.array([[1, 0], [0, -1]], dtype=complex)
s0 = np.eye(2, dtype=complex)


def depolarizing1q(gamma):
    """Standard single-qubit depolarizing channel, 4 Kraus ops (2x2 each)."""
    return np.array((np.sqrt(1 - gamma) * s0,
                      np.sqrt(gamma / 3.0) * sx,
                      np.sqrt(gamma / 3.0) * sy,
                      np.sqrt(gamma / 3.0) * sz))


def dephasing(gamma):
    """Pure dephasing channel (idle/T2 noise), 2 Kraus ops (2x2 each)."""
    return np.array([
        np.array([[1.0, 0.0], [0.0, np.sqrt(1.0 - gamma)]], dtype=complex),
        np.array([[0.0, 0.0], [0.0, np.sqrt(gamma)]], dtype=complex),
    ])


# =========================================================================
# 2. Brickwork circuit generator (n=10, 8 cycles, 80 magic gates)
# =========================================================================
N_QUBITS = 10
N_CYCLES = 8
TOTAL_MAGIC_GATES = 80
MAGIC_PER_CYCLE = TOTAL_MAGIC_GATES // N_CYCLES
SHOTS = 4096

CLIFFORD_SEQUENCES = [
    ["H"], ["X"], ["Y"], ["Z"], ["S"], ["H", "S"], ["S", "H"],
    ["H", "S", "H"], ["S", "S"], ["X", "S"], ["Y", "S"], ["Z", "S"],
    ["H", "X"], ["H", "Y"], ["H", "Z"], ["H", "S", "S"],
]


def random_clifford_seq():
    return random.choice(CLIFFORD_SEQUENCES)


def generate_brickwork_circuit(n_qubits=N_QUBITS, n_cycles=N_CYCLES,
                                magic_per_cycle=MAGIC_PER_CYCLE):
    lines = ["__qpu__ void brickwork(qbit q) {"]
    gate_names_used = set()
    two_qubit_pairs = set()

    for i in range(n_qubits):
        lines.append(f"    H(q[{i}]);")
        gate_names_used.add("H")

    for cyc in range(n_cycles):
        for i in range(n_qubits):
            for g in random_clifford_seq():
                lines.append(f"    {g}(q[{i}]);")
                gate_names_used.add(g)

        offset = cyc % 2
        pairs = [(i, i + 1) for i in range(offset, n_qubits - 1, 2)]
        for (c, t) in pairs:
            lines.append(f"    CZ(q[{c}],q[{t}]);")
            two_qubit_pairs.add((c, t))

        magic_qubits = random.sample(range(n_qubits), min(magic_per_cycle, n_qubits))
        idle_qubits = [q for q in range(n_qubits) if q not in magic_qubits]

        for i in magic_qubits:
            lines.append(f"    Rz(q[{i}], {np.pi/4});")
            gate_names_used.add("Rz")

        for i in idle_qubits:
            lines.append(f"    I(q[{i}]);")
            gate_names_used.add("I")

    for i in range(n_qubits):
        lines.append(f"    Measure(q[{i}]);")

    lines.append("}")
    return "\n".join(lines), gate_names_used, two_qubit_pairs


# =========================================================================
# 3. Build the full noise model
#
#    2-qubit CZ noise: ONE GateNoise entry keyed to the full gate
#    (register_location = [control, target], matching the real
#    gate-lookup key "CZ_c_t" built by JsonNoiseModel::getNoiseChannels
#    from gate.bits()), containing TWO single-qubit-sized (2x2) Kraus
#    channels, each scoped to one physical qubit via `noise_qubits`.
#    This avoids exatn-dm's 4x4 joint-channel SVD-folding path while
#    still correctly binding to the 2-qubit CZ instruction.
# =========================================================================
def build_full_noise_model(gate_names_used, two_qubit_pairs, n_qubits,
                            p1=0.005, p2=0.01, idle_gamma=0.002, ro_err=0.01,
                            bit_order="MSB"):
    gate_noise_list = []

    # single-qubit depolarizing on every native 1Q gate used
    for g in gate_names_used:
        if g == "I":
            continue
        for q in range(n_qubits):
            gate_noise_list.append(
                GateNoise(g, [str(q)], [ChannelKrausOp(depolarizing1q(p1))])
            )

    # idle dephasing tagged on the "I" gate
    for q in range(n_qubits):
        gate_noise_list.append(
            GateNoise("I", [str(q)], [ChannelKrausOp(dephasing(idle_gamma))])
        )

    # 2-qubit CZ gate noise: per-qubit-scoped 2x2 channels via noise_qubits
    for (c, t) in two_qubit_pairs:
        gate_noise_list.append(
            GateNoise("CZ", [str(c), str(t)], [
                ChannelKrausOp(depolarizing1q(p2), noise_qubits=[str(c)]),
                ChannelKrausOp(depolarizing1q(p2), noise_qubits=[str(t)]),
            ])
        )

    readout_list = [ReadoutError(str(q), ro_err, ro_err) for q in range(n_qubits)]

    model = NoiseModel(gate_noise_list, bit_order, readout_list)
    return json.dumps(model.to_dict())


# =========================================================================
# 4. Metrics
# =========================================================================
def tvd_from_probs(p, q):
    return 0.5 * float(np.sum(np.abs(p - q)))


def counts_to_prob_vector(counts, n_qubits):
    vec = np.zeros(2 ** n_qubits)
    total = sum(counts.values())
    for bitstr, c in counts.items():
        idx = int(bitstr, 2)
        vec[idx] = c / total
    return vec


def density_matrix_diag_to_prob_vector(dm_flat, n_qubits):
    dim = 2 ** n_qubits
    dm = np.array([complex(re, im) for re, im in dm_flat]).reshape(dim, dim)
    return np.real(np.diag(dm))


# =========================================================================
# 5. Run one backend (visitor) end-to-end: ideal + noisy + TVD + timing
# =========================================================================
def run_backend(visitor, xasm_src, noise_json, n_qubits, shots):
    xasm = xacc.getCompiler("xasm")

    # --- exact noiseless reference ---
    qpu_ideal = xacc.getAccelerator("tnqvm", {"tnqvm-visitor": visitor})
    q_ideal = xacc.qalloc(n_qubits)
    ir_ideal = xasm.compile(xasm_src, qpu_ideal)
    program_ideal = ir_ideal.getComposite("brickwork")

    t0 = time.perf_counter()
    qpu_ideal.execute(q_ideal, program_ideal)
    t_ideal = time.perf_counter() - t0

    dm_flat = q_ideal["density_matrix"]
    exact_probs = density_matrix_diag_to_prob_vector(dm_flat, n_qubits)

    # --- noisy run ---
    noise_model = xacc.getNoiseModel("json", {"noise-model": noise_json})
    qpu_noisy = xacc.getAccelerator(
        "tnqvm",
        {"tnqvm-visitor": visitor, "noise-model": noise_model, "shots": shots},
    )
    q_noisy = xacc.qalloc(n_qubits)
    ir_noisy = xasm.compile(xasm_src, qpu_noisy)
    program_noisy = ir_noisy.getComposite("brickwork")

    t0 = time.perf_counter()
    qpu_noisy.execute(q_noisy, program_noisy)
    t_noisy = time.perf_counter() - t0

    counts = q_noisy.getMeasurementCounts()
    noisy_probs = counts_to_prob_vector(counts, n_qubits)

    tvd_value = tvd_from_probs(noisy_probs, exact_probs)

    return {
        "backend": visitor,
        "tvd": tvd_value,
        "duration_sec": t_noisy,
        "ideal_duration_sec": t_ideal,
        "shots": shots,
        "exact_probs": exact_probs,
        "noisy_probs": noisy_probs,
        "raw_counts": counts,
    }


# =========================================================================
# MAIN
# =========================================================================
def main():
    xacc.Initialize()

    print("=" * 70)
    print(f"Generating brickwork circuit "
          f"(n={N_QUBITS}, cycles={N_CYCLES}, magic_gates={TOTAL_MAGIC_GATES})")
    print("=" * 70)
    xasm_src, gate_names_used, two_qubit_pairs = generate_brickwork_circuit()
    print(f"[circuit] gates used: {gate_names_used}")
    print(f"[circuit] two-qubit pairs: {sorted(two_qubit_pairs)}")

    noise_json = build_full_noise_model(gate_names_used, two_qubit_pairs, N_QUBITS)
    print(f"[noise] noise model JSON built ({len(noise_json)} chars)")
    print("[noise] 2-qubit CZ noise: per-qubit-scoped 2x2 Kraus channels "
          "via 'noise_qubits', keyed to full CZ gate register_location "
          "(avoids exatn-dm's 4x4 joint-channel SVD limit)")

    all_results = {}
    results_file = RESULTS_DIR / "benchmark_results.json"
    if results_file.exists():
        all_results = json.loads(results_file.read_text())

    visitors_to_run = ["exatn-pmps"]
    #visitors_to_run = ["exatn-dm", "exatn-pmps"]

    for visitor in visitors_to_run:
        print(f"\n--- Running {visitor} ---")
        try:
            result = run_backend(visitor, xasm_src, noise_json, N_QUBITS, SHOTS)
            result["n_qubits"] = N_QUBITS
            result["n_cycles"] = N_CYCLES
            result["total_magic_gates"] = TOTAL_MAGIC_GATES
            result["two_q_channel"] = "per_qubit_scoped_noise_qubits"

            print(f"[{visitor}] TVD = {result['tvd']:.4f}, "
                  f"duration = {result['duration_sec']:.2f}s "
                  f"(ideal ref took {result['ideal_duration_sec']:.2f}s)")

            raw_file = RESULTS_DIR / f"{visitor}_raw.npz"
            np.savez(raw_file,
                      exact_probs=result["exact_probs"],
                      noisy_probs=result["noisy_probs"])
            print(f"[save] Raw distributions -> {raw_file}")

            summary = {k: v for k, v in result.items()
                       if k not in ("exact_probs", "noisy_probs")}
            all_results[visitor] = summary

            # Save incrementally after each backend in case a later one crashes
            results_file.write_text(json.dumps(all_results, indent=2))

        except Exception as e:
            print(f"[{visitor}] FAILED with Python exception: {e}")
            all_results[visitor] = {"status": "failed", "error": str(e)}
            results_file.write_text(json.dumps(all_results, indent=2))

    print(f"\n[save] Final results written to {results_file}")
    xacc.Finalize()


if __name__ == "__main__":
    main()
