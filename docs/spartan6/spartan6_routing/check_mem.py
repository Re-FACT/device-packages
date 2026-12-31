#!/usr/bin/env python3
"""Prove the SLICEM LUTs work: distributed RAM, shift registers and plain logic,
through VPR and OpenFPGA, with the programmed fabric simulated against
behavioural memories.

Usage: check_mem.py <interconnect index.html> <int.json> <OpenFPGA tree with
                    build/> <empty work directory> [--mixed]

A design has to follow the hardware:
- the write address wa of every RAM in a slice is the same, as are we (or ce);
- RAM and shift registers start at zero.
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

# how many of each primitive
COUNT = {"RAM64X1": 6, "RAM32X2": 5, "SRL32": 5, "SRL16X2": 5}
LUTS = 60


def bus(name, width):
    return "{" + ", ".join(f"{name}{i}" for i in reversed(range(width))) + "}"


def make_design():
    rng = random.Random(3)
    address = [f"a{i}" for i in range(12)]
    write = [f"w{i}" for i in range(6)]
    data = [f"d{i}" for i in range(4)]
    enables = ["we0", "we1"]
    blif, verilog, outputs = [], [], []

    def output(name):
        outputs.append(name)
        verilog.append(f"  assign {name}_o = {name};\n")
        return name

    def subckt(model, pins):
        blif.append(f".subckt {model} " + " ".join(f"{p}={n}" for p, n in pins) + "\n")

    def pins(port, nets):
        return [(f"{port}[{i}]", net) for i, net in enumerate(nets)]

    def pick(pool, n):
        return rng.sample(pool, n)

    for n in range(COUNT["RAM64X1"]):
        a, d, we, q = pick(address, 6), rng.choice(data), rng.choice(enables), f"r64_{n}"
        subckt("RAM64X1", pins("a", a) + pins("wa", write) + [("d", d), ("we", we), ("clk", "clk"), ("o", q)])
        read = "{" + ", ".join(reversed(a)) + "}"
        verilog.append(f"  reg [63:0] m_{q} = 0;\n  wire {q} = m_{q}[{read}];\n"
                       f"  always @(posedge clk) if ({we}) m_{q}[{bus('w', 6)}] <= {d};\n")
        output(q)
    for n in range(COUNT["RAM32X2"]):
        a, we = pick(address, 5), rng.choice(enables)
        d, q = pick(data, 2), [f"r32_{n}_{i}" for i in range(2)]
        subckt("RAM32X2", pins("a", a) + pins("wa", write[:5])
               + [("d1", d[0]), ("d2", d[1]), ("we", we), ("clk", "clk"), ("o1", q[0]), ("o2", q[1])])
        read = "{" + ", ".join(reversed(a)) + "}"
        for name, bit in zip(q, d):
            verilog.append(f"  reg [31:0] m_{name} = 0;\n  wire {name} = m_{name}[{read}];\n"
                           f"  always @(posedge clk) if ({we}) m_{name}[{bus('w', 5)}] <= {bit};\n")
            output(name)
    for n in range(COUNT["SRL32"]):
        a, d, ce, q = pick(address, 5), rng.choice(data), rng.choice(enables), f"s32_{n}"
        subckt("SRL32", pins("a", a) + [("d", d), ("ce", ce), ("clk", "clk"), ("q", q), ("q31", f"{q}_end")])
        verilog.append(f"  reg [31:0] m_{q} = 0;\n  wire {q} = m_{q}[{{{', '.join(reversed(a))}}}];\n"
                       f"  wire {q}_end = m_{q}[31];\n  always @(posedge clk) if ({ce}) m_{q} <= {{m_{q}[30:0], {d}}};\n")
        output(q)
        output(f"{q}_end")
    for n in range(COUNT["SRL16X2"]):
        a, ce = pick(address, 4), rng.choice(enables)
        d, q = pick(data, 2), [f"s16_{n}_{i}" for i in range(2)]
        subckt("SRL16X2", pins("a", a) + [("d1", d[0]), ("d2", d[1]), ("ce", ce), ("clk", "clk"),
                                           ("q1", q[0]), ("q2", q[1])])
        for name, bit in zip(q, d):
            verilog.append(f"  reg [15:0] m_{name} = 0;\n  wire {name} = m_{name}[{{{', '.join(reversed(a))}}}];\n"
                           f"  always @(posedge clk) if ({ce}) m_{name} <= {{m_{name}[14:0], {bit}}};\n")
            output(name)
    # shift registers chained end to end, as one long one
    for n, length in enumerate((2, 3)):
        d, ce, a = data[n], enables[n], pick(address, 5)
        for stage in range(length):
            q = f"chain{n}_{stage}"
            subckt("SRL32", pins("a", a) + [("d", d), ("ce", ce), ("clk", "clk"), ("q", q), ("q31", f"{q}_end")])
            verilog.append(f"  reg [31:0] m_{q} = 0;\n  wire {q} = m_{q}[{{{', '.join(reversed(a))}}}];\n"
                           f"  wire {q}_end = m_{q}[31];\n"
                           f"  always @(posedge clk) if ({ce}) m_{q} <= {{m_{q}[30:0], {d}}};\n")
            output(q)
            d = f"{q}_end"
        output(d)
    # memory outputs into flip-flops
    for n, source in enumerate(("r64_0", "r32_0_0", "r32_0_1", "s32_0", "s16_0_0", "s16_0_1", "chain0_1", "r64_1")):
        subckt("FD", [("d", source), ("clk", "clk"), ("q", f"ff{n}")])
        verilog.append(f"  reg ff{n} = 0;\n  always @(posedge clk) ff{n} <= {source};\n")
        output(f"ff{n}")
    # logic of 5 and 6 inputs, so the same LUTs are used as LUT6 and as two LUT5
    for n in range(LUTS):
        inputs = pick(address + data, 6 if n % 3 == 0 else 5)
        rows = 1 << len(inputs)
        table = rng.getrandbits(rows)
        cover = "".join(f"{row:0{len(inputs)}b} 1\n" for row in range(rows) if table >> row & 1)
        blif.append(f".names {' '.join(inputs)} f{n}\n{cover}")
        verilog.append(f"  wire [{rows - 1}:0] t{n} = {rows}'h{table:x};\n  wire f{n} = t{n}[{{{', '.join(inputs)}}}];\n")
        output(f"f{n}")

    inputs = ["clk"] + address + write + data + enables
    boxes = ""
    for name, (_, ins, outs) in g.slices.MEMORY.items():
        def ports(found):
            return " ".join(p if n == 1 else " ".join(f"{p}[{i}]" for i in range(n)) for p, n, *_ in found)
        boxes += f".model {name}\n.inputs {ports(ins)} clk\n.outputs {ports(outs)}\n.blackbox\n.end\n"
    boxes += ".model FD\n.inputs d clk\n.outputs q\n.blackbox\n.end\n"
    Path("mem.blif").write_text(f".model mem\n.inputs {' '.join(inputs)}\n.outputs {' '.join(outputs)}\n"
                                + "".join(blif) + ".end\n" + boxes)
    ports = [f"input {n}" for n in inputs] + [f"output {n}_o" for n in outputs]
    Path("ref.v").write_text("`default_nettype wire\n`timescale 1ns/1ps\n"
                             f"module ref_mem({', '.join(ports)});\n" + "".join(verilog) + "endmodule\n")
    return inputs, outputs


if __name__ == "__main__":
    index_html, int_json, openfpga, work = (Path(a).resolve() for a in sys.argv[1:5])
    g.generate(index_html, int_json, openfpga, work, seq.SIZE, slicem="--mixed" not in sys.argv,
               mixed="--mixed" in sys.argv)
    os.chdir(work)
    inputs, outputs = make_design()
    seq.run_openfpga(openfpga, "mem.blif")
    used = collections.Counter(re.findall(r'<block name="(?!open)[^"]*" instance="(ram64x1|ram32x2|srl32|srl16x2)\[0\]"',
                                          Path("mem.net").read_text()))
    print("packed: " + ", ".join(f"{n} {name}" for name, n in sorted(used.items())))
    assert used == {**{name.lower(): n for name, n in COUNT.items()}, "srl32": COUNT["SRL32"] + 5}, used
    seq.check_fabric(openfpga, inputs, outputs, "ref_mem",
                     ("if (we0) m_", "if (we1) m_", "a reference memory with the wrong write enable"))
