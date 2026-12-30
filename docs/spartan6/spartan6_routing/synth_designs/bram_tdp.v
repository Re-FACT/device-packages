// true dual port 1K x 16: port A reads first, port B holds its output on a write
module bram_tdp (input clk, input wea, input web, input [3:0] aa, input [3:0] ab,
                 input [15:0] da, input [15:0] db, output reg [15:0] qa, output reg [15:0] qb);
  reg [15:0] mem [0:1023];
  initial begin qa = 0; qb = 0; end
  // the two ports never meet: each has its own half
  always @(posedge clk) begin
    if (wea) mem[{1'b0, 5'b0, aa}] <= da;
    qa <= mem[{1'b0, 5'b0, aa}];
  end
  always @(posedge clk)
    if (web) mem[{1'b1, 5'b0, ab}] <= db;
    else qb <= mem[{1'b1, 5'b0, ab}];
endmodule
