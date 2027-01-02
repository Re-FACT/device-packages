"""The iCE40 logic tile and its routing, from the tile class PLB_P01 of prjcombine.

A tile (PLB) has eight logic cells of a LUT4, a flip-flop and a carry, with one output
each. Its 32 local muxes hear the wires, the outputs of the tile and those of its eight
neighbours; every block input takes its signal from the locals alone.

The span wires of the hardware are bidirectional: a span4 passes five tiles, and any of
them can drive it. VPR and OpenFPGA need one driver at one end, so each span wire is two
chains of one-tile pieces here, one each way:

  hardware                                         model
  mux of the two end tiles (QUAD_x0, QUAD_x4)      the mux at the start of each chain
  logic output or span12 onto the wire, anywhere   a mux between two pieces, which takes that
                                                   source or the piece before
  no such source in a tile                         the pieces are joined, without a mux

A signal reaches the same tiles as in the hardware. But the two chains can carry two
signals where the hardware has one wire: the model has up to twice the routing capacity.

The local muxes are wires as well: a one-tile wire each, whose mux is the local mux and
which only the inputs of its own tile hear. As muxes inside the cluster they would be
chosen by the packer, before the routing, and in the hardware some outputs can not reach
half of the local muxes of some tiles. So the router has to choose them.

The outputs of the neighbours come over one-tile wires of their own, without a mux: to
the north and south, and from there on to the east and west for the diagonal ones.
"""
import itertools
import re

import database
import fabric
import memory
from fabric import comb_model, direct, ff_model, ff_pb, mux

LC = 8
SPAN = {"QUAD": 4, "LONG": 12}
HEADINGS = {"H": "EW", "V": "NS"}       # away from position 0, towards it
NEAR = 3 * LC                                   # lanes of the neighbours' outputs
FIRST = {"QUAD": NEAR, "LONG": NEAR + 4 * 12}   # lanes before those of the pieces
COUNT = {"QUAD": 12, "LONG": 2}                 # wires of a kind that start in a tile
LOCAL = NEAR + 4 * 12 + 12 * 2                  # lanes before those of the local muxes


def leaving(kind, axis, position, index, way):
    """The piece of a span wire that leaves the tile at a position, going away from
    position 0 (way 0) or towards it (way 1). None at the end of the wire."""
    step = SPAN[kind] - position if way else position
    if step == SPAN[kind]:
        return None
    return HEADINGS[axis][way], 1, FIRST[kind] + COUNT[kind] * step + index + 1


def coming(kind, axis, position, index, way):
    """The piece that comes in at a position, or None at the start of the wire."""
    before = position + 1 if way else position - 1
    return leaving(kind, axis, before, index, way) if 0 <= before <= SPAN[kind] else None


def span(name):
    """(kind, axis, position, index, in the next column) of a span wire, or None."""
    found = re.fullmatch(r"(QUAD|LONG)_([HV])(\d+)(_W)?\[(\d+)\]", name)
    return found and (found[1], found[2], int(found[3]), int(found[5]), bool(found[4]))


class Ice40(fabric.Fabric):
    name = "iCE40"
    lanes = {1: LOCAL + 4 * LC}
    chain = (0, 1)
    outputs = LC
    pad_step = 4
    cells = "lattice_cells.v"
    luts = ["lc.lut4"]
    modes = {"lc.ff": ("ice_ff", 5), "lc.carry": ("ice_carry", 2)}
    cell_ports = {"ice_ff": [("input", p) for p in "der"] + [("clock", "clk"), ("input", "gsr"), ("output", "q")],
                  "ice_carry": [("input", p) for p in ("i1", "i2", "ci")] + [("output", p) for p in ("co", "cx")]}

    def __init__(self, tile_class="BRAM_P01"):
        super().__init__()
        switchbox = database.body("switchbox INT", database.body("tile_class PLB_P01", database.text("ice40")))
        self.muxes = muxes = {name: [line.split("=")[0].strip() for line in inside.split("\n")] for name, inside in
                 re.findall(r"^\t+mux (\S+) @.*?\{\n(.*?)\n\t+\}$", switchbox, re.M | re.S)}
        self.neighbours()
        for name, sources in muxes.items():
            wire = span(name)
            if wire:
                kind, axis, position, index, _ = wire
                self.wires[leaving(kind, axis, position, index, position != 0)] = self.sources(
                    sources, "span wire", self.arriving)
            elif name.startswith("LOCAL"):
                self.wires[self.local(name)] = self.sources(sources, "local", self.arriving)
                self.hidden.add(self.local(name))
        self.pad_hears = {self.local(name) for name in muxes if name.startswith("LOCAL")}     # as in an I/O tile
        for target, source in re.findall(r"^\t+progbuf (\S+) = (\S+) @", switchbox, re.M):
            kind, axis, position, index, beside = span(target)
            if beside:
                self.dropped["span wire", "span wire of the next column"] += 1
                continue
            self.kept["span wire"] += 1
            for way in (0, 1):
                wire = leaving(kind, axis, position, index, way)
                if wire:
                    self.wires.setdefault(wire, set()).update(self.arriving(source))
        for kind, length in SPAN.items():       # join the pieces
            for axis, index, way in itertools.product("HV", range(COUNT[kind]), (0, 1)):
                for position in range(1, length):
                    wire = leaving(kind, axis, position, index, way)
                    before = (*coming(kind, axis, position, index, way), 1)
                    if wire in self.wires:
                        self.wires[wire].add(before)
                    else:
                        self.bends[wire] = before
        for i in range(LC):
            for k in range(4):
                self.sinks[f"i{k}_{i}"] = (f"lc[{i}:{i}].i[{k}:{k}]",
                                           self.sources(muxes[f"IMUX_LC_I{k}[{i}]"], "logic input", self.listening))
        for pin in ("CE", "RST"):
            target = f"lc[{LC - 1}:0].{ {'CE': 'e', 'RST': 'r'}[pin] }"
            self.sinks[pin.lower()] = (target, self.sources(muxes[f"IMUX_{pin}"], "control", self.listening))

        self.memory = memory.ice40(tile_class)

    def pin(self, name):
        return self.sources(self.muxes[name], "block RAM input", self.listening)

    def neighbours(self):
        for i in range(LC):
            north, south = ("N", 1, i + 1), ("S", 1, i + 1)
            self.wires[north] = self.wires[south] = {("out", i)}
            self.hidden |= {north, south}
            for heading in "EW":
                self.wires[heading, 1, i + 1] = {("out", i)}
                self.hidden.add((heading, 1, i + 1))
                self.bends[heading, 1, LC + i + 1] = (*north, 1)
                self.bends[heading, 1, 2 * LC + i + 1] = (*south, 1)

    @staticmethod
    def local(name):
        """The wire of a local mux. A westbound wire runs beside the tile it starts in."""
        group, index = map(int, re.fullmatch(r"LOCAL_(\d)\[(\d)\]", name).groups())
        return "W", 1, LOCAL + group * LC + index + 1

    def sources(self, names, what, find):
        found = set()
        for name in names:
            if name == "off" or name.startswith("TIE"):
                continue
            got = find(name)
            if not got:
                why = ("span wire of the next column" if span(name) else
                       "the carry, which has its own way in" if name == "SPECIAL_CI" else "global net")
                self.dropped[what, why] += 1
                continue
            self.kept[what] += 1
            found |= set(got)
        return found

    def arriving(self, name):
        """A source of a wire or local mux: an output, or the span wires that pass or end here."""
        output = re.fullmatch(r"OUT_LC\[(\d)\]", name)
        if output:
            return [("out", int(output[1]))]
        near = re.fullmatch(r"OUT_LC_([NS]|[EW][NS]?)\[(\d)\]", name)
        if near:            # named after the way the signal goes
            way, lane = near[1], int(near[2]) + 1
            return [(way[0], 1, {"N": LC, "S": 2 * LC}.get(way[1:], 0) + lane, 1)]
        wire = span(name)
        if not wire or wire[4]:
            return None
        kind, axis, position, index, _ = wire
        return [(*piece, 1) for way in (0, 1) if (piece := coming(kind, axis, position, index, way))]

    def listening(self, name):
        """A source of a block input mux: a local mux of the tile."""
        return [(*self.local(name), 1)] if name.startswith("LOCAL") else None

    def output_pin(self, number):
        return f"lc[{number}:{number}].o"

    def models(self):
        return (comb_model("ICE_CARRY", ("i1", "i2", "ci"), ("co", "cx")) + ff_model("ICE_FF", ("d", "e", "r")))

    def logic(self):
        ports = ('<input name="i" num_pins="4"/><input name="e" num_pins="1"/><input name="r" num_pins="1"/>'
                 '<input name="ci" num_pins="1"/><clock name="clk" num_pins="1"/>'
                 '<output name="o" num_pins="1"/><output name="co" num_pins="1"/>')
        carry = fabric.g.slices.comb_pb("carry", "ICE_CARRY", (("i1", 1), ("i2", 1), ("ci", 1)), (("co", 1), ("cx", 1)))
        wires = [direct(f"i{k}", f"lc.i[{k}:{k}]", f"lut4.in[{k}:{k}]") for k in range(3)]
        wires += [mux("i3", ["lc.i[3:3]", "carry.cx"], "lut4.in[3:3]", [("chain", "carry.cx")]),
                  direct("c1", "lc.i[1:1]", "carry.i1"), direct("c2", "lc.i[2:2]", "carry.i2"),
                  direct("ci", "lc.ci", "carry.ci", ["chain"]), direct("co", "carry.co", "lc.co", ["chain"]),
                  direct("d", "lut4.out", "ff.d", ["ble"]), mux("o", ["lut4.out", "ff.q"], "lc.o"),
                  direct("e", "lc.e", "ff.e"), direct("r", "lc.r", "ff.r"), direct("clk", "lc.clk", "ff.clk")]
        cell = (f'<pb_type name="lc" num_pb="{LC}">{ports}{fabric.g.slices.lut_leaf("lut4", 4)}{carry}'
                f'{ff_pb("ff", "ICE_FF", "der")}<interconnect>{"".join(wires)}</interconnect></pb_type>')
        chain = [direct("cin", "plb.cin", "lc[0:0].ci", ["chain"]),
                 direct("cout", f"lc[{LC - 1}:{LC - 1}].co", "plb.cout", ["chain"]),
                 f'<complete name="clks" input="plb.clk" output="lc[{LC - 1}:0].clk"/>']
        chain += [direct(f"c{i}", f"lc[{i - 1}:{i - 1}].co", f"lc[{i}:{i}].ci", ["chain"]) for i in range(1, LC)]
        chain += [direct(f"o{i}", f"lc[{i}:{i}].o", f"plb.O[{i}:{i}]") for i in range(LC)]
        return cell, chain
