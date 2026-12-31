#!/usr/bin/env python3
"""Run the generated architecture through VPR and OpenFPGA, then check the
routing graph and the fabric netlists against the switch box.

Usage: check.py <interconnect index.html> <int.json> <OpenFPGA tree with build/>
                <empty work directory>
"""
import collections
import os
import random
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import importlib.util

spec = importlib.util.spec_from_file_location("generate", Path(__file__).resolve().with_name("generate.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

SIZE = 10

index_html, int_json, openfpga, work = (Path(a).resolve() for a in sys.argv[1:5])
model = g.generate(index_html, int_json, openfpga, work, SIZE)
os.chdir(work)

# A random network of 6-input functions, so every LUT input gets used
rng = random.Random(1)
inputs = [f"i{n}" for n in range(20)]
signals, used, luts = list(inputs), set(), []
for n in range(200):
    fanin = rng.sample(signals[-60:], 6)
    used.update(fanin)
    signals.append(f"n{n}")
    luts.append(f".names {' '.join(fanin)} n{n}\n111111 1\n")
outputs = [s for s in signals if s not in used]
Path("d.blif").write_text(f".model d\n.inputs {' '.join(inputs)}\n.outputs {' '.join(outputs)}\n{''.join(luts)}.end\n")

flow = openfpga / "openfpga_flow"
# --pack --place --route: VPR's default analytical placer stops with "Key not
# found" on a cluster with this few internal paths
Path("run.openfpga").write_text(f'''vpr arch.xml d.blif --pack --place --route --device t --route_chan_width {g.WIDTH} --clock_modeling ideal --sb_maps maps.yml --sb_templates tpl --annotated_rr_graph on --remove_dangling_nodes off --write_rr_graph rr.xml
read_openfpga_arch -f openfpga.xml
read_openfpga_simulation_setting -f {flow}/openfpga_simulation_settings/fixed_sim_openfpga.xml
link_openfpga_arch --sort_gsb_chan_node_in_edges
# the router may use either pin of an equivalent pair; without this the
# bitstream keeps the packer's choice
pb_pin_fixup
lut_truth_table_fixup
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

# --- the routing graph -------------------------------------------------------
graph = ET.parse("rr.xml").getroot()
switches = {s.get("id"): s.get("name") for s in graph.find("switches")}
nodes = {}
for n in graph.find("rr_nodes"):
    loc = n.find("loc")
    nodes[n.get("id")] = dict(
        type=n.get("type"), direction=n.get("direction"), side=loc.get("side"),
        x=(int(loc.get("xlow")), int(loc.get("xhigh"))), y=(int(loc.get("ylow")), int(loc.get("yhigh"))),
        ptc=[int(p) for p in loc.get("ptc").split(",")])
block_types = {b.get("id"): {int(p.get("ptc")): p.text.strip()
                             for c in b.findall("pin_class") for p in c.findall("pin")}
               for b in graph.find("block_types")}
tiles = {(int(l.get("x")), int(l.get("y"))): l.get("block_type_id") for l in graph.find("grid")}

OFFSET = {1: 0, 2: 2 * g.LANES[1], 4: 2 * g.LANES[1] + 4 * g.LANES[2]}


def heading(n):
    return {("CHANX", "INC_DIR"): "E", ("CHANX", "DEC_DIR"): "W",
            ("CHANY", "INC_DIR"): "N", ("CHANY", "DEC_DIR"): "S"}[n["type"], n["direction"]]


def wire(n):
    """(heading, length, lane) of a channel node that is not cut by an edge."""
    head = heading(n)
    low, high = n["x"] if n["type"] == "CHANX" else n["y"]
    length = high - low + 1
    first = n["ptc"][0] if head in "EN" else n["ptc"][0] - 1 - 2 * (length - 1)
    return head, length, (first - OFFSET[length]) // (2 * length) + 1


def start(n):
    """Switch block that drives a wire, and the wire's full-length flag."""
    head = heading(n)
    return {"E": (n["x"][0] - 1, n["y"][0]), "W": (n["x"][1], n["y"][0]),
            "N": (n["x"][0], n["y"][0] - 1), "S": (n["x"][0], n["y"][1])}[head]


def tap(n, sb):
    x, y = sb
    return {"E": x - n["x"][0] + 1, "W": n["x"][1] - x,
            "N": y - n["y"][0] + 1, "S": n["y"][1] - y}[heading(n)]


def pin_name(n):
    return block_types[tiles[n["x"][0], n["y"][0]]][n["ptc"][0]]


drivers, pin_edges, bend_edges = collections.defaultdict(list), [], set()
for e in graph.find("rr_edges"):
    source, sink, switch = e.get("src_node"), e.get("sink_node"), switches[e.get("switch_id")]
    if nodes[sink]["type"] in ("CHANX", "CHANY"):
        drivers[sink].append((source, switch))
    elif nodes[sink]["type"] == "IPIN":
        pin_edges.append((source, sink))
    if switch == "sw_zero":
        bend_edges.add((source, sink))

# the only pin-to-pin edges are the carry chain: COUT to CIN of the block above
carry = [(s, p) for s, p in pin_edges if nodes[s]["type"] == "OPIN"]
pin_edges = [edge for edge in pin_edges if edge not in set(carry)]
for source, sink in carry:
    s, p = nodes[source], nodes[sink]
    assert pin_name(s) == "clb.cout[0]" and pin_name(p) == "clb.cin[0]", (pin_name(s), pin_name(p))
    assert p["x"] == s["x"] and p["y"][0] == s["y"][0] + 1, (s, p)
assert len(carry) == SIZE * (SIZE - 1), len(carry)
print(f"routing graph: {len(carry)} carry connections, each to the block above")

# every block input listens only to the channel next to its side
for source, sink in pin_edges:
    s, p = nodes[source], nodes[sink]
    assert s["type"] == {"TOP": "CHANX", "RIGHT": "CHANY"}[p["side"]], (s, p)
    along, across = ("x", "y") if s["type"] == "CHANX" else ("y", "x")
    assert s[across][0] == p[across][0] and s[along][0] <= p[along][0] <= s[along][1], (s, p)

# block inputs away from the edges must have exactly the wires of their channel
wanted = {}
for pin, side, number in g.tile_pins(model):
    sources = model.pins[number] if number in model.pins else model.bypass[number]
    wanted[f"clb.{pin}"] = {s for s in sources if s[0] in g.PIN_CHANNEL[side.lower()] and not g.unreachable(s)}
heard = collections.defaultdict(set)
for source, sink in pin_edges:
    s, p = nodes[source], nodes[sink]
    x, y = p["x"][0], p["y"][0]
    if pin_name(p).startswith("clb.") and all(5 <= v < SIZE - 1 for v in (x, y)):
        along, position = (s["x"], x) if s["type"] == "CHANX" else (s["y"], y)
        distance = position - along[0] + 1 if heading(s) in "EN" else along[1] - position + 1
        heard[x, y, pin_name(p)].add(wire(s) + (distance,))
tiles_seen = {(x, y) for x, y, _ in heard}
for tile in tiles_seen:
    for pin, sources in wanted.items():
        assert heard[tile + (pin,)] == sources, (tile, pin, "extra", heard[tile + (pin,)] - sources, "missing", sources - heard[tile + (pin,)])
assert tiles_seen, "no block input was checked"
print(f"routing graph: {len(tiles_seen) * len(wanted)} block inputs match the switch box")

# wire muxes away from the edges must have exactly the sources of the model
interior = range(5, SIZE - 1)
seen = collections.Counter()
for sink, found in drivers.items():
    n = nodes[sink]
    sb = start(n)
    low, high = n["x"] if n["type"] == "CHANX" else n["y"]
    if sb[0] not in interior or sb[1] not in interior or high - low + 1 not in g.LENGTHS:
        continue
    target = wire(n)
    if target in model.bends:
        expected = {model.bends[target]}
        assert [s for _, s in found] == ["sw_zero"], (target, found)
    else:
        expected = model.wires[target]
        assert "sw_zero" not in [s for _, s in found], target
    actual = set()
    for source, _ in found:
        s = nodes[source]
        if s["type"] == "OPIN":
            actual.add(("out", int(re.match(r"clb\.O\[(\d+)\]", pin_name(s))[1])))
        else:
            actual.add(wire(s) + (tap(s, sb),))
    assert actual == expected, (sb, target, sorted(map(str, actual - expected)),
                                sorted(map(str, expected - actual)))
    seen[target] += 1
assert set(seen) == set(model.wires) | set(model.bends), "some wire muxes were never checked"
print(f"routing graph: {sum(seen.values())} wire muxes match the switch box, "
      f"{len(pin_edges)} block input edges stay in their channel")

# --- the fabric netlists -----------------------------------------------------
muxes = 0
for netlist in Path("verilog/routing").glob("*.v"):
    for body in re.findall(r"\.in\(\{(.*?)\}\)", netlist.read_text(), re.S):
        nets = []
        for part in body.split(","):
            part = part.strip()
            bus = re.match(r"(.*)\[(\d+):(\d+)\]$", part)
            nets += [f"{bus[1]}[{i}]" for i in range(int(bus[2]), int(bus[3]) + 1)] if bus else [part]
        # an input that OpenFPGA could not place shows up as a repeated net
        assert len(nets) == len(set(nets)), f"{netlist.name}: repeated mux input {nets}"
        muxes += 1
print(f"netlists: {muxes} routing multiplexers, none with a repeated input")

# --- the routed design -------------------------------------------------------
used_bends, previous = set(), None
for line in Path("d.route").read_text().splitlines():
    node = re.match(r"Node:\s+(\d+)\s+(\w+)", line)
    if line.startswith("Net "):
        previous = None
    elif node:
        if (previous, node[1]) in bend_edges:
            used_bends.add((previous, node[1]))
        previous = None if node[2] == "SINK" else node[1]
assert used_bends, "no routed net goes through a bend"
packed = Path("d.net").read_text()
feedback = len(re.findall(r"slice[xl]\[0\]\.O\[\d+\]-&gt;m\d+", packed))
bounced = sum(len(re.findall(rf"clb\.in{n}\[0\]-&gt;m\d+", packed)) for n in model.bypass)
assert feedback and bounced, "the design uses no feedback or no bounce"
print(f"routed: {feedback} LUT inputs use feedback, {bounced} use a bounce")
log = Path("openfpga.log").read_text()
print(f"routed: {len(used_bends)} bends carry nets;",
      re.search(r"\nCritical path: [^\n]*", log)[0].strip())
