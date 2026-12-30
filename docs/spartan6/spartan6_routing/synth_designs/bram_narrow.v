// 16K x 1 and 4K x 4
module bram_narrow (input clk, input we, input [3:0] a, input d1, input [3:0] d4,
                    output reg q1, output reg [3:0] q4);
  reg m1 [0:16383];
  reg [3:0] m4 [0:4095];
  initial begin q1 = 0; q4 = 0; end
  wire [13:0] a1 = {a, 6'b0, a};
  wire [11:0] a4 = {a, 4'b0, a};
  always @(posedge clk) begin
    if (we) m1[a1] <= d1;
    q1 <= m1[a1];
    if (we) m4[a4] <= d4;
    q4 <= m4[a4];
  end
endmodule
