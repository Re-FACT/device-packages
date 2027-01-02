// Every kind of flip-flop: enable, set or reset, synchronous or not, either clock edge
module seq (input clk, input [7:0] d, input [1:0] ce, input [1:0] rs, output reg [19:0] q);
  initial q = 0;
  always @(posedge clk) q[0] <= d[0] ^ d[1];
  always @(posedge clk) if (ce[0]) q[1] <= d[1] & d[2];
  always @(posedge clk) if (rs[0]) q[2] <= 0; else q[2] <= d[2] | q[0];
  always @(posedge clk) if (rs[1]) q[3] <= 1; else q[3] <= d[3] ^ q[1];
  always @(posedge clk or posedge rs[0]) if (rs[0]) q[4] <= 0; else q[4] <= d[4];
  always @(posedge clk or posedge rs[1]) if (rs[1]) q[5] <= 0; else if (ce[1]) q[5] <= d[5] ^ q[2];
  always @(posedge clk) if (rs[0]) q[6] <= 0; else if (ce[0]) q[6] <= d[6];
  always @(posedge clk) if (ce[1]) begin if (rs[1]) q[7] <= 0; else q[7] <= d[7] ^ q[3]; end
  always @(negedge clk) q[8] <= d[0] ^ q[4];
  always @(negedge clk) if (ce[1]) q[9] <= d[1];
  always @(negedge clk) if (rs[1]) q[10] <= 0; else q[10] <= d[2] & q[5];
  always @(negedge clk or posedge rs[0]) if (rs[0]) q[11] <= 0; else q[11] <= d[3];
  always @(posedge clk) q[19:12] <= {q[18:12], d[7]};
endmodule

