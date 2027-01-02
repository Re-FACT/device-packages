// Cells of the Lattice LUT4 fabrics, configured by mode bits.
`timescale 1ns / 1ps

//-------------------------------------------
// Flip-flop of an iCE40 logic cell.
//   mode[0] e_used   the tile's clock enable acts on it
//   mode[1] r_used   the tile's set/reset acts on it
//   mode[2] async    set/reset is asynchronous
//   mode[3] srval    value the set/reset loads
//   mode[4] negedge  falling clock edge
// A synchronous set/reset waits for the enable. gsr stands in for configuration,
// which always leaves 0.
//-------------------------------------------
module ice_ff (
  input d,
  input e,
  input r,
  input clk,
  input gsr,
  output reg q,
  input [0:4] mode
);
  wire eclk = clk ^ mode[4];
  wire enable = !mode[0] || e;
  wire clear = mode[1] && r;
  wire async_r = gsr || (clear && mode[2]);
  always @(posedge eclk or posedge async_r) begin
    if (async_r) q <= !gsr && mode[3];
    else if (enable) q <= (clear && !mode[2]) ? mode[3] : d;
  end
endmodule

//-------------------------------------------
// Carry of an iCE40 logic cell: the majority of LUT inputs I1 and I2 and the carry.
//   mode[0]  the carry into this cell is the constant mode[1], not the chain
// cx is the carry in, which LUT input I3 can take.
//-------------------------------------------
module ice_carry (
  input i1,
  input i2,
  input ci,
  output co,
  output cx,
  input [0:1] mode
);
  wire c = mode[0] ? mode[1] : ci;
  assign cx = c;
  assign co = (i1 && i2) || ((i1 || i2) && c);
endmodule

//-------------------------------------------
// Flip-flop of an ECP5 slice. Mode bits as above, but the set/reset goes before the
// enable, and gsr loads srval.
//-------------------------------------------
module ecp_ff (
  input d,
  input e,
  input r,
  input clk,
  input gsr,
  output reg q,
  input [0:4] mode
);
  wire eclk = clk ^ mode[4];
  wire enable = !mode[0] || e;
  wire clear = mode[1] && r;
  wire async_r = gsr || (clear && mode[2]);
  always @(posedge eclk or posedge async_r) begin
    if (async_r) q <= mode[3];
    else if (clear) q <= mode[3];
    else if (enable) q <= d;
  end
endmodule

//-------------------------------------------
// One bit of the ECP5 carry chain: half of a CCU2C. s is the output of the LUT, di its
// input A, which is what the low four bits of the table of an adder give.
//   mode[0]  first bit of a chain: di is the carry, whatever s is
//-------------------------------------------
module ecp_carry (
  input s,
  input di,
  input ci,
  output o,
  output co,
  input [0:0] mode
);
  assign o = s ^ ci;
  assign co = (mode[0] || !s) ? di : ci;
endmodule

// PFUMX: the two LUTs of a slice as one of five inputs
module ecp_mux2 (
  input i0,
  input i1,
  input s,
  output o
);
  assign o = s ? i1 : i0;
endmodule
