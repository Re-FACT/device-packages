// 512 x 36 with four byte write enables: a RAMB16 at its widest
module bram_bytes (input clk, input [3:0] we, input [3:0] a, input [35:0] d, output reg [35:0] q);
  reg [35:0] mem [0:511];
  integer i;
  initial q = 0;
  wire [8:0] at = {a, 5'b0} | a;
  always @(posedge clk) begin
    for (i = 0; i < 4; i = i + 1) if (we[i]) mem[at][9*i +: 9] <= d[9*i +: 9];
    q <= mem[at];
  end
endmodule
