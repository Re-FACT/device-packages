// what ram256.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_ram256(input clk, input a0, input a1, input a2, input a3, input a4, input a5, input a6, input a7, input d0, input we, output q0_o, output r0_o);
  wire [7:0] a = {a7, a6, a5, a4, a3, a2, a1, a0};
  integer i;
  reg m0 [0:255];
  initial for (i = 0; i < 256; i = i + 1) begin m0[i] = 0; end
  always @(posedge clk) if (we) begin m0[a] <= d0; end
  reg [0:0] q;
  always @(posedge clk or a) begin #0.01; q = {m0[a]}; end
  assign q0_o = q[0];
  reg r0 = 0;
  initial #2 r0 = 0;
  always @(posedge clk) r0 <= m0[a];
  assign r0_o = r0;
endmodule
