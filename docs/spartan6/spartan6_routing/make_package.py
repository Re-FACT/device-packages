#!/usr/bin/env python3
"""Build a device package (openspec/specs/device-package/spec.md):

s6_clb_64x64  a 64 x 64 core of logic tiles only, in alternating columns of
              SLICEM+SLICEX and SLICEL+SLICEX
s6_<part>     the columns and rows of a Spartan-6 part, such as xc6slx9: logic,
              block RAM and DSP (hard.py, devices.py)

Every delay, resistance and capacitance of the routing and the
logic becomes a variable of the VPR architecture, with its value per corner in
corners/<name>/timing_data.json. All values are dummies.

Usage: make_package.py <interconnect_index.html> <int.json> <OpenFPGA tree> <out directory>
                       [--device <part>]
The package is written to <out directory>/<its name>. Run weft_package.py
checksums on it afterwards, or after any edit of a file; new_device.py does all of
it for a part.
"""
import collections
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZE, NAME = 64, "s6_clb_64x64"
# longest carry chain synthesis makes: half a column of s6_xc6slx9,
# the shortest; the other parts keep it, so that all share one synthesis
MAX_CHAIN = 128

# name, process, voltage, temperature, RC corner, dummy factors on the typical
# delays and resistances and on the typical capacitances. The default comes first.
CORNERS = [("tt_1p20v_25c_typ", "tt", 1.20, 25, "typ", 1.00, 1.00),
           ("ss_1p14v_85c_cworst", "ss", 1.14, 85, "cworst", 1.25, 1.10),
           ("ff_1p26v_0c_cbest", "ff", 1.26, 0, "cbest", 0.80, 0.90)]

# units of timing_data.json: ps, fF, ohm
SCALE = {"T": 1e12, "C": 1e15, "R": 1.0}


# Comments of the two architecture files, on the blocks this generator adds:
# (start of the element, occurrence counted from 0, comment)
VPR_COMMENTS = [
    ('<model name="FD">', 0, "Slice storage: the FD* flip-flops, LD* latches, AND2B1L and OR2L"),
    ('<model name="frac_lut6">', 0, "Physical cells: fracturable LUT6 and storage element"),
    ('<model name="MUXF7">', 0, "Wide multiplexers and carry chain: primitives and physical cells"),
    ('<model name="RAM64X1">', 0, "SLICEM RAM and shift registers. RAM128X1 and RAM256X1 "
                                  "are one LUT of a deep RAM"),
    ('<tile name="clb"', 0, "Tile of SLICEL and SLICEX, with the carry in and out"),
    ('<tile name="clbm"', 0, "Tile of SLICEM and SLICEX"),
    ('<fixed_layout ', 0, "I/O ring around the logic array, in empty corners and an empty outer ring"),
    ('<segmentlist>', 0, "Singles, doubles and quads. Diagonals are bends in the switch block templates"),
    ('<pb_type name="clb">', 0, "CLB of SLICEX and SLICEL"),
    ('<pb_type name="slicex"', 0, "SLICEX: 4 LUT6 and 8 storage elements, one mode per control set"),
    ('<mode name="physical"', 0, "What the fabric is built from; not used for packing"),
    ('<pb_type name="slicel"', 0, "SLICEL: SLICEX with the F7/F8 multiplexers and the carry chain"),
    ('<mode name="logic"', 0, "Packing mode: LUTs, carry chain, wide multiplexers and storage"),
    ('<pb_type name="clbm">', 0, "CLB of SLICEX and SLICEM"),
    ('<pb_type name="slicel"', 1, "SLICEM: a SLICEL whose LUTs can also be RAM or shift registers"),
    ('<pb_type name="luta"', 0, "The LUTs of a SLICEM, A to D, are different primitives"),
    ('<mode name="ram64x1">', 0, "A LUT as RAM or shift register"),
    ('<mode name="ram128x1">', 0, "One LUT of a 128 or 256 deep RAM, read through F7 (and F8). Its position "
                                   "in the slice sets the upper address that writes it"),
    ('<directlist>', 0, "Carry chain up the column"),
]
OPENFPGA_COMMENTS = [
    ('<circuit_model type="hard_logic" name="s6_cell"', 0, "Storage element: flip-flop or latch"),
    ('<circuit_model type="hard_logic" name="s6_mux2"', 0, "F7 and F8 multiplexer"),
    ('<circuit_model type="hard_logic" name="s6_carry1"', 0, "One bit of the carry chain"),
    ('<circuit_model type="lut" name="s6_mlut"', 0, "SLICEM LUT6: logic, RAM or shift register"),
    ('<switch name="sw_zero"', 0, "The bend of a diagonal wire"),
    ('<segment name="L1"', 0, "Singles, doubles and quads"),
    ('<direct_connection>', 0, "Carry chain between tiles"),
    ('<pb_type name="clb.slicex"', 0, "SLICEL and SLICEX primitives on the physical cells"),
    ('<pb_type name="clbm.slicex"', 0, "SLICEM and SLICEX primitives on the physical cells"),
]


HARD_BLOCKS = ("ramb16", "dsp48a1")        # tiles with timing values of their own
HARD_VPR_COMMENTS = [
    ('<model name="s6_bram">', 0, "Physical block RAM site"),
    ('<model name="RAMB16">', 0, "18 Kb true dual port block RAM; configured by the netlist parameter MODE"),
    ('<model name="RAMB8">', 0, "9 Kb true dual port block RAM, two to a site"),
    ('<model name="DSP48A1">', 0, "Pre-adder, 18x18 multiplier and 48 bit adder; configured by the parameter MODE"),
    ('<tile name="ramb16"', 0, "Block RAM site, four tiles tall: one RAMB16 or two RAMB8"),
    ('<tile name="dsp48a1"', 0, "DSP slice, four tiles tall"),
    ('<pb_type name="ramb16">', 0, "One pin for each input bit, on the side whose channel its mux hears"),
    ('<pb_type name="dsp48a1">', 0, "The cascade ports go straight to the slice above"),
]
HARD_OPENFPGA_COMMENTS = [
    ('<circuit_model type="hard_logic" name="s6_ramb16_block"', 0, "Block RAM site with its 37 configuration bits"),
    ('<circuit_model type="hard_logic" name="s6_dsp48a1_block"', 0, "DSP slice with its 13 configuration bits"),
]


def tidy(text, comments):
    """The architecture without the comments of the OpenFPGA sample it starts from,
    with the given comments, formatted by xmllint."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    places = []
    for start, occurrence, comment in comments:
        found = [m.start() for m in re.finditer(re.escape(start), text)]
        assert len(found) > occurrence, f"no {start} to comment"
        places.append((found[occurrence], f"<!-- {comment} -->"))
    for at, comment in sorted(places, reverse=True):
        text = text[:at] + comment + text[at:]
    return subprocess.run(["xmllint", "--noblanks", "--format", "-"], input=text, check=True,
                          capture_output=True, text=True).stdout


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def variable_name(tag, block, port, attribute):
    """The variable of one timing value of the architecture."""
    if tag == "switch":
        base = {"0": "sb_mux", "ipin_cblock": "cb_mux"}[port]
        return {"Tdel": f"{base}_T", "R": f"{base}_R", "Cin": f"{base}_in_C", "Cout": f"{base}_out_C"}[attribute]
    if block.startswith(HARD_BLOCKS):
        kind = block.split("/")[0]
        return f"{kind}_setup_T" if tag == "T_setup" else f"{kind}_clk_to_q_T"
    if tag == "segment":
        return f"wire_{port.lower()}_{attribute[0]}"
    if block == "io":
        return {"outpad": "io_out_T", "inpad": "io_in_T"}[port]
    if block in ("cell", "cell5", "prim"):
        if tag == "T_setup":
            return {"d": "ff_setup_T", "ce": "ff_ce_setup_T", "sr": "ff_sr_setup_T"}[port]
        return "ff_clk_to_q_T" if tag == "T_clock_to_Q" else "latch_d_to_q_T"
    if block in ("lut5", "lut6"):
        return f"{block}_T"
    if block == "carry":
        return {"o": "carry_sum_T", "co": "carry_co_T", "cout": "carry_cout_T"}[port]
    if block.startswith(("f7", "f8")):
        return f"muxf{block[1]}_T"
    if block.startswith(("ram", "srl")):
        if tag == "T_setup":
            return "lutram_setup_T"
        if tag == "T_clock_to_Q":
            return "srl_cascade_clk_to_q_T"
        return "lutram_read_T" if block.startswith("ram") else "srl_read_T"
    raise AssertionError(f"no variable for {tag} of {block}.{port}")


def parameterize(arch):
    """Return the architecture with variables in place of its timing values, and
    the typical values (ps, fF, ohm) by variable name."""
    values, blocks = {}, []

    def variable(name, number):
        value = round(float(number) * SCALE[name[-1]], 4)
        assert values.setdefault(name, value) == value, f"{name} has two values: {values[name]}, {value}"
        return "${%s}" % name

    out, position, matrix = [], 0, None
    for found in re.finditer(r"<!--.*?-->|<(/?)([A-Za-z_]+)((?:\"[^\"]*\"|[^\"<>])*?)(/?)>", arch, re.S):
        if found[2] is None:
            continue
        closing, tag, attributes, empty = found[1], found[2], found[3], found[4]
        text = arch[position:found.start()]
        if matrix:
            text = re.sub(r"[-+0-9.eE]+", lambda m: variable(matrix, m[0]), text)
            matrix = None
        out.append(text)
        position = found.end()
        given = dict(re.findall(r'(\w+)="([^"]*)"', attributes))
        if tag == "pb_type":
            if closing:
                blocks.pop()
            elif not empty:
                name = given["name"]
                blocks.append(f"{blocks[-1]}/{name}" if blocks and blocks[-1] in HARD_BLOCKS else name)
        names = {"switch": ("Tdel", "R", "Cin", "Cout"), "segment": ("Rmetal", "Cmetal"),
                 "delay_constant": ("max", "min"), "T_setup": ("value",), "T_hold": ("value",),
                 "T_clock_to_Q": ("max", "min")}.get(tag, ())
        port = given.get("name") or given.get("port") or given.get("out_port") or ""
        port = port.split(".")[-1].split("[")[0]
        for attribute in names:
            if closing or attribute not in given or float(given[attribute]) == 0:
                continue
            name = variable_name(tag, blocks[-1] if blocks else "", port, attribute)
            attributes = attributes.replace(f'{attribute}="{given[attribute]}"',
                                            f'{attribute}="{variable(name, given[attribute])}"')
        if tag == "delay_matrix" and not closing:
            matrix = variable_name(tag, blocks[-1], port, "")
        out.append(f"<{closing}{tag}{attributes}{empty}>")
    out.append(arch[position:])
    return "".join(out), values


def cell_sim(synth, slices):
    """Black boxes of the primitives a design may instantiate."""
    text = [synth.blackboxes()]
    for name, (_, inputs, outputs) in slices.MEMORY.items():
        ports = ["input clk"] + [f"input {f'[{w - 1}:0] ' if w > 1 else ''}{p}" for p, w, *_ in inputs]
        ports += [f"output {f'[{w - 1}:0] ' if w > 1 else ''}{p}" for p, w, *_ in outputs]
        text.append(f"(* blackbox *)\nmodule {name}({', '.join(ports)});\nendmodule\n")
    return "".join(text)


def hard_cell_sim(hard):
    """Black boxes of the block RAM and DSP primitives."""
    ram, dsp = hard.ramb16(), hard.dsp48a1()
    cells = [(p.model, *hard.primitive_ports(ram, p), 12) for p in ram.primitives if p.pb != "upper"]
    cells.append(("DSP48A1", dsp.all_inputs(), dsp.all_outputs(), dsp.mode_bits))
    return mode_cells(cells)


def mode_cells(cells):
    """Black boxes with a parameter MODE: (name, inputs, outputs, bits of MODE)."""
    text = []
    for name, inputs, outputs, mode in cells:
        ports = ["input clk"] + [f"{way} {f'[{w - 1}:0] ' if w > 1 else ''}{p}"
                                 for way, found in (("input", inputs), ("output", outputs)) for p, w in found]
        text.append(f"(* blackbox *)\nmodule {name} #(parameter [{mode - 1}:0] MODE = 0)\n  ({', '.join(ports)});\n"
                    "endmodule\n")
    return "".join(text)


def yosys_script(synth):
    """The part of synth.py that a Yosys script can do alone: LUT6 and storage."""
    body = synth.script([], "${TOP_MODULE}", "${OUTPUT_BLIF}", "", "${YOSYS_FF_MAP_VERILOG}")
    legalize = next(line for line in body.splitlines() if line.startswith("dfflegalize"))
    return f"""# Logic only: LUT6 and the FD*/LD* primitives. Arithmetic and wide functions stay
# in LUTs; CARRY1, MUXF7/8 and the LUT RAM/SRL primitives are used only if the
# design instantiates them.
read_verilog ${{READ_VERILOG_OPTIONS}} ${{VERILOG_FILES}}
read_verilog -lib ${{YOSYS_CELL_SIM_VERILOG}}
hierarchy -check -top ${{TOP_MODULE}}
${{CONSTRAINT_SYNTHESIS}}
synth -top ${{TOP_MODULE}} -flatten -run begin:fine
memory_map
opt -full
techmap
opt -fast
{legalize}
techmap -map ${{YOSYS_FF_MAP_VERILOG}}
opt -fast
abc -lut ${{LUT_SIZE}}
opt_clean
splitnets -ports -format __
opt_clean -purge
check -assert
write_blif ${{OUTPUT_BLIF}}
"""


# The s6_<part> packages infer every primitive they can. The values ${...} are filled in by the
# flow from the files of the package.
YOSYS_PART = """# Synthesis for @PACKAGE@: LUT6, flip-flops and latches, CARRY1, MUXF7/8,
# RAM64X1/32X2/128X1/256X1, SRL32, RAMB8, RAMB16 and DSP48A1.
read_verilog ${READ_VERILOG_OPTIONS} ${VERILOG_FILES}
read_verilog -lib ${YOSYS_CELL_SIM_VERILOG}
hierarchy -check -top ${TOP_MODULE}
${CONSTRAINT_SYNTHESIS}

proc
flatten
opt_expr
opt_clean
check
opt -nodffe -nosdff
fsm
opt
wreduce
peepopt
opt_clean
# again: a registered sum left at its full width loses its sign extension when
# xilinx_dsp packs the register into the DSP
wreduce
opt_clean

# DSP48A1: Yosys works on a cell with the Xilinx ports, which has the name of the
# one of the device, so that one is set aside meanwhile
memory_dff
chtype -map DSP48A1 $__S6_USER_DSP
delete =DSP48A1
read_verilog -lib -D S6_XILINX_STUB ${YOSYS_DSP_MAP_VERILOG}
techmap -map +/mul2dsp.v -map +/xilinx/xc6s_dsp_map.v -D DSP_A_MAXWIDTH=18 -D DSP_B_MAXWIDTH=18 -D DSP_A_MINWIDTH=5 -D DSP_B_MINWIDTH=5 -D DSP_SIGNEDONLY=1 -D DSP_NAME=$__MUL18X18 ${YOSYS_DSP_MAP_PARAMETERS}
select a:mul2dsp
setattr -unset mul2dsp
opt_expr -fine
wreduce
select -clear
xilinx_dsp -family xc6s
chtype -set $mul t:$__soft_mul
select -set s6_cascade t:DSP48A1 %co:+[BCOUT] w:* %i %co:+[B] t:DSP48A1 %i
setparam -set S6_B_CASCADE 1 @s6_cascade
chtype -map DSP48A1 $__S6_XIL_DSP
delete =DSP48A1
read_verilog -lib -nooverwrite ${YOSYS_CELL_SIM_VERILOG}
chtype -map $__S6_USER_DSP DSP48A1
techmap -map ${YOSYS_DSP_MAP_VERILOG}

# shift registers with a variable tap, then memories
opt
pmux2shiftx
xilinx_srl -variable -minlen 4
alumacc
share
opt
memory -nomap
opt_clean
memory_libmap -lib ${YOSYS_BRAM_MAP_RULES}
techmap -map ${YOSYS_BRAM_MAP_VERILOG}
opt -fast -full
memory_map
opt -full

# carry chains, then shift registers of fixed length
techmap -map +/techmap.v -map ${YOSYS_ADDER_MAP_VERILOG}
opt -fast
xilinx_srl -fixed -minlen 4
techmap -map ${YOSYS_BRAM_MAP_VERILOG}
techmap
opt -fast

# storage, then LUTs; functions of 7 and 8 inputs take MUXF7 and MUXF8
dfflegalize LEGALIZE
techmap -map ${YOSYS_FF_MAP_VERILOG}
opt -fast
abc -luts 1,1,1,1,1,1,2,4
opt_clean
techmap -D S6_LUTS -map ${YOSYS_ADDER_MAP_VERILOG}
opt_clean
setundef -zero
splitnets -ports -format __
opt_clean -purge
check -assert
write_blif -param ${OUTPUT_BLIF}
"""


def yosys_part(synth, device):
    """The script, with the storage elements of yosys_script()."""
    legalize = next(line for line in yosys_script(synth).splitlines() if line.startswith("dfflegalize "))
    return fill(YOSYS_PART, device).replace("dfflegalize LEGALIZE", legalize)


def adder_map(synth):
    """The carry chain and, for the LUTs abc finds, the F7 and F8 multiplexers."""
    return (f"`define S6_MIN_CHAIN {synth.MIN_CHAIN}\n`define S6_MAX_CHAIN {MAX_CHAIN}\n"
            + (HERE / "s6_arith_map.v").read_text()
            # applied at the end of the script, which defines S6_LUTS
            + "`ifdef S6_LUTS\n" + (HERE / "s6_lut_map.v").read_text() + (HERE / "s6_carry_lut.v").read_text()
            + "`endif\n")


REFERENCE = """// an 8 bit counter with enable and reset, and the parity of its value
module counter8(input clk, input rst, input en, output reg [7:0] q, output parity);
  always @(posedge clk)
    if (rst) q <= 8'b0;
    else if (en) q <= q + 8'b1;
  assign parity = ^q;
endmodule
"""

# The packages are under Apache-2.0; their LICENSE is the copy of the text kept here
APACHE = HERE.parent / "prjcombine/LICENSE-Apache-2.0.txt"
NOTICE = """@PACKAGE@
Copyright 2026 QuickLogic Corporation

Licensed under the Apache License, Version 2.0 (see LICENSE).

The routing connectivity follows the Spartan-6 database of the prjcombine
project (0BSD or Apache-2.0), https://codeberg.org/prjunnamed/prjcombine.

This package includes material from OpenFPGA, https://github.com/lnis-uofu/OpenFPGA.
The files marked "license": "MIT" in device_package.json are copied unchanged
from it, and arch/vpr_arch.xml and arch/openfpga_arch.xml are derived from its
example architectures. That material is under this license:

MIT License

Copyright (c) 2018 LNIS - The University of Utah

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

README = """# s6_clb_64x64

A 64 x 64 core of Spartan-6-like logic tiles, and nothing else: no block RAM, no
DSP, no clock management. **All timing values are placeholders.** It is a model
for trying out the flow, not a description of any silicon.

| | |
|---|---|
| Core grid | 64 x 64 (68 x 68 with the I/O ring and the empty corners) |
| `clbm` columns (32) | slice 0 SLICEM, slice 1 SLICEX |
| `clb` columns (32) | slice 0 SLICEL, slice 1 SLICEX |
| LUT6 | 32768, of which 8192 can be RAM or shift register |
| Flip-flops | 65536 |
| Carry chains | one per column of tiles, upwards |
| Routing | custom graph (`routing/`), 112 tracks, segments L1, L2, L4 |
| Corners | TT 1.20 V 25 C (default), SS 1.14 V 85 C, FF 1.26 V 0 C |

## Synthesis

`synthesis/synth_script.ys` maps to LUT6 and the FD*/LD* primitives only.
Arithmetic stays in LUTs. CARRY1, MUXF7, MUXF8, RAM64X1, RAM32X2, RAM128X1,
RAM256X1, SRL32 and SRL16X2 are used when a design instantiates them; CARRY1 and MUXF* then need the
netlist to respect the slice wiring, which only `synth.py` of the generator
ensures.

## Reference netlists

One BLIF in `reference/` for each feature, with its results in
`reference/expected.json`.

| Netlist | Exercises |
|---|---|
| `lut6` | LUT6 |
| `lut5x2` | a LUT6 as two LUT5 (O5 and O6) |
| `muxf7` | F7A, F7B (8:1 multiplexers) |
| `muxf8` | F8 (16:1 multiplexer) |
| `carry` | carry chain: adder with carry in and out, compare on CO |
| `ff` | flip-flops: both edges, enable, sync and async set and reset |
| `latch` | latches |
| `gate_latch` | `AND2B1L`, `OR2L` |
| `ff_pair` | both storage elements of a LUT, including the O5 flip-flop |
| `lutram` | SLICEM `RAM64X1`, `RAM32X2` |
| `srl` | SLICEM `SRL32` chained through `q31`, `SRL16X2` |
| `ram128` | two 128 x 1 RAMs: `RAM128X1` and F7 |
| `ram256` | a 256 x 1 RAM: `RAM256X1`, F7 and F8 |

`weft package test` does not run them. Use `check_references.py package` of the
generator.

## Corners

| Corner | Process | Voltage | Temperature | RC | Delay and R | C |
|---|---|---|---|---|---|---|
| `tt_1p20v_25c_typ` | tt | 1.20 V | 25 C | typ | 1.00 | 1.00 |
| `ss_1p14v_85c_cworst` | ss | 1.14 V | 85 C | cworst | 1.25 | 1.10 |
| `ff_1p26v_0c_cbest` | ff | 1.26 V | 0 C | cbest | 0.80 | 0.90 |

The last two columns are the dummy factors on the TT values.

## Missing information

Needed to turn this model into the package of a real device:

| Area | Needed | Used instead |
|---|---|---|
| Corners | Sign-off voltages, temperatures and RC corners | The table above |
| Timing | Delays, resistances and capacitances per corner | Dummy values |
| Timing not modeled | Hold times, delays inside the logic tile, the carry hop between tiles, RAM write to read, clock delay and skew | Left out; the clock is ideal |
| Column mix | How many SLICEM columns, and where | Every other column |
| Routing | Channel width and wire mix | 112 tracks, modeled on Spartan-6 |
| Clocks and reset | Number of clock networks and reset scheme | One clock, one global set/reset |
| I/O | Package pinout, pin names, I/O count and type | No I/O map |
| Configuration | How the device is loaded | Scan chain of the OpenFPGA sample |
| Technology | Process node and real Verilog and SPICE cells | 45 nm sample models; no SPICE cells |
| Ownership | Package name and version | This name, 0.1.0 |

## Not in the package

I/O map, pin names, SPICE cells, cached routing files, fabric key, pin
constraints, SDC and WDC defaults, Liberty, SDF and power data.

## Limits

- `reference.design`, which `weft package test` runs, is a small counter that
  uses no SLICEM tile. The netlists below cover the slices.
- The fabric was simulated on 8 x 8 arrays built with OpenFPGA, not as built by
  Weft and not at 64 x 64.
- VPR's analysis stops on this architecture while it moves nets between the two
  tile pins of a LUT input. `flow_defaults.vpr_options` therefore sets
  `skip_sync_clustering_and_routing_results`; the `pb_pin_fixup` step makes the
  same move for the bitstream.

The files are generated by `docs/spartan6/spartan6_routing/make_package.py`.

## License

Apache-2.0, see `LICENSE`. Material from OpenFPGA stays under the MIT license,
see `NOTICE`. Spartan-6 names the device family this model imitates; it is
not a Xilinx or AMD product.
"""


README_PART = """# @PACKAGE@

A Spartan-6-like fabric with the column mix of an @PART@: logic, block RAM and
DSP, no clock management. **All timing values are placeholders.** It is a model
for trying out the flow, not a description of any silicon.

| | |
|---|---|
| Core grid | @NCOLUMNS@ columns x @ROWS@ rows (@WIDTH@ x @HEIGHT@ with the I/O ring and the empty corners) |
| Columns, left to right | `@COLUMNS@` |
| `M` (`clbm`, @M@) | slice 0 SLICEM, slice 1 SLICEX |
| `L` (`clb`, @L@) | slice 0 SLICEL, slice 1 SLICEX |
| `B` (`ramb16`, @B@) | @SITES@ block RAM sites of 18 Kb each, @BRAMS@ in all |
| `D` (`dsp48a1`, @D@) | @DSP_SITES@ |
| LUT6 | @LUTS@, of which @RAM_LUTS@ can be RAM or shift register |
| Flip-flops | @FLIP_FLOPS@ |
| Routing | custom graph (`routing/`), 112 tracks, segments L1, L2, L4 |
| Corners | TT 1.20 V 25 C (default), SS 1.14 V 85 C, FF 1.26 V 0 C |

@REAL@## Synthesis

`synthesis/synth_script.ys` infers these primitives from Verilog:

| Primitive | Inferred from | Limits |
|---|---|---|
| LUT6 (two LUT5 by packing) | logic | |
| `FD*`, `LD*`, with `_1` and `_INIT1` | registers and latches | |
| `CARRY1` | `+`, `-`, comparisons | chains of 3 to 127 bits; others stay in LUTs |
| `MUXF7`, `MUXF8` | functions of 7 and 8 inputs | |
| `RAM64X1`, `RAM32X2` | memory with a clocked write and an unclocked read | one write port; no initial contents |
| `RAM128X1`, `RAM256X1` | the same, 128 or 256 deep | one address for read and write |
| `SRL32` | chain of 4 or more flip-flops without reset, also with a variable tap | rising edge, starts at 0; a variable tap up to 32 |
| `RAMB16`, `RAMB8` | memory with a clocked read; widths 1 to 36, byte enables, the three write modes | no initial contents; output register not used |
| `DSP48A1` | signed or unsigned multiply of 5 bits and more, with registers, pre-adder, post-adder, accumulator and cascades | synchronous reset only |

**Cannot be inferred** (instantiate them):

| Primitive or feature | Why |
|---|---|
| `SRL16X2` | two shift registers with one address share a LUT; Yosys finds them one bit at a time, so each takes an `SRL32` |
| `AND2B1L`, `OR2L` | a latch used as a gate: no description in a design asks for it |
| Output register of `RAMB16` and `RAMB8` (`REGCE`) | the memory pass maps one register stage; a second one stays in flip-flops |
| Initial contents of RAM and ROM | the device has none: such a memory is built of LUTs and flip-flops |
| Asynchronous reset in a `DSP48A1` | the device has none: the register stays outside the DSP |

A pre-adder is taken into the DSP only when its sum is no wider than the other
operand of the multiplier. Synthesis does not count the sites: a design with
more than @DSPS@ multipliers or @BRAMS@ block RAMs of 18 Kb fails in placement. A netlist
that instantiates `CARRY1` or `MUXF7`/`MUXF8` itself has to follow the slice
wiring, which synthesis does only for the ones it makes.

## Using the hard blocks

A design may also instantiate them, in Verilog (`MODE` is a parameter) or EBLIF:

    .subckt RAMB16 clk=clk ena=... wea[0]=... addra[0]=... dia[0]=... doa[0]=...
    .param MODE 100100000000

Every input has to be driven, by a constant if it is not used: an unused routing
multiplexer reads 0. `clk` is the one global clock. `MODE`, first bit first:

| `RAMB16` bits | Meaning |
|---|---|
| 0-2, 3-5 | width of port A, of port B: `000` x1, `001` x2, `010` x4, `011` x9, `100` x18, `101` x36 |
| 6-7, 8-9 | write mode of A, of B: `00` WRITE_FIRST, `01` READ_FIRST, `10` NO_CHANGE |
| 10, 11 | output register of A, of B |

A port of 2^n data bits uses `addr[13:n]`.

A site can instead hold two `RAMB8` (9 Kb each, `addr[12:n]`, two `we` bits,
16 data and 2 parity bits, widths up to x18), with the same 12 `MODE` bits each.

| `DSP48A1` bits | Meaning |
|---|---|
| 0-10 | register used: A0 A1 B0 B1 C D M P OPMODE CARRYIN CARRYOUT |
| 11 | B from the cascade `bcin` |
| 12 | carry in from the cascade `carryin` |

`opmode[1:0]` selects X (0, M, P, D:A:B), `opmode[3:2]` Z (0, PCIN, P, C),
`opmode[4]` the pre-adder, `[5]` the carry in, `[6]` pre-subtract, `[7]`
post-subtract. `bcout`, `pcout` and `carryout` reach only the slice above, and
those three inputs of the bottom slice of a column are undriven.

## Reference netlists

@RESULTS@ `weft package test`
does not run them; use `check_references.py package` of the generator.

## Differences from the device

* Block RAM: no initial contents, no `SRVAL`. Which pins of the two 9 Kb halves
  carry which bits of a 16 Kb port is assumed.
* DSP: no asynchronous reset.
* A hard block input is one tile pin, not two: OpenFPGA's `pb_pin_fixup` only
  corrects the pins of the bottom row of a tall tile.
* Hard block timing is one setup and one clock-to-output value for every port,
  combinational paths included.
* One clock, one global set/reset; no I/O map; scan chain configuration.
* The fabric was simulated on a small array with all column types, not at this
  size.

The files are generated by `docs/spartan6/spartan6_routing/make_package.py`.

@DATASHEET@## License

Apache-2.0, see `LICENSE`. Material from OpenFPGA stays under the MIT license,
see `NOTICE`. Spartan-6 and @PART@ name the devices this model imitates; it is
not a Xilinx or AMD product.
"""


def comparison(device):
    """What the real part has less of, or nothing if its figures are not known."""
    if not device.real:
        return ""
    luts, brams, dsps = device.real
    has = [f"{luts} LUT6"]
    has += [f"{brams} block RAMs"] if brams != device.brams else []
    has += [f"{dsps} DSP48A1"] if dsps != device.dsps else []
    if len(has) == 1:
        return f"The real {device.part.upper()} has {has[0]}: some of its tiles are missing, and are not here.\n\n"
    return (f"The real {device.part.upper()} has {', '.join(has[:-1])} and {has[-1]}: it leaves\n"
            "sites out of some columns, for other logic. Here every column is full, so a\n"
            "design that fits here may not fit the real part.\n\n")


def fill(text, device, datasheet=False, results=False):
    """The text with its @WORDS@ replaced by the figures of the device."""
    name = device.package
    values = {
        "PACKAGE": name, "PART": device.part.upper(), "COLUMNS": " ".join(device.columns),
        "NCOLUMNS": len(device.columns), "ROWS": device.rows,
        "WIDTH": len(device.columns) + 4, "HEIGHT": device.rows + 4, **device.count,
        "SITES": device.sites, "BRAMS": device.brams, "DSPS": device.dsps,
        "DSP_SITES": (f"{device.dsps} DSP48A1" if device.count["D"] == 1 else
                      f"{device.sites} DSP48A1 each, {device.dsps} in all"),
        "LUTS": device.luts, "RAM_LUTS": device.ram_luts, "FLIP_FLOPS": device.flip_flops,
        "REAL": comparison(device),
        "RESULTS": ("In `reference/`, with their results in `reference/expected.json`: the slice\n"
                    "features (`*.blif`), and the block RAM and DSP (`*.eblif`)." if results else
                    "In `reference/`: the slice features (`*.blif`), and the block RAM and DSP\n"
                    "(`*.eblif`). Their results are not recorded for this part."),
        "DATASHEET": (f"## Datasheet\n\n[docs/{name}-datasheet.pdf](docs/{name}-datasheet.pdf), also in\n"
                      f"[markdown](docs/{name}-datasheet.md).\n\n" if datasheet else
                      "## Datasheet\n\nThere is none for this part. The tiles, routing and configuration are those of\n"
                      "`s6_xc6slx9`, and its datasheet describes them; only the grid differs.\n\n"),
    }
    return re.sub(r"@([A-Z_]+)@", lambda word: str(values[word[1]]), text)


def build(index_html, int_json, openfpga, out, part=None):
    generate, synth, hard = load("generate"), load("synth"), load("hard")
    slices = synth.slices
    openfpga = Path(openfpga).resolve()
    device = load("devices").device(part) if part else None
    package_name = device.package if device else NAME
    layout = device.layout if device else f"{SIZE}x{SIZE}"
    package = Path(out).resolve() / package_name
    previous = package / "device_package.json"
    expected = json.loads(previous.read_text())["reference"].get("expected") if previous.exists() else None
    results = package / "reference/expected.json"
    results = results.read_text() if results.exists() else None
    # the datasheet is kept in the package itself, so carry it over
    docs = {p.relative_to(package).as_posix(): p.read_bytes()
            for p in sorted((package / "docs").rglob("*")) if p.is_file()}
    shutil.rmtree(package, ignore_errors=True)
    listed = []

    def add(kind, path, text=None, copy=None, **more):
        target = package / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if copy:
            shutil.copyfile(copy, target)
        else:
            target.write_text(text)
        listed.append(dict(type=kind, path=path, **more))

    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        if device:
            hard.generate(index_html, int_json, openfpga, work, device.columns, device.rows)
        else:
            generate.generate(index_html, int_json, openfpga, work, SIZE, mixed=True)

        arch, typical = parameterize((work / "arch.xml").read_text())
        assert arch.count('<fixed_layout name="t"') == 1
        arch = arch.replace('<fixed_layout name="t"', f'<fixed_layout name="{layout}"')
        add("vpr_arch", "arch/vpr_arch.xml", tidy(arch, VPR_COMMENTS + (HARD_VPR_COMMENTS if device else [])))

        fabric = (work / "openfpga.xml").read_text()
        for reference in sorted(set(re.findall(r'(?:verilog_netlist|spice_netlist|path)="([^"]*/[^"]*)"', fabric))):
            source = Path(reference.replace("${OPENFPGA_PATH}", str(openfpga)))
            if source.suffix == ".sp" and not source.exists():
                # the sample architecture names SPICE cells that OpenFPGA does not ship
                fabric = fabric.replace(f' spice_netlist="{reference}"', "")
                continue
            if source.suffix == ".pm":
                kind, path = "x_tech_model", f"arch/tech/{source.name}"
            elif source.suffix == ".sp":
                kind, path = "x_cell_library", f"arch/cell_library/spice/{source.name}"
            else:
                kind, path = "x_cell_library", f"arch/cell_library/verilog/{source.name}"
            add(kind, path, copy=source, **({"license": "MIT"} if "${OPENFPGA_PATH}" in reference else {}))
            fabric = fabric.replace(f'"{reference}"', f'"{path}"')
        add("openfpga_arch", "arch/openfpga_arch.xml",
            tidy(fabric, OPENFPGA_COMMENTS + (HARD_OPENFPGA_COMMENTS if device else [])))
        if device:
            add("bitstream_setting", "arch/bitstream_setting.xml", copy=work / "bitstream_setting.xml")
        add("simulation_setting", "arch/simulation_setting.xml", license="MIT",
            copy=openfpga / "openfpga_flow/openfpga_simulation_settings/fixed_sim_openfpga.xml")

        add("crr_sb_maps", "routing/sb_maps.yml", copy=work / "maps.yml")
        for template in sorted((work / "tpl").glob("*.csv")):
            add("crr_sb_template", f"routing/templates/{template.name}", copy=template)

    add("yosys_script", "synthesis/synth_script.ys", yosys_part(synth, device) if device else yosys_script(synth))
    if device:
        add("yosys_adder_map", "synthesis/techlib/adder_map.v", adder_map(synth))
        add("yosys_dsp_map", "synthesis/techlib/dsp_map.v", copy=HERE / "yosys/s6_dsp_map.v")
        add("yosys_bram_rules", "synthesis/techlib/bram.txt", copy=HERE / "yosys/s6_mem.txt")
        add("yosys_bram_map", "synthesis/techlib/bram_map.v", copy=HERE / "yosys/s6_mem_map.v")
    add("yosys_cell_sim", "synthesis/techlib/cell_sim.v",
        cell_sim(synth, slices)
        + (hard_cell_sim(hard) + (HERE / "s6_carry_cells.v").read_text() if device else ""))
    add("yosys_ff_map", "synthesis/techlib/ff_map.v", synth.ff_map())

    corners = []
    for name, process, voltage, temperature, rc, factor, factor_c in CORNERS:
        corners.append(dict(name=name, process=process, voltage=voltage, temperature=temperature, rc=rc))
        data = {key: round(value * (factor_c if key.endswith("_C") else factor), 4) for key, value in typical.items()}
        add("timing_data", f"corners/{name}/timing_data.json", json.dumps(data, indent=2) + "\n", corner=name)

    add("reference_design", "reference/counter8.v", REFERENCE)
    # one netlist for each feature of the slices; check_references.py runs them
    netlists = sorted((HERE / "references").glob("*.blif"))
    netlists += sorted((HERE / "references").glob("*.eblif")) if device else []
    for netlist in netlists:
        add("reference_design", f"reference/{netlist.name}", copy=netlist)
    if results:
        add("x_reference_results", "reference/expected.json", results)
    (package / "README.md").write_text(fill(README_PART, device, f"docs/{package_name}-datasheet.md" in docs, bool(results)) if device else README)
    (package / "LICENSE").write_text(APACHE.read_text())
    (package / "NOTICE").write_text(NOTICE.replace("@PACKAGE@", package_name))
    listed.append({"type": "x_notice", "path": "NOTICE"})
    for path, data in docs.items():
        (package / path).parent.mkdir(parents=True, exist_ok=True)
        (package / path).write_bytes(data)
        listed.append({"type": "x_datasheet", "path": path})

    manifest = {
        "format_version": "1.0",
        "name": package_name,
        "version": "0.1.0",
        "description": (f"Spartan-6-like fabric with the columns of an {device.part.upper()}: logic, block RAM and DSP, dummy timing"
                        if device else
                        "Spartan-6-like logic-only fabric, 64x64 core of SLICEM, SLICEL and SLICEX tiles, dummy timing"),
        "license": "Apache-2.0",
        "openfpga": {"min_version": "1.3.17", "max_version": None},
        "timing_units": {"time": "ps", "capacitance": "fF", "resistance": "ohm"},
        "device": {"layout": layout, "lut_size": 6, "channel_width": generate.WIDTH,
                   "bitstream": True, "tags": ["tileable", "frac_lut", "carry_chain", "lutram"]
                   + (["bram", "dsp"] if device else [])},
        "corners": {"default": CORNERS[0][0], "analysis": [c[0] for c in CORNERS], "list": corners},
        "files": listed,
        "flow_defaults": {
            "vpr_options": {"clock_modeling": "ideal", "constant_net_method": "route",
                            "absorb_buffer_luts": "off", "annotated_rr_graph": "on",
                            "remove_dangling_nodes": "off",
                            # the hard blocks of a netlist carry parameters
                            **({"circuit_format": "eblif"} if device else {}),
                            # VPR's analysis aborts while moving nets between the two
                            # tile pins of a LUT input; pb_pin_fixup below does that move
                            "skip_sync_clustering_and_routing_results": "on"},
            "bitstream": {"link_options": ["--sort_gsb_chan_node_in_edges"],
                          "fixups": ["pb_pin_fixup", "lut_truth_table_fixup"],
                          "fabric_options": ["--compress_routing"]},
        },
        "reference": {"design": "reference/counter8.v", "top": "counter8"},
    }
    if expected:
        manifest["reference"]["expected"] = expected
    (package / "device_package.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return package, typical


if __name__ == "__main__":
    arguments, part = sys.argv[1:], None
    if "--device" in arguments:
        at = arguments.index("--device")
        part = arguments[at + 1]
        del arguments[at:at + 2]
    package, typical = build(*arguments, part=part)
    print(f"{package}: {len(typical)} timing variables, {len(CORNERS)} corners")
    print(" ".join(sorted(typical)))
