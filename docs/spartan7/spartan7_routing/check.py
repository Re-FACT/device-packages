#!/usr/bin/env python3
"""Check the Spartan-7 fabric by simulation. Needs xrun or iverilog.

    check.py <OpenFPGA tree with build/> <empty work directory> [<name>...] [--synth]

  cell   s7_cell.v against a behavioural model of each storage primitive
  seq    a design with every storage primitive, on a programmed fabric
  <name> each slice netlist of docs/spartan6/spartan6_routing/references, on a
         programmed fabric against its Verilog model
  <name> each block RAM and DSP netlist of references/, likewise; without a fabric
         they are checked by check_references.py
  holes_ram, holes_dsp  one netlist of each block, on an array with an area without logic
  <name>.v  each design that holds no primitive, synthesized with the script of the
         package, on a programmed fabric against its source
Every fabric check is repeated with a broken model, which it has to notice.
--synth stops the designs after synthesis and leaves out the rest.
"""
import collections
import concurrent.futures
import fcntl
import importlib.util
import itertools
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("s7_generate", HERE / "generate.py")
s7 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s7)
references = s7.load(s7.SPARTAN6 / "check_references.py")
# the same check on the block RAM and DSP netlists
hard = s7.load(s7.SPARTAN6 / "check_references.py")
hard.DESIGNS, hard.NETLISTS = s7.load(HERE / "check_references.py").DESIGNS, HERE / "references"

synthesis = s7.load(s7.SPARTAN6 / "check_synth_package.py")
PACKAGE = HERE.parents[2] / "Xilinx/Spartan7/s7_xc7s15"      # for its synthesis files

JOBS = 12       # each needs 2 GB; the simulations among them wait for a license
COLUMNS, ROWS = "LMBDML", 5       # a site of block RAM and one of DSP
TALL = 10                       # for two sites, and for the pads of a wide netlist
PADS = 150
HOLES = {"holes_ram": "ram36_x9", "holes_dsp": "dsp_mac"}
FF_COLUMNS = "LMLMMLMLM"        # seq needs room for its many control sets
NETLISTS = [name for name in references.DESIGNS if references.netlist(name).suffix == ".blif"]

# design -> as in check_synth_package.py
OWN = {
    "init": ({"FDRE_INIT1": 2, "FDSE_INIT0": 2, "FDC_INIT1": 2, "FDPE_INIT0": 2, "FD_INIT1_1": 1},
             ("if (rs) q_s0 <= 3;", "if (rs) q_s0 <= 0;")),
    "chains": ({"CARRY1": 52}, ("total + {a, b}", "total + {b, a}")),
    "bram_wide": ({"RAMB36": 1}, ("if (rs) q <= 0;", "if (0) q <= 0;")),
    "bram_asym": ({"RAMB18": 1}, ("if (we) mem", "mem")),
    "dsp_mult25": ({"DSP48E1": 1}, ("m <= a2 * b2", "m <= a1 * b2")),
    "dsp_preadd25": ({"DSP48E1": 1}, ("a1 + d1", "a1 - d1")),
    "dsp_simd": ({"DSP48E1": 1}, ("a1 + b1", "a1 - b1")),
    "dsp_clockless": ({"DSP48E1": 1, "RAMB18": 1, "CARRY1": 12}, ("a * b", "a * a")),
    "dsp_filter": ({"DSP48E1": 5}, ("p2 <= p1 +", "p2 <= p0 +")),
}
# of the Spartan-6 designs with block RAM or DSP: what they become here
HARD = {"bram_sp": {"RAMB18": 1}, "bram_small": {"RAMB18": 1}, "bram_bytes": {"RAMB18": 1}, "bram_tdp": {"RAMB18": 1},
        "bram_narrow": {"RAMB18": 2}, "dsp_mult": {"DSP48E1": 1}, "dsp_wide": {"DSP48E1": 1}, "dsp_mac": {"DSP48E1": 1},
        "dsp_preadd": {"DSP48E1": 1}, "dsp_fir": {"DSP48E1": 2}, "dsp_bcas": {"DSP48E1": 2}}
for name, least in HARD.items():
    synthesis.DESIGNS[name] = (least, synthesis.DESIGNS[name][1])
synthesis.DESIGNS.update(OWN)
# the pre-adder is on the wider operand here, which dsp_preadd is not made for
synthesis.NO_CARRY = {"dsp_mac", "dsp_fir", "dsp_bcas", "dsp_mult25", "dsp_preadd25", "dsp_simd", "dsp_filter"}
synthesis.MEMORIES.update({"bram_wide": {"mem": 512}, "bram_asym": {"mem": 512}, "dsp_clockless": {"mem": 512}})
DESIGNS = ["slice_logic", "lutram", "lutram_deep", "srl", *HARD, *OWN]


def with_license(simulate):
    """Few simulations at a time, over all the processes of this script, and patience when
    other users hold the licenses."""
    def run(*arguments):
        for attempt in range(120):        # half an hour
            for slot in itertools.cycle(range(references.LICENSES)):
                with open(Path(tempfile.gettempdir()) / f"s7_check_{os.getuid()}_{slot}", "w") as lock:
                    try:
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        time.sleep(0.5)
                        continue
                    try:
                        return simulate(*arguments)
                    except subprocess.CalledProcessError as error:
                        if "NOLICN" not in (error.stdout or ""):
                            raise
                break
            time.sleep(15)
        raise RuntimeError("no simulator license")
    return run


def sequential():
    seq = s7.load(s7.SPARTAN6 / "check_seq.py")
    seq.simulate = with_license(seq.simulate)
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
    if name in HOLES:           # one site of block RAM and of DSP, both above the hole
        name, holes = HOLES[name], ((1, 3, 0, 4),)
        s7.generate(openfpga, work, COLUMNS, TALL, quiet=True, holes=holes)
        hard.check_netlist(name, openfpga, seq)
        return
    columns, rows = (FF_COLUMNS, 8) if name == "seq" else (COLUMNS, ROWS)
    if name in hard.DESIGNS and (sum(map(len, hard.ports(name))) > PADS or hard.DESIGNS[name][0].get("dsp48e1", 1) > 1):
        rows = TALL
    s7.generate(openfpga, work, columns, rows, quiet=True)
    if name != "seq":
        (hard if name in hard.DESIGNS else references).check_netlist(name, openfpga, seq)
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
    rows = 15 if name == "dsp_filter" else TALL if len(inputs + outputs) > PADS else ROWS
    s7.generate(openfpga, work, *((FF_COLUMNS, 8) if name == "chains" else (COLUMNS, rows)), quiet=True)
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

    names = argv[2:] or ([] if synth_only else ["cell", "seq", *NETLISTS, *hard.DESIGNS, *HOLES]) + [f"{d}.v" for d in DESIGNS]
    argv, failed = argv[:2], []
    with concurrent.futures.ThreadPoolExecutor(JOBS) as pool:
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
