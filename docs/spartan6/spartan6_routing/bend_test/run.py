#!/usr/bin/env python3
"""Split-bend test: build a custom routing graph in which one eastbound and one
westbound wire have a single driver (the northbound wire below them), then run
VPR and the OpenFPGA fabric and bitstream steps on it.

Usage: run.py <OpenFPGA source tree with build/> <empty work directory>
"""
import csv
import os
import random
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

openfpga = Path(sys.argv[1]).resolve()
work = Path(sys.argv[2]).resolve()
work.mkdir(parents=True, exist_ok=True)
os.chdir(work)
vpr = openfpga / "build/vtr-verilog-to-routing/vpr/vpr"
flow = openfpga / "openfpga_flow"
WIDTH = 12
LANES = WIDTH // 2
SIDES = ["left", "right", "top", "bottom"]
OPPOSITE = {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}
# (exit side, lane) -> the one (entry side, lane) that drives it
BENDS = {("right", 1): ("bottom", 1), ("left", 1): ("bottom", 2)}


def pins(side_top):
    return ('<pinlocations pattern="custom">' + side_top +
            '<loc side="left"/><loc side="bottom"/></pinlocations>')


def replace_in_tile(text, tile, pattern, new):
    start = text.index(f'<tile name="{tile}"')
    end = text.index("</tile>", start)
    body, count = re.subn(pattern, lambda m: new, text[start:end], flags=re.S)
    assert count == 1, tile
    return text[:start] + body + text[end:]


# Architecture: one L1 segment, all pins on top/right, empty ring around the I/O
arch = (flow / "vpr_arch/k4_N4_tileable_40nm.xml").read_text()
segment = ('<segmentlist><segment name="L1" freq="1.0" length="1" type="unidir" '
           'Rmetal="101" Cmetal="22.5e-15"><mux name="0"/>'
           '<sb type="pattern">1 1</sb><cb type="pattern">1</cb>'
           '</segment></segmentlist>')
arch = re.sub(r"<segmentlist>.*?</segmentlist>", lambda m: segment, arch, flags=re.S)
layout = '''<fixed_layout name="t" width="8" height="8">
<row type="io" starty="1" priority="100"/><row type="io" starty="H-2" priority="100"/>
<col type="io" startx="1" priority="100"/><col type="io" startx="W-2" priority="100"/>
<single type="EMPTY" x="1" y="1" priority="110"/><single type="EMPTY" x="1" y="H-2" priority="110"/>
<single type="EMPTY" x="W-2" y="1" priority="110"/><single type="EMPTY" x="W-2" y="H-2" priority="110"/>
<row type="EMPTY" starty="0" priority="111"/><row type="EMPTY" starty="H-1" priority="111"/>
<col type="EMPTY" startx="0" priority="111"/><col type="EMPTY" startx="W-1" priority="111"/>
<region type="clb" startx="2" endx="5" starty="2" endy="5" priority="10"/>
</fixed_layout>'''
arch = re.sub(r"<auto_layout.*?</auto_layout>", lambda m: layout, arch, flags=re.S)
arch = replace_in_tile(arch, "clb", r'<pinlocations pattern="spread"/>',
                       pins('<loc side="top">clb.I clb.clk</loc><loc side="right">clb.O</loc>'))
arch = replace_in_tile(arch, "io", r'<pinlocations pattern="custom">.*?</pinlocations>',
                       pins('<loc side="top">io.outpad io.inpad</loc><loc side="right"/>'))
Path("arch.xml").write_text(arch)
# A random LUT network, large enough that some nets route through a bend
rng = random.Random(1)
inputs = [f"i{n}" for n in range(12)]
signals, used, luts = list(inputs), set(), []
for n in range(40):
    fanin = rng.sample(signals, 4)
    used.update(fanin)
    signals.append(f"n{n}")
    luts.append(f".names {' '.join(fanin)} n{n}\n1111 1\n")
outputs = [s for s in signals if s not in used]
Path("d.blif").write_text(f".model d\n.inputs {' '.join(inputs)}\n"
                          f".outputs {' '.join(outputs)}\n{''.join(luts)}.end\n")

openfpga_arch = (flow / "openfpga_arch/k4_N4_40nm_cc_openfpga.xml").read_text()
Path("openfpga.xml").write_text(openfpga_arch.replace(
    '<segment name="L4" circuit_model_name="chan_segment"/>',
    '<segment name="L1" circuit_model_name="chan_segment"/>').replace(
    # VPR names the 0 ps switch of the bend cells sw_zero; OpenFPGA needs a model
    '<switch name="0" circuit_model_name="mux_tree_tapbuf"/>',
    '<switch name="0" circuit_model_name="mux_tree_tapbuf"/>'
    '<switch name="sw_zero" circuit_model_name="mux_tree_tapbuf"/>'))

# A normal run supplies the pin names. It may stop in check_rr_graph after
# writing the graph, which is fine here.
base = [str(vpr), "arch.xml", "d.blif", "--device", "t", "--route_chan_width",
        str(WIDTH), "--clock_modeling", "ideal", "--write_rr_graph", "base.xml"]
with open("base.log", "w") as log:
    subprocess.run(base, stdout=log, stderr=log)

# Switch block templates: full connectivity, except the bend sinks
Path("tpl").mkdir(exist_ok=True)
for block in ET.parse("base.xml").getroot().find("block_types"):
    name = block.get("name")
    ins, outs = [], []
    for pin_class in block.findall("pin_class"):
        for pin in pin_class.findall("pin"):
            target = outs if pin_class.get("type") == "OUTPUT" else ins
            target.append((int(pin.get("ptc")), pin.text.strip()))
    if name == "EMPTY":
        ins, outs = [], []
    columns = [(side, lane) for side in SIDES for lane in range(1, LANES + 1)]
    header = [[""] * 4 for _ in range(5)]
    for side, lane in columns:
        for row, value in zip(header, [side, "l1", "8", str(lane), ""]):
            row.append(value)
    for ptc, pin in ins:
        for row, value in zip(header, ["IPIN", "", "8", str(ptc), pin]):
            row.append(value)
    rows = []
    for side in SIDES:
        for lane in range(1, LANES + 1):
            row = [side, "l1", str(lane), "1"]
            for out_side, out_lane in columns:
                driver = BENDS.get((out_side, out_lane))
                if driver:
                    row.append("0" if driver == (side, lane) else "")
                else:
                    # "left" in enters from the left, so it must not leave left
                    row.append("x" if out_side != side else "")
            # pins are on top, so only the CHANX wires of this tile reach them:
            # eastbound ones here, westbound ones in the IPIN rows below
            rows.append(row + ["x" if side == "left" else ""] * len(ins))
    for ptc, pin in outs:
        rows.append(["OPIN", "", str(ptc), pin] +
                    ["" if c in BENDS else "x" for c in columns] + [""] * len(ins))
    for ptc, pin in ins:
        rows.append(["IPIN", "", str(ptc), pin] +
                    ["x" if out_side == "left" else "" for out_side, _ in columns] + [""] * len(ins))
    with open(f"tpl/{name}.csv", "w", newline="") as out:
        csv.writer(out, lineterminator="\n").writerows(header + rows)

Path("maps.yml").write_text('''SB_MAPS:
  SB_0__*_: null
  SB_7__*_: null
  SB_*__0_: null
  SB_*__7_: null
  SB_1__1_: EMPTY.csv
  SB_1__6_: EMPTY.csv
  SB_6__1_: EMPTY.csv
  SB_6__6_: EMPTY.csv
  SB_1__*_: io.csv
  SB_6__*_: io.csv
  SB_*__1_: io.csv
  SB_*__6_: io.csv
  SB_*__*_: clb.csv
''')

Path("run.openfpga").write_text(f'''vpr arch.xml d.blif --device t --route_chan_width {WIDTH} --clock_modeling ideal --sb_maps maps.yml --sb_templates tpl --annotated_rr_graph on --remove_dangling_nodes off --write_rr_graph rr.xml --timing_report_detail detailed
read_openfpga_arch -f openfpga.xml
read_openfpga_simulation_setting -f {flow}/openfpga_simulation_settings/fixed_sim_openfpga.xml
link_openfpga_arch --sort_gsb_chan_node_in_edges
pb_pin_fixup
build_fabric --compress_routing
write_fabric_verilog --file verilog --explicit_port_mapping
repack
build_architecture_bitstream
build_fabric_bitstream
exit
''')
with open("openfpga.log", "w") as log:
    code = subprocess.run([str(openfpga / "build/openfpga/openfpga"), "-batch", "-f", "run.openfpga"],
                          stdout=log, stderr=log, env={**os.environ, "OPENFPGA_PATH": str(openfpga)}).returncode
assert code == 0, f"OpenFPGA failed, see {work}/openfpga.log"

wires = [line.strip() for f in Path("verilog/routing").glob("sb_*.v")
         for line in f.read_text().splitlines()
         if re.match(r"\s*assign chanx_(right|left)_out\[0\] = chany_bottom_in", line)]
assert wires, "no hardwired bend in the switch block netlists"

# OpenFPGA wires an input it cannot reach to another net, without an error
for netlist in Path("verilog/routing").glob("*.v"):
    for body in re.findall(r"\.in\(\{(.*?)\}\)", netlist.read_text(), re.S):
        nets = []
        for part in body.split(","):
            bus = re.match(r"(.*)\[(\d+):(\d+)\]$", part.strip())
            nets += ([f"{bus[1]}[{i}]" for i in range(int(bus[2]), int(bus[3]) + 1)]
                     if bus else [part.strip()])
        assert len(nets) == len(set(nets)), f"{netlist.name}: repeated mux input {nets}"
print(f"OpenFPGA finished; {len(wires)} hardwired bends in the netlists, for example: {wires[0]}")

# The routed design must use a bend, over a switch that adds no delay
graph = ET.parse("rr.xml").getroot()
switches = {s.get("id"): s for s in graph.find("switches")}
zero = next(i for i, s in switches.items() if s.get("name") == "sw_zero")
timing = switches[zero].find("timing")
assert timing is None or float(timing.get("Tdel", 0)) == 0, "sw_zero has a delay"
bends = {(e.get("src_node"), e.get("sink_node"))
         for e in graph.find("rr_edges") if e.get("switch_id") == zero}
used_bends, previous = [], None
for line in Path("d.route").read_text().splitlines():
    node = re.match(r"Node:\s+(\d+)\s+(\w+)", line)
    if line.startswith("Net "):
        previous = None
    elif node:
        if (previous, node[1]) in bends:
            used_bends.append((previous, node[1]))
        previous = None if node[2] == "SINK" else node[1]
assert used_bends, "no routed net goes through a bend"
print(f"{len(set(used_bends))} bends carry routed nets (rr nodes {sorted(set(used_bends))})")
