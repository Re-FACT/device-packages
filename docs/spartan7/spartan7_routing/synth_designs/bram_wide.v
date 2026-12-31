// 512 words of 72 bits, one RAMB36 as simple dual port, with an enable for each half
module bram_wide (input clk, input [1:0] we, input re, input rs, input [2:0] wa, input [2:0] ra,
                  input [71:0] d, output reg [71:0] q = 0);
  reg [71:0] mem [0:511];
  always @(posedge clk) begin
    if (we[0]) mem[{6'd0, wa}][35:0] <= d[35:0];
    if (we[1]) mem[{6'd0, wa}][71:36] <= d[71:36];
    if (re) if (rs) q <= 0; else q <= mem[{6'd0, ra}];
  end
endmodule
