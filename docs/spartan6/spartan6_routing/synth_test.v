// Behavioural test design for synth.py: arithmetic, wide multiplexers and every
// kind of storage element, written without instantiating any primitive.
`timescale 1ns / 1ps

module synth_test (
  input clk,
  input [11:0] a,
  input [11:0] b,
  input [15:0] m,
  input [3:0] sel,
  input ci,
  input ce0,
  input rs0,
  input rs1,
  output [12:0] sum,
  output [11:0] diff,
  output ge,
  output lt_signed,
  output [6:0] plus_const,
  output mux16,
  output reg mux8_q,
  output reg [19:0] count,
  output reg [7:0] acc,
  output reg [3:0] q_sync,
  output reg [3:0] q_set,
  output reg [3:0] q_async,
  output reg [3:0] q_preset,
  output reg [3:0] q_fall,
  output reg q_ones,
  output reg q_latch
);
  assign sum = a + b + ci;
  assign diff = a - b;
  assign ge = a >= b;
  assign lt_signed = $signed(a[7:0]) < $signed(b[7:0]);
  assign plus_const = a[6:0] + 7'd5;
  assign mux16 = m[sel];

  initial begin
    mux8_q = 0;
    count = 0;
    acc = 0;
    q_sync = 0;
    q_set = 4'hf;
    q_async = 0;
    q_preset = 4'hf;
    q_fall = 4'h5;
    q_ones = 1;
  end

  always @(posedge clk) mux8_q <= m[{1'b0, sel[2:0]}] ^ ci;

  always @(posedge clk)
    if (rs0) count <= 0;
    else if (ce0) count <= count + 20'd52429;

  always @(posedge clk)
    if (rs1) acc <= 0;
    else acc <= acc + a[7:0];

  always @(posedge clk)
    if (rs0) q_sync <= 0;
    else if (ce0) q_sync <= a[3:0] ^ b[3:0];

  always @(posedge clk)
    if (rs1) q_set <= 4'hf;
    else q_set <= a[7:4];

  always @(posedge clk or posedge rs0)
    if (rs0) q_async <= 0;
    else if (ce0) q_async <= b[3:0];

  always @(posedge clk or posedge rs1)
    if (rs1) q_preset <= 4'hf;
    else q_preset <= b[7:4];

  always @(negedge clk) q_fall <= a[11:8] & b[11:8];

  always @(posedge clk) q_ones <= q_ones ^ ci;

  always @*
    if (clk) q_latch = m[0];
endmodule
