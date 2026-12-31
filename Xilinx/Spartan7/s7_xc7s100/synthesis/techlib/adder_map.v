`define S7_MIN_CHAIN 3
`define S7_MAX_CHAIN 100
// techmap rule: $alu (add, subtract, compare) to a chain of one-bit CARRY1.
//
// The carry out of a bit never uses the co pin, which shares the output mux with
// o. It is recovered from the next bit instead (o = s ^ carry in), and the last
// carry comes from one extra bit with s = 0.
(* techmap_celltype = "$alu" *)
module _80_s7_alu (A, B, CI, BI, X, Y, CO);
  parameter A_SIGNED = 0;
  parameter B_SIGNED = 0;
  parameter A_WIDTH = 1;
  parameter B_WIDTH = 1;
  parameter Y_WIDTH = 1;

  (* force_downto *) input [A_WIDTH-1:0] A;
  (* force_downto *) input [B_WIDTH-1:0] B;
  input CI, BI;
  (* force_downto *) output [Y_WIDTH-1:0] X, Y, CO;

  // too short to be worth a chain, or taller than a column of the array
  wire _TECHMAP_FAIL_ = Y_WIDTH < `S7_MIN_CHAIN || Y_WIDTH + 1 > `S7_MAX_CHAIN;

  (* force_downto *) wire [Y_WIDTH-1:0] A_buf, B_buf;
  \$pos #(.A_SIGNED(A_SIGNED), .A_WIDTH(A_WIDTH), .Y_WIDTH(Y_WIDTH)) a_ext (.A(A), .Y(A_buf));
  \$pos #(.A_SIGNED(B_SIGNED), .A_WIDTH(B_WIDTH), .Y_WIDTH(Y_WIDTH)) b_ext (.A(B), .Y(B_buf));

  assign X = A_buf ^ (BI ? ~B_buf : B_buf);

  // S has to come from a LUT of its own, of at most 5 inputs: a cell per bit that no
  // pass looks into, until s6_carry_lut.v makes it a LUT
  (* force_downto *) wire [Y_WIDTH-1:0] S;

  (* force_downto *) wire [Y_WIDTH:0] C;

  genvar i;
  generate for (i = 0; i < Y_WIDTH; i = i + 1) begin : bits
    (* keep *) S7_HALF half (.a(A_buf[i]), .b(B_buf[i]), .inv(BI), .y(S[i]));
    if (i == 0) begin : first
      // the carry in takes the X pin, so DI of this bit comes from a LUT too
      wire di;
      (* keep *) S7_THROUGH through (.a(A_buf[i]), .y(di));
      CARRY1 carry (.cyinit(CI), .s(S[i]), .di(di), .o(Y[i]), .cout(C[i+1]));
    end else begin : next
      CARRY1 carry (.ci(C[i]), .s(S[i]), .di(A_buf[i]), .o(Y[i]), .cout(C[i+1]));
    end
    if (i < Y_WIDTH - 1) begin : inner
      assign CO[i] = Y[i+1] ^ X[i+1];
    end
  end endgenerate

  wire zero;
  (* keep *) S7_ZERO none (.a(A_buf[0]), .y(zero));
  CARRY1 top (.ci(C[Y_WIDTH]), .s(zero), .o(CO[Y_WIDTH-1]));
endmodule
`ifdef S7_LUTS
// techmap rule: a LUT of 7 or 8 inputs is two smaller ones and an F7 or F8 mux.
(* techmap_celltype = "$lut" *)
module _80_s7_lut (A, Y);
  parameter WIDTH = 1;
  parameter [(1 << WIDTH)-1:0] LUT = 0;

  (* force_downto *) input [WIDTH-1:0] A;
  output Y;

  wire _TECHMAP_FAIL_ = WIDTH < 7;

  generate if (WIDTH >= 7) begin : split
    localparam HALF = 1 << (WIDTH - 1);
    wire low, high;
    \$lut #(.WIDTH(WIDTH-1), .LUT(LUT[HALF-1:0])) lut0 (.A(A[WIDTH-2:0]), .Y(low));
    \$lut #(.WIDTH(WIDTH-1), .LUT(LUT[2*HALF-1:HALF])) lut1 (.A(A[WIDTH-2:0]), .Y(high));
    if (WIDTH == 7) begin : f7
      MUXF7 mux (.i0(low), .i1(high), .s(A[6]), .o(Y));
    end else begin : f8
      MUXF8 mux (.i0(low), .i1(high), .s(A[7]), .o(Y));
    end
  end endgenerate
endmodule
// techmap rules of the LUTs a carry chain needs for itself (s6_arith_map.v). Run
// them last, so that no later pass shares these LUTs with other logic.
module S7_HALF (input a, input b, input inv, output y);
  parameter _TECHMAP_CONSTMSK_a_ = 0;
  parameter _TECHMAP_CONSTVAL_a_ = 0;
  parameter _TECHMAP_CONSTMSK_b_ = 0;
  parameter _TECHMAP_CONSTVAL_b_ = 0;
  parameter _TECHMAP_CONSTMSK_inv_ = 0;
  parameter _TECHMAP_CONSTVAL_inv_ = 0;
  localparam CA = _TECHMAP_CONSTMSK_a_, CB = _TECHMAP_CONSTMSK_b_;
  // constant operands (and the inversion of an adder or subtractor) take no pin: two
  // pins of a LUT on one constant net would get a wrong truth table
  localparam FLIP = _TECHMAP_CONSTVAL_inv_ ^ (CA && _TECHMAP_CONSTVAL_a_) ^ (CB && _TECHMAP_CONSTVAL_b_);

  generate if (!_TECHMAP_CONSTMSK_inv_) begin : both
    \$lut #(.WIDTH(3), .LUT(8'b10010110)) _TECHMAP_REPLACE_ (.A({inv, b, a}), .Y(y));
  end else if (CA && CB) begin : none
    \$lut #(.WIDTH(1), .LUT({2{FLIP}})) _TECHMAP_REPLACE_ (.A(1'b0), .Y(y));
  end else if (CA || CB) begin : one
    \$lut #(.WIDTH(1), .LUT(FLIP ? 2'b01 : 2'b10)) _TECHMAP_REPLACE_ (.A(CA ? b : a), .Y(y));
  end else begin : two
    \$lut #(.WIDTH(2), .LUT(FLIP ? 4'b1001 : 4'b0110)) _TECHMAP_REPLACE_ (.A({b, a}), .Y(y));
  end endgenerate
endmodule
module S7_THROUGH (input a, output y);
  \$lut #(.WIDTH(1), .LUT(2'b10)) _TECHMAP_REPLACE_ (.A(a), .Y(y));
endmodule
module S7_ZERO (input a, output y);
  \$lut #(.WIDTH(1), .LUT(2'b00)) _TECHMAP_REPLACE_ (.A(a), .Y(y));
endmodule
`endif
