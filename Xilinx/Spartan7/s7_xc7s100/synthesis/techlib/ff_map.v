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
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDR_INIT1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end else begin : zero
    FDR _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end endgenerate
endmodule
module \$_SDFFE_PP0P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDRE_INIT1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end else begin : zero
    FDRE _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end endgenerate
endmodule
module \$_DFF_PP0_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDC_INIT1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end else begin : zero
    FDC _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end endgenerate
endmodule
module \$_DFFE_PP0P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDCE_INIT1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end else begin : zero
    FDCE _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end endgenerate
endmodule
module \$_DLATCH_PP0_ (input E, R, D, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    LDC_INIT1 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
  end else begin : zero
    LDC _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
  end endgenerate
endmodule
module \$_SDFF_PP1_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDS _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end else begin : zero
    FDS_INIT0 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end endgenerate
endmodule
module \$_SDFFE_PP1P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDSE _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end else begin : zero
    FDSE_INIT0 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end endgenerate
endmodule
module \$_DFF_PP1_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDP _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end else begin : zero
    FDP_INIT0 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end endgenerate
endmodule
module \$_DFFE_PP1P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDPE _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end else begin : zero
    FDPE_INIT0 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end endgenerate
endmodule
module \$_DLATCH_PP1_ (input E, R, D, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    LDP _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
  end else begin : zero
    LDP_INIT0 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
  end endgenerate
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
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDR_INIT1_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end else begin : zero
    FDR_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end endgenerate
endmodule
module \$_SDFFE_NP0P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDRE_INIT1_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end else begin : zero
    FDRE_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end endgenerate
endmodule
module \$_DFF_NP0_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDC_INIT1_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end else begin : zero
    FDC_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end endgenerate
endmodule
module \$_DFFE_NP0P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDCE_INIT1_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end else begin : zero
    FDCE_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end endgenerate
endmodule
module \$_DLATCH_NP0_ (input E, R, D, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    LDC_INIT1_1 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
  end else begin : zero
    LDC_1 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
  end endgenerate
endmodule
module \$_SDFF_NP1_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDS_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end else begin : zero
    FDS_INIT0_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end endgenerate
endmodule
module \$_SDFFE_NP1P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDSE_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end else begin : zero
    FDSE_INIT0_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end endgenerate
endmodule
module \$_DFF_NP1_ (input D, C, R, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDP_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end else begin : zero
    FDP_INIT0_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R));
  end endgenerate
endmodule
module \$_DFFE_NP1P_ (input D, C, R, E, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    FDPE_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end else begin : zero
    FDPE_INIT0_1 _TECHMAP_REPLACE_ (.d(D), .clk(C), .q(Q), .sr(R), .ce(E));
  end endgenerate
endmodule
module \$_DLATCH_NP1_ (input E, R, D, output Q);
  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;
  wire _TECHMAP_REMOVEINIT_Q_ = 1;
  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one
    LDP_1 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
  end else begin : zero
    LDP_INIT0_1 _TECHMAP_REPLACE_ (.d(D), .clk(E), .q(Q), .sr(R));
  end endgenerate
endmodule
