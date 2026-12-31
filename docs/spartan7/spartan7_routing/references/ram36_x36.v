// check model of ram36_x36.eblif, written by make_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_ram36_x36(input clk, input aad0, input aad1, input aad2, input aad3, input atop, input aen, input awe0, input awe1, input awe2, input awe3, input ad0, input ad1, input ad2, input ad3, input ad4, input ad5, input ad6, input ad7, input ad8, input ad9, input ad10, input ad11, input ad12, input ad13, input ad14, input ad15, input ad16, input ad17, input ad18, input ad19, input ad20, input ad21, input ad22, input ad23, input ad24, input ad25, input ad26, input ad27, input ad28, input ad29, input ad30, input ad31, input ap0, input ap1, input ap2, input ap3, input rsa, input bad0, input bad1, input bad2, input bad3, input btop, input ben, input bwe0, input bwe1, input bwe2, input bwe3, input bd0, input bd1, input bd2, input bd3, input bd4, input bd5, input bd6, input bd7, input bd8, input bd9, input bd10, input bd11, input bd12, input bd13, input bd14, input bd15, input bd16, input bd17, input bd18, input bd19, input bd20, input bd21, input bd22, input bd23, input bd24, input bd25, input bd26, input bd27, input bd28, input bd29, input bd30, input bd31, input bp0, input bp1, input bp2, input bp3, input rsb, output aq0_o, output aq1_o, output aq2_o, output aq3_o, output aq4_o, output aq5_o, output aq6_o, output aq7_o, output aq8_o, output aq9_o, output aq10_o, output aq11_o, output aq12_o, output aq13_o, output aq14_o, output aq15_o, output aq16_o, output aq17_o, output aq18_o, output aq19_o, output aq20_o, output aq21_o, output aq22_o, output aq23_o, output aq24_o, output aq25_o, output aq26_o, output aq27_o, output aq28_o, output aq29_o, output aq30_o, output aq31_o, output aqp0_o, output aqp1_o, output aqp2_o, output aqp3_o, output bq0_o, output bq1_o, output bq2_o, output bq3_o, output bq4_o, output bq5_o, output bq6_o, output bq7_o, output bq8_o, output bq9_o, output bq10_o, output bq11_o, output bq12_o, output bq13_o, output bq14_o, output bq15_o, output bq16_o, output bq17_o, output bq18_o, output bq19_o, output bq20_o, output bq21_o, output bq22_o, output bq23_o, output bq24_o, output bq25_o, output bq26_o, output bq27_o, output bq28_o, output bq29_o, output bq30_o, output bq31_o, output bqp0_o, output bqp1_o, output bqp2_o, output bqp3_o);
  reg [35:0] store [0:31];
  integer i;
  initial for (i = 0; i < 32; i = i + 1) store[i] = 0;
  wire aw0 = awe0 & !atop;
  wire aw1 = awe1 & !atop;
  wire aw2 = awe2 & !atop;
  wire aw3 = awe3 & !atop;
  wire [4:0] at_a = {atop, {aad3, aad2, aad1, aad0}};
  wire [35:0] wd_a = {ap3, ap2, ap1, ap0, ad31, ad30, ad29, ad28, ad27, ad26, ad25, ad24, ad23, ad22, ad21, ad20, ad19, ad18, ad17, ad16, ad15, ad14, ad13, ad12, ad11, ad10, ad9, ad8, ad7, ad6, ad5, ad4, ad3, ad2, ad1, ad0};
  reg [35:0] new_a, out_a = 0, late_a = 0;
  always @(*) begin
    new_a = store[at_a];
    if (aw0) begin new_a[7:0] = wd_a[7:0]; new_a[32] = wd_a[32]; end
    if (aw1) begin new_a[15:8] = wd_a[15:8]; new_a[33] = wd_a[33]; end
    if (aw2) begin new_a[23:16] = wd_a[23:16]; new_a[34] = wd_a[34]; end
    if (aw3) begin new_a[31:24] = wd_a[31:24]; new_a[35] = wd_a[35]; end
  end
  always @(posedge clk) if (aen) begin
    if (aw0 | aw1 | aw2 | aw3) store[at_a] <= new_a;
    if (rsa) out_a <= 0; else out_a <= new_a;
  end
  wire aq0 = out_a[0];
  wire aq1 = out_a[1];
  wire aq2 = out_a[2];
  wire aq3 = out_a[3];
  wire aq4 = out_a[4];
  wire aq5 = out_a[5];
  wire aq6 = out_a[6];
  wire aq7 = out_a[7];
  wire aq8 = out_a[8];
  wire aq9 = out_a[9];
  wire aq10 = out_a[10];
  wire aq11 = out_a[11];
  wire aq12 = out_a[12];
  wire aq13 = out_a[13];
  wire aq14 = out_a[14];
  wire aq15 = out_a[15];
  wire aq16 = out_a[16];
  wire aq17 = out_a[17];
  wire aq18 = out_a[18];
  wire aq19 = out_a[19];
  wire aq20 = out_a[20];
  wire aq21 = out_a[21];
  wire aq22 = out_a[22];
  wire aq23 = out_a[23];
  wire aq24 = out_a[24];
  wire aq25 = out_a[25];
  wire aq26 = out_a[26];
  wire aq27 = out_a[27];
  wire aq28 = out_a[28];
  wire aq29 = out_a[29];
  wire aq30 = out_a[30];
  wire aq31 = out_a[31];
  wire aqp0 = out_a[32];
  wire aqp1 = out_a[33];
  wire aqp2 = out_a[34];
  wire aqp3 = out_a[35];
  wire bw0 = bwe0 & btop;
  wire bw1 = bwe1 & btop;
  wire bw2 = bwe2 & btop;
  wire bw3 = bwe3 & btop;
  wire [4:0] at_b = {btop, {bad3, bad2, bad1, bad0}};
  wire [35:0] wd_b = {bp3, bp2, bp1, bp0, bd31, bd30, bd29, bd28, bd27, bd26, bd25, bd24, bd23, bd22, bd21, bd20, bd19, bd18, bd17, bd16, bd15, bd14, bd13, bd12, bd11, bd10, bd9, bd8, bd7, bd6, bd5, bd4, bd3, bd2, bd1, bd0};
  reg [35:0] new_b, out_b = 0, late_b = 0;
  always @(*) begin
    new_b = store[at_b];
    if (bw0) begin new_b[7:0] = wd_b[7:0]; new_b[32] = wd_b[32]; end
    if (bw1) begin new_b[15:8] = wd_b[15:8]; new_b[33] = wd_b[33]; end
    if (bw2) begin new_b[23:16] = wd_b[23:16]; new_b[34] = wd_b[34]; end
    if (bw3) begin new_b[31:24] = wd_b[31:24]; new_b[35] = wd_b[35]; end
  end
  always @(posedge clk) if (ben) begin
    if (bw0 | bw1 | bw2 | bw3) store[at_b] <= new_b;
    if (rsb) out_b <= 0; else out_b <= new_b;
  end
  wire bq0 = out_b[0];
  wire bq1 = out_b[1];
  wire bq2 = out_b[2];
  wire bq3 = out_b[3];
  wire bq4 = out_b[4];
  wire bq5 = out_b[5];
  wire bq6 = out_b[6];
  wire bq7 = out_b[7];
  wire bq8 = out_b[8];
  wire bq9 = out_b[9];
  wire bq10 = out_b[10];
  wire bq11 = out_b[11];
  wire bq12 = out_b[12];
  wire bq13 = out_b[13];
  wire bq14 = out_b[14];
  wire bq15 = out_b[15];
  wire bq16 = out_b[16];
  wire bq17 = out_b[17];
  wire bq18 = out_b[18];
  wire bq19 = out_b[19];
  wire bq20 = out_b[20];
  wire bq21 = out_b[21];
  wire bq22 = out_b[22];
  wire bq23 = out_b[23];
  wire bq24 = out_b[24];
  wire bq25 = out_b[25];
  wire bq26 = out_b[26];
  wire bq27 = out_b[27];
  wire bq28 = out_b[28];
  wire bq29 = out_b[29];
  wire bq30 = out_b[30];
  wire bq31 = out_b[31];
  wire bqp0 = out_b[32];
  wire bqp1 = out_b[33];
  wire bqp2 = out_b[34];
  wire bqp3 = out_b[35];
  assign aq0_o = aq0;
  assign aq1_o = aq1;
  assign aq2_o = aq2;
  assign aq3_o = aq3;
  assign aq4_o = aq4;
  assign aq5_o = aq5;
  assign aq6_o = aq6;
  assign aq7_o = aq7;
  assign aq8_o = aq8;
  assign aq9_o = aq9;
  assign aq10_o = aq10;
  assign aq11_o = aq11;
  assign aq12_o = aq12;
  assign aq13_o = aq13;
  assign aq14_o = aq14;
  assign aq15_o = aq15;
  assign aq16_o = aq16;
  assign aq17_o = aq17;
  assign aq18_o = aq18;
  assign aq19_o = aq19;
  assign aq20_o = aq20;
  assign aq21_o = aq21;
  assign aq22_o = aq22;
  assign aq23_o = aq23;
  assign aq24_o = aq24;
  assign aq25_o = aq25;
  assign aq26_o = aq26;
  assign aq27_o = aq27;
  assign aq28_o = aq28;
  assign aq29_o = aq29;
  assign aq30_o = aq30;
  assign aq31_o = aq31;
  assign aqp0_o = aqp0;
  assign aqp1_o = aqp1;
  assign aqp2_o = aqp2;
  assign aqp3_o = aqp3;
  assign bq0_o = bq0;
  assign bq1_o = bq1;
  assign bq2_o = bq2;
  assign bq3_o = bq3;
  assign bq4_o = bq4;
  assign bq5_o = bq5;
  assign bq6_o = bq6;
  assign bq7_o = bq7;
  assign bq8_o = bq8;
  assign bq9_o = bq9;
  assign bq10_o = bq10;
  assign bq11_o = bq11;
  assign bq12_o = bq12;
  assign bq13_o = bq13;
  assign bq14_o = bq14;
  assign bq15_o = bq15;
  assign bq16_o = bq16;
  assign bq17_o = bq17;
  assign bq18_o = bq18;
  assign bq19_o = bq19;
  assign bq20_o = bq20;
  assign bq21_o = bq21;
  assign bq22_o = bq22;
  assign bq23_o = bq23;
  assign bq24_o = bq24;
  assign bq25_o = bq25;
  assign bq26_o = bq26;
  assign bq27_o = bq27;
  assign bq28_o = bq28;
  assign bq29_o = bq29;
  assign bq30_o = bq30;
  assign bq31_o = bq31;
  assign bqp0_o = bqp0;
  assign bqp1_o = bqp1;
  assign bqp2_o = bqp2;
  assign bqp3_o = bqp3;
endmodule
