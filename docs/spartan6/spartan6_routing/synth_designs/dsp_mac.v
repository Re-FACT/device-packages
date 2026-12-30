// multiply accumulate with registered operands
module dsp_mac (input clk, input rs, input en, input signed [11:0] a, input signed [11:0] b,
                output reg signed [31:0] acc);
  reg signed [11:0] ra = 0, rb = 0;
  initial acc = 0;
  always @(posedge clk)
    if (rs) begin ra <= 0; rb <= 0; acc <= 0; end
    else if (en) begin ra <= a; rb <= b; acc <= acc + ra * rb; end
endmodule
