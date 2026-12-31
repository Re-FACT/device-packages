// check model of ram_no_change.eblif, written by make_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_ram_no_change(input clk, input aad0, input aad1, input aad2, input aad3, input atop, input aen, input awe0, input awe1, input ad0, input ad1, input ad2, input ad3, input ad4, input ad5, input ad6, input ad7, input ad8, input ad9, input ad10, input ad11, input ad12, input ad13, input ad14, input ad15, input ap0, input ap1, input rsa, input bad0, input bad1, input bad2, input bad3, input btop, input ben, input bwe0, input bwe1, input bd0, input bd1, input bd2, input bd3, input bd4, input bd5, input bd6, input bd7, input bd8, input bd9, input bd10, input bd11, input bd12, input bd13, input bd14, input bd15, input bp0, input bp1, input rsb, output aq0_o, output aq1_o, output aq2_o, output aq3_o, output aq4_o, output aq5_o, output aq6_o, output aq7_o, output aq8_o, output aq9_o, output aq10_o, output aq11_o, output aq12_o, output aq13_o, output aq14_o, output aq15_o, output aqp0_o, output aqp1_o, output bq0_o, output bq1_o, output bq2_o, output bq3_o, output bq4_o, output bq5_o, output bq6_o, output bq7_o, output bq8_o, output bq9_o, output bq10_o, output bq11_o, output bq12_o, output bq13_o, output bq14_o, output bq15_o, output bqp0_o, output bqp1_o);
  reg [17:0] store [0:31];
  integer i;
  initial for (i = 0; i < 32; i = i + 1) store[i] = 0;
  wire aw0 = awe0 & !atop;
  wire aw1 = awe1 & !atop;
  wire [4:0] at_a = {atop, {aad3, aad2, aad1, aad0}};
  wire [17:0] wd_a = {ap1, ap0, ad15, ad14, ad13, ad12, ad11, ad10, ad9, ad8, ad7, ad6, ad5, ad4, ad3, ad2, ad1, ad0};
  reg [17:0] new_a, out_a = 0, late_a = 0;
  always @(*) begin
    new_a = store[at_a];
    if (aw0) begin new_a[7:0] = wd_a[7:0]; new_a[16] = wd_a[16]; end
    if (aw1) begin new_a[15:8] = wd_a[15:8]; new_a[17] = wd_a[17]; end
  end
  always @(posedge clk) if (aen) begin
    if (aw0 | aw1) store[at_a] <= new_a;
    if (rsa) out_a <= 0; else if (!(aw0 | aw1)) out_a <= new_a;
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
  wire aqp0 = out_a[16];
  wire aqp1 = out_a[17];
  wire bw0 = bwe0 & btop;
  wire bw1 = bwe1 & btop;
  wire [4:0] at_b = {btop, {bad3, bad2, bad1, bad0}};
  wire [17:0] wd_b = {bp1, bp0, bd15, bd14, bd13, bd12, bd11, bd10, bd9, bd8, bd7, bd6, bd5, bd4, bd3, bd2, bd1, bd0};
  reg [17:0] new_b, out_b = 0, late_b = 0;
  always @(*) begin
    new_b = store[at_b];
    if (bw0) begin new_b[7:0] = wd_b[7:0]; new_b[16] = wd_b[16]; end
    if (bw1) begin new_b[15:8] = wd_b[15:8]; new_b[17] = wd_b[17]; end
  end
  always @(posedge clk) if (ben) begin
    if (bw0 | bw1) store[at_b] <= new_b;
    if (rsb) out_b <= 0; else if (!(bw0 | bw1)) out_b <= new_b;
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
  wire bqp0 = out_b[16];
  wire bqp1 = out_b[17];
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
  assign aqp0_o = aqp0;
  assign aqp1_o = aqp1;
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
  assign bqp0_o = bqp0;
  assign bqp1_o = bqp1;
endmodule
