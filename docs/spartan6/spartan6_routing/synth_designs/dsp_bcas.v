// two multiply-add stages that share the narrow operand: the B cascade
module dsp_bcas (input clk, input signed [11:0] x, input signed [17:0] k0, input signed [17:0] k1,
                 output reg signed [47:0] y);
  reg signed [47:0] s0 = 0;
  initial y = 0;
  always @(posedge clk) begin s0 <= k0 * x; y <= s0 + k1 * x; end
endmodule
