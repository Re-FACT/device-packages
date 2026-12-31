# Spartan-6 architecture survey for VPR and OpenFPGA modeling

Survey date: 2026-12-22. This is a first pass: blocks, capacities and what each
one asks of a model. What has been built since is in
[spartan6-routing.md](spartan6-routing.md) and [bram-dsp-plan.md](bram-dsp-plan.md).

## 1. The device at a glance

45 nm, column-based fabric, 6-input LUTs. LX parts are logic oriented; LXT parts
add GTP transceivers and a PCIe endpoint.

| Device | Slices | SLICEM / L / X | LUT6 | FF | RAMB16 | DSP48A1 | CMT | Max user I/O |
|---|---|---|---|---|---|---|---|---|
| XC6SLX4 | 600 | 300 / 0 / 300 | 2,400 | 4,800 | 12 | 8 | 2 | 132 |
| XC6SLX9 | 1,430 | 360 / 355 / 715 | 5,720 | 11,440 | 32 | 16 | 2 | 200 |
| XC6SLX16 | 2,278 | 544 / 595 / 1,139 | 9,112 | 18,224 | 32 | 32 | 2 | 232 |
| XC6SLX25 | 3,758 | | 15,032 | 30,064 | 52 | 38 | 2 | 266 |
| XC6SLX45 | 6,822 | 1,602 / 1,809 / 3,411 | 27,288 | 54,576 | 116 | 58 | 4 | 358 |
| XC6SLX75 | 11,662 | | 46,648 | 93,296 | 172 | 132 | 6 | 408 |
| XC6SLX100 | 15,822 | | 63,288 | 126,576 | 268 | 180 | 6 | 480 |
| XC6SLX150 | 23,038 | 5,420 / 6,099 / 11,519 | 92,152 | 184,304 | 268 | 180 | 6 | 576 |

Each CMT holds two DCMs and one PLL.

## 2. CLB and slices

One CLB is two slices side by side, so 8 LUT6 and 16 FF. Each CLB column has one
SLICEX column; the other slice column alternates between SLICEL and SLICEM
(about 50 % X, 25 % L, 25 % M). The two slices of a CLB do not share a carry
chain.

| Feature | SLICEX | SLICEL | SLICEM |
|---|---|---|---|
| 4 x LUT6, each usable as two LUT5 with shared inputs (O5, O6) | yes | yes | yes |
| 8 storage elements | yes | yes | yes |
| F7/F8 wide muxes | no | yes | yes |
| CARRY4 | no | yes | yes |
| Distributed RAM (up to 256 bits per slice) | no | no | yes |
| Shift register (SRL16, SRL32; up to 128 bits per slice) | no | no | yes |

So there are two CLB types to model: **X + L** and **X + M**.

### LUT

Six inputs, two outputs. As one LUT6 it uses O6. As two LUT5 it uses O5 and O6,
with A1..A5 shared and A6 tied high. O6 reaches the slice output, the carry
chain, the wide muxes or a flip-flop; O5 reaches the `xMUX` output, the carry
chain or the second flip-flop.

### Wide muxes (L, M)

F7AMUX joins LUTs A and B, F7BMUX joins C and D (7-input functions). F8MUX joins
both (8-input functions). Nothing wider exists without going through routing.

### Storage elements

- Four can be a flip-flop or a latch; their D comes from the LUT or from the
  bypass pins AX..DX.
- Four are flip-flop only, fed by O5 (and, per the slice diagrams, by AX..DX).
  They are unusable when the first four are latches.
- CLK, CE and SR are one net each per slice. Only CLK has programmable polarity.
- Sync or async set/reset is one choice for all eight.
- Set or reset value (SRINIT) is chosen per element. No element has both set and
  reset.

These control-set rules limit packing more than the LUT count does.

### Carry chain (L, M)

CARRY4: S0..S3 (propagate, from O6), DI0..DI3 (generate, from O5 or AX..DX),
outputs O0..O3 (sum) and CO0..CO3. The first carry, CYINIT, is 0, 1 or AX.
COUT goes straight up to CIN of the slice above.

## 3. Block RAM (RAMB16BWER)

- 18 Kb, true dual port; splits into two independent 9 Kb RAMs (RAMB8BWER).
- Widths: x1, x2, x4, x9, x18, x36 (x9 and up include parity).
- A 9 Kb half is x18 at most in true dual port; x36 only as simple dual port.
- Synchronous read and write; optional output register; byte write enables;
  WRITE_FIRST, READ_FIRST and NO_CHANGE modes.
- Contents are initialised by the bitstream.

## 4. DSP48A1

- 18-bit pre-adder, 18 x 18 two's-complement multiplier, 48-bit post-adder or
  accumulator, optional pipeline registers on the path.
- Function is set by OPMODE[7:0], which the design can drive at run time.
- Dedicated cascades up the column: BCOUT to BCIN (18 b), PCOUT to PCIN (48 b)
  and the carry.

A clock region is 16 CLB rows tall and holds up to four 18 Kb block RAMs and up
to four DSP48A1 per column, so each is probably 4 CLB rows high.

## 5. Clocking

- 16 global clock buffers (BUFGMUX) at the die centre, on a vertical spine.
- From the spine, each horizontal clock row has 16 BUFH to the left and 16 to
  the right.
- Separate fast I/O clock networks (BUFIO2, BUFPLL) feed only I/O logic.
- DCM: phase shifting, x2, divide, M/D synthesis. PLL: VCO 400 to 1080 MHz.

## 6. I/O and hard blocks

- Banks: 4 on small parts, 6 on large ones. All user I/O is bidirectional.
- Per pin: input and output logic (registered, DDR), IODELAY2, and SerDes of
  2 to 4 bits (5 to 8 with two cascaded on a differential pair).
- Memory controller block (not on XC6SLX4), GTP and PCIe (LXT only).

For a first model, treat I/O as a pad with an optional register and leave the
memory controller, GTP and PCIe out.

## 7. General routing

The full analysis is in [spartan6-routing.md](spartan6-routing.md).

The Xilinx guides only say that each block connects to a switch matrix and that
routing is segmented. The detail below is from the reverse-engineered
[prjcombine database](https://prjunnamed.github.io/prjcombine/spartan6/interconnect/index.html).
Only part of its interconnect pages was read.

| Wires per INT tile | What is there |
|---|---|
| Singles (`SNG_`) | 4 directions, 8 driven per direction |
| Doubles (`DBL_`) | 8 directions (W, E, S, N and the 4 diagonals), 4 driven per direction |
| Quads (`QUAD_`) | 8 directions, 4 driven per direction |
| Block inputs | 64 `IMUX_LOGICIN`, plus 2 CLK, 2 SR, 2 GFAN |
| Block outputs | 24 `OUT` |

- No long lines appear in the wire table that was read.
- Lengths of 1, 2 and 4 tiles are inferred from the names; the page does not
  state them.
- Muxes are sparse: the one example checked (`SNG_W0[0]`) takes about 18 sources.
- Eight block inputs have a "bounce" wire that feeds back into the switch box.

## 8. What this means for VPR and OpenFPGA

"Seen" means an example or option was found in the local OpenFPGA tree
(`b939993e8`, 2026-12-02). "Assessment" is judgement that still needs a test.

| Spartan-6 feature | Modeling approach | Status |
|---|---|---|
| Fracturable LUT6 | `frac_lut6` with physical and operating modes | Seen (k6 frac architectures) |
| Carry chain | 4-bit chain block, pack pattern, direct CIN/COUT | Seen (adder chain architectures); CARRY4 semantics need their own cell |
| F7/F8 | extra modes of the slice with mux primitives and pack patterns | Assessment: packing quality is the risk |
| Two slice types per CLB | two top-level `pb_type`s, column-wise layout | Assessment |
| Distributed RAM | LUT mode backed by a physical RAM | Seen (`k4_frac_N4_tileable_lutram_40nm.xml`) |
| SRL16/32 | LUT mode backed by a shift chain | No example found |
| RAMB16 / 2 x RAMB8 | memory block with modes, 4 rows high | Seen for block RAM in general |
| DSP48A1 | hard block with cascade directs | Assessment: OPMODE at run time makes synthesis mapping the hard part |
| Global and row clocks | OpenFPGA programmable clock network file | Seen (option exists); fit to 16 + 16 per row untested |
| Diagonal doubles and quads | not connected by the normal tileable graph, even with `<bend>`; two straight wires in a custom switch block graph | Tested, see [spartan6-routing.md](spartan6-routing.md) |
| DCM, PLL, SerDes, MCB, GTP, PCIe | black boxes or omitted | Assessment |

Limits to keep in mind:

- OpenFPGA generates a bitstream for the fabric it builds. It will not produce a
  bitstream that loads into a real Spartan-6.
- Yosys has `synth_xilinx -family xc6s` (checked in Yosys 0.62). Its Xilinx
  primitives can serve as the netlist contract between synthesis and the VPR
  models.
- Real delays would come from the data sheet DS162 or from ISE; neither was read.

## 9. Suggested order of work

1. CLB only: X + L and X + M as plain LUT6 and FF, simple I/O, small grid.
2. Fracturable LUTs, control-set rules, carry chain, F7/F8.
3. Block RAM and DSP columns, XC6SLX9 resource counts.
4. Distributed RAM, SRL, clock network.
5. Routing fidelity: segment mix first, then a custom rr_graph if it matters.

Each step can be one device package (`openspec/specs/device-package/spec.md`),
which holds one layout each.

## 10. Still to find out

- Exact column order and grid size of a chosen part (XC6SLX9 is a good target).
- Switch box connectivity, mux by mux, and the input mux sources.
- Delay values per speed grade.
- Format of the prjcombine database, and whether to generate the rr_graph from it.

## Sources

- [DS160 v2.0, Spartan-6 Family Overview](https://taoic.oss-cn-hangzhou.aliyuncs.com/sku/pdf/497d4776f1e0ef42201decd05e59ad6d92b7f6a9.pdf) (mirror)
- [UG384 v1.1, CLB User Guide](https://gab.wallawalla.edu/~curt.nelson/engr433/xilinx/spartan6%20clbs.pdf) (mirror)
- [UG382 v1.10, Clocking Resources](https://cdn.hackaday.io/files/21333912711072/spartan%206%20clock%20resources.pdf) (mirror)
- [UG383 v1.5, Block RAM](http://simplecpudesign.com/simple_cpu_v1d_pong/PDF/blockram.pdf) (mirror)
- [UG389 v1.1, DSP48A1](https://www.bdtic.com/DownLoad/XILINX/UG389.pdf) (mirror)
- [prjcombine](https://codeberg.org/prjunnamed/prjcombine) (0BSD or Apache-2.0)
- [spartan6-toolchain](https://github.com/ellisgl/spartan6-toolchain): a nextpnr flow that already builds a routing graph from prjcombine

The Xilinx documents are older mirrored revisions; check them against the AMD
documentation site before relying on a number.
