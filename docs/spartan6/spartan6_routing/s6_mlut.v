// s6_lut6 behind the port names of the OpenFPGA LUT circuit model. generate.py
// appends it to s6_lut6.v. sram is the table, mode as in s6_lut6.
module s6_mlut (
  input [0:5] in,
  input [0:5] wa,
  input wa7,
  input wa8,
  input di1,
  input di2,
  input we,
  input clk,
  input gsr,
  output [0:1] lut5_out,
  output lut6_out,
  output mc31,
  input [0:63] sram,
  input [0:7] mode
);
  wire memory = mode[0] || mode[7];    // RAM or shift register
  // only a RAM or shift register stores anything in the cell, and it starts at zero
  wire [63:0] init = 64'd0;

  wire o6, o5;
  // split, o6 is the upper half: A6 is tied high inside
  s6_lut6 lut (
    .a({in[5] | mode[1], in[4], in[3], in[2], in[1], in[0]}),
    .wa({wa[5], wa[4], wa[3], wa[2], wa[1], wa[0]}),
    .wa7(wa7), .wa8(wa8), .di1(di1), .di2(di2), .we(we), .wclk(clk), .gsr(gsr),
    .o6(o6), .o5(o5), .mc31(mc31), .init(init), .mode(mode));

  // As a logic LUT the outputs come from sram the way OpenFPGA fills it: from the
  // highest address down, the table of lut5_out[0] first. Like its own LUT, the
  // halves do not depend on the split bit, which it leaves at 0 for a LUT that
  // only passes a signal through.
  wire [4:0] low = {in[4], in[3], in[2], in[1], in[0]};
  assign lut6_out = memory ? o6 : sram[6'd63 - {in[5], low}];
  assign lut5_out[0] = memory ? o5 : sram[6'd31 - {1'b0, low}];
  assign lut5_out[1] = memory ? o6 : sram[6'd63 - {1'b0, low}];
endmodule
