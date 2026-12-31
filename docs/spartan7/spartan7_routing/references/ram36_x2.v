// check model of ram36_x2.eblif, written by make_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_ram36_x2(input clk, input aad0, input aad1, input aad2, input aad3, input atop, input aen, input awe0, input ad0, input ad1, input rsa, input bad0, input bad1, input bad2, input bad3, input btop, input ben, input bwe0, input bd0, input bd1, input rsb, output aq0_o, output aq1_o, output bq0_o, output bq1_o);
  reg [1:0] store [0:31];
  integer i;
  initial for (i = 0; i < 32; i = i + 1) store[i] = 0;
  wire aw0 = awe0 & !atop;
  wire [4:0] at_a = {atop, {aad3, aad2, aad1, aad0}};
  wire [1:0] wd_a = {ad1, ad0};
  reg [1:0] new_a, out_a = 0, late_a = 0;
  always @(*) begin
    new_a = store[at_a];
    if (aw0) begin new_a[1:0] = wd_a[1:0]; end
  end
  always @(posedge clk) if (aen) begin
    if (aw0) store[at_a] <= new_a;
    if (rsa) out_a <= 0; else out_a <= new_a;
  end
  wire aq0 = out_a[0];
  wire aq1 = out_a[1];
  wire bw0 = bwe0 & btop;
  wire [4:0] at_b = {btop, {bad3, bad2, bad1, bad0}};
  wire [1:0] wd_b = {bd1, bd0};
  reg [1:0] new_b, out_b = 0, late_b = 0;
  always @(*) begin
    new_b = store[at_b];
    if (bw0) begin new_b[1:0] = wd_b[1:0]; end
  end
  always @(posedge clk) if (ben) begin
    if (bw0) store[at_b] <= new_b;
    if (rsb) out_b <= 0; else out_b <= new_b;
  end
  wire bq0 = out_b[0];
  wire bq1 = out_b[1];
  assign aq0_o = aq0;
  assign aq1_o = aq1;
  assign bq0_o = bq0;
  assign bq1_o = bq1;
endmodule
