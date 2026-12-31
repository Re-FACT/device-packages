#!/usr/bin/env python3
"""Add block RAM and DSP columns to the fabric generate.py writes.

The device is a row of column types, as in the Spartan-6 parts: M (SLICEM and
SLICEX tiles), L (SLICEL and SLICEX), B (block RAM) and D (DSP). A RAM or DSP
block is four tiles tall; each of its rows has a switch box like a logic tile,
with one switch block template per row.

Pins. Which switch box input mux (or output) of which row each pin of a block
is comes from the prjcombine database (spartan6.txt, tile classes BRAM and
DSP). An input is one tile pin, on top (east/west wires) or on the right
(north/south wires). Not two equivalent ones as in the logic tile: OpenFPGA's
pb_pin_fixup only corrects the pins of a tile's bottom row, so a net the router
moves to the other pin of an upper row is lost in the bitstream. Bounces and the
block's own outputs as mux inputs are left out. Every clock pin is the one
global clock. A design must drive every input of a block: an unused routing mux
reads 0.

A block RAM site is one RAMB16 or two RAMB8, one on each 9 Kb half with that
half's pins. The database gives the pins of the halves, not how a 16 Kb port
uses them, so this is assumed: data 0..15 and parity 0..1 on BRAM[0], the upper
halves on BRAM[1]; address 0..12 on BRAM[0], address 13 on ADDR[0] of BRAM[1];
write enables 0..1 and 2..3 likewise; EN, RST and REGCE on BRAM[0].

The configuration of a block is one EBLIF parameter, ".param MODE <bits>",
which bitstream_setting.xml hands to the bitstream (bit 0 first).
"""
import collections
import importlib.util
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("generate", HERE / "generate.py")
g = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g)

HEIGHT = 4
TILES = {"M": "clbm", "L": "clb", "B": "ramb16", "D": "dsp48a1"}
PRIMITIVE = {"ramb16": "RAMB16", "dsp48a1": "DSP48A1"}
MODE_BITS = {"ramb16": 37, "dsp48a1": 13}   # of the circuit; a primitive's MODE is 12 or 13
DATABASE = HERE.parent / "prjcombine/spartan6.txt"
# another family (docs/spartan7) sets these too: the input wires a block can have, and
# the files of the circuit of a block, the top module last
INPUT_KINDS = ("IMUX_LOGICIN", "IMUX_SR")
SOURCES = {"ramb16": [HERE / f"s6_{c}.v" for c in ("ramb16", "ramb8", "bram")], "dsp48a1": [HERE / "s6_dsp48a1.v"]}


def mux_name(kind, number):
    """The mux behind an input wire of a block."""
    return f"{kind}[{number}]"


def database_pins(path, tile):
    """{(bel, pin): (row, mux kind, number)} of a tile class of the database."""
    return read_pins(Path(path).read_text(), tile)


def read_pins(text, tile):
    lines = text.split("\n")
    start = next(i for i, line in enumerate(lines) if line.strip() == f"tile_class {tile} {{")
    depth, bel, pins = 0, None, {}
    for line in lines[start:]:
        depth += line.count("{") - line.count("}")
        found = re.match(r"\s*bel\s+(\S+)\s*\{", line)
        if found:
            bel = found[1]
        found = re.match(r"\s*(?:input|output)\s+([\w\[\]]+)\s*=\s*\^?CELL\[(\d)\]\.(\w+)\[(\d+)\]", line)
        if found:
            pins[bel, found[1]] = (int(found[2]), found[3], int(found[4]))
        if depth == 0:
            break
    return pins


class Primitive:
    """A primitive a site can be packed with. ports: primitive port -> (block
    port, first bit, width). offset: where its MODE goes in the circuit's mode
    bits; default: those bits with every MODE zero."""

    def __init__(self, mode, pb, model, ports, offset, default):
        self.mode, self.pb, self.model, self.ports = mode, pb, model, ports
        self.offset, self.default = offset, default


class Block:
    """A hard block: inputs and outputs map a port to one (row, kind, number) a
    bit; cascades map a port to its width and go straight to the block above.
    primitives: what a netlist instantiates, when that is not the block itself."""

    def __init__(self, name, inputs, outputs, cascades=(), primitives=()):
        self.name, self.inputs, self.outputs, self.cascades = name, inputs, outputs, list(cascades)
        self.primitives = list(primitives)
        self.mode_bits = MODE_BITS[name]
        self.sides = {}      # input signal -> side of its tile pin; row_templates sets it

    def signals(self):
        """Yield (tile port of one input bit, port, bit, place)."""
        for port, places in self.inputs.items():
            for bit, place in enumerate(places):
                yield f"{port}_{bit}", port, bit, place

    def all_inputs(self):
        """(port, width) of every input of the primitive, cascades included."""
        return ([(p, len(places)) for p, places in self.inputs.items()]
                + [(source_in, width) for source_in, _, width in self.cascades])

    def all_outputs(self):
        return ([(p, len(places)) for p, places in self.outputs.items()]
                + [(source_out, width) for _, source_out, width in self.cascades])


# width of a RAMB16 port, half of it for a RAMB8 (address: one bit less)
RAM_PORTS = {"en": 1, "we": 4, "rst": 1, "regce": 1, "addr": 14, "di": 32, "dip": 4}
RAM_HALF = {"en": 1, "we": 2, "rst": 1, "regce": 1, "addr": 13, "di": 16, "dip": 2}


def ram_primitives():
    bits = MODE_BITS["ramb16"]
    split = "0" * 12 + "1" + "0" * (bits - 13)
    found = []
    for mode, pb, model, widths, half, offset, default in (
            ("ramb16", "prim", "RAMB16", RAM_PORTS, 0, 0, "0" * bits),
            ("ramb8", "lower", "RAMB8", RAM_HALF, 0, 13, split),
            ("ramb8", "upper", "RAMB8", RAM_HALF, 1, 25, split)):
        ports = {}
        for x in "ab":
            for name, width in widths.items():
                ports[f"{name}{x}"] = (f"{name}{x}", half * width, width)
            data = 32 if model == "RAMB16" else 16
            ports[f"do{x}"] = (f"do{x}", half * data, data)
            ports[f"dop{x}"] = (f"dop{x}", half * data // 8, data // 8)
        found.append(Primitive(mode, pb, model, ports, offset, default))
    return found


def ramb16(database=DATABASE):
    """The block RAM site; its ports carry both halves, the lower one first."""
    pins = database_pins(database, "BRAM")
    inputs, outputs = {}, {}
    for x in "ab":
        upper = x.upper()

        def both(name, width=None):
            """The pins of BRAM[0], then those of BRAM[1]."""
            names = [f"{name}{upper}"] if width is None else [f"{name}{upper}[{i}]" for i in range(width)]
            return [pins[f"BRAM[{half}]", n] for half in (0, 1) for n in names]

        inputs[f"en{x}"] = both("EN")
        inputs[f"we{x}"] = both("WE", 2)
        inputs[f"rst{x}"] = both("RST")
        inputs[f"regce{x}"] = both("REGCE")
        inputs[f"addr{x}"] = both("ADDR", 13)
        inputs[f"di{x}"] = both("DI", 16)
        inputs[f"dip{x}"] = both("DIP", 2)
        outputs[f"do{x}"] = both("DO", 16)
        outputs[f"dop{x}"] = both("DOP", 2)
    return Block("ramb16", inputs, outputs, primitives=ram_primitives())


def dsp48a1(database=DATABASE):
    pins = database_pins(database, "DSP")

    def port(name, width=None):
        return [pins["DSP", name]] if width is None else [pins["DSP", f"{name}[{i}]"] for i in range(width)]

    inputs = {name.lower(): port(name, width) for name, width in
              (("A", 18), ("B", 18), ("C", 48), ("D", 18), ("OPMODE", 8))}
    for name in ("CEA", "CEB", "CEC", "CED", "CEM", "CEP", "CEOPMODE", "CECARRYIN",
                 "RSTA", "RSTB", "RSTC", "RSTD", "RSTM", "RSTP", "RSTOPMODE", "RSTCARRYIN"):
        inputs[name.lower()] = port(name)
    outputs = {"m": port("M", 36), "p": port("P", 48), "carryoutf": port("CARRYOUTF")}
    return Block("dsp48a1", inputs, outputs,
                 [("bcin", "bcout", 18), ("pcin", "pcout", 48), ("carryin", "carryout", 1)])


# ---------------------------------------------------------------------------
# VPR

def model_xml(name, inputs, outputs):
    ports = "".join(f'<port name="{p}" clock="clk"/>' for p, _ in inputs)
    outs = "".join(f'<port name="{p}" clock="clk"/>' for p, _ in outputs)
    return (f'<model name="{name}"><input_ports><port name="clk" is_clock="1"/>{ports}</input_ports>'
            f'<output_ports>{outs}</output_ports></model>')


def vpr_models(block):
    """One model per primitive, and the physical cell of a block that has modes."""
    if not block.primitives:
        return model_xml(PRIMITIVE[block.name], block.all_inputs(), block.all_outputs())
    models = {"s6_bram": (block.all_inputs(), block.all_outputs())}
    for primitive in block.primitives:
        models[primitive.model] = primitive_ports(block, primitive)
    return "".join(model_xml(name, *ports) for name, ports in models.items())


def primitive_ports(block, primitive):
    """(inputs, outputs) of a primitive as (port, width)."""
    outputs = {port for port, _ in block.all_outputs()}
    return tuple([(port, width) for port, (to, _, width) in primitive.ports.items() if (to in outputs) == out]
                 for out in (False, True))


def block_ports(block):
    """The ports of the tile and of its complex block: VPR wants them alike."""
    ports = "".join(f'<input name="{signal}" num_pins="1" equivalent="none"/>' for signal, _, _, _ in block.signals())
    ports += "".join(f'<output name="{port}" num_pins="{len(places)}" equivalent="none"/>'
                     for port, places in block.outputs.items())
    ports += '<clock name="clk" num_pins="1"/>'
    return ports + "".join(f'<input name="{source_in}" num_pins="{width}" equivalent="none"/>'
                           f'<output name="{source_out}" num_pins="{width}" equivalent="none"/>'
                           for source_in, source_out, width in block.cascades)


def vpr_tile(block):
    name = block.name
    sides = {(side, row): [] for side in ("top", "right", "left", "bottom") for row in range(HEIGHT)}
    for signal, _, _, (row, _, _) in block.signals():
        sides[block.sides[signal], row].append(f"{name}.{signal}")
    count = [0] * HEIGHT
    for port, places in block.outputs.items():
        for bit, (row, _, _) in enumerate(places):
            sides[("top", "right")[count[row] % 2], row].append(f"{name}.{port}[{bit}]")
            count[row] += 1
    sides["top", 0].append(f"{name}.clk")
    overrides = ""
    for source_in, source_out, width in block.cascades:
        sides["right", 0].append(f"{name}.{source_in}")
        sides["top", HEIGHT - 1].append(f"{name}.{source_out}")
        overrides += "".join(f'<fc_override port_name="{p}" fc_type="frac" fc_val="0"/>'
                             for p in (source_in, source_out))
    locations = "".join(f'<loc side="{side}" yoffset="{row}">{" ".join(found)}</loc>'
                        for (side, row), found in sides.items() if found)
    return (f'<tile name="{name}" height="{HEIGHT}"><sub_tile name="{name}">'
            f'<equivalent_sites><site pb_type="{name}"/></equivalent_sites>{block_ports(block)}'
            f'<fc in_type="frac" in_val="0.15" out_type="frac" out_val="0.10">{overrides}</fc>'
            f'<pinlocations pattern="custom">{locations}</pinlocations></sub_tile></tile>')


def primitive_pb(name, model, inputs, outputs):
    text = '<clock name="clk" num_pins="1"/>'
    for port, width in inputs:
        text += f'<input name="{port}" num_pins="{width}"/><T_setup value="100e-12" port="{name}.{port}" clock="clk"/>'
    for port, width in outputs:
        text += (f'<output name="{port}" num_pins="{width}"/>'
                 f'<T_clock_to_Q max="1e-9" port="{name}.{port}" clock="clk"/>')
    return f'<pb_type name="{name}" blif_model=".subckt {model}" num_pb="1">{text}</pb_type>'


def wiring(block, pb, ports):
    """Directs between the block's pins and the primitive pb. ports as Primitive's."""
    text = f'<direct name="clk_{pb}" input="{block.name}.clk" output="{pb}.clk"/>'
    outputs = {port for port, _ in block.all_outputs()}
    bits = {(port, bit): signal for signal, port, bit, _ in block.signals()}
    for port, (to, first, width) in ports.items():
        if to in outputs:
            text += (f'<direct name="o_{pb}_{port}" input="{pb}.{port}" '
                     f'output="{block.name}.{to}[{first + width - 1}:{first}]"/>')
        else:
            text += "".join(f'<direct name="i_{pb}_{port}_{i}" input="{block.name}.{bits[to, first + i]}" '
                            f'output="{pb}.{port}[{i}]"/>' for i in range(width))
    return text


def vpr_modes(block):
    """A block with modes: the physical cell, and the primitives it can be."""
    same = {port: (port, 0, width) for port, width in block.all_inputs() + block.all_outputs()}
    text = (f'<mode name="physical" disable_packing="true">'
            f'{primitive_pb("prim", "s6_bram", block.all_inputs(), block.all_outputs())}'
            f'<interconnect>{wiring(block, "prim", same)}</interconnect></mode>')
    for mode in dict.fromkeys(p.mode for p in block.primitives):
        inside = [p for p in block.primitives if p.mode == mode]
        text += (f'<mode name="{mode}">'
                 + "".join(primitive_pb(p.pb, p.model, *primitive_ports(block, p)) for p in inside)
                 + f'<interconnect>{"".join(wiring(block, p.pb, p.ports) for p in inside)}</interconnect></mode>')
    return f'<pb_type name="{block.name}">{block_ports(block)}{text}</pb_type>'


def vpr_block(block):
    """The complex block: one primitive, wired to the pins, or the modes."""
    if block.primitives:
        return vpr_modes(block)
    name = block.name
    inner, wires = '<clock name="clk" num_pins="1"/>', f'<direct name="clk" input="{name}.clk" output="prim.clk"/>'
    for signal, port, bit, _ in block.signals():
        wires += f'<direct name="i_{signal}" input="{name}.{signal}" output="prim.{port}[{bit}]"/>'
    for port, width in block.all_inputs():
        inner += f'<input name="{port}" num_pins="{width}"/>'
        inner += f'<T_setup value="100e-12" port="prim.{port}" clock="clk"/>'
    for port, width in block.all_outputs():
        inner += f'<output name="{port}" num_pins="{width}"/>'
        inner += f'<T_clock_to_Q max="1e-9" port="prim.{port}" clock="clk"/>'
        wires += f'<direct name="o_{port}" input="prim.{port}" output="{name}.{port}"/>'
    for source_in, _, _ in block.cascades:
        wires += f'<direct name="i_{source_in}" input="{name}.{source_in}" output="prim.{source_in}"/>'
    return (f'<pb_type name="{name}">{block_ports(block)}<pb_type name="prim" blif_model=".subckt {PRIMITIVE[name]}" num_pb="1">'
            f'{inner}</pb_type><interconnect>{wires}</interconnect></pb_type>')


def cascade_directs(block):
    """(direct name, source port, sink port, bit range) of every cascade. A bus is
    two directs, bit 0 and the rest: VPR 9 makes no placement macro from a direct
    of more than one bit, and would put a slice above the one that reads it."""
    for source_in, source_out, width in block.cascades:
        name = f"{block.name}_{source_out}"
        yield name, source_out, source_in, "0:0"
        if width > 1:
            yield f"{name}_rest", source_out, source_in, f"{width - 1}:1"


def layout(columns, rows, holes=()):
    """holes: (first column, last column, first row, last row) of areas with routing only,
    counted from 0 inside the I/O ring."""
    width, height = len(columns) + 4, rows + 4
    ring = "".join(f'<single type="EMPTY" x="{x}" y="{y}" priority="110"/>'
                   for x in (1, width - 2) for y in (1, height - 2))
    regions = "".join(f'<region type="{TILES[kind]}" startx="{x}" endx="{x}" starty="2" endy="{rows + 1}" priority="10"/>'
                      for x, kind in enumerate(columns, 2))
    regions += "".join(f'<region type="EMPTY" startx="{x0 + 2}" endx="{x1 + 2}" starty="{y0 + 2}" endy="{y1 + 2}" '
                       'priority="20"/>' for x0, x1, y0, y1 in holes)
    return (f'<fixed_layout name="t" width="{width}" height="{height}">'
            f'<row type="io" starty="1" priority="100"/><row type="io" starty="{height - 2}" priority="100"/>'
            f'<col type="io" startx="1" priority="100"/><col type="io" startx="{width - 2}" priority="100"/>'
            f'{ring}<row type="EMPTY" starty="0" priority="111"/><row type="EMPTY" starty="{height - 1}" priority="111"/>'
            f'<col type="EMPTY" startx="0" priority="111"/><col type="EMPTY" startx="{width - 1}" priority="111"/>'
            f'{regions}</fixed_layout>')


def vpr_arch(text, columns, rows, blocks):
    text = g.sub_once(r"<fixed_layout.*?</fixed_layout>", layout(columns, rows), text)
    for block in blocks:
        text = g.sub_once("</tiles>", vpr_tile(block) + "</tiles>", text)
        text = g.sub_once("</complexblocklist>", vpr_block(block) + "</complexblocklist>", text)
        text = g.sub_once("</models>", vpr_models(block) + "</models>", text)
        for name, source_out, source_in, bits in cascade_directs(block):
            # OpenFPGA wires only the first bit of a port given without its range
            text = g.sub_once("</directlist>",
                              f'<direct name="{name}" from_pin="{block.name}.{source_out}[{bits}]" '
                              f'to_pin="{block.name}.{source_in}[{bits}]" x_offset="0" y_offset="{HEIGHT}" z_offset="0"/>'
                              "</directlist>", text)
    # the channels run through the four-tall blocks
    return g.sub_once('tileable="true"', 'tileable="true" through_channel="true"', text)


# ---------------------------------------------------------------------------
# routing

def switch_block_map(columns, rows, holes=()):
    """The first line that matches a switch block counts."""
    width, height = len(columns) + 4, rows + 4
    lines = ["SB_0__*_: null", f"SB_{width - 1}__*_: null", "SB_*__0_: null", f"SB_*__{height - 1}_: null"]
    lines += [f"SB_{x}__{y}_: EMPTY.csv" for x in (1, width - 2) for y in (1, height - 2)]
    lines += ["SB_1__*_: io.csv", f"SB_{width - 2}__*_: io.csv", "SB_*__1_: io.csv", f"SB_*__{height - 2}_: io.csv"]
    lines += [f"SB_{x + 2}__[{y0 + 2}:{y1 + 2}:1]_: EMPTY.csv" for x0, x1, y0, y1 in holes for x in range(x0, x1 + 1)]
    for x, kind in enumerate(columns, 2):
        if TILES[kind] in MODE_BITS:
            lines += [f"SB_{x}__[{2 + row}:{rows + 1}:{HEIGHT}]_: {TILES[kind]}_{row}.csv" for row in range(HEIGHT)]
        else:
            lines.append(f"SB_{x}__*_: {TILES[kind]}.csv")
    return "SB_MAPS:\n" + "".join(f"  {line}\n" for line in lines)


def row_templates(block, model, muxes, out):
    """<block>_<row>.csv, the switch box of one row."""
    base = g.templates(model)["EMPTY"]
    templates = [g.Template() for _ in range(HEIGHT)]
    for template in templates:
        template.cells = dict(base.cells)
    for port, places in block.outputs.items():
        for bit, (row, kind, number) in enumerate(places):
            assert kind == "OUT_BEL", (block.name, port, kind)
            wires = [w for w, sources in model.wires.items() if ("out", number) in sources]
            assert wires, f"OUT[{number}] drives no wire"
            for wire in wires:
                templates[row].output(f"{block.name}.{port}[{bit}]", g.start_column(wire))
    used = collections.Counter()
    for signal, _, _, (row, kind, number) in block.signals():
        assert kind in INPUT_KINDS, (block.name, signal, kind)
        sources = [s for s in sorted(model._sources(muxes[mux_name(kind, number)], "hard block pin"), key=str)
                   if s[0] not in ("out", "bounce") and not g.unreachable(s)]
        # the side whose channel the mux hears more, by the wires per pin of the row
        heard = {side: sum(s[0] in g.PIN_CHANNEL[side] for s in sources) for side in ("top", "right")}
        side = max(heard, key=lambda side: heard[side] / (1 + used[row, side]))
        assert heard[side], f"no wire reaches {block.name}.{signal}"
        used[row, side] += 1
        block.sides[signal] = side
        for source in sources:
            templates[row].block_input(f"{block.name}.{signal}[0]", side, source)
    for row, template in enumerate(templates):
        template.write(out / "tpl" / f"{block.name}_{row}.csv")


# ---------------------------------------------------------------------------
# OpenFPGA

def block_netlist(block):
    """The circuit of the block: its cell, with the fabric's one clock."""
    cell = "".join(source.read_text() for source in SOURCES[block.name])
    top = SOURCES[block.name][-1].stem.split("_", 1)[1]
    ports = [f"input [0:0] clk", "input [0:0] gsr"]
    ports += [f"input [0:{w - 1}] {p}" for p, w in block.all_inputs()]
    ports += [f"output [0:{w - 1}] {p}" for p, w in block.all_outputs()]
    ports.append(f"input [0:{block.mode_bits - 1}] mode")
    names = [p for p, _ in block.all_inputs()] + [p for p, _ in block.all_outputs()] + ["mode", "gsr"]
    connections = [".clk(clk)"] + [f".{n}({n})" for n in names]
    return (cell + f"\nmodule s6_{block.name}_block ({', '.join(ports)});\n"
            f"  s6_{top} cell_i ({', '.join(connections)});\nendmodule\n")


def circuit_model(block, netlist):
    ports = "".join(f'<port type="input" prefix="{p}" size="{w}"/>' for p, w in block.all_inputs())
    ports += "".join(f'<port type="output" prefix="{p}" size="{w}"/>' for p, w in block.all_outputs())
    return (f'<circuit_model type="hard_logic" name="s6_{block.name}_block" prefix="s6_{block.name}_block" '
            f'verilog_netlist="{netlist}"><design_technology type="cmos"/>'
            '<input_buffer exist="true" circuit_model_name="INVTX1"/>'
            '<output_buffer exist="true" circuit_model_name="INVTX1"/>'
            '<port type="clock" prefix="clk" size="1" is_global="true" default_val="0"/>'
            '<port type="input" prefix="gsr" size="1" is_global="true" default_val="0"/>'
            f'{ports}<port type="sram" prefix="mode" size="{block.mode_bits}" mode_select="true" '
            f'circuit_model_name="DFFR" default_val="{"0" * block.mode_bits}"/></circuit_model>')


def annotations(block):
    """<pb_type> entries: the circuit of the block, and what each primitive is on it."""
    name, zeros = block.name, "0" * block.mode_bits
    circuit = f'circuit_model_name="s6_{name}_block" mode_bits="{zeros}"'
    if not block.primitives:
        return f'<pb_type name="{name}.prim" {circuit}/>'
    physical = f"{name}[physical].prim"
    text = f'<pb_type name="{name}" physical_mode_name="physical"/><pb_type name="{physical}" {circuit}/>'
    for p in block.primitives:
        ports = "".join(f'<port name="{port}" physical_mode_port="{to}[{first}:{first + width - 1}]"/>'
                        for port, (to, first, width) in p.ports.items())
        text += (f'<pb_type name="{name}[{p.mode}].{p.pb}" physical_pb_type_name="{physical}" '
                 f'mode_bits="{p.default}">{ports}<port name="clk" physical_mode_port="clk"/></pb_type>')
    return text


def openfpga_arch(text, blocks, netlists):
    for block, netlist in zip(blocks, netlists):
        text = g.sub_once("</circuit_library>", circuit_model(block, netlist) + "</circuit_library>", text)
        text = g.sub_once("</pb_type_annotations>", annotations(block) + "</pb_type_annotations>", text)
        for name, *_ in cascade_directs(block):
            text = g.sub_once("</direct_connection>",
                              f'<direct name="{name}" circuit_model_name="direct_interc"/>'
                              "</direct_connection>", text)
    return text


def bitstream_setting(blocks):
    found = []
    for block in blocks:
        found += ([(f"{block.name}[{p.mode}].{p.pb}", p.offset) for p in block.primitives]
                  or [(f"{block.name}.prim", 0)])
    return ("<openfpga_bitstream_setting>\n" + "".join(
        f'  <pb_type name="{name}" source="eblif" content=".param MODE" '
        f'is_mode_select_bitstream="true" bitstream_offset="{offset}"/>\n' for name, offset in found)
        + "</openfpga_bitstream_setting>\n")


def generate(index_html, int_json, openfpga, out, columns, rows):
    """Write the fabric with these column types into out; rows of logic tiles."""
    assert set(columns) <= set(TILES) and {"M", "L"} <= set(columns), columns
    assert rows % HEIGHT == 0, rows
    out = Path(out)
    g.generate(index_html, int_json, openfpga, out, rows, mixed=True)
    blocks = [make() for kind, make in (("B", ramb16), ("D", dsp48a1)) if kind in columns]
    g.configure(False)
    model = g.Model(index_html, int_json)
    muxes = json.loads(Path(int_json).read_text())["INT"]
    netlists = []
    for block in blocks:
        row_templates(block, model, muxes, out)
        netlist = (out / f"s6_{block.name}_block.v").resolve()
        netlist.write_text(block_netlist(block))
        netlists.append(netlist)
    (out / "maps.yml").write_text(switch_block_map(columns, rows))
    (out / "arch.xml").write_text(vpr_arch((out / "arch.xml").read_text(), columns, rows, blocks))
    (out / "openfpga.xml").write_text(openfpga_arch((out / "openfpga.xml").read_text(), blocks, netlists))
    if blocks:
        (out / "bitstream_setting.xml").write_text(bitstream_setting(blocks))
    return blocks
