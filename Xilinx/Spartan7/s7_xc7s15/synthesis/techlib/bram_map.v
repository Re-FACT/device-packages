// techmap rules of the memories of the Spartan-7 packages: the cells memory_libmap leaves
// and the shift registers xilinx_srl finds.

module \$__S7_RAM64X1_ (...);
  input PORT_W_CLK, PORT_W_WR_EN, PORT_W_WR_DATA;
  input [5:0] PORT_W_ADDR, PORT_R_ADDR;
  output PORT_R_RD_DATA;
  RAM64X1 _TECHMAP_REPLACE_ (.a(PORT_R_ADDR), .wa(PORT_W_ADDR), .d(PORT_W_WR_DATA),
                             .we(PORT_W_WR_EN), .clk(PORT_W_CLK), .o(PORT_R_RD_DATA));
endmodule

module \$__S7_RAM32X2_ (...);
  input PORT_W_CLK, PORT_W_WR_EN;
  input [1:0] PORT_W_WR_DATA;
  input [4:0] PORT_W_ADDR, PORT_R_ADDR;
  output [1:0] PORT_R_RD_DATA;
  RAM32X2 _TECHMAP_REPLACE_ (.a(PORT_R_ADDR), .wa(PORT_W_ADDR), .d1(PORT_W_WR_DATA[0]), .d2(PORT_W_WR_DATA[1]),
                             .we(PORT_W_WR_EN), .clk(PORT_W_CLK), .o1(PORT_R_RD_DATA[0]), .o2(PORT_R_RD_DATA[1]));
endmodule

module \$__S7_RAM128X1_ (...);
  input PORT_RW_CLK, PORT_RW_WR_EN, PORT_RW_WR_DATA;
  input [6:0] PORT_RW_ADDR;
  output PORT_RW_RD_DATA;
  wire [1:0] o;
  genvar i;
  generate for (i = 0; i < 2; i = i + 1) begin : lut
    RAM128X1 ram (.a(PORT_RW_ADDR[5:0]), .wa(PORT_RW_ADDR[5:0]), .wa7(PORT_RW_ADDR[6]),
                  .d(PORT_RW_WR_DATA), .we(PORT_RW_WR_EN), .clk(PORT_RW_CLK), .o(o[i]));
  end endgenerate
  MUXF7 f7 (.i0(o[0]), .i1(o[1]), .s(PORT_RW_ADDR[6]), .o(PORT_RW_RD_DATA));
endmodule

module \$__S7_RAM256X1_ (...);
  input PORT_RW_CLK, PORT_RW_WR_EN, PORT_RW_WR_DATA;
  input [7:0] PORT_RW_ADDR;
  output PORT_RW_RD_DATA;
  wire [3:0] o;
  wire low, high;
  genvar i;
  generate for (i = 0; i < 4; i = i + 1) begin : lut
    RAM256X1 ram (.a(PORT_RW_ADDR[5:0]), .wa(PORT_RW_ADDR[5:0]), .wa7(PORT_RW_ADDR[6]), .wa8(PORT_RW_ADDR[7]),
                  .d(PORT_RW_WR_DATA), .we(PORT_RW_WR_EN), .clk(PORT_RW_CLK), .o(o[i]));
  end endgenerate
  MUXF7 f7a (.i0(o[0]), .i1(o[1]), .s(PORT_RW_ADDR[6]), .o(low));
  MUXF7 f7b (.i0(o[2]), .i1(o[3]), .s(PORT_RW_ADDR[6]), .o(high));
  MUXF8 f8 (.i0(low), .i1(high), .s(PORT_RW_ADDR[7]), .o(PORT_RW_RD_DATA));
endmodule

// A chain of flip-flops as SRL32, one for every 32 stages. An SRL has no reset,
// starts at 0 and takes the rising edge; any other chain stays flip-flops.
module \$__XILINX_SHREG_ (input C, input D, input [31:0] L, input E, output Q);
  parameter DEPTH = 1;
  parameter [DEPTH-1:0] INIT = 0;
  parameter CLKPOL = 1;
  parameter ENPOL = 2;
  parameter _TECHMAP_CONSTMSK_L_ = 0;

  localparam FIXED = &_TECHMAP_CONSTMSK_L_;
  function zero(input [DEPTH-1:0] init);
    integer k;
    begin
      zero = 1;
      for (k = 0; k < DEPTH; k = k + 1) if (init[k] === 1'b1) zero = 0;
    end
  endfunction

  wire ce = ENPOL == 0 ? !E : ENPOL == 1 ? E : 1'b1;
  localparam N = (DEPTH + 31) / 32;

  genvar i;
  generate if (CLKPOL == 1 && zero(INIT) && (FIXED || DEPTH <= 32)) begin : srl
    wire [N:0] link;
    assign link[0] = D;
    for (i = 0; i < N; i = i + 1) begin : stage
      // the stages before the last are read at their end
      wire [4:0] a = i < N - 1 ? 5'd31 : FIXED ? (DEPTH - 1) % 32 : L[4:0];
      SRL32 lut (.a(a), .d(link[i]), .ce(ce), .clk(C), .q(link[i+1]));
    end
    assign Q = link[N];
  end else begin : ffs
    wire [DEPTH:0] tap;
    assign tap[0] = D;
    for (i = 0; i < DEPTH; i = i + 1) begin : bit_
      wire q;
      if (CLKPOL == 1) begin : rise
        always @(posedge C) if (ce) q <= tap[i];
      end else begin : fall
        always @(negedge C) if (ce) q <= tap[i];
      end
      assign tap[i+1] = q;
    end
    if (FIXED) assign Q = tap[DEPTH];
    else assign Q = tap[L+1];
  end endgenerate
endmodule
