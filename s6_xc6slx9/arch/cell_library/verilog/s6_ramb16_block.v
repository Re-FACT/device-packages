//-------------------------------------------
// Spartan-6 18 Kb block RAM as one true dual port RAM (RAMB16BWER), after
// UG383. Written for this model; not a vendor netlist.
//
// mode[0:2]   width of port A: 0 x1, 1 x2, 2 x4, 3 x9, 4 x18, 5 x36
// mode[3:5]   width of port B
// mode[6:7]   write mode of A: 0 WRITE_FIRST, 1 READ_FIRST, 2 NO_CHANGE
// mode[8:9]   write mode of B
// mode[10]    output register of A (DOA_REG)
// mode[11]    output register of B
//
// A port addresses bits: a word of 2^n data bits uses addr[13:n]. Parity bits
// exist from x9 on. In x1, x2 and x4 only we[0] writes; wider ports have one
// write enable per byte. rst is synchronous and clears the output to 0 (SRVAL is
// not modelled). The contents start at 0 (INIT is not modelled). A write on one
// port and a read of the same word on the other give the old word here; the
// hardware does not define it for every write mode.
//-------------------------------------------
`timescale 1ns / 1ps

module s6_ramb16 (
  input clka, input ena, input [0:3] wea, input rsta, input regcea,
  input [0:13] addra, input [0:31] dia, input [0:3] dipa,
  output [0:31] doa, output [0:3] dopa,
  input clkb, input enb, input [0:3] web, input rstb, input regceb,
  input [0:13] addrb, input [0:31] dib, input [0:3] dipb,
  output [0:31] dob, output [0:3] dopb,
  input gsr,
  input [0:11] mode
);
  reg mem [0:16383];
  reg par [0:2047];
  integer i;
  initial begin
    for (i = 0; i < 16384; i = i + 1) mem[i] = 1'b0;
    for (i = 0; i < 2048; i = i + 1) par[i] = 1'b0;
  end

  function integer data_bits(input [2:0] w);
    data_bits = w == 0 ? 1 : w == 1 ? 2 : w == 2 ? 4 : w == 3 ? 8 : w == 4 ? 16 : 32;
  endfunction

  // port vectors with bit n at index n
  wire [13:0] aa, ab;
  wire [31:0] wda, wdb;
  wire [3:0] wpa, wpb;
  genvar g;
  generate
    for (g = 0; g < 14; g = g + 1) begin : ga assign aa[g] = addra[g]; assign ab[g] = addrb[g]; end
    for (g = 0; g < 32; g = g + 1) begin : gd assign wda[g] = dia[g]; assign wdb[g] = dib[g]; end
    for (g = 0; g < 4; g = g + 1) begin : gp assign wpa[g] = dipa[g]; assign wpb[g] = dipb[g]; end
  endgenerate

  reg [31:0] la = 0, lb = 0, ra = 0, rb = 0;
  reg [3:0] pla = 0, plb = 0, pra = 0, prb = 0;

  `define S6_PORT(EN, WE, RST, ADDR, WD, WP, W, WMODE, LAT, PLAT) \
    if (EN) begin \
      integer n, p, base, pbase, k; \
      reg [31:0] now; reg [3:0] pnow; reg written; \
      n = data_bits(W); p = n / 8; \
      base = (ADDR / n) * n; pbase = base / 8; \
      now = 0; pnow = 0; written = 0; \
      for (k = 0; k < n; k = k + 1) now[k] = mem[base + k]; \
      for (k = 0; k < p; k = k + 1) pnow[k] = par[pbase + k]; \
      for (k = 0; k < n; k = k + 1) \
        if (WE[n < 16 ? 0 : k / 8]) begin \
          mem[base + k] <= WD[k]; written = 1; \
          if (WMODE == 0) now[k] = WD[k]; \
        end \
      for (k = 0; k < p; k = k + 1) \
        if (WE[p < 2 ? 0 : k]) begin \
          par[pbase + k] <= WP[k]; \
          if (WMODE == 0) pnow[k] = WP[k]; \
        end \
      if (RST) begin LAT <= 0; PLAT <= 0; end \
      else if (!(WMODE == 2 && written)) begin LAT <= now; PLAT <= pnow; end \
    end

  wire [0:3] we_a = wea, we_b = web;
  wire [2:0] width_a = {mode[0], mode[1], mode[2]}, width_b = {mode[3], mode[4], mode[5]};
  wire [1:0] wmode_a = {mode[6], mode[7]}, wmode_b = {mode[8], mode[9]};

  always @(posedge clka) begin
    `S6_PORT(ena, we_a, rsta, aa, wda, wpa, width_a, wmode_a, la, pla)
  end
  always @(posedge clkb) begin
    `S6_PORT(enb, we_b, rstb, ab, wdb, wpb, width_b, wmode_b, lb, plb)
  end

  always @(posedge clka or posedge gsr)
    if (gsr || rsta) begin ra <= 0; pra <= 0; end
    else if (regcea) begin ra <= la; pra <= pla; end
  always @(posedge clkb or posedge gsr)
    if (gsr || rstb) begin rb <= 0; prb <= 0; end
    else if (regceb) begin rb <= lb; prb <= plb; end

  wire [31:0] qa = mode[10] ? ra : la, qb = mode[11] ? rb : lb;
  wire [3:0] qpa = mode[10] ? pra : pla, qpb = mode[11] ? prb : plb;
  generate
    for (g = 0; g < 32; g = g + 1) begin : od assign doa[g] = qa[g]; assign dob[g] = qb[g]; end
    for (g = 0; g < 4; g = g + 1) begin : op assign dopa[g] = qpa[g]; assign dopb[g] = qpb[g]; end
  endgenerate
endmodule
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

module s6_ramb16_block (input [0:0] clk, input [0:0] gsr, input [0:1] ena, input [0:3] wea, input [0:1] rsta, input [0:1] regcea, input [0:25] addra, input [0:31] dia, input [0:3] dipa, input [0:1] enb, input [0:3] web, input [0:1] rstb, input [0:1] regceb, input [0:25] addrb, input [0:31] dib, input [0:3] dipb, output [0:31] doa, output [0:3] dopa, output [0:31] dob, output [0:3] dopb, input [0:36] mode);
  s6_bram cell_i (.clk(clk), .ena(ena), .wea(wea), .rsta(rsta), .regcea(regcea), .addra(addra), .dia(dia), .dipa(dipa), .enb(enb), .web(web), .rstb(rstb), .regceb(regceb), .addrb(addrb), .dib(dib), .dipb(dipb), .doa(doa), .dopa(dopa), .dob(dob), .dopb(dopb), .mode(mode), .gsr(gsr));
endmodule
