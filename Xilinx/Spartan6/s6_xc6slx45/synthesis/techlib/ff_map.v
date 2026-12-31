module \$_DFF_P_ (input D, C, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FD_INIT1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q));
  end else begin : zero
    FD _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q));
  end endgenerate
endmodule
module \$_DFFE_PP_ (input D, C, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDE_INIT1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .ce(E));
  end else begin : zero
    FDE _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .ce(E));
  end endgenerate
endmodule
module \$_DLATCH_P_ (input E, D, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    LD_INIT1 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q));
  end else begin : zero
    LD _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q));
  end endgenerate
endmodule
module \$_SDFF_PP0_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDR _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
endmodule
module \$_SDFFE_PP0P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDRE _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
endmodule
module \$_DFF_PP0_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDC _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
endmodule
module \$_DFFE_PP0P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDCE _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
endmodule
module \$_DLATCH_PP0_ (input E, R, D, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  LDC _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
endmodule
module \$_SDFF_PP1_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDS _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
endmodule
module \$_SDFFE_PP1P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDSE _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
endmodule
module \$_DFF_PP1_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDP _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
endmodule
module \$_DFFE_PP1P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDPE _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
endmodule
module \$_DLATCH_PP1_ (input E, R, D, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  LDP _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
endmodule
module \$_DFF_N_ (input D, C, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FD_INIT1_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q));
  end else begin : zero
    FD_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q));
  end endgenerate
endmodule
module \$_DFFE_NP_ (input D, C, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDE_INIT1_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .ce(E));
  end else begin : zero
    FDE_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .ce(E));
  end endgenerate
endmodule
module \$_DLATCH_N_ (input E, D, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    LD_INIT1_1 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q));
  end else begin : zero
    LD_1 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q));
  end endgenerate
endmodule
module \$_SDFF_NP0_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDR_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
endmodule
module \$_SDFFE_NP0P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDRE_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
endmodule
module \$_DFF_NP0_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDC_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
endmodule
module \$_DFFE_NP0P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDCE_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
endmodule
module \$_DLATCH_NP0_ (input E, R, D, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  LDC_1 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
endmodule
module \$_SDFF_NP1_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDS_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
endmodule
module \$_SDFFE_NP1P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDSE_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
endmodule
module \$_DFF_NP1_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDP_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
endmodule
module \$_DFFE_NP1P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  FDPE_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
endmodule
module \$_DLATCH_NP1_ (input E, R, D, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  LDP_1 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
endmodule
