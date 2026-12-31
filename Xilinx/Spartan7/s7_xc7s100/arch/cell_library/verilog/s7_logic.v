//-------------------------------------------
// Wide multiplexers and carry logic of a Spartan-6 SLICEL. Neither has
// configuration bits: the routing muxes around them select what they see.
//-------------------------------------------
`timescale 1ns / 1ps

// F7AMUX, F7BMUX and F8MUX
module s7_mux2 (
  input i0,
  input i1,
  input s,
  output o
);
  assign o = s ? i1 : i0;
endmodule

// one bit of CARRY4 (a MUXCY and an XORCY). ci is AX or COUT of the slice below
// for bit 0, else the bit below. co goes to the slice outputs and flip-flops,
// cout (the same value) only up the chain.
module s7_carry1 (
  input ci,
  input s,
  input di,
  output o,
  output co,
  output cout
);
  assign co = s ? ci : di;
  assign cout = co;
  assign o = s ^ ci;
endmodule
