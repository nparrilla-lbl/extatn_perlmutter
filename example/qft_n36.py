#!/usr/bin/env python3
import time
import numpy as np
import xacc

N_QUBITS = 36
VISITOR = "exatn-pmps"   # runtime-only target backend

def qft_xasm(n):
    lines = ["__qpu__ void qft36(qbit q) {"]
    # Standard QFT (no measurements)
    for j in range(n):
        lines.append(f"    H(q[{j}]);")
        for k in range(j + 1, n):
            theta = np.pi / (2 ** (k - j))
            # control = k, target = j
            theta_str = f"{theta:.18f}"   # no scientific notation
            lines.append(f"    CPhase(q[{k}], q[{j}], {theta_str});")
    # Final qubit-reversal swaps
    for i in range(n // 2):
        lines.append(f"    Swap(q[{i}], q[{n-1-i}]);")
    lines.append("}")
    return "\n".join(lines)

def main():
    xacc.Initialize()
    try:
        src = qft_xasm(N_QUBITS)
        qpu = xacc.getAccelerator("tnqvm", {"tnqvm-visitor": VISITOR})
        q = xacc.qalloc(N_QUBITS)

        ir = xacc.getCompiler("xasm").compile(src, qpu)
        prog = ir.getComposite("qft36")

        t0 = time.perf_counter()
        qpu.execute(q, prog)
        dt = time.perf_counter() - t0

        print(f"QFT-{N_QUBITS} runtime ({VISITOR}, no measurement): {dt:.3f} s")
    finally:
        xacc.Finalize()

if __name__ == "__main__":
    main()
