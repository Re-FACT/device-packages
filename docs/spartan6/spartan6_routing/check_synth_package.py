#!/usr/bin/env python3
"""Synthesis of the s6_xc6slx9 package, checked on a programmed fabric.

    check_synth_package.py <package directory> <interconnect index.html> <int.json>
                           <OpenFPGA tree with build/> <empty work directory>

Each design of synth_designs/ holds no primitive: the script of the package has
to infer them. For every one, this fills the script as the flow does, runs Yosys
(on PATH, or $YOSYS), checks what it inferred, then places and routes the
netlist on the small fabric of check_references.py and simulates the programmed
fabric against the design. It needs xrun or iverilog. --only <name> runs one;
--synth stops after synthesis.
"""
import collections
import concurrent.futures
import importlib.util
import json
import os
import re
import shutil
import string
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESIGN_DIR = HERE / "synth_designs"
TYPES = {"yosys_cell_sim": "YOSYS_CELL_SIM_VERILOG", "yosys_bram_rules": "YOSYS_BRAM_MAP_RULES",
         "yosys_adder_map": "YOSYS_ADDER_MAP_VERILOG", "yosys_dsp_map": "YOSYS_DSP_MAP_VERILOG",
         "yosys_ff_map": "YOSYS_FF_MAP_VERILOG", "yosys_bram_map": "YOSYS_BRAM_MAP_VERILOG"}

# name -> (primitives the netlist must hold, at least so many of each,
#          (old, new) that breaks the reference)
DESIGNS = {
    "slice_logic": ({"CARRY1": 16, "MUXF7": 1, "FDR|FDRE": 4, "FDS": 4, "FDC": 4, "FD_1": 1, "LD": 1},
              ("assign sum = a + b + ci;", "assign sum = a + b;")),
    "lutram": ({"RAM64X1": 2, "RAM32X2": 1}, ("if (we) big[wa]", "big[wa]")),
    "lutram_deep": ({"RAM128X1": 2, "RAM256X1": 4, "MUXF8": 1}, ("if (we) m256[a]", "m256[a]")),
    "srl": ({"SRL32": 4}, ("if (ce) sv", "sv")),
    "bram_sp": ({"RAMB16": 1}, ("if (rs) q <= 0;", "if (0) q <= 0;")),
    "bram_small": ({"RAMB8": 1}, ("if (we) mem[wa]", "mem[wa]")),
    "bram_bytes": ({"RAMB16": 1}, ("if (we[i]) mem[at]", "mem[at]")),
    "bram_tdp": ({"RAMB16": 1}, ("if (wea) mem", "mem")),
    "bram_narrow": ({"RAMB16": 2}, ("if (we) m1[a1]", "m1[a1]")),
    "dsp_mult": ({"DSP48A1": 1}, ("assign y = a * b;", "assign y = a * (b ^ 18'sd1);")),
    "dsp_wide": ({"DSP48A1": 2}, ("assign y = a * b;", "assign y = a * (b ^ 18'sd1);")),
    "dsp_mac": ({"DSP48A1": 1}, ("else if (en)", "else if (1)")),
    "dsp_preadd": ({"DSP48A1": 1}, ("d + b", "d - b")),
    "dsp_fir": ({"DSP48A1": 2}, ("y <= s0 + x * k1;", "y <= x * k1;")),
    "dsp_bcas": ({"DSP48A1": 2}, ("y <= s0 + k1 * x;", "y <= k1 * x;")),
}
# designs that must hold nothing built of carry chains, so the hard block took it all
NO_CARRY = {"dsp_mac", "dsp_preadd", "dsp_fir", "dsp_bcas"}
# the reference starts with its memories at 0, as the device does
MEMORIES = {"lutram": {"big": 64, "small_": 32}, "lutram_deep": {"m128": 128, "m256": 256},
            "bram_sp": {"mem": 1024}, "bram_small": {"mem": 512},
            "bram_bytes": {"mem": 512}, "bram_tdp": {"mem": 1024}, "bram_narrow": {"m1": 16384, "m4": 4096}}


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def synthesize(package, name, work):
    """The netlist that the package's script makes of synth_designs/<name>.v."""
    manifest = json.loads((package / "device_package.json").read_text())
    values = {"READ_VERILOG_OPTIONS": "", "YOSYS_DSP_MAP_PARAMETERS": "", "CONSTRAINT_SYNTHESIS": "",
              "LUT_SIZE": str(manifest["device"]["lut_size"]), "TOP_MODULE": name,
              "VERILOG_FILES": str(DESIGN_DIR / f"{name}.v"), "OUTPUT_BLIF": str(work / f"{name}.eblif")}
    for entry in manifest["files"]:
        if entry["type"] in TYPES:
            values[TYPES[entry["type"]]] = str(package / entry["path"])
        if entry["type"] == "yosys_script":
            template = string.Template((package / entry["path"]).read_text())
    (work / "synth.ys").write_text(template.safe_substitute(values))
    yosys = os.environ.get("YOSYS") or shutil.which("yosys")
    done = subprocess.run([yosys, "-q", "-l", str(work / "yosys.log"), str(work / "synth.ys")],
                          capture_output=True, text=True)
    assert done.returncode == 0, f"yosys failed: {done.stderr[-2000:]}"
    text = (work / f"{name}.eblif").read_text()
    top = text.split(".end")[0]
    used = collections.Counter(re.findall(r"^\.subckt (\S+)", top, re.M))
    for cells, least in DESIGNS[name][0].items():
        found = sum(used[c] for c in cells.split("|"))
        assert found >= least, f"{name}: {found} {cells}, wanted {least}: {dict(used)}"
    assert name not in NO_CARRY or not used["CARRY1"], f"{name}: {used['CARRY1']} CARRY1 left outside the DSP"
    print("inferred: " + ", ".join(f"{n} {c}" for c, n in sorted(used.items())))
    ports = [re.search(rf"^\.{kind} (.*)$", top, re.M)[1].split() for kind in ("inputs", "outputs")]
    return ports[0], ports[1]


def reference(name, inputs, outputs):
    """The design behind ports of one bit, named as in the netlist."""
    def buses(ports):
        found = collections.defaultdict(list)
        for port in ports:
            bus = re.fullmatch(r"(.*)_(\d+)_", port)
            found[bus[1] if bus else port].append((int(bus[2]) if bus else 0, port))
        return found

    wires, connections = [], []
    for bus, bits in buses(inputs).items():
        width = max(i for i, _ in bits) + 1
        given = dict(bits)
        wires.append(f"  wire [{width - 1}:0] w_{bus} = {{" + ", ".join(given.get(i, "1'b0") for i in
                                                                  reversed(range(width))) + "};\n")
        connections.append(f".{bus}(w_{bus})")
    for bus, bits in buses(outputs).items():
        width = max(i for i, _ in bits) + 1
        wires.append(f"  wire [{width - 1}:0] w_{bus};\n")
        wires += [f"  assign {port}_o = w_{bus}[{i}];\n" for i, port in bits]
        connections.append(f".{bus}(w_{bus})")
    ports = [f"input {p}" for p in inputs] + [f"output {p}_o" for p in outputs]
    zero = "".join(f"  integer i_{m};\n  initial for (i_{m} = 0; i_{m} < {n}; i_{m} = i_{m} + 1) dut.{m}[i_{m}] = 0;\n"
                   for m, n in MEMORIES.get(name, {}).items())
    return (f"`default_nettype wire\n`timescale 1ns/1ps\nmodule ref_{name}({', '.join(ports)});\n"
            + "".join(wires) + f"  {name} dut({', '.join(connections)});\n" + zero + "endmodule\n"
            + (DESIGN_DIR / f"{name}.v").read_text())


def check(name, package, index_html, int_json, openfpga, work, synth_only):
    work.mkdir(parents=True)
    if not synth_only:
        load("hard").generate(index_html, int_json, openfpga, work, load("check_references").COLUMNS,
                              load("check_references").ROWS)
    inputs, outputs = synthesize(package, name, work)
    if synth_only:
        return
    os.chdir(work)
    check_fabric(name, openfpga, inputs, outputs, load("check_seq"))


def check_fabric(name, openfpga, inputs, outputs, seq):
    """Program the fabric in this directory with <name>.eblif, and simulate it. seq: check_seq."""
    seq.run_openfpga(openfpga, f"{name}.eblif")
    inputs.sort(key=lambda p: p != "clk")
    Path("ref.v").write_text(reference(name, inputs, outputs))
    seq.check_fabric(openfpga, inputs, outputs, f"ref_{name}", (*DESIGNS[name][1], "a changed design"))


def main(argv):
    synth_only = "--synth" in argv
    argv = [a for a in argv if a != "--synth"]
    only = None
    if "--only" in argv:
        at = argv.index("--only")
        only = argv[at + 1]
        del argv[at:at + 2]
    paths = [Path(a).resolve() for a in argv]
    if only:
        check(only, *paths[:4], paths[4] / only, synth_only)
        return 0

    def one(name):
        command = [sys.executable, "-B", __file__, *argv, "--only", name] + (["--synth"] if synth_only else [])
        done = subprocess.run(command, capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    failed = []
    with concurrent.futures.ThreadPoolExecutor(load("check_references").LICENSES) as pool:
        for name, (code, text) in zip(DESIGNS, pool.map(one, DESIGNS)):
            print(f"{name}: {'ok' if not code else 'FAILED'}", flush=True)
            if code:
                failed.append(name)
                print(text[-2500:])
            else:
                print("".join(f"  {line}\n" for line in text.splitlines()
                              if line.startswith(("inferred:", "fabric:"))), end="")
    print(f"{len(DESIGNS) - len(failed)} of {len(DESIGNS)} designs passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
