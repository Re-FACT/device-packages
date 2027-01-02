# Spartan-6 routing: what is there and how to model it

Date: 2026-12-22. Companion to [spartan6.md](spartan6.md).

Connectivity comes from the
[prjcombine](https://codeberg.org/prjunnamed/prjcombine) database (0BSD or
Apache-2.0): its documentation pages for the INT tile and its text dump
`databases/spartan6.txt`. Local copies and licenses are in
[prjcombine/](prjcombine/README.md). It is reverse
engineered, not a Xilinx specification. The extraction scripts are in
[spartan6_routing/](spartan6_routing/README.md).

## 1. One switch box per tile

Every tile has the same INT switch box: **166 muxes, 3,454 mux inputs**.

| Destination | Muxes | Inputs each | Inputs come from |
|---|---|---|---|
| Single | 32 | 18 | 4 single, 4 double, 4 quad, 6 block outputs |
| Double | 32 | 18 | 4 single, 4 double, 4 quad, 6 block outputs |
| Quad | 32 | 18 | 6 double, 6 quad, 6 block outputs |
| Block input (`IMUX_LOGICIN`) | 64 | 25 | 8 single, 8 double, 3 block outputs, about 6 others (other block inputs, pull-up, tie, fan) |
| Clock | 2 | 25 | 16 row clocks, plus general routing |
| Set/reset, `GFAN` | 4 | 19 | row clocks and general routing |

What follows from this:

- **Quads never drive a block input.** A signal leaves a quad through a single
  or a double.
- **Singles never drive quads.**
- There is no local crossbar in the CLB: block inputs come straight from the
  INT mux, which also sees 3 block outputs for local feedback.
- Each of the 24 block outputs reaches 32 muxes: 24 routing muxes and 8 block
  inputs.
- A routing wire feeds 12 routing muxes on average (VPR's `fs="3"` gives 3).
- No mux makes a U-turn. Of the wire-to-wire inputs, 288 go straight on,
  416 turn 45 degrees, 352 turn 90 and 96 turn 135.
- No long lines exist in this switch box.

### CLB connections

One CLB and the switch box of its tile. "Per mux" counts are how many of a mux's
inputs come from that source.

```mermaid
flowchart TB
    wires_in["Incoming wires: single, double, quad"]
    hclk["16 row clocks"]

    subgraph int["INT switch box"]
        imux["64 block input muxes, 25 inputs each<br/>4 of the 25 are other block inputs (bounce)"]
        ctrl["2 CLK and 2 SR muxes"]
        route["96 routing muxes, 18 inputs each"]
    end

    subgraph clb["CLB"]
        s0["SLICE 0: SLICEL or SLICEM<br/>4 LUT6, 8 FF, CARRY4"]
        s1["SLICE 1: SLICEX<br/>4 LUT6, 8 FF"]
    end

    out["24 block outputs<br/>OUT 12..23 from SLICE 0, 0..11 from SLICE 1"]
    wires_out["Outgoing wires: single, double, quad"]

    wires_in -- "16 singles and doubles" --> imux
    wires_in --> ctrl
    hclk --> ctrl
    imux -- "LUT, bypass, CE, RAM" --> s0
    imux -- "LUT, bypass, CE" --> s1
    ctrl --> clb
    s0 --> out
    s1 --> out
    out -- "6 per mux" --> route
    wires_in -- "12 per mux" --> route
    route --> wires_out
    out -. "feedback, 3 per mux" .-> imux

    below["COUT of the CLB below"] --> s0
    s0 --> above["CIN of the CLB above"]
```

- A block input mux's 25 inputs are 16 wires, 4 bounces, 3 block outputs and 2
  pull-up, tie or fan nets.
- The carry chain bypasses the switch box. Only SLICE 0 has one.

Block pins per slice, as `IMUX_LOGICIN` numbers:

| Pins | SLICE 0 | SLICE 1 |
|---|---|---|
| A1..A6 | 29..34 | 0..5 |
| B1..B6 | 37..42 | 7..12 |
| C1..C6 | 45..50 | 14..19 |
| D1..D6 | 54..59 | 22..27 |
| AX, BX, CX, DX (bypass) | 35, 43, 52, 60 | 6, 13, 21, 28 |
| CE | 51 | 20 |
| AI, BI, CI, DI, WE (SLICEM only) | 36, 44, 53, 61, 62 | none |
| Outputs: A, AMUX, AQ, then B, C, D | `OUT[12..23]` | `OUT[0..11]` |

The generator's tile differs: see [Template generator](#template-generator).

## 2. Wire shapes

Offsets are (east, north) in tiles from the driving mux.

| Wire | Driven per tile | Path and taps |
|---|---|---|
| Single E, N, W, S | 8 each | 1 tile. A few indices also branch one row or column sideways |
| Double EE, NN, WW, SS | 4 each | taps at 1 and 2 |
| Double NE, NW, SE, SW | 4 each | L shape, **vertical first**: NE taps (0,1), (1,1) |
| Quad EE, NN, WW, SS | 4 each | taps at 1, 2, 3, 4 |
| Quad NE, NW, SE, SW | 4 each | L shape, vertical first: NE taps (0,1), (0,2), (1,2), (2,2) |

Muxes use almost only the far end of doubles and quads. At the edge of the
array, wires reflect into the opposite direction instead of being cut off.

Tracks crossing one channel, per direction: 8 single, 16 double (8 straight,
8 from diagonals) and 32 quad (16 straight, 16 from diagonals). That is 56 each
way, so **VPR channel width 112**.

## 3. XC6SLX9 grid

From the database (`CHIP0`): 17 columns by 64 rows.

| X | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Type | IO | XM | XL | BRAM | XM | XL | DSP | XM | XL | XM | XL | XM | XL | BRAM | XM | XL | IO |

- XM is a CLB with SLICEM and SLICEX, XL one with SLICEL and SLICEX. X8 also
  carries clock logic.
- 12 CLB columns x 64 rows = 768 sites; the device has 715 CLBs, so 53 sites
  are taken by other logic.
- 2 BRAM columns x 16 = 32 RAMB16 and 1 DSP column x 16 = 16 DSP48A1. Both
  match the data sheet, so each block is **4 rows high**.
- Clock rows sit at Y8, Y24, Y40 and Y56 (16 rows per region).
- I/O is also on the top and bottom of most columns, and only on some rows of
  the left and right edges.

## 4. Can VPR and OpenFPGA express it?

Tested with the VPR binary built in the local OpenFPGA tree (VTR `0b912334fd`),
a 14x14 grid, width 112 and a one-gate netlist.

### Bent wires do not work in the normal tileable graph

VPR parses `<bend type="pattern">U</bend>` on a segment, but the tileable
builder only creates the bend connection when the architecture has VIB blocks
(`tileable_rr_graph_edge_builder.cpp`, `build_rr_graph_edges`). With bend
segments and no VIB:

- VPR reports success;
- the routing graph has no hardwired turn: all 48,736 channel-to-channel edges
  use the ordinary mux switch.

So the diagonals are **silently lost**, and the two halves of each bent wire
act as separate short wires. Do not read a successful run as support.

No `bend` or VIB handling was found in the OpenFPGA sources. VTR's VIB example
architecture aborted on the command line used here, so bends in a VIB build are
not verified.

### A custom routing graph can build the bend from two straight wires

The custom switch block templates (CRR, R-55 of the package spec) connect a wire
entering on any side to a wire leaving on any side. A bend is a northbound wire
whose end is the **only** driver of an eastbound wire. This was run through VPR,
then OpenFPGA fabric generation and bitstream, with no errors
([bend_test/run.py](spartan6_routing/bend_test/run.py)). Each bend comes out as a
plain wire, with no mux and no configuration bits:

```verilog
assign chanx_right_out[0] = chany_bottom_in[0];
```

The hardware taps fall out of the split: NE double = L1 north + L1 east, taps at
(0,1) and (1,1); NE quad = L2 north + L2 east, taps at (0,1), (0,2), (1,2) and
(2,2). Per tile and direction that is 16 L1 (8 singles, 8 double halves), 12 L2
(4 doubles, 8 quad halves) and 4 L4, which is 16 + 24 + 16 = 56 tracks.

Reserve lanes for both halves. A second half must have one driver; a first half
must be driven only as the diagonal is, or it also becomes an ordinary wire.

Rules found while testing:

- With a custom graph the templates must list every connection, block pins
  included.
- A switch block reaches only the pins of its own tile. All pins sat on the top
  and right sides, and a ring of empty tiles surrounded the I/O ring.
- A pin on the top side can only listen to the CHANX of its tile, a pin on the
  right side only to the CHANY. VPR accepts other sources, and OpenFPGA then
  reports no error but wires them to an unrelated net. To list a westbound or
  southbound wire, give the pin a row and the wire a column.
- Run with `--annotated_rr_graph on`, put `0` in the bend cells and `x`
  everywhere else. `x` keeps the normal mux switch; `0` creates one switch,
  `sw_zero`, which needs a circuit model under `<switch_block>` in the OpenFPGA
  architecture:
  `<switch name="sw_zero" circuit_model_name="mux_tree_tapbuf"/>`.
- With the annotation off, the bend is charged a full mux delay. With the above,
  a bend hop costs 0.002 ns in the VPR timing report (the second wire's RC),
  against 0.081 to 0.084 ns for a muxed hop.
- Other delay values in the templates each become a `sw_<ps>` switch. VPR creates
  one for every integer between the smallest and largest value; binding those in
  OpenFPGA was not tried.
- The split-bend test covers L1 + L1 towards NE and NW. The generator below
  covers all eight diagonals.

### Options for the diagonals

| Option | Effort | What is lost |
|---|---|---|
| A. Fold diagonals into straight doubles and quads | small, XML only | the corner: a diagonal becomes one-dimensional |
| B. Custom switch block templates, each diagonal as two straight wires | a template generator | each diagonal counts as two routing nodes, not one wire |
| C. Add bends to the tileable builder and to OpenFPGA | C++ in both | closest, and VPR would also add horizontal-first bends unless restricted |

**Option B is the recommended one.** It matches the taps, and because templates
list every connection it can also copy the real mux sources from `int.json`.
Option A is still a quick first step for the grid and resource counts.

### Template generator

[generate.py](spartan6_routing/generate.py) writes the architecture, the three
switch block templates and the map for option B from `int.json` and the wire
tree. It has 112 tracks: per tile and direction 16 L1, 12 L2 and 4 L4.
[check.py](spartan6_routing/check.py) ran it on a 10 x 10 logic array through
VPR, OpenFPGA fabric generation and bitstream, then compared the results with
the switch box:

- All 2048 routing muxes away from the edges have exactly the modelled sources,
  lane and tap included.
- No netlist mux has a repeated input, the sign of a source OpenFPGA could not
  wire.
- A network of 200 six-input functions routes at width 112, using bends,
  block-output feedbacks and bounces.
- All block input pins away from the edges hear exactly the modelled wires.

The logic block is a SLICEL and a SLICEX
([slices.py](spartan6_routing/slices.py)), each with 4 fracturable LUT6 and 8
storage elements. The SLICEL also has F7A, F7B, F8 and the carry chain.

| Feature | As modelled |
|---|---|
| A, B, C, D elements | flip-flop or latch, D from O6 or AX..DX (SLICEL also O5, XOR, carry, F7/F8) |
| O5 elements | flip-flop only, D from O5 or AX..DX, unusable when the slice holds latches |
| Clock polarity, CE, SR, sync or async reset | one choice per slice (modes of the slice) |
| Initial and reset value | per element |
| `AND2B1L`, `OR2L` | a latch held open, with SR as the second input |
| Global set/reset | port `gsr` of the fabric |

A design names the primitive it wants as a `.subckt` in BLIF: `FD`, `FDE`,
`FDRE`, `FDSE`, `FDCE`, `FDPE` and their variants, `LD...`, `AND2B1L`, `OR2L`.
Ports are `d`, `clk`, `ce`, `sr`, `q`; `_1` means falling edge or gate active
low, and `_INIT1` an element without reset that starts at 1.

[check_seq.py](spartan6_routing/check_seq.py) simulates this: the cell
([s6_cell.v](spartan6_routing/s6_cell.v)) against a separately written model of
each of the 42 primitives, then a design that uses all of them, placed on an
8 x 8 array and run from its bitstream, for 1500 half cycles. The configuration
bits are forced into place; the scan chain that would load them is not
simulated. The placed design never feeds a main flip-flop from O5, and uses the
O5 flip-flops only as `FDRE` and `FDSE`.

#### Carry chain and wide muxes

A design names these as `.subckt` too:

| Primitive | Ports | Hardware |
|---|---|---|
| `MUXF7`, `MUXF8` | `i0`, `i1`, `s`, `o` | F7A or F7B (select AX or CX), F8 (select BX) |
| `CARRY1` | `ci`, `cyinit`, `s`, `di`, `o`, `co`, `cout` | one bit of CARRY4: MUXCY and XORCY |

It has to follow these rules:

- Every `MUXF7` input, and every `CARRY1` `s`, comes from a LUT of its own, with
  at most 5 inputs for `s`. An adder's `s` is such a LUT already.
- A chain links `cout` to the next `ci`. The first bit takes its carry-in on
  `cyinit`, the AX pin. `co` is the carry for any other logic.
- A bit gives `o` or `co`, not both, since they share one output mux. Take the
  carry out of an adder as `o` of one more bit with `s` = 0.
- AX feeds both `cyinit` and `di` of the first bit, so a chain with a carry-in
  needs that `di` from a LUT.

`CARRY1` is one bit, not `CARRY4`, because VPR packs a chain only through links
between primitives; with one primitive per slice its packer asserts. The
carry-in and carry-out have a port each for chain and fabric, because VPR
otherwise routes them through CIN and COUT, which only reach the next slice. The
COUT to CIN link is a `<directlist>` entry going up the column.

The wide muxes follow the 7-series convention (AX = 1 takes LUT A, CX = 1 takes
LUT C, BX = 1 takes F7A). This has not been confirmed for Spartan-6.

[check_logic.py](spartan6_routing/check_logic.py) places four adders (3 to 16
bits, some registered), a comparator, F7 and F8 functions on an 8 x 8 array and
runs the fabric from its bitstream against plain Verilog arithmetic for 1500
half cycles: all 59 outputs match. It does not feed `co` or F8 straight into a
flip-flop.

#### Synthesis with Yosys

[synth.py](spartan6_routing/synth.py) turns behavioural Verilog into a netlist
of these primitives:

```bash
python3 -I spartan6_routing/synth.py --top <module> --out <netlist.blif> <design.v>
```

| In the source | Becomes |
|---|---|
| add, subtract, compare of 3 to 31 bits | a `CARRY1` chain ([s6_arith_map.v](spartan6_routing/s6_arith_map.v)) |
| functions of 7 or 8 inputs | two or four LUTs with `MUXF7` and `MUXF8` ([s6_lut_map.v](spartan6_routing/s6_lut_map.v)) |
| flip-flops and latches | the `FD*` and `LD*` primitives |
| everything else | LUTs of up to 6 inputs |

A final pass enforces the rules above: it copies a LUT, or adds a pass-through
LUT, wherever a mux input or a carry `s` needs one of its own. The mapping never
uses `co`: the carry out of a bit is recovered from the next bit's `o`, and the
last carry comes from one extra bit.

Limits:

- A chain stops at 31 bits, one column of the 8 x 8 array less the extra bit.
  Wider arithmetic is built from LUTs without a warning.
- `AND2B1L` and `OR2L` are never inferred; instantiate them.
- A flip-flop whose power-up value differs from its reset value gets the reset
  as logic in front of it, and a latch with a reset becomes a plain latch with
  gating logic.
- Memories become flip-flops and LUTs.

[check_synth.py](spartan6_routing/check_synth.py) takes
[synth_test.v](spartan6_routing/synth_test.v) through `synth.py`, VPR and
OpenFPGA and runs the fabric against the source for 1500 half cycles: all 86
outputs match, and each of them changes during the run. The design has no latch
with a reset and no arithmetic wider than 20 bits.

#### SLICEM

`generate.py --slicem` turns slice 0 of every tile into a SLICEM. It keeps the
carry chain and wide muxes, and its LUTs are [s6_lut6.v](spartan6_routing/s6_lut6.v)
cells behind [s6_mlut.v](spartan6_routing/s6_mlut.v). OpenFPGA treats them as
LUTs, so the bitstream loads their table and mode bits. Without the option the
output is the same as before.

A design names the memories as `.subckt`:

| Primitive | Ports (all have `clk`) |
|---|---|
| `RAM64X1` | `a[6]`, `wa[6]`, `d`, `we`, `o` |
| `RAM32X2` | `a[5]`, `wa[5]`, `d1`, `d2`, `we`, `o1`, `o2` |
| `SRL32` | `a[5]`, `d`, `ce`, `q`, `q31` |
| `SRL16X2` | `a[4]`, `d1`, `d2`, `ce`, `q1`, `q2` |
| `RAM128X1` | `a[6]`, `wa[6]`, `wa7`, `d`, `we`, `o` |
| `RAM256X1` | `a[6]`, `wa[6]`, `wa7`, `wa8`, `d`, `we`, `o` |

A deep RAM is one primitive per LUT, two for 128 and four for 256, read through
`MUXF7` (and `MUXF8`) with the upper read address on their selects:

```text
.subckt RAM128X1 a[0..5] wa[0..5] wa7=a6 d we clk o=m0
.subckt RAM128X1 a[0..5] wa[0..5] wa7=a6 d we clk o=m1
.subckt MUXF7 i0=m0 i1=m1 s=a6 o=q
```

As in the hardware, the position of a LUT decides which upper write address
writes it: A 11, B 10, C 01, D 00 (WA8, WA7). The muxes read it at the same
address, so the netlist does not say which LUT is which. To model this, the four
LUTs of a SLICEM are separate primitives in the packing mode.

Write address bit 7 is the CX pin and bit 8 the BX pin, which are also the
selects of F7B and F8. A 256 deep RAM therefore has one address for reads and
writes, and is the only one in its slice.

The slice adds the tile pins AI..DI (25 of 200 hardware sources connected) and
WE (10 of 50). The write address of every LUT comes from the D inputs, `we` or
`ce` is the WE pin, the second data bit is AX..DX, and shift registers chain from
LUT D down to LUT A.

Limits:

- `--slicem` puts a SLICEM in every tile. `--mixed` instead alternates columns of
  SLICEM tiles (block `clbm`) and SLICEL tiles (block `clb`), starting with
  SLICEM at x = 2. It is regular, not the column order of a real part.
- RAM and shift registers start at zero.
- `q31` leaves the slice only from LUT A, on DMUX. From the other LUTs it can
  only feed the next shift register.
- `synth.py` does not infer any of these.

[check_mem.py](spartan6_routing/check_mem.py) runs RAM, shift registers (some
chained) and LUT logic on the fabric against behavioural memories for 1500 half
cycles: all 111 outputs match. `check_seq.py` and `check_logic.py` also pass
with `--slicem`, and all three checks pass with `--mixed`.

#### Device package

[make_package.py](spartan6_routing/make_package.py) builds the
[s6_clb_64x64](../../Xilinx/Spartan6/s6_clb_64x64) device package: a 64 x 64 core with mixed
columns and dummy timing. With `--device <part>` it builds `s6_<part>`, with the
block RAM and DSP columns and the rows that [devices.py](spartan6_routing/devices.py)
reads from the database. [new_device.py](spartan6_routing/new_device.py) does that
and the checks for a part in one step:

| Package | Core grid | LUT6 | Block RAM | DSP48A1 | Real part: LUT6, block RAM, DSP |
|---|---|---|---|---|---|
| [s6_xc6slx9](../../Xilinx/Spartan6/s6_xc6slx9) | 15 x 64 | 6144 | 32 | 16 | 5720, 32, 16 |
| [s6_xc6slx25](../../Xilinx/Spartan6/s6_xc6slx25) | 32 x 80 | 17280 | 60 | 40 | 15032, 52, 38 |
| [s6_xc6slx45](../../Xilinx/Spartan6/s6_xc6slx45) | 36 x 128 | 30720 | 128 | 64 | 27288, 116, 58 |
| [s6_xc6slx75](../../Xilinx/Spartan6/s6_xc6slx75) | 41 x 192 | 52224 | 192 | 144 | 46648, 172, 132 |
| [s6_xc6slx100](../../Xilinx/Spartan6/s6_xc6slx100) | 55 x 192 | 69120 | 288 | 192 | 63288, 268, 180 |

The real parts leave sites out of some columns; the models do not.

#### Block RAM and DSP

[hard.py](spartan6_routing/hard.py) adds the two column types to the generated
fabric; the cells are [s6_ramb16.v](spartan6_routing/s6_ramb16.v),
[s6_ramb8.v](spartan6_routing/s6_ramb8.v),
[s6_bram.v](spartan6_routing/s6_bram.v) and
[s6_dsp48a1.v](spartan6_routing/s6_dsp48a1.v). A block is four tiles tall, with
the channels running through it and one switch block template per row. Netlists
set its configuration with `.param MODE`.

[make_hard_references.py](spartan6_routing/make_hard_references.py) writes the
netlists and their check models. [check_hard.py](spartan6_routing/check_hard.py)
simulates them against the cells in seconds;
`check_references.py sim` does it through the fabric.

What the tools needed, or lack:

- `through_channel="true"` on the routing layout.
- `pb_pin_fixup` only corrects the pins of the bottom row of a tall tile
  (`openfpga_pb_pin_fixup.cpp` looks each pin up at the block's root). So a hard
  block input is one pin, not two equivalent ones.
- A multi-bit `<direct>` needs its bit ranges written out: without them OpenFPGA
  wires bit 0 only.
- An unused routing mux reads 0, so a netlist drives every input of a block.

#### Connected inputs

Connected inputs of the block input muxes:

| Muxes | Connected | In hardware |
|---|---|---|
| 96 routing wires | 1686 | 1728 |
| 48 LUT inputs | 939 | 1200 |
| AX..DX (8) | 55 | 200 |
| CE (2) | 15 | 50 |
| SR (2) | 16 | 38 |

LUT inputs and SR have two equivalent pins (top for east and west wires, right
for north and south) and a mux inside the cluster. AX..DX and CE are one pin
each, so they hear one channel and take no feedback: bounces tap the same pin,
and a second pin would let one hardware mux carry two signals.

Running the generator's output needs three things the tools do not default to:

- `pb_pin_fixup` after linking. Without it the bitstream keeps the packer's
  choice between equivalent pins, not the router's, and the fabric computes
  wrong values with no error.
- `--pack --place --route`: VPR's analytical placer stops with `Key not found`.
- `--constant_net_method route`: otherwise a constant carry-in or `s` is left
  unconnected.

In simulation the fabric also needs a starting value on each LUT output. VPR can
feed a slice's own output back through an empty LUT that shares its inputs with
other logic, which closes a loop through an input that LUT ignores. Silicon does
not care, but simulation holds `x` there for ever; the check scripts set every
LUT output to 0 at time zero. A timing tool will report the same loop.

### What still differs from Spartan-6

Sequential elements:

- One global clock. No row clocks, no clock from general routing, so a latch
  gate cannot be a logic signal, and CE and SR cannot come from a clock net.
- Every element has its own configuration bits. The hardware shares them per
  slice; here only the packer keeps them consistent.
- `AND2B1L` and `OR2L` take the whole slice.
- VPR times latches like flip-flops, and all delays are placeholders.
- No block RAM, DSP registers,
  I/O registers or DDR, DCM or PLL.

Logic:

- The carry chain is `CARRY1` bits with their own rules (above), not `CARRY4`,
  so netlists from vendor tools need converting.
- A constant carry-in is routed to AX from a LUT; the hardware sets 0 or 1 by
  configuration.
- SLICEM is optional: in every tile, or in every other column; see [SLICEM](#slicem) for what it lacks.
- O5 is available only when the LUT is used as two LUT5.

Routing and array:

- A southbound wire cannot reach a pin past its first tile. The VPR build in the
  OpenFPGA tree ignores the tap number of a `bottom` sink column
  ([issue 6](../vpr-issues.md#routing-graph-and-crr-templates)).
- Taps and bounces from the rows above and below are left out.
- I/O is a stand-in, and wires are cut at the array edges instead of reflecting.

### Option A segment list

VPR runs this to success at width 112:

```xml
<segmentlist>
  <segment name="L1" freq="0.142857" length="1" type="unidir" Rmetal="101" Cmetal="22.5e-15">
    <mux name="0"/>
    <sb type="pattern">1 1</sb>
    <cb type="pattern">1</cb>
  </segment>
  <segment name="L2" freq="0.285714" length="2" type="unidir" Rmetal="101" Cmetal="22.5e-15">
    <mux name="0"/>
    <sb type="pattern">1 0 1</sb>
    <cb type="pattern">1 1</cb>
  </segment>
  <segment name="L4" freq="0.571429" length="4" type="unidir" Rmetal="101" Cmetal="22.5e-15">
    <mux name="0"/>
    <sb type="pattern">1 0 0 0 1</sb>
    <cb type="pattern">0 0 0 1</cb>
  </segment>
</segmentlist>
```

- `Rmetal`, `Cmetal` and the mux are placeholders from an OpenFPGA 40 nm
  architecture, not Spartan-6 timing.
- In the hardware quads feed no block input, but an all-zero `cb` pattern on L4
  made VPR crash with a floating point exception, so one tap stays.
- Not yet run: a larger design, a minimum channel width comparison, or OpenFPGA
  fabric and bitstream generation.

### What a tileable graph cannot match

- Which source reaches which mux: `fs`, `Fc` and the switch block type only set
  the counts. Exact connectivity needs custom templates.
- The hierarchy between lengths: quads feed no block input, and singles feed no
  quad.
- Reflection at the array edges.

## 5. Next steps

1. Build the XC6SLX9 grid above as a fixed layout with option A.
2. Compare minimum channel width and wirelength on a few benchmarks against the
   plain L4 architecture.
3. Run OpenFPGA fabric generation on it.
4. Add a clock network to the generator.
5. Give the generator the XC6SLX9 grid and real slices.
