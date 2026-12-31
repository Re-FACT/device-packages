// Self-checking test of s6_lut6 against behavioural memories and shift registers:
//   iverilog -g2012 -o tb.vvp tb_s6_lut6.v s6_lut6.v && vvp tb.vvp
`timescale 1ns / 1ps

module tb_s6_lut6;
  localparam [63:0] INIT = 64'h9e3779b97f4a7c15;

  reg clk = 0, we = 0, gsr = 0, di1 = 0, di2 = 0;
  reg [7:0] a = 0, wa = 0;   // bits 6 and 7 are A7/A8 and WA7/WA8
  integer i, k, errors = 0;
  always #10 clk = !clk;

  // plain LUT, 64 x 1, 32 x 2, 64 x 1 written on the falling edge
  wire lut_o6, lut_o5, r64_o6, r32_o6, r32_o5, neg_o6;
  s6_lut6 u_lut (.a(a[5:0]), .wa(wa[5:0]), .wa7(wa[6]), .wa8(wa[7]), .di1(di1), .di2(di2), .we(we),
                 .wclk(clk), .gsr(gsr), .o6(lut_o6), .o5(lut_o5), .init(INIT), .mode(8'b00000000));
  s6_lut6 u_r64 (.a(a[5:0]), .wa(wa[5:0]), .wa7(wa[6]), .wa8(wa[7]), .di1(di1), .di2(di2), .we(we),
                 .wclk(clk), .gsr(gsr), .o6(r64_o6), .o5(), .init(INIT), .mode(8'b10000000));
  s6_lut6 u_r32 (.a(a[5:0]), .wa(wa[5:0]), .wa7(wa[6]), .wa8(wa[7]), .di1(di1), .di2(di2), .we(we),
                 .wclk(clk), .gsr(gsr), .o6(r32_o6), .o5(r32_o5), .init(INIT), .mode(8'b11000000));
  s6_lut6 u_neg (.a(a[5:0]), .wa(wa[5:0]), .wa7(wa[6]), .wa8(wa[7]), .di1(di1), .di2(di2), .we(we),
                 .wclk(clk), .gsr(gsr), .o6(neg_o6), .o5(), .init(INIT), .mode(8'b10100000));

  // 128 x 1 (two LUTs and an F7 mux) and 256 x 1 (four, with F7 and F8)
  wire [1:0] q128;
  wire [3:0] q256;
  genvar n;
  generate
    for (n = 0; n < 2; n = n + 1) begin : d128
      s6_lut6 u (.a(a[5:0]), .wa(wa[5:0]), .wa7(wa[6]), .wa8(wa[7]), .di1(di1), .di2(di2), .we(we),
                 .wclk(clk), .gsr(gsr), .o6(q128[n]), .o5(), .init(INIT),
                 .mode({3'b100, 1'b1, n[0], 2'b00, 1'b0}));
    end
    for (n = 0; n < 4; n = n + 1) begin : d256
      s6_lut6 u (.a(a[5:0]), .wa(wa[5:0]), .wa7(wa[6]), .wa8(wa[7]), .di1(di1), .di2(di2), .we(we),
                 .wclk(clk), .gsr(gsr), .o6(q256[n]), .o5(), .init(INIT),
                 .mode({3'b100, 1'b1, n[0], 1'b1, n[1], 1'b0}));
    end
  endgenerate
  wire r128_o = q128[a[6]];
  wire r256_o = q256[a[7:6]];

  // SRL32, two SRL16, SRL32 on the falling edge
  wire s32_o6, s32_q31, s16_o6, s16_o5, sneg_o6;
  s6_lut6 u_s32 (.a(a[5:0]), .wa(wa[5:0]), .wa7(wa[6]), .wa8(wa[7]), .di1(di1), .di2(di2), .we(we),
                 .wclk(clk), .gsr(gsr), .o6(s32_o6), .o5(), .mc31(s32_q31), .init(INIT), .mode(8'b00000001));
  s6_lut6 u_s16 (.a(a[5:0]), .wa(wa[5:0]), .wa7(wa[6]), .wa8(wa[7]), .di1(di1), .di2(di2), .we(we),
                 .wclk(clk), .gsr(gsr), .o6(s16_o6), .o5(s16_o5), .mc31(), .init(INIT), .mode(8'b01000001));
  s6_lut6 u_sneg (.a(a[5:0]), .wa(wa[5:0]), .wa7(wa[6]), .wa8(wa[7]), .di1(di1), .di2(di2), .we(we),
                 .wclk(clk), .gsr(gsr), .o6(sneg_o6), .o5(), .mc31(), .init(INIT), .mode(8'b00100001));

  // SRL128: four LUTs chained through mc31, read through the F7 and F8 muxes
  wire [3:0] q_srl;
  wire [4:0] chain;
  assign chain[0] = di1;
  generate
    for (n = 0; n < 4; n = n + 1) begin : srl128
      s6_lut6 u (.a(a[5:0]), .wa(wa[5:0]), .wa7(wa[6]), .wa8(wa[7]), .di1(chain[n]), .di2(di2), .we(we),
                 .wclk(clk), .gsr(gsr), .o6(q_srl[n]), .o5(), .mc31(chain[n+1]), .init(INIT),
                 .mode(8'b00000001));
    end
  endgenerate
  wire s128_o = q_srl[a[6:5]];

  // references
  reg [31:0] r32 = INIT[31:0], rneg = INIT[31:0];
  reg [15:0] rlo = INIT[15:0], rhi = INIT[47:32];
  reg [127:0] r128 = {4{INIT[31:0]}};
  always @(posedge clk) if (we) begin
    r32 <= {r32[30:0], di1};
    rlo <= {rlo[14:0], di1};
    rhi <= {rhi[14:0], di2};
    r128 <= {r128[126:0], di1};
  end
  always @(negedge clk) if (we) rneg <= {rneg[30:0], di1};

  reg m64 [0:63], mneg [0:63], mlo [0:31], mhi [0:31], m128 [0:127], m256 [0:255];
  always @(posedge clk) if (we) begin
    m64[wa[5:0]] <= di1;
    mlo[wa[4:0]] <= di1;
    mhi[wa[4:0]] <= di2;
    m128[wa[6:0]] <= di1;
    m256[wa] <= di1;
  end
  always @(negedge clk) if (we) mneg[wa[5:0]] <= di1;

  task compare(input got, input expected, input [8*6:1] name);
    if (got !== expected) begin
      errors = errors + 1;
      if (errors < 10) $display("MISMATCH %0s at %0t: %b, expected %b", name, $time, got, expected);
    end
  endtask

  task check;
    begin
      compare(lut_o6, INIT[a[5:0]], "lut o6");
      compare(lut_o5, INIT[a[4:0]], "lut o5");
      compare(r64_o6, m64[a[5:0]], "64x1");
      compare(neg_o6, mneg[a[5:0]], "neg");
      compare(r32_o6, a[5] ? mhi[a[4:0]] : mlo[a[4:0]], "32 o6");
      compare(r32_o5, mlo[a[4:0]], "32 o5");
      compare(r128_o, m128[a[6:0]], "128x1");
      compare(r256_o, m256[a], "256x1");
      compare(s32_o6, r32[a[4:0]], "srl32");
      compare(s32_q31, r32[31], "q31");
      compare(s16_o5, rlo[a[3:0]], "srl16a");
      compare(s16_o6, rhi[a[3:0]], "srl16b");
      compare(sneg_o6, rneg[a[4:0]], "srlneg");
      compare(s128_o, r128[a[6:0]], "srl128");
    end
  endtask

  initial begin
    for (k = 0; k < 256; k = k + 1) begin
      m256[k] = INIT[k % 64];
      if (k < 128) m128[k] = INIT[k % 64];
      if (k < 64) begin m64[k] = INIT[k]; mneg[k] = INIT[k]; end
      if (k < 32) begin mlo[k] = INIT[k]; mhi[k] = INIT[k + 32]; end
    end
    #1 gsr = 1;
    #1 gsr = 0;
    // inputs change between clock edges, with the next edge 5 ns away
    #3;
    for (i = 0; i < 40000; i = i + 1) begin
      wa = $random;
      a = ($random % 2) ? wa : $random;   // often read the address being written
      di1 = $random;
      di2 = $random;
      we = $random;
      #1 check;                            // old contents before the edge
      #8 check;                            // new contents after it
      #1;
    end
    $display("errors=%0d", errors);
    $finish;
  end
endmodule
