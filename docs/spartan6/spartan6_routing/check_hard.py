#!/usr/bin/env python3
"""Check the RAMB16 and DSP48A1 cell models against the check models of their
netlists, without any fabric: each .eblif becomes a Verilog netlist of the
cells, simulated with iverilog next to references/<name>.v.

Usage: check_hard.py <empty work directory> [netlist name...]
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NETLISTS = HERE / "references"
HALF_CYCLES = 1500
CELLS = {"RAMB16": "s6_ramb16", "RAMB8": "s6_ramb8", "DSP48A1": "s6_dsp48a1"}


def escape(net):
    return re.sub(r"\[(\d+)\]", r"_\1", net)


def parse(path):
    """inputs, outputs, gates [(inputs, output, rows)], blocks [(cell, pins, mode)]."""
    inputs, outputs, gates, blocks = [], [], [], []
    for line in path.read_text().splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] == ".inputs":
            inputs = words[1:]
        elif words[0] == ".outputs":
            outputs = words[1:]
        elif words[0] == ".names":
            gates.append((words[1:-1], words[-1], []))
        elif words[0] == ".subckt":
            blocks.append([words[1], dict(w.split("=") for w in words[2:]), None])
        elif words[0] == ".param":
            blocks[-1][2] = words[2]
        elif not words[0].startswith("."):
            gates[-1][2].append(words)
    return inputs, outputs, gates, blocks


def netlist(name):
    inputs, outputs, gates, blocks = parse(NETLISTS / f"{name}.eblif")
    ports = [f"input {n}" for n in inputs] + [f"output {n}_o" for n in outputs] + ["input gsr"]
    text, nets = [], set()
    for sources, output, rows in gates:
        nets.add(output)
        terms = []
        for row in rows:
            pattern = row[0] if sources else ""
            term = " & ".join(("" if bit == "1" else "!") + s for s, bit in zip(sources, pattern) if bit != "-")
            terms.append(f"({term or chr(49)})")
        text.append(f"  assign {output} = {' | '.join(terms) or '0'};\n")
    for i, (primitive, pins, mode) in enumerate(blocks):
        cell = CELLS[primitive]
        widths = dict((p, int(w) + 1) for w, p in re.findall(
            r"(?:input|output) \[0:(\d+)\] (\w+)", (HERE / f"{cell}.v").read_text()))
        buses, connections = {}, []
        for pin, net in pins.items():
            found = re.match(r"(\w+)\[(\d+)\]$", pin)
            port, bit = (found[1], int(found[2])) if found else (pin, 0)
            buses.setdefault(port, {})[bit] = net
            if net not in inputs:
                nets.add(net)
        for port, bits in buses.items():
            if port == "clk" and primitive.startswith("RAMB"):
                connections += [".clka(clk)", ".clkb(clk)"]
                continue
            wire = f"b{i}_{port}"
            width = widths.get(port, 1)
            text.append(f"  wire [0:{width - 1}] {wire};\n")
            for bit, net in bits.items():
                # an input pin is driven by its net, an output pin drives it
                drives = net in inputs or net in {g[1] for g in gates} or is_driven(blocks, i, net, port)
                text.append(f"  assign {wire}[{bit}] = {net};\n" if drives else f"  assign {net} = {wire}[{bit}];\n")
            connections.append(f".{port}({wire})")
        text.append(f"  {cell} u{i}({', '.join(connections)}, .gsr(gsr), .mode({len(mode)}'b{mode}));\n")
    declare = "".join(f"  wire {n};\n" for n in sorted(nets))
    return (f"module dut_{name}({', '.join(ports)});\n{declare}" + "".join(text)
            + "".join(f"  assign {o}_o = {o};\n" for o in outputs) + "endmodule\n")


OUTPUT_PORTS = {"doa", "dopa", "dob", "dopb", "m", "p", "carryoutf", "bcout", "pcout", "carryout"}


def is_driven(blocks, index, net, port):
    """Whether this pin only reads net: it is an input port."""
    return port not in OUTPUT_PORTS


def testbench(name, inputs, outputs):
    stimulus = inputs[1:]
    text = "`timescale 1ns/1ps\nmodule tb;\n  reg clk = 0, gsr = 0;\n  integer i, errors = 0;\n"
    text += "".join(f"  reg {n} = 0;\n" for n in stimulus)
    text += "".join(f"  wire f_{n}, r_{n};\n  reg seen0_{n} = 0, seen1_{n} = 0;\n" for n in outputs)
    connect = ", ".join(f".{n}({n})" for n in inputs)
    text += f"  dut_{name} dut({connect}, .gsr(gsr), {', '.join(f'.{n}_o(f_{n})' for n in outputs)});\n"
    text += f"  ref_{name} ref_i({connect}, {', '.join(f'.{n}_o(r_{n})' for n in outputs)});\n"
    # all of them inside 1 ns, so that no change falls on a clock edge
    step = min(0.05, int(1000 / len(stimulus)) / 1000)
    change = "".join(f"      #{step} {n} = {'($random % 6) == 0' if n.startswith('rs') else '$random'};\n"
                     for n in stimulus)
    text += ("  always #10 clk = !clk;\n  initial begin\n    #1 gsr = 1; #2 gsr = 0;\n    #7;\n"
             f"    for (i = 0; i < {HALF_CYCLES}; i = i + 1) begin\n      @(clk);\n      #2 check;\n      #1;\n"
             + change + "      #3 check;\n      #1;\n" + change + "    end\n")
    text += "".join(f'    if (!(seen0_{n} && seen1_{n})) $display("constant {n}");\n' for n in outputs)
    text += '    $display("errors=%0d", errors); $finish;\n  end\n  task check; begin\n'
    for n in outputs:
        text += (f"    if (r_{n}) seen1_{n} = 1; else seen0_{n} = 1;\n"
                 f'    if (f_{n} !== r_{n}) begin errors = errors + 1; if (errors < 10) '
                 f'$display("MISMATCH {n} at %0t: %b, reference %b", $time, f_{n}, r_{n}); end\n')
    return text + "  end endtask\nendmodule\n"


def check(name, work):
    inputs, outputs, _, _ = parse(NETLISTS / f"{name}.eblif")
    (work / f"{name}_tb.v").write_text(netlist(name) + testbench(name, inputs, outputs))
    files = [NETLISTS / f"{name}.v", work / f"{name}_tb.v", HERE / "s6_ramb16.v", HERE / "s6_ramb8.v", HERE / "s6_dsp48a1.v"]
    subprocess.run(["iverilog", "-g2012", "-o", work / f"{name}.vvp", "-s", "tb", *files], check=True)
    out = subprocess.run(["vvp", work / f"{name}.vvp"], check=True, capture_output=True, text=True).stdout
    return out


if __name__ == "__main__":
    work = Path(sys.argv[1]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    names = sys.argv[2:] or sorted(p.stem for p in NETLISTS.glob("*.eblif"))
    failed = 0
    for name in names:
        out = check(name, work)
        ok = re.search(r"^errors=0$", out, re.M)
        constant = len(re.findall(r"^constant ", out, re.M))
        failed += not ok
        print(f"{name}: {'ok' if ok else 'FAILED'}, {constant} outputs never changed")
        if not ok:
            print(out[:600] + out[-100:])
    sys.exit(1 if failed else 0)
