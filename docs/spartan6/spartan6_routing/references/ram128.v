// what ram128.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_ram128(input clk, input a0, input a1, input a2, input a3, input a4, input a5, input a6, input d0, input d1, input we, output q0_o, output q1_o, output r0_o);
  wire [6:0] a = {a6, a5, a4, a3, a2, a1, a0};
  integer i;
  reg m0 [0:127];
  reg m1 [0:127];
  initial for (i = 0; i < 128; i = i + 1) begin m0[i] = 0; m1[i] = 0; end
  always @(posedge clk) if (we) begin m0[a] <= d0; m1[a] <= d1; end
  reg [1:0] q;
  always @(posedge clk or a) begin #0.01; q = {m1[a], m0[a]}; end
  assign q0_o = q[0];
  assign q1_o = q[1];
  reg r0 = 0;
  initial #2 r0 = 0;
  always @(posedge clk) r0 <= m0[a];
  assign r0_o = r0;
endmodule
