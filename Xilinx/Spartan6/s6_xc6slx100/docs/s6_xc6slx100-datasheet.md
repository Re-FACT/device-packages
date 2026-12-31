# s6_xc6slx100 device datasheet

Spartan-6-like FPGA fabric with the column mix of an XC6SLX100, packaged for Weft, VPR and OpenFPGA.
Package version 0.1.0. Datasheet date: 2026-12-29.

> **Read this first.** This is a model for trying out the CAD flow, not a description of any silicon, and not a
> Xilinx or AMD product. **All timing values are placeholders.** The routing connectivity comes from the
> reverse-engineered [prjcombine](https://codeberg.org/prjunnamed/prjcombine) database, not from a vendor
> specification. The package is licensed under Apache-2.0 (section 14).

## 1. Overview

- LUT6-based CLBs with SLICEM, SLICEL and SLICEX slices
- Carry chains, F7/F8 wide multiplexers, distributed RAM and shift registers
- 18 Kb true dual port block RAM, each usable as two 9 Kb RAMs
- DSP48A1 slices with pre-adder, 18 x 18 multiplier, 48-bit accumulator and column cascades
- Custom routing graph that follows the Spartan-6 switch box, 112 tracks per channel
- One global clock and one global set/reset; scan-chain configuration

### 1.1 Resources

| Resource | This model | XC6SLX100 device | Note |
|---|---|---|---|
| CLBs (two slices each) | 8,640 | 7,911 | the model fills every site of the 45 columns |
| Slices: SLICEM / SLICEL / SLICEX | 4,224 / 4,416 / 8,640 | 15,822 in all | |
| LUT6 | 69,120 | 63,288 | each also two LUT5 with shared inputs |
| Flip-flops | 138,240 | 126,576 | half of them can also be latches |
| LUTs usable as RAM or shift register | 16,896 (1,056 Kb) | | SLICEM only |
| RAMB16 sites (18 Kb) | 288 (5,184 Kb) | 268 | or 576 RAMB8 |
| DSP48A1 | 192 | 180 | |
| I/O pads | 3,952 | 480 user I/O | stand-in, see section 7 |
| Clock management (DCM, PLL) | 0 | 6 CMT | not modelled |

A design that fits this model may not fit the real part, which has fewer sites of every kind.

### 1.2 What is supported

| Feature | State | Limits |
|---|---|---|
| LUT6, fractured LUT5 x 2 | Supported | |
| Flip-flops and latches, all control variants | Supported | one clock, CE, SR setting per slice |
| Carry chain | Supported, as 1-bit `CARRY1` | not the vendor `CARRY4` primitive |
| F7/F8 multiplexers | Supported | SLICEM and SLICEL |
| Distributed RAM up to 256 x 1 | Supported | starts at zero |
| SRL32 and SRL16 x 2 | Supported | starts at zero |
| RAMB16 / RAMB8 | Supported | no initial contents, no `SRVAL` |
| DSP48A1 | Supported | synchronous resets only |
| Synthesis of logic, flip-flops, carry, F7/F8, LUT RAM, SRL32, RAMB, DSP48A1 | Supported | Yosys script in the package; section 10.2 |
| Synthesis of `SRL16X2`, `AND2B1L`, `OR2L`, RAMB output registers | **Not inferred** | instantiate them |
| I/O standards, I/O registers, DDR, SerDes | **Not modelled** | |
| Clock network, DCM, PLL | **Not modelled** | |
| Memory controller, transceivers, PCIe | **Not modelled** | |

## 2. Floorplan

The core is 55 columns by 192 rows. The VPR grid is 59 x 196, which adds the I/O ring and an outer ring of empty
tiles. Block RAM and DSP sites are four rows tall, 48 to a column, and the routing channels run through them.

![Column floorplan](figures/floorplan.svg)

| Column x | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Type | M | L | B | M | L | D | M | L | M | L | B | M | L | M | D | L | M | L | M |

| Column x | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | 29 | 30 | 31 | 32 | 33 | 34 | 35 | 36 | 37 | 38 | 39 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Type | L | B | M | L | M | L | M | L | M | L | M | L | M | L | B | L | M | L | M |

| Column x | 40 | 41 | 42 | 43 | 44 | 45 | 46 | 47 | 48 | 49 | 50 | 51 | 52 | 53 | 54 | 55 | 56 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Type | L | D | M | L | M | L | B | M | L | M | L | D | M | L | B | M | L |

The bottom row of hard block site *k* (0 to 47) is at y = 2 + 4k. The column order is the one
the prjcombine database gives for the part. The model leaves out no sites, where the part has other logic in some.

## 3. Configurable logic block

A CLB is two slices behind one switch box. Slice 0 is a SLICEM (`clbm` tile) or a SLICEL (`clb` tile); slice 1
is always a SLICEX. The two slices do not share a carry chain.

![CLB and switch box](figures/tile.svg)

| Feature | SLICEX | SLICEL | SLICEM |
|---|---|---|---|
| 4 LUT6, each usable as two LUT5 | yes | yes | yes |
| 8 storage elements | yes | yes | yes |
| Carry chain, F7/F8 | | yes | yes |
| Distributed RAM and shift registers | | | yes |

### 3.1 Slice outputs

| Output | Sources |
|---|---|
| A, B, C, D | LUT O6 |
| AQ, BQ, CQ, DQ | main storage element |
| AMUX to DMUX | O5 or the O5 flip-flop. In SLICEL and SLICEM also O6, carry sum, carry out and F7A/F8/F7B (on A/B/C) |
| DMUX (SLICEM) | also the end of the shift register chain (`q31`) |

The main storage element of a letter takes its D from O6 or the bypass pin AX to DX. In SLICEL and SLICEM it
can also take O5, the carry sum, the carry out, or a wide multiplexer.

### 3.2 LUT

Six inputs, outputs O6 and O5. As two LUT5 the inputs A1 to A5 are shared and A6 is tied high; O5 is only
available in this use. LUT inputs are **not** swapped by the router.

### 3.3 Storage elements

- Each letter has a flip-flop or latch, and a second flip-flop fed by O5 or AX to DX. The second one cannot be
  used when the slice holds latches.
- Clock polarity, CE, SR and synchronous or asynchronous reset are one choice per slice.
- Initial and reset value are chosen per element. The global set/reset loads this value.

Primitives, as `.subckt` names with ports `d`, `clk`, `ce`, `sr`, `q`:

| Kind | Primitives |
|---|---|
| Flip-flop | `FD` `FDE` `FDR` `FDS` `FDC` `FDP` `FDRE` `FDSE` `FDCE` `FDPE` |
| Latch | `LD` `LDE` `LDC` `LDP` `LDCE` `LDPE` |
| Gate (latch held open) | `AND2B1L` `OR2L` |

Suffix `_1` means falling edge or active-low gate. Suffix `_INIT1` is an element without set or reset that
starts at 1. `AND2B1L` and `OR2L` take the whole slice.

### 3.4 Carry chain and wide multiplexers

| Primitive | Ports | Hardware |
|---|---|---|
| `CARRY1` | `ci`, `cyinit`, `s`, `di`, `o`, `co`, `cout` | one bit of CARRY4 (MUXCY and XORCY) |
| `MUXF7` | `i0`, `i1`, `s`, `o` | F7A (select AX) or F7B (select CX) |
| `MUXF8` | `i0`, `i1`, `s`, `o` | F8 (select BX) |

- A chain links `cout` to the next `ci` and runs up a column, from `COUT` of one CLB to `CIN` of the one above.
- The first bit takes its carry-in on `cyinit`, which is the AX pin. A constant carry-in is routed to AX from a
  LUT.
- Each `MUXF7` input and each `CARRY1` `s` comes from a LUT of its own; `s` from one with at most 5 inputs.
- A bit gives `o` or `co`, not both. Take the carry out of an adder as `o` of one more bit with `s` = 0.
- The select polarity of F7 and F8 follows the 7-series convention (AX = 1 takes LUT A, CX = 1 LUT C,
  BX = 1 F7A). This is not confirmed for Spartan-6.

### 3.5 Distributed RAM and shift registers (SLICEM)

| Primitive | Ports (all have `clk`) | Organisation |
|---|---|---|
| `RAM64X1` | `a[6]`, `wa[6]`, `d`, `we`, `o` | 64 x 1, dual port |
| `RAM32X2` | `a[5]`, `wa[5]`, `d1`, `d2`, `we`, `o1`, `o2` | 32 x 2, dual port |
| `RAM128X1` | `a[6]`, `wa[6]`, `wa7`, `d`, `we`, `o` | one LUT of a 128 x 1 |
| `RAM256X1` | `a[6]`, `wa[6]`, `wa7`, `wa8`, `d`, `we`, `o` | one LUT of a 256 x 1 |
| `SRL32` | `a[5]`, `d`, `ce`, `q`, `q31` | 32-stage shift register |
| `SRL16X2` | `a[4]`, `d1`, `d2`, `ce`, `q1`, `q2` | two 16-stage shift registers |

Writes are synchronous and reads are combinational. Tie `a` and `wa` together for a single port. All LUTs of a
slice take their write address from the D inputs and share `we`.

A deep RAM is one primitive per LUT (two for 128, four for 256), read through `MUXF7` and `MUXF8` with the
upper read address on their selects:

```text
.subckt RAM128X1 a[0..5] wa[0..5] wa7=a6 d we clk o=m0
.subckt RAM128X1 a[0..5] wa[0..5] wa7=a6 d we clk o=m1
.subckt MUXF7 i0=m0 i1=m1 s=a6 o=q
```

Write address bit 7 is the CX pin and bit 8 the BX pin. A 256-deep RAM therefore has one address for read and
write, and is the only one in its slice. `q31` leaves the slice only from LUT A.

## 4. Block RAM

288 sites of 18 Kb in columns x = 4, x = 12, x = 22, x = 35, x = 46 and x = 54. A site holds one `RAMB16` or two `RAMB8`. Ports A and B are
independent in enable, address and data; both are clocked by the one global clock.

### 4.1 Ports (per port A or B)

| Signal | `RAMB16` | `RAMB8` | Function |
|---|---|---|---|
| `en` | 1 | 1 | port enable |
| `we` | 4 | 2 | byte write enables |
| `rst` | 1 | 1 | synchronous output reset to 0 |
| `regce` | 1 | 1 | output register clock enable |
| `addr` | 14 | 13 | bit address, see below |
| `di` / `dip` | 32 / 4 | 16 / 2 | write data and parity |
| `do` / `dop` | 32 / 4 | 16 / 2 | read data and parity |

In a netlist the port letter is appended: `ena`, `addrb[0]`, `doa[0]`.

### 4.2 Widths and addressing

| Width | Data + parity | `RAMB16` depth | `RAMB16` address bits | `RAMB8` |
|---|---|---|---|---|
| x1 | 1 | 16,384 | `addr[13:0]` | yes |
| x2 | 2 | 8,192 | `addr[13:1]` | yes |
| x4 | 4 | 4,096 | `addr[13:2]` | yes |
| x9 | 8 + 1 | 2,048 | `addr[13:3]` | yes |
| x18 | 16 + 2 | 1,024 | `addr[13:4]` | yes |
| x36 | 32 + 4 | 512 | `addr[13:5]` | no |

A `RAMB8` has half the depth and uses `addr[12:n]`. In x1, x2 and x4 only `we[0]` writes.

### 4.3 Behaviour

- Write mode per port: `WRITE_FIRST`, `READ_FIRST` or `NO_CHANGE`.
- Optional output register per port.
- Contents start at zero. `INIT` and `SRVAL` are not modelled.
- A write on one port with a read of the same word on the other returns the old word.

### 4.4 Configuration: `.param MODE`, 12 bits, first bit first

| Bits | Meaning | Values |
|---|---|---|
| 0-2 | width of port A | `000` x1, `001` x2, `010` x4, `011` x9, `100` x18, `101` x36 |
| 3-5 | width of port B | as port A |
| 6-7 | write mode of A | `00` WRITE_FIRST, `01` READ_FIRST, `10` NO_CHANGE |
| 8-9 | write mode of B | as port A |
| 10 | output register of A | |
| 11 | output register of B | |

```text
.subckt RAMB16 clk=clk ena=... wea[0]=... addra[0]=... dia[0]=... doa[0]=...
.param MODE 100100000000
```

## 5. DSP48A1

192 slices in columns x = 7, x = 16, x = 41 and x = 51.

![DSP48A1 datapath](figures/dsp.svg)

The drawing leaves out the optional registers.

### 5.1 Ports

| Signal | Width | Function |
|---|---|---|
| `a`, `b`, `d` | 18 | multiplier operands and pre-adder input |
| `c` | 48 | post-adder operand |
| `opmode` | 8 | run-time function select |
| `ce*`, `rst*` (A, B, C, D, M, P, OPMODE, CARRYIN) | 1 each | register clock enables and synchronous resets |
| `m` | 36 | product |
| `p` | 48 | result |
| `carryoutf` | 1 | carry out to general routing |
| `bcin` / `bcout` | 18 | B cascade, direct to the slice above |
| `pcin` / `pcout` | 48 | result cascade, direct to the slice above |
| `carryin` / `carryout` | 1 | carry cascade, direct to the slice above |

The cascade inputs of the bottom slice of a column are undriven.

### 5.2 `opmode`

| Bits | Function |
|---|---|
| 1:0 | X operand: 0 zero, 1 M, 2 P, 3 {D[11:0], A[17:0], B[17:0]} |
| 3:2 | Z operand: 0 zero, 1 PCIN, 2 P, 3 C |
| 4 | use the pre-adder |
| 5 | carry in |
| 6 | pre-adder subtracts (D - B) |
| 7 | post-adder subtracts (Z - (X + carry in)) |

### 5.3 Configuration: `.param MODE`, 13 bits, first bit first

| Bits | Meaning |
|---|---|
| 0-10 | register used: A0, A1, B0, B1, C, D, M, P, OPMODE, CARRYIN, CARRYOUT |
| 11 | B input from the cascade `bcin` |
| 12 | carry in from the cascade `carryin` instead of `opmode[5]` |

## 6. Routing

### 6.1 Structure

Every tile has a switch box modelled on the Spartan-6 INT tile. Connectivity is given edge by edge in custom
switch block templates (`routing/templates/*.csv`, mapped by `routing/sb_maps.yml`), so the usual `Fs`, `Fc`
and switch block type do not describe it.

- **Channel width 112 tracks**, unidirectional: 56 per direction.
- **Three segment lengths**: L1, L2 and L4.
- **No long lines** and no local crossbar in the CLB.

| Segment | Wires started per tile and direction | Tracks per direction | Carries |
|---|---|---|---|
| L1 | 16 | 16 | 8 singles, 8 halves of diagonal doubles |
| L2 | 12 | 24 | 4 straight doubles, 8 halves of diagonal quads |
| L4 | 4 | 16 | 4 straight quads |

### 6.2 Wire shapes

![Wire shapes and taps](figures/wires.svg)

| Hardware wire | Per tile | Path and taps as (east, north) offsets |
|---|---|---|
| Single E, N, W, S | 8 each | one tile |
| Double, straight | 4 per direction | taps at 1 and 2 |
| Double, diagonal NE, NW, SE, SW | 4 each | vertical first; NE taps (0,1), (1,1) |
| Quad, straight | 4 per direction | taps at 1, 2, 3, 4 |
| Quad, diagonal NE, NW, SE, SW | 4 each | vertical first; NE taps (0,1), (0,2), (1,2), (2,2) |

A diagonal is two straight wires joined by a hardwired turn: a zero-delay switch (`sw_zero`) with one driver
and no configuration bits. There are 32 such turns in each tile.

### 6.3 Routing multiplexers

Each logic tile has 96 routing multiplexers with 1,686 connected inputs, against 1,728 in the hardware. The
other 42 inputs are wire taps from the row above or below.

| Driven segment (CLB tile) | Muxes | Inputs per mux | Inputs in total | of which block outputs |
|---|---|---|---|---|
| L1 | 48 | 14 to 18 | 846 | 288 |
| L2 | 32 | 13 to 18 | 561 | 192 |
| L4 | 16 | 13 to 18 | 279 | 96 |
| **Total** | **96** | | **1,686** | **576** |

In the hardware, quads never drive a block input and singles never drive quads.

### 6.4 Block inputs

| Pins of a CLB tile | How they are reached | Connected / hardware inputs |
|---|---|---|
| 48 LUT inputs | two equivalent tile pins (top: east and west wires; right: north and south) and a mux in the cluster, with feedback and bounces | 939 / 1,200 |
| SR (2) | as LUT inputs | 16 / 38 |
| AX to DX (8) | one tile pin each, one channel, no feedback | 55 / 200 |
| CE (2) | one tile pin each | 15 / 50 |
| SLICEM write data and WE | one tile pin each | partial |
| Block RAM and DSP inputs | one tile pin each, no bounce or own-output feedback | |

Missing inputs are bounces and taps from neighbouring rows, constant and clock nets, and southbound wires past
their first tile.

Switch box input numbers (`IMUX_LOGICIN`) used by each slice:

| Pins | SLICE 0 | SLICE 1 |
|---|---|---|
| A1 to A6 | 29-34 | 0-5 |
| B1 to B6 | 37-42 | 7-12 |
| C1 to C6 | 45-50 | 14-19 |
| D1 to D6 | 54-59 | 22-27 |
| AX, BX, CX, DX | 35, 43, 52, 60 | 6, 13, 21, 28 |
| CE | 51 | 20 |
| AI, BI, CI, DI, WE (SLICEM) | 36, 44, 53, 61, 62 | none |

### 6.5 Direct connections

| Connection | Width | From, to |
|---|---|---|
| Carry chain | 1 | CLB to the CLB above |
| DSP `bcout`, `pcout`, `carryout` | 18, 48, 1 | DSP48A1 to the one above (4 rows up) |

### 6.6 Edges of the array

Wires stop at the array edges; the hardware reflects them into the opposite direction.

## 7. I/O

The I/O is a stand-in, not the Spartan-6 one.

- 494 I/O tiles of 8 pads around the core (3,952 pads). There are no I/O tiles in the corners.
- Each pad is a bidirectional GPIO with one direction configuration bit.
- Pad *n* drives every eighth lane; pad outputs listen only to east and west wires.
- No banks, standards, pin map, package pinout, registers, DDR, delay or SerDes.

## 8. Clock, reset and configuration

| Item | As modelled |
|---|---|
| Clock | one global clock to every sequential element; no clock from general routing |
| Set/reset | one global `gsr`, loads initial values; per-slice SR from general routing |
| Configuration protocol | scan chain of `DFFR` flip-flops |
| Configuration length | 27,769,088 bits (about 3,390 KiB) |

Breakdown of the chain:

| Part | Bits |
|---|---|
| LUT tables (69,120 x 64) | 4,423,680 |
| Storage element modes (138,240 x 7) | 967,680 |
| SLICEM LUT modes (16,896 x 8) | 135,168 |
| Fractured LUT modes of the other LUTs (52,224 x 1) | 52,224 |
| Block RAM modes (288 x 37) | 10,656 |
| DSP48A1 modes (192 x 13) | 2,496 |
| I/O direction (3,952 x 1) | 3,952 |
| Routing and in-cluster multiplexers (the remainder) | 22,173,232 |
| **Total** | **27,769,088** |

The length is calculated from bitstreams of 16, 20 and 24 rows of these columns, as every four rows add
the same number of bits. For the `s6_xc6slx9` this gives the length of its full-size bitstream. The breakdown is computed from the cell
counts. The chain is the model's own: it is not compatible with a Xilinx bitstream.

## 9. Timing

**Placeholders, not Spartan-6 timing.** Use them to exercise the tools only; do not quote a frequency from them.

| Corner | Process, voltage, temperature, RC |
|---|---|
| `tt_1p20v_25c_typ` (default) | TT, 1.20 V, 25 C, typical |
| `ss_1p14v_85c_cworst` | SS, 1.14 V, 85 C, worst C |
| `ff_1p26v_0c_cbest` | FF, 1.26 V, 0 C, best C |

| Delay (ps) | TT | SS | FF |
|---|---|---|---|
| Routing mux | 58 | 72.5 | 46.4 |
| Block input mux | 72.5 | 90.6 | 58 |
| LUT6, LUT5, distributed RAM or SRL read | 260 | 325 | 208 |
| Carry sum or carry out, F7, F8 | 100 | 125 | 80 |
| Flip-flop setup (D, CE, SR) | 66 | 82.5 | 52.8 |
| Flip-flop clock to Q | 124 | 155 | 99.2 |
| Latch D to Q | 250 | 312.5 | 200 |
| Block RAM and DSP setup | 100 | 125 | 80 |
| Block RAM and DSP clock to output | 1000 | 1250 | 800 |
| Pad in / pad out | 42.4 / 13.9 | 53 / 17.4 | 33.9 / 11.2 |

A hard block has one setup and one clock-to-output value for all ports, combinational paths included. VPR times
latches like flip-flops.

## 10. Using the device

### 10.1 Requirements and flow settings

OpenFPGA 1.3.17 or later. The package manifest sets these; a hand-written flow needs them too.

| Setting | Why |
|---|---|
| `pb_pin_fixup` after linking | without it the bitstream keeps the packer's pin choice and the fabric computes wrong values, with no error |
| `--constant_net_method route` | otherwise a constant carry-in is left unconnected |
| `--annotated_rr_graph on`, `--remove_dangling_nodes off` | needed for the custom routing graph and its zero-delay turns |
| `--clock_modeling ideal`, `--absorb_buffer_luts off` | |
| `lut_truth_table_fixup`, `--sort_gsb_chan_node_in_edges`, `--compress_routing` | bitstream and fabric generation |

### 10.2 Design entry and synthesis

- **Verilog**: the package's Yosys script infers the primitives below.
- **BLIF / EBLIF**: instantiate primitives directly.
- **Every input of a hard block must be driven**, by a constant if unused: an unused routing multiplexer reads 1.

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
more than 192 multipliers or 288 block RAMs of 18 Kb fails in placement. A netlist
that instantiates `CARRY1` or `MUXF7`/`MUXF8` itself has to follow the slice
wiring, which synthesis does only for the ones it makes.

## 11. Verification status

Results as of 2026-12-29.

| Check | Fabric | Result |
|---|---|---|
| All 31 reference netlists, simulated from their bitstreams against reference models | small array: columns `MLBMLDML`, 8 rows | **31 of 31 pass** |
| Reference design `counter8` through synthesis, place, route and bitstream | full size | completes; result recorded in `device_package.json` |
| 31 reference netlists through place, route and bitstream | full size | **not run** |
| A Verilog design with 24 DSP48A1 and 40 block RAMs, more than an `s6_xc6slx9` holds, to a bitstream | full size | completes |
| 15 Verilog designs without primitives, synthesized by the package's script and simulated from their bitstreams | small array | **15 of 15 pass** |
| Package check (manifest, schema, checksums) | | passes |
| Simulation of the full-size fabric | | **never run** |
| Loading the bitstream through the scan chain | | **never simulated**; the simulations force the configuration bits into place |
| Timing against silicon | | none |

The 31 netlists are:

| Group | Netlists |
|---|---|
| Slice logic | `lut6` `lut5x2` `muxf7` `muxf8` `carry` `ff` `ff_pair` `latch` `gate_latch` |
| Distributed RAM and shift registers | `lutram` `ram128` `ram256` `srl` |
| Block RAM | `bram_x1` `bram_x2` `bram_x4` `bram_x9` `bram_x18` `bram_x36` `bram_read_first` `bram_no_change` `bram_outreg` `bram_mixed` `bram_pair` `bram_split` |
| DSP48A1 | `dsp_mult` `dsp_preadd` `dsp_mac` `dsp_opmode` `dsp_pipeline` `dsp_cascade` |

The synthesis designs are in `docs/spartan6/spartan6_routing/synth_designs/`.

Each simulation runs 1500 half cycles and also checks that a deliberately changed reference is reported as a
mismatch. The reference models were written for this project, so the checks show that the fabric does what the
model says, not that the model matches the silicon.

The small array has the tiles and routing of this part, but not its column order. The simulations were run
once for all the `s6_xc6slx*` packages, which have these in common.

## 12. Known differences from the Spartan-6 device

| Area | Difference |
|---|---|
| Sizes | 8,640 CLBs instead of 7,911, 288 block RAMs instead of 268, 192 DSP48A1 instead of 180 |
| Clocking | one global clock; no row clocks, BUFG, DCM or PLL |
| Slices | configuration is per element in the fabric; only the packer keeps control sets consistent |
| Carry | 1-bit `CARRY1` primitives instead of `CARRY4`; vendor netlists need converting |
| Memory | no initial contents; which pins of the two 9 Kb halves carry which bits of a 16 Kb port is assumed |
| DSP | no asynchronous reset |
| Routing | edge reflection, neighbouring-row taps and bounces missing; turns count as two routing nodes |
| Routing | southbound wires reach a pin only in their first tile (VPR template limitation) |
| Hard block pins | one tile pin per input, because OpenFPGA `pb_pin_fixup` only corrects the bottom row of a tall tile ([fix proposed](https://github.com/lnis-uofu/OpenFPGA/pull/2966)) |
| I/O | stand-in |
| Timing | placeholders |

## 13. Sources

This package: the architecture, routing, timing and reference files described above. The rest is in the
device-packages repository:

- Generator and checks: `docs/spartan6/spartan6_routing/`.
- Modelling notes: `docs/spartan6/spartan6.md`, `spartan6-routing.md` and `bram-dsp-plan.md`.
- Scripts for the figures and the PDF of this datasheet: `docs/spartan6/datasheet/`.
- Device figures for the XC6SLX100 are those recorded in `docs/spartan6/spartan6.md`.

Connectivity follows the Spartan-6 database of the [prjcombine](https://codeberg.org/prjunnamed/prjcombine)
project.

## 14. License

The device package is licensed under **Apache-2.0**, copyright 2026 QuickLogic Corporation. See `LICENSE` and
`NOTICE` in the package.

| Material | Terms |
|---|---|
| Package files, unless listed below | Apache-2.0 |
| Files marked `"license": "MIT"` in `device_package.json`, copied from OpenFPGA | MIT, notice in `NOTICE` |
| Architecture files derived from OpenFPGA examples | include MIT material, notice in `NOTICE` |
| Routing connectivity, from the prjcombine database | offered there as 0BSD or Apache-2.0 |

The license grants no trademark rights. Spartan-6 and XC6SLX100 name the devices this model imitates.
