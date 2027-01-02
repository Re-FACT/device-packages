# VPR and OpenFPGA issues found while modelling

What the device models ran into in VPR and OpenFPGA, and how each model gets around it.
Add new ones at the end of a section with the next free number, so that numbers stay valid.

| Used for | OpenFPGA | VTR |
|---|---|---|
| Source locations below | `9662b45bf` | `7d9e47fddd` |
| Package bitstreams | the build in the Weft tree, 2026-12-29 | `7d9e47fddd` |
| Simulation checks | the build in the OpenFPGA tree, 2026-11-27 | `0b912334fd` |

Kind: **bug** gives a wrong result or a crash; **silent** is a bug without an error message;
**limit** is something the tools do not support. "Seen in" names the model that met it first.
Paths start in the VTR tree unless they say OpenFPGA.

## Most worth fixing

| # | Issue | Kind | Cost to the models |
|---|---|---|---|
| 1 | Carry chains start in one tile type only | limit | XC7S15 can use 1,600 of its 8,000 carry bits in chains over 4 bits |
| 6 | Southbound wires are heard in their first tile only | silent | a part of the input mux sources is missing in every model; a one-line change may fix it |
| 2 | Only one chain pattern per primitive | limit | one of the DSP cascades can be packed |
| 22 | Muxes inside a cluster are chosen before routing | limit | two-level input muxes can make a design unroutable |
| 21 | No bidirectional wires | limit | iCE40 has up to twice its real routing capacity |

## Packing

| # | What happens | Where | Workaround | Seen in |
|---|---|---|---|---|
| 1 | **Limit.** A chain pattern keeps the starting points of every tile type, but only the first is used. A chain longer than one tile can start only in the first tile type and at one place in it. On the XC7S15, 80 chains of 16 bits fit and 104 do not | `vpr/src/pack/prepack.cpp:1470` and `:1771`, `vpr/src/pack/cluster_legalizer.cpp:347` (`chain_root_pins[0][0]`) | None. Long chains are limited to the CLBLL tiles | Spartan-7 |
| 2 | **Limit.** In a chain pattern every block but the root is optional, so the first pattern claims each primitive that matches, also those that belong to another chain | `vpr/src/pack/prepack.cpp`, near line 218 (`is_block_optional`) | One pattern for the DSP cascades, on bit 0 of P | Spartan-7 |
| 11 | **Limit.** A `<direct>` between tiles of more than one bit makes no placement macro | not traced | One bit carries the pattern; the others are separate directs | Spartan-6 |
| 12 | **Limit.** Several shapes do not pack: `CARRY4` as one primitive, one port for both chain and fabric carry, a pack pattern on wiring repeated in several modes, a mux whose data LUT has no inputs, a pattern over a net with fanout | pattern growth in `vpr/src/pack/prepack.cpp` | One-bit carry primitives, separate ports, one pattern each; the synthesis script avoids the rest | Spartan-6 |
| 22 | **Limit.** A mux inside a cluster is set by the packer, and the router only sees the tile pin it chose. If that pin can not be reached the run ends with "no possible path", although a second mux would do. On the iCE40 some outputs can reach only 16 of the 32 local muxes of a tile, in the hardware too | the split between packing and routing | The local muxes are one-tile routing wires, so the router picks them | iCE40, then ECP5 |

## Routing graph and CRR templates

| # | What happens | Where | Workaround | Seen in |
|---|---|---|---|---|
| 6 | **Silent.** The tap number of a `bottom` sink column is ignored: each tap means the first tile of the wire. The `LEFT` case next to it does it right (`x_high = x + tap - 1`). `RIGHT` and `TOP` were corrected in VTR `5d1b6e485e` (2026-10-13), `BOTTOM` was not | `calculate_segment_coordinates` in `crr_connection_builder.cpp`, last `BOTTOM` case: `y_high = y` should probably be `y + tap - 1` (not tried) | Southbound wires are heard at tap 1 only | Spartan-6 |
| 7 | **Silent.** A pin on top of a tile can only hear CHANX, one on the right only CHANY. VPR accepts others, and OpenFPGA then wires the mux input to an unrelated net | template reader in VPR, block input muxes in OpenFPGA | The generators write no such source; the checks compare the netlist with the switch box | Spartan-6 |
| 8 | **Silent.** `<bend>` in a segment only works with VIB blocks and is otherwise ignored. The VIB example of VTR aborted | `tileable_rr_graph_edge_builder.cpp:130` | Two straight wires, joined by a template entry with delay 0 | Spartan-6 |
| 9 | **Limit.** One channel width and one segment set serve both directions | architecture format | Lanes stay unused: 80 of 192 horizontal and 32 vertical on Spartan-7 | Spartan-7 |
| 15 | **Bug.** A segment with a `<cb>` pattern of zeros only ends in a floating point exception | not traced | One tap stays | Spartan-6 |
| 20 | **Bug.** In the last column and row, a tap in the middle of a westbound or southbound wire is matched to the cut wire that starts there. OpenFPGA then aborts with `Assertion 'NUM_2D_SIDES != side' failed` | the abort: OpenFPGA `openfpga/src/utils/rr_gsb_edges.cpp:321`; seen with VTR `0b912334fd` | Templates of their own for the last column and row | ECP5 |
| 21 | **Limit.** Every wire has one driver at one end | VPR `unidir` segments; OpenFPGA | A bidirectional wire is two chains of one-tile pieces, one each way | iCE40 |

Two properties of the templates to know, which are no defects: westbound and southbound
wires run beside the tile they start in, so pins hear them one tile "early"; and each
delay value makes a switch `sw_<ps>` that needs a circuit model (0 makes `sw_zero`).

## Clocks, constants and timing

| # | What happens | Where | Workaround | Seen in |
|---|---|---|---|---|
| 3 | **Bug.** With `--clock_modeling ideal` a net on a clock pin is left unrouted as a whole. A constant 0 on one clock pin leaves every other pin with a constant 0 open. VPR prints only a count of such nets and calls it expected | `vpr/src/base/read_netlist.cpp`, 1036–1080 | A DSP without a clock gets a constant 1 there, which nothing else uses | Spartan-7 |
| 4 | **Bug.** A clocked primitive with an open clock pin ends VPR without a message while it builds the timing graph | `vpr/src/timing/timing_graph_builder.cpp` (line not traced) | Every clock pin gets a net | Spartan-7 |
| 5 | **Bug.** Clocks are followed backwards through LUTs ("Assuming clocks may propagate through"). A data input becomes a second clock, and the preconfigured wrapper of OpenFPGA fails | `vpr/src/base/atom_netlist_utils.cpp:1597` | No logic in front of clock pins | Spartan-6 |
| 14 | **Limit.** Constants are not routed by default, but the fabric needs them on its pins | VPR option | `--constant_net_method route` | Spartan-6 |
| 16 | **Limit.** Latches are timed like flip-flops, and a hard block has one setup and one clock-to-output time | timing model | None; all delays are placeholders | Spartan-6 |

## Placement and flow

| # | What happens | Where | Workaround | Seen in |
|---|---|---|---|---|
| 10 | **Bug.** The analytical placer stops with `Key not found` | thrown in `libs/libvtrutil/src/vtr_flat_map.h:451`; caller not traced | `--pack --place --route` | Spartan-6 |
| 19 | **Limit.** With `skip_sync_clustering_and_routing_results` the final analysis is not run on what the router changed in the clusters | `vpr/src/base/vpr_api.cpp:1565` | The bitstream is checked by simulation | Spartan-6 |

## OpenFPGA

| # | What happens | Where | Workaround | Seen in |
|---|---|---|---|---|
| 13 | **Silent.** `pb_pin_fixup` has to run after `link_openfpga_arch`, or the bitstream is wrong. It also corrected only the bottom row of a tall tile | `openfpga_pb_pin_fixup.cpp` | The models keep one tile pin per input of a hard block. Fixed by [OpenFPGA #2966](https://github.com/lnis-uofu/OpenFPGA/pull/2966), merged 2026-12-29 and not in the tree used here | Spartan-6 |
| 23 | **Silent.** In a `<direct>` of several bits without written bit ranges only bit 0 is connected | not traced | Bit ranges are always written out | Spartan-6 |
| 17 | **Limit.** An output fed back through an unused LUT makes a loop that stays `x` in simulation | fabric netlist | The test benches start the LUT outputs at 0 | Spartan-6 |
| 18 | **Limit.** The primitives of a type are numbered through the whole tile, so two different slices in a tile can not share a cell with different settings | physical tile annotation | Separate cells (`SPLIT_CELLS`) | Spartan-7 |
| 24 | **Limit.** Equivalent tile pins are not supported: one net would get several drivers | fabric generator | A 2:1 mux in the cluster | Spartan-6 |
| 25 | **Silent.** An unused routing mux passes its constant input, and the pin reads the inverse of it | routing mux with an inverting buffer | The cells take it into account; open inputs of a DSP read 0 | Spartan-7 |

## Status

Only 13 was reported and fixed upstream. The rest is not reported. Before reporting, repeat
a case with the current VTR: 20 was seen with the older of the two builds only.
