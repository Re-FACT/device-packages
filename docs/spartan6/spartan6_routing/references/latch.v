// what latch.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_latch(input clk, input d0, input d1, input d2, input d3, input d4, input ce, input rs, output q0_o, output q1_o, output q2_o, output q3_o, output q4_o);
  reg q0 = 0;
  initial #2 q0 = 0;
  always @* if (clk) q0 = d0;
  assign q0_o = q0;
  reg q1 = 0;
  initial #2 q1 = 0;
  always @* if (!clk) q1 = d1;
  assign q1_o = q1;
  initial #5 if (!clk) q1 = d1;
  reg q2 = 0;
  initial #2 q2 = 0;
  always @* if (clk && ce) q2 = d2;
  assign q2_o = q2;
  reg q3 = 0;
  initial #2 q3 = 0;
  always @* if (rs) q3 = 0; else if (clk && ce) q3 = d3;
  assign q3_o = q3;
  reg q4 = 1;
  initial #2 q4 = 1;
  always @* if (rs) q4 = 1; else if (clk && ce) q4 = d4;
  assign q4_o = q4;
endmodule
