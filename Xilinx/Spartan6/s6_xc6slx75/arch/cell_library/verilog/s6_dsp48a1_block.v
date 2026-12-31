//-------------------------------------------
// Spartan-6 DSP48A1: pre-adder, 18 x 18 signed multiplier and 48-bit
// adder/accumulator, after UG389. Written for this model; not a vendor netlist.
//
// mode[0..10]  a register is used: A0 A1 B0 B1 C D M P OPMODE CARRYIN CARRYOUT
// mode[11]     B_INPUT: 0 the B pins, 1 the cascade BCIN
// mode[12]     CARRYINSEL: 0 OPMODE[5], 1 the cascade CARRYIN
//
// opmode[1:0]  X: 0 zero, 1 M, 2 P, 3 {D[11:0], A[17:0], B[17:0]}
// opmode[3:2]  Z: 0 zero, 1 PCIN, 2 P, 3 C
// opmode[4]    use the pre-adder     opmode[5]  carry in
// opmode[6]    pre-adder subtracts   opmode[7]  post-adder subtracts
//
// Resets are synchronous (RSTTYPE ASYNC is not modelled). CARRYOUTF repeats
// CARRYOUT for the fabric.
//-------------------------------------------
`timescale 1ns / 1ps

module s6_dsp48a1 (
  input clk,
  input [0:17] a, input [0:17] b, input [0:47] c, input [0:17] d, input [0:7] opmode,
  input cea, input ceb, input cec, input ced, input cem, input cep, input ceopmode, input cecarryin,
  input rsta, input rstb, input rstc, input rstd, input rstm, input rstp, input rstopmode, input rstcarryin,
  input [0:17] bcin, input [0:47] pcin, input carryin,
  output [0:35] m, output [0:47] p, output carryoutf,
  output [0:17] bcout, output [0:47] pcout, output carryout,
  input gsr,
  input [0:12] mode
);
  wire [17:0] va, vb, vd, vbcin;
  wire [47:0] vc, vpcin;
  wire [7:0] vop;
  genvar g;
  generate
    for (g = 0; g < 18; g = g + 1) begin : g18
      assign va[g] = a[g]; assign vb[g] = b[g]; assign vd[g] = d[g]; assign vbcin[g] = bcin[g];
    end
    for (g = 0; g < 48; g = g + 1) begin : g48 assign vc[g] = c[g]; assign vpcin[g] = pcin[g]; end
    for (g = 0; g < 8; g = g + 1) begin : g8 assign vop[g] = opmode[g]; end
  endgenerate

  reg [17:0] a0q = 0, a1q = 0, b0q = 0, b1q = 0, dq = 0;
  reg [47:0] cq = 0, pq = 0;
  reg [35:0] mq = 0;
  reg [7:0] opq = 0;
  reg ciq = 0, coq = 0;

  wire [7:0] op = mode[8] ? opq : vop;
  wire [17:0] bsel = mode[11] ? vbcin : vb;
  wire [17:0] a0 = mode[0] ? a0q : va;
  wire [17:0] b0 = mode[2] ? b0q : bsel;
  wire [17:0] dd = mode[5] ? dq : vd;
  wire [47:0] cc = mode[4] ? cq : vc;
  wire [17:0] pre = op[6] ? dd - b0 : dd + b0;
  wire [17:0] bmux = op[4] ? pre : b0;
  wire [17:0] a1 = mode[1] ? a1q : a0;
  wire [17:0] b1 = mode[3] ? b1q : bmux;
  wire signed [35:0] product = $signed(a1) * $signed(b1);
  wire [35:0] mm = mode[6] ? mq : product;
  wire cin_sel = mode[12] ? carryin : op[5];
  wire cin = mode[9] ? ciq : cin_sel;

  wire [47:0] pout;
  wire [47:0] x = op[1:0] == 0 ? 48'b0 : op[1:0] == 1 ? {{12{mm[35]}}, mm}
                : op[1:0] == 2 ? pout : {dd[11:0], a1, b1};
  wire [47:0] z = op[3:2] == 0 ? 48'b0 : op[3:2] == 1 ? vpcin : op[3:2] == 2 ? pout : cc;
  wire [48:0] sum = op[7] ? {1'b0, z} - ({1'b0, x} + cin) : {1'b0, z} + {1'b0, x} + cin;
  assign pout = mode[7] ? pq : sum[47:0];
  wire co = mode[10] ? coq : sum[48];

  always @(posedge clk or posedge gsr)
    if (gsr) begin
      a0q <= 0; a1q <= 0; b0q <= 0; b1q <= 0; cq <= 0; dq <= 0; mq <= 0; pq <= 0;
      opq <= 0; ciq <= 0; coq <= 0;
    end else begin
      if (rsta) begin a0q <= 0; a1q <= 0; end else if (cea) begin a0q <= va; a1q <= a0; end
      if (rstb) begin b0q <= 0; b1q <= 0; end else if (ceb) begin b0q <= bsel; b1q <= bmux; end
      if (rstc) cq <= 0; else if (cec) cq <= vc;
      if (rstd) dq <= 0; else if (ced) dq <= vd;
      if (rstm) mq <= 0; else if (cem) mq <= product;
      if (rstp) pq <= 0; else if (cep) pq <= sum[47:0];
      if (rstopmode) opq <= 0; else if (ceopmode) opq <= vop;
      if (rstcarryin) begin ciq <= 0; coq <= 0; end
      else if (cecarryin) begin ciq <= cin_sel; coq <= sum[48]; end
    end

  generate
    for (g = 0; g < 36; g = g + 1) begin : om assign m[g] = mm[g]; end
    for (g = 0; g < 48; g = g + 1) begin : opo assign p[g] = pout[g]; assign pcout[g] = pout[g]; end
    for (g = 0; g < 18; g = g + 1) begin : ob assign bcout[g] = b1[g]; end
  endgenerate
  assign carryout = co;
  assign carryoutf = co;
endmodule

module s6_dsp48a1_block (input [0:0] clk, input [0:0] gsr, input [0:17] a, input [0:17] b, input [0:47] c, input [0:17] d, input [0:7] opmode, input [0:0] cea, input [0:0] ceb, input [0:0] cec, input [0:0] ced, input [0:0] cem, input [0:0] cep, input [0:0] ceopmode, input [0:0] cecarryin, input [0:0] rsta, input [0:0] rstb, input [0:0] rstc, input [0:0] rstd, input [0:0] rstm, input [0:0] rstp, input [0:0] rstopmode, input [0:0] rstcarryin, input [0:17] bcin, input [0:47] pcin, input [0:0] carryin, output [0:35] m, output [0:47] p, output [0:0] carryoutf, output [0:17] bcout, output [0:47] pcout, output [0:0] carryout, input [0:12] mode);
  s6_dsp48a1 cell_i (.clk(clk), .a(a), .b(b), .c(c), .d(d), .opmode(opmode), .cea(cea), .ceb(ceb), .cec(cec), .ced(ced), .cem(cem), .cep(cep), .ceopmode(ceopmode), .cecarryin(cecarryin), .rsta(rsta), .rstb(rstb), .rstc(rstc), .rstd(rstd), .rstm(rstm), .rstp(rstp), .rstopmode(rstopmode), .rstcarryin(rstcarryin), .bcin(bcin), .pcin(pcin), .carryin(carryin), .m(m), .p(p), .carryoutf(carryoutf), .bcout(bcout), .pcout(pcout), .carryout(carryout), .mode(mode), .gsr(gsr));
endmodule
