// a multiplier without a register or a clock, next to pins that need a constant 0 (the write
// enable of the read port of the memory) and a constant 1 (the carry into the subtraction)
module dsp_clockless (input clk, input we, input signed [11:0] a, input signed [11:0] b, input [8:0] wa, ra,
                      output signed [23:0] y, output [12:0] d, output reg [7:0] q);
  reg [7:0] mem [0:511];
  initial q = 0;
  assign y = a * b;
  assign d = {1'b0, a} - {1'b0, b};
  always @(posedge clk) begin
    if (we) mem[wa] <= a[7:0];
    q <= mem[ra];
  end
endmodule
