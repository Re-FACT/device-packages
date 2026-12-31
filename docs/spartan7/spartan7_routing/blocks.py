#!/usr/bin/env python3
"""The block RAM and DSP columns of Spartan-7, on hard.py of the Spartan-6 model:
read its description first. A site of either is five tiles tall.

Block RAM (tile ramb36): one RAMB36 or two RAMB18, on the pins of the database. The
even data bits of a RAMB36 are on the pins of the lower half and the odd ones on those
of the upper. OpenFPGA maps a port of a primitive onto a range of the site, so the
RAMB36 has ports for the two: "dia0[k]" is DIADI[2k] and "dia1[k]" is DIADI[2k + 1]; the
same for dib, dipa, dipb and the outputs. The hardware has address and control pins for
each half. A RAMB36 takes those of the lower half here; Vivado drives both. How the write
enables of a RAMB18 use the pins of its half is not in the database: WEA[0:1] is taken
to be on WEA0 and WEA1, WEBWE[0:3] on WEBWE0 to WEBWE3.

DSP (tile dsp48e1): two DSP48E1, slice 0 below slice 1. The cascades go from slice 0 to
slice 1 inside the tile and from slice 1 to slice 0 of the tile above. Bit 0 of the P
cascade has a pack pattern, so that the packer sees a chain. Slices with an A or B cascade
have to be linked by the P cascade too, as they are where Yosys infers them.

An input that a netlist leaves open reads 1. All reset, enable and mode pins that have
an inversion in the hardware have one in MODE, so a constant needs no wire. Write enables
and the resets of the DSP have none, so a constant 0 there needs a net.
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEIGHT = 5
MODE_BITS = {"ramb36": 79, "dsp48e1": 139}
INPUT_KINDS = ("IMUX_IMUX", "IMUX_CTRL", "IMUX_BYP_SITE", "IMUX_FAN_SITE", "IMUX_BYP_DSP", "IMUX_FAN_DSP")
SPLIT = 26              # mode bit: the site is two RAMB18
RAM_MODE = 26           # mode bits of one RAM
CASCADES = [("acin", "acout", 30), ("bcin", "bcout", 18), ("pcin", "pcout", 48),
            ("carrycascin", "carrycascout", 1), ("multsignin", "multsignout", 1)]
# the cascade with a pack pattern. Only one can have one: VPR makes a chain of the first
# pattern out of every slice, also of one without that cascade, and leaves none for others
PATTERNS = {"pcin": "dsp_p"}

DSP_INPUTS = {"a": 30, "b": 18, "c": 48, "d": 25, "opmode": 7, "alumode": 4, "inmode": 5, "carryinsel": 3}
DSP_CONTROLS = ("carryin cea1 cea2 ceb1 ceb2 cec ced cead cem cep cectrl cecarryin cealumode ceinmode "
                "rsta rstb rstc rstd rstm rstp rstctrl rstallcarryin rstalumode rstinmode").split()
DSP_OUTPUTS = {"p": 48, "carryout": 4}
DSP_FLAGS = ("patterndetect", "patternbdetect", "overflow", "underflow")


def setup(hard):
    """Turn a copy of the Spartan-6 hard.py into the one of this family."""
    hard.HEIGHT, hard.MODE_BITS, hard.INPUT_KINDS = HEIGHT, MODE_BITS, INPUT_KINDS
    hard.TILES = {"M": "clbm", "L": "clb", "B": "ramb36", "D": "dsp48e1"}
    hard.PRIMITIVE = {"dsp48e1": "DSP48E1"}
    hard.SOURCES = {"ramb36": [HERE / "s7_bram.v"], "dsp48e1": [HERE / "s7_dsp48e1.v"]}
    # the BYP and FAN muxes reach a block through a buffer
    hard.mux_name = lambda kind, number: f"{re.sub('_(SITE|DSP)$', '', kind)}[{number}]"


# ---------------------------------------------------------------------------
# pins

def ramb36(hard, text):
    found = hard.read_pins(text, "BRAM")
    pins = {pin: place for (bel, pin), place in found.items() if bel in ("BRAM_F", "BRAM_ADDR")}
    halves = [{pin: place for (bel, pin), place in found.items() if bel == f"BRAM_H[{half}]"} for half in (0, 1)]
    inputs, outputs = {}, {}
    for x, first, read, write in (("a", "ARD", "ENARDEN", "WEA"), ("b", "BWR", "ENBWREN", "WEBWE")):
        upper = x.upper()
        reset = {"a": ("RSTRAMARSTRAMLRST", "RSTRAMARSTRAMU"), "b": ("RSTRAMBL", "RSTRAMBU")}[x]
        register, enable = {"a": ("RSTREGARSTREG", "REGCEAREGCE"), "b": ("RSTREGB", "REGCEB")}[x]
        inputs[f"en{x}"] = [pins[f"{read}{h}"] for h in "LU"]
        inputs[f"rstram{x}"] = [pins[name] for name in reset]
        inputs[f"rstreg{x}"] = [pins[f"{register}{h}"] for h in "LU"]
        inputs[f"regce{x}"] = [pins[f"{enable}{h}"] for h in "LU"]
        inputs[f"addr{x}"] = ([pins[f"IMUX_ADDR{first}ADDRL{i}"] for i in range(15)]
                              + [pins[f"IMUX_ADDR{first}ADDRU{i}"] for i in range(14)])
        lanes = {"a": (4, 2), "b": (8, 4)}[x]       # those of a RAMB36, those of the upper RAMB18
        inputs[f"we{x}"] = [pins[f"{write}{h}{i}"] for h, n in zip("LU", lanes) for i in range(n)]
        for to, port, name, width in ((inputs, "di", f"DI{upper}DI", 32), (inputs, "dip", f"DIP{upper}DIP", 4),
                                      (outputs, "do", f"DO{upper}DO", 32), (outputs, "dop", f"DOP{upper}DOP", 4)):
            to[f"{port}{x}"] = [pins[f"{name}{i}"] for odd in (0, 1) for i in range(odd, width, 2)]
            for half in (0, 1) if to is inputs else ():
                alone = [halves[half][f"{name}{i}"] for i in range(width // 2)]
                assert alone == to[f"{port}{x}"][half * width // 2:(half + 1) * width // 2], (name, half)
    return distinct(hard.Block("ramb36", inputs, outputs, primitives=ram_primitives(hard)))


def ram_primitives(hard):
    split = "0" * SPLIT + "1" + "0" * (MODE_BITS["ramb36"] - SPLIT - 1)
    ports = {}
    for x in "ab":
        ports.update({f"{name}{x}": (f"{name}{x}", 0, 1) for name in ("en", "rstram", "rstreg", "regce")})
        ports[f"addr{x}"] = (f"addr{x}", 0, 15)
        ports[f"we{x}"] = (f"we{x}", 0, {"a": 4, "b": 8}[x])
        for name, width in (("di", 16), ("dip", 2), ("do", 16), ("dop", 2)):
            ports.update({f"{name}{x}{odd}": (f"{name}{x}", odd * width, width) for odd in (0, 1)})
    found = [hard.Primitive("ramb36", "prim", "RAMB36", ports, 0, "0" * MODE_BITS["ramb36"])]
    for half, pb in enumerate(("lower", "upper")):
        ports = {}
        for x in "ab":
            ports.update({f"{name}{x}": (f"{name}{x}", half, 1) for name in ("en", "rstram", "rstreg", "regce")})
            ports[f"addr{x}"] = (f"addr{x}", 15 * half, 14)
            ports[f"we{x}"] = (f"we{x}", {"a": 4, "b": 8}[x] * half, {"a": 2, "b": 4}[x])
            ports.update({f"{name}{x}": (f"{name}{x}", half * width, width)
                          for name, width in (("di", 16), ("dip", 2), ("do", 16), ("dop", 2))})
        found.append(hard.Primitive("ramb18", pb, "RAMB18", ports, SPLIT + 1 + half * RAM_MODE, split))
    return found


def dsp48e1(hard, text):
    """(the tile with the pins of both slices as "s0_a", "s1_a"..., one slice)."""
    pins = hard.read_pins(text, "DSP")
    inputs, outputs, one = {}, {}, []
    for k in (0, 1):
        def port(name, width=None):
            return [pins[f"DSP[{k}]", name.upper()]] if width is None else [
                pins[f"DSP[{k}]", f"{name.upper()}[{i}]"] for i in range(width)]
        slice_in = {**{n: port(n, w) for n, w in DSP_INPUTS.items()}, **{n: port(n) for n in DSP_CONTROLS}}
        slice_out = {**{n: port(n, w) for n, w in DSP_OUTPUTS.items()}, **{n: port(n) for n in DSP_FLAGS}}
        one.append(hard.Block("dsp48e1", slice_in, slice_out, CASCADES))
        inputs.update({f"s{k}_{name}": places for name, places in slice_in.items()})
        outputs.update({f"s{k}_{name}": places for name, places in slice_out.items()})
    return distinct(hard.Block("dsp48e1", inputs, outputs, CASCADES)), one[0]


def distinct(block):
    for ports in (block.inputs, block.outputs):
        places = [place for found in ports.values() for place in found]
        assert len(set(places)) == len(places), f"{block.name}: two pins on one wire"
    return block


# ---------------------------------------------------------------------------
# VPR and OpenFPGA

def dsp_pb(hard, direct, tile, one):
    """The complex block of the DSP tile: two slices and the cascades through them."""
    text = hard.primitive_pb("prim", "DSP48E1", one.all_inputs(), one.all_outputs()).replace('num_pb="1"', 'num_pb="2"')
    wires = ['<complete name="clks" input="dsp48e1.clk" output="prim[1:0].clk"/>']
    for signal, port, bit, _ in tile.signals():
        k, name = port[1], port[3:]
        wires.append(direct(f"i_{signal}", f"dsp48e1.{signal}", f"prim[{k}:{k}].{name}[{bit}:{bit}]"))
    for port, places in tile.outputs.items():
        wires.append(direct(f"o_{port}", f"prim[{port[1]}:{port[1]}].{port[3:]}", f"dsp48e1.{port}"))
    for source_in, source_out, width in CASCADES:
        links = ((f"dsp48e1.{source_in}", f"prim[0:0].{source_in}"), (f"prim[0:0].{source_out}", f"prim[1:1].{source_in}"),
                 (f"prim[1:1].{source_out}", f"dsp48e1.{source_out}"))
        for i, (source, sink) in enumerate(links):
            pattern = [PATTERNS[source_in]] if source_in in PATTERNS else []
            wires.append(direct(f"c{i}_{source_in}", f"{source}[0:0]", f"{sink}[0:0]", pattern))
            if width > 1:
                wires.append(direct(f"c{i}_{source_in}_rest", f"{source}[{width - 1}:1]", f"{sink}[{width - 1}:1]"))
    return f'<pb_type name="dsp48e1">{hard.block_ports(tile)}{text}<interconnect>{"".join(wires)}</interconnect></pb_type>'


def add(hard, direct, database, model, muxes, out, columns, arch, fabric):
    """Add the blocks of these columns to the two architectures and write their files."""
    found = []          # (tile, block of one circuit, complex block)
    if "B" in columns:
        ram = ramb36(hard, database.text())
        found.append((ram, ram, hard.vpr_block(ram)))
    if "D" in columns:
        tile, one = dsp48e1(hard, database.text())
        found.append((tile, one, dsp_pb(hard, direct, tile, one)))
    for tile, one, pb in found:
        hard.row_templates(tile, model, muxes, out)
        for name, source_out, source_in, bits in hard.cascade_directs(tile):
            arch = hard.g.sub_once("</directlist>", f'<direct name="{name}" from_pin="{tile.name}.{source_out}[{bits}]" '
                                   f'to_pin="{tile.name}.{source_in}[{bits}]" x_offset="0" y_offset="{HEIGHT}" z_offset="0"/>'
                                   "</directlist>", arch)
        arch = hard.g.sub_once("</tiles>", hard.vpr_tile(tile) + "</tiles>", arch)
        arch = hard.g.sub_once("</complexblocklist>", pb + "</complexblocklist>", arch)
        arch = hard.g.sub_once("</models>", hard.vpr_models(one) + "</models>", arch)
        netlist = (out / f"s7_{tile.name}_block.v").resolve()
        netlist.write_text(hard.block_netlist(one).replace("s6_", "s7_"))
        fabric = hard.openfpga_arch(fabric, [one], [netlist])
    if found:           # the channels run through the tall blocks
        arch = hard.g.sub_once('tileable="true"', 'tileable="true" through_channel="true"', arch)
        (out / "bitstream_setting.xml").write_text(hard.bitstream_setting([one for _, one, _ in found]))
    return arch, fabric
