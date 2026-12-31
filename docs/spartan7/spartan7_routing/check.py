#!/usr/bin/env python3
"""Check the Spartan-7 fabric by simulation. Needs xrun or iverilog.

    check.py <OpenFPGA tree with build/> <empty work directory> [--only <name>] [--synth]

  cell   s7_cell.v against a behavioural model of each storage primitive
  seq    a design with every storage primitive, on a programmed fabric
  <name> each slice netlist of docs/spartan6/spartan6_routing/references, on a
         programmed fabric against its Verilog model
  <name>.v  each design that holds no primitive, synthesized with the script of the
         package, on a programmed fabric against its source
Every fabric check is repeated with a broken model, which it has to notice.
--synth stops the designs after synthesis and leaves out the rest.
"""
import collections
import concurrent.futures
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("s7_generate", HERE / "generate.py")
s7 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s7)
references = s7.load(s7.SPARTAN6 / "check_references.py")

synthesis = s7.load(s7.SPARTAN6 / "check_synth_package.py")
PACKAGE = HERE.parents[2] / "Xilinx/Spartan7/s7_xc7s15"

COLUMNS, ROWS = "LMBDML", 6
FF_COLUMNS = "LMLMBMLMLM"       # seq needs room for its many control sets
NETLISTS = [name for name in references.DESIGNS if references.netlist(name).suffix == ".blif"]

# design -> as in check_synth_package.py
OWN = {
    "init": ({"FDRE_INIT1": 2, "FDSE_INIT0": 2, "FDC_INIT1": 2, "FDPE_INIT0": 2, "FD_INIT1_1": 1},
             ("if (rs) q_s0 <= 3;", "if (rs) q_s0 <= 0;")),
    "chains": ({"CARRY1": 52}, ("total + {a, b}", "total + {b, a}")),
}
synthesis.DESIGNS.update(OWN)
DESIGNS = ["slice_logic", "lutram", "lutram_deep", "srl", *OWN]


def sequential():
    seq = s7.load(s7.SPARTAN6 / "check_seq.py")
    seq.g, seq.PRIMITIVES, seq.PREFIX, seq.CELL = s7.g, s7.slices.PRIMITIVES, "s7", HERE / "s7_cell.v"
    return seq


def check(name, openfpga, work, synth_only=False):
    work.mkdir(parents=True)
    os.chdir(work)
    seq = sequential()
    if name == "cell":
        seq.check_cell()
        return
    if name.endswith(".v"):
        check_design(name[:-2], openfpga, work, seq, synth_only)
        return
    s7.generate(openfpga, work, *((FF_COLUMNS, 8) if name == "seq" else (COLUMNS, ROWS)), quiet=True)
    if name != "seq":
        references.check_netlist(name, openfpga, seq)
        return
    inputs, outputs = seq.make_design()
    seq.run_openfpga(openfpga)
    used = seq.coverage()
    missing = set(seq.PRIMITIVES) - {mode for _, mode in used}
    assert not missing, f"not packed: {missing}"
    print(f"packed: all {len(seq.PRIMITIVES)} primitives, {sum(n for (e, _), n in used.items() if e == 'ff5')} "
          "of the elements in O5 flip-flops")
    seq.check_fabric(openfpga, inputs, outputs)


def check_design(name, openfpga, work, seq, synth_only):
    if name in OWN:
        synthesis.DESIGN_DIR = HERE / "synth_designs"
    inputs, outputs = synthesis.synthesize(PACKAGE, name, work)
    if synth_only:
        return
    # VPR puts carry chains in columns L only, and chains needs more of those
    s7.generate(openfpga, work, *((FF_COLUMNS, 8) if name == "chains" else (COLUMNS, ROWS)), quiet=True)
    synthesis.check_fabric(name, openfpga, inputs, outputs, seq)
    slices = re.findall(r'instance="(slice[lm]\[\d\])" mode="logic">(.*?)(?=instance="slice|\Z)',
                        Path(f"{name}.net").read_text(), re.S)
    bits = collections.Counter(place for place, text in slices
                               for _ in re.findall(r'name="(?!open)[^"]*" instance="carry\[', text))
    if bits:
        print("packed: carry bits in " + ", ".join(f"{place} {n}" for place, n in sorted(bits.items())))


def main(argv):
    synth_only = "--synth" in argv
    argv = [a for a in argv if a != "--synth"]
    if "--only" in argv:
        at = argv.index("--only")
        openfpga, work = (Path(a).resolve() for a in argv[:at])
        check(argv[at + 1], openfpga, work / argv[at + 1], synth_only)
        return 0

    def one(name):
        done = subprocess.run([sys.executable, "-B", __file__, *argv, "--only", name] + ["--synth"] * synth_only, capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    names, failed = ([] if synth_only else ["cell", "seq", *NETLISTS]) + [f"{d}.v" for d in DESIGNS], []
    with concurrent.futures.ThreadPoolExecutor(references.LICENSES) as pool:
        for name, (code, text) in zip(names, pool.map(one, names)):
            print(f"{name}: {'ok' if not code else 'FAILED'}", flush=True)
            failed += [name] if code else []
            shown = text[-2500:].splitlines() if code else [t for t in text.splitlines()
                                                            if t.startswith(("cell:", "inferred:", "packed:", "fabric:"))]
            print("".join(f"  {line}\n" for line in shown), end="")
    print(f"{len(names) - len(failed)} of {len(names)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
