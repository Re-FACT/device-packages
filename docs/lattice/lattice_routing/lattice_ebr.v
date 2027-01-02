//-------------------------------------------
// ECP5 block RAM of 18 Kb (EBR, DP16KD): two ports, or one of 36 bits each way.
// Written for this model; not a vendor netlist.
//
// Bit n of a word is element n of its port. mode:
//   mode[0:2]    width of port A: 0 x1, 1 x2, 2 x4, 3 x9, 4 x18, 5 x36    mode[3:5]  of port B
//   mode[6:7]    write mode of A: 0 output keeps, 1 new data, 2 old data  mode[8:9]  of B
//   mode[10:11]  falling edge of A, B
//   mode[12]     the resets are asynchronous
//   mode[13:14]  the pins cea, ceb act; else they count as 1
//   mode[15:16]  the pin wea acts; else it counts as mode[16]             mode[17:18] of B
//   mode[19:20]  the pins rsta, rstb act; else they count as 0
// A port of x18 takes its byte enables from ad[0:1]. With x36, port A only writes, with
// ad[0:3], and port B only reads; bits 0 to 17 are on the A data pins and the rest on the
// B ones. A synchronous reset acts without ce and stops a write.
// Not modelled: output register, chip selects, initial contents (they are 0).
//-------------------------------------------
`timescale 1ns / 1ps

module lattice_ebr (
  input clk, input gsr,
  input cea, input wea, input rsta, input [0:13] ada, input [0:17] dia,
  input ceb, input web, input rstb, input [0:13] adb, input [0:17] dib,
  output [0:17] doa, output [0:17] dob,
  input [0:20] mode
);
  reg [35:0] mem [0:511];
  integer i;
  initial for (i = 0; i < 512; i = i + 1) mem[i] = 0;

  wire [2:0] wide_a = {mode[2], mode[1], mode[0]}, wide_b = {mode[5], mode[4], mode[3]};
  wire [1:0] keep_a = {mode[7], mode[6]}, keep_b = {mode[9], mode[8]};
  wire ea = cea || !mode[13], eb = ceb || !mode[14];
  wire wa = mode[15] ? wea : mode[16], wb = mode[17] ? web : mode[18];
  wire ra = rsta && mode[19], rb = rstb && mode[20];
  reg [13:0] aa, ab;
  reg [35:0] da, db;
  always @(*) begin
    for (i = 0; i < 14; i = i + 1) begin aa[i] = ada[i]; ab[i] = adb[i]; end
    for (i = 0; i < 18; i = i + 1) begin da[i] = dia[i]; da[i + 18] = dib[i]; db[i] = dib[i]; db[i + 18] = 0; end
  end

  // place of the first bit of a word in 36 bits, and as many ones as it has bits
  function [5:0] first(input [2:0] wide, input [13:0] a);
    case (wide)
      0: first = 18 * a[4] + 9 * a[3] + a[2:0];
      1: first = 18 * a[4] + 9 * a[3] + 2 * a[2:1];
      2: first = 18 * a[4] + 9 * a[3] + 4 * a[2];
      3: first = 18 * a[4] + 9 * a[3];
      4: first = 18 * a[4];
      default: first = 0;
    endcase
  endfunction
  function [35:0] ones(input [2:0] wide);
    case (wide)
      0: ones = 36'h1;
      1: ones = 36'h3;
      2: ones = 36'hf;
      3: ones = 36'h1ff;
      4: ones = 36'h3ffff;
      default: ones = 36'hfffffffff;
    endcase
  endfunction
  function [35:0] enabled(input [2:0] wide, input [13:0] a);
    case (wide)
      4: enabled = {18'b0, {9{a[1]}}, {9{a[0]}}};
      5: enabled = {{9{a[3]}}, {9{a[2]}}, {9{a[1]}}, {9{a[0]}}};
      default: enabled = ones(wide);
    endcase
  endfunction

  wire [35:0] bits_a = (wa ? enabled(wide_a, aa) : 36'b0) << first(wide_a, aa);
  wire [35:0] bits_b = (wb ? enabled(wide_b, ab) : 36'b0) << first(wide_b, ab);
  wire [35:0] put_a = da << first(wide_a, aa), put_b = db << first(wide_b, ab);
  wire [8:0] row_a = aa[13:5], row_b = ab[13:5];
  wire clk_a = clk ^ mode[10], clk_b = clk ^ mode[11];
  reg [35:0] qa, qb, old_a, old_b;
  integer ka, kb;

  always @(posedge clk_a)
    if (ea && !gsr && !(ra && !mode[12]))
      for (ka = 0; ka < 36; ka = ka + 1) if (bits_a[ka]) mem[row_a][ka] <= put_a[ka];
  always @(posedge clk_b)
    if (eb && !gsr && !(rb && !mode[12]))
      for (kb = 0; kb < 36; kb = kb + 1) if (bits_b[kb]) mem[row_b][kb] <= put_b[kb];

  wire clear_a = gsr || (ra && mode[12]), clear_b = gsr || (rb && mode[12]);
  always @(posedge clk_a or posedge clear_a)
    if (clear_a) qa <= 0;
    else if (ra) qa <= 0;
    else if (ea && !(wa && keep_a == 0)) begin
      old_a = mem[row_a];
      if (keep_a == 1) old_a = (old_a & ~bits_a) | (put_a & bits_a);
      qa <= (old_a >> first(wide_a, aa)) & ones(wide_a);
    end
  always @(posedge clk_b or posedge clear_b)
    if (clear_b) qb <= 0;
    else if (rb) qb <= 0;
    else if (eb && !(wb && keep_b == 0)) begin
      old_b = mem[row_b];
      if (keep_b == 1) old_b = (old_b & ~bits_b) | (put_b & bits_b);
      qb <= (old_b >> first(wide_b, ab)) & ones(wide_b);
    end

  genvar n;
  generate for (n = 0; n < 18; n = n + 1) begin : out
    assign doa[n] = wide_b == 5 ? qb[n] : qa[n];
    assign dob[n] = wide_b == 5 ? qb[n + 18] : qb[n];
  end endgenerate
endmodule
