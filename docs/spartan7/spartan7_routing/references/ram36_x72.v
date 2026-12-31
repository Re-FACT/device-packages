// check model of ram36_x72.eblif, written by make_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_ram36_x72(input clk, input wad0, input wad1, input wad2, input rad0, input rad1, input rad2, input we0, input we1, input we2, input we3, input we4, input we5, input we6, input we7, input wen, input ren, input rs, input d0, input d1, input d2, input d3, input d4, input d5, input d6, input d7, input d8, input d9, input d10, input d11, input d12, input d13, input d14, input d15, input d16, input d17, input d18, input d19, input d20, input d21, input d22, input d23, input d24, input d25, input d26, input d27, input d28, input d29, input d30, input d31, input d32, input d33, input d34, input d35, input d36, input d37, input d38, input d39, input d40, input d41, input d42, input d43, input d44, input d45, input d46, input d47, input d48, input d49, input d50, input d51, input d52, input d53, input d54, input d55, input d56, input d57, input d58, input d59, input d60, input d61, input d62, input d63, input p0, input p1, input p2, input p3, input p4, input p5, input p6, input p7, output q0_o, output q1_o, output q2_o, output q3_o, output q4_o, output q5_o, output q6_o, output q7_o, output q8_o, output q9_o, output q10_o, output q11_o, output q12_o, output q13_o, output q14_o, output q15_o, output q16_o, output q17_o, output q18_o, output q19_o, output q20_o, output q21_o, output q22_o, output q23_o, output q24_o, output q25_o, output q26_o, output q27_o, output q28_o, output q29_o, output q30_o, output q31_o, output q32_o, output q33_o, output q34_o, output q35_o, output q36_o, output q37_o, output q38_o, output q39_o, output q40_o, output q41_o, output q42_o, output q43_o, output q44_o, output q45_o, output q46_o, output q47_o, output q48_o, output q49_o, output q50_o, output q51_o, output q52_o, output q53_o, output q54_o, output q55_o, output q56_o, output q57_o, output q58_o, output q59_o, output q60_o, output q61_o, output q62_o, output q63_o, output qp0_o, output qp1_o, output qp2_o, output qp3_o, output qp4_o, output qp5_o, output qp6_o, output qp7_o);
  reg [63:0] store [0:7];
  reg [7:0] par [0:7];
  reg [63:0] out = 0;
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
      else begin out <= store[{rad2, rad1, rad0}] >> (64 * 1'b0); pout <= par[{rad2, rad1, rad0}] >> (8 * 1'b0); end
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
  wire q32 = out[32];
  wire q33 = out[33];
  wire q34 = out[34];
  wire q35 = out[35];
  wire q36 = out[36];
  wire q37 = out[37];
  wire q38 = out[38];
  wire q39 = out[39];
  wire q40 = out[40];
  wire q41 = out[41];
  wire q42 = out[42];
  wire q43 = out[43];
  wire q44 = out[44];
  wire q45 = out[45];
  wire q46 = out[46];
  wire q47 = out[47];
  wire q48 = out[48];
  wire q49 = out[49];
  wire q50 = out[50];
  wire q51 = out[51];
  wire q52 = out[52];
  wire q53 = out[53];
  wire q54 = out[54];
  wire q55 = out[55];
  wire q56 = out[56];
  wire q57 = out[57];
  wire q58 = out[58];
  wire q59 = out[59];
  wire q60 = out[60];
  wire q61 = out[61];
  wire q62 = out[62];
  wire q63 = out[63];
  wire qp0 = pout[0];
  wire qp1 = pout[1];
  wire qp2 = pout[2];
  wire qp3 = pout[3];
  wire qp4 = pout[4];
  wire qp5 = pout[5];
  wire qp6 = pout[6];
  wire qp7 = pout[7];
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
  assign q32_o = q32;
  assign q33_o = q33;
  assign q34_o = q34;
  assign q35_o = q35;
  assign q36_o = q36;
  assign q37_o = q37;
  assign q38_o = q38;
  assign q39_o = q39;
  assign q40_o = q40;
  assign q41_o = q41;
  assign q42_o = q42;
  assign q43_o = q43;
  assign q44_o = q44;
  assign q45_o = q45;
  assign q46_o = q46;
  assign q47_o = q47;
  assign q48_o = q48;
  assign q49_o = q49;
  assign q50_o = q50;
  assign q51_o = q51;
  assign q52_o = q52;
  assign q53_o = q53;
  assign q54_o = q54;
  assign q55_o = q55;
  assign q56_o = q56;
  assign q57_o = q57;
  assign q58_o = q58;
  assign q59_o = q59;
  assign q60_o = q60;
  assign q61_o = q61;
  assign q62_o = q62;
  assign q63_o = q63;
  assign qp0_o = qp0;
  assign qp1_o = qp1;
  assign qp2_o = qp2;
  assign qp3_o = qp3;
  assign qp4_o = qp4;
  assign qp5_o = qp5;
  assign qp6_o = qp6;
  assign qp7_o = qp7;
endmodule
