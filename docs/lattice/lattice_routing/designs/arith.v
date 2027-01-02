// Carry chains: counter, adders with and without carry in, subtract, compare, accumulate
module arith (input clk, input rs, input ce, input c, input [9:0] a, input [9:0] b,
              output reg [9:0] count, output [10:0] sum, output [9:0] diff, output less, output reg [11:0] total);
  initial begin count = 0; total = 0; end
  always @(posedge clk) if (rs) count <= 0; else if (ce) count <= count + 1;
  assign sum = a + b + c;
  assign diff = a - b;
  assign less = a[7:0] < b[7:0];
  always @(posedge clk) if (rs) total <= 0; else total <= total + {a[3:0], b[5:0]};
endmodule
