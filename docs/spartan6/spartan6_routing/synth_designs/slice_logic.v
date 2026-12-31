// LUT6, MUXF7/MUXF8, carry chain and the storage elements
module slice_logic (input clk, input ce, input rs, input ci, input [7:0] a, input [7:0] b,
              input [15:0] m, input [3:0] sel,
              output [8:0] sum, output ge, output mux16, output reg [3:0] q_sync,
              output reg [3:0] q_set, output reg [3:0] q_async, output reg q_fall, output reg q_latch);
  assign sum = a + b + ci;
  assign ge = a >= b;
  assign mux16 = m[sel];
  initial begin q_sync = 0; q_set = 4'hf; q_async = 0; q_fall = 0; end
  always @(posedge clk) if (rs) q_sync <= 0; else if (ce) q_sync <= a[3:0] ^ b[3:0];
  always @(posedge clk) if (rs) q_set <= 4'hf; else q_set <= a[7:4];
  always @(posedge clk or posedge rs) if (rs) q_async <= 0; else q_async <= b[7:4];
  always @(negedge clk) q_fall <= a[0] & b[0];
  always @* if (clk) q_latch = m[0];
endmodule
