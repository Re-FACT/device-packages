// check model of dsp_pattern.eblif, written by make_references.py
`default_nettype wire
`timescale 1ns/1ps
module ref_dsp_pattern(input clk, input en, input rs, input st, output p0_o, output p1_o, output p2_o, output hit_o, output other_o, output under_o);
  reg [47:0] count = 0;
  reg hit = 0, last = 0, other = 0, last_other = 0;
  wire [47:0] next = count + st;
  always @(posedge clk)
    if (rs || hit) begin count <= 0; hit <= 0; last <= 0; other <= 0; last_other <= 0; end
    else if (en) begin
      count <= next; hit <= next[2:0] == 5; last <= hit; other <= next[2:0] == 2; last_other <= other;
    end
  wire over = last & !hit & !other, under = last_other & !hit & !other;
  wire p0 = count[0];
  wire p1 = count[1];
  wire p2 = count[2];
  assign p0_o = p0;
  assign p1_o = p1;
  assign p2_o = p2;
  assign hit_o = hit;
  assign other_o = other;
  assign under_o = under;
endmodule
