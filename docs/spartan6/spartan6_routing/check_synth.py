#!/usr/bin/env python3
"""Prove the Yosys mapping of synth.py: synth_test.v through synth.py, VPR and
OpenFPGA, with the programmed fabric simulated against the source Verilog.

Usage: check_synth.py <interconnect index.html> <int.json> <OpenFPGA tree with
                      build/> <empty work directory>
"""
import collections
import importlib.util
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


seq, synth = load("check_seq"), load("synth")
DESIGN = HERE / "synth_test.v"
TOP = "synth_test"


def reference(inputs, outputs):
    """The source design behind the one-bit port names of the netlist."""
    ports = [f"input {n}" for n in inputs] + [f"output {n}_o" for n in outputs]
    buses = collections.defaultdict(dict)
    for name, suffix in [(n, "") for n in inputs] + [(n, "_o") for n in outputs]:
        match = re.fullmatch(r"(\w+?)_(\d+)_", name)
        base, index = (match[1], int(match[2])) if match else (name, None)
        buses[base][index] = name + suffix
    connect = []
    for base, bit in buses.items():
        value = bit[None] if None in bit else "{" + ", ".join(bit[i] for i in sorted(bit, reverse=True)) + "}"
        connect.append(f".{base}({value})")
    Path("ref.v").write_text("`default_nettype wire\n`timescale 1ns/1ps\n"
                             f"module ref_synth({', '.join(ports)});\n  {TOP} u({', '.join(connect)});\nendmodule\n"
                             + DESIGN.read_text())


if __name__ == "__main__":
    index_html, int_json, openfpga, work = (Path(a).resolve() for a in sys.argv[1:5])
    seq.g.generate(index_html, int_json, openfpga, work, seq.SIZE)
    os.chdir(work)
    netlist = synth.synthesize([DESIGN], TOP, "synth.blif")
    used = collections.Counter(model for model, _ in netlist.subckts)
    print("mapped: " + ", ".join(f"{n} {name}" for name, n in sorted(used.items())) + f", {len(netlist.luts)} LUT")
    print("added for the slice wiring: " + ", ".join(f"{n} {name}" for name, n in netlist.added.items()))
    assert used["CARRY1"] and used["MUXF7"] and used["MUXF8"], used
    # clock first, as check_fabric expects
    inputs = sorted(netlist.inputs, key=lambda n: n != "clk")
    reference(inputs, netlist.outputs)
    seq.run_openfpga(openfpga, "synth.blif")
    seq.check_fabric(openfpga, inputs, netlist.outputs, "ref_synth",
                     ("assign sum = a + b + ci;", "assign sum = a + b;", "a reference adder without its carry input"))
