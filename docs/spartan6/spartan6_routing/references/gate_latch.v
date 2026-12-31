// what gate_latch.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_gate_latch(input clk, input d0, input d1, input rs0, input rs1, output q0_o, output q1_o, output r0_o);
  wire q0 = d0 & !rs0;
  wire q1 = d1 | rs1;
  assign q0_o = q0;
  assign q1_o = q1;
  reg r0 = 0;
  initial #2 r0 = 0;
  always @(posedge clk) r0 <= q0;
  assign r0_o = r0;
endmodule
