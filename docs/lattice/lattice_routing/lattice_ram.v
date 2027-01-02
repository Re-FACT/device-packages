//-------------------------------------------
// iCE40 block RAM of 4 Kb, one write and one read port.
// Written for this model; not a vendor netlist.
//
// Bit n of a word is element n of its port. mode:
//   mode[0:1]  write width: 0 x16, 1 x8, 2 x4, 3 x2     mode[2:3]  read width
//   mode[4]    write on the falling edge                mode[5]    read on the falling edge
//   mode[6:9]  the pins we, wclke, re, rclke act; else they count as 1
// A word of 16 bits is at addr[7:0]. Narrower widths take the bits of it with the numbers
// addr[8], addr[9:8] or addr[10:8] in each pair, four or eight, on data pins 0, 2, 4...;
// 1, 5, 9, 13; or 3, 11. mask has a 1 for each bit to keep, in x16 only.
// A read of a word written at the same edge gives the old word. The contents start at 0:
// initial contents are not modelled, and the read data starts at 0 as well.
//-------------------------------------------
`timescale 1ns / 1ps

module lattice_ram (
  input clk, input gsr,
  input we, input wclke, input re, input rclke,
  input [0:10] waddr, input [0:10] raddr,
  input [0:15] wdata, input [0:15] mask,
  output reg [0:15] rdata,
  input [0:9] mode
);
  reg [15:0] mem [0:255];
  integer i;
  initial for (i = 0; i < 256; i = i + 1) mem[i] = 0;

  wire [1:0] wide_w = {mode[1], mode[0]}, wide_r = {mode[3], mode[2]};
  wire write = (we || !mode[6]) && (wclke || !mode[7]);
  wire read = (re || !mode[8]) && (rclke || !mode[9]);
  wire [7:0] row_w = {waddr[7], waddr[6], waddr[5], waddr[4], waddr[3], waddr[2], waddr[1], waddr[0]};
  wire [7:0] row_r = {raddr[7], raddr[6], raddr[5], raddr[4], raddr[3], raddr[2], raddr[1], raddr[0]};
  wire [2:0] part_w = {waddr[10], waddr[9], waddr[8]}, part_r = {raddr[10], raddr[9], raddr[8]};

  // the data pin of bit b of a word, and whether the address selects that bit
  function [3:0] pin(input [1:0] wide, input [3:0] b);
    case (wide)
      0: pin = b;
      1: pin = {b[3:1], 1'b0};
      2: pin = {b[3:2], 2'b01};
      3: pin = {b[3], 3'b011};
    endcase
  endfunction
  function chosen(input [1:0] wide, input [2:0] part, input [3:0] b);
    case (wide)
      0: chosen = 1;
      1: chosen = b[0] == part[0];
      2: chosen = b[1:0] == part[1:0];
      3: chosen = b[2:0] == part;
    endcase
  endfunction

  integer w, r;
  wire wclk = clk ^ mode[4], rclk = clk ^ mode[5];
  always @(posedge wclk)
    if (write && !gsr)
      for (w = 0; w < 16; w = w + 1)
        if (chosen(wide_w, part_w, w) && !(wide_w == 0 && mask[w])) mem[row_w][w] <= wdata[pin(wide_w, w)];

  reg [0:15] next;
  always @(posedge rclk or posedge gsr)
    if (gsr) rdata <= 0;
    else if (read) begin
      next = 0;
      for (r = 0; r < 16; r = r + 1)
        if (chosen(wide_r, part_r, r)) next[pin(wide_r, r)] = mem[row_r][r];
      rdata <= next;
    end
endmodule
