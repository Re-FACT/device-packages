// techmap rules of the LUTs a carry chain needs for itself (s6_arith_map.v). Run
// them last, so that no later pass shares these LUTs with other logic.
module S6_HALF (input a, input b, input inv, output y);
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
module S6_THROUGH (input a, output y);
  \$lut #(.WIDTH(1), .LUT(2'b10)) _TECHMAP_REPLACE_ (.A(a), .Y(y));
endmodule
module S6_ZERO (input a, output y);
  \$lut #(.WIDTH(1), .LUT(2'b00)) _TECHMAP_REPLACE_ (.A(a), .Y(y));
endmodule
