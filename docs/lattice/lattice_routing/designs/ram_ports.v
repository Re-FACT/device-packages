// Block RAM with two ports that read and write, resets, and words of 36 bits
module ram_ports (input clk, input wea, input web, input ce, input rs, input [3:0] ap, input [3:0] bp, input [3:0] be, input [17:0] d,
                  output reg [17:0] qa, output reg [17:0] qb, output reg [35:0] q36);
  (* no_rw_check *)        // a port that reads what the other one writes gets the old word here
  reg [17:0] two [0:1023];
  reg [35:0] wide [0:511];
  wire [15:0] a = ap == 0 ? 0 : 1 << (ap - 1), b = bp == 0 ? 0 : 1 << (bp - 1);
  wire [35:0] dd = {~d, d};
  integer i;
  // synthesis translate_off
  initial begin
    for (i = 0; i < 1024; i = i + 1) two[i] = 0;
    for (i = 0; i < 512; i = i + 1) wide[i] = 0;
    qa = 0; qb = 0; q36 = 0;
  end
  // synthesis translate_on
  // one port at a time at an address: two writes to one word are not defined
  wire write_b = web && !(wea && a[9:0] == b[9:0]);
  always @(posedge clk)
    if (wea) two[a[9:0]] <= d; else if (ce) qa <= two[a[9:0]];
  always @(posedge clk)
    if (write_b) two[b[9:0]] <= ~d; else if (rs) qb <= 0; else qb <= two[b[9:0]];
  always @(posedge clk) begin
    for (i = 0; i < 4; i = i + 1) if (web && be[i]) wide[a[8:0]][9*i +: 9] <= dd[9*i +: 9];
    if (rs) q36 <= 0; else if (ce) q36 <= wide[b[8:0]];
  end
endmodule
