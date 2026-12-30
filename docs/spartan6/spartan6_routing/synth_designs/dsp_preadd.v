// pre-adder, multiplier and post-adder, registered
module dsp_preadd (input clk, input signed [17:0] a, input signed [15:0] b, input signed [15:0] d,
                   input signed [31:0] c, output reg signed [35:0] y);
  initial y = 0;
  wire signed [16:0] s = d + b;
  always @(posedge clk) y <= a * s + c;
endmodule
