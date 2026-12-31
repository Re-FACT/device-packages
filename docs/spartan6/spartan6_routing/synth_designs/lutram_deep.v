// RAM128X1 and RAM256X1
module lutram_deep (input clk, input we, input [7:0] a, input d0, input d1, output q0, output q1);
  reg m128 [0:127];
  reg m256 [0:255];
  always @(posedge clk) if (we) m128[a[6:0]] <= d0;
  always @(posedge clk) if (we) m256[a] <= d1;
  assign q0 = m128[a[6:0]];
  assign q1 = m256[a];
endmodule
