//-------------------------------------------
// Half a Spartan-6 block RAM as a 9 Kb true dual port RAM (RAMB8BWER): the
// s6_ramb16 behaviour over half its bits. mode as there; widths up to x18.
//-------------------------------------------
`timescale 1ns / 1ps

module s6_ramb8 (
  input clka, input ena, input [0:1] wea, input rsta, input regcea,
  input [0:12] addra, input [0:15] dia, input [0:1] dipa,
  output [0:15] doa, output [0:1] dopa,
  input clkb, input enb, input [0:1] web, input rstb, input regceb,
  input [0:12] addrb, input [0:15] dib, input [0:1] dipb,
  output [0:15] dob, output [0:1] dopb,
  input gsr,
  input [0:11] mode
);
  wire [0:31] da, db;
  wire [0:3] pa, pb;
  s6_ramb16 ram (
    .clka(clka), .ena(ena), .wea({wea, 2'b0}), .rsta(rsta), .regcea(regcea),
    .addra({addra, 1'b0}), .dia({dia, 16'b0}), .dipa({dipa, 2'b0}), .doa(da), .dopa(pa),
    .clkb(clkb), .enb(enb), .web({web, 2'b0}), .rstb(rstb), .regceb(regceb),
    .addrb({addrb, 1'b0}), .dib({dib, 16'b0}), .dipb({dipb, 2'b0}), .dob(db), .dopb(pb),
    .gsr(gsr), .mode(mode));
  assign doa = da[0:15];
  assign dopa = pa[0:1];
  assign dob = db[0:15];
  assign dopb = pb[0:1];
endmodule
