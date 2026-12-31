// the pre-adder is on the 25 bit side: the sum has to be the wider operand
module dsp_preadd25 (input clk, input en, input rs, input signed [19:0] a, d, input signed [15:0] b, input signed [39:0] c,
                     output reg signed [39:0] y = 0);
  reg signed [19:0] a1 = 0, d1 = 0;
  reg signed [15:0] b1 = 0;
  wire signed [20:0] sum = a1 + d1;
  reg signed [36:0] m = 0;
  always @(posedge clk)
    if (rs) begin a1 <= 0; d1 <= 0; b1 <= 0; m <= 0; y <= 0; end
    else if (en) begin a1 <= a; d1 <= d; b1 <= b; m <= sum * b1; y <= m + c; end
endmodule
