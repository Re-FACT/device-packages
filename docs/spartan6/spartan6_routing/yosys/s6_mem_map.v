// techmap rules of the memories of s6_xc6slx9: the cells memory_libmap leaves
// and the shift registers xilinx_srl finds.

module \$__S6_RAM64X1_ (...);
  input PORT_W_CLK, PORT_W_WR_EN, PORT_W_WR_DATA;
  input [5:0] PORT_W_ADDR, PORT_R_ADDR;
  output PORT_R_RD_DATA;
  RAM64X1 _TECHMAP_REPLACE_ (.a(PORT_R_ADDR), .wa(PORT_W_ADDR), .d(PORT_W_WR_DATA),
                             .we(PORT_W_WR_EN), .clk(PORT_W_CLK), .o(PORT_R_RD_DATA));
endmodule

module \$__S6_RAM32X2_ (...);
  input PORT_W_CLK, PORT_W_WR_EN;
  input [1:0] PORT_W_WR_DATA;
  input [4:0] PORT_W_ADDR, PORT_R_ADDR;
  output [1:0] PORT_R_RD_DATA;
  RAM32X2 _TECHMAP_REPLACE_ (.a(PORT_R_ADDR), .wa(PORT_W_ADDR), .d1(PORT_W_WR_DATA[0]), .d2(PORT_W_WR_DATA[1]),
                             .we(PORT_W_WR_EN), .clk(PORT_W_CLK), .o1(PORT_R_RD_DATA[0]), .o2(PORT_R_RD_DATA[1]));
endmodule

module \$__S6_RAM128X1_ (...);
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

module \$__S6_RAM256X1_ (...);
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

// Both ports are on the one clock of the device
module \$__S6_BRAM_ (...);
  parameter OPTION_SIZE = 18;
  parameter PORT_A_WIDTH = 1;
  parameter PORT_A_WR_EN_WIDTH = 1;
  parameter PORT_A_OPTION_WRITE_MODE = "WRITE_FIRST";
  input PORT_A_CLK, PORT_A_CLK_EN, PORT_A_RD_SRST;
  input [PORT_A_WR_EN_WIDTH-1:0] PORT_A_WR_EN;
  input [13:0] PORT_A_ADDR;
  input [PORT_A_WIDTH-1:0] PORT_A_WR_DATA;
  output [PORT_A_WIDTH-1:0] PORT_A_RD_DATA;
  parameter PORT_B_WIDTH = 1;
  parameter PORT_B_WR_EN_WIDTH = 1;
  parameter PORT_B_OPTION_WRITE_MODE = "WRITE_FIRST";
  input PORT_B_CLK, PORT_B_CLK_EN, PORT_B_RD_SRST;
  input [PORT_B_WR_EN_WIDTH-1:0] PORT_B_WR_EN;
  input [13:0] PORT_B_ADDR;
  input [PORT_B_WIDTH-1:0] PORT_B_WR_DATA;
  output [PORT_B_WIDTH-1:0] PORT_B_RD_DATA;

  genvar i;

  localparam WA = PORT_A_WIDTH;
  wire [31:0] dia;
  wire [3:0] dipa, wea;
  wire [31:0] doa;
  wire [3:0] dopa;
  wire [35:0] wda = PORT_A_WR_DATA;
  generate
    for (i = 0; i < 32; i = i + 1) begin : da
      assign dia[i] = WA < 9 ? (i < WA ? wda[i] : 1'b0) : (i < WA / 9 * 8 ? wda[i + i / 8] : 1'b0);
      if (WA < 9) begin : narrow
        if (i < WA) assign PORT_A_RD_DATA[i] = doa[i];
      end else if (i < WA / 9 * 8) begin : wide
        assign PORT_A_RD_DATA[i + i / 8] = doa[i];
      end
    end
    for (i = 0; i < 4; i = i + 1) begin : pa
      assign dipa[i] = WA >= 9 && i < WA / 9 ? wda[9 * i + 8] : 1'b0;
      if (WA >= 9 && i < WA / 9) assign PORT_A_RD_DATA[9 * i + 8] = dopa[i];
      assign wea[i] = WA <= 9 ? PORT_A_WR_EN[0] : PORT_A_WR_EN[i % (WA / 9)];
    end
  endgenerate
  // the field of MODE: the width, and the write mode
  localparam [2:0] CWA = WA == 1 ? 3'b000 : WA == 2 ? 3'b001 : WA == 4 ? 3'b010
                        : WA == 9 ? 3'b011 : WA == 18 ? 3'b100 : 3'b101;
  localparam [1:0] CMA = PORT_A_OPTION_WRITE_MODE == "READ_FIRST" ? 2'b01
                        : PORT_A_OPTION_WRITE_MODE == "NO_CHANGE" ? 2'b10 : 2'b00;

  localparam WB = PORT_B_WIDTH;
  wire [31:0] dib;
  wire [3:0] dipb, web;
  wire [31:0] dob;
  wire [3:0] dopb;
  wire [35:0] wdb = PORT_B_WR_DATA;
  generate
    for (i = 0; i < 32; i = i + 1) begin : db
      assign dib[i] = WB < 9 ? (i < WB ? wdb[i] : 1'b0) : (i < WB / 9 * 8 ? wdb[i + i / 8] : 1'b0);
      if (WB < 9) begin : narrow
        if (i < WB) assign PORT_B_RD_DATA[i] = dob[i];
      end else if (i < WB / 9 * 8) begin : wide
        assign PORT_B_RD_DATA[i + i / 8] = dob[i];
      end
    end
    for (i = 0; i < 4; i = i + 1) begin : pb
      assign dipb[i] = WB >= 9 && i < WB / 9 ? wdb[9 * i + 8] : 1'b0;
      if (WB >= 9 && i < WB / 9) assign PORT_B_RD_DATA[9 * i + 8] = dopb[i];
      assign web[i] = WB <= 9 ? PORT_B_WR_EN[0] : PORT_B_WR_EN[i % (WB / 9)];
    end
  endgenerate
  // the field of MODE: the width, and the write mode
  localparam [2:0] CWB = WB == 1 ? 3'b000 : WB == 2 ? 3'b001 : WB == 4 ? 3'b010
                        : WB == 9 ? 3'b011 : WB == 18 ? 3'b100 : 3'b101;
  localparam [1:0] CMB = PORT_B_OPTION_WRITE_MODE == "READ_FIRST" ? 2'b01
                        : PORT_B_OPTION_WRITE_MODE == "NO_CHANGE" ? 2'b10 : 2'b00;

  generate if (OPTION_SIZE == 9) begin : half
    RAMB8 #(.MODE({CWA, CWB, CMA, CMB, 2'b00})) ram (.clk(PORT_A_CLK),
      .ena(PORT_A_CLK_EN), .wea(wea[1:0]), .rsta(PORT_A_RD_SRST), .regcea(1'b0),
      .addra(PORT_A_ADDR[12:0]), .dia(dia[15:0]), .dipa(dipa[1:0]),
      .doa(doa[15:0]), .dopa(dopa[1:0]),
      .enb(PORT_B_CLK_EN), .web(web[1:0]), .rstb(PORT_B_RD_SRST), .regceb(1'b0),
      .addrb(PORT_B_ADDR[12:0]), .dib(dib[15:0]), .dipb(dipb[1:0]),
      .dob(dob[15:0]), .dopb(dopb[1:0]));
  end else begin : full
    RAMB16 #(.MODE({CWA, CWB, CMA, CMB, 2'b00})) ram (.clk(PORT_A_CLK),
      .ena(PORT_A_CLK_EN), .wea(wea[3:0]), .rsta(PORT_A_RD_SRST), .regcea(1'b0),
      .addra(PORT_A_ADDR[13:0]), .dia(dia[31:0]), .dipa(dipa[3:0]),
      .doa(doa[31:0]), .dopa(dopa[3:0]),
      .enb(PORT_B_CLK_EN), .web(web[3:0]), .rstb(PORT_B_RD_SRST), .regceb(1'b0),
      .addrb(PORT_B_ADDR[13:0]), .dib(dib[31:0]), .dipb(dipb[3:0]),
      .dob(dob[31:0]), .dopb(dopb[3:0]));
  end endgenerate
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
