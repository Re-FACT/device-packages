// check model of bram_split.eblif, written by make_hard_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_bram_split(input clk, input a0, input a1, input a2, input b0, input b1, input b2, input we, input d0, input d1, input d2, input d3, input d4, input d5, input d6, input d7, input p, input c0, input c1, input c2, input we20, input we21, input e0, input e1, input e2, input e3, input e4, input e5, input e6, input e7, input e8, input e9, input e10, input e11, input e12, input e13, input e14, input e15, output q0_o, output q1_o, output q2_o, output q3_o, output q4_o, output q5_o, output q6_o, output q7_o, output q8_o, output r0_o, output r1_o, output r2_o, output r3_o, output r4_o, output r5_o, output r6_o, output r7_o, output r8_o, output r9_o, output r10_o, output r11_o, output r12_o, output r13_o, output r14_o, output r15_o);
  reg [8:0] one [0:7];
  reg [15:0] two [0:7];
  reg [8:0] x = 0;
  reg [15:0] y = 0;
  integer i;
  initial for (i = 0; i < 8; i = i + 1) begin one[i] = 0; two[i] = 0; end
  always @(posedge clk) begin
    x <= one[{b2, b1, b0}];
    if (we) one[{a2, a1, a0}] <= {p, {d7, d6, d5, d4, d3, d2, d1, d0}};
    y <= two[{c2, c1, c0}];
    if (we20) two[{c2, c1, c0}][7:0] <= {e7, e6, e5, e4, e3, e2, e1, e0};
    if (we21) two[{c2, c1, c0}][15:8] <= {e15, e14, e13, e12, e11, e10, e9, e8};
  end
  wire q0 = x[0];
  wire q1 = x[1];
  wire q2 = x[2];
  wire q3 = x[3];
  wire q4 = x[4];
  wire q5 = x[5];
  wire q6 = x[6];
  wire q7 = x[7];
  wire q8 = x[8];
  wire r0 = y[0];
  wire r1 = y[1];
  wire r2 = y[2];
  wire r3 = y[3];
  wire r4 = y[4];
  wire r5 = y[5];
  wire r6 = y[6];
  wire r7 = y[7];
  wire r8 = y[8];
  wire r9 = y[9];
  wire r10 = y[10];
  wire r11 = y[11];
  wire r12 = y[12];
  wire r13 = y[13];
  wire r14 = y[14];
  wire r15 = y[15];
  assign q0_o = q0;
  assign q1_o = q1;
  assign q2_o = q2;
  assign q3_o = q3;
  assign q4_o = q4;
  assign q5_o = q5;
  assign q6_o = q6;
  assign q7_o = q7;
  assign q8_o = q8;
  assign r0_o = r0;
  assign r1_o = r1;
  assign r2_o = r2;
  assign r3_o = r3;
  assign r4_o = r4;
  assign r5_o = r5;
  assign r6_o = r6;
  assign r7_o = r7;
  assign r8_o = r8;
  assign r9_o = r9;
  assign r10_o = r10;
  assign r11_o = r11;
  assign r12_o = r12;
  assign r13_o = r13;
  assign r14_o = r14;
  assign r15_o = r15;
endmodule
