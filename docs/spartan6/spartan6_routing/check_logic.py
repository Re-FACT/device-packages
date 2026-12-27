#!/usr/bin/env python3
"""Prove the carry chain and the F7/F8 muxes work: a design with adders and wide muxes,
through VPR and OpenFPGA, with the programmed fabric simulated against plain
Verilog arithmetic.

Usage: check_logic.py <interconnect index.html> <int.json> <OpenFPGA tree with
                      build/> <empty work directory> [--slicem | --mixed]

A design has to follow the hardware:
- every MUXF7 input, and every CARRY1 S input, comes from a LUT of its own (at
  most 5 inputs for S);
- a chain links CARRY1 cout to the next ci; co is the carry for other logic;
- a bit gives o or co, not both (one output mux): take the carry out of an adder
  from one more bit, with S = 0;
- the first bit of a chain takes its carry-in on cyinit (the AX pin), not ci.
  DI of that bit shares AX, so it has to come from a LUT.
"""
import collections
import importlib.util
import os
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_seq", HERE / "check_seq.py")
seq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seq)
g = seq.g

# adder widths; more than 4 bits crosses into the block above
ADDERS = (3, 8, 13, 16)
COMPARE = 6
MUXES7, MUXES8 = 8, 6
WIDTH = max(ADDERS)


class Design:
    """A netlist as BLIF and, separately, as Verilog that says what it means."""

    def __init__(self):
        self.blif, self.verilog, self.outputs, self.wires = [], [], [], []
        self.count = 0

    def new(self):
        self.count += 1
        return f"n{self.count}"

    def lut(self, inputs, table):
        """table bit r is the output for input row r, first input most significant."""
        out = self.new()
        rows = 1 << len(inputs)
        cover = "".join(f"{row:0{len(inputs)}b} 1\n" for row in range(rows) if table >> row & 1)
        self.blif.append(f".names {' '.join(inputs)} {out}\n{cover}")
        self.verilog.append(f"  wire [{rows - 1}:0] t_{out} = {rows}'h{table:x};\n"
                            f"  wire {out} = t_{out}[{{{', '.join(inputs)}}}];\n")
        return out

    def output(self, name, expression=None):
        self.outputs.append(name)
        if expression:
            self.verilog.append(f"  assign {name}_o = {expression};\n")

    def register(self, name, data):
        self.blif.append(f".subckt FD d={data} clk=clk q={name}\n")

    def adder(self, index, width, carry_in, registered):
        """sum = a + b + carry_in. carry_in: a signal, or "0" / "1"."""
        start = carry_in
        if carry_in in ("0", "1"):
            start = f"const{index}"
            self.blif.append(f".names {start}\n" + ("1\n" if carry_in == "1" else ""))
        a, b = [f"a{i}" for i in range(width)], [f"b{(i + index) % WIDTH}" for i in range(width)]
        propagate = [self.lut([x, y], 0b0110) for x, y in zip(a, b)]
        total = [f"s{index}_{i}" for i in range(width)]
        # DI through a LUT (O5) or straight from the pad (AX..DX): both paths
        generate = [self.lut([x], 0b10) if i == 0 or index % 2 == 0 else x for i, x in enumerate(a)]
        carry = start
        for i in range(width):
            port = "ci" if i else "cyinit"
            following = self.new()
            self.blif.append(f".subckt CARRY1 {port}={carry} s={propagate[i]} di={generate[i]} "
                             f"o={'d' if registered else ''}{total[i]} cout={following}\n")
            carry = following
        zero = self.new()
        self.blif.append(f".names {zero}\n")
        self.blif.append(f".subckt CARRY1 ci={carry} s={zero} o=cout{index}\n")
        if registered:
            for name in total:
                self.register(name, "d" + name)
        cin = {"0": "1'b0", "1": "1'b1"}.get(carry_in, carry_in)
        operands = (f"{{1'b0, {', '.join(reversed(a))}}} + {{1'b0, {', '.join(reversed(b))}}} + {cin}")
        self.verilog.append(f"  wire [{width}:0] sum{index} = {operands};\n")
        for i, name in enumerate(total):
            self.wire_or_reg(name, f"sum{index}[{i}]", registered)
        self.wire_or_reg(f"cout{index}", f"sum{index}[{width}]", False)

    def compare(self, width):
        """a >= b, the carry of a + ~b + 1: a chain used for its co alone."""
        a, b = [f"a{i}" for i in range(width)], [f"b{i}" for i in range(width)]
        propagate = [self.lut([x, y], 0b1001) for x, y in zip(a, b)]
        generate = [self.lut([x], 0b10) for x in a]
        self.blif.append(".names one\n1\n")
        carry = "one"
        for i in range(width):
            port, following = ("co", "ge") if i + 1 == width else ("cout", self.new())
            self.blif.append(f".subckt CARRY1 {'ci' if i else 'cyinit'}={carry} s={propagate[i]} di={generate[i]} "
                             f"{port}={following}\n")
            carry = following
        self.outputs.append("ge")
        self.verilog.append(f"  assign ge_o = {{{', '.join(reversed(a))}}} >= {{{', '.join(reversed(b))}}};\n")

    def wire_or_reg(self, name, expression, registered):
        self.outputs.append(name)
        if registered:
            self.verilog.append(f"  reg r_{name} = 0;\n  always @(posedge clk) r_{name} <= {expression};\n"
                                f"  assign {name}_o = r_{name};\n")
        else:
            self.verilog.append(f"  assign {name}_o = {expression};\n")

    def mux(self, model, low, high, select):
        out = self.new()
        self.blif.append(f".subckt {model} i0={low} i1={high} s={select} o={out}\n")
        self.verilog.append(f"  wire {out} = {select} ? {high} : {low};\n")
        return out


def make_design():
    rng = random.Random(2)
    design = Design()
    data = [f"a{i}" for i in range(WIDTH)] + [f"b{i}" for i in range(WIDTH)]
    selects = [f"c{i}" for i in range(6)]

    def lut6():
        return design.lut(rng.sample(data, 6), rng.getrandbits(64))

    for index, width in enumerate(ADDERS):
        # carry-in: a signal, the two constants, and a registered adder
        design.adder(index, width, ("c0", "0", "1", "c1")[index], registered=index >= 2)
    design.compare(COMPARE)
    wide = []
    for _ in range(MUXES7):
        wide.append(design.mux("MUXF7", lut6(), lut6(), rng.choice(selects)))
    for _ in range(MUXES8):
        low = design.mux("MUXF7", lut6(), lut6(), rng.choice(selects))
        high = design.mux("MUXF7", lut6(), lut6(), rng.choice(selects))
        wide.append(design.mux("MUXF8", low, high, rng.choice(selects)))
    for i, source in enumerate(wide):
        if i % 2:
            design.register(f"w{i}", source)
            design.wire_or_reg(f"w{i}", source, True)
        else:
            design.blif.append(f".names {source} w{i}\n1 1\n")
            design.wire_or_reg(f"w{i}", source, False)

    inputs = ["clk"] + data + selects
    boxes = ""
    for name, ins, outs in (("FD", ["d", "clk"], ["q"]), ("MUXF7", ["i0", "i1", "s"], ["o"]),
                            ("MUXF8", ["i0", "i1", "s"], ["o"]),
                            ("CARRY1", ["ci", "cyinit", "s", "di"], ["o", "co", "cout"])):
        boxes += f".model {name}\n.inputs {' '.join(ins)}\n.outputs {' '.join(outs)}\n.blackbox\n.end\n"
    Path("logic.blif").write_text(f".model logic\n.inputs {' '.join(inputs)}\n.outputs {' '.join(design.outputs)}\n"
                                  + "".join(design.blif) + ".end\n" + boxes)
    ports = [f"input {n}" for n in inputs] + [f"output {n}_o" for n in design.outputs]
    Path("ref.v").write_text("`default_nettype wire\n`timescale 1ns/1ps\n"
                             f"module ref_logic({', '.join(ports)});\n" + "".join(design.verilog) + "endmodule\n")
    return inputs, design.outputs


def coverage():
    """Which carry and mux positions the packer used."""
    packed = Path("logic.net").read_text()
    return collections.Counter(re.findall(r'<block name="(?!open)[^"]*" instance="(carry|f7a|f7b|f8)\[\d\]"', packed))


if __name__ == "__main__":
    index_html, int_json, openfpga, work = (Path(a).resolve() for a in sys.argv[1:5])
    g.generate(index_html, int_json, openfpga, work, seq.SIZE, slicem="--slicem" in sys.argv, mixed="--mixed" in sys.argv)
    os.chdir(work)
    inputs, outputs = make_design()
    seq.run_openfpga(openfpga, "logic.blif")
    used = coverage()
    print("packed: " + ", ".join(f"{n} {name}" for name, n in sorted(used.items())))
    assert used["carry"] == sum(w + 1 for w in ADDERS) + COMPARE, used
    assert used["f7a"] + used["f7b"] == MUXES7 + 2 * MUXES8 and used["f8"] == MUXES8, used
    seq.check_fabric(openfpga, inputs, outputs, "ref_logic",
                     ("+ c0;", "+ 1'b0;", "a reference adder without its carry input"))
