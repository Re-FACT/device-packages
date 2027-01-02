//-------------------------------------------
// DSP48E1: 25-bit pre-adder, 25 x 18 signed multiplier, 48-bit ALU and pattern
// detector, after UG479. Written for this model; not a vendor netlist.
//
// Bit n of a word is element n of its port, and of its field in mode.
// mode[0:1]    AREG: 0, 1, 2           mode[2]   ACASCREG is 1 where AREG is 2
// mode[3]      A_INPUT: 1 the cascade ACIN
// mode[4:7]    the same for B
// mode[8..17]  a register is used: C D AD INMODE M OPMODE CARRYINSEL CARRYIN
//              ALUMODE P
// mode[18]     USE_DPORT
// mode[19:20]  USE_SIMD: 0 ONE48, 1 TWO24, 2 FOUR12
// mode[21]     SEL_PATTERN: 0 PATTERN, 1 C
// mode[22:23]  SEL_MASK: 0 MASK, 1 C, 2 ROUNDING_MODE1, 3 ROUNDING_MODE2
// mode[24:25]  AUTORESET_PATDET: 0 none, 1 RESET_MATCH, 2 RESET_NOT_MATCH
// mode[26:42]  inverted pins: ALUMODE[0:3], INMODE[0:4], OPMODE[0:6], CARRYIN
// mode[43:90]  PATTERN                 mode[91:138] MASK
//
// The two bit codes are most significant bit first. CARRYOUT bits that UG479
// calls invalid in a mode are not masked here.
//-------------------------------------------
`timescale 1ns / 1ps

module s7_dsp48e1 (
  input clk, input gsr,
  input [0:29] a, input [0:17] b, input [0:47] c, input [0:24] d,
  input [0:6] opmode, input [0:3] alumode, input [0:4] inmode, input [0:2] carryinsel, input carryin,
  input cea1, input cea2, input ceb1, input ceb2, input cec, input ced, input cead, input cem, input cep,
  input cectrl, input cecarryin, input cealumode, input ceinmode,
  input rsta, input rstb, input rstc, input rstd, input rstm, input rstp,
  input rstctrl, input rstallcarryin, input rstalumode, input rstinmode,
  output [0:47] p, output [0:3] carryout,
  output patterndetect, output patternbdetect, output overflow, output underflow,
  input [0:29] acin, input [0:17] bcin, input [0:47] pcin, input carrycascin, input multsignin,
  output [0:29] acout, output [0:17] bcout, output [0:47] pcout, output carrycascout, output multsignout,
  input [0:138] mode
);
  // the ports and fields with bit n at index n of a descending vector
  wire [29:0] va, vacin;
  wire [17:0] vb, vbcin;
  wire [47:0] vc, vpcin, pattern, fixed_mask;
  wire [24:0] vd;
  wire [6:0] vop;
  wire [3:0] valu;
  wire [4:0] vin;
  wire [2:0] vsel = {carryinsel[2], carryinsel[1], carryinsel[0]};
  wire vcin = carryin ^ mode[42];
  genvar g;
  generate
    for (g = 0; g < 30; g = g + 1) begin : g30 assign va[g] = a[g]; assign vacin[g] = acin[g]; end
    for (g = 0; g < 18; g = g + 1) begin : g18 assign vb[g] = b[g]; assign vbcin[g] = bcin[g]; end
    for (g = 0; g < 25; g = g + 1) begin : g25 assign vd[g] = d[g]; end
    for (g = 0; g < 48; g = g + 1) begin : g48
      assign vc[g] = c[g]; assign vpcin[g] = pcin[g];
      assign pattern[g] = mode[43 + g]; assign fixed_mask[g] = mode[91 + g];
    end
    for (g = 0; g < 4; g = g + 1) begin : g4 assign valu[g] = alumode[g] ^ mode[26 + g]; end
    for (g = 0; g < 5; g = g + 1) begin : g5 assign vin[g] = inmode[g] ^ mode[30 + g]; end
    for (g = 0; g < 7; g = g + 1) begin : g7 assign vop[g] = opmode[g] ^ mode[35 + g]; end
  endgenerate

  reg [29:0] a1q, a2q;
  reg [17:0] b1q, b2q;
  reg [47:0] cq, pq;
  reg [24:0] dq, adq;
  reg [42:0] mq;
  reg [6:0] opq;
  reg [3:0] aluq, coq;
  reg [4:0] inq;
  reg [2:0] selq;
  reg ciq, roundq, cascq, signq, det1, det2, detb1, detb2;

  // operands
  wire [4:0] in = mode[11] ? inq : vin;
  wire [29:0] asel = mode[3] ? vacin : va;
  wire [17:0] bsel = mode[7] ? vbcin : vb;
  wire [29:0] a2 = mode[0] || mode[1] ? a2q : asel;
  wire [17:0] b2 = mode[4] || mode[5] ? b2q : bsel;
  wire [47:0] cc = mode[8] ? cq : vc;
  wire [24:0] dd = mode[9] ? dq : vd;
  wire [24:0] again = in[1] ? 25'b0 : in[0] ? a1q[24:0] : a2[24:0];
  wire [24:0] dgain = in[2] ? dd : 25'b0;
  wire [24:0] sum_ad = in[3] ? dgain - again : dgain + again;
  wire [24:0] ad = mode[10] ? adq : sum_ad;
  wire signed [24:0] fa = mode[18] ? ad : again;
  wire signed [17:0] fb = in[4] ? b1q : b2;
  wire signed [42:0] times = fa * fb;
  wire [42:0] product = mode[19] || mode[20] ? 43'b0 : times;      // no multiplier with SIMD
  wire [42:0] mm = mode[12] ? mq : product;

  // the inputs of the ALU
  wire [6:0] op = mode[13] ? opq : vop;
  wire [3:0] alu = mode[16] ? aluq : valu;
  wire [2:0] sel = mode[14] ? selq : vsel;
  wire [47:0] pout;
  wire cascade;
  wire [47:0] x = op[1:0] == 0 ? 48'b0 : op[1:0] == 1 ? {{5{mm[42]}}, mm} : op[1:0] == 2 ? pout : {a2, b2};
  wire [47:0] y = op[3:2] == 3 ? cc : op[3:2] == 2 ? {48{op[6:4] == 4 ? multsignin : 1'b1}} : 48'b0;
  wire [47:0] z = op[6:4] == 1 ? vpcin : op[6:4] == 2 || op[6:4] == 4 ? pout : op[6:4] == 3 ? cc
                : op[6:4] == 5 ? {{17{vpcin[47]}}, vpcin[47:17]}
                : op[6:4] >= 6 ? {{17{pout[47]}}, pout[47:17]} : 48'b0;
  wire round = fa[24] ~^ fb[17];
  wire [7:0] carries = {pout[47], mode[12] ? roundq : round, ~pout[47], cascade,
                        vpcin[47], carrycascin, ~vpcin[47], mode[15] ? ciq : vcin};
  wire cin = carries[sel] && alu[3:2] == 0;

  // A + B + C as a sum and a carry word; the logic functions are one of the two
  wire [47:0] zz = alu[0] ? ~z : z;
  wire [47:0] sum3 = x ^ y ^ zz, maj3 = (x & y) | (x & zz) | (y & zz);
  wire [47:0] s = alu[3] ? maj3 : sum3, k = alu[2] ? 48'b0 : maj3;
  wire four = mode[19], two = mode[20];
  wire [12:0] s0 = {k[10:0], cin} + s[11:0];
  wire [12:0] s1 = {k[22:12], !four && k[11]} + s[23:12] + (!four && s0[12]);
  wire [12:0] s2 = {k[34:24], !four && !two && k[23]} + s[35:24] + (!four && !two && s1[12]);
  wire [13:0] s3 = {k[47:36], !four && k[35]} + s[47:36] + (!four && s2[12]);
  wire [47:0] raw = {s3[11:0], s2[11:0], s1[11:0], s0[11:0]};
  wire [47:0] result = alu[1] ? ~raw : raw;
  wire [3:0] co = {s3[12], k[35] ^ s2[12], k[23] ^ s1[12], k[11] ^ s0[12]} ^ {4{alu[0] && alu[1]}};
  wire sign = op[6:4] == 4 ? multsignin : mm[42];

  // pattern detector
  wire [47:0] want = mode[21] ? cc : pattern;
  wire [47:0] skip = !mode[22] ? (mode[23] ? cc : fixed_mask) : mode[23] ? ~cc << 2 : ~cc << 1;
  wire det = &(~(want ^ result) | skip), detb = &((want ^ result) | skip);
  wire auto = mode[25] && det1 || mode[24] && det2 && !det1;

  assign pout = mode[17] ? pq : result;
  assign cascade = mode[17] ? cascq : s3[12];

  always @(posedge clk or posedge gsr)
    if (gsr) begin
      a1q <= 0; a2q <= 0; b1q <= 0; b2q <= 0; cq <= 0; dq <= 0; adq <= 0; mq <= 0; pq <= 0;
      opq <= 0; aluq <= 0; inq <= 0; selq <= 0; ciq <= 0; roundq <= 0;
      coq <= 0; cascq <= 0; signq <= 0; det1 <= 0; det2 <= 0; detb1 <= 0; detb2 <= 0;
    end else begin
      if (rsta) begin a1q <= 0; a2q <= 0; end
      else begin if (cea1) a1q <= asel; if (cea2) a2q <= mode[0] ? a1q : asel; end
      if (rstb) begin b1q <= 0; b2q <= 0; end
      else begin if (ceb1) b1q <= bsel; if (ceb2) b2q <= mode[4] ? b1q : bsel; end
      if (rstc) cq <= 0; else if (cec) cq <= vc;
      if (rstd) dq <= 0; else if (ced) dq <= vd;
      if (rstd) adq <= 0; else if (cead) adq <= sum_ad;
      if (rstm) mq <= 0; else if (cem) mq <= product;
      if (rstinmode) inq <= 0; else if (ceinmode) inq <= vin;
      if (rstalumode) aluq <= 0; else if (cealumode) aluq <= valu;
      if (rstctrl) begin opq <= 0; selq <= 0; end else if (cectrl) begin opq <= vop; selq <= vsel; end
      if (rstallcarryin) ciq <= 0; else if (cecarryin) ciq <= vcin;
      if (rstallcarryin) roundq <= 0; else if (cem) roundq <= round;
      if (rstp || auto) begin
        pq <= 0; coq <= 0; cascq <= 0; signq <= 0; det1 <= 0; det2 <= 0; detb1 <= 0; detb2 <= 0;
      end else if (cep) begin
        pq <= result; coq <= co; cascq <= s3[12]; signq <= sign;
        det1 <= det; det2 <= det1; detb1 <= detb; detb2 <= detb1;
      end
    end

  wire [29:0] acascade = mode[2] ? a1q : a2;
  wire [17:0] bcascade = mode[6] ? b1q : b2;
  wire [3:0] carry = mode[17] ? coq : co;
  generate
    for (g = 0; g < 48; g = g + 1) begin : op48 assign p[g] = pout[g]; assign pcout[g] = pout[g]; end
    for (g = 0; g < 30; g = g + 1) begin : oa assign acout[g] = acascade[g]; end
    for (g = 0; g < 18; g = g + 1) begin : ob assign bcout[g] = bcascade[g]; end
    for (g = 0; g < 4; g = g + 1) begin : oc assign carryout[g] = carry[g]; end
  endgenerate
  assign carrycascout = cascade;
  assign multsignout = mode[17] ? signq : sign;
  assign patterndetect = mode[17] ? det1 : det;
  assign patternbdetect = mode[17] ? detb1 : detb;
  assign overflow = det2 && !det1 && !detb1;
  assign underflow = detb2 && !det1 && !detb1;
endmodule

module s7_dsp48e1_block (input [0:0] clk, input [0:0] gsr, input [0:29] a, input [0:17] b, input [0:47] c, input [0:24] d, input [0:6] opmode, input [0:3] alumode, input [0:4] inmode, input [0:2] carryinsel, input [0:0] carryin, input [0:0] cea1, input [0:0] cea2, input [0:0] ceb1, input [0:0] ceb2, input [0:0] cec, input [0:0] ced, input [0:0] cead, input [0:0] cem, input [0:0] cep, input [0:0] cectrl, input [0:0] cecarryin, input [0:0] cealumode, input [0:0] ceinmode, input [0:0] rsta, input [0:0] rstb, input [0:0] rstc, input [0:0] rstd, input [0:0] rstm, input [0:0] rstp, input [0:0] rstctrl, input [0:0] rstallcarryin, input [0:0] rstalumode, input [0:0] rstinmode, input [0:29] acin, input [0:17] bcin, input [0:47] pcin, input [0:0] carrycascin, input [0:0] multsignin, output [0:47] p, output [0:3] carryout, output [0:0] patterndetect, output [0:0] patternbdetect, output [0:0] overflow, output [0:0] underflow, output [0:29] acout, output [0:17] bcout, output [0:47] pcout, output [0:0] carrycascout, output [0:0] multsignout, input [0:138] mode);
  s7_dsp48e1 cell_i (.clk(clk), .a(a), .b(b), .c(c), .d(d), .opmode(opmode), .alumode(alumode), .inmode(inmode), .carryinsel(carryinsel), .carryin(carryin), .cea1(cea1), .cea2(cea2), .ceb1(ceb1), .ceb2(ceb2), .cec(cec), .ced(ced), .cead(cead), .cem(cem), .cep(cep), .cectrl(cectrl), .cecarryin(cecarryin), .cealumode(cealumode), .ceinmode(ceinmode), .rsta(rsta), .rstb(rstb), .rstc(rstc), .rstd(rstd), .rstm(rstm), .rstp(rstp), .rstctrl(rstctrl), .rstallcarryin(rstallcarryin), .rstalumode(rstalumode), .rstinmode(rstinmode), .acin(acin), .bcin(bcin), .pcin(pcin), .carrycascin(carrycascin), .multsignin(multsignin), .p(p), .carryout(carryout), .patterndetect(patterndetect), .patternbdetect(patternbdetect), .overflow(overflow), .underflow(underflow), .acout(acout), .bcout(bcout), .pcout(pcout), .carrycascout(carrycascout), .multsignout(multsignout), .mode(mode), .gsr(gsr));
endmodule
