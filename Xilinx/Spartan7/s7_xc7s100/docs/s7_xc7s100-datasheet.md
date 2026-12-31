# s7_xc7s100 device datasheet

Spartan-7-like FPGA fabric with the floorplan of an XC7S100, packaged for Weft, VPR and OpenFPGA.
Package version 0.1.0. Datasheet date: 2026-12-31.

> **Read this first.** This is a model for trying out the CAD flow, not a description of any silicon, and not a
> Xilinx or AMD product. **All timing values are placeholders.** The routing connectivity comes from the
> reverse-engineered [prjcombine](https://codeberg.org/prjunnamed/prjcombine) database, not from a vendor
> specification. The package is licensed under Apache-2.0 (section 14).

## 1. Overview

- LUT6-based CLBs of two slices, both with a carry chain and F7/F8 wide multiplexers
- Distributed RAM and shift registers in the SLICEM
- 36 Kb true dual port block RAM, each usable as two 18 Kb RAMs, up to 72 bits wide
- DSP48E1 slices with pre-adder, 25 x 18 multiplier, 48-bit ALU, pattern detector and column cascades
- Custom routing graph that follows the 7-series switch box, 192 tracks per channel
- One global clock and one global set/reset; scan-chain configuration

### 1.1 Resources

| Resource | This model | XC7S100 device | Note |
|---|---|---|---|
| CLBs (two slices each) | 8,000 | 8,000 | 3,600 CLBLL, 4,400 CLBLM |
| Slices: SLICEM / SLICEL | 4,400 / 11,600 | 4,400 / 11,600 | |
| LUT6 | 64,000 | 64,000 | each also two LUT5 with shared inputs |
| Flip-flops | 128,000 | 128,000 | half of them can also be latches |
| LUTs usable as RAM or shift register | 17,600 (1,100 Kb) | 17,600 | SLICEM only |
| RAMB36 sites (36 Kb) | 120 (4,320 Kb) | 120 | or 240 RAMB18 |
| DSP48E1 | 160 | 160 | |
| I/O pads | 3,968 | 400 user I/O at most | stand-in, see section 7 |
| Clock management (MMCM and PLL) | 0 | 8 CMT | not modelled |

The figures of the device are those of Xilinx DS180.

### 1.2 What is supported

| Feature | State | Limits |
|---|---|---|
| LUT6, fractured LUT5 x 2 | Supported | |
| Flip-flops and latches, all control variants | Supported | one clock, CE, SR setting per slice |
| Carry chain | Supported, as 1-bit `CARRY1` | not the vendor `CARRY4` primitive; long chains only in CLBLL tiles, section 3.4 |
| F7/F8 multiplexers | Supported | |
| Distributed RAM up to 256 x 1 | Supported | starts at zero |
| SRL32 and SRL16 x 2 | Supported | starts at zero |
| RAMB36 / RAMB18 | Supported | no initial contents, no `SRVAL`, one clock for both ports |
| DSP48E1 | Supported | |
| Synthesis of logic, flip-flops, carry, F7/F8, LUT RAM, SRL32, RAMB, DSP48E1 | Supported | Yosys script in the package; section 10.2 |
| Synthesis of `SRL16X2`, `AND2B1L`, `OR2L`, RAMB output registers, DSP logic functions and pattern detector | **Not inferred** | instantiate them |
| FIFO, ECC and 64K cascade of the block RAM | **Not modelled** | |
| I/O standards, I/O registers, DDR, SerDes, delay lines | **Not modelled** | |
| Clock network, MMCM, PLL | **Not modelled** | |
| XADC, encryption, reconfiguration | **Not modelled** | |

## 2. Floorplan

The core is 48 columns by 200 rows. The VPR grid is 52 x 204, which adds the I/O ring and an outer ring of empty
tiles. Block RAM and DSP sites are five rows tall, and the routing channels run through them.

![Column floorplan](figures/floorplan.svg)

| Column x | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Type | L | M | L | M | B | M | M | D | M | M | L | L | L | L | L | L | L | M | L |

| Column x | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | 29 | 30 | 31 | 32 | 33 | 34 | 35 | 36 | 37 | 38 | 39 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Type | M | L | M | L | M | L | M | L | M | L | M | L | M | L | M | L | M | B | L |

| Column x | 40 | 41 | 42 | 43 | 44 | 45 | 46 | 47 | 48 | 49 |
|---|---|---|---|---|---|---|---|---|---|---|
| Type | M | M | D | M | M | B | L | M | L | M |

L is CLBLL, M is CLBLM, B block RAM and D DSP. The bottom row of hard block site *k* (0 to 39) is at
y = 2 + 5k. The column order is the one the prjcombine database gives for the part. The I/O, clock management,
clock spine and configuration columns are left out.

Some areas have no logic in the part. The model has routing only there, which the figure shows hatched:

| Columns x | Rows y | What the die has there |
|---|---|---|
| 12 to 17 | 52 to 151 | configuration block |

The database does not give the extent of the configuration block and the transceivers. It was worked out from
larger dies in the prjxray database, and it gives the resource counts of the real part.

## 3. Configurable logic block

A CLB is two slices behind one switch box. Slice 0 is a SLICEM (`clbm` tile, CLBLM) or a SLICEL (`clb` tile,
CLBLL); slice 1 is always a SLICEL. Each slice has a carry chain of its own.

![CLB and switch box](figures/tile.svg)

| Feature | SLICEL | SLICEM |
|---|---|---|
| 4 LUT6, each usable as two LUT5 | yes | yes |
| 8 storage elements | yes | yes |
| Carry chain, F7/F8 | yes | yes |
| Distributed RAM and shift registers | | yes |

### 3.1 Slice outputs

| Output | Sources |
|---|---|
| A, B, C, D | LUT O6 |
| AQ, BQ, CQ, DQ | main storage element |
| AMUX to DMUX | O5, the O5 flip-flop, O6, carry sum, carry out and F7A/F8/F7B (on A/B/C) |
| DMUX (SLICEM) | also the end of the shift register chain (`q31`) |

The main storage element of a letter takes its D from O6, O5, the bypass pin AX to DX, the
carry sum, the carry out, or a wide multiplexer.

### 3.2 LUT

Six inputs, outputs O6 and O5. As two LUT5 the inputs A1 to A5 are shared and A6 is tied high; O5 is only
available in this use. LUT inputs are **not** swapped by the router.

### 3.3 Storage elements

- Each letter has a flip-flop or latch, and a second flip-flop fed by O5 or AX to DX. The second one cannot be
  used when the slice holds latches.
- Clock polarity, CE, SR and synchronous or asynchronous reset are one choice per slice.
- The initial value and the reset value are chosen per element, each with a bit of its own. The global set/reset
  loads the initial value.

Primitives, as `.subckt` names with ports `d`, `clk`, `ce`, `sr`, `q`:

| Kind | Primitives |
|---|---|
| Flip-flop | `FD` `FDE` `FDR` `FDS` `FDC` `FDP` `FDRE` `FDSE` `FDCE` `FDPE` |
| Latch | `LD` `LDE` `LDC` `LDP` `LDCE` `LDPE` |
| Gate (latch held open) | `AND2B1L` `OR2L` |

Suffix `_1` means falling edge or active-low gate. Suffix `_INIT0` or `_INIT1` gives the initial value where
it is not the reset value, such as `FDRE_INIT1`; without one, it is the reset value, or 0. `AND2B1L` and `OR2L` take the whole slice.

### 3.4 Carry chain and wide multiplexers

| Primitive | Ports | Hardware |
|---|---|---|
| `CARRY1` | `ci`, `cyinit`, `s`, `di`, `o`, `co`, `cout` | one bit of CARRY4 (MUXCY and XORCY) |
| `MUXF7` | `i0`, `i1`, `s`, `o` | F7A (select AX) or F7B (select CX) |
| `MUXF8` | `i0`, `i1`, `s`, `o` | F8 (select BX) |

- A chain links `cout` to the next `ci` and runs up a column, from `COUT` of one slice to `CIN` of the same slice
  in the CLB above.
- VPR puts a chain of more than 4 bits only into CLBLL tiles, and one to a tile, although the fabric has both
  chains in every CLB. That is 14,400 bits at most. A design that needs more does not pack.
- The first bit takes its carry-in on `cyinit`, which is the AX pin. A constant carry-in is routed to AX from a
  LUT.
- Each `MUXF7` input and each `CARRY1` `s` comes from a LUT of its own; `s` from one with at most 5 inputs.
- A bit gives `o` or `co`, not both. Take the carry out of an adder as `o` of one more bit with `s` = 0.
- The select polarity of F7 and F8 is that of the 7-series (AX = 1 takes LUT A, CX = 1 LUT C,
  BX = 1 F7A).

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

120 sites of 36 Kb in columns x = 6, x = 38 and x = 45. A site holds one `RAMB36` or two `RAMB18`. Ports A and B are
independent in enable, address and data; both are clocked by the one global clock.

### 4.1 Ports (per port A or B)

| Signal | `RAMB36` | `RAMB18` | Function |
|---|---|---|---|
| `en` | 1 | 1 | port enable |
| `we` | A 4, B 8 | A 2, B 4 | byte write enables; the upper half of B is for simple dual port |
| `rstram` / `rstreg` | 1 / 1 | 1 / 1 | synchronous reset to 0 of the output latch / the output register |
| `regce` | 1 | 1 | output register clock enable |
| `addr` | 15 | 14 | bit address, see below |
| `di` / `dip` | 32 / 4 | 16 / 2 | write data and parity |
| `do` / `dop` | 32 / 4 | 16 / 2 | read data and parity |

In a netlist the port letter is appended: `ena`, `addrb[0]`, `doa[0]`. The data ports of a `RAMB36` come in two:
`dia0[k]` is bit 2k of the word and `dia1[k]` bit 2k + 1; likewise `dib`, `dipa`, `dipb` and the outputs.

### 4.2 Widths and addressing

| Width | Data + parity | `RAMB36` depth | `RAMB36` address bits | `RAMB18` depth |
|---|---|---|---|---|
| x1 | 1 | 32,768 | `addr[14:0]` | 16,384 |
| x2 | 2 | 16,384 | `addr[14:1]` | 8,192 |
| x4 | 4 | 8,192 | `addr[14:2]` | 4,096 |
| x9 | 8 + 1 | 4,096 | `addr[14:3]` | 2,048 |
| x18 | 16 + 2 | 2,048 | `addr[14:4]` | 1,024 |
| x36 | 32 + 4 | 1,024 | `addr[14:5]` | 512, simple dual port |
| x72 | 64 + 8 | 512, simple dual port | `addr[14:6]` | no |

A `RAMB18` uses `addr[13:n]`. Read and write width of a port are set apart. Up to x9 only `we[0]` counts. In simple
dual port A reads and B writes, and the low half of the word is on the data pins of A.

### 4.3 Behaviour

- Write mode per port: `WRITE_FIRST`, `READ_FIRST` or `NO_CHANGE`.
- Optional output register per port.
- Contents start at zero. `INIT` and `SRVAL` are not modelled.
- A write on one port with a read of the same word on the other returns the old word. The hardware does not define
  this in every mode.
- A `RAMB36` takes its address and controls from the pins of the lower half.
- **Tie the write enables of a port that only reads to 0**: they have no inversion, and open they read 1.

### 4.4 Configuration: `.param MODE`, 26 bits, first bit first

| Bits | Meaning | Values |
|---|---|---|
| 0-2, 3-5 | read width, write width of port A | `000` x1, `001` x2, `010` x4, `011` x9, `100` x18, `101` x36, `110` x72 |
| 6-8, 9-11 | read width, write width of port B | as port A |
| 12-13, 14-15 | write mode of A, of B | `00` WRITE_FIRST, `01` READ_FIRST, `10` NO_CHANGE |
| 16, 17 | output register of A, of B | |
| 18, 19 | reset priority of the output register of A, of B | `0` RSTREG, `1` REGCE |
| 20-25 | inverted: `ena`, `enb`, `rstrama`, `rstramb`, `rstrega`, `rstregb` | |

```text
.subckt RAMB18 clk=clk ena=... wea[0]=... addra[0]=... dia[0]=... doa[0]=...
.param MODE 01101101101100000000011111
```

## 5. DSP48E1

160 slices, two to a site, in columns x = 9 and x = 42.

![DSP48E1 datapath](figures/dsp.svg)

The drawing leaves out the optional registers and the cascade outputs.

### 5.1 Ports

| Signal | Width | Function |
|---|---|---|
| `a`, `b`, `d` | 30, 18, 25 | multiplier operands and pre-adder input; the multiplier takes `a[24:0]` |
| `c` | 48 | operand of the ALU |
| `opmode`, `alumode`, `inmode`, `carryinsel` | 7, 4, 5, 3 | run-time function select |
| `carryin` | 1 | carry in |
| `ce*` (A1, A2, B1, B2, C, D, AD, M, P, CTRL, CARRYIN, ALUMODE, INMODE) | 1 each | register clock enables |
| `rst*` (A, B, C, D, M, P, CTRL, ALLCARRYIN, ALUMODE, INMODE) | 1 each | synchronous resets |
| `p`, `carryout` | 48, 4 | result and its carries |
| `patterndetect`, `patternbdetect`, `overflow`, `underflow` | 1 each | pattern detector |
| `acin` / `acout` | 30 | A cascade |
| `bcin` / `bcout` | 18 | B cascade |
| `pcin` / `pcout` | 48 | result cascade |
| `carrycascin` / `carrycascout`, `multsignin` / `multsignout` | 1 | carry and sign cascades, for sums of 96 bits |

The cascades reach only the next slice above. The cascade inputs of the bottom slice of a column are undriven.
Packing follows `pcin`: slices linked by another cascade have to be linked by that one too.

### 5.2 Function select

| `opmode` bits | Function |
|---|---|
| 1:0 | X: 0 zero, 1 M, 2 P, 3 {A, B}. M needs 1 on bits 3:2 too |
| 3:2 | Y: 0 zero, 1 M, 2 all ones, 3 C |
| 6:4 | Z: 0 zero, 1 PCIN, 2 P, 3 C, 4 P with the sign cascade, 5 PCIN >> 17, 6 P >> 17 |

| `alumode` | Function, with `opmode[3:2]` 0, 1 or 3 |
|---|---|
| 0 | Z + X + Y + carry in |
| 1 | X + Y + carry in - Z - 1 |
| 2 | -(Z + X + Y + carry in) - 1 |
| 3 | Z - (X + Y + carry in) |
| 4 to 15 | logic functions of X and Z, as in UG479 |

| `inmode` bit | Function |
|---|---|
| 0 | take the first A register instead of the second |
| 1 | 0 in place of A |
| 2 | take D; else 0 in its place |
| 3 | pre-adder subtracts (D - A) |
| 4 | take the first B register instead of the second |

### 5.3 Configuration: `.param MODE`, 139 bits, first bit first

| Bits | Meaning |
|---|---|
| 0-1, 2, 3 | A: number of registers (`00`, `01`, `10`), one register less to the cascade, input from the cascade |
| 4-5, 6, 7 | the same for B |
| 8-17 | register used: C, D, AD, INMODE, M, OPMODE, CARRYINSEL, CARRYIN, ALUMODE, P |
| 18 | pre-adder and D used |
| 19-20 | SIMD: `00` one of 48 bits, `01` two of 24, `10` four of 12 |
| 21, 22-23 | pattern from C; mask: `00` MASK, `01` C, `10` and `11` the rounding modes |
| 24-25 | P is reset by the pattern: `01` on a match, `10` when a match ends |
| 26-42 | inverted: `alumode` 0-3, `inmode` 0-4, `opmode` 0-6, `carryin` |
| 43-90, 91-138 | PATTERN, MASK, bit 0 first |

**Tie unused resets to 0**, and `carryinsel` too: they have no inversion, and open they read 1.
A slice without registers in a design without a clock needs a constant 1, not 0, on `clk`. CARRYOUT bits that
UG479 calls invalid in a mode are not masked.

## 6. Routing

### 6.1 Structure

Every tile has a switch box modelled on the 7-series INT tile, also in the areas without logic. Connectivity is given
edge by edge in custom switch block templates (`routing/templates/*.csv`, mapped by `routing/sb_maps.yml`), so the
usual `Fs`, `Fc` and switch block type do not describe it.

- **Channel width 192 tracks**, unidirectional: 96 per direction.
- **Four segment lengths**: L1, L2, L4 and L6.
- **No long lines** and no local crossbar in the CLB.
- A wire is heard only at its end, not on the way.

| Segment | Lanes per direction | Tracks per direction | Lanes used, north and south | Lanes used, east and west |
|---|---|---|---|---|
| L1 | 32 | 32 | 16 | 32 |
| L2 | 4 | 8 | 4 | 4 |
| L4 | 8 | 32 | 8 | 4 |
| L6 | 4 | 24 | 4 | 0 |

VPR has one set of segments for both directions, so the lanes that a direction does not use are there without a
driver: 80 of the 192 horizontal tracks and 32 of the vertical ones.

### 6.2 Wire shapes

![Wire shapes](figures/wires.svg)

| Hardware wire | Per tile | Path, in tiles |
|---|---|---|
| Single E, N, W, S | 8 each | 1 |
| Double, straight | 4 per direction | 2 |
| Double, diagonal NE, NW, SE, SW | 4 each | 1 vertical, 1 horizontal |
| Quad E, W | 4 each | 4 |
| Hex N, S | 4 each | 6 |
| Hex, diagonal NE, NW, SE, SW | 4 each | 1 horizontal, 4 vertical, 1 horizontal |

A diagonal is two or three straight wires joined by hardwired turns: a zero-delay switch (`sw_zero`) with one driver
and no configuration bits. There are 48 such turns in each tile.

### 6.3 Routing multiplexers

Each logic tile has 96 routing multiplexers with 1,812 connected inputs, against 1,920 in the hardware. Of the other
108 inputs, 64 are long lines and 44 are wire ends in the row above or below.

| Driven segment (CLB tile) | Muxes | Inputs per mux | Inputs in total | of which block outputs |
|---|---|---|---|---|
| L1 | 64 | 13 to 20 | 1,220 | 384 |
| L2 | 16 | 15 to 20 | 313 | 96 |
| L4 | 8 | 13 to 18 | 139 | 48 |
| L6 | 8 | 15 to 18 | 140 | 48 |
| **Total** | **96** | | **1,812** | **576** |

In the hardware, straight quads and hexes drive no block input but SR.

### 6.4 Block inputs

| Pins of a CLB tile | How they are reached | Connected / hardware inputs |
|---|---|---|
| 48 LUT inputs | two equivalent tile pins (top: east and west wires; right: north and south) and a mux in the cluster, with feedback and bounces | 945 / 1,200 |
| SR (2) | as LUT inputs | 26 / 32 |
| AX to DX (8) | one tile pin each, one channel, no feedback | 57 / 200 |
| CE (2) | one tile pin each | 15 / 50 |
| AI to DI (4) and WE (1), SLICEM | one tile pin each | 31 / 100 and 5 / 25 |
| Block RAM and DSP inputs | one tile pin each, no bounce or own-output feedback | |

Missing inputs are bounces and wire ends in neighbouring rows, constant and clock nets, and southbound wires past
their first tile.

Switch box input wires used by each slice (`IMUX` numbers; `BYP` and `FAN` where noted):

| Pins | SLICE 0 | SLICE 1 |
|---|---|---|
| A1 to A6 | 7, 2, 1, 11, 8, 4 | 6, 3, 0, 10, 9, 5 |
| B1 to B6 | 15, 18, 17, 27, 24, 12 | 14, 19, 16, 26, 25, 13 |
| C1 to C6 | 32, 29, 22, 28, 31, 35 | 33, 20, 23, 21, 30, 34 |
| D1 to D6 | 40, 45, 38, 44, 47, 43 | 41, 36, 39, 37, 46, 42 |
| AX, BX, CX, DX | BYP 1, 4, 3, 6 | BYP 0, 5, 2, 7 |
| CE | FAN 7 | FAN 6 |
| AI, BI, CI, DI, WE (SLICEM) | FAN 0, 2, 5, 3, 4 | none |

### 6.5 Direct connections

| Connection | Width | From, to |
|---|---|---|
| Carry chains | 1 for each slice | CLB to the CLB above |
| DSP `acout`, `bcout`, `pcout`, `carrycascout`, `multsignout` | 30, 18, 48, 1, 1 | slice 0 to slice 1 of a site, slice 1 to slice 0 of the site above |

### 6.6 Edges of the array

Wires stop at the array edges; the hardware reflects them into the opposite direction.

## 7. I/O

The I/O is a stand-in, not the Spartan-7 one.

- 496 I/O tiles of 8 pads around the core (3,968 pads). There are no I/O tiles in the corners.
- Each pad is a bidirectional GPIO with one direction configuration bit.
- Pad *n* drives every eighth lane; pad outputs listen only to east and west wires.
- No banks, standards, pin map, package pinout, registers, DDR, delay or SerDes.

## 8. Clock, reset and configuration

| Item | As modelled |
|---|---|
| Clock | one global clock to every sequential element; no clock from general routing |
| Set/reset | one global `gsr`, loads initial values; per-slice SR from general routing |
| Configuration protocol | scan chain of `DFFR` flip-flops |
| Configuration length | 25,986,360 bits (about 3,172 KiB) |

Breakdown of the chain:

| Part | Bits |
|---|---|
| LUT tables (64,000 x 64) | 4,096,000 |
| Storage element modes (128,000 x 8) | 1,024,000 |
| SLICEM LUT modes (17,600 x 8) | 140,800 |
| Fractured LUT modes of the other LUTs (46,400 x 1) | 46,400 |
| Block RAM modes (120 x 79) | 9,480 |
| DSP48E1 modes (160 x 139) | 22,240 |
| I/O direction (3,968 x 1) | 3,968 |
| Routing and in-cluster multiplexers (the remainder) | 20,643,472 |
| **Total** | **25,986,360** |

The length is measured from the bitstream of the reference design. The breakdown is computed from the cell
counts. The chain is the model's own: it is not compatible with a Xilinx bitstream.

## 9. Timing

**Placeholders, not Spartan-7 timing.** Use them to exercise the tools only; do not quote a frequency from them.

| Corner | Process, voltage, temperature, RC |
|---|---|
| `tt_1p00v_25c_typ` (default) | TT, 1.00 V, 25 C, typical |
| `ss_0p95v_85c_cworst` | SS, 0.95 V, 85 C, worst C |
| `ff_1p05v_0c_cbest` | FF, 1.05 V, 0 C, best C |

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
- **EBLIF**: instantiate primitives directly.
- **An input of a hard block that is left open reads 1**, as in the hardware. Drive write enables, DSP resets and
  `carryinsel` with 0 if unused. Synthesis does this for the blocks it infers.

| Primitive | Inferred from | Limits |
|---|---|---|
| LUT6 (two LUT5 by packing) | logic | |
| `FD*`, `LD*`, with `_1`, `_INIT0` and `_INIT1` | registers and latches | |
| `CARRY1` | `+`, `-`, comparisons | chains of 3 to 100 bits; others stay in LUTs |
| `MUXF7`, `MUXF8` | functions of 7 and 8 inputs | |
| `RAM64X1`, `RAM32X2` | memory with a clocked write and an unclocked read | one write port; no initial contents |
| `RAM128X1`, `RAM256X1` | the same, 128 or 256 deep | one address for read and write |
| `SRL32` | chain of 4 or more flip-flops without reset, also with a variable tap | rising edge, starts at 0; a variable tap up to 32 |
| `RAMB36`, `RAMB18` | memory with a clocked read; true dual port x1 to x36, simple dual port to x72, byte enables, the three write modes | one clock; no initial contents; output register not used |
| `DSP48E1` | signed or unsigned multiply of 5 bits and more, with registers, pre-adder, post-adder, accumulator and cascades | synchronous reset only |
| `DSP48E1` as four adders of up to 12 bits or two of up to 24 | sums on wires with the attribute `use_dsp = "simd"` | their registers stay outside |

**Cannot be inferred** (instantiate them):

| Primitive or feature | Why |
|---|---|
| `SRL16X2` | two shift registers with one address share a LUT; Yosys finds them one bit at a time, so each takes an `SRL32` |
| `AND2B1L`, `OR2L` | a latch used as a gate: no description in a design asks for it |
| Output register of `RAMB36` and `RAMB18` | the memory pass maps one register stage; a second one stays in flip-flops |
| Initial contents of RAM and ROM | the model has none: such a memory is built of LUTs and flip-flops |
| Asynchronous reset in a `DSP48E1` | the device has none: the register stays outside the DSP |
| Logic functions, pattern detector and rounding of a `DSP48E1` | the Yosys passes do not look for them |

The pre-adder is on the 25-bit side of the multiplier: its sum is taken into the DSP only when it is the wider
operand. Synthesis does not count the sites: a design with more than 160 multipliers or 240 block RAMs of
18 Kb fails in placement. A netlist that instantiates `CARRY1` or `MUXF7`/`MUXF8` itself has to follow the slice
wiring, which synthesis does only for the ones it makes.

## 11. Verification status

Results as of 2026-12-31.

| Check | Fabric | Result |
|---|---|---|
| Block RAM and DSP cells against the Xilinx UNISIM models, random configurations and inputs | cells only | **184 of 184 configurations agree**: 40 RAMB36, 48 RAMB18, 96 DSP48E1 |
| All 36 reference netlists, simulated from their bitstreams against reference models | small arrays: columns `LMBDML`, 5 or more rows | **36 of 36 pass** |
| 24 Verilog designs without primitives, synthesized by the package's script and simulated from their bitstreams | small arrays | **24 of 24 pass** |
| A block RAM and a DSP netlist on an array with an area without logic | small array: columns `LMBDML` | **2 of 2 pass** |
| Reference design `counter8` through synthesis, place, route and bitstream | full size | completes; result recorded in `device_package.json` |
| 36 reference netlists through place, route and bitstream | full size | **not run** |
| Package check (manifest, schema, checksums) | | passes |
| Simulation of the full-size fabric | | **never run** |
| Loading the bitstream through the scan chain | | **never simulated**; the simulations force the configuration bits into place |
| Timing against silicon | | none |

The 36 netlists are:

| Group | Netlists |
|---|---|
| Slice logic | `lut6` `lut5x2` `muxf7` `muxf8` `carry` `ff` `ff_pair` `latch` `gate_latch` |
| Distributed RAM and shift registers | `lutram` `ram128` `ram256` `srl` |
| Block RAM | `ram18_x1` `ram18_pair` `ram18_x9_x36` `ram36_x1` `ram36_x2` `ram36_x4` `ram36_x9` `ram36_x18` `ram36_x36` `ram36_x72` `ram36_x72_x18` `ram_mixed` `ram_no_change` `ram_outreg` |
| DSP48E1 | `dsp_mult` `dsp_preadd` `dsp_mac` `dsp_pipeline` `dsp_cascade` `dsp_simd` `dsp_logic` `dsp_pattern` `dsp_wide` |

The synthesis designs are in `synth_designs/` of `docs/spartan7/spartan7_routing/` and of
`docs/spartan6/spartan6_routing/`.

Each simulation runs 1500 half cycles and also checks that a deliberately changed reference is reported as a
mismatch. The reference models were written for this project, so these checks show that the fabric does what the
model says; only the block RAM and DSP cells were compared with vendor models. The small arrays have the tiles
and routing of this part, but not its column order. The simulations were run once for all the `s7_xc7s*` packages,
which have these in common.

## 12. Known differences from the Spartan-7 device

| Area | Difference |
|---|---|
| Clocking | one global clock; no regional clocks, BUFG, MMCM or PLL |
| Slices | configuration is per element in the fabric; only the packer keeps control sets consistent |
| Carry | 1-bit `CARRY1` primitives instead of `CARRY4`; long chains only in CLBLL tiles, one per tile |
| Memory | no initial contents, FIFO, ECC or 64K cascade; one clock; a `RAMB36` uses only the lower address and control pins; the use of the write enable pins by a `RAMB18` is assumed |
| Routing | long lines, edge reflection, neighbouring-row wire ends and bounces missing; turns count as routing nodes |
| Routing | southbound wires reach a pin only in their first tile (VPR template limitation) |
| Hard block pins | one tile pin per input, because OpenFPGA `pb_pin_fixup` only corrects the bottom row of a tall tile ([fix proposed](https://github.com/lnis-uofu/OpenFPGA/pull/2966)) |
| Floorplan | extent of the areas without logic worked out, not read from the database |
| I/O | stand-in |
| Timing | placeholders |

## 13. Sources

This package: the architecture, routing, timing and reference files described above. The rest is in the
device-packages repository:

- Generator and checks: `docs/spartan7/spartan7_routing/`, on the modules of `docs/spartan6/spartan6_routing/`.
- Modelling notes: `docs/spartan7/spartan7.md`.
- Scripts for the figures and the PDF of this datasheet: `docs/spartan7/datasheet/`.

Connectivity and column order follow the 7-series database of the
[prjcombine](https://codeberg.org/prjunnamed/prjcombine) project. The floorplan rules were checked against the
[prjxray database](https://github.com/f4pga/prjxray-db). Device figures for the XC7S100 are from Xilinx DS180, DSP and
block RAM behaviour from UG479 and UG473.

## 14. License

The device package is licensed under **Apache-2.0**, copyright 2026 QuickLogic Corporation. See `LICENSE` and
`NOTICE` in the package.

| Material | Terms |
|---|---|
| Package files, unless listed below | Apache-2.0 |
| Files marked `"license": "MIT"` in `device_package.json`, copied from OpenFPGA | MIT, notice in `NOTICE` |
| Architecture files derived from OpenFPGA examples | include MIT material, notice in `NOTICE` |
| Routing connectivity, from the prjcombine database | offered there as 0BSD or Apache-2.0 |

The license grants no trademark rights. Spartan-7 and XC7S100 name the devices this model imitates.
