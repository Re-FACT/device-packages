// techmap rule: a LUT of 7 or 8 inputs is two smaller ones and an F7 or F8 mux.
(* techmap_celltype = "$lut" *)
module _80_s6_lut (A, Y);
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
