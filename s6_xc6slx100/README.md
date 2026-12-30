# s6_xc6slx100

A Spartan-6-like fabric with the column mix of an XC6SLX100: logic, block RAM and
DSP, no clock management. **All timing values are placeholders.** It is a model
for trying out the flow, not a description of any silicon.

| | |
|---|---|
| Core grid | 55 columns x 192 rows (59 x 196 with the I/O ring and the empty corners) |
| Columns, left to right | `M L B M L D M L M L B M L M D L M L M L B M L M L M L M L M L M L B L M L M L D M L M L B M L M L D M L B M L` |
| `M` (`clbm`, 22) | slice 0 SLICEM, slice 1 SLICEX |
| `L` (`clb`, 23) | slice 0 SLICEL, slice 1 SLICEX |
| `B` (`ramb16`, 6) | 48 block RAM sites of 18 Kb each, 288 in all |
| `D` (`dsp48a1`, 4) | 48 DSP48A1 each, 192 in all |
| LUT6 | 69120, of which 16896 can be RAM or shift register |
| Flip-flops | 138240 |
| Routing | custom graph (`routing/`), 112 tracks, segments L1, L2, L4 |
| Corners | TT 1.20 V 25 C (default), SS 1.14 V 85 C, FF 1.26 V 0 C |

The real XC6SLX100 has 63288 LUT6, 268 block RAMs and 180 DSP48A1: it leaves
sites out of some columns, for other logic. Here every column is full, so a
design that fits here may not fit the real part.

## Synthesis

`synthesis/synth_script.ys` infers these primitives from Verilog:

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

## Using the hard blocks

A design may also instantiate them, in Verilog (`MODE` is a parameter) or EBLIF:

    .subckt RAMB16 clk=clk ena=... wea[0]=... addra[0]=... dia[0]=... doa[0]=...
    .param MODE 100100000000

Every input has to be driven, by a constant if it is not used: an unused routing
multiplexer reads 1. `clk` is the one global clock. `MODE`, first bit first:

| `RAMB16` bits | Meaning |
|---|---|
| 0-2, 3-5 | width of port A, of port B: `000` x1, `001` x2, `010` x4, `011` x9, `100` x18, `101` x36 |
| 6-7, 8-9 | write mode of A, of B: `00` WRITE_FIRST, `01` READ_FIRST, `10` NO_CHANGE |
| 10, 11 | output register of A, of B |

A port of 2^n data bits uses `addr[13:n]`.

A site can instead hold two `RAMB8` (9 Kb each, `addr[12:n]`, two `we` bits,
16 data and 2 parity bits, widths up to x18), with the same 12 `MODE` bits each.

| `DSP48A1` bits | Meaning |
|---|---|
| 0-10 | register used: A0 A1 B0 B1 C D M P OPMODE CARRYIN CARRYOUT |
| 11 | B from the cascade `bcin` |
| 12 | carry in from the cascade `carryin` |

`opmode[1:0]` selects X (0, M, P, D:A:B), `opmode[3:2]` Z (0, PCIN, P, C),
`opmode[4]` the pre-adder, `[5]` the carry in, `[6]` pre-subtract, `[7]`
post-subtract. `bcout`, `pcout` and `carryout` reach only the slice above, and
those three inputs of the bottom slice of a column are undriven.

## Reference netlists

In `reference/`: the slice features (`*.blif`), and the block RAM and DSP
(`*.eblif`). Their results are not recorded for this part. `weft package test`
does not run them; use `check_references.py package` of the generator.

## Differences from the device

* Block RAM: no initial contents, no `SRVAL`. Which pins of the two 9 Kb halves
  carry which bits of a 16 Kb port is assumed.
* DSP: no asynchronous reset.
* A hard block input is one tile pin, not two: OpenFPGA's `pb_pin_fixup` only
  corrects the pins of the bottom row of a tall tile.
* Hard block timing is one setup and one clock-to-output value for every port,
  combinational paths included.
* One clock, one global set/reset; no I/O map; scan chain configuration.
* The fabric was simulated on a small array with all column types, not at this
  size.

The files are generated by `docs/spartan6/spartan6_routing/make_package.py`.

## Datasheet

There is none for this part. The tiles, routing and configuration are those of
`s6_xc6slx9`, and its datasheet describes them; only the grid differs.

## License

Apache-2.0, see `LICENSE`. Material from OpenFPGA stays under the MIT license,
see `NOTICE`. Spartan-6 and XC6SLX100 name the devices this model imitates; it is
not a Xilinx or AMD product.
