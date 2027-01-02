// Functions of 1 to 9 inputs, and wide muxes
module logic4 (input clk, input [15:0] a, input [3:0] s, output reg [11:0] y, output z);
  always @(posedge clk) y[0] <= ^a[4:0];
  always @(posedge clk) y[1] <= &a[8:0];
  always @(posedge clk) y[2] <= a[s];
  always @(posedge clk) y[3] <= s[0] ? (a[0] & a[1]) : (a[2] ^ a[3]);
  always @(posedge clk) y[4] <= (a[4] | a[5]) & ~(a[6] ^ a[7]);
  always @(posedge clk) y[5] <= a[7:4] < {s[1:0], a[9:8]};
  always @(posedge clk) y[6] <= a[11:8] == a[15:12];
  always @(posedge clk) y[7] <= ~a[3];
  always @(posedge clk) y[8] <= (a[0] + a[1] + a[2] + a[3]) > 2;
  always @(posedge clk) y[11:9] <= a[s[1:0] * 3 +: 3] ^ a[15:13];
  assign z = a[0] ? s[1] : ~a[15];
  initial y = 0;
endmodule
