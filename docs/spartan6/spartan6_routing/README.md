# Routing scripts

The extraction scripts read two pages of the prjcombine Spartan-6
documentation. Copies are in [../prjcombine](../prjcombine/README.md). Run these
from this directory; `int.json` is an output.

```bash
python3 -I parse_int_muxes.py ../prjcombine/interconnect_tiles-int.html int.json
```

```bash
python3 -I trace_wires.py ../prjcombine/interconnect_index.html int.json
```

The first prints the source-by-destination counts of the INT switch box and
writes every mux to `int.json`. The second prints the tile offsets each wire
reaches and which taps feed which muxes.

## Split-bend test

[bend_test/run.py](bend_test/run.py) checks that a custom routing graph can form
a bend from two straight wires, through VPR and OpenFPGA. It also checks that
routed nets use bends and that the bend switch adds no delay. It needs an
OpenFPGA tree that is already built.

```bash
python3 -I bend_test/run.py <OpenFPGA tree> <empty work directory>
```

## Template generator

[generate.py](generate.py) writes a VPR architecture, the matching OpenFPGA
architecture, switch block templates and their map, with the routing muxes of
the Spartan-6 switch box. `--size` sets the logic array (default 10 x 10).

```bash
python3 -I generate.py ../prjcombine/interconnect_index.html int.json <OpenFPGA tree> <output directory>
```

[check.py](check.py) generates into an empty directory, runs VPR and OpenFPGA on
a random netlist, and checks the routing graph and netlists against the switch
box. It takes under a minute.

```bash
python3 -I check.py ../prjcombine/interconnect_index.html int.json <OpenFPGA tree> <empty work directory>
```

The logic block is in [slices.py](slices.py), its storage cell in
[s6_cell.v](s6_cell.v) and its wide muxes and carry bit in
[s6_logic.v](s6_logic.v). [check_seq.py](check_seq.py) simulates the cell and a
programmed fabric with every storage primitive. It needs `iverilog`, and uses
`xrun` for the fabric if present: iverilog takes far longer than 10 minutes there.

```bash
python3 -I check_seq.py ../prjcombine/interconnect_index.html int.json <OpenFPGA tree> <empty work directory>
```

[check_logic.py](check_logic.py) does the same for the carry chain and the F7/F8
muxes, against plain Verilog arithmetic. Its header lists the rules a netlist
has to follow.

```bash
python3 -I check_logic.py ../prjcombine/interconnect_index.html int.json <OpenFPGA tree> <empty work directory>
```

[synth.py](synth.py) synthesizes Verilog with Yosys into those primitives.
[check_synth.py](check_synth.py) checks it on the fabric with
[synth_test.v](synth_test.v). It needs `yosys`.

The script of the `s6_xc6slx9` package infers more, without `synth.py`: its
maps are in [yosys/](yosys), [s6_arith_map.v](s6_arith_map.v) and
[s6_lut_map.v](s6_lut_map.v). [check_synth_package.py](check_synth_package.py)
synthesizes each design of [synth_designs/](synth_designs) with that script and
simulates it on the programmed fabric:

```bash
python3 -I check_synth_package.py <package directory> ../prjcombine/interconnect_index.html int.json <OpenFPGA tree> <empty work directory>
```

```bash
python3 -I check_synth.py ../prjcombine/interconnect_index.html int.json <OpenFPGA tree> <empty work directory>
```

[s6_lut6.v](s6_lut6.v) models one SLICEM LUT6 with its distributed RAM and shift
register modes. `generate.py --slicem` builds the fabric with it, and
[check_mem.py](check_mem.py) tests that fabric:

```bash
python3 -I check_mem.py ../prjcombine/interconnect_index.html int.json <OpenFPGA tree> <empty work directory>
```

`--mixed` builds alternating SLICEM and SLICEL columns instead; the three
fabric checks accept it too. [make_package.py](make_package.py) builds the
64 x 64 device package with it:

```bash
python3 -I make_package.py ../prjcombine/interconnect_index.html int.json <OpenFPGA tree> <directory for the package>
```

```bash
python3 -I <Weft>/scripts/weft_package.py checksums <directory for the package>/s6_clb_64x64
```

The package also holds one netlist per slice feature, from
[references/](references), each with a Verilog model of what it means.
[check_references.py](check_references.py) simulates each on an 8 x 8 fabric,
and runs each through Weft on the package:

```bash
python3 -I check_references.py sim ../prjcombine/interconnect_index.html int.json <OpenFPGA tree> <empty work directory>
```

```bash
PYTHONPATH=<Weft>/build/openfpga:<Weft>/python python3 check_references.py package <package directory>
```

Add `--record` after a change that is meant to move the results.

### Packages of Spartan-6 parts

[new_device.py](new_device.py) makes `Xilinx/Spartan6/s6_<part>` in one step: it reads the columns
and rows of the part from the database ([devices.py](devices.py)), builds the
package, writes the checksums, checks it, and records the result of `counter8`.
Nothing has to be edited for another part; `devices.py` prints those there are.

```bash
export PYTHONPATH=<Weft>/build/openfpga:<Weft>/python OPENFPGA_PYTHON_PATH=<Weft>/build/openfpga
python3 devices.py
python3 new_device.py xc6slx150 --openfpga <OpenFPGA tree>
```

Give it several parts to make them all, `--no-build` to stop after the check, and
`--references` to record every netlist of `reference/` too. Run it again after a
change of the generator; it prints what moved. The figures of the real part, which
the README of the package compares with, are in `REAL` in `devices.py`.

The datasheet in `docs/` of a package is made by
[../datasheet/datasheet.py](../datasheet/datasheet.py) from one text for all parts,
[../datasheet/datasheet.md](../datasheet/datasheet.md). Change that text, not the
copies. A new part first needs an entry in `FACTS`; its configuration length comes
from [../datasheet/chain_length.py](../datasheet/chain_length.py). Then:

```bash
CHROME=<chrome> python3 ../datasheet/datasheet.py xc6slx150
python3 new_device.py xc6slx150 --openfpga <OpenFPGA tree> --no-build
```

The second lists the files in the manifest and the README, and writes the checksums.

The cell's own testbench is
[tb_s6_lut6.v](tb_s6_lut6.v):

```bash
iverilog -g2012 -o tb.vvp tb_s6_lut6.v s6_lut6.v && vvp tb.vvp
```
