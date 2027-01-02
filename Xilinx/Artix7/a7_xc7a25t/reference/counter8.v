// an 8 bit counter with enable and reset, and the parity of its value
module counter8(input clk, input rst, input en, output reg [7:0] q, output parity);
  always @(posedge clk)
    if (rst) q <= 8'b0;
    else if (en) q <= q + 8'b1;
  assign parity = ^q;
endmodule
