# Plan: block RAM and DSP

Date: 2026-12-27. Target: a new package on the XC6SLX9 column grid.
`s6_clb_64x64` stays as the logic-only package.

## Decisions

- New package, not more columns in `s6_clb_64x64`.
- `RAMB16` first; `RAMB8` and initial contents later.
- The full `DSP48A1`.
- Synthesis (Yosys mapping) is left out for now.
- Tests start from BLIF netlists.

## Phases

| # | Work | Done when |
|---|---|---|
| 0 | Routing test: a dummy block 4 tiles tall, channels through it (`through_channel`), one switch block template per row | It routes in VPR, builds in OpenFPGA and simulates from its bitstream |
| 1 | Column types in the generator: XC6SLX9 layout (12 logic, 2 block RAM, 1 DSP columns, 64 rows) | 32 block RAM and 16 DSP sites; current netlists pass |
| 2 | `RAMB16`: true dual port, x1 to x36, write modes, byte enables, output register | One netlist per width and mode passes |
| 3 | `DSP48A1`: pre-adder, 18 x 18 multiplier, 48-bit adder/accumulator, `OPMODE`, pipeline registers, cascades up the column | One netlist per function passes, with a two-block cascade |
| 4 | Synthesis | Deferred |
| 5 | Two `RAMB8` in one site; initial contents (OpenFPGA `read_mif`) | One netlist each |

Both blocks are 4 tiles tall. The pin of each row is wired to the switch box of
that row, with the `IMUX_LOGICIN` numbers of the `BRAM` and `DSP` tiles in
[prjcombine/spartan6.txt](prjcombine/spartan6.txt).

## Status, 2026-12-26

| Phase | State |
|---|---|
| 0 | Passed |
| 1 | Done: the 13 slice netlists pass on a small array with all column types |
| 2 | Done |
| 3 | Done |
| 4 | Deferred |
| 5 | `RAMB8` done. Initial contents open, see below |

Initial contents: OpenFPGA preloads memories through extra ports of the RAM
circuit (a preload controller, fed by a hand written testbench), not through the
configuration bitstream, and Weft has no MIF step. The other way is an `INIT`
parameter that becomes 18 K configuration bits a site, as a real FPGA loads its
block RAM from the bitstream. Not decided.

If phase 0 fails, the choices are a change to the routing code of VPR, or the
standard routing graph without the Spartan-6 wire model. Neither is decided.
