// what lutram.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_lutram(input clk, input a0, input a1, input a2, input a3, input a4, input a5, input w0, input w1, input w2, input w3, input w4, input w5, input d0, input d1, input we, output q0_o, output q1_o, output p0_o, output p1_o, output r0_o);
  wire [5:0] a = {a5, a4, a3, a2, a1, a0}, w = {w5, w4, w3, w2, w1, w0};
  reg [1:0] full [0:63];
  reg [1:0] half [0:31];
  integer i;
  initial begin
    for (i = 0; i < 64; i = i + 1) full[i] = 0;
    for (i = 0; i < 32; i = i + 1) half[i] = 0;
  end
  always @(posedge clk) if (we) begin full[w] <= {d1, d0}; half[w[4:0]] <= {d1, d0}; end
  reg [1:0] q, p;
  always @(posedge clk or a or w) begin #0.01; q = full[a]; p = half[a[4:0]]; end
  assign q0_o = q[0];
  assign q1_o = q[1];
  assign p0_o = p[0];
  assign p1_o = p[1];
  reg r0 = 0;
  initial #2 r0 = 0;
  always @(posedge clk) r0 <= full[a][0];
  assign r0_o = r0;
endmodule
