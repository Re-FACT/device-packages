//-------------------------------------------
// One Spartan-6 SLICEM LUT6: look-up table, distributed RAM or shift register.
//
// mode[0] ram      the table is writable
// mode[1] split    two 32 x 1 halves, one data input each (32 x 2)
// mode[2] clk_inv  write on the falling edge of wclk
// mode[3] wa7_en   this LUT is half of a 128-deep RAM
// mode[4] wa7_val    ... written when wa7 equals this
// mode[5] wa8_en   this LUT is a quarter of a 256-deep RAM (with wa7_en)
// mode[6] wa8_val    ... written when wa8 equals this
// mode[7] srl      shift register: SRL32, or two SRL16 when split
//
// Reading is combinational and the same in every mode: o6 is the 6-input table,
// o5 its lower half. Writing is synchronous. The read address (a) and the write
// address (wa) are separate, as for a dual-port RAM; tie them together for a
// single port. In a slice every LUT gets its write address from the D inputs.
// Deeper reads go through the F7 and F8 muxes outside this cell.
//
// Shift register: we is the clock enable, di1 the serial input, a[4:0] picks the
// bit read at o6 and mc31 is the last bit, which feeds di1 of the next LUT for
// longer chains. There is no reset. Split, di1 shifts into bits 15:0 (read at o5)
// and di2 into bits 47:32 (read at o6), both addressed by a[3:0], and mc31 is
// not used. wa, wa7 and wa8 play no part.
//
// Bit n of the shift register is bit n of the table and of init. The bit order
// the hardware stores in its bitstream is not modelled.
//
// The table holds init after gsr, as after configuration. A RAM or shift
// register must see that gsr pulse; a plain LUT follows init directly.
//-------------------------------------------
`timescale 1ns / 1ps

module s6_lut6 (
  input [5:0] a,      // read address
  input [5:0] wa,     // write address; wa[5] is unused when split
  input wa7,
  input wa8,
  input di1,          // write data; the lower half when split
  input di2,          // write data of the upper half when split
  input we,           // write enable, or shift enable
  input wclk,
  input gsr,
  output o6,
  output o5,
  output mc31,        // cascade out of a 32-bit shift register
  input [63:0] init,
  input [0:7] mode
);
  wire ram = mode[0], split = mode[1], clk_inv = mode[2];
  wire wa7_en = mode[3], wa7_val = mode[4], wa8_en = mode[5], wa8_val = mode[6];
  wire srl = mode[7];

  wire eclk = wclk ^ clk_inv;
  wire selected = (!wa7_en || wa7 == wa7_val) && (!wa8_en || wa8 == wa8_val);
  wire write = ram && !srl && we && selected;
  wire shift = srl && we;

  reg [63:0] mem;

  always @(posedge eclk or posedge gsr) begin
    if (gsr) mem <= init;
    else if (shift) begin
      if (split) begin
        mem[15:0] <= {mem[14:0], di1};
        mem[47:32] <= {mem[46:32], di2};
      end else
        mem[31:0] <= {mem[30:0], di1};
    end else if (write) begin
      if (split) begin
        mem[{1'b0, wa[4:0]}] <= di1;
        mem[{1'b1, wa[4:0]}] <= di2;
      end else
        mem[wa] <= di1;
    end
  end

  wire [63:0] table_bits = (ram || srl) ? mem : init;

  // a shift register reads with fewer address bits than the table has
  wire [5:0] a6 = !srl ? a : split ? {2'b10, a[3:0]} : {1'b0, a[4:0]};
  wire [5:0] a5 = !srl ? {1'b0, a[4:0]} : split ? {2'b00, a[3:0]} : {1'b0, a[4:0]};

  assign o6 = table_bits[a6];
  assign o5 = table_bits[a5];
  assign mc31 = table_bits[31];
endmodule
