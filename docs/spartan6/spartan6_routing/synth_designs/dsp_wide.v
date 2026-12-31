// 24 x 18 multiplier: two DSP48A1
module dsp_wide (input clk, output reg t, input signed [23:0] a, input signed [17:0] b, output signed [41:0] y);
  always @(posedge clk) t <= ^a;
  assign y = a * b;
endmodule
