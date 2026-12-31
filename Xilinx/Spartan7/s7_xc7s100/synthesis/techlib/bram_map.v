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

// Block RAM. A port that is not used is switched off by leaving its enable open and
// inverting it in MODE; an open pin reads 1, so a write enable that is off needs a 0.
module \$__S7_BRAM_TDP_ (...);
  parameter OPTION_SIZE = 36;
  parameter PORT_A_WIDTH = 1;
  parameter PORT_A_WR_EN_WIDTH = 1;
  parameter PORT_A_OPTION_WRITE_MODE = "WRITE_FIRST";
  parameter PORT_B_WIDTH = 1;
  parameter PORT_B_WR_EN_WIDTH = 1;
  parameter PORT_B_OPTION_WRITE_MODE = "WRITE_FIRST";
  input CLK_C;
  input PORT_A_CLK, PORT_A_CLK_EN, PORT_A_RD_SRST;
  input [PORT_A_WR_EN_WIDTH-1:0] PORT_A_WR_EN;
  input [14:0] PORT_A_ADDR;
  input [PORT_A_WIDTH-1:0] PORT_A_WR_DATA;
  output [PORT_A_WIDTH-1:0] PORT_A_RD_DATA;
  input PORT_B_CLK, PORT_B_CLK_EN, PORT_B_RD_SRST;
  input [PORT_B_WR_EN_WIDTH-1:0] PORT_B_WR_EN;
  input [14:0] PORT_B_ADDR;
  input [PORT_B_WIDTH-1:0] PORT_B_WR_DATA;
  output [PORT_B_WIDTH-1:0] PORT_B_RD_DATA;
  parameter _TECHMAP_CONSTMSK_PORT_A_CLK_EN_ = 0;
  parameter _TECHMAP_CONSTVAL_PORT_A_CLK_EN_ = 0;
  parameter _TECHMAP_CONSTMSK_PORT_A_RD_SRST_ = 0;
  parameter _TECHMAP_CONSTVAL_PORT_A_RD_SRST_ = 0;
  parameter _TECHMAP_CONSTMSK_PORT_B_CLK_EN_ = 0;
  parameter _TECHMAP_CONSTVAL_PORT_B_CLK_EN_ = 0;
  parameter _TECHMAP_CONSTMSK_PORT_B_RD_SRST_ = 0;
  parameter _TECHMAP_CONSTVAL_PORT_B_RD_SRST_ = 0;
  function [2:0] width_code(input integer width);
    width_code = width == 1 ? 3'b000 : width == 2 ? 3'b001 : width == 4 ? 3'b010 : width == 9 ? 3'b011
               : width == 18 ? 3'b100 : width == 36 ? 3'b101 : 3'b110;
  endfunction
  genvar i;
  localparam [0:0] ENA_OPEN = _TECHMAP_CONSTMSK_PORT_A_CLK_EN_, ENA_INV = ENA_OPEN && !_TECHMAP_CONSTVAL_PORT_A_CLK_EN_;
  localparam [0:0] RSA_OPEN = _TECHMAP_CONSTMSK_PORT_A_RD_SRST_, RSA_INV = RSA_OPEN && !_TECHMAP_CONSTVAL_PORT_A_RD_SRST_;
  wire [31:0] dia;
  wire [3:0] dipa;
  generate
    for (i = 0; i < 32; i = i + 1) begin : di_a
      if (PORT_A_WIDTH < 9) assign dia[i] = i < PORT_A_WIDTH ? PORT_A_WR_DATA[i] : 1'b0;
      else assign dia[i] = i < PORT_A_WIDTH / 9 * 8 ? PORT_A_WR_DATA[i + i / 8] : 1'b0;
    end
    for (i = 0; i < 4; i = i + 1) begin : dip_a
      assign dipa[i] = PORT_A_WIDTH >= 9 && i < PORT_A_WIDTH / 9 ? PORT_A_WR_DATA[9 * i + 8] : 1'b0;
    end
  endgenerate
  wire [31:0] doa;
  wire [3:0] dopa;
  generate
    for (i = 0; i < PORT_A_WIDTH; i = i + 1) begin : do_a
      if (PORT_A_WIDTH < 9) assign PORT_A_RD_DATA[i] = doa[i];
      else if (i % 9 == 8) assign PORT_A_RD_DATA[i] = dopa[i / 9];
      else assign PORT_A_RD_DATA[i] = doa[i - i / 9];
    end
  endgenerate
  wire [3:0] wea;
  generate for (i = 0; i < 4; i = i + 1) begin : we_a
    assign wea[i] = PORT_A_WR_EN[i % PORT_A_WR_EN_WIDTH];
  end endgenerate
  localparam [1:0] MA = PORT_A_OPTION_WRITE_MODE == "READ_FIRST" ? 2'b01 : PORT_A_OPTION_WRITE_MODE == "NO_CHANGE" ? 2'b10 : 2'b00;
  localparam [0:0] ENB_OPEN = _TECHMAP_CONSTMSK_PORT_B_CLK_EN_, ENB_INV = ENB_OPEN && !_TECHMAP_CONSTVAL_PORT_B_CLK_EN_;
  localparam [0:0] RSB_OPEN = _TECHMAP_CONSTMSK_PORT_B_RD_SRST_, RSB_INV = RSB_OPEN && !_TECHMAP_CONSTVAL_PORT_B_RD_SRST_;
  wire [31:0] dib;
  wire [3:0] dipb;
  generate
    for (i = 0; i < 32; i = i + 1) begin : di_b
      if (PORT_B_WIDTH < 9) assign dib[i] = i < PORT_B_WIDTH ? PORT_B_WR_DATA[i] : 1'b0;
      else assign dib[i] = i < PORT_B_WIDTH / 9 * 8 ? PORT_B_WR_DATA[i + i / 8] : 1'b0;
    end
    for (i = 0; i < 4; i = i + 1) begin : dip_b
      assign dipb[i] = PORT_B_WIDTH >= 9 && i < PORT_B_WIDTH / 9 ? PORT_B_WR_DATA[9 * i + 8] : 1'b0;
    end
  endgenerate
  wire [31:0] dob;
  wire [3:0] dopb;
  generate
    for (i = 0; i < PORT_B_WIDTH; i = i + 1) begin : do_b
      if (PORT_B_WIDTH < 9) assign PORT_B_RD_DATA[i] = dob[i];
      else if (i % 9 == 8) assign PORT_B_RD_DATA[i] = dopb[i / 9];
      else assign PORT_B_RD_DATA[i] = dob[i - i / 9];
    end
  endgenerate
  wire [7:0] web;
  generate for (i = 0; i < 8; i = i + 1) begin : we_b
    assign web[i] = PORT_B_WR_EN[i % PORT_B_WR_EN_WIDTH];
  end endgenerate
  localparam [1:0] MB = PORT_B_OPTION_WRITE_MODE == "READ_FIRST" ? 2'b01 : PORT_B_OPTION_WRITE_MODE == "NO_CHANGE" ? 2'b10 : 2'b00;
  // the output registers are not used, and their resets are off
  localparam [25:0] MODE = {width_code(PORT_A_WIDTH), width_code(PORT_A_WIDTH), width_code(PORT_B_WIDTH), width_code(PORT_B_WIDTH),
                            MA, MB, 4'b0000, ENA_INV, ENB_INV, RSA_INV, RSB_INV, 2'b11};
  generate if (OPTION_SIZE == 18) begin : half
    RAMB18 #(.MODE(MODE)) ram (
      .clk(CLK_C),
      .ena({((!ENA_OPEN) ? 1 : 0){PORT_A_CLK_EN}}), .enb({((!ENB_OPEN) ? 1 : 0){PORT_B_CLK_EN}}),
      .rstrama({((!RSA_OPEN) ? 1 : 0){PORT_A_RD_SRST}}), .rstramb({((!RSB_OPEN) ? 1 : 0){PORT_B_RD_SRST}}),
      .addra(PORT_A_ADDR[13:0]), .addrb(PORT_B_ADDR[13:0]), .wea(wea[1:0]), .web(web[3:0]),
      .dia(dia[15:0]), .dipa(dipa[1:0]), .doa(doa[15:0]), .dopa(dopa[1:0]),
      .dib(dib[15:0]), .dipb(dipb[1:0]), .dob(dob[15:0]), .dopb(dopb[1:0]));
  end else begin : full
    RAMB36 #(.MODE(MODE)) ram (
      .clk(CLK_C),
      .ena({((!ENA_OPEN) ? 1 : 0){PORT_A_CLK_EN}}), .enb({((!ENB_OPEN) ? 1 : 0){PORT_B_CLK_EN}}),
      .rstrama({((!RSA_OPEN) ? 1 : 0){PORT_A_RD_SRST}}), .rstramb({((!RSB_OPEN) ? 1 : 0){PORT_B_RD_SRST}}),
      .addra(PORT_A_ADDR), .addrb(PORT_B_ADDR), .wea(wea), .web(web),
      .dia0({dia[30], dia[28], dia[26], dia[24], dia[22], dia[20], dia[18], dia[16], dia[14], dia[12], dia[10], dia[8], dia[6], dia[4], dia[2], dia[0]}),
      .dia1({dia[31], dia[29], dia[27], dia[25], dia[23], dia[21], dia[19], dia[17], dia[15], dia[13], dia[11], dia[9], dia[7], dia[5], dia[3], dia[1]}),
      .dipa0({dipa[2], dipa[0]}),
      .dipa1({dipa[3], dipa[1]}),
      .doa0({doa[30], doa[28], doa[26], doa[24], doa[22], doa[20], doa[18], doa[16], doa[14], doa[12], doa[10], doa[8], doa[6], doa[4], doa[2], doa[0]}),
      .doa1({doa[31], doa[29], doa[27], doa[25], doa[23], doa[21], doa[19], doa[17], doa[15], doa[13], doa[11], doa[9], doa[7], doa[5], doa[3], doa[1]}),
      .dopa0({dopa[2], dopa[0]}),
      .dopa1({dopa[3], dopa[1]}),
      .dib0({dib[30], dib[28], dib[26], dib[24], dib[22], dib[20], dib[18], dib[16], dib[14], dib[12], dib[10], dib[8], dib[6], dib[4], dib[2], dib[0]}),
      .dib1({dib[31], dib[29], dib[27], dib[25], dib[23], dib[21], dib[19], dib[17], dib[15], dib[13], dib[11], dib[9], dib[7], dib[5], dib[3], dib[1]}),
      .dipb0({dipb[2], dipb[0]}),
      .dipb1({dipb[3], dipb[1]}),
      .dob0({dob[30], dob[28], dob[26], dob[24], dob[22], dob[20], dob[18], dob[16], dob[14], dob[12], dob[10], dob[8], dob[6], dob[4], dob[2], dob[0]}),
      .dob1({dob[31], dob[29], dob[27], dob[25], dob[23], dob[21], dob[19], dob[17], dob[15], dob[13], dob[11], dob[9], dob[7], dob[5], dob[3], dob[1]}),
      .dopb0({dopb[2], dopb[0]}),
      .dopb1({dopb[3], dopb[1]}));
  end endgenerate
endmodule

// A reads and B writes. At full width the low half of the word is on the data pins of
// A, otherwise each port has its own.
module \$__S7_BRAM_SDP_ (...);
  parameter OPTION_SIZE = 36;
  parameter PORT_R_WIDTH = 1;
  parameter PORT_W_WIDTH = 1;
  parameter PORT_W_WR_EN_WIDTH = 1;
  input CLK_C;
  input PORT_R_CLK, PORT_R_CLK_EN, PORT_R_RD_SRST, PORT_W_CLK, PORT_W_CLK_EN;
  input [14:0] PORT_R_ADDR, PORT_W_ADDR;
  input [PORT_W_WR_EN_WIDTH-1:0] PORT_W_WR_EN;
  input [PORT_W_WIDTH-1:0] PORT_W_WR_DATA;
  output [PORT_R_WIDTH-1:0] PORT_R_RD_DATA;
  parameter _TECHMAP_CONSTMSK_PORT_R_CLK_EN_ = 0;
  parameter _TECHMAP_CONSTVAL_PORT_R_CLK_EN_ = 0;
  parameter _TECHMAP_CONSTMSK_PORT_R_RD_SRST_ = 0;
  parameter _TECHMAP_CONSTVAL_PORT_R_RD_SRST_ = 0;
  parameter _TECHMAP_CONSTMSK_PORT_W_CLK_EN_ = 0;
  parameter _TECHMAP_CONSTVAL_PORT_W_CLK_EN_ = 0;
  function [2:0] width_code(input integer width);
    width_code = width == 1 ? 3'b000 : width == 2 ? 3'b001 : width == 4 ? 3'b010 : width == 9 ? 3'b011
               : width == 18 ? 3'b100 : width == 36 ? 3'b101 : 3'b110;
  endfunction
  genvar i;
  localparam [0:0] ENA_OPEN = _TECHMAP_CONSTMSK_PORT_R_CLK_EN_, ENA_INV = ENA_OPEN && !_TECHMAP_CONSTVAL_PORT_R_CLK_EN_;
  localparam [0:0] ENB_OPEN = _TECHMAP_CONSTMSK_PORT_W_CLK_EN_, ENB_INV = ENB_OPEN && !_TECHMAP_CONSTVAL_PORT_W_CLK_EN_;
  localparam [0:0] RSA_OPEN = _TECHMAP_CONSTMSK_PORT_R_RD_SRST_, RSA_INV = RSA_OPEN && !_TECHMAP_CONSTVAL_PORT_R_RD_SRST_;
  wire [63:0] diw;
  wire [7:0] dipw;
  generate
    for (i = 0; i < 64; i = i + 1) begin : di_w
      if (PORT_W_WIDTH < 9) assign diw[i] = i < PORT_W_WIDTH ? PORT_W_WR_DATA[i] : 1'b0;
      else assign diw[i] = i < PORT_W_WIDTH / 9 * 8 ? PORT_W_WR_DATA[i + i / 8] : 1'b0;
    end
    for (i = 0; i < 8; i = i + 1) begin : dip_w
      assign dipw[i] = PORT_W_WIDTH >= 9 && i < PORT_W_WIDTH / 9 ? PORT_W_WR_DATA[9 * i + 8] : 1'b0;
    end
  endgenerate
  wire [63:0] dor;
  wire [7:0] dopr;
  generate
    for (i = 0; i < PORT_R_WIDTH; i = i + 1) begin : do_r
      if (PORT_R_WIDTH < 9) assign PORT_R_RD_DATA[i] = dor[i];
      else if (i % 9 == 8) assign PORT_R_RD_DATA[i] = dopr[i / 9];
      else assign PORT_R_RD_DATA[i] = dor[i - i / 9];
    end
  endgenerate
  wire [7:0] web;
  generate for (i = 0; i < 8; i = i + 1) begin : we_b
    assign web[i] = PORT_W_WR_EN[i % PORT_W_WR_EN_WIDTH];
  end endgenerate
  localparam HALF = OPTION_SIZE == 18;
  // both sides READ_FIRST: a read of the word being written gives the old one
  localparam [25:0] MODE = {width_code(PORT_R_WIDTH), 6'b000000, width_code(PORT_W_WIDTH), 4'b0101, 4'b0000,
                            ENA_INV, ENB_INV, RSA_INV, 1'b1, 2'b11};
  generate if (HALF) begin : half
    localparam BOTH = PORT_W_WIDTH == 36;
    RAMB18 #(.MODE(MODE)) ram (
      .clk(CLK_C),
      .ena({((!ENA_OPEN) ? 1 : 0){PORT_R_CLK_EN}}), .enb({((!ENB_OPEN) ? 1 : 0){PORT_W_CLK_EN}}), .rstrama({((!RSA_OPEN) ? 1 : 0){PORT_R_RD_SRST}}),
      .addra(PORT_R_ADDR[13:0]), .addrb(PORT_W_ADDR[13:0]), .wea(2'b00), .web(web[3:0]),
      .dia({(BOTH ? 1 : 0){diw[15:0]}}), .dipa({(BOTH ? 1 : 0){dipw[1:0]}}),
      .dib(BOTH ? diw[31:16] : diw[15:0]), .dipb(BOTH ? dipw[3:2] : dipw[1:0]),
      .doa(dor[15:0]), .dopa(dopr[1:0]), .dob(dor[31:16]), .dopb(dopr[3:2]));
  end else begin : full
    localparam BOTH = PORT_W_WIDTH == 72;
    wire [31:0] dia = diw[31:0], dib = BOTH ? diw[63:32] : diw[31:0], doa, dob;
    wire [3:0] dipa = dipw[3:0], dipb = BOTH ? dipw[7:4] : dipw[3:0], dopa, dopb;
    assign dor = {dob, doa};
    assign dopr = {dopb, dopa};
    RAMB36 #(.MODE(MODE)) ram (
      .clk(CLK_C),
      .ena({((!ENA_OPEN) ? 1 : 0){PORT_R_CLK_EN}}), .enb({((!ENB_OPEN) ? 1 : 0){PORT_W_CLK_EN}}), .rstrama({((!RSA_OPEN) ? 1 : 0){PORT_R_RD_SRST}}),
      .addra(PORT_R_ADDR), .addrb(PORT_W_ADDR), .wea(4'b0000), .web(web),
      .dia0({(BOTH ? 1 : 0){dia[30], dia[28], dia[26], dia[24], dia[22], dia[20], dia[18], dia[16], dia[14], dia[12], dia[10], dia[8], dia[6], dia[4], dia[2], dia[0]}}),
      .dia1({(BOTH ? 1 : 0){dia[31], dia[29], dia[27], dia[25], dia[23], dia[21], dia[19], dia[17], dia[15], dia[13], dia[11], dia[9], dia[7], dia[5], dia[3], dia[1]}}),
      .dipa0({(BOTH ? 1 : 0){dipa[2], dipa[0]}}),
      .dipa1({(BOTH ? 1 : 0){dipa[3], dipa[1]}}),
      .dib0({dib[30], dib[28], dib[26], dib[24], dib[22], dib[20], dib[18], dib[16], dib[14], dib[12], dib[10], dib[8], dib[6], dib[4], dib[2], dib[0]}),
      .dib1({dib[31], dib[29], dib[27], dib[25], dib[23], dib[21], dib[19], dib[17], dib[15], dib[13], dib[11], dib[9], dib[7], dib[5], dib[3], dib[1]}),
      .dipb0({dipb[2], dipb[0]}),
      .dipb1({dipb[3], dipb[1]}),
      .doa0({doa[30], doa[28], doa[26], doa[24], doa[22], doa[20], doa[18], doa[16], doa[14], doa[12], doa[10], doa[8], doa[6], doa[4], doa[2], doa[0]}),
      .doa1({doa[31], doa[29], doa[27], doa[25], doa[23], doa[21], doa[19], doa[17], doa[15], doa[13], doa[11], doa[9], doa[7], doa[5], doa[3], doa[1]}),
      .dopa0({dopa[2], dopa[0]}),
      .dopa1({dopa[3], dopa[1]}),
      .dob0({dob[30], dob[28], dob[26], dob[24], dob[22], dob[20], dob[18], dob[16], dob[14], dob[12], dob[10], dob[8], dob[6], dob[4], dob[2], dob[0]}),
      .dob1({dob[31], dob[29], dob[27], dob[25], dob[23], dob[21], dob[19], dob[17], dob[15], dob[13], dob[11], dob[9], dob[7], dob[5], dob[3], dob[1]}),
      .dopb0({dopb[2], dopb[0]}),
      .dopb1({dopb[3], dopb[1]}));
  end endgenerate
endmodule
