// long and short carry chains, of up to 17 bits, so that tiles have to hold several
module chains (input clk, input ce, input [7:0] a, input [7:0] b, output reg [15:0] total = 0,
               output reg [15:0] count = 0, output [8:0] sum, output [4:0] low, output [4:0] high, output less);
  always @(posedge clk) if (ce) total <= total + {a, b};
  always @(posedge clk) count <= count + 1;
  assign sum = a - b;
  assign low = a[3:0] + b[3:0];
  assign high = a[7:4] + b[7:4];
  assign less = a < b;
endmodule
