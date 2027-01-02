#!/usr/bin/env python3
"""Compare lattice_ram.v with the SB_RAM40_4K model of Yosys. Needs Yosys and iverilog.

    check_ram_cell.py <empty work directory>

All 64 combinations of write width, read width and clock edges get the same random
signals. Then a cell that ignores the falling write edge has to be noticed.
"""
import itertools
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHANGES = 15000


def bench():
    def turned(bus, width):
        return "{" + ", ".join(f"{bus}[{i}]" for i in range(width)) + "}"

    text = f"""`timescale 1ns/1ps
module tb;
  reg clk = 0, gsr = 0, we = 0, wclke = 0, re = 0, rclke = 0;
  reg [10:0] wa = 0, ra = 0;
  reg [15:0] d = 0, mask = 0;
  integer i, k, errors = 0, seen = 0;
  wire [0:10] wa_t = {turned("wa", 11)}, ra_t = {turned("ra", 11)};
  wire [0:15] d_t = {turned("d", 16)}, mask_t = {turned("mask", 16)};
  always #10 clk = !clk;
  initial begin
    #1 gsr = 1; #3 gsr = 0;
    for (k = 0; k < {CHANGES}; k = k + 1) begin
      @(clk);
      #5 we = $random; wclke = $random; re = $random; rclke = $random; d = $random; mask = $random;
      wa = $random & 11'h733; ra = $random & 11'h733;       // few words, so that reads meet writes
    end
    $display("seen=%0d errors=%0d", seen, errors); $finish;
  end
"""
    for n, (w, r, fall_w, fall_r) in enumerate(itertools.product(range(4), range(4), (0, 1), (0, 1))):
        cell = "SB_RAM40_4K" + "NR" * fall_r + "NW" * fall_w
        mode = ", ".join(f"1'b{b}" for b in (w & 1, w >> 1, r & 1, r >> 1, fall_w, fall_r, 1, 1, 1, 1))
        text += f"""
  wire [15:0] a{n};
  wire [0:15] b{n};
  {cell} #(.WRITE_MODE({w}), .READ_MODE({r})) yosys{n} (.RDATA(a{n}), .RCLK{"N" * fall_r}(clk), .RCLKE(rclke), .RE(re), .RADDR(ra),
    .WCLK{"N" * fall_w}(clk), .WCLKE(wclke), .WE(we), .WADDR(wa), .MASK(mask), .WDATA(d));
  lattice_ram cell{n} (.clk(clk), .gsr(gsr), .we(we), .wclke(wclke), .re(re), .rclke(rclke), .waddr(wa_t), .raddr(ra_t),
    .wdata(d_t), .mask(mask_t), .rdata(b{n}), .mode({{{mode}}}));
  // the model of Yosys is x until its first read
  always @(clk) #3 for (i = 0; i < 16; i = i + 1) if (a{n}[i] !== 1'bx) begin
    seen = seen + 1;
    if (a{n}[i] !== b{n}[i]) errors = errors + 1;
  end
"""
    return text + "endmodule\n"


def run(work, name, cell):
    share = subprocess.run(["yosys-config", "--datdir"], capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["iverilog", "-g2012", "-DNO_ICE40_DEFAULT_ASSIGNMENTS", "-o", work / name, work / "tb.v", cell,
                    f"{share}/ice40/cells_sim.v"], check=True)
    out = subprocess.run(["vvp", work / name], capture_output=True, text=True, check=True).stdout
    return map(int, re.search(r"seen=(\d+) errors=(\d+)", out).groups())


if __name__ == "__main__":
    work = Path(sys.argv[1]).resolve()
    work.mkdir(parents=True)
    (work / "tb.v").write_text(bench())
    seen, errors = run(work, "good", HERE / "lattice_ram.v")
    assert seen and not errors, f"{errors} of {seen} bits differ"
    print(f"lattice_ram: {seen} bits equal those of the Yosys model, in 64 modes")
    text = (HERE / "lattice_ram.v").read_text()
    assert "clk ^ mode[4]" in text
    (work / "broken.v").write_text(text.replace("clk ^ mode[4]", "clk"))
    assert list(run(work, "bad", work / "broken.v"))[1], "a broken cell was not noticed"
    print("lattice_ram: a broken cell is noticed")
