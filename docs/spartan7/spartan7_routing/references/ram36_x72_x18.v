// check model of ram36_x72_x18.eblif, written by make_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_ram36_x72_x18(input clk, input wad0, input wad1, input wad2, input rad0, input rad1, input rad2, input rsel0, input rsel1, input we0, input we1, input we2, input we3, input we4, input we5, input we6, input we7, input wen, input ren, input rs, input d0, input d1, input d2, input d3, input d4, input d5, input d6, input d7, input d8, input d9, input d10, input d11, input d12, input d13, input d14, input d15, input d16, input d17, input d18, input d19, input d20, input d21, input d22, input d23, input d24, input d25, input d26, input d27, input d28, input d29, input d30, input d31, input d32, input d33, input d34, input d35, input d36, input d37, input d38, input d39, input d40, input d41, input d42, input d43, input d44, input d45, input d46, input d47, input d48, input d49, input d50, input d51, input d52, input d53, input d54, input d55, input d56, input d57, input d58, input d59, input d60, input d61, input d62, input d63, input p0, input p1, input p2, input p3, input p4, input p5, input p6, input p7, output q0_o, output q1_o, output q2_o, output q3_o, output q4_o, output q5_o, output q6_o, output q7_o, output q8_o, output q9_o, output q10_o, output q11_o, output q12_o, output q13_o, output q14_o, output q15_o, output qp0_o, output qp1_o);
  reg [63:0] store [0:7];
  reg [7:0] par [0:7];
  reg [15:0] out = 0;
  reg [7:0] pout = 0;
  integer i;
  initial for (i = 0; i < 8; i = i + 1) begin store[i] = 0; par[i] = 0; end
  always @(posedge clk) begin
    if (wen) begin
      if (we0) begin store[{wad2, wad1, wad0}][8 * 0 + 64 * 0 +: 8] <= {d7, d6, d5, d4, d3, d2, d1, d0}; par[{wad2, wad1, wad0}][0 + 8 * 0] <= p0; end
      if (we1) begin store[{wad2, wad1, wad0}][8 * 1 + 64 * 0 +: 8] <= {d15, d14, d13, d12, d11, d10, d9, d8}; par[{wad2, wad1, wad0}][1 + 8 * 0] <= p1; end
      if (we2) begin store[{wad2, wad1, wad0}][8 * 2 + 64 * 0 +: 8] <= {d23, d22, d21, d20, d19, d18, d17, d16}; par[{wad2, wad1, wad0}][2 + 8 * 0] <= p2; end
      if (we3) begin store[{wad2, wad1, wad0}][8 * 3 + 64 * 0 +: 8] <= {d31, d30, d29, d28, d27, d26, d25, d24}; par[{wad2, wad1, wad0}][3 + 8 * 0] <= p3; end
      if (we4) begin store[{wad2, wad1, wad0}][8 * 4 + 64 * 0 +: 8] <= {d39, d38, d37, d36, d35, d34, d33, d32}; par[{wad2, wad1, wad0}][4 + 8 * 0] <= p4; end
      if (we5) begin store[{wad2, wad1, wad0}][8 * 5 + 64 * 0 +: 8] <= {d47, d46, d45, d44, d43, d42, d41, d40}; par[{wad2, wad1, wad0}][5 + 8 * 0] <= p5; end
      if (we6) begin store[{wad2, wad1, wad0}][8 * 6 + 64 * 0 +: 8] <= {d55, d54, d53, d52, d51, d50, d49, d48}; par[{wad2, wad1, wad0}][6 + 8 * 0] <= p6; end
      if (we7) begin store[{wad2, wad1, wad0}][8 * 7 + 64 * 0 +: 8] <= {d63, d62, d61, d60, d59, d58, d57, d56}; par[{wad2, wad1, wad0}][7 + 8 * 0] <= p7; end
    end
    if (ren) begin
      if (rs) begin out <= 0; pout <= 0; end
      else begin out <= store[{rad2, rad1, rad0}] >> (16 * {rsel1, rsel0}); pout <= par[{rad2, rad1, rad0}] >> (2 * {rsel1, rsel0}); end
    end
  end
  wire q0 = out[0];
  wire q1 = out[1];
  wire q2 = out[2];
  wire q3 = out[3];
  wire q4 = out[4];
  wire q5 = out[5];
  wire q6 = out[6];
  wire q7 = out[7];
  wire q8 = out[8];
  wire q9 = out[9];
  wire q10 = out[10];
  wire q11 = out[11];
  wire q12 = out[12];
  wire q13 = out[13];
  wire q14 = out[14];
  wire q15 = out[15];
  wire qp0 = pout[0];
  wire qp1 = pout[1];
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
  assign qp0_o = qp0;
  assign qp1_o = qp1;
endmodule
