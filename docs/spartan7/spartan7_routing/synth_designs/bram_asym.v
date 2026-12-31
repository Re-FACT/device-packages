// written 36 bits at a time, read by the 9: a RAMB18 with two widths
module bram_asym (input clk, input we, input [2:0] wa, input [4:0] ra, input [35:0] d, output reg [8:0] q = 0);
  reg [35:0] mem [0:511];
  reg [35:0] word = 0;
  reg [1:0] at = 0;
  always @(posedge clk) begin
    if (we) mem[{6'd0, wa}] <= d;
    word <= mem[{6'd0, ra[4:2]}];
    at <= ra[1:0];
  end
  always @(*) q = word[9 * at +: 9];
endmodule
