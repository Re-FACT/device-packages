//-------------------------------------------
// One Spartan-6 block RAM site: one RAMB16, or two RAMB8 (mode[12]). The ports
// carry both halves, the lower one first.
//
// mode[0:11]   the RAMB16        mode[12]     split into two RAMB8
// mode[13:24]  the lower RAMB8   mode[25:36]  the upper RAMB8
//
// The three memories are separate: the split is configuration, so their
// contents never meet.
//-------------------------------------------
`timescale 1ns / 1ps

module s6_bram (
  input clk,
  input [0:1] ena, input [0:3] wea, input [0:1] rsta, input [0:1] regcea,
  input [0:25] addra, input [0:31] dia, input [0:3] dipa,
  output [0:31] doa, output [0:3] dopa,
  input [0:1] enb, input [0:3] web, input [0:1] rstb, input [0:1] regceb,
  input [0:25] addrb, input [0:31] dib, input [0:3] dipb,
  output [0:31] dob, output [0:3] dopb,
  input gsr,
  input [0:36] mode
);
  wire [0:31] fa, fb;
  wire [0:3] fpa, fpb;
  wire [0:15] la, lb, ha, hb;
  wire [0:1] lpa, lpb, hpa, hpb;
  wire split = mode[12];

  s6_ramb16 full (
    .clka(clk), .ena(ena[0]), .wea(wea), .rsta(rsta[0]), .regcea(regcea[0]),
    .addra(addra[0:13]), .dia(dia), .dipa(dipa), .doa(fa), .dopa(fpa),
    .clkb(clk), .enb(enb[0]), .web(web), .rstb(rstb[0]), .regceb(regceb[0]),
    .addrb(addrb[0:13]), .dib(dib), .dipb(dipb), .dob(fb), .dopb(fpb),
    .gsr(gsr), .mode(mode[0:11]));
  s6_ramb8 lower (
    .clka(clk), .ena(ena[0]), .wea(wea[0:1]), .rsta(rsta[0]), .regcea(regcea[0]),
    .addra(addra[0:12]), .dia(dia[0:15]), .dipa(dipa[0:1]), .doa(la), .dopa(lpa),
    .clkb(clk), .enb(enb[0]), .web(web[0:1]), .rstb(rstb[0]), .regceb(regceb[0]),
    .addrb(addrb[0:12]), .dib(dib[0:15]), .dipb(dipb[0:1]), .dob(lb), .dopb(lpb),
    .gsr(gsr), .mode(mode[13:24]));
  s6_ramb8 upper (
    .clka(clk), .ena(ena[1]), .wea(wea[2:3]), .rsta(rsta[1]), .regcea(regcea[1]),
    .addra(addra[13:25]), .dia(dia[16:31]), .dipa(dipa[2:3]), .doa(ha), .dopa(hpa),
    .clkb(clk), .enb(enb[1]), .web(web[2:3]), .rstb(rstb[1]), .regceb(regceb[1]),
    .addrb(addrb[13:25]), .dib(dib[16:31]), .dipb(dipb[2:3]), .dob(hb), .dopb(hpb),
    .gsr(gsr), .mode(mode[25:36]));

  assign doa = split ? {la, ha} : fa;
  assign dopa = split ? {lpa, hpa} : fpa;
  assign dob = split ? {lb, hb} : fb;
  assign dopb = split ? {lpb, hpb} : fpb;
endmodule
