"""The ECP5 logic tile and its routing, from the tile class INT_PLC of prjcombine.

A tile (PLC2) has four slices of two LUT4, two flip-flops, two carry bits and a mux
that joins the LUTs to one of five inputs (PFUMX). The wires have one driver each, and
all turns are made in the muxes:

  X1  one tile, 2 per heading      X2  two tiles, 8; heard on the way too
  X6  six tiles, 4; heard after three and six

The eight X0 wires stay in the tile: they are its local muxes, here one-tile wires like
X1 in lanes 3 to 10. A westbound wire runs beside the tile it starts in.
The carry chain runs along the row, to the east.
"""
import re

import database
import fabric
import memory
from fabric import comb_model, direct, ff_model, ff_pb, mux

SLICES = 4
LUTS = 2 * SLICES
LOCALS = {f"X0_{h}{i}": ("W", 1, 3 + 2 * k + i) for k, h in enumerate("WESN") for i in (0, 1)}


class Ecp5(fabric.Fabric):
    name = "ECP5"
    lanes = {1: 2 + len(LOCALS), 2: 8, 6: 4}
    chain = (1, 0)
    outputs = 2 * LUTS          # F0..F7, Q0..Q7
    cells = "lattice_cells.v"
    luts = ["slice.lut4"]
    modes = {"slice.ff": ("ecp_ff", 5), "slice.carry": ("ecp_carry", 1), "slice.pfumx": ("ecp_mux2", 0)}
    cell_ports = {"ecp_ff": [("input", p) for p in "der"] + [("clock", "clk"), ("input", "gsr"), ("output", "q")],
                  "ecp_carry": [("input", p) for p in ("s", "di", "ci")] + [("output", p) for p in ("o", "co")],
                  "ecp_mux2": [("input", p) for p in ("i0", "i1", "s")] + [("output", "o")]}

    def __init__(self):
        super().__init__()
        switchbox = database.body("switchbox INT", database.body("tile_class INT_PLC", database.text("ecp5")))
        self.muxes = muxes = {name: text.split(" | ") for name, text in re.findall(r"^\t+mux (\S+) = (.*);$", switchbox, re.M)}
        for name, sources in muxes.items():
            wire = re.fullmatch(r"X([126])_([NSEW])(\d)_0", name)
            if wire:
                self.wires[wire[2], int(wire[1]), int(wire[3]) + 1] = self.sources(sources, "routing wire", self.arriving)
            elif name in LOCALS:
                self.wires[LOCALS[name]] = self.sources(sources, "local", self.arriving)
        self.hidden = self.pad_hears = set(LOCALS.values())
        for i in range(LUTS):
            place, half = divmod(i, 2)
            for letter in "ABCDM":
                self.sinks[f"{letter.lower()}{i}"] = (
                    f"slice[{place}:{place}].{letter.lower()}[{half}:{half}]",
                    self.sources(muxes[f"IMUX_{letter}{i}"], "M" if letter == "M" else "LUT input", self.listening))
        for i in range(SLICES):
            self.sinks[f"ce{i}"] = (f"slice[{i}:{i}].e", self.sources(muxes[f"IMUX_CE{i}"], "CE", self.listening))
            # each slice takes one of the two LSR signals of the tile. Here the two muxes
            # are one in every slice
            both = [s for name in muxes[f"IMUX_MUXLSR{i}"] for s in muxes[name]]
            self.sinks[f"lsr{i}"] = (f"slice[{i}:{i}].r", self.sources(both, "LSR", self.listening))

        self.memory = memory.ecp5()

    def pin(self, name):
        return self.sources(self.muxes[name], "block RAM input", self.listening)

    def sources(self, names, what, find):
        found = set()
        for name in names:
            source = find(name)
            if isinstance(source, str):
                self.dropped[what, source] += 1
            else:
                self.kept[what] += 1
                found.add(source)
        return found

    def arriving(self, name):
        output = re.fullmatch(r"OUT_([FQ])(\d)", name)
        if output:
            return ("out", int(output[2]) + LUTS * (output[1] == "Q"))
        wire = re.fullmatch(r"X([126])_([NSEW])(\d)_(\d)", name)
        if not wire:
            return "global clock net"
        return (wire[2], int(wire[1]), int(wire[3]) + 1, int(wire[4]))

    def listening(self, name):
        if name in LOCALS:
            return (*LOCALS[name], 1)
        source = self.arriving(name)
        if isinstance(source, str) or source[0] == "out":
            return source
        heading, length, lane, tap = source
        # a westbound or southbound wire runs beside the tile it starts in, and not beside
        # the one it ends in: a pin hears it one tile before the tap with that number
        if tap == 0:
            if heading in "EN":
                return "wire at its own mux"
            tap = 1
        if heading == "S" and tap > 1:
            return "southbound wire past its first tile (VPR template gap)"
        return (heading, length, lane, tap)

    def output_pin(self, number):
        bit = number % LUTS
        return f"slice[{bit // 2}:{bit // 2}].{'fq'[number // LUTS]}[{bit % 2}:{bit % 2}]"

    def models(self):
        return (comb_model("ECP_CARRY", ("s", "di", "ci"), ("o", "co")) + comb_model("ECP_PFUMX", ("i0", "i1", "s"), ("o",))
                + ff_model("ECP_FF", ("d", "e", "r")))

    def logic(self):
        ports = "".join(f'<input name="{p}" num_pins="2"/>' for p in "abcdm")
        ports += ('<input name="e" num_pins="1"/><input name="r" num_pins="1"/><input name="ci" num_pins="1"/>'
                  '<clock name="clk" num_pins="1"/><output name="f" num_pins="2"/><output name="q" num_pins="2"/>'
                  '<output name="co" num_pins="1"/>')
        pb = fabric.g.slices.comb_pb
        blocks = (fabric.g.slices.lut_leaf("lut4", 4, 2)
                  + pb("carry", "ECP_CARRY", (("s", 1), ("di", 1), ("ci", 1)), (("o", 1), ("co", 1)), 2)
                  + pb("pfumx", "ECP_PFUMX", (("i0", 1), ("i1", 1), ("s", 1)), (("o", 1),))
                  + ff_pb("ff", "ECP_FF", "der", 2))
        wires = [direct("s0", "slice.m[0:0]", "pfumx.s"), direct("ci", "slice.ci", "carry[0:0].ci", ["chain"]),
                 direct("c", "carry[0:0].co", "carry[1:1].ci", ["chain"]),
                 direct("co", "carry[1:1].co", "slice.co", ["chain"])]
        for i in (0, 1):
            wires += [direct(f"{p}{i}", f"slice.{p}[{i}:{i}]", f"lut4[{i}:{i}].in[{k}:{k}]") for k, p in enumerate("abcd")]
            wires += [direct(f"s{i}c", f"lut4[{i}:{i}].out", f"carry[{i}:{i}].s", ["chain"]),
                      direct(f"di{i}", f"slice.a[{i}:{i}]", f"carry[{i}:{i}].di"),
                      direct(f"p{i}", f"lut4[{i}:{i}].out", f"pfumx.i{i}", ["pfu"])]
            result = [f"lut4[{i}:{i}].out", f"carry[{i}:{i}].o"] + ["pfumx.o"] * (i == 0)
            wires += [mux(f"f{i}", result, f"slice.f[{i}:{i}]"), mux(f"ffd{i}", result + [f"slice.m[{i}:{i}]"], f"ff[{i}:{i}].d"),
                      direct(f"q{i}", f"ff[{i}:{i}].q", f"slice.q[{i}:{i}]")]
        wires += [f'<complete name="{p}" input="slice.{p}" output="ff[1:0].{p}"/>' for p in ("e", "r", "clk")]
        cell = (f'<pb_type name="slice" num_pb="{SLICES}">{ports}{blocks}'
                f'<interconnect>{"".join(wires)}</interconnect></pb_type>')
        last = SLICES - 1
        outer = [direct("cin", "plb.cin", "slice[0:0].ci", ["chain"]), direct("cout", f"slice[{last}:{last}].co", "plb.cout", ["chain"]),
                 f'<complete name="clks" input="plb.clk" output="slice[{last}:0].clk"/>']
        outer += [direct(f"c{i}", f"slice[{i - 1}:{i - 1}].co", f"slice[{i}:{i}].ci", ["chain"]) for i in range(1, SLICES)]
        outer += [direct(f"o{n}", self.output_pin(n), f"plb.O[{n}:{n}]") for n in range(self.outputs)]
        return cell, outer
