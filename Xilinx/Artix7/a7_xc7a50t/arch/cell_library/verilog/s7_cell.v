//-------------------------------------------
// One 7-series storage element: flip-flop or latch.
//
// mode[0] latch        0: flip-flop, 1: latch
// mode[1] clk_inv      invert the clock (falling edge, or gate active low)
// mode[2] sr_en        the slice SR signal acts on this element
// mode[3] sr_sync      SR is synchronous (flip-flop only)
// mode[4] ce_en        the slice CE signal acts on this element
// mode[5] srval        value loaded by SR
// mode[6] open         latch held transparent: AND2B1L (srval 0), OR2L (srval 1)
// mode[7] init         value loaded by the global set/reset, as after configuration
//
// SR has priority over CE.
//-------------------------------------------
`timescale 1ns / 1ps

module s7_cell (
  input d,
  input ce,
  input sr,
  input clk,
  input gsr,
  output q,
  input [0:7] mode
);
  wire latch = mode[0], clk_inv = mode[1], sr_en = mode[2], sr_sync = mode[3];
  wire ce_en = mode[4], srval = mode[5], open = mode[6], init = mode[7];

  wire eclk = clk ^ clk_inv;
  wire enable = !ce_en || ce;
  // held back during gsr, so that an SR active at its end takes effect then
  wire async_sr = sr_en && !sr_sync && sr && !gsr;
  wire gate = open || (eclk && enable);

  reg ff_q, latch_q;

  always @(posedge eclk or posedge gsr or posedge async_sr) begin
    if (gsr) ff_q <= init;
    else if (async_sr) ff_q <= srval;
    else if (sr_en && sr_sync && sr) ff_q <= srval;
    else if (enable) ff_q <= d;
  end

  always @* begin
    if (gsr) latch_q = init;
    else if (async_sr) latch_q = srval;
    else if (gate) latch_q = d;
  end

  assign q = latch ? latch_q : ff_q;
endmodule
