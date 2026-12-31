// check model of dsp_pipeline.eblif, written by make_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_dsp_pipeline(input clk, input a0, input a1, input a2, input a3, input a4, input a5, input b0, input b1, input b2, input b3, input b4, input b5, input c0, input c1, input c2, input c3, input c4, input c5, input c6, input c7, input d0, input d1, input d2, input d3, input d4, input d5, input op0, input op1, input op2, input en_a, input en_b, input en_c, input en_d, input en_m, input en_p, input en_ctrl, input en_carry, input en_alu, input en_in, input rs_a, input rs_b, input rs_c, input rs_d, input rs_m, input rs_p, input rs_ctrl, input rs_carry, input rs_alu, input rs_in, input ci, output p0_o, output p1_o, output p2_o, output p3_o, output p4_o, output p5_o, output p6_o, output p7_o, output p8_o, output p9_o, output p10_o, output p11_o, output p12_o, output p13_o, output p14_o, output p15_o, output p16_o, output p17_o, output p18_o, output p19_o, output p20_o, output p21_o, output p22_o, output p23_o, output p24_o, output p25_o, output p26_o, output p27_o, output p28_o, output p29_o, output p30_o, output p31_o, output p32_o, output p33_o, output p34_o, output p35_o, output p36_o, output p37_o, output p38_o, output p39_o, output p40_o, output p41_o, output p42_o, output p43_o, output p44_o, output p45_o, output p46_o, output p47_o);
  wire signed [5:0] va = {a5, a4, a3, a2, a1, a0};
  wire signed [5:0] vb = {b5, b4, b3, b2, b1, b0};
  wire signed [7:0] vc = {c7, c6, c5, c4, c3, c2, c1, c0};
  wire signed [5:0] vd = {d5, d4, d3, d2, d1, d0};
  reg signed [24:0] ra1 = 0, ra2 = 0, rd = 0, rad = 0;
  reg signed [17:0] rb1 = 0, rb2 = 0;
  reg signed [47:0] rc = 0, rp = 0;
  reg signed [42:0] rm = 0;
  // live: OPMODE and INMODE hold their code, not the zeros of a reset
  reg live = 0, use_d = 0, subtract = 0, invert = 0, ci_q = 0, co = 0;
  wire signed [24:0] ea = va, ed = vd;
  wire signed [47:0] ec = vc, wide = rm;
  wire [47:0] x = live ? wide : 48'b0, z = live ? rc : 48'b0;
  // ALUMODE 0 or 3: Z - X is the inverse of ~Z + X
  wire [48:0] sum = {1'b0, invert ? ~z : z} + {1'b0, x} + ci_q;
  always @(posedge clk) begin
    if (rs_a) begin ra1 <= 0; ra2 <= 0; end else if (en_a) begin ra1 <= ea; ra2 <= ra1; end
    if (rs_b) begin rb1 <= 0; rb2 <= 0; end else if (en_b) begin rb1 <= vb; rb2 <= rb1; end
    if (rs_c) rc <= 0; else if (en_c) rc <= ec;
    if (rs_d) begin rd <= 0; rad <= 0; end
    else if (en_d) begin rd <= ed; rad <= subtract ? (use_d ? rd : 25'sd0) - ra2 : (use_d ? rd : 25'sd0) + ra2; end
    if (rs_m) rm <= 0; else if (en_m) rm <= rad * rb2;
    if (rs_p) rp <= 0; else if (en_p) rp <= invert ? ~sum[47:0] : sum[47:0];
    if (rs_ctrl) live <= 0; else if (en_ctrl) live <= 1;
    if (rs_in) begin use_d <= 0; subtract <= 0; end else if (en_in) begin use_d <= op0; subtract <= op1; end
    if (rs_alu) invert <= 0; else if (en_alu) invert <= op2;
    if (rs_carry) ci_q <= 0; else if (en_carry) ci_q <= ci;
  end
  wire p0 = rp[0];
  wire p1 = rp[1];
  wire p2 = rp[2];
  wire p3 = rp[3];
  wire p4 = rp[4];
  wire p5 = rp[5];
  wire p6 = rp[6];
  wire p7 = rp[7];
  wire p8 = rp[8];
  wire p9 = rp[9];
  wire p10 = rp[10];
  wire p11 = rp[11];
  wire p12 = rp[12];
  wire p13 = rp[13];
  wire p14 = rp[14];
  wire p15 = rp[15];
  wire p16 = rp[16];
  wire p17 = rp[17];
  wire p18 = rp[18];
  wire p19 = rp[19];
  wire p20 = rp[20];
  wire p21 = rp[21];
  wire p22 = rp[22];
  wire p23 = rp[23];
  wire p24 = rp[24];
  wire p25 = rp[25];
  wire p26 = rp[26];
  wire p27 = rp[27];
  wire p28 = rp[28];
  wire p29 = rp[29];
  wire p30 = rp[30];
  wire p31 = rp[31];
  wire p32 = rp[32];
  wire p33 = rp[33];
  wire p34 = rp[34];
  wire p35 = rp[35];
  wire p36 = rp[36];
  wire p37 = rp[37];
  wire p38 = rp[38];
  wire p39 = rp[39];
  wire p40 = rp[40];
  wire p41 = rp[41];
  wire p42 = rp[42];
  wire p43 = rp[43];
  wire p44 = rp[44];
  wire p45 = rp[45];
  wire p46 = rp[46];
  wire p47 = rp[47];
  assign p0_o = p0;
  assign p1_o = p1;
  assign p2_o = p2;
  assign p3_o = p3;
  assign p4_o = p4;
  assign p5_o = p5;
  assign p6_o = p6;
  assign p7_o = p7;
  assign p8_o = p8;
  assign p9_o = p9;
  assign p10_o = p10;
  assign p11_o = p11;
  assign p12_o = p12;
  assign p13_o = p13;
  assign p14_o = p14;
  assign p15_o = p15;
  assign p16_o = p16;
  assign p17_o = p17;
  assign p18_o = p18;
  assign p19_o = p19;
  assign p20_o = p20;
  assign p21_o = p21;
  assign p22_o = p22;
  assign p23_o = p23;
  assign p24_o = p24;
  assign p25_o = p25;
  assign p26_o = p26;
  assign p27_o = p27;
  assign p28_o = p28;
  assign p29_o = p29;
  assign p30_o = p30;
  assign p31_o = p31;
  assign p32_o = p32;
  assign p33_o = p33;
  assign p34_o = p34;
  assign p35_o = p35;
  assign p36_o = p36;
  assign p37_o = p37;
  assign p38_o = p38;
  assign p39_o = p39;
  assign p40_o = p40;
  assign p41_o = p41;
  assign p42_o = p42;
  assign p43_o = p43;
  assign p44_o = p44;
  assign p45_o = p45;
  assign p46_o = p46;
  assign p47_o = p47;
endmodule
