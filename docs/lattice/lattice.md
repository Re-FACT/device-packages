# iCE40 and ECP5 modelling

Models of the logic tile, its routing and the floorplan of two Lattice families, for VPR and
OpenFPGA. Both are built on the method of the [Spartan-6 model](../spartan6/spartan6-routing.md):
one switch block template per tile type lists every connection.

Status: first step. Logic, carry chains and general routing work from Verilog to a simulated
bitstream. Block RAM, DSP and real I/O are missing, and there are no device packages yet.

## Sources

Every mux input comes from the prjcombine databases ([iCE40](../ice40/prjcombine/README.md),
[ECP5](../ecp5/prjcombine/README.md)). The data was not compared with a second source such as
IceStorm or Trellis. Delays are placeholders.

## What is modelled

| | iCE40 | ECP5 |
|---|---|---|
| Logic tile | 8 logic cells: LUT4, carry, flip-flop, one output each | 4 slices: 2 LUT4, 2 carry bits, PFUMX, 2 flip-flops; 16 outputs |
| Flip-flop | enable, set or reset, synchronous or not, either clock edge | same |
| Carry chain | up the column | along the row, to the east |
| Wires | span4 and span12, driven both ways; neighbour outputs | X1, X2 and X6, one driver each |
| Local muxes | 32 | 8 (X0) |
| VPR channel width | 256, all in one-tile pieces | 84 |
| Muxes of a tile in the model | 260 wire and local, 34 block input | 56 wire, 8 local, 48 block input |

Three iCE40 choices differ from the hardware:

- **Span wires.** VPR has no bidirectional wires. Each span is two chains of one-tile pieces,
  one each way. A signal reaches the same tiles, but a span can carry two signals, so the
  model has up to twice the real capacity. Do not take routability figures from it.
- **Local muxes** are one-tile wires, so that the router chooses them
  ([issue 22](../vpr-issues.md#packing)).
- **Pads** hear the local muxes of their tile, as in a real I/O tile. The rest of the I/O
  tiles is a stand-in in both families.

## Floorplans

`python3 database.py` prints them. All LUT counts equal those of the part. Block RAM and DSP
columns (iCE40) or rows (ECP5) keep their place, with routing only.

| Part | Columns x rows | LUT4 |
|---|---|---|
| iCE40LP384 | 6 x 8 | 384 |
| iCE40HX1K | 12 x 16 | 1,280 |
| iCE40HX8K | 32 x 32 | 7,680 |
| iCE40UP5K | 26 x 30 | 5,280 |
| LFE5U-25F | 69 x 47 | 24,288 |
| LFE5U-45F | 87 x 68 | 43,848 |
| LFE5U-85F | 123 x 92 | 83,640 |

## What is left out

Counts are mux inputs of one tile.

| Family | Left out | Inputs |
|---|---|---|
| iCE40 | vertical spans of the next column | 84 |
| iCE40 | global nets, other than one ideal clock | 12 |
| iCE40 | LUT cascade, block RAM, DSP, SPRAM | |
| ECP5 | southbound wires past their first tile ([issue 6](../vpr-issues.md#routing-graph-and-crr-templates)) | 84 |
| ECP5 | global clock nets | 100 |
| ECP5 | a wire at its own mux | 19 |
| ECP5 | LUT RAM, the wider muxes (L6MUX), block RAM, DSP | |

## Checks

Each design goes through Yosys, VPR and OpenFPGA. The fabric is then programmed with its
bitstream and simulated against the source for 1,500 half cycles, and once more against a
changed source, which has to be noticed. All pass.

| Design | Array | Cells |
|---|---|---|
| `logic4` | 6 x 6 | iCE40: 51 LUT4, 11 carry, 12 flip-flops; ECP5: 57 LUT4, 14 carry, 12 flip-flops, 5 PFUMX |
| `seq` | 6 x 6, iCE40UP5K, LFE5U-25F | 12 LUT4, 20 flip-flops |
| `arith` | 6 x 6, iCE40HX1K, iCE40HX8K | iCE40: 59 LUT4, 52 carry, 22 flip-flops; ECP5: 65 LUT4, 56 carry, 22 flip-flops |

Six of the 44 outputs of `arith` never changed in the simulation, so they prove little. The
designs are small: routing under load was not tested. The LFE5U-45F, LFE5U-85F and
iCE40LP384 floorplans were generated from the same lists but not run. The LFE5U-25F took
45 minutes and 19 GB, most of it simulation.

## Use

In [lattice_routing](lattice_routing):

```sh
python3 generate.py ice40 <OpenFPGA tree> <directory> --part hx1k     # or ecp5, --part 25f
python3 check.py <OpenFPGA tree> <empty work directory>               # all checks, 6 x 6 tiles
python3 check.py <OpenFPGA tree> <empty work directory> ice40/arith --size hx1k
```

[fabric.py](lattice_routing/fabric.py) is shared; [ice40.py](lattice_routing/ice40.py) and
[ecp5.py](lattice_routing/ecp5.py) describe the families; [synth.py](lattice_routing/synth.py)
infers LUTs, flip-flops, carry chains and PFUMX with Yosys.

## Next steps

1. Block RAM of both families, then the DSP blocks. Their counts in `database.py` are from
   memory and unused: check them against the data sheets first.
2. ECP5 LUT RAM and L6MUX; the LUT cascade of the iCE40.
3. A comparison of the switch boxes with IceStorm and Trellis.
4. Device packages.
