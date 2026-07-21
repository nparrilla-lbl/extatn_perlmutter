import xacc
xacc.Initialize()

src = """
__qpu__ void test(qbit q){
  H(q[0]);
  CZ(q[0], q[1]);
  Measure(q[0]);
  Measure(q[1]);
}
"""

for v in ["exatn-pmps", "exatn-dm"]:
    print("Testing:", v)
    qpu = xacc.getAccelerator("tnqvm", {"tnqvm-visitor": v, "shots": 100})
    q = xacc.qalloc(2)
    ir = xacc.getCompiler("xasm").compile(src, qpu)
    f = ir.getComposite("test")
    qpu.execute(q, f)
    print(v, q.getMeasurementCounts())

xacc.Finalize()
