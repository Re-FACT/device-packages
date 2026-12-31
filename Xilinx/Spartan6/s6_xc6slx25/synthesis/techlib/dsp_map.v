// DSP inference of s6_xc6slx9. Yosys maps multipliers to the DSP48A1 of Spartan-6
// and packs registers, pre-adder, post-adder and cascades into it with its own
// passes; this file then turns that cell into the DSP48A1 of the device.

`ifdef S6_XILINX_STUB
// the ports and parameters Yosys works with
(* blackbox *)
module DSP48A1 (
  input [17:0] A, B, D, BCIN,
  input [47:0] C, PCIN,
  input [7:0] OPMODE,
  input CARRYIN, CLK, CEA, CEB, CEC, CECARRYIN, CED, CEM, CEOPMODE, CEP,
  input RSTA, RSTB, RSTC, RSTCARRYIN, RSTD, RSTM, RSTOPMODE, RSTP,
  output [17:0] BCOUT,
  output CARRYOUT, CARRYOUTF,
  output [35:0] M,
  output [47:0] P, PCOUT
);
  parameter A0REG = 0;
  parameter A1REG = 1;
  parameter B0REG = 0;
  parameter B1REG = 1;
  parameter CREG = 1;
  parameter DREG = 1;
  parameter MREG = 1;
  parameter PREG = 1;
  parameter OPMODEREG = 1;
  parameter CARRYINREG = 1;
  parameter CARRYOUTREG = 1;
  parameter CARRYINSEL = "OPMODE5";
  parameter RSTTYPE = "SYNC";
endmodule
`else
module \$__S6_XIL_DSP (
  input [17:0] A, B, D, BCIN,
  input [47:0] C, PCIN,
  input [7:0] OPMODE,
  input CARRYIN, CLK, CEA, CEB, CEC, CECARRYIN, CED, CEM, CEOPMODE, CEP,
  input RSTA, RSTB, RSTC, RSTCARRYIN, RSTD, RSTM, RSTOPMODE, RSTP,
  output [17:0] BCOUT,
  output CARRYOUT, CARRYOUTF,
  output [35:0] M,
  output [47:0] P, PCOUT
);
  parameter A0REG = 0;
  parameter A1REG = 1;
  parameter B0REG = 0;
  parameter B1REG = 1;
  parameter CREG = 1;
  parameter DREG = 1;
  parameter MREG = 1;
  parameter PREG = 1;
  parameter OPMODEREG = 1;
  parameter CARRYINREG = 1;
  parameter CARRYOUTREG = 1;
  parameter CARRYINSEL = "OPMODE5";
  parameter RSTTYPE = "SYNC";

  // The cascade inputs are not routed, so they are only connected when used. Yosys
  // cascades B of Spartan-6 by wiring it to BCOUT of the slice below; the script
  // marks such a cell, and here it takes BCIN.
  parameter S6_B_CASCADE = 0;
  parameter _TECHMAP_CONSTMSK_OPMODE_ = 0;
  parameter _TECHMAP_CONSTVAL_OPMODE_ = 0;
  localparam FROM_PCIN = &_TECHMAP_CONSTMSK_OPMODE_[3:2] && _TECHMAP_CONSTVAL_OPMODE_[3:2] == 2'b01;
  localparam FROM_BCIN = S6_B_CASCADE != 0;

  // MODE, first bit first: the registers, then the two cascade selects
  localparam [12:0] MODE = {A0REG != 0, A1REG != 0, B0REG != 0, B1REG != 0, CREG != 0, DREG != 0, MREG != 0,
                            PREG != 0, OPMODEREG != 0, CARRYINREG != 0, 1'b0, FROM_BCIN, 1'b0};

  wire [17:0] b = FROM_BCIN ? 18'b0 : B;
  generate if (FROM_PCIN && FROM_BCIN) begin : c11
    DSP48A1 #(.MODE(MODE)) _TECHMAP_REPLACE_ (.clk(CLK), .a(A), .b(b), .c(C), .d(D), .opmode(OPMODE),
      .pcin(PCIN), .bcin(B), .m(M), .p(P), .carryoutf(CARRYOUTF), .pcout(PCOUT), .bcout(BCOUT),
      .cea((A0REG || A1REG) ? CEA : 1'b1), .ceb((B0REG || B1REG) ? CEB : 1'b1), .cec((CREG) ? CEC : 1'b1), .ced((DREG) ? CED : 1'b1), .cem((MREG) ? CEM : 1'b1), .cep((PREG) ? CEP : 1'b1), .ceopmode((OPMODEREG) ? CEOPMODE : 1'b1), .cecarryin((CARRYINREG) ? CECARRYIN : 1'b1), .rsta((A0REG || A1REG) ? RSTA : 1'b0), .rstb((B0REG || B1REG) ? RSTB : 1'b0), .rstc((CREG) ? RSTC : 1'b0), .rstd((DREG) ? RSTD : 1'b0), .rstm((MREG) ? RSTM : 1'b0), .rstp((PREG) ? RSTP : 1'b0), .rstopmode((OPMODEREG) ? RSTOPMODE : 1'b0), .rstcarryin((CARRYINREG) ? RSTCARRYIN : 1'b0));
  end else if (FROM_PCIN && !FROM_BCIN) begin : c10
    DSP48A1 #(.MODE(MODE)) _TECHMAP_REPLACE_ (.clk(CLK), .a(A), .b(b), .c(C), .d(D), .opmode(OPMODE),
      .pcin(PCIN), .m(M), .p(P), .carryoutf(CARRYOUTF), .pcout(PCOUT), .bcout(BCOUT),
      .cea((A0REG || A1REG) ? CEA : 1'b1), .ceb((B0REG || B1REG) ? CEB : 1'b1), .cec((CREG) ? CEC : 1'b1), .ced((DREG) ? CED : 1'b1), .cem((MREG) ? CEM : 1'b1), .cep((PREG) ? CEP : 1'b1), .ceopmode((OPMODEREG) ? CEOPMODE : 1'b1), .cecarryin((CARRYINREG) ? CECARRYIN : 1'b1), .rsta((A0REG || A1REG) ? RSTA : 1'b0), .rstb((B0REG || B1REG) ? RSTB : 1'b0), .rstc((CREG) ? RSTC : 1'b0), .rstd((DREG) ? RSTD : 1'b0), .rstm((MREG) ? RSTM : 1'b0), .rstp((PREG) ? RSTP : 1'b0), .rstopmode((OPMODEREG) ? RSTOPMODE : 1'b0), .rstcarryin((CARRYINREG) ? RSTCARRYIN : 1'b0));
  end else if (!FROM_PCIN && FROM_BCIN) begin : c01
    DSP48A1 #(.MODE(MODE)) _TECHMAP_REPLACE_ (.clk(CLK), .a(A), .b(b), .c(C), .d(D), .opmode(OPMODE),
      .bcin(B), .m(M), .p(P), .carryoutf(CARRYOUTF), .pcout(PCOUT), .bcout(BCOUT),
      .cea((A0REG || A1REG) ? CEA : 1'b1), .ceb((B0REG || B1REG) ? CEB : 1'b1), .cec((CREG) ? CEC : 1'b1), .ced((DREG) ? CED : 1'b1), .cem((MREG) ? CEM : 1'b1), .cep((PREG) ? CEP : 1'b1), .ceopmode((OPMODEREG) ? CEOPMODE : 1'b1), .cecarryin((CARRYINREG) ? CECARRYIN : 1'b1), .rsta((A0REG || A1REG) ? RSTA : 1'b0), .rstb((B0REG || B1REG) ? RSTB : 1'b0), .rstc((CREG) ? RSTC : 1'b0), .rstd((DREG) ? RSTD : 1'b0), .rstm((MREG) ? RSTM : 1'b0), .rstp((PREG) ? RSTP : 1'b0), .rstopmode((OPMODEREG) ? RSTOPMODE : 1'b0), .rstcarryin((CARRYINREG) ? RSTCARRYIN : 1'b0));
  end else if (!FROM_PCIN && !FROM_BCIN) begin : c00
    DSP48A1 #(.MODE(MODE)) _TECHMAP_REPLACE_ (.clk(CLK), .a(A), .b(b), .c(C), .d(D), .opmode(OPMODE),
      .m(M), .p(P), .carryoutf(CARRYOUTF), .pcout(PCOUT), .bcout(BCOUT),
      .cea((A0REG || A1REG) ? CEA : 1'b1), .ceb((B0REG || B1REG) ? CEB : 1'b1), .cec((CREG) ? CEC : 1'b1), .ced((DREG) ? CED : 1'b1), .cem((MREG) ? CEM : 1'b1), .cep((PREG) ? CEP : 1'b1), .ceopmode((OPMODEREG) ? CEOPMODE : 1'b1), .cecarryin((CARRYINREG) ? CECARRYIN : 1'b1), .rsta((A0REG || A1REG) ? RSTA : 1'b0), .rstb((B0REG || B1REG) ? RSTB : 1'b0), .rstc((CREG) ? RSTC : 1'b0), .rstd((DREG) ? RSTD : 1'b0), .rstm((MREG) ? RSTM : 1'b0), .rstp((PREG) ? RSTP : 1'b0), .rstopmode((OPMODEREG) ? RSTOPMODE : 1'b0), .rstcarryin((CARRYINREG) ? RSTCARRYIN : 1'b0));
  end endgenerate
endmodule
`endif
