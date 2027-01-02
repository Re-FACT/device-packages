# Spartan-7 and Artix-7 modelling

A model of the Spartan-7 CLB, block RAM, DSP, switch box and floorplan for VPR and OpenFPGA.
There are packages for the four dies: XC7S15, XC7S25, XC7S50 and XC7S100. The Artix-7 has the
same tiles; see [Artix-7](#artix-7). Problems met in the tools are in [VPR and OpenFPGA
issues](../vpr-issues.md). The model is built on the generator of the
[Spartan-6 model](../spartan6/spartan6-routing.md), which explains the method:
one switch block template per tile type, block input muxes split into two tile
pins and a mux in the cluster, diagonal wires as bends of 0 ps.

Status: CLBs, routing, block RAM and DSP, with synthesis that infers all of them. Each
package has a datasheet in its `docs/`.

## Sources

- The [prjcombine database](prjcombine/README.md) gives every mux input of the
  switch box, the tiles each wire passes, the wire of each block pin, and the
  columns of each part. All numbers of the model come from it.
- The [prjxray database](https://github.com/f4pga/prjxray-db) (CC0) was compared for
  the switch box of the XC7S50: of the 172 muxes, the 166 that do not drive a long line
  have the same number of sources of every wire class. It has no XC7S15. It also has measured mux and wire
  delays, which this model does not use yet.
- The areas without logic were worked out from the XC7S50, XC7A100T and XC7A200T in prjxray.
- Resource counts of the real parts are from Xilinx DS180.

## Floorplans

`python3 database.py` prints them. L is CLBLL (two SLICEL), M is CLBLM (SLICEM and SLICEL),
B block RAM, D DSP. A clock region is 50 rows. The columns start at x = 2 of the VPR grid.

| Part | Columns x rows | Columns |
|---|---|---|
| XC7S15 | 22 x 50 | `LMLMLMLMLMLMMMDMMBLMLM` |
| XC7S25 | 26 x 100 | `LMLMBMMDMMLMLMBLMMDMMBLMLM` |
| XC7S50 | 38 x 150 | `LMLMBMMDMMLLLLLLLMLMLMLMLMBLMMDMMBLMLM` |
| XC7S100 | 48 x 200 | `LMLMBMMDMMLLLLLLLMLMLMLMLMLMLMLMLMLMBLMMDMMBLMLM` |

| | LUT6 | LUT6 usable as RAM | 36 Kb block RAM | DSP48E1 |
|---|---|---|---|---|
| XC7S15 | 8,000 | 2,400 | 10 | 20 |
| XC7S25 | 14,600 | 5,000 | 45 | 80 |
| XC7S50 | 32,600 | 9,600 | 75 | 120 |
| XC7S100 | 64,000 | 17,600 | 120 | 160 |

These are the counts of the model and of the part: they are equal, and `database.py`
stops if they are not.

The XC7S6 is an XC7S15 and the XC7S75 an XC7S100 with less of it enabled. Which part of
the die that is, is not known. `new_device.py` makes a package for them too, with the
whole die, so a design that fits there may not fit the part. The repository has none.

### Artix-7

The Artix-7 has the tiles and the switch box of the Spartan-7, so only the floorplan is new.
The packages are in `Xilinx/Artix7`.

| Die | Columns x rows | LUT6 | LUT6 usable as RAM | 36 Kb block RAM | DSP48E1 | Also sold as |
|---|---|---|---|---|---|---|
| XC7A25T | 26 x 100 | 14,600 | 5,000 | 45 | 80 | XC7A12T |
| XC7A50T | 38 x 150 | 32,600 | 9,600 | 75 | 120 | XC7A15T, XC7A35T |
| XC7A100T | 52 x 200 | 63,400 | 19,000 | 135 | 240 | XC7A75T |
| XC7A200T | 100 x 250 | 134,600 | 46,200 | 365 | 740 | |

All counts equal DS180. The XC7A25T and XC7A50T have the same architecture and templates as
the XC7S25 and XC7S50: their transceivers take the area that is without logic there. In the
XC7A200T the transceivers sit inside the array, in four areas of 19 columns; those were
compared column by column with the tile grid of prjxray. Transceivers, PCIe and XADC are not
modelled. The smaller parts of a die get the whole die, as on the Spartan-7.

`counter8` was taken to a bitstream at full size on the XC7A25T (19 minutes), XC7A50T (41)
and XC7A100T (78); the results are in their manifests. On the XC7A200T it was placed and
routed, but the run was stopped after two hours while OpenFPGA built the fabric, so that
package has no expected result yet. To add it, run `new_device.py xc7a200t --openfpga
<OpenFPGA tree>` and allow several hours. The block RAM and DSP netlists were not run on an
Artix-7 at full size, and the packages have no datasheets yet.

### Areas without logic

The columns of the database go from the bottom to the top of the die, but some blocks
cover a part of them:

| Block | Area | Source |
|---|---|---|
| Configuration block | the six CLBLL columns left of its own, in the region `reg_cfg` and the one below | worked out |
| PCIe block | as `pcie2` in the database says | database |
| Transceivers | the last block RAM column and all to the right of it, in the regions with `gt` | regions from the database, columns worked out |

A Spartan-7 has no PCIe or transceivers, but the XC7S25 and XC7S50 are on the die of an
Artix-7 part that does. The worked-out areas are those of the larger dies in prjxray, and
with them every die has the counts of DS180.

The model has only routing there: tiles of type `EMPTY` with their own switch block
template, in which every wire goes on as elsewhere. A column that is empty from bottom to
top is left out, as are the I/O, clock management, clock spine and configuration columns,
so wires cross their place as if it had no width.

## Against the Spartan-6 model

| | Spartan-6 | Spartan-7 |
|---|---|---|
| CLB | SLICEX with a SLICEL or SLICEM | two SLICEL, or a SLICEM and a SLICEL |
| Carry chains and F7/F8 | one slice of a CLB | both slices |
| Initial value of a flip-flop | its reset value | its own bit |
| Channel width | 112 | 192 |
| Segments | L1, L2, L4 | L1, L2, L4, L6 |
| Sources of a mux | any tap of a wire | only the end of a wire |
| Block RAM and DSP height | 4 rows | 5 rows |

## Wires

Per tile and direction. The four or eight wires of a class are separate lanes.

| Class | Path, in tiles | Segments |
|---|---|---|
| Single, 8 | 1 | L1 |
| Double, 4 | 2 straight | L2 |
| Diagonal double, 4 each | 1 vertical, 1 horizontal | L1, L1 |
| Quad, 4, east and west | 4 straight | L4 |
| Hex, 4, north and south | 6 straight | L6 |
| Diagonal hex, 4 each | 1 horizontal, 4 vertical, 1 horizontal | L1, L4, L1 |

VPR has one channel width and one set of segments for both directions. The
vertical channels need 16 L1, 4 L2, 8 L4 and 4 L6 lanes per direction, the
horizontal ones 32, 4, 4 and none; both get the larger number of each. The lanes
that a direction does not use have no driver. So 80 of the 192 horizontal tracks
and 32 of the vertical ones are unused.

## What is left out

`generate.py` prints these counts. Of 1920 inputs of the routing wire muxes, 1812
are connected.

| Left out | Effect |
|---|---|
| Long lines LH (12 tiles), LV (18) and LVB (12), all bidirectional | 64 routing mux inputs; long connections take more hops |
| Wire ends in the row above or below | 44 routing mux inputs, and some of the block input muxes |
| Bounces from the row above or below | 1.5 of the 25 inputs of a LUT input mux, on average |
| GFAN and constants as mux inputs | constants are routed as nets |
| Regional clocks | one ideal global clock |
| Southbound doubles and hexes at block pins | a gap of the VPR templates, as in the Spartan-6 model |

Singles 3 and 4 start one row away from their mux, and are heard in that row and in
the row of the mux. The model starts and ends them in the row of the mux.

## Slice

The cells are those of the Spartan-6 model under the name `s7_*`, except for the
storage element, [s7_cell.v](spartan7_routing/s7_cell.v), which has a bit for the
initial value. A primitive whose initial value is not its reset value has the
suffix `_INIT0` or `_INIT1`, such as `FDRE_INIT1`.

OpenFPGA numbers the primitives of a type through the whole tile. With two slices
of one type in a tile, a slice needs as many physical cells of a type as there are
primitives of it. So the four main elements and the four O5 flip-flops are two
physical types here (`SPLIT_CELLS` in slices.py).

VPR restricts carry chains that continue in the next CLB. It takes their starting
points from the first tile type with the pack pattern (`chain_root_pins` in
prepack.cpp), so they go into CLBLL tiles only, and it allows one of them per tile.
In the XC7S15 that is 400 of the 1,000 CLBs and 1,600 of the 8,000 carry bits. In a
packing test on the full grid, 80 chains of 16 bits fit and 104 did not. Chains of
up to 4 bits also go into the CLBLM tiles, into both slices, once the CLBLL tiles
are full (500 of them fit). Both chains of a tile are in the fabric. Another name
for the pattern in CLBLM would not help, since a chain is tied to one pattern before
packing. It takes a change in VPR.

## Unused inputs

An unused routing mux gives the inverse of its constant input. The generator sets that
constant to 0, so **an open input reads 1**, as in the hardware. The Spartan-6 model
keeps the constant of the OpenFPGA sample, 1, so an open input there reads 0; its
netlists drive every input of a hard block.

## Block RAM

A site is one `RAMB36` or two `RAMB18`, five rows tall, with one switch block template
for each row. [blocks.py](spartan7_routing/blocks.py) has the pins and
[s7_bram.v](spartan7_routing/s7_bram.v) the circuit with its 79 configuration bits: 26
for each of the three RAMs, and one that splits the site.

The pins come from the database (tile class `BRAM`). A `RAMB36` has its even data bits
on the pins of the lower half and the odd ones on those of the upper. OpenFPGA maps a
port onto a range of pins, so the primitive has two ports for each word: `dia0` holds
the even bits and `dia1` the odd ones.

Assumed, because the database does not say it:

- A `RAMB36` takes address, enables and resets from the pins of the lower half. Vivado
  drives both halves.
- The write enables of a `RAMB18` are on WEA0 and WEA1, and WEBWE0 to WEBWE3, of its half.

Not modelled: initial contents, INIT and SRVAL other than 0, FIFO, ECC, the 64K cascade
and separate clocks. A read of a word that the other port writes at the same edge gives
the old word; the hardware does not define that in every mode.

A port that only reads still needs a 0 on its write enables, also the read port of a
simple dual port RAM: they have no inversion, and open they read 1.

## DSP48E1

A tile is two slices, five rows tall. [s7_dsp48e1.v](spartan7_routing/s7_dsp48e1.v) is
one slice with 139 configuration bits, 96 of them for PATTERN and MASK. It has the
pre-adder, multiplier, ALU with SIMD and logic functions, pattern detector, all the
pipeline registers and all five cascades.

The cascades run from slice 0 to slice 1 inside the tile and from slice 1 to slice 0 of
the tile above. Bit 0 of the P cascade has a pack pattern, so VPR packs and places
connected slices as a chain. Only one cascade can have one: VPR makes a chain of the first
pattern out of every slice, also of one that does not use that cascade, and leaves none
for the others. So slices with an A or B cascade have to be linked by the P cascade too.
Yosys infers the A and B cascades only between such slices. The netlist `dsp_cascade` is one of three slices:
it takes both slices of a tile and slice 0 of the tile above.

CARRYOUT bits that UG479 calls invalid in a mode are not masked.

## Inference

The script of the packages follows the one of the Spartan-6 packages. The files are in
[yosys](spartan7_routing/yosys).

- **Block RAM**: `memory_libmap` with `s7_bram.txt`. It picks a RAMB18 or RAMB36, as true
  dual port up to x36 or simple dual port up to x72. Both ports have to be on one clock.
- **DSP**: `mul2dsp` with the Yosys map of the family, then `xilinx_dsp -family xc7`, which
  takes in registers, the pre-adder, the post-adder and cascades. `s7_dsp_map.v` turns the
  vendor cell into the one of this model and its parameters into `MODE`.
- An input that is constant 1 or unused stays open and reads 1. Where the pin can be
  inverted, a constant 0 is an open pin with its bit in `MODE`, so neither takes a wire.
- A DSP without registers has a constant 1 for its clock. VPR takes the net at a clock pin for
  a clock and does not route it, so the other pins on it stay open and read 1. With a
  constant 0 there, every other 0 of the design would read 1 too.
- Not inferred: the output register of a block RAM, initial contents, and the logic
  functions and pattern detector of the DSP.

## Checks of the blocks

| Check | What | Result |
|---|---|---|
| `check_vendor.py` | the cells against the Xilinx UNISIM models, random configurations and inputs | 40 RAMB36, 48 RAMB18 and 96 DSP48E1 configurations agree |
| `check_references.py` | 23 netlists on the cells against check models written from their purpose | all agree |
| `check.py` | the same netlists on a programmed fabric | all agree, with 1,500 half cycles of random inputs |
| `check.py` | 24 Verilog designs without primitives, synthesized by the script of the package | all infer what they should, and all agree |
| `check.py` | a block RAM and a DSP netlist on an array with an area without logic | both agree |

`check_vendor.py` needs `RAMB36E1.v`, `RAMB18E1.v`, `DSP48E1.v` and `glbl.v` of the
[UNISIM library](https://github.com/Xilinx/XilinxUnisimLibrary) (Apache-2.0), which are
not kept here. The checks of the netlists are repeated with a broken check model, which
they have to notice.

## Scripts

In [spartan7_routing](spartan7_routing). They load the Spartan-6 modules and change
their settings, so a change there has to be checked for both families: rebuild the
Spartan-6 packages with `new_device.py --no-build`, which must leave them as they are.

```bash
python3 database.py                                          # the parts
python3 generate.py <OpenFPGA tree> <directory> --part xc7s15
python3 make_references.py                                   # block RAM and DSP netlists
python3 check_references.py <work directory>                 # the netlists on the cells
python3 check_vendor.py <vendor directory> <work directory>  # the cells against UNISIM
python3 check.py <OpenFPGA tree> <empty work directory>      # simulation
python3 new_device.py xc7s25 --openfpga <OpenFPGA tree>      # a package, for any part
```

`new_device.py` works as the one for Spartan-6: it writes the package, checks it, and takes
`counter8` to a bitstream at full size. `--no-build` leaves out the last step. With
`--references` it also takes the 13 slice netlists and the 23 of the block RAM and DSP to a
bitstream; all pass for the XC7S15 and the XC7S25, and `reference/expected.json` has the
results. It needs `weft` on `PYTHONPATH`.

The datasheets come from [datasheet](datasheet): `chain_length.py` measures the
configuration chain, and `datasheet.py <part>` writes the markdown, figures and PDF. Run
`new_device.py <part> --no-build` afterwards to list them in the package.

## Next steps

1. Initial contents and the output register of block RAM.
2. Carry chains in the CLBLM tiles, which takes a change in VPR.
3. Long lines.
4. Delays from prjxray in place of the dummy values.
