// what carry.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_carry(input clk, input a0, input a1, input a2, input a3, input a4, input a5, input a6, input a7, input b0, input b1, input b2, input b3, input b4, input b5, input b6, input b7, input cin, output s0_o, output s1_o, output s2_o, output s3_o, output s4_o, output s5_o, output s6_o, output s7_o, output cout_o, output ge_o, output r0_o);
  wire [8:0] sum = {1'b0, {a7, a6, a5, a4, a3, a2, a1, a0}} + {1'b0, {b7, b6, b5, b4, b3, b2, b1, b0}} + cin;
  assign s0_o = sum[0];
  assign s1_o = sum[1];
  assign s2_o = sum[2];
  assign s3_o = sum[3];
  assign s4_o = sum[4];
  assign s5_o = sum[5];
  assign s6_o = sum[6];
  assign s7_o = sum[7];
  assign cout_o = sum[8];
  assign ge_o = {a3, a2, a1, a0} >= {b3, b2, b1, b0};
  reg r0 = 0;
  initial #2 r0 = 0;
  always @(posedge clk) r0 <= sum[7];
  assign r0_o = r0;
endmodule
