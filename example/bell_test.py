# examples/bell_test.py — single-process sanity check of the tnqvm/exatn visitor
import xacc

qpu = xacc.getAccelerator('tnqvm', {'tnqvm-visitor': 'exatn'})

xacc.qasm('''
.compiler xasm
.circuit bell
.qbit q
H(q[0]);
CX(q[0], q[1]);
Measure(q[0]);
Measure(q[1]);
''')
program = xacc.getCompiled('bell')
buffer = xacc.qalloc(2)
qpu.execute(buffer, program)
buffer.print()