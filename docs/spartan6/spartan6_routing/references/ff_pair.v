// what ff_pair.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_ff_pair(input clk, input x0, input x1, input x2, input x3, input x4, input x5, input x6, input x7, input ce, input rs, output p0_o, output q0_o, output p1_o, output q1_o, output p2_o, output q2_o, output p3_o, output q3_o);
  wire m0 = (x0 & x1) | (x2 & x3) | x4;
  wire n0 = (x0 & !x1) | (x2 & !x3 & x4) | (!x0 & !x4);
  reg p0 = 0;
  initial #2 p0 = 0;
  always @(posedge clk) if (rs) p0 <= 0; else if (ce) p0 <= m0;
  assign p0_o = p0;
  reg q0 = 0;
  initial #2 q0 = 0;
  always @(posedge clk) if (rs) q0 <= 0; else if (ce) q0 <= n0;
  assign q0_o = q0;
  wire m1 = (x2 & x3) | (x4 & x5) | x6;
  wire n1 = (x2 & !x3) | (x4 & !x5 & x6) | (!x2 & !x6);
  reg p1 = 0;
  initial #2 p1 = 0;
  always @(posedge clk) if (rs) p1 <= 0; else if (ce) p1 <= m1;
  assign p1_o = p1;
  reg q1 = 0;
  initial #2 q1 = 0;
  always @(posedge clk) if (rs) q1 <= 0; else if (ce) q1 <= n1;
  assign q1_o = q1;
  wire m2 = (x4 & x5) | (x6 & x7) | x0;
  wire n2 = (x4 & !x5) | (x6 & !x7 & x0) | (!x4 & !x0);
  reg p2 = 0;
  initial #2 p2 = 0;
  always @(posedge clk) if (rs) p2 <= 0; else if (ce) p2 <= m2;
  assign p2_o = p2;
  reg q2 = 0;
  initial #2 q2 = 0;
  always @(posedge clk) if (rs) q2 <= 0; else if (ce) q2 <= n2;
  assign q2_o = q2;
  wire m3 = (x6 & x7) | (x0 & x1) | x2;
  wire n3 = (x6 & !x7) | (x0 & !x1 & x2) | (!x6 & !x2);
  reg p3 = 0;
  initial #2 p3 = 0;
  always @(posedge clk) if (rs) p3 <= 0; else if (ce) p3 <= m3;
  assign p3_o = p3;
  reg q3 = 0;
  initial #2 q3 = 0;
  always @(posedge clk) if (rs) q3 <= 0; else if (ce) q3 <= n3;
  assign q3_o = q3;
endmodule
