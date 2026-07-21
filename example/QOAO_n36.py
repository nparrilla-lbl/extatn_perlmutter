#!/usr/bin/env python3
# Runtime-only 1D QAOA (p=1) on 36 qubits for TNQVM exatn-pmps

import time
import xacc


N_QUBITS = 36
P = 1
BETA = 0.2
GAMMA = 0.6
VISITOR = "exatn-pmps"

def qaoa_1d_xasm(n, p=1, beta=0.2, gamma=0.6):
    lines = ["__qpu__ void qaoa1d(qbit q) {"]

    # |+>^n
    for i in range(n):
        lines.append(f"    H(q[{i}]);")

    # p layers
    for _ in range(p):
        # Cost unitary for MaxCut on 1D chain:
        # exp(-i gamma * Z_i Z_{i+1}) via CNOT-Rz-CNOT
        for i in range(n - 1):
            lines.append(f"    CNOT(q[{i}], q[{i+1}]);")
            lines.append(f"    Rz(q[{i+1}], {2.0 * gamma:.18f});")
            lines.append(f"    CNOT(q[{i}], q[{i+1}]);")

        # Mixer unitary exp(-i beta * X_i) == Rx(2*beta)
        for i in range(n):
            lines.append(f"    Rx(q[{i}], {2.0 * beta:.18f});")

    # No measurements: runtime-only benchmark
    lines.append("}")
    return "\n".join(lines)

def main():
    xacc.Initialize()
    try:
        src = qaoa_1d_xasm(N_QUBITS, p=P, beta=BETA, gamma=GAMMA)
        qpu = xacc.getAccelerator("tnqvm", {"tnqvm-visitor": VISITOR})
        q = xacc.qalloc(N_QUBITS)

        ir = xacc.getCompiler("xasm").compile(src, qpu)
        prog = ir.getComposite("qaoa1d")

        t0 = time.perf_counter()
        qpu.execute(q, prog)
        dt = time.perf_counter() - t0

        print(f"QAOA-1D runtime: n={N_QUBITS}, p={P}, visitor={VISITOR}, time={dt:.3f}s")
    finally:
        xacc.Finalize()

if __name__ == "__main__":
    main()
