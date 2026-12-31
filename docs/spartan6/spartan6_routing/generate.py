#!/usr/bin/env python3
"""Write a VPR/OpenFPGA architecture and switch block templates whose routing
muxes follow the Spartan-6 INT switch box.

Usage: generate.py <interconnect index.html> <int.json> <OpenFPGA tree>
                   <output directory> [--size N]   (N x N logic blocks)
                   [--slicem]                      (slice 0 is a SLICEM)
                   [--mixed]                       (SLICEM and SLICEL columns)

The two data files are the ones trace_wires.py takes. The logic tile is one
cluster of a SLICEL and a SLICEX (slices.py) behind one switch box. Each block
input mux of the switch box that a slice uses is split in two levels:
  - two tile pins, on top (east/west wires) and on the right (north/south
    wires), equivalent so that the router takes either one;
  - a mux inside the cluster that picks one of those two pins, a block output
    (the direct feedback) or a bypass pin (the bounce).
This covers the LUT inputs and SR. The bypass pins (AX to DX, CE and the
bounce-only ones) are one tile pin each, so each hears one channel and takes no
feedback: another mux taps the same pin for a bounce, so a second pin would let
one hardware mux carry two signals. LUT inputs are not swappable. The only
clock is the global one.

Wires map to segments like this, per tile and direction:
  single               L1
  straight double      L2
  straight quad        L4
  diagonal double      L1 vertical, then L1 horizontal
  diagonal quad        L2 vertical, then L2 horizontal
"""
import argparse
import collections
import csv
import html
import importlib.util
import json
import re
import shutil
from pathlib import Path

LENGTHS = (1, 2, 4)
# wire starts per tile and direction, in channel order
LANES = {1: 16, 2: 12, 4: 4}
WIDTH = sum(2 * length * lanes for length, lanes in LANES.items())
IO_CAPACITY = 8
PIN_CHANNEL = {"top": "EW", "right": "NS"}
SIDES = ("left", "right", "top", "bottom")
CHAINS = 1      # carry chains through a tile
# template side of a wire with this heading, seen arriving and seen leaving
ARRIVE = {"E": "left", "W": "right", "N": "bottom", "S": "top"}
LEAVE = {"E": "right", "W": "left", "N": "top", "S": "bottom"}
HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("slices", HERE / "slices.py")
slices = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(slices)

# Block input muxes (IMUX_LOGICIN numbers, or SR) of each slice, by slice port
SLICE_PINS = {
    "slicex": {"A": range(0, 6), "B": range(7, 13), "C": range(14, 20), "D": range(22, 28),
               "X": (6, 13, 21, 28), "CE": (20,), "SR": ("sr0",)},
    "slicel": {"A": range(29, 35), "B": range(37, 43), "C": range(45, 51), "D": range(54, 60),
               "X": (35, 43, 52, 60), "CE": (51,), "SR": ("sr1",)},
}
# the write data and write enable pins a SLICEM adds to slice 0
MEMORY_PINS = {"DI": (36, 44, 53, 61), "WE": (62,)}
# pin number -> (slice, port, bit), and the slice pins that are one tile pin, so
# that bounces can tap them: AX..DX, CE and the SLICEM ones. Set by configure().
PIN_PLACE, SINGLE = {}, []


def configure(memory):
    PIN_PLACE.clear()
    SINGLE.clear()
    for kind, ports in SLICE_PINS.items():
        if memory and kind == "slicel":
            ports = {**ports, **MEMORY_PINS}
        for port, numbers in ports.items():
            for bit, number in enumerate(numbers):
                PIN_PLACE[number] = (kind, port, bit)
                if port in ("X", "CE", "DI", "WE"):
                    SINGLE.append(number)


configure(False)
# slice outputs in OUT order: A, AMUX, AQ, B, ... for SLICE[1], then SLICE[0]
OUTPUTS = 24


def wire_tree(index_html):
    """Map each wire to (the wire it extends, step taken)."""
    step = {"PASS_W": (1, 0), "PASS_E": (-1, 0), "PASS_S": (0, 1), "PASS_N": (0, -1)}
    parent = {}
    text = Path(index_html).read_text(errors="replace")

    def strip(cell):
        return html.unescape(re.sub("<[^>]+>", "", cell)).strip()

    for table in re.findall(r"<table>(.*?)</table>", text, re.S):
        rows = [[strip(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
                for row in re.findall(r"<tr>(.*?)</tr>", table, re.S)]
        if len(rows[0]) == 3 and rows[0][1] in step:
            for wire, source, _ in rows[1:]:
                if source.startswith("→"):
                    parent[wire] = (source[1:].strip(), step[rows[0][1]])
    return parent


def diagonal_lane(heading, pair, index, half):
    """Lane (from 1) of one half of a diagonal wire, after the straight ones.

    heading is the half's own direction, pair the diagonal's name ("NE").
    """
    straight = {1: 8, 2: 4}[half]
    order = {"N": ("NE", "NW"), "S": ("SE", "SW"),
             "E": ("NE", "SE"), "W": ("NW", "SW")}[heading]
    return straight + 4 * order.index(pair) + index + 1


def unmodelled(name):
    """Why a mux source has no counterpart here."""
    if re.match(r"(SNG|DBL|QUAD)_", name):
        return "wire tap in the row above or below"
    if name.startswith("IMUX_LOGICIN"):
        return "bounce from the row above or below"
    return "constant, clock or global fan-out net"


class Model:
    """Connections between segments, lanes and block pins, from the switch box.

    A wire is (heading, length, lane); a source adds the tap: (heading, length,
    lane, tap). A block output source is ("out", OUT number), a bounce off a
    bypass pin is ("bounce", LOGICIN number).
    """

    def __init__(self, index_html, int_json):
        self.parent = wire_tree(index_html)
        self.wires = {}                    # wire -> set of sources
        self.pins = {}                     # slice pin (LOGICIN or SR) -> sources
        self.bypass = {}                   # bounce-only LOGICIN number -> sources
        self.bends = {}                    # second half -> first half source
        self.halves = set()                # wires that are half of a diagonal
        self.dropped = collections.Counter()
        self.kept = collections.Counter()
        muxes = json.loads(Path(int_json).read_text())["INT"]
        for dest, sources in muxes.items():
            wire = re.match(r"(SNG|DBL|QUAD)_([NSEW]+)0\[(\d)\]$", dest)
            pin = re.match(r"IMUX_LOGICIN\[(\d+)\]$", dest)
            if wire:
                self._add_wire(wire[1], wire[2], int(wire[3]), sources)
            elif pin and int(pin[1]) in PIN_PLACE:
                self.pins[int(pin[1])] = self._sources(sources, kind_of(int(pin[1])))
        for number in (0, 1):
            self.pins[f"sr{number}"] = self._sources(muxes[f"IMUX_SR[{number}]"], "SR")
        bounces = {s[1] for found in self.pins.values() for s in found if s[0] == "bounce"}
        for number in sorted(bounces - set(self.pins)):
            self.bypass[number] = self._sources(muxes[f"IMUX_LOGICIN[{number}]"], "bounce-only pin")

    def _add_wire(self, kind, direction, index, sources):
        length = {"SNG": 1, "DBL": 2, "QUAD": 4}[kind]
        inputs = self._sources(sources, "routing wire")
        if len(set(direction)) == 1:
            sink = (direction[0], length, index + 1)
        else:
            half = length // 2
            vertical, horizontal = direction
            sink = (vertical, half, diagonal_lane(vertical, direction, index, half))
            second = (horizontal, half, diagonal_lane(horizontal, direction, index, half))
            self.bends[second] = sink + (half,)
            self.halves |= {sink, second}
        self.wires[sink] = inputs

    def _sources(self, names, what):
        found = set()
        for name in names:
            source = self._source(name)
            if source is None:
                self.dropped[what, unmodelled(name)] += 1
            else:
                found.add(source)
                self.kept[what] += 1
        return found

    def _source(self, name):
        out = re.match(r"OUT\[(\d+)\]$", name)
        if out:
            return ("out", int(out[1]))
        bounce = re.match(r"IMUX_LOGICIN(?:\[(\d+)\]|(\d+)_BOUNCE)$", name)
        if bounce:
            return ("bounce", int(bounce[1] or bounce[2]))
        if re.match(r"(SNG|DBL|QUAD)_\w+_[NS]\d$", name):
            return None       # a tap in the row above or below the wire
        dx = dy = 0
        while name in self.parent:
            name, (step_x, step_y) = self.parent[name]
            dx, dy = dx + step_x, dy + step_y
        wire = re.match(r"(SNG|DBL|QUAD)_([NSEW]+)0\[(\d)\]$", name)
        if not wire:
            return None
        kind, direction, index = wire[1], wire[2], int(wire[3])
        length = {"SNG": 1, "DBL": 2, "QUAD": 4}[kind]
        if len(set(direction)) == 1:
            return (direction[0], length, index + 1, abs(dx) + abs(dy))
        half = length // 2
        vertical, horizontal = direction
        if dx == 0:
            return (vertical, half, diagonal_lane(vertical, direction, index, half), abs(dy))
        assert abs(dy) == half, name
        return (horizontal, half, diagonal_lane(horizontal, direction, index, half), abs(dx))


def kind_of(number):
    port = PIN_PLACE[number][1]
    return {"X": "AX..DX", "CE": "CE", "SR": "SR", "DI": "AI..DI", "WE": "WE"}.get(port, "LUT input")


def unreachable(source):
    """A wire source that no pin can take: VPR reads a "bottom" sink column as
    the wire's first tile whatever tap it names, so a southbound wire cannot
    reach a pin further along."""
    return source[0] == "S" and source[3] > 1


def pin_base(number):
    """Cluster port of a block input mux."""
    return number if isinstance(number, str) else f"in{number}"


def tile_pins(model):
    """Yield (tile pin, side of the block it sits on, pin number)."""
    for number in sorted(model.pins, key=str):
        if number not in SINGLE:
            yield f"{pin_base(number)}[0]", "top", number
            yield f"{pin_base(number)}[1]", "right", number
    singles = sorted(n for n in model.pins if n in SINGLE) + sorted(model.bypass)
    for i, number in enumerate(singles):
        yield f"in{number}[0]", ("top", "right")[i % 2], number


class Template:
    """One switch block CSV. Specs are (side, length, lane, tap) or pin names."""

    def __init__(self):
        self.cells = {}
        wires = [(side, length, lane, tap) for side in SIDES for length in LENGTHS
                 for lane in range(1, LANES[length] + 1) for tap in range(1, length + 1)]
        # rows: wires arriving at any tap
        self.rows = list(wires)
        # columns: wires starting here (tap 1), plus the wires passing the
        # block's two channels, which only block inputs listen to
        self.cols = [w for w in wires if w[3] == 1 or w[0] in ("left", "bottom")]
        self.opins, self.ipin_rows, self.ipin_cols = [], [], []

    def drive(self, source_row, sink_column, delay="x"):
        self.cells[source_row, sink_column] = delay

    def output(self, pin, sink_column):
        if pin not in self.opins:
            self.opins.append(pin)
        self.drive(("OPIN", pin), sink_column)

    def block_input(self, pin, side, source):
        """Connect a wire to a pin on the top or right side of the block. Only
        the channel next to that side can reach it."""
        heading, length, lane, tap = source
        if heading not in PIN_CHANNEL[side]:
            return False
        if heading in "EN":   # seen arriving: a row drives the pin column
            if pin not in self.ipin_cols:
                self.ipin_cols.append(pin)
            self.drive((ARRIVE[heading], length, lane, tap), ("IPIN", pin))
        else:                 # seen leaving: the template lists pin x wire
            if pin not in self.ipin_rows:
                self.ipin_rows.append(pin)
            self.drive(("IPIN", pin), (LEAVE[heading], length, lane, tap))
        return True

    def write(self, path):
        rows = self.rows + [("OPIN", p) for p in self.opins] + [("IPIN", p) for p in self.ipin_rows]
        cols = self.cols + [("IPIN", p) for p in self.ipin_cols]

        def column_header(spec):
            if len(spec) == 2:
                return [spec[0], "", "0", "0", spec[1]]
            side, length, lane, tap = spec
            return [side, f"l{length}", "", str(lane), str(tap)]

        def row_header(spec):
            if len(spec) == 2:
                return [spec[0], "", "0", spec[1]]
            side, length, lane, tap = spec
            return [side, f"l{length}", str(lane), str(tap)]

        columns = [column_header(c) for c in cols]
        with open(path, "w", newline="") as out:
            table = csv.writer(out, lineterminator="\n")
            for i in range(5):
                table.writerow([""] * 4 + [c[i] for c in columns])
            for row in rows:
                table.writerow(row_header(row) + [self.cells.get((row, c), "") for c in cols])


def start_column(wire):
    heading, length, lane = wire
    return (LEAVE[heading], length, lane, 1)


def templates(model):
    base = Template()
    for wire, sources in model.wires.items():
        for source in sources:
            if source[0] != "out":
                heading, length, lane, tap = source
                base.drive((ARRIVE[heading], length, lane, tap), start_column(wire))
    for second, (heading, length, lane, tap) in model.bends.items():
        # 0 ps marks the hardwired turn
        base.drive((ARRIVE[heading], length, lane, tap), start_column(second), "0")

    clb = Template()
    clb.cells = dict(base.cells)
    for wire, sources in model.wires.items():
        for source in sorted(s for s in sources if s[0] == "out"):
            clb.output(f"clb.O[{source[1]}]", start_column(wire))
    for pin, side, number in tile_pins(model):
        sources = model.pins[number] if number in model.pins else model.bypass[number]
        for source in sorted(sources, key=str):
            # a single pin keeps only the wires of its own channel
            if source[0] in ("out", "bounce"):
                continue
            if not unreachable(source):
                clb.block_input(f"clb.{pin}", side, source)
            elif source[0] in PIN_CHANNEL[side]:
                what = kind_of(number) if number in model.pins else "bounce-only pin"
                model.dropped[what, "southbound wire past its first tile (VPR template gap)"] += 1

    # I/O is not the Spartan-6 one: pad n uses every eighth lane
    io = Template()
    io.cells = dict(base.cells)
    for pad in range(IO_CAPACITY):
        for length in LENGTHS:
            for lane in range(pad + 1, LANES[length] + 1, IO_CAPACITY):
                for heading in "EWNS":
                    if (heading, length, lane) in model.wires and (heading, length, lane) not in model.halves:
                        io.output(f"io[{pad}].inpad[0]", start_column((heading, length, lane)))
                for heading in "EW":
                    if (heading, length, lane) not in model.wires and (heading, length, lane) not in model.bends:
                        continue        # a lane this direction does not use
                    for tap in range(1, length + 1):
                        io.block_input(f"io[{pad}].outpad[0]", "top", (heading, length, lane, tap))
    return {"clb": clb, "io": io, "EMPTY": base}


def sub_once(pattern, new, text):
    text, count = re.subn(pattern, lambda m: new, text, count=1, flags=re.S)
    assert count == 1, pattern
    return text


def slice_pbs(memory):
    """The slices of a tile."""
    return slices.slice_pb("slicex") + slices.slice_pb("slicel", memory)


def carry_directs(tile, name):
    """(name, bit range) of the links from each carry output of a tile to the tile above."""
    return [(name, "")] if CHAINS == 1 else [(f"{name}{i}", f"[{i}:{i}]") for i in range(CHAINS)]


def slice_output(number):
    return f"slicex[0:0].O[{number}]" if number < 12 else f"slicel[0:0].O[{number - 12}]"


def cluster_muxes(model):
    """Yield (pin number, inputs) of the second level of each block input mux."""
    for number, sources in sorted(model.pins.items(), key=lambda item: str(item[0])):
        inputs = [f"clb.{pin_base(number)}"]
        if number not in SINGLE:
            for kind, value in sorted((s for s in sources if len(s) == 2), key=str):
                if kind == "bounce":
                    inputs.append(f"clb.in{value}")
                elif PIN_PLACE[number][1] != "SR":
                    inputs.append(slice_output(value))
        yield number, inputs


def cluster_interconnect(model):
    text = []
    for number, inputs in cluster_muxes(model):
        kind, port, bit = PIN_PLACE[number]
        target = f"{kind}[0:0].{port}" + (f"[{bit}]" if port in ("A", "B", "C", "D", "X", "DI") else "")
        text.append(f'<complete name="m{number}" input="{" ".join(inputs)}" output="{target}"/>')
    text.append('<complete name="clks" input="clb.clk" output="slicex[0:0].clk slicel[0:0].clk"/>')
    # the carry chain goes through the SLICEL of every block in a column
    text.append(slices.direct("cin", "clb.cin", "slicel[0:0].cin", ["chain"]))
    text.append(slices.direct("cout", "slicel[0:0].cout", "clb.cout", ["chain"]))
    text.append('<direct name="o1" input="slicex[0:0].O" output="clb.O[11:0]"/>'
                '<direct name="o0" input="slicel[0:0].O" output="clb.O[23:12]"/>')
    return "".join(text)


def vpr_arch(text, size, model, memory=False):
    """Turn k6_N10_tileable_40nm.xml into the Spartan-6-like architecture."""
    ports = "".join(f'<input name="{pin_base(n)}" num_pins="1" equivalent="none"/>' if n in SINGLE
                    else f'<input name="{pin_base(n)}" num_pins="2" equivalent="full"/>'
                    for n in sorted(model.pins, key=str))
    ports += "".join(f'<input name="in{n}" num_pins="1" equivalent="none"/>' for n in sorted(model.bypass))
    ports += f'<output name="O" num_pins="{OUTPUTS}" equivalent="none"/><clock name="clk" num_pins="1"/>'
    ports += f'<input name="cin" num_pins="{CHAINS}"/><output name="cout" num_pins="{CHAINS}"/>'
    top, right = ["clb.clk", "clb.cout"], ["clb.cin"]
    for pin, side, _ in tile_pins(model):
        (top if side == "top" else right).append(f"clb.{pin}")
    for number in range(OUTPUTS):
        (right if number % 2 else top).append(f"clb.O[{number}]")

    def pins(top_pins, right_pins):
        return ('<pinlocations pattern="custom">'
                f'<loc side="top">{" ".join(top_pins)}</loc>'
                f'<loc side="right">{" ".join(right_pins)}</loc>'
                '<loc side="left"/><loc side="bottom"/></pinlocations>')

    text = sub_once(r'<sub_tile name="clb">.*?<pinlocations pattern="spread"/>',
                    '<sub_tile name="clb"><equivalent_sites><site pb_type="clb"/></equivalent_sites>'
                    + ports + '<fc in_type="frac" in_val="0.15" out_type="frac" out_val="0.10">'
                    '<fc_override port_name="cin" fc_type="frac" fc_val="0"/>'
                    '<fc_override port_name="cout" fc_type="frac" fc_val="0"/></fc>'
                    + pins(top, right), text)
    text = sub_once(r'<pinlocations pattern="custom">.*?</pinlocations>(?=\s*</sub_tile>\s*</tile>\s*<tile name="clb")',
                    pins(["io.outpad"], ["io.inpad"]), text)

    side = size + 4
    ring = "".join(f'<single type="EMPTY" x="{x}" y="{y}" priority="110"/>'
                   for x in (1, side - 2) for y in (1, side - 2))
    layout = (f'<fixed_layout name="t" width="{side}" height="{side}">'
              f'<row type="io" starty="1" priority="100"/><row type="io" starty="{side - 2}" priority="100"/>'
              f'<col type="io" startx="1" priority="100"/><col type="io" startx="{side - 2}" priority="100"/>'
              f'{ring}<row type="EMPTY" starty="0" priority="111"/><row type="EMPTY" starty="{side - 1}" priority="111"/>'
              f'<col type="EMPTY" startx="0" priority="111"/><col type="EMPTY" startx="{side - 1}" priority="111"/>'
              f'<region type="clb" startx="2" endx="{size + 1}" starty="2" endy="{size + 1}" priority="10"/>'
              '</fixed_layout>')
    text = sub_once(r"<auto_layout.*?</fixed_layout>", layout, text)

    total = sum(2 * length * LANES[length] for length in LENGTHS)
    segments = "".join(
        f'<segment name="L{n}" freq="{2 * n * LANES[n] / total:.6f}" length="{n}" type="unidir" '
        f'Rmetal="101" Cmetal="22.5e-15"><mux name="0"/>'
        f'<sb type="pattern">{" ".join("1" * (n + 1))}</sb><cb type="pattern">{" ".join("1" * n)}</cb>'
        '</segment>' for n in LENGTHS)
    text = sub_once(r"<segmentlist>.*?</segmentlist>", f"<segmentlist>{segments}</segmentlist>", text)

    cluster = (f'<pb_type name="clb">{ports}{slice_pbs(memory)}'
               f'<interconnect>{cluster_interconnect(model)}</interconnect></pb_type>')
    text = sub_once(r'<pb_type name="clb">.*</pb_type>(?=\s*<!-- Define general purpose logic block \(CLB\) ends)',
                    cluster, text)
    text = sub_once(r"</complexblocklist>",
                    "</complexblocklist><directlist>" + "".join(
                        f'<direct name="{name}" from_pin="clb.cout{bits}" to_pin="clb.cin{bits}" '
                        'x_offset="0" y_offset="1" z_offset="0"/>' for name, bits in carry_directs("clb", "carry"))
                    + "</directlist>", text)
    assert text.count("</models>") == 1
    models = slices.models() + (slices.memory_models() if memory else "")
    return text.replace("</models>", models + "</models>")


def openfpga_arch(text, cell, logic, mlut=None):
    """Turn k6_frac_N10_40nm_openfpga.xml into the matching OpenFPGA file."""
    text = sub_once(r"</circuit_library>", slices.circuit_model(cell) + slices.logic_circuit_models(logic)
                    + (slices.memory_circuit_model(mlut) if mlut else "") + "</circuit_library>", text)
    if mlut:      # two LUT models now: OpenFPGA wants to know the default one
        text = sub_once(r'<circuit_model type="lut" name="frac_lut6"',
                        '<circuit_model type="lut" name="frac_lut6" is_default="true"', text)
    text = sub_once(r"<pb_type_annotations>",
                    "<direct_connection>" + "".join(f'<direct name="{name}" circuit_model_name="direct_interc"/>'
                                                    for name, _ in carry_directs("clb", "carry")) + "</direct_connection>"
                    "<pb_type_annotations>", text)
    text = sub_once(r'<pb_type name="clb">.*(?=</pb_type_annotations>)', slices.annotations(bool(mlut)), text)
    text = sub_once(r'<segment name="L4" circuit_model_name="chan_segment"/>',
                    "".join(f'<segment name="L{n}" circuit_model_name="chan_segment"/>' for n in LENGTHS), text)
    # VPR names the 0 ps switch of the bend cells sw_zero
    switch = re.search(r'<switch name="0" circuit_model_name="[^"]*"/>', text)[0]
    return sub_once(re.escape(switch), switch + switch.replace('"0"', '"sw_zero"'), text)


def as_clbm(text):
    """The XM tile of a mixed fabric: the same text under its own block name."""
    return re.sub(r"\bclb\b", "clbm", text)


def add_xm_columns(arch, arch_xm, size):
    """A mixed VPR architecture: the XL one, plus the clbm tile and block of the XM
    one in every other column, starting with the first."""
    for pattern in (r'<tile name="clb".*?</tile>',
                    r'<pb_type name="clb">.*</pb_type>(?=\s*<!-- Define general purpose logic block \(CLB\) ends)'):
        found = re.search(pattern, arch_xm, re.S)
        assert found, pattern
        arch = sub_once(pattern, re.search(pattern, arch, re.S)[0] + as_clbm(found[0]), arch)
    columns = "".join(f'<col type="clbm" startx="{x}" starty="2" priority="20"/>' for x in range(2, size + 2, 2))
    arch = sub_once(r"</fixed_layout>", columns + "</fixed_layout>", arch)
    arch = sub_once(r"</directlist>", '<direct name="carrym" from_pin="clbm.cout" to_pin="clbm.cin" '
                    'x_offset="0" y_offset="1" z_offset="0"/></directlist>', arch)
    models = slices.memory_models()
    return sub_once(r"</models>", models + "</models>", arch)


def switch_block_map(size, mixed=False):
    last = size + 3
    lines = [f"SB_0__*_: null", f"SB_{last}__*_: null", "SB_*__0_: null", f"SB_*__{last}_: null"]
    lines += [f"SB_{x}__{y}_: EMPTY.csv" for x in (1, last - 1) for y in (1, last - 1)]
    lines += [f"SB_1__*_: io.csv", f"SB_{last - 1}__*_: io.csv", "SB_*__1_: io.csv",
              f"SB_*__{last - 1}_: io.csv"]
    if mixed:      # a switch block only reaches the pins of its own tile
        lines += [f"SB_{x}__*_: clbm.csv" for x in range(2, size + 2, 2)]
    lines += ["SB_*__*_: clb.csv"]
    return "SB_MAPS:\n" + "".join(f"  {line}\n" for line in lines)


def pin_inputs(model):
    """Count the connected inputs of the block input muxes, by kind of pin."""
    count = collections.Counter()
    built = dict(cluster_muxes(model))
    sides = {number: side for _, side, number in tile_pins(model)}
    for number, sources in model.pins.items():
        wires = sum(1 for s in sources if s[0] not in ("out", "bounce") and not unreachable(s)
                    and (number not in SINGLE or s[0] in PIN_CHANNEL[sides[number]]))
        # the first inputs of a cluster mux are its own two tile pins, as one
        count[kind_of(number)] += wires + len(built[number]) - 1
    return dict(count)


def generate(index_html, int_json, openfpga, out, size, slicem=False, mixed=False):
    """Write the files into out and return the model."""
    out, flow = Path(out), Path(openfpga) / "openfpga_flow"
    assert not (slicem and mixed), "--slicem and --mixed exclude each other"
    (out / "tpl").mkdir(parents=True, exist_ok=True)
    configure(slicem)
    model = Model(index_html, int_json)
    csv_files = templates(model)
    for name, template in csv_files.items():
        template.write(out / "tpl" / f"{name}.csv")
    base = (flow / "vpr_arch/k6_N10_tileable_40nm.xml").read_text()
    arch = vpr_arch(base, size, model, slicem)
    if mixed:
        # configure() is global: build everything of the XM tile, then go back
        configure(True)
        model_xm = Model(index_html, int_json)
        template = templates(model_xm)["clb"]
        template.opins = [as_clbm(p) for p in template.opins]
        template.ipin_rows = [as_clbm(p) for p in template.ipin_rows]
        template.ipin_cols = [as_clbm(p) for p in template.ipin_cols]
        template.cells = {tuple((k[0], as_clbm(k[1])) if len(k) == 2 else k for k in key): value
                          for key, value in template.cells.items()}
        template.write(out / "tpl" / "clbm.csv")
        arch = add_xm_columns(arch, vpr_arch(base, size, model_xm, True), size)
        configure(False)
    (out / "maps.yml").write_text(switch_block_map(size, mixed))
    (out / "arch.xml").write_text(arch)
    for name in ("s6_cell.v", "s6_logic.v"):
        shutil.copy(HERE / name, out / name)
    mlut = None
    if slicem or mixed:
        mlut = (out / "s6_mlut.v").resolve()
        mlut.write_text((HERE / "s6_lut6.v").read_text() + (HERE / "s6_mlut.v").read_text())
    openfpga_text = openfpga_arch((flow / "openfpga_arch/k6_frac_N10_40nm_openfpga.xml").read_text(),
                                  (out / "s6_cell.v").resolve(), (out / "s6_logic.v").resolve(), mlut)
    if mixed:      # the XL tile has no SLICEM; the XM one is added under its name
        openfpga_text = openfpga_text.replace(slices.annotations(True),
                                              slices.annotations() + as_clbm(slices.annotations(True)))
        openfpga_text = sub_once(r"</direct_connection>", '<direct name="carrym" circuit_model_name="direct_interc"/>'
                                 "</direct_connection>", openfpga_text)
    (out / "openfpga.xml").write_text(openfpga_text)

    print(f"channel width {WIDTH}, {len(model.wires)} wire muxes, {len(model.bends)} bends")
    print(f"routing wire mux inputs connected: {model.kept['routing wire']}")
    print(f"block input mux inputs connected: {pin_inputs(model)}; bounce-only pins: {len(model.bypass)}")
    for (what, why), count in sorted(model.dropped.items()):
        print(f"dropped from {what} muxes: {count} ({why})")
    return model


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for argument in ("index_html", "int_json", "openfpga", "out"):
        parser.add_argument(argument)
    parser.add_argument("--size", type=int, default=10)
    parser.add_argument("--slicem", action="store_true", help="make slice 0 of every tile a SLICEM")
    parser.add_argument("--mixed", action="store_true", help="alternate columns of SLICEM and SLICEL tiles")
    generate(**vars(parser.parse_args()))
