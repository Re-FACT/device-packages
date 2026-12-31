// flip-flops and a latch whose initial value is not their reset value
module init (input clk, input ce, input rs, input [7:0] d, output reg [1:0] q_r1 = 2'b11, output reg [1:0] q_s0 = 2'b00,
             output reg [1:0] q_c1 = 2'b11, output reg [1:0] q_p0 = 2'b00, output reg q_n = 1);
  always @(posedge clk) if (rs) q_r1 <= 0; else if (ce) q_r1 <= d[1:0];
  always @(posedge clk) if (rs) q_s0 <= 3; else if (ce) q_s0 <= d[3:2];
  always @(posedge clk or posedge rs) if (rs) q_c1 <= 0; else q_c1 <= d[5:4];
  always @(posedge clk or posedge rs) if (rs) q_p0 <= 3; else if (ce) q_p0 <= d[7:6];
  always @(negedge clk) q_n <= d[0] ^ d[7];
endmodule
