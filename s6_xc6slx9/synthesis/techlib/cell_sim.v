(* blackbox *)
module CARRY1(input ci, input cyinit, input s, input di, output o, output co, output cout);
endmodule
(* blackbox *)
module MUXF7(input i0, input i1, input s, output o);
endmodule
(* blackbox *)
module MUXF8(input i0, input i1, input s, output o);
endmodule
(* blackbox *)
module FD(input d, input clk, output q);
endmodule
(* blackbox *)
module FD_INIT1(input d, input clk, output q);
endmodule
(* blackbox *)
module FD_1(input d, input clk, output q);
endmodule
(* blackbox *)
module FD_INIT1_1(input d, input clk, output q);
endmodule
(* blackbox *)
module FDR(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module FDS(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module FDR_1(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module FDS_1(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module FDC(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module FDP(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module FDC_1(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module FDP_1(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module FDE(input d, input clk, input ce, output q);
endmodule
(* blackbox *)
module FDE_INIT1(input d, input clk, input ce, output q);
endmodule
(* blackbox *)
module FDE_1(input d, input clk, input ce, output q);
endmodule
(* blackbox *)
module FDE_INIT1_1(input d, input clk, input ce, output q);
endmodule
(* blackbox *)
module FDRE(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module FDSE(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module FDRE_1(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module FDSE_1(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module FDCE(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module FDPE(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module FDCE_1(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module FDPE_1(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module LD(input d, input clk, output q);
endmodule
(* blackbox *)
module LD_INIT1(input d, input clk, output q);
endmodule
(* blackbox *)
module LD_1(input d, input clk, output q);
endmodule
(* blackbox *)
module LD_INIT1_1(input d, input clk, output q);
endmodule
(* blackbox *)
module LDC(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module LDP(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module LDC_1(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module LDP_1(input d, input clk, input sr, output q);
endmodule
(* blackbox *)
module LDE(input d, input clk, input ce, output q);
endmodule
(* blackbox *)
module LDE_INIT1(input d, input clk, input ce, output q);
endmodule
(* blackbox *)
module LDE_1(input d, input clk, input ce, output q);
endmodule
(* blackbox *)
module LDE_INIT1_1(input d, input clk, input ce, output q);
endmodule
(* blackbox *)
module LDCE(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module LDPE(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module LDCE_1(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module LDPE_1(input d, input clk, input ce, input sr, output q);
endmodule
(* blackbox *)
module AND2B1L(input d, input sr, output q);
endmodule
(* blackbox *)
module OR2L(input d, input sr, output q);
endmodule
(* blackbox *)
module RAM64X1(input clk, input [5:0] a, input [5:0] wa, input d, input we, output o);
endmodule
(* blackbox *)
module RAM32X2(input clk, input [4:0] a, input [4:0] wa, input d1, input d2, input we, output o1, output o2);
endmodule
(* blackbox *)
module SRL32(input clk, input [4:0] a, input d, input ce, output q, output q31);
endmodule
(* blackbox *)
module SRL16X2(input clk, input [3:0] a, input d1, input d2, input ce, output q1, output q2);
endmodule
(* blackbox *)
module RAM128X1(input clk, input [5:0] a, input [5:0] wa, input wa7, input d, input we, output o);
endmodule
(* blackbox *)
module RAM256X1(input clk, input [5:0] a, input [5:0] wa, input wa7, input wa8, input d, input we, output o);
endmodule
(* blackbox *)
module RAMB16 #(parameter [11:0] MODE = 0)
  (input clk, input ena, input [3:0] wea, input rsta, input regcea, input [13:0] addra, input [31:0] dia, input [3:0] dipa, input enb, input [3:0] web, input rstb, input regceb, input [13:0] addrb, input [31:0] dib, input [3:0] dipb, output [31:0] doa, output [3:0] dopa, output [31:0] dob, output [3:0] dopb);
endmodule
(* blackbox *)
module RAMB8 #(parameter [11:0] MODE = 0)
  (input clk, input ena, input [1:0] wea, input rsta, input regcea, input [12:0] addra, input [15:0] dia, input [1:0] dipa, input enb, input [1:0] web, input rstb, input regceb, input [12:0] addrb, input [15:0] dib, input [1:0] dipb, output [15:0] doa, output [1:0] dopa, output [15:0] dob, output [1:0] dopb);
endmodule
(* blackbox *)
module DSP48A1 #(parameter [12:0] MODE = 0)
  (input clk, input [17:0] a, input [17:0] b, input [47:0] c, input [17:0] d, input [7:0] opmode, input cea, input ceb, input cec, input ced, input cem, input cep, input ceopmode, input cecarryin, input rsta, input rstb, input rstc, input rstd, input rstm, input rstp, input rstopmode, input rstcarryin, input [17:0] bcin, input [47:0] pcin, input carryin, output [35:0] m, output [47:0] p, output carryoutf, output [17:0] bcout, output [47:0] pcout, output carryout);
endmodule
// The cells s6_arith_map.v leaves for s6_carry_lut.v
(* blackbox *)
module S6_HALF(input a, input b, input inv, output y);
endmodule
(* blackbox *)
module S6_THROUGH(input a, output y);
endmodule
(* blackbox *)
module S6_ZERO(input a, output y);
endmodule
