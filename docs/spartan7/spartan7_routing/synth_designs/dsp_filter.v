// a transposed filter of five taps with a sample shared by all: a cascade of P over three tiles
module dsp_filter (input clk, input en, input rs, input signed [7:0] x, output signed [19:0] y);
  reg signed [19:0] p0 = 0, p1 = 0, p2 = 0, p3 = 0, p4 = 0;
  reg signed [7:0] x1 = 0;
  always @(posedge clk)
    if (rs) begin x1 <= 0; p0 <= 0; p1 <= 0; p2 <= 0; p3 <= 0; p4 <= 0; end
    else if (en) begin
      x1 <= x;
      p0 <= x1 * 8'sd23;
      p1 <= p0 + x1 * -8'sd45;
      p2 <= p1 + x1 * 8'sd101;
      p3 <= p2 + x1 * -8'sd77;
      p4 <= p3 + x1 * 8'sd59;
    end
  assign y = p4;
endmodule
