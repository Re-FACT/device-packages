#!/usr/bin/env python3
"""Check the iCE40 and ECP5 fabrics by simulation. Needs xrun or iverilog, and Yosys.

    check.py <OpenFPGA tree with build/> <empty work directory> [<family>/<design>...]
             [--size <columns>x<rows> | --size <part>]

Each design of designs/ is synthesized, packed, placed and routed on a small array of each
family, or on the floorplan of a part. The fabric is programmed with its bitstream and
simulated against the source, and then against a changed source, which it has to notice.
"""
import collections
import concurrent.futures
import os
import re
import subprocess
import sys
from pathlib import Path

import fabric
import generate
import synth

HERE = Path(__file__).resolve().parent
spartan7 = fabric.load(HERE.parents[1] / "spartan7/spartan7_routing/check.py")      # its license queue
seq = fabric.load(fabric.SPARTAN6 / "check_seq.py")
designs = fabric.load(fabric.SPARTAN6 / "check_synth_package.py")
seq.simulate = spartan7.with_license(seq.simulate)
seq.g, seq.LUT, seq.LUT_OUTPUTS = fabric.g, "lut4", ("out",)
designs.DESIGN_DIR = HERE / "designs"

# design -> (least number of cells, by the end of their name; a change that the check has to see)
DESIGNS = {
    "logic4": ({}, ("^a[4:0]", "|a[4:0]")),
    "seq": ({"_FF": 20}, ("if (rs[0]) q[6] <= 0; else", "")),
    "arith": ({"_CARRY": 50, "_FF": 22}, ("a + b + c", "a + b")),
    "ram": ({"_RAM|_EBR": 4}, ("if (we) m2[", "m2[")),
    "ram_ports": ({"_EBR": 2}, ("if (rs) qb <= 0; else qb", "qb")),
}
ONLY = {"ram_ports": "ecp5"}        # the block RAM of iCE40 has one port each way
# the smallest arrays with a block RAM: a column of it in iCE40, a row in ECP5
RAM_SIZE = {"ice40": "LLBLLLx8", "ecp5": "13xLLBLLL"}


def check(family, name, openfpga, work, size):
    size = size or (RAM_SIZE[family] if name.startswith("ram") else "6x6")
    work.mkdir(parents=True)
    os.chdir(work)
    generate.build(family, openfpga, work, size=size, quiet=True)
    text = synth.synthesize(family, [HERE / f"designs/{name}.v"], name, work)
    top = text.split(".end")[0]
    used = collections.Counter(re.findall(r"^\.(?:subckt (\S+)|names)", top, re.M))
    for cell, least in DESIGNS[name][0].items():
        found = sum(n for c, n in used.items() if c.endswith(tuple(cell.split("|"))))
        assert found >= least, f"{found} {cell}, wanted {least}: {dict(used)}"
    print("inferred: " + ", ".join(f"{n} {c or 'LUT4'}" for c, n in sorted(used.items())))
    inputs, outputs = (re.search(rf"^\.{kind} (.*)$", top, re.M)[1].split() for kind in ("inputs", "outputs"))
    seq.run_openfpga(openfpga, f"{name}.eblif")
    if "clk" not in inputs:         # the test bench times everything by it
        inputs.insert(0, "clk")
    inputs.sort(key=lambda p: p != "clk")
    Path("ref.v").write_text(designs.reference(name, inputs, outputs))
    seq.check_fabric(openfpga, inputs, outputs, f"ref_{name}", (*DESIGNS[name][1], "a changed design"))


def main(argv):
    size = ""
    if "--size" in argv:
        at = argv.index("--size")
        size = argv[at + 1]
        del argv[at:at + 2]
    if "--only" in argv:
        at = argv.index("--only")
        openfpga, work = (Path(a).resolve() for a in argv[:at])
        check(*argv[at + 1].split("/"), openfpga, work / argv[at + 1], size)
        return 0

    def one(name):
        done = subprocess.run([sys.executable, "-B", __file__, *argv[:2], "--size", size, "--only", name],
                              capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    names, failed = argv[2:] or [f"{f}/{d}" for f in generate.FAMILIES for d in DESIGNS if ONLY.get(d, f) == f], []
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        for name, (code, text) in zip(names, pool.map(one, names)):
            print(f"{name}: {'ok' if not code else 'FAILED'}", flush=True)
            failed += [name] if code else []
            shown = text[-2500:].splitlines() if code else [t for t in text.splitlines() if t.startswith(("inferred:", "fabric:"))]
            print("".join(f"  {line}\n" for line in shown), end="")
    print(f"{len(names) - len(failed)} of {len(names)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
