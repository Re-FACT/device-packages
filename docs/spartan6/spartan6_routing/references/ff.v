// what ff.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_ff(input clk, input d0, input d1, input d2, input d3, input d4, input d5, input d6, input d7, input ce, input rs, output q0_o, output q1_o, output q2_o, output q3_o, output q4_o, output q5_o, output q6_o, output q7_o);
  reg q0 = 0;
  initial #2 q0 = 0;
  always @(posedge clk) q0 <= d0;
  assign q0_o = q0;
  reg q1 = 0;
  initial #2 q1 = 0;
  always @(negedge clk) q1 <= d1;
  assign q1_o = q1;
  reg q2 = 1;
  initial #2 q2 = 1;
  always @(posedge clk) q2 <= d2;
  assign q2_o = q2;
  reg q3 = 0;
  initial #2 q3 = 0;
  always @(posedge clk) if (ce) q3 <= d3;
  assign q3_o = q3;
  reg q4 = 0;
  initial #2 q4 = 0;
  always @(posedge clk) if (rs) q4 <= 0; else if (ce) q4 <= d4;
  assign q4_o = q4;
  reg q5 = 1;
  initial #2 q5 = 1;
  always @(posedge clk) if (rs) q5 <= 1; else if (ce) q5 <= d5;
  assign q5_o = q5;
  reg q6 = 0;
  initial #2 q6 = 0;
  always @(posedge clk or posedge rs) if (rs) q6 <= 0; else if (ce) q6 <= d6;
  assign q6_o = q6;
  reg q7 = 1;
  initial #2 q7 = 1;
  always @(posedge clk or posedge rs) if (rs) q7 <= 1; else if (ce) q7 <= d7;
  assign q7_o = q7;
endmodule
