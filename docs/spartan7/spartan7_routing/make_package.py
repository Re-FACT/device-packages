#!/usr/bin/env python3
"""Write the device package of a Spartan-7 or Artix-7 part (openspec/specs/device-package/spec.md).

new_device.py calls build(). All timing values are dummies. Needs xmllint.
"""
import importlib.util
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("s7_generate", HERE / "generate.py")
s7 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s7)
sys.path.insert(0, str(s7.SPARTAN6))        # new_device.py imports its neighbours
s6 = s7.load(s7.SPARTAN6 / "make_package.py")
new_device = s7.load(s7.SPARTAN6 / "new_device.py")
synth = s7.load(s7.SPARTAN6 / "synth.py")
synth.slices = s7.slices
s6.HARD_BLOCKS = ("ramb36", "dsp48e1")

# "check_references.py package" on the netlists of both families: the slices are alike
hard_references = s7.load(HERE / "check_references.py")
references, slice_netlist = new_device.check_references, new_device.check_references.netlist
references.DESIGNS.update(hard_references.DESIGNS)
references.netlist = lambda name: (HERE / f"references/{name}.eblif" if name in hard_references.DESIGNS
                                   else slice_netlist(name))

# longest carry chain synthesis makes, in bits: half a column of 50 rows
MAX_CHAIN = s6.MAX_CHAIN = 100
CORNERS = [("tt_1p00v_25c_typ", "tt", 1.00, 25, "typ", 1.00, 1.00),
           ("ss_0p95v_85c_cworst", "ss", 0.95, 85, "cworst", 1.25, 1.10),
           ("ff_1p05v_0c_cbest", "ff", 1.05, 0, "cbest", 0.80, 0.90)]

VPR_COMMENTS = [
    ('<model name="FD">', 0, "Slice storage: the FD* flip-flops, LD* latches, AND2B1L and OR2L. "
                             "_INIT0 and _INIT1: the initial value, where it is not the reset value"),
    ('<model name="frac_lut6">', 0, "Physical cells: fracturable LUT6 and storage element"),
    ('<model name="MUXF7">', 0, "Wide multiplexers and carry chain: primitives and physical cells"),
    ('<model name="RAM64X1">', 0, "SLICEM RAM and shift registers. RAM128X1 and RAM256X1 are one LUT of a deep RAM"),
    ('<tile name="clb"', 0, "CLBLL tile: two SLICEL, each with a carry chain through the tile"),
    ('<tile name="clbm"', 0, "CLBLM tile: a SLICEM and a SLICEL"),
    ('<fixed_layout ', 0, "I/O ring around the logic, block RAM and DSP columns"),
    ('<segmentlist>', 0, "Singles, doubles, quads (east, west) and hexes (north, south). Diagonals are bends in "
                         "the switch block templates"),
    ('<pb_type name="clb">', 0, "CLB of two SLICEL"),
    ('<mode name="physical"', 0, "What the fabric is built from; not used for packing"),
    ('<mode name="logic"', 0, "Packing mode: LUTs, carry chain, wide multiplexers and storage"),
    ('<pb_type name="clbm">', 0, "CLB of a SLICEM and a SLICEL"),
    ('<pb_type name="luta"', 0, "The LUTs of a SLICEM, A to D, are different primitives"),
    ('<model name="s7_bram">', 0, "Physical block RAM site"),
    ('<model name="RAMB36">', 0, "36 Kb block RAM; configured by the netlist parameter MODE"),
    ('<model name="RAMB18">', 0, "18 Kb block RAM, two to a site"),
    ('<model name="DSP48E1">', 0, "Pre-adder, 25x18 multiplier, 48 bit ALU, pattern detector; configured by MODE"),
    ('<tile name="ramb36"', 0, "Block RAM site, five tiles tall: one RAMB36 or two RAMB18"),
    ('<tile name="dsp48e1"', 0, "DSP site, five tiles tall: two slices"),
    ('<pb_type name="ramb36">', 0, "The even data bits of a RAMB36 are on dia0, the odd ones on dia1; likewise the rest"),
    ('<pb_type name="dsp48e1">', 0, "The cascades go from slice 0 to slice 1 and on to slice 0 of the tile above"),
    ('<directlist>', 0, "Carry chains up the column, one for each slice of a tile, and the DSP cascades"),
]
OPENFPGA_COMMENTS = [
    ('<circuit_model type="hard_logic" name="s7_cell"', 0, "Storage element: flip-flop or latch"),
    ('<circuit_model type="hard_logic" name="s7_mux2"', 0, "F7 and F8 multiplexer"),
    ('<circuit_model type="hard_logic" name="s7_carry1"', 0, "One bit of the carry chain"),
    ('<circuit_model type="lut" name="s7_mlut"', 0, "SLICEM LUT6: logic, RAM or shift register"),
    ('<circuit_model type="hard_logic" name="s7_ramb36_block"', 0, "Block RAM site with its 79 configuration bits"),
    ('<circuit_model type="hard_logic" name="s7_dsp48e1_block"', 0, "DSP slice with its 139 configuration bits"),
    ('<switch name="sw_zero"', 0, "The bend of a diagonal wire"),
    ('<direct_connection>', 0, "Carry chains and DSP cascades between tiles"),
]


def cut(text, start, end):
    """text without the part from start up to end (its end, if None)."""
    assert text.count(start) == 1 and (end is None or text.count(end) == 1), (start, end)
    return text[:text.index(start)] + ("" if end is None else text[text.index(end):])


def family(text):
    """Names of the Spartan-6 files under the name of this family."""
    return text.replace("S6_", "S7_").replace("_s6_", "_s7_").replace("s6_xc6slx9", "the Spartan-7 packages")


def yosys_script(package):
    """The script of the Spartan-6 parts, with the DSP48E1 in place of the DSP48A1."""
    text = s6.YOSYS_PART
    for old, new in (
            ("SRL32, RAMB8, RAMB16 and DSP48A1.", "SRL32, RAMB18, RAMB36 and DSP48E1."),
            ("+/xilinx/xc6s_dsp_map.v -D DSP_A_MAXWIDTH=18 ",
             "+/xilinx/xc7_dsp_map.v -D DSP_A_MAXWIDTH=25 -D DSP_A_MAXWIDTH_PARTIAL=18 "),
            ("$__MUL18X18", "$__MUL25X18"), ("xilinx_dsp -family xc6s", "xilinx_dsp -family xc7"),
            ("select -set s6_cascade t:DSP48A1 %co:+[BCOUT] w:* %i %co:+[B] t:DSP48A1 %i\n"
             "setparam -set S6_B_CASCADE 1 @s6_cascade\n", "")):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    legalize = next(line for line in s6.yosys_script(synth).splitlines() if line.startswith("dfflegalize "))
    return family(text.replace("DSP48A1", "DSP48E1").replace("@PACKAGE@", package).replace("dfflegalize LEGALIZE", legalize))


def reused(name, *pieces):
    """A Spartan-6 mapping file without the named pieces: (start, end)."""
    text = (s7.SPARTAN6 / "yosys" / name).read_text()
    for piece in pieces:
        text = cut(text, *piece)
    return family(text)


def hard_cells():
    """Black boxes of RAMB36, RAMB18 and DSP48E1."""
    text = s7.database.text()
    ram, (_, dsp) = s7.blocks.ramb36(s7.hard, text), s7.blocks.dsp48e1(s7.hard, text)
    cells = [(p.model, *s7.hard.primitive_ports(ram, p), s7.blocks.RAM_MODE) for p in ram.primitives if p.pb != "upper"]
    return s6.mode_cells(cells + [("DSP48E1", dsp.all_inputs(), dsp.all_outputs(), dsp.mode_bits)])


README = """# @PACKAGE@

A fabric with the CLBs, block RAM, DSP, switch box and floorplan of the @FAMILY@
@PART@, for the VPR and OpenFPGA flow. **All timing values are placeholders.** It is
a model for trying out the flow, not a description of the silicon.
@DIE@
| | This package | @PART@ |
|---|---|---|
| Core grid | @NCOLUMNS@ columns x @ROWS@ rows | the same columns, and more for clocks, I/O and configuration |
| CLBs | @CLBS@: @CLBLL@ CLBLL (two SLICEL), @CLBLM@ CLBLM (SLICEM and SLICEL) | @REAL_CLBS@ |
| LUT6 | @LUTS@ | @REAL_LUTS@ |
| LUT6 usable as RAM | @RAM_LUTS@ | @REAL_RAM_LUTS@ |
| Flip-flops | @FLIP_FLOPS@ | @REAL_FLIP_FLOPS@ |
| 36 Kb block RAM | @BRAMS@, each one RAMB36 or two RAMB18 | @REAL_BRAMS@ |
| DSP48E1 | @DSPS@ | @REAL_DSPS@ |
| Routing | custom graph (`routing/`), @WIDTH@ tracks, segments L1, L2, L4, L6 | singles, doubles, quads, hexes and long lines |
| I/O | a ring of generic pads | @REAL_IO@ |
| Configuration | scan chain | frames |

Columns, from x = 2, as in the prjcombine database: `@COLUMNS@`
(L CLBLL, M CLBLM, B block RAM, D DSP). A site of B is five rows tall, and so is one
of D, which holds two slices.
@HOLES@
@DATASHEET@## Primitives

| Primitive | Inferred from Verilog | Notes |
|---|---|---|
| LUT6, two LUT5 | yes | |
| `MUXF7`, `MUXF8` | functions of 7 and 8 inputs | in both slices of a CLB |
| `CARRY1` | add, subtract, compare of 3 to @MAX_CHAIN@ bits | one bit of a CARRY4; see Limits |
| `FD*`, `LD*` | yes, with any initial value | `_INIT0`, `_INIT1`: initial value other than the reset value |
| `RAM64X1`, `RAM32X2`, `RAM128X1`, `RAM256X1` | memory with an asynchronous read | no initial contents |
| `SRL32` | chain of 4 or more flip-flops without reset | starts at 0 |
| `SRL16X2`, `AND2B1L`, `OR2L` | no | instantiate them |
| `RAMB18`, `RAMB36` | memory with a clocked read; true dual port x1 to x36, simple dual port to x72, byte enables, the three write modes | one clock; no initial contents; output register not used |
| `DSP48E1` | multiply of 5 bits and more, with registers, pre-adder, post-adder, accumulator and cascades | synchronous reset only |

- A memory with initial contents is built of LUTs and flip-flops. So is
  the output register of a block RAM, and an asynchronous reset stays outside the DSP.
- The pre-adder is on the 25 bit side of the multiplier: its sum is taken in when it is
  the wider operand.
- Four adders of up to 12 bits, or two of up to 24, share a DSP when their sums are
  wires with the attribute `use_dsp = "simd"`; their registers stay outside. Other
  adders use carry chains.
- Instantiate a DSP for its logic functions, pattern detector or rounding.
- Synthesis does not count the sites: a design with more multipliers or memories than
  the part has fails in placement.

## Using the hard blocks directly

A design may also instantiate them, in Verilog (`MODE` is a parameter) or EBLIF:

    .subckt RAMB18 clk=clk ena=... wea[0]=... addra[0]=... dia[0]=... doa[0]=...
    .param MODE 01101101101100000000011111

`clk` is the one global clock; give it a constant 1, not 0, on a DSP without registers in a
design without a clock. **An input that is left open reads 1**, as in the
hardware. The enables, resets and mode inputs that the hardware can invert have a bit
for that in `MODE`, so they need no net for a constant. The write enables, the resets
of the DSP and `carryinsel` have none and need a net with 0. So does the write enable
of a RAM port that only reads.

`MODE` of `RAMB36` and `RAMB18`, first bit first:

| Bits | Meaning |
|---|---|
| 0-2, 3-5 | read width, write width of port A: `000` x1, `001` x2, `010` x4, `011` x9, `100` x18, `101` x36, `110` x72 |
| 6-8, 9-11 | read width, write width of port B |
| 12-13, 14-15 | write mode of A, of B: `00` WRITE_FIRST, `01` READ_FIRST, `10` NO_CHANGE |
| 16, 17 | output register of A, of B |
| 18, 19 | reset priority of the output register of A, of B: 0 RSTREG, 1 REGCE |
| 20-25 | inverted: `ena`, `enb`, `rstrama`, `rstramb`, `rstrega`, `rstregb` |

A port of 2^n data bits uses `addr[13:n]`, in a `RAMB36` `addr[14:n]`. Up to x9 only
`we[0]` counts. x72, or x36 in a `RAMB18`, is the simple dual port mode: A reads, B
writes, and the low half of the word is on the data pins of A. The data ports of a
`RAMB36` come in two: `dia0[k]` is bit 2k of DIA and `dia1[k]` bit 2k + 1; likewise
`dib`, `dipa`, `dipb` and the outputs.

`MODE` of `DSP48E1`:

| Bits | Meaning |
|---|---|
| 0-1, 2, 3 | A: number of registers (`00`, `01`, `10`), one register less to the cascade, input from the cascade |
| 4-5, 6, 7 | the same for B |
| 8-17 | register used: C D AD INMODE M OPMODE CARRYINSEL CARRYIN ALUMODE P |
| 18 | pre-adder and D used |
| 19-20 | SIMD: `00` one of 48 bits, `01` two of 24, `10` four of 12 |
| 21, 22-23 | pattern from C; mask: `00` MASK, `01` C, `10` and `11` the rounding modes |
| 24-25 | P is reset by the pattern: `01` on a match, `10` when a match ends |
| 26-42 | inverted: `alumode` 0-3, `inmode` 0-4, `opmode` 0-6, `carryin` |
| 43-90, 91-138 | PATTERN, MASK, bit 0 first |

The cascade ports (`acin`, `bcin`, `pcin`, `carrycascin`, `multsignin`) reach only the
next slice above. Packing follows `pcin`: slices linked by another cascade have to be
linked by that one too.

## Limits

- VPR puts a carry chain of more than 4 bits only into CLBLL tiles, one per tile. That
  is @LONG_CARRY@ carry bits in all, at most. A design that needs more does not pack.
- Block RAM: no initial contents, no INIT or SRVAL other than 0, no FIFO, ECC or 64K
  cascade, and one clock for both ports. A `RAMB36` takes its address and controls from
  the pins of the lower half.
- Hard block timing is one setup and one clock-to-output value for all ports, also on
  the combinational paths of a DSP without registers.
- The long lines (LH, LV, LVB) are left out, so a long connection takes several
  hexes or quads.
- A wire that ends in the row above or below its switch box is not heard there.
- The clock is one ideal global net; there are no BUFG, MMCM, PLL or regional clocks.
- VPR's analysis is not run on the final result
  (`skip_sync_clustering_and_routing_results`), as in the Spartan-6 packages.
- The fabric was simulated on small arrays with all column types, not at full size.

The netlists in `reference/` each use one feature of the slices (`*.blif`) or of the
block RAM and DSP (`*.eblif`); @RESULTS@.

The files are generated by `docs/spartan7/spartan7_routing/new_device.py`; the
notes on the model are in `docs/spartan7/spartan7.md`.

## License

Apache-2.0, see `LICENSE`. Material from OpenFPGA stays under the MIT license,
see `NOTICE`. @FAMILY@ and @PART@ name the device this model imitates; it is
not a Xilinx or AMD product.
"""


def fill(text, device, datasheet=False, results=False):
    luts, ram_luts, brams, dsps = device.real
    xs = [f"x = {x0 + 2} to {x1 + 2}, y = {y0 + 2} to {y1 + 2}" for x0, x1, y0, y1 in device.holes]
    holes = ("" if device.die != "xc7s15" else "The six CLB columns that the configuration block covers are left out.\n")
    if xs:
        holes += ("\nThese areas have routing only, as the part has no logic there. They are under the\n"
                  + ("configuration block, or hold the PCIe block and the transceivers of the Artix-7 part\n"
                     "on the same die:\n\n" if device.family == "Spartan-7" else
                     "configuration block, the PCIe block and the transceivers:\n\n") + "".join(f"- {area}\n" for area in xs))
    die = ("" if device.die == device.part else
           f"\nThe {device.part.upper()} is an {device.die.upper()} with less of it enabled. Which part of the die that is, is not\n"
           f"known, so this package has all of it, and **a design that fits here may not fit the real\npart**. "
           f"Only the name differs from `{device.package[:3]}{device.die}`.\n")
    values = {"DATASHEET": (f"## Datasheet\n\n[docs/{device.package}-datasheet.pdf](docs/{device.package}-datasheet.pdf), also in\n"
                      f"[markdown](docs/{device.package}-datasheet.md).\n\n" if datasheet else ""),
              "RESULTS": ("their results on this part are in `reference/expected.json`" if results else
                          "they were not run on this part at full size"),
              "DIE": die, "FAMILY": device.family, "HOLES": holes, "PACKAGE": device.package, "PART": device.part.upper(), "COLUMNS": device.columns,
              "NCOLUMNS": len(device.columns), "ROWS": device.rows, "CLBS": device.luts // 8,
              "CLBLL": device.count["L"], "CLBLM": device.count["M"],
              "LUTS": device.luts, "RAM_LUTS": device.ram_luts, "FLIP_FLOPS": device.flip_flops,
              "BRAMS": device.brams, "DSPS": device.dsps, "WIDTH": s7.WIDTH, "MAX_CHAIN": MAX_CHAIN,
              "LONG_CARRY": 4 * device.count["L"],
              "REAL_CLBS": luts // 8, "REAL_LUTS": luts, "REAL_RAM_LUTS": ram_luts, "REAL_FLIP_FLOPS": 2 * luts,
              "REAL_BRAMS": brams, "REAL_DSPS": dsps, "REAL_IO": "3.3 V I/O with SERDES and delay lines" + (", transceivers" if device.family == "Artix-7" else "")}
    return re.sub(r"@([A-Z_]+)@", lambda word: str(values[word[1]]), text)


def build(part, openfpga, out):
    """Write the package and return its directory. Results recorded before are kept."""
    device, openfpga = s7.database.device(part), Path(openfpga).resolve()
    package = Path(out).resolve() / device.package
    manifest, results = package / "device_package.json", package / "reference/expected.json"
    expected = json.loads(manifest.read_text())["reference"].get("expected") if manifest.exists() else None
    results = results.read_text() if results.exists() else None
    # the datasheet is kept in the package itself, so carry it over
    docs = {p.relative_to(package).as_posix(): p.read_bytes()
            for p in sorted((package / "docs").rglob("*")) if p.is_file()}
    shutil.rmtree(package, ignore_errors=True)
    listed = []

    def add(kind, path, text=None, copy=None, data=None, **more):
        (package / path).parent.mkdir(parents=True, exist_ok=True)
        data = data or (Path(copy).read_bytes() if copy else text.encode())
        if path.startswith("synthesis/"):
            data = data.replace(b"the Spartan-7 packages", f"the {device.family} packages".encode())
        (package / path).write_bytes(data)
        listed.append(dict(type=kind, path=path, **more))

    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        s7.generate(openfpga, work, device.columns, device.rows, quiet=True, holes=device.holes)
        arch, typical = s6.parameterize((work / "arch.xml").read_text())
        arch = s7.g.sub_once('<fixed_layout name="t"', f'<fixed_layout name="{device.layout}"', arch)
        add("vpr_arch", "arch/vpr_arch.xml", s6.tidy(arch, VPR_COMMENTS))
        fabric = (work / "openfpga.xml").read_text()
        for reference in sorted(set(re.findall(r'(?:verilog_netlist|spice_netlist|path)="([^"]*/[^"]*)"', fabric))):
            source = Path(reference.replace("${OPENFPGA_PATH}", str(openfpga)))
            if source.suffix == ".sp" and not source.exists():
                fabric = fabric.replace(f' spice_netlist="{reference}"', "")
                continue
            kind, path = {".pm": ("x_tech_model", "arch/tech/"), ".sp": ("x_cell_library", "arch/cell_library/spice/")}.get(
                source.suffix, ("x_cell_library", "arch/cell_library/verilog/"))
            add(kind, path + source.name, copy=source, **({"license": "MIT"} if "${OPENFPGA_PATH}" in reference else {}))
            fabric = fabric.replace(f'"{reference}"', f'"{path + source.name}"')
        add("openfpga_arch", "arch/openfpga_arch.xml", s6.tidy(fabric, OPENFPGA_COMMENTS))
        add("bitstream_setting", "arch/bitstream_setting.xml", copy=work / "bitstream_setting.xml")
        add("simulation_setting", "arch/simulation_setting.xml", license="MIT",
            copy=openfpga / "openfpga_flow/openfpga_simulation_settings/fixed_sim_openfpga.xml")
        add("crr_sb_maps", "routing/sb_maps.yml", copy=work / "maps.yml")
        for template in sorted((work / "tpl").glob("*.csv")):
            add("crr_sb_template", f"routing/templates/{template.name}", copy=template)

    add("yosys_script", "synthesis/synth_script.ys", yosys_script(device.package))
    add("yosys_adder_map", "synthesis/techlib/adder_map.v", family(s6.adder_map(synth)))
    add("yosys_bram_rules", "synthesis/techlib/bram.txt", reused("s6_mem.txt", ("# RAMB8 (OPTION_SIZE", None)) + (HERE / "yosys/s7_bram.txt").read_text())
    add("yosys_bram_map", "synthesis/techlib/bram_map.v",
        reused("s6_mem_map.v", ("// Both ports are on the one clock", "// A chain of flip-flops as SRL32"))
        + "\n" + (HERE / "yosys/s7_bram_map.v").read_text())
    add("yosys_dsp_map", "synthesis/techlib/dsp_map.v", copy=HERE / "yosys/s7_dsp_map.v")
    add("yosys_cell_sim", "synthesis/techlib/cell_sim.v",
        family(s6.cell_sim(synth, s7.slices)) + hard_cells() + family((s7.SPARTAN6 / "s6_carry_cells.v").read_text()))
    add("yosys_ff_map", "synthesis/techlib/ff_map.v", synth.ff_map())

    corners = []
    for name, process, voltage, temperature, rc, factor, factor_c in CORNERS:
        corners.append(dict(name=name, process=process, voltage=voltage, temperature=temperature, rc=rc))
        data = {key: round(value * (factor_c if key.endswith("_C") else factor), 4) for key, value in typical.items()}
        add("timing_data", f"corners/{name}/timing_data.json", json.dumps(data, indent=2) + "\n", corner=name)
    add("reference_design", "reference/counter8.v", s6.REFERENCE)
    for netlist in sorted((s7.SPARTAN6 / "references").glob("*.blif")) + sorted((HERE / "references").glob("*.eblif")):
        add("reference_design", f"reference/{netlist.name}", copy=netlist)
    if results:
        add("x_reference_results", "reference/expected.json", results)
    (package / "README.md").write_text(fill(README, device, f"docs/{device.package}-datasheet.md" in docs, bool(results)))
    (package / "LICENSE").write_text(s6.APACHE.read_text())
    assert "Spartan-6 database" in s6.NOTICE
    add("x_notice", "NOTICE", s6.NOTICE.replace("@PACKAGE@", device.package)
        .replace("Spartan-6 database", "7-series database"))
    for path, data in docs.items():
        add("x_datasheet", path, data=data)

    manifest.write_text(json.dumps({
        "format_version": "1.0",
        "name": device.package,
        "version": "0.1.0",
        "description": f"{device.family}-like fabric with the columns of an {part.upper()}: logic, block RAM and DSP, dummy timing",
        "license": "Apache-2.0",
        "openfpga": {"min_version": "1.3.17", "max_version": None},
        "timing_units": {"time": "ps", "capacitance": "fF", "resistance": "ohm"},
        "device": {"layout": device.layout, "lut_size": 6, "channel_width": s7.WIDTH, "bitstream": True,
                   "tags": ["tileable", "frac_lut", "carry_chain", "lutram", "bram", "dsp"]},
        "corners": {"default": CORNERS[0][0], "analysis": [c[0] for c in CORNERS], "list": corners},
        "files": listed,
        "flow_defaults": {
            "vpr_options": {"clock_modeling": "ideal", "constant_net_method": "route", "absorb_buffer_luts": "off",
                            "annotated_rr_graph": "on", "remove_dangling_nodes": "off",
                            # the hard blocks of a netlist carry parameters
                            "circuit_format": "eblif",
                            "skip_sync_clustering_and_routing_results": "on"},
            "bitstream": {"link_options": ["--sort_gsb_chan_node_in_edges"],
                          "fixups": ["pb_pin_fixup", "lut_truth_table_fixup"],
                          "fabric_options": ["--compress_routing"]},
        },
        "reference": {"design": "reference/counter8.v", "top": "counter8", **({"expected": expected} if expected else {})},
    }, indent=2) + "\n")
    return package
