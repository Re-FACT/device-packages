// what srl.blif means
`default_nettype wire
`timescale 1ns/1ps
module ref_srl(input clk, input a0, input a1, input a2, input a3, input a4, input d0, input d1, input ce, output t0_o, output t1_o, output last_o, output u0_o, output u1_o, output r0_o);
  wire [4:0] a = {a4, a3, a2, a1, a0};
  reg [63:0] long = 0;
  reg [15:0] u = 0, v = 0;
  always @(posedge clk) if (ce) begin
    long <= {long[62:0], d0};
    u <= {u[14:0], d0};
    v <= {v[14:0], d1};
  end
  assign t0_o = long[{1'b0, a}];
  assign t1_o = long[{1'b1, a}];
  assign last_o = long[63];
  assign u0_o = u[a[3:0]];
  assign u1_o = v[a[3:0]];
  reg r0 = 0;
  initial #2 r0 = 0;
  always @(posedge clk) r0 <= long[{1'b1, a}];
  assign r0_o = r0;
endmodule
