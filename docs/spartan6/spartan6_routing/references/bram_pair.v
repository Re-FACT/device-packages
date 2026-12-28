// check model of bram_pair.eblif, written by make_hard_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_bram_pair(input clk, input ad0, input ad1, input ad2, input bd0, input bd1, input bd2, input we, input d0, input d1, input d2, input d3, input d4, input d5, input d6, input d7, input d8, input d9, input d10, input d11, input d12, input d13, input d14, input d15, output q0_o, output q1_o, output q2_o, output q3_o, output q4_o, output q5_o, output q6_o, output q7_o, output q8_o, output q9_o, output q10_o, output q11_o, output q12_o, output q13_o, output q14_o, output q15_o);
  reg [15:0] one [0:7], two [0:7];
  reg [15:0] x = 0, y = 0;
  integer i;
  initial for (i = 0; i < 8; i = i + 1) begin one[i] = 0; two[i] = 0; end
  always @(posedge clk) begin
    x <= one[{ad2, ad1, ad0}];
    y <= two[{bd2, bd1, bd0}];
    if (we) begin one[{ad2, ad1, ad0}] <= {d15, d14, d13, d12, d11, d10, d9, d8, d7, d6, d5, d4, d3, d2, d1, d0}; two[{bd2, bd1, bd0}] <= x; end
  end
  wire q0 = y[0];
  wire q1 = y[1];
  wire q2 = y[2];
  wire q3 = y[3];
  wire q4 = y[4];
  wire q5 = y[5];
  wire q6 = y[6];
  wire q7 = y[7];
  wire q8 = y[8];
  wire q9 = y[9];
  wire q10 = y[10];
  wire q11 = y[11];
  wire q12 = y[12];
  wire q13 = y[13];
  wire q14 = y[14];
  wire q15 = y[15];
  assign q0_o = q0;
  assign q1_o = q1;
  assign q2_o = q2;
  assign q3_o = q3;
  assign q4_o = q4;
  assign q5_o = q5;
  assign q6_o = q6;
  assign q7_o = q7;
  assign q8_o = q8;
  assign q9_o = q9;
  assign q10_o = q10;
  assign q11_o = q11;
  assign q12_o = q12;
  assign q13_o = q13;
  assign q14_o = q14;
  assign q15_o = q15;
endmodule
