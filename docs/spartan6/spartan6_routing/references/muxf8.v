// what muxf8.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_muxf8(input clk, input d0, input d1, input d2, input d3, input d4, input d5, input d6, input d7, input d8, input d9, input d10, input d11, input d12, input d13, input d14, input d15, input s0, input s1, input s2, input s3, output y_o, output r0_o);
  wire [15:0] d = {d15, d14, d13, d12, d11, d10, d9, d8, d7, d6, d5, d4, d3, d2, d1, d0};
  wire y = d[{s3, s2, s1, s0}];
  assign y_o = y;
  reg r0 = 0;
  initial #2 r0 = 0;
  always @(posedge clk) r0 <= y;
  assign r0_o = r0;
endmodule
