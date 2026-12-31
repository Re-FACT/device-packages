#!/usr/bin/env python3
"""Write a VPR/OpenFPGA architecture and switch block templates whose tiles and
routing muxes follow the Spartan-7 CLB and INT switch box.

Usage: generate.py <OpenFPGA tree> <output directory> [--part <part> | --columns LM.. --rows N]

This is the Spartan-6 generator (docs/spartan6/spartan6_routing) with the data of
7-series; read its generate.py and slices.py first. What differs:

  - a CLB is two slices that both have the carry chain and the F7/F8 muxes: two
    SLICEL (tile clb, columns L), or a SLICEM and a SLICEL (tile clbm, columns M);
  - a storage element starts at an initial value of its own (INIT), not at the
    value that set/reset loads (SRVAL);
  - wires, per tile and direction:
      single                 L1
      double, quad, hex      L2; L4 (east, west); L6 (north, south)
      diagonal double        L1 vertical, then L1 horizontal
      diagonal hex           L1 horizontal, L4 vertical, L1 horizontal
    VPR gives every channel the same tracks, so the lanes that only the vertical
    or only the horizontal wires use are there in both, undriven in the other.
  - only the end of a wire is a source of a mux, never a tap on the way.

The long lines (LH, LV, LVB) are not modelled. Columns B and D (block RAM, DSP) are
in blocks.py; with them the rows have to be a multiple of 5.
"""
import argparse
import collections
import importlib.util
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPARTAN6 = HERE.parents[1] / "spartan6/spartan6_routing"


def load(path):
    """A private copy of a module, as this one changes the settings of the Spartan-6 ones."""
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


database = load(HERE / "database.py")
blocks = load(HERE / "blocks.py")
g = load(SPARTAN6 / "generate.py")
hard = load(SPARTAN6 / "hard.py")
slices = g.slices

# ---------------------------------------------------------------------------
# settings of the Spartan-6 modules

slices.FIELDS += ("init",)
slices.OWN_INIT = slices.SPLIT_CELLS = True
slices.CARRY_KINDS = {"slicel", "slicem"}
slices.MEMORY_KINDS = {"slicem"}
slices.PRIMITIVES = slices.primitives()

g.LENGTHS = (1, 2, 4, 6)
g.LANES = {1: 32, 2: 4, 4: 8, 6: 4}
g.WIDTH = WIDTH = sum(2 * length * lanes for length, lanes in g.LANES.items())
g.CHAINS = 2

hard.g = g
blocks.setup(hard)

# slices of a tile by SLICE number: (pb_type, index)
PLACES = {False: (("slicel", 0), ("slicel", 1)), True: (("slicem", 0), ("slicel", 0))}
# a block input mux is known by one number: IMUX 0..47, then BYP, then FAN
FIRST = {"IMUX_IMUX": 0, "IMUX_BYP": 48, "IMUX_FAN": 56}
MEMORY_TILE = False     # the tile being built; set by configure()
OUTPUT_PLACE = {}       # OUT number -> (pb_type, index, bit of its O)


def pin_number(wire):
    """The number of the mux of a block input wire, "sr0" or "sr1" for CTRL."""
    name, index = re.fullmatch(r"(\w+)\[(\d+)\]", wire).groups()
    if name == "IMUX_CTRL":
        return f"sr{index}"
    return FIRST[re.sub("_(SITE|BOUNCE)$", "", name)] + int(index)


def configure(memory):
    """Build for the tile with a SLICEM, or for the one without."""
    global MEMORY_TILE
    MEMORY_TILE = memory
    g.PIN_PLACE.clear()
    g.SINGLE.clear()
    OUTPUT_PLACE.clear()
    slices.SLICES = (("slicem", 0), ("slicel", 1)) if memory else (("slicel", 0),)
    for number in (0, 1):
        found = database.pins("CLBLM" if memory else "CLBLL", f"SLICE[{number}]")
        for pin, wire in found.items():
            if pin == "CLK":        # the one global clock
                continue
            letter = re.fullmatch(r"([ABCD])(\d|X|I|Q|MUX|)", pin)
            if wire.startswith("OUT"):
                place = 3 * "ABCD".index(letter[1]) + ("", "MUX", "Q").index(letter[2])
                OUTPUT_PLACE[int(re.search(r"\d+", wire)[0])] = (*PLACES[memory][number], place)
                continue
            if not letter:
                port, bit = pin, 0                               # SR, CE, WE
            elif letter[2].isdigit():
                port, bit = letter[1], int(letter[2]) - 1        # A1 is bit 0
            else:
                port, bit = {"X": "X", "I": "DI"}[letter[2]], "ABCD".index(letter[1])
            g.PIN_PLACE[pin_number(wire)] = (number, port, bit)
            if port in ("X", "CE", "DI", "WE"):
                g.SINGLE.append(pin_number(wire))


def slice_output(number):
    kind, index, bit = OUTPUT_PLACE[number]
    return f"{kind}[{index}:{index}].O[{bit}]"


def slice_pbs(memory):
    return (slices.slice_pb("slicem", True) + slices.slice_pb("slicel") if memory
            else slices.slice_pb("slicel", count=2))


def cluster_interconnect(model):
    text = []
    names = [f"{kind}[{index}:{index}]" for kind, index in PLACES[MEMORY_TILE]]
    for number, inputs in g.cluster_muxes(model):
        place, port, bit = g.PIN_PLACE[number]
        target = f"{names[place]}.{port}" + (f"[{bit}]" if port in ("A", "B", "C", "D", "X", "DI") else "")
        text.append(f'<complete name="m{number}" input="{" ".join(inputs)}" output="{target}"/>')
    text.append(f'<complete name="clks" input="clb.clk" output="{" ".join(f"{n}.clk" for n in names)}"/>')
    for i, name in enumerate(names):        # each slice is in a chain of its own, up the column
        text.append(slices.direct(f"cin{i}", f"clb.cin[{i}:{i}]", f"{name}.cin", ["chain"]))
        text.append(slices.direct(f"cout{i}", f"{name}.cout", f"clb.cout[{i}:{i}]", ["chain"]))
    text += [f'<direct name="o{number}" input="{slice_output(number)}" output="clb.O[{number}]"/>'
             for number in sorted(OUTPUT_PLACE)]
    return "".join(text)


g.slice_output, g.slice_pbs, g.cluster_interconnect = slice_output, slice_pbs, cluster_interconnect


# ---------------------------------------------------------------------------
# routing

# class of a wire -> its pieces: (length of the piece, first lane). A piece turns
# to the next heading of the wire; E/W and N/S wires have lanes of their own.
def pieces(direction, kind, index):
    """The segments of a wire, in order, each (heading, length, lane)."""
    if len(set(direction)) == 1:
        length = {"SNG": 1, "DBL": 2, "QUAD": 4, "HEX": 6}[kind]
        return [(direction[0], length, index + 1)]
    vertical, horizontal = direction
    up, across = "EW".index(horizontal), "NS".index(vertical)       # which of the two diagonals
    if kind == "DBL":
        return [(vertical, 1, 9 + 4 * up + index), (horizontal, 1, 9 + 4 * across + index)]
    assert kind == "HEX", (kind, direction)
    return [(horizontal, 1, 17 + 4 * across + index), (vertical, 4, 1 + 4 * up + index),
            (horizontal, 1, 25 + 4 * across + index)]


WIRE = re.compile(r"(SNG|DBL|QUAD|HEX)_([NSEW]+)(\d)(?:\[(\d)\]|_([NS])(\d))$")


def check_steps():
    """The pieces above against the tile by tile description of the database."""
    for kind, directions in (("SNG", "N S E W"), ("DBL", "NN SS EE WW NE NW SE SW"), ("QUAD", "EE WW"),
                             ("HEX", "NN SS NE NW SE SW")):
        for direction in directions.split():
            walked = "".join(heading * length for heading, length, _ in pieces(direction, kind, 0))
            assert walked == database.steps(f"{kind}_{direction}"), (kind, direction, walked)


def unmodelled(name):
    if WIRE.match(name):
        return "wire end in the row above or below"
    if re.match(r"IMUX_(BYP|FAN)_BOUNCE_", name):
        return "bounce from the row above or below"
    if re.match(r"(LH|LV|LVB)\[", name):
        return "long line"
    return "constant, clock or global fan-out net"


class Model(g.Model):
    """The switch box, as in the Spartan-6 generator. Lanes 3 and 4 of the singles
    start in the row next to their mux and are heard from there as well as from
    their own row. Here they start in the row of the mux."""

    def __init__(self):
        self.wires, self.pins, self.bypass, self.bends, self.halves = {}, {}, {}, {}, set()
        self.dropped, self.kept = collections.Counter(), collections.Counter()
        muxes = database.muxes()
        for name, sources in muxes.items():
            wire = WIRE.match(name)
            if wire:
                parts = pieces(wire[2], wire[1], int(wire[4] or wire[6]))
                assert parts[0] not in self.wires, name
                self.wires[parts[0]] = self._sources(sources, "routing wire")
                for first, second in zip(parts, parts[1:]):
                    self.bends[second] = first + (first[1],)
                self.halves |= set(parts) if len(parts) > 1 else set()
            elif name.startswith(("IMUX_IMUX", "IMUX_BYP", "IMUX_FAN", "IMUX_CTRL")):
                number = pin_number(name)
                if number in g.PIN_PLACE:
                    self.pins[number] = self._sources(sources, g.kind_of(number))
        bounces = {s[1] for found in self.pins.values() for s in found if s[0] == "bounce"}
        inverse = {pin_number(name): name for name in muxes if name.startswith(("IMUX_BYP", "IMUX_FAN"))}
        while bounces - set(self.pins) - set(self.bypass):      # a bounce can come from another
            for number in sorted(bounces - set(self.pins) - set(self.bypass)):
                self.bypass[number] = {s for s in self._sources(muxes[inverse[number]], "bounce-only pin")
                                       if s[0] not in ("bounce", "out")}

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
        if name.startswith("OUT["):
            return ("out", int(name[4:-1]))
        if re.fullmatch(r"IMUX_(BYP|FAN)_BOUNCE\[\d+\]", name):
            return ("bounce", pin_number(name))
        wire = WIRE.match(name)
        if not wire or wire[5] and not (wire[1] == "SNG" and wire[5] + wire[6] in ("N3", "S4")):
            return None
        last = pieces(wire[2], wire[1], int(wire[4] or wire[6]))[-1]
        # SNG_N0_N3 and SNG_S0_S4 are heard at their mux: they turn back into its row
        assert int(wire[3]) == {"SNG": 1, "DBL": 2, "QUAD": 4, "HEX": 6}[wire[1]] or name in ("SNG_N0_N3", "SNG_S0_S4"), name
        return last + (last[1],)


# ---------------------------------------------------------------------------

def tile_architecture(base, memory, rows):
    configure(memory)
    model = Model()
    return model, g.vpr_arch(base, rows, model, memory)


def generate(openfpga, out, columns, rows, quiet=False, holes=()):
    """Write the fabric with these column types into out and return the two models.
    holes: areas with routing only, as in database.Device."""
    assert set(columns) <= set(hard.TILES) and {"M", "L"} <= set(columns), columns
    assert not set(columns) & set("BD") or rows % blocks.HEIGHT == 0, rows
    check_steps()
    out, flow = Path(out), Path(openfpga) / "openfpga_flow"
    (out / "tpl").mkdir(parents=True, exist_ok=True)
    base = (flow / "vpr_arch/k6_N10_tileable_40nm.xml").read_text()

    model_m, arch_m = tile_architecture(base, True, rows)
    template = g.templates(model_m)["clb"]
    for name in ("opins", "ipin_rows", "ipin_cols"):
        setattr(template, name, [g.as_clbm(p) for p in getattr(template, name)])
    template.cells = {tuple((k[0], g.as_clbm(k[1])) if len(k) == 2 else k for k in key): value
                      for key, value in template.cells.items()}
    template.write(out / "tpl/clbm.csv")
    annotations_m = slices.annotations(True)

    model, arch = tile_architecture(base, False, rows)
    for name, template in g.templates(model).items():
        template.write(out / "tpl" / f"{name}.csv")
    annotations = slices.annotations(False)
    (out / "maps.yml").write_text(hard.switch_block_map(columns, rows, holes))

    # the clbm tile, its block, its carry chains and the RAM primitives
    for pattern in (r'<tile name="clb".*?</tile>',
                    r'<pb_type name="clb">.*</pb_type>(?=\s*<!-- Define general purpose logic block \(CLB\) ends)'):
        arch = g.sub_once(pattern, re.search(pattern, arch, re.S)[0]
                          + g.as_clbm(re.search(pattern, arch_m, re.S)[0]), arch)
    directs = "".join(f'<direct name="{name}" from_pin="clbm.cout{bits}" to_pin="clbm.cin{bits}" '
                      'x_offset="0" y_offset="1" z_offset="0"/>' for name, bits in g.carry_directs("clbm", "carrym"))
    arch = g.sub_once("</directlist>", directs + "</directlist>", arch)
    arch = g.sub_once("</models>", slices.memory_models() + "</models>", arch)
    arch = g.sub_once(r"<fixed_layout.*?</fixed_layout>", hard.layout(columns, rows, holes), arch)

    cells = {"s7_cell.v": (HERE / "s7_cell.v").read_text(),
             "s7_logic.v": (SPARTAN6 / "s6_logic.v").read_text(),
             "s7_mlut.v": (SPARTAN6 / "s6_lut6.v").read_text() + (SPARTAN6 / "s6_mlut.v").read_text()}
    for name, text in cells.items():
        (out / name).write_text(rename(text))
    # tile annotations are swapped as text, so give openfpga_arch() the ones of clb
    slices.SLICES = (("slicel", 0),)
    fabric = g.openfpga_arch((flow / "openfpga_arch/k6_frac_N10_40nm_openfpga.xml").read_text(),
                             *((out / name).resolve() for name in cells))
    fabric = g.sub_once(re.escape(slices.annotations(True)), annotations + g.as_clbm(annotations_m), fabric)
    fabric = g.sub_once("</direct_connection>", "".join(
        f'<direct name="{name}" circuit_model_name="direct_interc"/>' for name, _ in g.carry_directs("clbm", "carrym"))
        + "</direct_connection>", fabric)
    # an unused mux gives the inverse of its constant input: 1, as in the hardware
    assert fabric.count('const_input_val="1"') == 3
    fabric = fabric.replace('const_input_val="1"', 'const_input_val="0"')
    configure(False)
    arch, fabric = blocks.add(hard, slices.direct, database, model, database.muxes(), out, columns, arch, fabric)
    (out / "arch.xml").write_text(rename(arch))
    (out / "openfpga.xml").write_text(rename(fabric))

    if not quiet:
        print(f"{len(columns)} x {rows}, channel width {WIDTH}, {len(model.wires)} wire muxes, {len(model.bends)} bends")
        print(f"routing wire mux inputs connected: {model.kept['routing wire']}")
        for name, found in (("clb", model), ("clbm", model_m)):
            configure(found is model_m)
            print(f"{name}: block input mux inputs connected: {g.pin_inputs(found)}; bounce-only pins: {len(found.bypass)}")
        for (what, why), count in sorted(model_m.dropped.items()):
            print(f"dropped from {what} muxes: {count} ({why})")
    return model, model_m


def rename(text):
    """The cells under names of this family."""
    return re.sub(r"\bs6_", "s7_", text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("openfpga")
    parser.add_argument("out")
    parser.add_argument("--part")
    parser.add_argument("--columns", default="LMBLMDLM")
    parser.add_argument("--rows", type=int, default=10)
    options = parser.parse_args()
    if options.part:
        found = database.device(options.part)
        generate(options.openfpga, options.out, found.columns, found.rows, holes=found.holes)
    else:
        generate(options.openfpga, options.out, options.columns, options.rows)
