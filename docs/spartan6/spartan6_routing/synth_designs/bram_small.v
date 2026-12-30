// 512 x 8 simple dual port: a RAMB8
module bram_small (input clk, input we, input [8:0] wa, input [8:0] ra, input [7:0] d, output reg [7:0] q);
  reg [7:0] mem [0:511];
  initial q = 0;
  always @(posedge clk) begin
    if (we) mem[wa] <= d;
    q <= mem[ra];
  end
endmodule
