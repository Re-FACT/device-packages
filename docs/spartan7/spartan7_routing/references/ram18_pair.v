// check model of ram18_pair.eblif, written by make_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_ram18_pair(input clk, input uaad0, input uaad1, input uaad2, input uaad3, input uatop, input uaen, input uawe0, input uad0, input uad1, input uad2, input uad3, input uad4, input uad5, input uad6, input uad7, input uap0, input rsua, input ubad0, input ubad1, input ubad2, input ubad3, input ubtop, input uben, input ubwe0, input ubd0, input ubd1, input ubd2, input ubd3, input ubd4, input ubd5, input ubd6, input ubd7, input ubp0, input rsub, input vaad0, input vaad1, input vaad2, input vaad3, input vatop, input vaen, input vawe0, input vawe1, input vad0, input vad1, input vad2, input vad3, input vad4, input vad5, input vad6, input vad7, input vad8, input vad9, input vad10, input vad11, input vad12, input vad13, input vad14, input vad15, input vap0, input vap1, input rsva, input rsrva, input varce, input vbad0, input vbad1, input vbad2, input vbad3, input vbtop, input vben, input vbwe0, input vbwe1, input vbd0, input vbd1, input vbd2, input vbd3, input vbd4, input vbd5, input vbd6, input vbd7, input vbd8, input vbd9, input vbd10, input vbd11, input vbd12, input vbd13, input vbd14, input vbd15, input vbp0, input vbp1, input rsvb, input rsrvb, input vbrce, output uaq0_o, output uaq1_o, output uaq2_o, output uaq3_o, output uaq4_o, output uaq5_o, output uaq6_o, output uaq7_o, output uaqp0_o, output ubq0_o, output ubq1_o, output ubq2_o, output ubq3_o, output ubq4_o, output ubq5_o, output ubq6_o, output ubq7_o, output ubqp0_o, output vaq0_o, output vaq1_o, output vaq2_o, output vaq3_o, output vaq4_o, output vaq5_o, output vaq6_o, output vaq7_o, output vaq8_o, output vaq9_o, output vaq10_o, output vaq11_o, output vaq12_o, output vaq13_o, output vaq14_o, output vaq15_o, output vaqp0_o, output vaqp1_o, output vbq0_o, output vbq1_o, output vbq2_o, output vbq3_o, output vbq4_o, output vbq5_o, output vbq6_o, output vbq7_o, output vbq8_o, output vbq9_o, output vbq10_o, output vbq11_o, output vbq12_o, output vbq13_o, output vbq14_o, output vbq15_o, output vbqp0_o, output vbqp1_o);
  reg [8:0] storeu [0:31];
  integer iu;
  initial for (iu = 0; iu < 32; iu = iu + 1) storeu[iu] = 0;
  wire uaw0 = uawe0 & !uatop;
  wire [4:0] at_ua = {uatop, {uaad3, uaad2, uaad1, uaad0}};
  wire [8:0] wd_ua = {uap0, uad7, uad6, uad5, uad4, uad3, uad2, uad1, uad0};
  reg [8:0] new_ua, out_ua = 0, late_ua = 0;
  always @(*) begin
    new_ua = storeu[at_ua];
    if (uaw0) begin new_ua[7:0] = wd_ua[7:0]; new_ua[8] = wd_ua[8]; end
  end
  always @(posedge clk) if (uaen) begin
    if (uaw0) storeu[at_ua] <= new_ua;
    if (rsua) out_ua <= 0; else out_ua <= storeu[at_ua];
  end
  wire uaq0 = out_ua[0];
  wire uaq1 = out_ua[1];
  wire uaq2 = out_ua[2];
  wire uaq3 = out_ua[3];
  wire uaq4 = out_ua[4];
  wire uaq5 = out_ua[5];
  wire uaq6 = out_ua[6];
  wire uaq7 = out_ua[7];
  wire uaqp0 = out_ua[8];
  wire ubw0 = ubwe0 & ubtop;
  wire [4:0] at_ub = {ubtop, {ubad3, ubad2, ubad1, ubad0}};
  wire [8:0] wd_ub = {ubp0, ubd7, ubd6, ubd5, ubd4, ubd3, ubd2, ubd1, ubd0};
  reg [8:0] new_ub, out_ub = 0, late_ub = 0;
  always @(*) begin
    new_ub = storeu[at_ub];
    if (ubw0) begin new_ub[7:0] = wd_ub[7:0]; new_ub[8] = wd_ub[8]; end
  end
  always @(posedge clk) if (uben) begin
    if (ubw0) storeu[at_ub] <= new_ub;
    if (rsub) out_ub <= 0; else out_ub <= storeu[at_ub];
  end
  wire ubq0 = out_ub[0];
  wire ubq1 = out_ub[1];
  wire ubq2 = out_ub[2];
  wire ubq3 = out_ub[3];
  wire ubq4 = out_ub[4];
  wire ubq5 = out_ub[5];
  wire ubq6 = out_ub[6];
  wire ubq7 = out_ub[7];
  wire ubqp0 = out_ub[8];
  reg [17:0] storev [0:31];
  integer iv;
  initial for (iv = 0; iv < 32; iv = iv + 1) storev[iv] = 0;
  wire vaw0 = vawe0 & !vatop;
  wire vaw1 = vawe1 & !vatop;
  wire [4:0] at_va = {vatop, {vaad3, vaad2, vaad1, vaad0}};
  wire [17:0] wd_va = {vap1, vap0, vad15, vad14, vad13, vad12, vad11, vad10, vad9, vad8, vad7, vad6, vad5, vad4, vad3, vad2, vad1, vad0};
  reg [17:0] new_va, out_va = 0, late_va = 0;
  always @(*) begin
    new_va = storev[at_va];
    if (vaw0) begin new_va[7:0] = wd_va[7:0]; new_va[16] = wd_va[16]; end
    if (vaw1) begin new_va[15:8] = wd_va[15:8]; new_va[17] = wd_va[17]; end
  end
  always @(posedge clk) if (vaen) begin
    if (vaw0 | vaw1) storev[at_va] <= new_va;
    if (rsva) out_va <= 0; else out_va <= new_va;
  end
  always @(posedge clk) if (rsrva) late_va <= 0; else if (varce) late_va <= out_va;
  wire vaq0 = late_va[0];
  wire vaq1 = late_va[1];
  wire vaq2 = late_va[2];
  wire vaq3 = late_va[3];
  wire vaq4 = late_va[4];
  wire vaq5 = late_va[5];
  wire vaq6 = late_va[6];
  wire vaq7 = late_va[7];
  wire vaq8 = late_va[8];
  wire vaq9 = late_va[9];
  wire vaq10 = late_va[10];
  wire vaq11 = late_va[11];
  wire vaq12 = late_va[12];
  wire vaq13 = late_va[13];
  wire vaq14 = late_va[14];
  wire vaq15 = late_va[15];
  wire vaqp0 = late_va[16];
  wire vaqp1 = late_va[17];
  wire vbw0 = vbwe0 & vbtop;
  wire vbw1 = vbwe1 & vbtop;
  wire [4:0] at_vb = {vbtop, {vbad3, vbad2, vbad1, vbad0}};
  wire [17:0] wd_vb = {vbp1, vbp0, vbd15, vbd14, vbd13, vbd12, vbd11, vbd10, vbd9, vbd8, vbd7, vbd6, vbd5, vbd4, vbd3, vbd2, vbd1, vbd0};
  reg [17:0] new_vb, out_vb = 0, late_vb = 0;
  always @(*) begin
    new_vb = storev[at_vb];
    if (vbw0) begin new_vb[7:0] = wd_vb[7:0]; new_vb[16] = wd_vb[16]; end
    if (vbw1) begin new_vb[15:8] = wd_vb[15:8]; new_vb[17] = wd_vb[17]; end
  end
  always @(posedge clk) if (vben) begin
    if (vbw0 | vbw1) storev[at_vb] <= new_vb;
    if (rsvb) out_vb <= 0; else out_vb <= new_vb;
  end
  always @(posedge clk) if (rsrvb) late_vb <= 0; else if (vbrce) late_vb <= out_vb;
  wire vbq0 = late_vb[0];
  wire vbq1 = late_vb[1];
  wire vbq2 = late_vb[2];
  wire vbq3 = late_vb[3];
  wire vbq4 = late_vb[4];
  wire vbq5 = late_vb[5];
  wire vbq6 = late_vb[6];
  wire vbq7 = late_vb[7];
  wire vbq8 = late_vb[8];
  wire vbq9 = late_vb[9];
  wire vbq10 = late_vb[10];
  wire vbq11 = late_vb[11];
  wire vbq12 = late_vb[12];
  wire vbq13 = late_vb[13];
  wire vbq14 = late_vb[14];
  wire vbq15 = late_vb[15];
  wire vbqp0 = late_vb[16];
  wire vbqp1 = late_vb[17];
  assign uaq0_o = uaq0;
  assign uaq1_o = uaq1;
  assign uaq2_o = uaq2;
  assign uaq3_o = uaq3;
  assign uaq4_o = uaq4;
  assign uaq5_o = uaq5;
  assign uaq6_o = uaq6;
  assign uaq7_o = uaq7;
  assign uaqp0_o = uaqp0;
  assign ubq0_o = ubq0;
  assign ubq1_o = ubq1;
  assign ubq2_o = ubq2;
  assign ubq3_o = ubq3;
  assign ubq4_o = ubq4;
  assign ubq5_o = ubq5;
  assign ubq6_o = ubq6;
  assign ubq7_o = ubq7;
  assign ubqp0_o = ubqp0;
  assign vaq0_o = vaq0;
  assign vaq1_o = vaq1;
  assign vaq2_o = vaq2;
  assign vaq3_o = vaq3;
  assign vaq4_o = vaq4;
  assign vaq5_o = vaq5;
  assign vaq6_o = vaq6;
  assign vaq7_o = vaq7;
  assign vaq8_o = vaq8;
  assign vaq9_o = vaq9;
  assign vaq10_o = vaq10;
  assign vaq11_o = vaq11;
  assign vaq12_o = vaq12;
  assign vaq13_o = vaq13;
  assign vaq14_o = vaq14;
  assign vaq15_o = vaq15;
  assign vaqp0_o = vaqp0;
  assign vaqp1_o = vaqp1;
  assign vbq0_o = vbq0;
  assign vbq1_o = vbq1;
  assign vbq2_o = vbq2;
  assign vbq3_o = vbq3;
  assign vbq4_o = vbq4;
  assign vbq5_o = vbq5;
  assign vbq6_o = vbq6;
  assign vbq7_o = vbq7;
  assign vbq8_o = vbq8;
  assign vbq9_o = vbq9;
  assign vbq10_o = vbq10;
  assign vbq11_o = vbq11;
  assign vbq12_o = vbq12;
  assign vbq13_o = vbq13;
  assign vbq14_o = vbq14;
  assign vbq15_o = vbq15;
  assign vbqp0_o = vbqp0;
  assign vbqp1_o = vbqp1;
endmodule
