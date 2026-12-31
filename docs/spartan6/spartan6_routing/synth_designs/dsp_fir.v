// two cascaded multiply-add stages: the P cascade
module dsp_fir (input clk, input signed [11:0] x, input signed [11:0] k0, input signed [11:0] k1,
                output reg signed [47:0] y);
  reg signed [47:0] s0 = 0;
  initial y = 0;
  always @(posedge clk) begin
    s0 <= x * k0;
    y <= s0 + x * k1;
  end
endmodule
