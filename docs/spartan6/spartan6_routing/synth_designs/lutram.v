// RAM64X1 (simple dual port) and RAM32X2
module lutram (input clk, input we, input [5:0] wa, input [5:0] ra, input [1:0] d,
               output [1:0] q, output [1:0] p);
  reg [1:0] big [0:63];
  reg [1:0] small_ [0:31];
  integer i;
  always @(posedge clk) if (we) big[wa] <= d;
  always @(posedge clk) if (we) small_[wa[4:0]] <= d;
  assign q = big[ra];
  assign p = small_[ra[4:0]];
endmodule
