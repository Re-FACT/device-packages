// what lut5x2.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_lut5x2(input clk, input x0, input x1, input x2, input x3, input x4, input x5, input x6, input x7, output p0_o, output q0_o, output p1_o, output q1_o, output p2_o, output q2_o, output p3_o, output q3_o, output r0_o);
  wire p0 = (x0 & x1) | (x2 & x3) | x4;
  wire q0 = (x0 & !x1) | (x2 & !x3 & x4) | (!x0 & !x4);
  assign p0_o = p0;
  assign q0_o = q0;
  wire p1 = (x2 & x3) | (x4 & x5) | x6;
  wire q1 = (x2 & !x3) | (x4 & !x5 & x6) | (!x2 & !x6);
  assign p1_o = p1;
  assign q1_o = q1;
  wire p2 = (x4 & x5) | (x6 & x7) | x0;
  wire q2 = (x4 & !x5) | (x6 & !x7 & x0) | (!x4 & !x0);
  assign p2_o = p2;
  assign q2_o = q2;
  wire p3 = (x6 & x7) | (x0 & x1) | x2;
  wire q3 = (x6 & !x7) | (x0 & !x1 & x2) | (!x6 & !x2);
  assign p3_o = p3;
  assign q3_o = q3;
  reg r0 = 0;
  initial #2 r0 = 0;
  always @(posedge clk) r0 <= p0;
  assign r0_o = r0;
endmodule
