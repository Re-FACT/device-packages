// four adders of 12 bits that share a DSP. Yosys looks for the attribute on the sum itself
module dsp_simd (input clk, input [11:0] a0, a1, a2, a3, b0, b1, b2, b3,
                 output reg [11:0] y0, y1, y2, y3);
  initial begin y0 = 0; y1 = 0; y2 = 0; y3 = 0; end
  (* use_dsp = "simd" *) wire [11:0] s0 = a0 + b0;
  (* use_dsp = "simd" *) wire [11:0] s1 = a1 + b1;
  (* use_dsp = "simd" *) wire [11:0] s2 = a2 + b2;
  (* use_dsp = "simd" *) wire [11:0] s3 = a3 + b3;
  always @(posedge clk) begin y0 <= s0; y1 <= s1; y2 <= s2; y3 <= s3; end
endmodule
