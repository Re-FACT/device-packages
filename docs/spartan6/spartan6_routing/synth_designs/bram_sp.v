// one 1K x 18 single port block RAM, with reset of the output
module bram_sp (input clk, input we, input en, input rs, input [9:0] a, input [17:0] d, output reg [17:0] q);
  reg [17:0] mem [0:1023];
  initial q = 0;
  always @(posedge clk)
    if (en) begin
      if (we) mem[a] <= d;
      if (rs) q <= 0;
      else q <= mem[a];
    end
endmodule
