# examples/ghz_distributed.py — larger circuit meant to be run under srun across nodes/GPUs
import argparse
import xacc

parser = argparse.ArgumentParser()
parser.add_argument("--n-qubits", type=int, default=24)
parser.add_argument("--buffer-gb", type=int, default=2)
args = parser.parse_args()

xacc.set_verbose(True)

qpu = xacc.getAccelerator('tnqvm', {
    'tnqvm-visitor': 'exatn',
    'exatn-buffer-size-gb': args.buffer_gb
})

xacc.qasm(f'''
.compiler xasm
.circuit ghz
.qbit q
H(q[0]);
for (int i = 0; i < {args.n_qubits - 1}; i++) {{
  CX(q[i], q[i+1]);
}}
Measure(q[0]);
Measure(q[{args.n_qubits - 1}]);
''')
program = xacc.getCompiled('ghz')

buffer = xacc.qalloc(args.n_qubits)
qpu.execute(buffer, program)
buffer.print()