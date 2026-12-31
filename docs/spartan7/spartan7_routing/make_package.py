#!/usr/bin/env python3
"""Build the device package of a Spartan-7 part (openspec/specs/device-package/spec.md).

Usage: make_package.py <part>... --openfpga <OpenFPGA tree>
                       [--out <directory>]     Xilinx/Spartan7 by default
                       [--no-build]            do not take counter8 to a bitstream
                       [--references]          record every netlist of reference/ too
                       [--jobs <n>]            netlists at once, by default 4

Writes <out>/s7_<part> with its checksums, runs "weft package check" and records
the result of counter8. The parts that have a floorplan are those that database.py
prints. Needs the Python that has weft, and xmllint. All timing values are dummies.
"""
import argparse
import importlib.util
import json
import re
import shutil
import subprocess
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
    ('<fixed_layout ', 0, "I/O ring around the logic array. The EMPTY columns inside are those of the block RAM and DSP"),
    ('<segmentlist>', 0, "Singles, doubles, quads (east, west) and hexes (north, south). Diagonals are bends in "
                         "the switch block templates"),
    ('<pb_type name="clb">', 0, "CLB of two SLICEL"),
    ('<mode name="physical"', 0, "What the fabric is built from; not used for packing"),
    ('<mode name="logic"', 0, "Packing mode: LUTs, carry chain, wide multiplexers and storage"),
    ('<pb_type name="clbm">', 0, "CLB of a SLICEM and a SLICEL"),
    ('<pb_type name="luta"', 0, "The LUTs of a SLICEM, A to D, are different primitives"),
    ('<directlist>', 0, "Carry chains up the column, one for each slice of a tile"),
]
OPENFPGA_COMMENTS = [
    ('<circuit_model type="hard_logic" name="s7_cell"', 0, "Storage element: flip-flop or latch"),
    ('<circuit_model type="hard_logic" name="s7_mux2"', 0, "F7 and F8 multiplexer"),
    ('<circuit_model type="hard_logic" name="s7_carry1"', 0, "One bit of the carry chain"),
    ('<circuit_model type="lut" name="s7_mlut"', 0, "SLICEM LUT6: logic, RAM or shift register"),
    ('<switch name="sw_zero"', 0, "The bend of a diagonal wire"),
    ('<direct_connection>', 0, "Carry chains between tiles"),
]


def cut(text, start, end):
    """text without the part from start up to end (its end, if None)."""
    assert text.count(start) == 1 and (end is None or text.count(end) == 1), (start, end)
    return text[:text.index(start)] + ("" if end is None else text[text.index(end):])


def family(text):
    """Names of the Spartan-6 files under the name of this family."""
    return text.replace("S6_", "S7_").replace("_s6_", "_s7_").replace("s6_xc6slx9", "the Spartan-7 packages")


def yosys_script(package):
    """The script of the Spartan-6 parts without its block RAM and DSP."""
    text = cut(s6.YOSYS_PART, "# DSP48A1: Yosys works", "# shift registers with a variable tap")
    text = cut(text, "# again: a registered sum", "\n# shift registers with a variable tap")
    header = "# RAM64X1/32X2/128X1/256X1, SRL32, RAMB8, RAMB16 and DSP48A1."
    assert header in text
    text = text.replace(header, "# RAM64X1/32X2/128X1/256X1 and SRL32. No block RAM or DSP yet.")
    legalize = next(line for line in s6.yosys_script(synth).splitlines() if line.startswith("dfflegalize "))
    return family(text.replace("@PACKAGE@", package).replace("dfflegalize LEGALIZE", legalize))


def reused(name, *pieces):
    """A Spartan-6 mapping file without the named pieces: (start, end)."""
    text = (s7.SPARTAN6 / "yosys" / name).read_text()
    for piece in pieces:
        text = cut(text, *piece)
    return family(text)


README = """# @PACKAGE@

A fabric with the CLBs, the switch box and the floorplan of the Spartan-7 @PART@,
for the VPR and OpenFPGA flow. It is a first step: **the block RAM and DSP are not
there yet, and all timing values are placeholders.** It is a model for trying out
the flow, not a description of the silicon.

| | This package | @PART@ |
|---|---|---|
| Core grid | @NCOLUMNS@ columns x @ROWS@ rows | the same columns, and more for clocks, I/O and configuration |
| CLBs | @CLBS@: @CLBLL@ CLBLL (two SLICEL), @CLBLM@ CLBLM (SLICEM and SLICEL) | @REAL_CLBS@ |
| LUT6 | @LUTS@ | @REAL_LUTS@ |
| LUT6 usable as RAM | @RAM_LUTS@ | @REAL_RAM_LUTS@ |
| Flip-flops | @FLIP_FLOPS@ | @REAL_FLIP_FLOPS@ |
| 36 Kb block RAM | none; @BRAMS@ sites reserved | @REAL_BRAMS@ |
| DSP48E1 | none; @DSPS@ sites reserved | @REAL_DSPS@ |
| Routing | custom graph (`routing/`), @WIDTH@ tracks, segments L1, L2, L4, L6 | singles, doubles, quads, hexes and long lines |
| I/O | a ring of generic pads | @REAL_IO@ |
| Configuration | scan chain | frames |

Columns, from x = 2, as in the prjcombine database: `@COLUMNS@`
(L CLBLL, M CLBLM, B block RAM, D DSP). The B and D columns hold routing only.
The six CLB columns that the configuration block covers are left out.

## Primitives

| Primitive | Inferred from Verilog | Notes |
|---|---|---|
| LUT6, two LUT5 | yes | |
| `MUXF7`, `MUXF8` | functions of 7 and 8 inputs | in both slices of a CLB |
| `CARRY1` | add, subtract, compare of 3 to @MAX_CHAIN@ bits | one bit of a CARRY4; see Limits |
| `FD*`, `LD*` | yes, with any initial value | `_INIT0`, `_INIT1`: initial value other than the reset value |
| `RAM64X1`, `RAM32X2`, `RAM128X1`, `RAM256X1` | memory with an asynchronous read | no initial contents |
| `SRL32` | chain of 4 or more flip-flops without reset | starts at 0 |
| `SRL16X2`, `AND2B1L`, `OR2L` | no | instantiate them |
| Block RAM, DSP48E1 | not available | a memory with a clocked read becomes LUT RAM and flip-flops, a multiplier LUTs |

## Limits

- VPR puts a carry chain of more than 4 bits only into CLBLL tiles, one per tile. That
  is @LONG_CARRY@ carry bits in all. A design that needs more does not pack.
- The long lines (LH, LV, LVB) are left out, so a long connection takes several
  hexes or quads.
- A wire that ends in the row above or below its switch box is not heard there.
- The clock is one ideal global net; there are no BUFG, MMCM, PLL or regional clocks.
- VPR's analysis is not run on the final result
  (`skip_sync_clustering_and_routing_results`), as in the Spartan-6 packages.
- The fabric was simulated on small arrays with all column types, not at full size.

The files are generated by `docs/spartan7/spartan7_routing/make_package.py`; the
notes on the model are in `docs/spartan7/spartan7.md`.

## License

Apache-2.0, see `LICENSE`. Material from OpenFPGA stays under the MIT license,
see `NOTICE`. Spartan-7 and @PART@ name the device this model imitates; it is
not a Xilinx or AMD product.
"""


def fill(text, device):
    luts, ram_luts, brams, dsps = device.real
    values = {"PACKAGE": device.package, "PART": device.part.upper(), "COLUMNS": device.columns,
              "NCOLUMNS": len(device.columns), "ROWS": device.rows, "CLBS": device.luts // 8,
              "CLBLL": device.count["L"] * device.rows, "CLBLM": device.count["M"] * device.rows,
              "LUTS": device.luts, "RAM_LUTS": device.ram_luts, "FLIP_FLOPS": device.flip_flops,
              "BRAMS": device.brams, "DSPS": device.dsps, "WIDTH": s7.WIDTH, "MAX_CHAIN": MAX_CHAIN, 
              "LONG_CARRY": 4 * device.count["L"] * device.rows,
              "REAL_CLBS": luts // 8, "REAL_LUTS": luts, "REAL_RAM_LUTS": ram_luts, "REAL_FLIP_FLOPS": 2 * luts,
              "REAL_BRAMS": brams, "REAL_DSPS": dsps, "REAL_IO": "3.3 V I/O with SERDES and delay lines"}
    return re.sub(r"@([A-Z_]+)@", lambda word: str(values[word[1]]), text)


def build(part, openfpga, out):
    """Write the package and return its directory. Results recorded before are kept."""
    device, openfpga = s7.database.device(part), Path(openfpga).resolve()
    package = Path(out).resolve() / device.package
    manifest, results = package / "device_package.json", package / "reference/expected.json"
    expected = json.loads(manifest.read_text())["reference"].get("expected") if manifest.exists() else None
    results = results.read_text() if results.exists() else None
    shutil.rmtree(package, ignore_errors=True)
    listed = []

    def add(kind, path, text=None, copy=None, **more):
        (package / path).parent.mkdir(parents=True, exist_ok=True)
        (package / path).write_bytes(Path(copy).read_bytes() if copy else text.encode())
        listed.append(dict(type=kind, path=path, **more))

    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        s7.generate(openfpga, work, device.columns, device.rows, quiet=True)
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
        add("simulation_setting", "arch/simulation_setting.xml", license="MIT",
            copy=openfpga / "openfpga_flow/openfpga_simulation_settings/fixed_sim_openfpga.xml")
        add("crr_sb_maps", "routing/sb_maps.yml", copy=work / "maps.yml")
        for template in sorted((work / "tpl").glob("*.csv")):
            add("crr_sb_template", f"routing/templates/{template.name}", copy=template)

    add("yosys_script", "synthesis/synth_script.ys", yosys_script(device.package))
    add("yosys_adder_map", "synthesis/techlib/adder_map.v", family(s6.adder_map(synth)))
    add("yosys_bram_rules", "synthesis/techlib/bram.txt", reused("s6_mem.txt", ("# RAMB8 (OPTION_SIZE", None)))
    add("yosys_bram_map", "synthesis/techlib/bram_map.v",
        reused("s6_mem_map.v", ("// Both ports are on the one clock", "// A chain of flip-flops as SRL32")))
    add("yosys_cell_sim", "synthesis/techlib/cell_sim.v",
        family(s6.cell_sim(synth, s7.slices) + (s7.SPARTAN6 / "s6_carry_cells.v").read_text()))
    add("yosys_ff_map", "synthesis/techlib/ff_map.v", synth.ff_map())

    corners = []
    for name, process, voltage, temperature, rc, factor, factor_c in CORNERS:
        corners.append(dict(name=name, process=process, voltage=voltage, temperature=temperature, rc=rc))
        data = {key: round(value * (factor_c if key.endswith("_C") else factor), 4) for key, value in typical.items()}
        add("timing_data", f"corners/{name}/timing_data.json", json.dumps(data, indent=2) + "\n", corner=name)
    add("reference_design", "reference/counter8.v", s6.REFERENCE)
    for netlist in sorted((s7.SPARTAN6 / "references").glob("*.blif")):
        add("reference_design", f"reference/{netlist.name}", copy=netlist)
    if results:
        add("x_reference_results", "reference/expected.json", results)
    (package / "README.md").write_text(fill(README, device))
    (package / "LICENSE").write_text(s6.APACHE.read_text())
    assert "Spartan-6 database" in s6.NOTICE
    add("x_notice", "NOTICE", s6.NOTICE.replace("@PACKAGE@", device.package)
        .replace("Spartan-6 database", "7-series database"))

    manifest.write_text(json.dumps({
        "format_version": "1.0",
        "name": device.package,
        "version": "0.1.0",
        "description": f"Fabric with the CLBs, routing and floorplan of an {part.upper()}; no block RAM or DSP yet, dummy timing",
        "license": "Apache-2.0",
        "openfpga": {"min_version": "1.3.17", "max_version": None},
        "timing_units": {"time": "ps", "capacitance": "fF", "resistance": "ohm"},
        "device": {"layout": device.layout, "lut_size": 6, "channel_width": s7.WIDTH, "bitstream": True,
                   "tags": ["tileable", "frac_lut", "carry_chain", "lutram"]},
        "corners": {"default": CORNERS[0][0], "analysis": [c[0] for c in CORNERS], "list": corners},
        "files": listed,
        "flow_defaults": {
            "vpr_options": {"clock_modeling": "ideal", "constant_net_method": "route", "absorb_buffer_luts": "off",
                            "annotated_rr_graph": "on", "remove_dangling_nodes": "off",
                            "skip_sync_clustering_and_routing_results": "on"},
            "bitstream": {"link_options": ["--sort_gsb_chan_node_in_edges"],
                          "fixups": ["pb_pin_fixup", "lut_truth_table_fixup"],
                          "fabric_options": ["--compress_routing"]},
        },
        "reference": {"design": "reference/counter8.v", "top": "counter8", **({"expected": expected} if expected else {})},
    }, indent=2) + "\n")
    return package


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("parts", nargs="+", metavar="part")
    parser.add_argument("--openfpga", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=HERE.parents[2] / "Xilinx/Spartan7")
    parser.add_argument("--no-build", action="store_true")
    parser.add_argument("--references", action="store_true")
    parser.add_argument("--jobs", type=int, default=4)
    options = parser.parse_args()
    for part in options.parts:
        package = build(part, options.openfpga, options.out)
        new_device.check(package)
        print(f"{package.name}: written", flush=True)
        if not options.no_build:
            new_device.record(package)
            new_device.check(package)
        if options.references:
            if new_device.check_references.main(["package", str(package), "--record", "--jobs", str(options.jobs)]):
                return 1
            new_device.check(package)
    return 0


if __name__ == "__main__":
    sys.exit(main())
