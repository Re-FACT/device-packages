#!/usr/bin/env python3
"""Can the custom routing graph serve a block four tiles tall?

The 8 x 8 mixed fabric with one logic column replaced by dummy blocks of height
4, channels running through them, and one switch block template for each of
their rows. A design that needs pins of every row goes through VPR and OpenFPGA,
and the programmed fabric is simulated.

Usage: run.py <interconnect index.html> <int.json> <OpenFPGA tree with build/>
              <empty work directory>
"""
import importlib.util
import os
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_seq", HERE.parent / "check_seq.py")
seq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seq)
g = seq.g

COLUMN, HEIGHT, ROWS = 5, 4, 8      # a SLICEL column; two blocks of four rows
PINS = 2                            # inputs and outputs of each row


def add_block(arch):
    width = HEIGHT * PINS
    ports = (f'<input name="a" num_pins="{width}" equivalent="none"/>'
             f'<output name="o" num_pins="{width}" equivalent="none"/>')
    locations = ""
    for row in range(HEIGHT):
        low, high = PINS * row, PINS * row + 1
        locations += (f'<loc side="top" yoffset="{row}">tall.a[{low}] tall.o[{low}]</loc>'
                      f'<loc side="right" yoffset="{row}">tall.a[{high}] tall.o[{high}]</loc>')
    tile = (f'<tile name="tall" height="{HEIGHT}"><sub_tile name="tall">'
            '<equivalent_sites><site pb_type="tall"/></equivalent_sites>' + ports
            + '<fc in_type="frac" in_val="0.15" out_type="frac" out_val="0.10"/>'
            f'<pinlocations pattern="custom">{locations}</pinlocations></sub_tile></tile>')
    delay = "\n".join([" ".join(["260e-12"] * width)] * width)
    ports = (f'<input name="a" num_pins="{width}"/><output name="o" num_pins="{width}"/>')
    pb = (f'<pb_type name="tall">{ports}<pb_type name="prim" blif_model=".subckt tall" num_pb="1">{ports}'
          f'<delay_matrix type="max" in_port="prim.a" out_port="prim.o">{delay}</delay_matrix></pb_type>'
          '<interconnect><direct name="a" input="tall.a" output="prim.a"/>'
          '<direct name="o" input="prim.o" output="tall.o"/></interconnect></pb_type>')
    model = ('<model name="tall"><input_ports><port name="a" combinational_sink_ports="o"/></input_ports>'
             '<output_ports><port name="o"/></output_ports></model>')
    region = (f'<region type="tall" startx="{COLUMN}" endx="{COLUMN}" starty="2" endy="{ROWS + 1}" '
              'priority="20"/></fixed_layout>')
    for old, new in (("</tiles>", tile + "</tiles>"), ("</complexblocklist>", pb + "</complexblocklist>"),
                     ("</models>", model + "</models>"), ("</fixed_layout>", region),
                     ('tileable="true"', 'tileable="true" through_channel="true"')):
        assert old in arch, old
        arch = arch.replace(old, new, 1)
    return arch


def add_circuit(text, verilog):
    ports = f'<port type="input" prefix="a" size="{HEIGHT * PINS}"/><port type="output" prefix="o" size="{HEIGHT * PINS}"/>'
    model = (f'<circuit_model type="hard_logic" name="s6_tall" prefix="s6_tall" verilog_netlist="{verilog}">'
             '<design_technology type="cmos"/><input_buffer exist="true" circuit_model_name="INVTX1"/>'
             f'<output_buffer exist="true" circuit_model_name="INVTX1"/>{ports}</circuit_model>')
    for old, new in (("</circuit_library>", model + "</circuit_library>"),
                     ("</pb_type_annotations>",
                      '<pb_type name="tall.prim" circuit_model_name="s6_tall"/></pb_type_annotations>')):
        assert old in text, old
        text = text.replace(old, new, 1)
    return text


def row_templates(model, work):
    """tall<row>.csv: the switch box of one row of the block, and the map lines."""
    base = g.templates(model)["EMPTY"]
    for row in range(HEIGHT):
        template = g.Template()
        template.cells = dict(base.cells)
        for offset, side in ((0, "top"), (1, "right")):
            pin = PINS * row + offset
            for wire in model.wires:
                template.output(f"tall.o[{pin}]", g.start_column(wire))
                heading, length, lane = wire
                for tap in range(1, length + 1):
                    if not g.unreachable((heading, length, lane, tap)):
                        template.block_input(f"tall.a[{pin}]", side, (heading, length, lane, tap))
        template.write(work / "tpl" / f"tall{row}.csv")
    lines = "".join(f"  SB_{COLUMN}__[{2 + row}:{ROWS + 1}:{HEIGHT}]_: tall{row}.csv\n" for row in range(HEIGHT))
    maps = (work / "maps.yml").read_text().split("\n")
    # after the edge templates, before the ones of the logic columns
    at = next(i for i, line in enumerate(maps) if line.endswith("clbm.csv"))
    maps.insert(at, lines.rstrip("\n"))
    (work / "maps.yml").write_text("\n".join(maps))


def make_design():
    rng = random.Random(5)
    inputs, blif, verilog, outputs = ["clk"] + [f"x{i}" for i in range(16)], "", "", []

    def block(sources, name):
        nets = [f"{name}{i}" for i in range(8)]
        pins = " ".join(f"a[{i}]={s}" for i, s in enumerate(sources)) + " " + \
               " ".join(f"o[{i}]={n}" for i, n in enumerate(nets))
        lines = "".join(f"  wire {n} = {sources[7 - i]};\n" for i, n in enumerate(nets))
        return f".subckt tall {pins}\n", lines, nets

    text, lines, first = block(inputs[1:9], "p")
    blif, verilog = blif + text, verilog + lines
    # logic between the two blocks, so nets cross the fabric both ways
    mixed = []
    for i in range(8):
        a, b = first[i], inputs[9 + i]
        blif += f".names {a} {b} m{i}\n10 1\n01 1\n"
        verilog += f"  wire m{i} = {a} ^ {b};\n"
        mixed.append(f"m{i}")
    text, lines, second = block(mixed, "q")
    blif, verilog = blif + text, verilog + lines
    for i, net in enumerate(second):
        blif += f".subckt FD d={net} clk=clk q=r{i}\n"
        verilog += f"  reg r{i} = 0;\n  always @(posedge clk) r{i} <= {net};\n  assign r{i}_o = r{i};\n"
        outputs.append(f"r{i}")
    for i, net in enumerate(first):
        outputs.append(net)
        verilog += f"  assign {net}_o = {net};\n"
    boxes = (".model tall\n.inputs " + " ".join(f"a[{i}]" for i in range(8)) + "\n.outputs "
             + " ".join(f"o[{i}]" for i in range(8)) + "\n.blackbox\n.end\n"
             ".model FD\n.inputs d clk\n.outputs q\n.blackbox\n.end\n")
    Path("tall.blif").write_text(f".model tall_test\n.inputs {' '.join(inputs)}\n.outputs {' '.join(outputs)}\n"
                                 + blif + ".end\n" + boxes)
    ports = [f"input {n}" for n in inputs] + [f"output {n}_o" for n in outputs]
    Path("ref.v").write_text("`default_nettype wire\n`timescale 1ns/1ps\n"
                             f"module ref_tall({', '.join(ports)});\n" + verilog + "endmodule\n")
    return inputs, outputs


if __name__ == "__main__":
    index_html, int_json, openfpga, work = (Path(a).resolve() for a in sys.argv[1:5])
    model = g.generate(index_html, int_json, openfpga, work, seq.SIZE, mixed=True)
    g.configure(False)
    row_templates(g.Model(index_html, int_json), work)
    cell = work / "s6_tall.v"
    cell.write_text("module s6_tall(input [0:7] a, output [0:7] o);\n  genvar i;\n"
                    "  generate for (i = 0; i < 8; i = i + 1) begin : g\n    assign o[i] = a[7 - i];\n"
                    "  end endgenerate\nendmodule\n")
    (work / "arch.xml").write_text(add_block((work / "arch.xml").read_text()))
    (work / "openfpga.xml").write_text(add_circuit((work / "openfpga.xml").read_text(), cell))
    os.chdir(work)
    inputs, outputs = make_design()
    seq.run_openfpga(openfpga, "tall.blif")
    placed = len(re.findall(r'instance="tall\[\d\]"', Path("tall.net").read_text()))
    print(f"placed: {placed} blocks of height {HEIGHT}")
    seq.check_fabric(openfpga, inputs, outputs, "ref_tall",
                     (" ^ x8", " & x8", "a changed gate between the blocks"))
