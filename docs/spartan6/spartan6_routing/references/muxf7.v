// what muxf7.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_muxf7(input clk, input d0, input d1, input d2, input d3, input d4, input d5, input d6, input d7, input s0, input s1, input s2, output y0_o, output y1_o, output r0_o);
  wire [7:0] d = {d7, d6, d5, d4, d3, d2, d1, d0};
  wire [7:0] r = {d0, d1, d2, d3, d4, d5, d6, d7};
  wire [2:0] s = {s2, s1, s0};
  wire y0 = d[s];
  wire y1 = r[s];
  assign y0_o = y0;
  assign y1_o = y1;
  reg r0 = 0;
  initial #2 r0 = 0;
  always @(posedge clk) r0 <= y0;
  assign r0_o = r0;
endmodule
