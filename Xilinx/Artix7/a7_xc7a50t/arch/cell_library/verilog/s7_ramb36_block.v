//-------------------------------------------
// 7-series block RAM, after UG473: one site is a RAMB36E1 or two RAMB18E1.
// Written for this model; not a vendor netlist.
//
// Bit n of a word is element n of its port. mode of one RAM:
// mode[0:2]    READ_WIDTH_A: 0 x1, 1 x2, 2 x4, 3 x9, 4 x18, 5 x36, 6 x72
// mode[3:5]    WRITE_WIDTH_A        mode[6:8]    READ_WIDTH_B
// mode[9:11]   WRITE_WIDTH_B
// mode[12:13]  WRITE_MODE_A: 0 WRITE_FIRST, 1 READ_FIRST, 2 NO_CHANGE
// mode[14:15]  WRITE_MODE_B
// mode[16:17]  DOA_REG, DOB_REG
// mode[18:19]  RSTREG_PRIORITY of A and B: 0 RSTREG, 1 REGCE
// mode[20:25]  inverted pins: ENA, ENB, RSTRAMA, RSTRAMB, RSTREGA, RSTREGB
//
// x36 in a RAMB18E1 and x72 in a RAMB36E1 are the simple dual port mode: port A
// reads and port B writes, with the low half of the word on the A data pins and
// the high half on the B ones. The A controls then act on the whole output.
//
// A port addresses bits: a word of 2^n data bits uses addr[13:n] (addr[14:n] in
// a RAMB36E1). Parity bits exist from x9 on. Up to x9 only we[0] counts, above it
// there is one enable per byte. A read of a word that the other port writes at the
// same edge gives the old word; the hardware does not define it in all modes.
// Not modelled: INIT and SRVAL (contents and outputs start and reset at 0), FIFO,
// ECC, the 64K cascade, and separate clocks.
//-------------------------------------------
`timescale 1ns / 1ps

module s7_ram #(parameter AW = 15, parameter D = 32) (
  input clk, input gsr,
  input ena, input rstrama, input rstrega, input regcea,
  input enb, input rstramb, input rstregb, input regceb,
  input [0:AW-1] addra, input [0:AW-1] addrb,
  input [0:3] wea, input [0:7] web,
  input [0:D-1] dia, input [0:D/8-1] dipa, input [0:D-1] dib, input [0:D/8-1] dipb,
  output [0:D-1] doa, output [0:D/8-1] dopa, output [0:D-1] dob, output [0:D/8-1] dopb,
  input [0:25] mode
);
  localparam P = D / 8;
  reg mem [0:(1<<AW)-1];
  reg par [0:(1<<(AW-3))-1];
  integer i;
  initial begin
    for (i = 0; i < (1<<AW); i = i + 1) mem[i] = 1'b0;
    for (i = 0; i < (1<<(AW-3)); i = i + 1) par[i] = 1'b0;
  end

  function integer data_bits(input [2:0] w);
    data_bits = 1 << w;     // 1 2 4 8 16 32 64: x9 holds 8 data bits
  endfunction

  wire [2:0] rwa = {mode[0], mode[1], mode[2]}, wwa = {mode[3], mode[4], mode[5]};
  wire [2:0] rwb = {mode[6], mode[7], mode[8]}, wwb = {mode[9], mode[10], mode[11]};
  wire [1:0] wma = {mode[12], mode[13]}, wmb = {mode[14], mode[15]};
  wire ea = ena ^ mode[20], eb = enb ^ mode[21];
  wire rla = rstrama ^ mode[22], rlb = rstramb ^ mode[23];
  wire rra = rstrega ^ mode[24], rrb = rstregb ^ mode[25];
  wire dual_read = data_bits(rwa) == 2 * D, dual_write = data_bits(wwb) == 2 * D;

  // a word of either half: bit n at index n
  wire [0:2*D-1] wda = {dia, {D{1'b0}}}, wdb = dual_write ? {dia, dib} : {dib, {D{1'b0}}};
  wire [0:2*P-1] wpa = {dipa, {P{1'b0}}}, wpb = dual_write ? {dipa, dipb} : {dipb, {P{1'b0}}};

  reg [0:2*D-1] la, lb;     // output latches
  reg [0:2*P-1] pla, plb;
  reg [0:2*D-1] ra, rb;     // output registers
  reg [0:2*P-1] pra, prb;

  integer wa, wb, na, nb, ka, kb, basea, baseb, reada, readb;
  reg [0:2*D-1] nowa, nowb;
  reg [0:2*P-1] pnowa, pnowb;
  reg hita, hitb;

  always @(*) begin
    wa = 0; wb = 0;
    for (ka = 0; ka < AW; ka = ka + 1) begin
      if (addra[ka]) wa = wa + (1 << ka);
      if (addrb[ka]) wb = wb + (1 << ka);
    end
  end

  always @(posedge clk or posedge gsr)
    if (gsr) begin la <= 0; pla <= 0; end
    else if (ea) begin
      na = data_bits(wwa); basea = (wa / na) * na;
      reada = (wa / data_bits(rwa)) * data_bits(rwa);
      nowa = 0; pnowa = 0; hita = 0;
      for (ka = 0; ka < data_bits(rwa); ka = ka + 1) nowa[ka] = mem[reada + ka];
      for (ka = 0; ka < data_bits(rwa) / 8; ka = ka + 1) pnowa[ka] = par[reada / 8 + ka];
      if (!dual_write)
        for (ka = 0; ka < na && ka < D; ka = ka + 1)
          if (wea[ka / 8]) begin
            hita = 1;
            mem[basea + ka] <= wda[ka];
            if (wma == 0 && basea + ka >= reada && basea + ka < reada + data_bits(rwa))
              nowa[basea + ka - reada] = wda[ka];
            if (na >= 8 && ka % 8 == 0) begin
              par[basea / 8 + ka / 8] <= wpa[ka / 8];
              if (wma == 0 && data_bits(rwa) >= 8 && basea + ka >= reada && basea + ka < reada + data_bits(rwa))
                pnowa[(basea + ka - reada) / 8] = wpa[ka / 8];
            end
          end
      if (rla) begin la <= 0; pla <= 0; end
      else if (!(wma == 2 && hita)) begin la <= nowa; pla <= pnowa; end
    end

  always @(posedge clk or posedge gsr)
    if (gsr) begin lb <= 0; plb <= 0; end
    else if (eb) begin
      nb = data_bits(wwb); baseb = (wb / nb) * nb;
      readb = (wb / data_bits(rwb)) * data_bits(rwb);
      nowb = 0; pnowb = 0; hitb = 0;
      for (kb = 0; kb < data_bits(rwb); kb = kb + 1) nowb[kb] = mem[readb + kb];
      for (kb = 0; kb < data_bits(rwb) / 8; kb = kb + 1) pnowb[kb] = par[readb / 8 + kb];
      for (kb = 0; kb < nb; kb = kb + 1)
        if (web[kb / 8]) begin
          hitb = 1;
          mem[baseb + kb] <= wdb[kb];
          if (wmb == 0 && baseb + kb >= readb && baseb + kb < readb + data_bits(rwb))
            nowb[baseb + kb - readb] = wdb[kb];
          if (nb >= 8 && kb % 8 == 0) begin
            par[baseb / 8 + kb / 8] <= wpb[kb / 8];
            if (wmb == 0 && data_bits(rwb) >= 8 && baseb + kb >= readb && baseb + kb < readb + data_bits(rwb))
              pnowb[(baseb + kb - readb) / 8] = wpb[kb / 8];
          end
        end
      if (rlb) begin lb <= 0; plb <= 0; end
      else if (!(wmb == 2 && hitb)) begin lb <= nowb; plb <= pnowb; end
    end

  always @(posedge clk or posedge gsr)
    if (gsr) begin ra <= 0; pra <= 0; rb <= 0; prb <= 0; end
    else begin
      if (rra && (regcea || !mode[18])) begin ra <= 0; pra <= 0; end
      else if (regcea) begin ra <= la; pra <= pla; end
      if (rrb && (regceb || !mode[19])) begin rb <= 0; prb <= 0; end
      else if (regceb) begin rb <= lb; prb <= plb; end
    end

  wire [0:2*D-1] qa = mode[16] ? ra : la, qb = mode[17] ? rb : lb;
  wire [0:2*P-1] qpa = mode[16] ? pra : pla, qpb = mode[17] ? prb : plb;
  assign doa = qa[0:D-1];
  assign dopa = qpa[0:P-1];
  assign dob = dual_read ? qa[D:2*D-1] : qb[0:D-1];
  assign dopb = dual_read ? qpa[P:2*P-1] : qpb[0:P-1];
endmodule

//-------------------------------------------
// The site. The ports carry the pins of the lower half, then those of the upper.
// A RAMB36E1 keeps its even data bits in the lower half and the odd ones in the
// upper, and takes address and controls from the pins of the lower half.
//
// mode[0:25]   the RAMB36E1            mode[26]     split into two RAMB18E1
// mode[27:52]  the lower RAMB18E1      mode[53:78]  the upper RAMB18E1
//
// The three memories are separate: the split is configuration, so their
// contents never meet.
//-------------------------------------------
module s7_bram (
  input clk,
  input [0:1] ena, input [0:1] rstrama, input [0:1] rstrega, input [0:1] regcea,
  input [0:28] addra, input [0:5] wea, input [0:31] dia, input [0:3] dipa,
  output [0:31] doa, output [0:3] dopa,
  input [0:1] enb, input [0:1] rstramb, input [0:1] rstregb, input [0:1] regceb,
  input [0:28] addrb, input [0:11] web, input [0:31] dib, input [0:3] dipb,
  output [0:31] dob, output [0:3] dopb,
  input gsr,
  input [0:78] mode
);
  wire split = mode[26];
  wire [0:31] fdia, fdib, fdoa, fdob, fa, fb;
  wire [0:3] fdipa, fdipb, fdopa, fdopb, fpa, fpb;
  wire [0:15] la, lb, ha, hb;
  wire [0:1] lpa, lpb, hpa, hpb;
  genvar g;
  generate
    for (g = 0; g < 16; g = g + 1) begin : data
      assign {fdia[2*g], fdia[2*g+1], fdib[2*g], fdib[2*g+1]} = {dia[g], dia[16+g], dib[g], dib[16+g]};
      assign {fa[g], fa[16+g], fb[g], fb[16+g]} = {fdoa[2*g], fdoa[2*g+1], fdob[2*g], fdob[2*g+1]};
    end
    for (g = 0; g < 2; g = g + 1) begin : parity
      assign {fdipa[2*g], fdipa[2*g+1], fdipb[2*g], fdipb[2*g+1]} = {dipa[g], dipa[2+g], dipb[g], dipb[2+g]};
      assign {fpa[g], fpa[2+g], fpb[g], fpb[2+g]} = {fdopa[2*g], fdopa[2*g+1], fdopb[2*g], fdopb[2*g+1]};
    end
  endgenerate

  s7_ram #(15, 32) full (
    .clk(clk), .gsr(gsr), .mode(mode[0:25]),
    .ena(ena[0]), .rstrama(rstrama[0]), .rstrega(rstrega[0]), .regcea(regcea[0]),
    .enb(enb[0]), .rstramb(rstramb[0]), .rstregb(rstregb[0]), .regceb(regceb[0]),
    .addra(addra[0:14]), .addrb(addrb[0:14]), .wea(wea[0:3]), .web(web[0:7]),
    .dia(fdia), .dipa(fdipa), .dib(fdib), .dipb(fdipb), .doa(fdoa), .dopa(fdopa), .dob(fdob), .dopb(fdopb));
  s7_ram #(14, 16) lower (
    .clk(clk), .gsr(gsr), .mode(mode[27:52]),
    .ena(ena[0]), .rstrama(rstrama[0]), .rstrega(rstrega[0]), .regcea(regcea[0]),
    .enb(enb[0]), .rstramb(rstramb[0]), .rstregb(rstregb[0]), .regceb(regceb[0]),
    .addra(addra[0:13]), .addrb(addrb[0:13]), .wea({wea[0:1], 2'b0}), .web({web[0:3], 4'b0}),
    .dia(dia[0:15]), .dipa(dipa[0:1]), .dib(dib[0:15]), .dipb(dipb[0:1]),
    .doa(la), .dopa(lpa), .dob(lb), .dopb(lpb));
  s7_ram #(14, 16) upper (
    .clk(clk), .gsr(gsr), .mode(mode[53:78]),
    .ena(ena[1]), .rstrama(rstrama[1]), .rstrega(rstrega[1]), .regcea(regcea[1]),
    .enb(enb[1]), .rstramb(rstramb[1]), .rstregb(rstregb[1]), .regceb(regceb[1]),
    .addra(addra[15:28]), .addrb(addrb[15:28]), .wea({wea[4:5], 2'b0}), .web({web[8:11], 4'b0}),
    .dia(dia[16:31]), .dipa(dipa[2:3]), .dib(dib[16:31]), .dipb(dipb[2:3]),
    .doa(ha), .dopa(hpa), .dob(hb), .dopb(hpb));

  assign doa = split ? {la, ha} : fa;
  assign dopa = split ? {lpa, hpa} : fpa;
  assign dob = split ? {lb, hb} : fb;
  assign dopb = split ? {lpb, hpb} : fpb;
endmodule

module s7_ramb36_block (input [0:0] clk, input [0:0] gsr, input [0:1] ena, input [0:1] rstrama, input [0:1] rstrega, input [0:1] regcea, input [0:28] addra, input [0:5] wea, input [0:31] dia, input [0:3] dipa, input [0:1] enb, input [0:1] rstramb, input [0:1] rstregb, input [0:1] regceb, input [0:28] addrb, input [0:11] web, input [0:31] dib, input [0:3] dipb, output [0:31] doa, output [0:3] dopa, output [0:31] dob, output [0:3] dopb, input [0:78] mode);
  s7_bram cell_i (.clk(clk), .ena(ena), .rstrama(rstrama), .rstrega(rstrega), .regcea(regcea), .addra(addra), .wea(wea), .dia(dia), .dipa(dipa), .enb(enb), .rstramb(rstramb), .rstregb(rstregb), .regceb(regceb), .addrb(addrb), .web(web), .dib(dib), .dipb(dipb), .doa(doa), .dopa(dopa), .dob(dob), .dopb(dopb), .mode(mode), .gsr(gsr));
endmodule
