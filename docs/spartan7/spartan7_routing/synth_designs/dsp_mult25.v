// the full width of the multiplier, signed and registered on all sides
module dsp_mult25 (input clk, input signed [24:0] a, input signed [17:0] b, output reg signed [42:0] y = 0);
  reg signed [24:0] a1 = 0, a2 = 0;
  reg signed [17:0] b1 = 0, b2 = 0;
  reg signed [42:0] m = 0;
  always @(posedge clk) begin a1 <= a; a2 <= a1; b1 <= b; b2 <= b1; m <= a2 * b2; y <= m; end
endmodule
