// check model of ram18_x9_x36.eblif, written by make_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_ram18_x9_x36(input clk, input wad0, input wad1, input wad2, input rad0, input rad1, input rad2, input ws0, input ws1, input we0, input wen, input ren, input rs, input d0, input d1, input d2, input d3, input d4, input d5, input d6, input d7, input p0, output q0_o, output q1_o, output q2_o, output q3_o, output q4_o, output q5_o, output q6_o, output q7_o, output q8_o, output q9_o, output q10_o, output q11_o, output q12_o, output q13_o, output q14_o, output q15_o, output q16_o, output q17_o, output q18_o, output q19_o, output q20_o, output q21_o, output q22_o, output q23_o, output q24_o, output q25_o, output q26_o, output q27_o, output q28_o, output q29_o, output q30_o, output q31_o, output qp0_o, output qp1_o, output qp2_o, output qp3_o);
  reg [31:0] store [0:7];
  reg [7:0] par [0:7];
  reg [31:0] out = 0;
  reg [7:0] pout = 0;
  integer i;
  initial for (i = 0; i < 8; i = i + 1) begin store[i] = 0; par[i] = 0; end
  always @(posedge clk) begin
    if (wen) begin
      if (we0) begin store[{wad2, wad1, wad0}][8 * 0 + 8 * {ws1, ws0} +: 8] <= {d7, d6, d5, d4, d3, d2, d1, d0}; par[{wad2, wad1, wad0}][0 + 1 * {ws1, ws0}] <= p0; end
    end
    if (ren) begin
      if (rs) begin out <= 0; pout <= 0; end
      else begin out <= store[{rad2, rad1, rad0}] >> (32 * 1'b0); pout <= par[{rad2, rad1, rad0}] >> (4 * 1'b0); end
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
  wire q16 = out[16];
  wire q17 = out[17];
  wire q18 = out[18];
  wire q19 = out[19];
  wire q20 = out[20];
  wire q21 = out[21];
  wire q22 = out[22];
  wire q23 = out[23];
  wire q24 = out[24];
  wire q25 = out[25];
  wire q26 = out[26];
  wire q27 = out[27];
  wire q28 = out[28];
  wire q29 = out[29];
  wire q30 = out[30];
  wire q31 = out[31];
  wire qp0 = pout[0];
  wire qp1 = pout[1];
  wire qp2 = pout[2];
  wire qp3 = pout[3];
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
  assign q16_o = q16;
  assign q17_o = q17;
  assign q18_o = q18;
  assign q19_o = q19;
  assign q20_o = q20;
  assign q21_o = q21;
  assign q22_o = q22;
  assign q23_o = q23;
  assign q24_o = q24;
  assign q25_o = q25;
  assign q26_o = q26;
  assign q27_o = q27;
  assign q28_o = q28;
  assign q29_o = q29;
  assign q30_o = q30;
  assign q31_o = q31;
  assign qp0_o = qp0;
  assign qp1_o = qp1;
  assign qp2_o = qp2;
  assign qp3_o = qp3;
endmodule
