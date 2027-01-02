// Block RAM in each width, with enables, byte enables and both clock edges.
// The addresses are 0 and the powers of two: then a wrong address wire always shows.
module ram (input clk, input we, input ce, input [3:0] wp, input [3:0] rp, input [1:0] be, input [15:0] d,
            output reg [15:0] q16, output reg [7:0] q8, output reg [3:0] q4, output reg [1:0] q2);
  reg [15:0] m16 [0:255];
  reg [7:0] m8 [0:511];
  reg [3:0] m4 [0:1023];
  reg [1:0] m2 [0:2047];
  wire [15:0] wa = wp == 0 ? 0 : 1 << (wp - 1), ra = rp == 0 ? 0 : 1 << (rp - 1);
  // synthesis translate_off
  integer i;
  initial begin
    for (i = 0; i < 256; i = i + 1) m16[i] = 0;
    for (i = 0; i < 512; i = i + 1) m8[i] = 0;
    for (i = 0; i < 1024; i = i + 1) m4[i] = 0;
    for (i = 0; i < 2048; i = i + 1) m2[i] = 0;
    q16 = 0; q8 = 0; q4 = 0; q2 = 0;
  end
  // synthesis translate_on
  always @(posedge clk) begin
    if (we && be[0]) m16[wa[7:0]][7:0] <= d[7:0];
    if (we && be[1]) m16[wa[7:0]][15:8] <= d[15:8];
    if (ce) q16 <= m16[ra[7:0]];
    if (we) m8[wa[8:0]] <= d[7:0];
    q8 <= m8[ra[8:0]];
    if (we) m4[wa[9:0]] <= d[11:8];
    if (we) m2[wa[10:0]] <= d[15:14];
    if (ce) q2 <= m2[ra[10:0]];
  end
  always @(negedge clk) q4 <= m4[ra[9:0]];
endmodule
