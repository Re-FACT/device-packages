// combinational signed multiplier
module dsp_mult (input clk, output reg t, input signed [17:0] a, input signed [17:0] b, output signed [35:0] y);
  always @(posedge clk) t <= ^a;
  assign y = a * b;
endmodule
