// DSP inference of the Spartan-7 packages. Yosys maps multipliers to the DSP48E1 of
// Xilinx and packs registers, pre-adder, post-adder and cascades into it with its own
// passes; this file then turns that cell into the DSP48E1 of the device.

`ifdef S7_XILINX_STUB
// the ports and parameters Yosys works with
(* blackbox *)
module DSP48E1 (
  input [29:0] A,
  input [29:0] ACIN,
  input [3:0] ALUMODE,
  input [17:0] B,
  input [17:0] BCIN,
  input [47:0] C,
  input CARRYCASCIN,
  input CARRYIN,
  input [2:0] CARRYINSEL,
  input CEA1,
  input CEA2,
  input CEAD,
  input CEALUMODE,
  input CEB1,
  input CEB2,
  input CEC,
  input CECARRYIN,
  input CECTRL,
  input CED,
  input CEINMODE,
  input CEM,
  input CEP,
  input CLK,
  input [24:0] D,
  input [4:0] INMODE,
  input MULTSIGNIN,
  input [6:0] OPMODE,
  input [47:0] PCIN,
  input RSTA,
  input RSTALLCARRYIN,
  input RSTALUMODE,
  input RSTB,
  input RSTC,
  input RSTCTRL,
  input RSTD,
  input RSTINMODE,
  input RSTM,
  input RSTP,
  output [29:0] ACOUT,
  output [17:0] BCOUT,
  output CARRYCASCOUT,
  output [3:0] CARRYOUT,
  output MULTSIGNOUT,
  output OVERFLOW,
  output [47:0] P,
  output PATTERNBDETECT,
  output PATTERNDETECT,
  output [47:0] PCOUT,
  output UNDERFLOW
);
  parameter ACASCREG = 1;
  parameter ADREG = 1;
  parameter ALUMODEREG = 1;
  parameter AREG = 1;
  parameter BCASCREG = 1;
  parameter BREG = 1;
  parameter CARRYINREG = 1;
  parameter CARRYINSELREG = 1;
  parameter CREG = 1;
  parameter DREG = 1;
  parameter INMODEREG = 1;
  parameter MREG = 1;
  parameter OPMODEREG = 1;
  parameter PREG = 1;
  parameter AUTORESET_PATDET = "NO_RESET";
  parameter A_INPUT = "DIRECT";
  parameter B_INPUT = "DIRECT";
  parameter SEL_MASK = "MASK";
  parameter SEL_PATTERN = "PATTERN";
  parameter USE_DPORT = "FALSE";
  parameter USE_MULT = "MULTIPLY";
  parameter USE_PATTERN_DETECT = "NO_PATDET";
  parameter USE_SIMD = "ONE48";
  parameter [47:0] MASK = 48'h3FFFFFFFFFFF;
  parameter [47:0] PATTERN = 48'h000000000000;
endmodule
`else
module \$__S7_XIL_DSP (
  input [29:0] A,
  input [29:0] ACIN,
  input [3:0] ALUMODE,
  input [17:0] B,
  input [17:0] BCIN,
  input [47:0] C,
  input CARRYCASCIN,
  input CARRYIN,
  input [2:0] CARRYINSEL,
  input CEA1,
  input CEA2,
  input CEAD,
  input CEALUMODE,
  input CEB1,
  input CEB2,
  input CEC,
  input CECARRYIN,
  input CECTRL,
  input CED,
  input CEINMODE,
  input CEM,
  input CEP,
  input CLK,
  input [24:0] D,
  input [4:0] INMODE,
  input MULTSIGNIN,
  input [6:0] OPMODE,
  input [47:0] PCIN,
  input RSTA,
  input RSTALLCARRYIN,
  input RSTALUMODE,
  input RSTB,
  input RSTC,
  input RSTCTRL,
  input RSTD,
  input RSTINMODE,
  input RSTM,
  input RSTP,
  output [29:0] ACOUT,
  output [17:0] BCOUT,
  output CARRYCASCOUT,
  output [3:0] CARRYOUT,
  output MULTSIGNOUT,
  output OVERFLOW,
  output [47:0] P,
  output PATTERNBDETECT,
  output PATTERNDETECT,
  output [47:0] PCOUT,
  output UNDERFLOW
);
  parameter ACASCREG = 1;
  parameter ADREG = 1;
  parameter ALUMODEREG = 1;
  parameter AREG = 1;
  parameter BCASCREG = 1;
  parameter BREG = 1;
  parameter CARRYINREG = 1;
  parameter CARRYINSELREG = 1;
  parameter CREG = 1;
  parameter DREG = 1;
  parameter INMODEREG = 1;
  parameter MREG = 1;
  parameter OPMODEREG = 1;
  parameter PREG = 1;
  parameter AUTORESET_PATDET = "NO_RESET";
  parameter A_INPUT = "DIRECT";
  parameter B_INPUT = "DIRECT";
  parameter SEL_MASK = "MASK";
  parameter SEL_PATTERN = "PATTERN";
  parameter USE_DPORT = "FALSE";
  parameter USE_MULT = "MULTIPLY";
  parameter USE_PATTERN_DETECT = "NO_PATDET";
  parameter USE_SIMD = "ONE48";
  parameter [47:0] MASK = 48'h3FFFFFFFFFFF;
  parameter [47:0] PATTERN = 48'h000000000000;

  // these stay as they are for a port without a connection, which counts as 0
  parameter [3:0] _TECHMAP_CONSTMSK_ALUMODE_ = {4{1'b1}};
  parameter [3:0] _TECHMAP_CONSTVAL_ALUMODE_ = 0;
  parameter [4:0] _TECHMAP_CONSTMSK_INMODE_ = {5{1'b1}};
  parameter [4:0] _TECHMAP_CONSTVAL_INMODE_ = 0;
  parameter [6:0] _TECHMAP_CONSTMSK_OPMODE_ = {7{1'b1}};
  parameter [6:0] _TECHMAP_CONSTVAL_OPMODE_ = 0;
  parameter [0:0] _TECHMAP_CONSTMSK_CARRYIN_ = {1{1'b1}};
  parameter [0:0] _TECHMAP_CONSTVAL_CARRYIN_ = 0;
  parameter [2:0] _TECHMAP_CONSTMSK_CARRYINSEL_ = {3{1'b1}};
  parameter [2:0] _TECHMAP_CONSTVAL_CARRYINSEL_ = 0;
  parameter [47:0] _TECHMAP_CONSTMSK_PCIN_ = {48{1'b1}};
  parameter [47:0] _TECHMAP_CONSTVAL_PCIN_ = 0;
  parameter [0:0] _TECHMAP_CONSTMSK_CARRYCASCIN_ = {1{1'b1}};
  parameter [0:0] _TECHMAP_CONSTVAL_CARRYCASCIN_ = 0;
  parameter [0:0] _TECHMAP_CONSTMSK_MULTSIGNIN_ = {1{1'b1}};
  parameter [0:0] _TECHMAP_CONSTVAL_MULTSIGNIN_ = 0;
  parameter _TECHMAP_CONSTMSK_CLK_ = 1;
  parameter _TECHMAP_CONSTMSK_CEA1_ = 0;
  parameter _TECHMAP_CONSTVAL_CEA1_ = 0;
  parameter _TECHMAP_CONSTMSK_CEA2_ = 0;
  parameter _TECHMAP_CONSTVAL_CEA2_ = 0;
  parameter _TECHMAP_CONSTMSK_CEAD_ = 0;
  parameter _TECHMAP_CONSTVAL_CEAD_ = 0;
  parameter _TECHMAP_CONSTMSK_CEALUMODE_ = 0;
  parameter _TECHMAP_CONSTVAL_CEALUMODE_ = 0;
  parameter _TECHMAP_CONSTMSK_CEB1_ = 0;
  parameter _TECHMAP_CONSTVAL_CEB1_ = 0;
  parameter _TECHMAP_CONSTMSK_CEB2_ = 0;
  parameter _TECHMAP_CONSTVAL_CEB2_ = 0;
  parameter _TECHMAP_CONSTMSK_CEC_ = 0;
  parameter _TECHMAP_CONSTVAL_CEC_ = 0;
  parameter _TECHMAP_CONSTMSK_CECARRYIN_ = 0;
  parameter _TECHMAP_CONSTVAL_CECARRYIN_ = 0;
  parameter _TECHMAP_CONSTMSK_CECTRL_ = 0;
  parameter _TECHMAP_CONSTVAL_CECTRL_ = 0;
  parameter _TECHMAP_CONSTMSK_CED_ = 0;
  parameter _TECHMAP_CONSTVAL_CED_ = 0;
  parameter _TECHMAP_CONSTMSK_CEINMODE_ = 0;
  parameter _TECHMAP_CONSTVAL_CEINMODE_ = 0;
  parameter _TECHMAP_CONSTMSK_CEM_ = 0;
  parameter _TECHMAP_CONSTVAL_CEM_ = 0;
  parameter _TECHMAP_CONSTMSK_CEP_ = 0;
  parameter _TECHMAP_CONSTVAL_CEP_ = 0;

  // An open pin reads 1, and the control pins have an inversion bit in MODE. So a
  // constant port is left out ("{0{...}}" connects nothing), and so is one that this
  // configuration ignores. The cascade inputs are not routed: they are connected only
  // when used. The resets and CARRYINSEL have no inversion and keep their constant.
  localparam ALUMODE_OPEN = &_TECHMAP_CONSTMSK_ALUMODE_;
  localparam INMODE_OPEN = &_TECHMAP_CONSTMSK_INMODE_;
  localparam OPMODE_OPEN = &_TECHMAP_CONSTMSK_OPMODE_;
  localparam CARRYIN_OPEN = &_TECHMAP_CONSTMSK_CARRYIN_;
  localparam DPORT = USE_DPORT == "TRUE";
  // INMODE[0] and [4] can take the first register of A and B even with one stage
  localparam A1_USED = !(_TECHMAP_CONSTMSK_INMODE_[0] && !_TECHMAP_CONSTVAL_INMODE_[0]);
  localparam B1_USED = !(_TECHMAP_CONSTMSK_INMODE_[4] && !_TECHMAP_CONSTVAL_INMODE_[4]);
  // rounding looks at the operands of the multiplier
  localparam ROUND = !(&_TECHMAP_CONSTMSK_CARRYINSEL_ && _TECHMAP_CONSTVAL_CARRYINSEL_ == 3'b000);
  localparam [6:0] OP0 = _TECHMAP_CONSTMSK_OPMODE_ & ~_TECHMAP_CONSTVAL_OPMODE_;  // known to be 0
  localparam [6:0] OP1 = _TECHMAP_CONSTMSK_OPMODE_ & _TECHMAP_CONSTVAL_OPMODE_;   // known to be 1
  // C is Y = 3 or Z = 3; PCIN is Z = 1 or 5
  localparam USE_C = !(OP0[2] || OP0[3]) || !(OP0[4] || OP0[5] || OP1[6]) || SEL_PATTERN == "C" || SEL_MASK != "MASK";
  localparam USE_PCIN = !(OP0[4] || OP1[5]) && !(&_TECHMAP_CONSTMSK_PCIN_);

  function [47:0] lsb_first(input [47:0] word);
    integer i;
    for (i = 0; i < 48; i = i + 1) lsb_first[47 - i] = word[i];
  endfunction
  function [6:0] inverted(input [6:0] value, input integer width);
    integer i;
    begin
      inverted = 0;
      for (i = 0; i < width; i = i + 1) inverted[width - 1 - i] = !value[i];
    end
  endfunction
  localparam [6:0] INV_ALU = ALUMODE_OPEN ? inverted(_TECHMAP_CONSTVAL_ALUMODE_, 4) : 7'b0;
  localparam [6:0] INV_IN = INMODE_OPEN ? inverted(_TECHMAP_CONSTVAL_INMODE_, 5) : 7'b0;
  localparam [6:0] INV_OP = OPMODE_OPEN ? inverted(_TECHMAP_CONSTVAL_OPMODE_, 7) : 7'b0;
  localparam [6:0] INV_CI = CARRYIN_OPEN ? inverted(_TECHMAP_CONSTVAL_CARRYIN_, 1) : 7'b0;

  // first bit first, as listed in the README of the package
  localparam [1:0] NA = AREG, NB = BREG;
  localparam [138:0] MODE = {
    NA, AREG == 2 && ACASCREG == 1, A_INPUT == "CASCADE", NB, BREG == 2 && BCASCREG == 1, B_INPUT == "CASCADE",
    CREG != 0, DREG != 0, ADREG != 0, INMODEREG != 0, MREG != 0, OPMODEREG != 0, CARRYINSELREG != 0, CARRYINREG != 0,
    ALUMODEREG != 0, PREG != 0, DPORT, USE_SIMD == "FOUR12", USE_SIMD == "TWO24", SEL_PATTERN == "C",
    SEL_MASK == "C" ? 2'b01 : SEL_MASK == "ROUNDING_MODE1" ? 2'b10 : SEL_MASK == "ROUNDING_MODE2" ? 2'b11 : 2'b00,
    AUTORESET_PATDET == "RESET_MATCH" ? 2'b01 : AUTORESET_PATDET == "RESET_NOT_MATCH" ? 2'b10 : 2'b00,
    INV_ALU[3:0], INV_IN[4:0], INV_OP[6:0], INV_CI[0], lsb_first(PATTERN), lsb_first(MASK)};

  // A slice without registers has a constant for its clock, and that has to be 1. VPR takes
  // the net at a clock pin for a clock and does not route it, so every other pin on it stays
  // open, which reads 1.
  wire clock = _TECHMAP_CONSTMSK_CLK_ ? 1'b1 : CLK;

  DSP48E1 #(.MODE(MODE)) _TECHMAP_REPLACE_ (
    .clk(clock),
    .a({(A_INPUT != "CASCADE" ? 1 : 0){A}}),
    .acin({(A_INPUT == "CASCADE" ? 1 : 0){ACIN}}),
    .b({(B_INPUT != "CASCADE" ? 1 : 0){B}}),
    .bcin({(B_INPUT == "CASCADE" ? 1 : 0){BCIN}}),
    .c({(USE_C ? 1 : 0){C}}),
    .d({(DPORT ? 1 : 0){D}}),
    .pcin({(USE_PCIN ? 1 : 0){PCIN}}),
    .carrycascin({(!(&_TECHMAP_CONSTMSK_CARRYCASCIN_) ? 1 : 0){CARRYCASCIN}}),
    .multsignin({(!(&_TECHMAP_CONSTMSK_MULTSIGNIN_) ? 1 : 0){MULTSIGNIN}}),
    .alumode({(!ALUMODE_OPEN ? 1 : 0){ALUMODE}}),
    .inmode({(!INMODE_OPEN ? 1 : 0){INMODE}}),
    .opmode({(!OPMODE_OPEN ? 1 : 0){OPMODE}}),
    .carryin({(!CARRYIN_OPEN ? 1 : 0){CARRYIN}}),
    .carryinsel(CARRYINSEL),
    .cea1({((AREG == 2 || A1_USED) && !(_TECHMAP_CONSTMSK_CEA1_ && _TECHMAP_CONSTVAL_CEA1_) ? 1 : 0){CEA1}}),
    .cea2({((AREG != 0) && !(_TECHMAP_CONSTMSK_CEA2_ && _TECHMAP_CONSTVAL_CEA2_) ? 1 : 0){CEA2}}),
    .cead({((ADREG != 0 && DPORT) && !(_TECHMAP_CONSTMSK_CEAD_ && _TECHMAP_CONSTVAL_CEAD_) ? 1 : 0){CEAD}}),
    .cealumode({((ALUMODEREG != 0) && !(_TECHMAP_CONSTMSK_CEALUMODE_ && _TECHMAP_CONSTVAL_CEALUMODE_) ? 1 : 0){CEALUMODE}}),
    .ceb1({((BREG == 2 || B1_USED) && !(_TECHMAP_CONSTMSK_CEB1_ && _TECHMAP_CONSTVAL_CEB1_) ? 1 : 0){CEB1}}),
    .ceb2({((BREG != 0) && !(_TECHMAP_CONSTMSK_CEB2_ && _TECHMAP_CONSTVAL_CEB2_) ? 1 : 0){CEB2}}),
    .cec({((CREG != 0 && USE_C) && !(_TECHMAP_CONSTMSK_CEC_ && _TECHMAP_CONSTVAL_CEC_) ? 1 : 0){CEC}}),
    .cecarryin({((CARRYINREG != 0) && !(_TECHMAP_CONSTMSK_CECARRYIN_ && _TECHMAP_CONSTVAL_CECARRYIN_) ? 1 : 0){CECARRYIN}}),
    .cectrl({((OPMODEREG != 0 || CARRYINSELREG != 0) && !(_TECHMAP_CONSTMSK_CECTRL_ && _TECHMAP_CONSTVAL_CECTRL_) ? 1 : 0){CECTRL}}),
    .ced({((DREG != 0 && DPORT) && !(_TECHMAP_CONSTMSK_CED_ && _TECHMAP_CONSTVAL_CED_) ? 1 : 0){CED}}),
    .ceinmode({((INMODEREG != 0) && !(_TECHMAP_CONSTMSK_CEINMODE_ && _TECHMAP_CONSTVAL_CEINMODE_) ? 1 : 0){CEINMODE}}),
    .cem({((MREG != 0 || ROUND) && !(_TECHMAP_CONSTMSK_CEM_ && _TECHMAP_CONSTVAL_CEM_) ? 1 : 0){CEM}}),
    .cep({((PREG != 0) && !(_TECHMAP_CONSTMSK_CEP_ && _TECHMAP_CONSTVAL_CEP_) ? 1 : 0){CEP}}),
    .rsta({(AREG != 0 ? 1 : 0){RSTA}}),
    .rstb({(BREG != 0 ? 1 : 0){RSTB}}),
    .rstc({(CREG != 0 && USE_C ? 1 : 0){RSTC}}),
    .rstd({((DREG != 0 || ADREG != 0) && DPORT ? 1 : 0){RSTD}}),
    .rstm({(MREG != 0 ? 1 : 0){RSTM}}),
    .rstp({(PREG != 0 ? 1 : 0){RSTP}}),
    .rstctrl({(OPMODEREG != 0 || CARRYINSELREG != 0 ? 1 : 0){RSTCTRL}}),
    .rstallcarryin({(CARRYINREG != 0 || ROUND ? 1 : 0){RSTALLCARRYIN}}),
    .rstalumode({(ALUMODEREG != 0 ? 1 : 0){RSTALUMODE}}),
    .rstinmode({(INMODEREG != 0 ? 1 : 0){RSTINMODE}}),
    .acout(ACOUT),
    .bcout(BCOUT),
    .carrycascout(CARRYCASCOUT),
    .carryout(CARRYOUT),
    .multsignout(MULTSIGNOUT),
    .overflow(OVERFLOW),
    .p(P),
    .patternbdetect(PATTERNBDETECT),
    .patterndetect(PATTERNDETECT),
    .pcout(PCOUT),
    .underflow(UNDERFLOW));
endmodule
`endif
