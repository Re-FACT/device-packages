# Spartan-7 modelling

A model of the Spartan-7 CLB, block RAM, DSP, switch box and floorplan for VPR and OpenFPGA,
starting with the XC7S15. It is built on the generator of the
[Spartan-6 model](../spartan6/spartan6-routing.md), which explains the method:
one switch block template per tile type, block input muxes split into two tile
pins and a mux in the cluster, diagonal wires as bends of 0 ps.

Status: CLBs, routing, synthesis of logic, block RAM and DSP. Block RAM and DSP have
to be instantiated; synthesis does not infer them yet.

## Sources

- The [prjcombine database](prjcombine/README.md) gives every mux input of the
  switch box, the tiles each wire passes, the wire of each block pin, and the
  columns of each part. All numbers of the model come from it.
- The [prjxray database](https://github.com/f4pga/prjxray-db) (CC0) was compared for
  the switch box of the XC7S50: of the 172 muxes, the 166 that do not drive a long line
  have the same number of sources of every wire class. It has no XC7S15. It also has measured mux and wire
  delays, which this model does not use yet.
- Resource counts of the real parts are from Xilinx DS180.

## XC7S15 floorplan

One clock region: 50 rows. The core columns, from x = 2:

| x | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Type | L | M | L | M | L | M | L | M | L | M | L | M | M | M | D | M | M | B | L | M | L | M |

L is CLBLL (two SLICEL), M is CLBLM (SLICEM and SLICEL), B block RAM, D DSP.

| | Model | XC7S15 |
|---|---|---|
| CLBs | 1000 | 1000 |
| LUT6 | 8000 | 8000 |
| LUT6 usable as RAM | 2400 | 2400 |
| 36 Kb block RAM sites | 10 | 10 |
| DSP48E1 | 20 | 20 |

The database lists 26 CLB columns, 1300 CLBs. The part has 1000: the configuration
block covers the six CLBLL columns to the left of its own column. The database
does not record that area. It was worked out from the CLB count, and from the
floorplan of the XC7S50 in prjxray, where the six CLBLL columns next to the
configuration column are there in only one of its three regions. The model leaves those columns out, together
with the I/O, clock management, clock spine and configuration columns, so wires
cross their place as if it had no width.

In larger parts the block covers those columns in some regions only (two of three in
the XC7S50), so the grid is not uniform. [database.py](spartan7_routing/database.py)
refuses such parts until that is modelled.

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
the tile above. Bit 0 of the A, B and P cascades has a pack pattern each, so VPR packs
and places connected slices as a chain. The netlist `dsp_cascade` is one of three slices:
it takes both slices of a tile and slice 0 of the tile above.

CARRYOUT bits that UG479 calls invalid in a mode are not masked.

## Checks of the blocks

| Check | What | Result |
|---|---|---|
| `check_vendor.py` | the cells against the Xilinx UNISIM models, random configurations and inputs | 40 RAMB36, 48 RAMB18 and 96 DSP48E1 configurations agree |
| `check_references.py` | 23 netlists on the cells against check models written from their purpose | all agree |
| `check.py` | the same netlists on a programmed fabric | all agree, with 1,500 half cycles of random inputs |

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
python3 make_package.py xc7s15 --openfpga <OpenFPGA tree>    # the package
```

With `--references` it also takes the 13 slice netlists and the 23 of the block RAM and
DSP to a bitstream on the full-size part; all pass for the XC7S15 and `reference/expected.json` has the results.

`make_package.py` needs `weft` on `PYTHONPATH`, as `new_device.py` does.

## Next steps

1. Inference of block RAM and DSP in synthesis.
2. Initial contents of block RAM.
3. Long lines.
4. Delays from prjxray in place of the dummy values.
5. XC7S25 and XC7S50: a grid with the hole of the configuration block, and the
   Spartan-7 parts XC7S75 and XC7S100.
