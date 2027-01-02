# iCE40 and ECP5 modelling

Models of the logic tile, its routing and the floorplan of two Lattice families, for VPR and
OpenFPGA. Both are built on the method of the [Spartan-6 model](../spartan6/spartan6-routing.md):
one switch block template per tile type lists every connection.

Status: logic, carry chains, block RAM and general routing work from Verilog to a simulated
bitstream. DSP and real I/O are missing, and there are no device packages yet.

## Sources

Every mux input comes from the prjcombine databases ([iCE40](../ice40/prjcombine/README.md),
[ECP5](../ecp5/prjcombine/README.md)). The switch boxes were not compared with a second source
such as IceStorm or Trellis. Delays are placeholders.

The ECP5 file has the rows of the block RAMs but not their columns. Those follow the tile
grids of [prjtrellis-db](https://github.com/YosysHQ/prjtrellis-db) (CC0), for all three dies.

## What is modelled

| | iCE40 | ECP5 |
|---|---|---|
| Logic tile | 8 logic cells: LUT4, carry, flip-flop, one output each | 4 slices: 2 LUT4, 2 carry bits, PFUMX, 2 flip-flops; 16 outputs |
| Flip-flop | enable, set or reset, synchronous or not, either clock edge | same |
| Carry chain | up the column | along the row, to the east |
| Wires | span4 and span12, driven both ways; neighbour outputs | X1, X2 and X6, one driver each |
| Block RAM | 4 Kb, one write and one read port, two tiles tall | four of 18 Kb in a block nine tiles wide; two ports |
| Local muxes | 32 | 8 (X0) |
| VPR channel width | 256, all in one-tile pieces | 100 |
| Muxes of a tile in the model | 260 wire and local, 34 block input | 64 wire and local, 48 block input |

These choices differ from the hardware:

- **iCE40 span wires.** VPR has no bidirectional wires. Each span is two chains of one-tile pieces,
  one each way. A signal reaches the same tiles, but a span can carry two signals, so the
  model has up to twice the real capacity. Do not take routability figures from it.
- **Local muxes** of both families are one-tile wires, so that the router chooses them
  ([issue 22](../vpr-issues.md#packing)).
- **Pads** hear the local muxes of their tile, as in a real I/O tile. The rest of the I/O
  tiles is a stand-in in both families.

## Block RAM

A RAM tile has the switch box of a logic tile, and each pin of the RAM is one of its logic
pins. So a RAM input hears what that logic input hears, on one side of the tile.

| | iCE40, `ICE_RAM` | ECP5, `ECP_EBR` |
|---|---|---|
| Widths | 2, 4, 8 and 16 each way | 1, 2, 4, 9 and 18 on two ports; 36 with one write and one read port |
| Write enables | one per bit at width 16 | one per 9 bits |
| Read and write at one port | no | output keeps, new data or old data |
| Clock edge | either, per port | either, per port |
| Reset of the output | no | synchronous or not |

Not modelled, in both: initial contents, and clocks other than the one of the fabric. The RAM
starts at 0, and a memory with other contents is built of logic. Also missing are the output
register and chip selects of the ECP5, and the cascade of the iCE40 UltraPlus.

The iCE40HX8K has its RAM pins the other way round than the iCE40HX1K (tile class `BRAM_P08`).
The iCE40UP5K is taken to be like the HX8K; the file does not say so.

## Floorplans

`python3 database.py` prints them. All counts equal those of the part. DSP columns (iCE40)
or rows (ECP5) keep their place, with routing only.

| Part | Columns x rows | LUT4 | Block RAMs |
|---|---|---|---|
| iCE40LP384 | 6 x 8 | 384 | 0 |
| iCE40HX1K | 12 x 16 | 1,280 | 16 |
| iCE40HX8K | 32 x 32 | 7,680 | 32 |
| iCE40UP5K | 26 x 30 | 5,280 | 30 |
| LFE5U-25F | 69 x 47 | 24,288 | 56 |
| LFE5U-45F | 87 x 68 | 43,848 | 108 |
| LFE5U-85F | 123 x 92 | 83,640 | 208 |

## What is left out

Counts are mux inputs of one logic tile.

| Family | Left out | Inputs |
|---|---|---|
| iCE40 | vertical spans of the next column | 84 |
| iCE40 | global nets, other than one ideal clock | 12 |
| iCE40 | LUT cascade, DSP, SPRAM | |
| ECP5 | southbound wires past their first tile ([issue 6](../vpr-issues.md#routing-graph-and-crr-templates)) | 68 |
| ECP5 | global clock nets | 100 |
| ECP5 | a wire at its own mux | 19 |
| ECP5 | LUT RAM, the wider muxes (L6MUX), DSP | |

## Checks

Each design goes through Yosys, VPR and OpenFPGA. The fabric is then programmed with its
bitstream and simulated against the source for 1,500 half cycles, and once more against a
changed source, which has to be noticed. All pass.

| Design | Array | Cells |
|---|---|---|
| `logic4` | 6 x 6 | iCE40: 51 LUT4, 11 carry, 12 flip-flops; ECP5: 57 LUT4, 14 carry, 12 flip-flops, 5 PFUMX |
| `seq` | 6 x 6, iCE40UP5K, LFE5U-25F | 12 LUT4, 20 flip-flops |
| `arith` | 6 x 6, iCE40HX1K, iCE40HX8K | iCE40: 59 LUT4, 52 carry, 22 flip-flops; ECP5: 65 LUT4, 56 carry, 22 flip-flops |
| `ram` | 8 x 8 (iCE40), 13 x 6 (ECP5), iCE40HX1K, iCE40UP5K | 4 block RAMs; iCE40: 94 LUT4, 10 carry, 58 flip-flops; ECP5: 98 LUT4, 12 carry, 58 flip-flops, 5 PFUMX |
| `ram_ports` | 13 x 6, LFE5U-25F (ECP5 only) | 2 block RAMs, 154 LUT4, 12 carry, 89 flip-flops, 15 PFUMX |

`seq` and `arith` ran on the full parts before block RAM was added to them.

The RAM designs use the addresses 0 and the powers of two, so that a wrong address wire shows.
`check_ram_cell.py` compares the iCE40 RAM cell with the model of Yosys, in all widths and
on all clock edges: no difference. Yosys has no such model of the ECP5 RAM, so that cell
was only checked against the two designs.

Up to six of the 44 outputs of `arith` never changed in the simulation, so they prove little. The
designs are small: routing under load was not tested. The LFE5U-45F, LFE5U-85F and
iCE40LP384 floorplans were generated from the same lists but not run. The LFE5U-25F took
43 to 45 minutes and 19 GB, most of it simulation.

## Use

In [lattice_routing](lattice_routing):

```sh
python3 generate.py ice40 <OpenFPGA tree> <directory> --part hx1k     # or ecp5, --part 25f
python3 check.py <OpenFPGA tree> <empty work directory>               # all checks, 6 x 6 tiles
python3 check.py <OpenFPGA tree> <empty work directory> ice40/arith --size hx1k
```

[fabric.py](lattice_routing/fabric.py) is shared, and so is [memory.py](lattice_routing/memory.py)
with the block RAM; [ice40.py](lattice_routing/ice40.py) and
[ecp5.py](lattice_routing/ecp5.py) describe the families; [synth.py](lattice_routing/synth.py)
infers LUTs, flip-flops, carry chains, PFUMX and block RAM with Yosys.

## Next steps

1. The DSP blocks of both families. Their counts in `database.py` are from memory and
   unused: check them against the data sheets first.
2. ECP5 LUT RAM and L6MUX; the LUT cascade of the iCE40.
3. A comparison of the switch boxes with IceStorm and Trellis.
4. Device packages.
