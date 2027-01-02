# a7_xc7a200t

A fabric with the CLBs, block RAM, DSP, switch box and floorplan of the Artix-7
XC7A200T, for the VPR and OpenFPGA flow. **All timing values are placeholders.** It is
a model for trying out the flow, not a description of the silicon.

| | This package | XC7A200T |
|---|---|---|
| Core grid | 100 columns x 250 rows | the same columns, and more for clocks, I/O and configuration |
| CLBs | 16825: 5275 CLBLL (two SLICEL), 11550 CLBLM (SLICEM and SLICEL) | 16825 |
| LUT6 | 134600 | 134600 |
| LUT6 usable as RAM | 46200 | 46200 |
| Flip-flops | 269200 | 269200 |
| 36 Kb block RAM | 365, each one RAMB36 or two RAMB18 | 365 |
| DSP48E1 | 740 | 740 |
| Routing | custom graph (`routing/`), 192 tracks, segments L1, L2, L4, L6 | singles, doubles, quads, hexes and long lines |
| I/O | a ring of generic pads | 3.3 V I/O with SERDES and delay lines, transceivers |
| Configuration | scan chain | frames |

Columns, from x = 2, as in the prjcombine database: `LMLMBMMDMMMMDMMBLLLLLLMLMBMMDMMLMLMLMBMMDMMMMDMMBLMLMLBMMDMMMMDMMBMLMLMLMLMLMLMLMLMLBMMDMMMMDMMBLMLM`
(L CLBLL, M CLBLM, B block RAM, D DSP). A site of B is five rows tall, and so is one
of D, which holds two slices.

These areas have routing only, as the part has no logic there. They are under the
configuration block, the PCIe block and the transceivers:

- x = 18 to 23, y = 102 to 201
- x = 24 to 27, y = 202 to 226
- x = 32 to 50, y = 2 to 51
- x = 32 to 50, y = 202 to 251
- x = 56 to 74, y = 2 to 51
- x = 56 to 74, y = 202 to 251

## Primitives

| Primitive | Inferred from Verilog | Notes |
|---|---|---|
| LUT6, two LUT5 | yes | |
| `MUXF7`, `MUXF8` | functions of 7 and 8 inputs | in both slices of a CLB |
| `CARRY1` | add, subtract, compare of 3 to 100 bits | one bit of a CARRY4; see Limits |
| `FD*`, `LD*` | yes, with any initial value | `_INIT0`, `_INIT1`: initial value other than the reset value |
| `RAM64X1`, `RAM32X2`, `RAM128X1`, `RAM256X1` | memory with an asynchronous read | no initial contents |
| `SRL32` | chain of 4 or more flip-flops without reset | starts at 0 |
| `SRL16X2`, `AND2B1L`, `OR2L` | no | instantiate them |
| `RAMB18`, `RAMB36` | memory with a clocked read; true dual port x1 to x36, simple dual port to x72, byte enables, the three write modes | one clock; no initial contents; output register not used |
| `DSP48E1` | multiply of 5 bits and more, with registers, pre-adder, post-adder, accumulator and cascades | synchronous reset only |

- A memory with initial contents is built of LUTs and flip-flops. So is
  the output register of a block RAM, and an asynchronous reset stays outside the DSP.
- The pre-adder is on the 25 bit side of the multiplier: its sum is taken in when it is
  the wider operand.
- Four adders of up to 12 bits, or two of up to 24, share a DSP when their sums are
  wires with the attribute `use_dsp = "simd"`; their registers stay outside. Other
  adders use carry chains.
- Instantiate a DSP for its logic functions, pattern detector or rounding.
- Synthesis does not count the sites: a design with more multipliers or memories than
  the part has fails in placement.

## Using the hard blocks directly

A design may also instantiate them, in Verilog (`MODE` is a parameter) or EBLIF:

    .subckt RAMB18 clk=clk ena=... wea[0]=... addra[0]=... dia[0]=... doa[0]=...
    .param MODE 01101101101100000000011111

`clk` is the one global clock; give it a constant 1, not 0, on a DSP without registers in a
design without a clock. **An input that is left open reads 1**, as in the
hardware. The enables, resets and mode inputs that the hardware can invert have a bit
for that in `MODE`, so they need no net for a constant. The write enables, the resets
of the DSP and `carryinsel` have none and need a net with 0. So does the write enable
of a RAM port that only reads.

`MODE` of `RAMB36` and `RAMB18`, first bit first:

| Bits | Meaning |
|---|---|
| 0-2, 3-5 | read width, write width of port A: `000` x1, `001` x2, `010` x4, `011` x9, `100` x18, `101` x36, `110` x72 |
| 6-8, 9-11 | read width, write width of port B |
| 12-13, 14-15 | write mode of A, of B: `00` WRITE_FIRST, `01` READ_FIRST, `10` NO_CHANGE |
| 16, 17 | output register of A, of B |
| 18, 19 | reset priority of the output register of A, of B: 0 RSTREG, 1 REGCE |
| 20-25 | inverted: `ena`, `enb`, `rstrama`, `rstramb`, `rstrega`, `rstregb` |

A port of 2^n data bits uses `addr[13:n]`, in a `RAMB36` `addr[14:n]`. Up to x9 only
`we[0]` counts. x72, or x36 in a `RAMB18`, is the simple dual port mode: A reads, B
writes, and the low half of the word is on the data pins of A. The data ports of a
`RAMB36` come in two: `dia0[k]` is bit 2k of DIA and `dia1[k]` bit 2k + 1; likewise
`dib`, `dipa`, `dipb` and the outputs.

`MODE` of `DSP48E1`:

| Bits | Meaning |
|---|---|
| 0-1, 2, 3 | A: number of registers (`00`, `01`, `10`), one register less to the cascade, input from the cascade |
| 4-5, 6, 7 | the same for B |
| 8-17 | register used: C D AD INMODE M OPMODE CARRYINSEL CARRYIN ALUMODE P |
| 18 | pre-adder and D used |
| 19-20 | SIMD: `00` one of 48 bits, `01` two of 24, `10` four of 12 |
| 21, 22-23 | pattern from C; mask: `00` MASK, `01` C, `10` and `11` the rounding modes |
| 24-25 | P is reset by the pattern: `01` on a match, `10` when a match ends |
| 26-42 | inverted: `alumode` 0-3, `inmode` 0-4, `opmode` 0-6, `carryin` |
| 43-90, 91-138 | PATTERN, MASK, bit 0 first |

The cascade ports (`acin`, `bcin`, `pcin`, `carrycascin`, `multsignin`) reach only the
next slice above. Packing follows `pcin`: slices linked by another cascade have to be
linked by that one too.

## Limits

- VPR puts a carry chain of more than 4 bits only into CLBLL tiles, one per tile. That
  is 21100 carry bits in all, at most. A design that needs more does not pack.
- Block RAM: no initial contents, no INIT or SRVAL other than 0, no FIFO, ECC or 64K
  cascade, and one clock for both ports. A `RAMB36` takes its address and controls from
  the pins of the lower half.
- Hard block timing is one setup and one clock-to-output value for all ports, also on
  the combinational paths of a DSP without registers.
- The long lines (LH, LV, LVB) are left out, so a long connection takes several
  hexes or quads.
- A wire that ends in the row above or below its switch box is not heard there.
- The clock is one ideal global net; there are no BUFG, MMCM, PLL or regional clocks.
- VPR's analysis is not run on the final result
  (`skip_sync_clustering_and_routing_results`), as in the Spartan-6 packages.
- The fabric was simulated on small arrays with all column types, not at full size.

The netlists in `reference/` each use one feature of the slices (`*.blif`) or of the
block RAM and DSP (`*.eblif`); they were not run on this part at full size.

The files are generated by `docs/spartan7/spartan7_routing/new_device.py`; the
notes on the model are in `docs/spartan7/spartan7.md`.

## License

Apache-2.0, see `LICENSE`. Material from OpenFPGA stays under the MIT license,
see `NOTICE`. Artix-7 and XC7A200T name the device this model imitates; it is
not a Xilinx or AMD product.
