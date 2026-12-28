// check model of bram_no_change.eblif, written by make_hard_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_bram_no_change(input clk, input aad0, input aad1, input aad2, input aad3, input atop, input aen, input awe0, input ad0, input ad1, input ad2, input ad3, input ad4, input ad5, input ad6, input ad7, input ap0, input rsa, input bad0, input bad1, input bad2, input bad3, input btop, input ben, input bwe0, input bd0, input bd1, input bd2, input bd3, input bd4, input bd5, input bd6, input bd7, input bp0, input rsb, output aq0_o, output aq1_o, output aq2_o, output aq3_o, output aq4_o, output aq5_o, output aq6_o, output aq7_o, output aqp0_o, output bq0_o, output bq1_o, output bq2_o, output bq3_o, output bq4_o, output bq5_o, output bq6_o, output bq7_o, output bqp0_o);
  reg [8:0] store [0:31];
  integer i;
  initial for (i = 0; i < 32; i = i + 1) store[i] = 0;
  wire aw0;
  wire bw0;
  assign bw0 = bwe0 & btop;
  assign aw0 = awe0 & !atop;
  wire [4:0] at_a = {atop, {aad3, aad2, aad1, aad0}};
  wire [8:0] wd_a = {ap0, ad7, ad6, ad5, ad4, ad3, ad2, ad1, ad0};
  wire [8:0] old_a = store[at_a];
  wire [8:0] new_a = {(aw0 ? ap0 : old_a[8]), (aw0 ? wd_a[7:0] : old_a[7:0])};
  reg [8:0] out_a = 0, late_a = 0;
  always @(posedge clk) if (aen) begin
    if (aw0) store[at_a] <= new_a;
    if (rsa) out_a <= 0; else if (!(aw0)) out_a <= old_a;
  end
  wire [8:0] seen_a = out_a;
  wire aq0 = seen_a[0];
  wire aq1 = seen_a[1];
  wire aq2 = seen_a[2];
  wire aq3 = seen_a[3];
  wire aq4 = seen_a[4];
  wire aq5 = seen_a[5];
  wire aq6 = seen_a[6];
  wire aq7 = seen_a[7];
  wire aqp0 = seen_a[8];
  wire [4:0] at_b = {btop, {bad3, bad2, bad1, bad0}};
  wire [8:0] wd_b = {bp0, bd7, bd6, bd5, bd4, bd3, bd2, bd1, bd0};
  wire [8:0] old_b = store[at_b];
  wire [8:0] new_b = {(bw0 ? bp0 : old_b[8]), (bw0 ? wd_b[7:0] : old_b[7:0])};
  reg [8:0] out_b = 0, late_b = 0;
  always @(posedge clk) if (ben) begin
    if (bw0) store[at_b] <= new_b;
    if (rsb) out_b <= 0; else if (!(bw0)) out_b <= old_b;
  end
  wire [8:0] seen_b = out_b;
  wire bq0 = seen_b[0];
  wire bq1 = seen_b[1];
  wire bq2 = seen_b[2];
  wire bq3 = seen_b[3];
  wire bq4 = seen_b[4];
  wire bq5 = seen_b[5];
  wire bq6 = seen_b[6];
  wire bq7 = seen_b[7];
  wire bqp0 = seen_b[8];
  assign aq0_o = aq0;
  assign aq1_o = aq1;
  assign aq2_o = aq2;
  assign aq3_o = aq3;
  assign aq4_o = aq4;
  assign aq5_o = aq5;
  assign aq6_o = aq6;
  assign aq7_o = aq7;
  assign aqp0_o = aqp0;
  assign bq0_o = bq0;
  assign bq1_o = bq1;
  assign bq2_o = bq2;
  assign bq3_o = bq3;
  assign bq4_o = bq4;
  assign bq5_o = bq5;
  assign bq6_o = bq6;
  assign bq7_o = bq7;
  assign bqp0_o = bqp0;
endmodule
