// what lut6.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_lut6(input clk, input x0, input x1, input x2, input x3, input x4, input x5, input x6, input x7, input x8, input x9, input x10, input x11, output y0_o, output y1_o, output y2_o, output y3_o, output r0_o);
  wire y0 = (x0 & x1) | (x2 & x3) | (x4 & x5);
  wire y1 = (!x6 & !x7 & !x8) | (x9 & x10 & x11);
  wire y2 = (x0 & !x2) | (x4 & !x6) | (x8 & !x10);
  wire [5:0] v = {x1, x3, x5, x7, x9, x11};
  wire y3 = v == 6'b111111 || v == 6'b000000 || v == 6'b101010;
  assign y0_o = y0;
  assign y1_o = y1;
  assign y2_o = y2;
  assign y3_o = y3;
  reg r0 = 0;
  initial #2 r0 = 0;
  always @(posedge clk) r0 <= y0;
  assign r0_o = r0;
endmodule
