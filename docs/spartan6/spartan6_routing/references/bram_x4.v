// check model of bram_x4.eblif, written by make_hard_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_bram_x4(input clk, input aad0, input aad1, input aad2, input aad3, input atop, input aen, input awe0, input ad0, input ad1, input ad2, input ad3, input bad0, input bad1, input bad2, input bad3, input btop, input ben, input bwe0, input bd0, input bd1, input bd2, input bd3, output aq0_o, output aq1_o, output aq2_o, output aq3_o, output bq0_o, output bq1_o, output bq2_o, output bq3_o);
  reg [3:0] store [0:31];
  integer i;
  initial for (i = 0; i < 32; i = i + 1) store[i] = 0;
  wire aw0;
  wire bw0;
  assign bw0 = bwe0 & btop;
  assign aw0 = awe0 & !atop;
  wire [4:0] at_a = {atop, {aad3, aad2, aad1, aad0}};
  wire [3:0] wd_a = {ad3, ad2, ad1, ad0};
  wire [3:0] old_a = store[at_a];
  wire [3:0] new_a = {(aw0 ? wd_a[3:0] : old_a[3:0])};
  reg [3:0] out_a = 0, late_a = 0;
  always @(posedge clk) if (aen) begin
    if (aw0) store[at_a] <= new_a;
    out_a <= new_a;
  end
  wire [3:0] seen_a = out_a;
  wire aq0 = seen_a[0];
  wire aq1 = seen_a[1];
  wire aq2 = seen_a[2];
  wire aq3 = seen_a[3];
  wire [4:0] at_b = {btop, {bad3, bad2, bad1, bad0}};
  wire [3:0] wd_b = {bd3, bd2, bd1, bd0};
  wire [3:0] old_b = store[at_b];
  wire [3:0] new_b = {(bw0 ? wd_b[3:0] : old_b[3:0])};
  reg [3:0] out_b = 0, late_b = 0;
  always @(posedge clk) if (ben) begin
    if (bw0) store[at_b] <= new_b;
    out_b <= new_b;
  end
  wire [3:0] seen_b = out_b;
  wire bq0 = seen_b[0];
  wire bq1 = seen_b[1];
  wire bq2 = seen_b[2];
  wire bq3 = seen_b[3];
  assign aq0_o = aq0;
  assign aq1_o = aq1;
  assign aq2_o = aq2;
  assign aq3_o = aq3;
  assign bq0_o = bq0;
  assign bq1_o = bq1;
  assign bq2_o = bq2;
  assign bq3_o = bq3;
endmodule
