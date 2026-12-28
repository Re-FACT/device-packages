// check model of bram_mixed.eblif, written by make_hard_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_bram_mixed(input clk, input wad0, input wad1, input wad2, input sub0, input sub1, input sub2, input rad0, input rad1, input rad2, input wen, input we, input d0, input d1, input d2, input d3, input d4, input d5, input d6, input d7, input d8, input d9, input d10, input d11, input d12, input d13, input d14, input d15, input d16, input d17, input d18, input d19, input d20, input d21, input d22, input d23, input d24, input d25, input d26, input d27, input d28, input d29, input d30, input d31, input p0, input p1, input p2, input p3, output q0_o, output q1_o, output q2_o, output q3_o);
  reg [31:0] store [0:7];
  reg [3:0] out = 0;
  integer i;
  initial for (i = 0; i < 8; i = i + 1) store[i] = 0;
  always @(posedge clk) begin
    if (wen && we) store[{wad2, wad1, wad0}] <= {d31, d30, d29, d28, d27, d26, d25, d24, d23, d22, d21, d20, d19, d18, d17, d16, d15, d14, d13, d12, d11, d10, d9, d8, d7, d6, d5, d4, d3, d2, d1, d0};
    out <= store[{rad2, rad1, rad0}] >> (4 * {sub2, sub1, sub0});
  end
  wire q0 = out[0];
  wire q1 = out[1];
  wire q2 = out[2];
  wire q3 = out[3];
  assign q0_o = q0;
  assign q1_o = q1;
  assign q2_o = q2;
  assign q3_o = q3;
endmodule
