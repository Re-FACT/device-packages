"""Synthesize Verilog to the primitives of the iCE40 or ECP5 fabric, with Yosys.

Inferred: LUT4, flip-flops with enable and set/reset on either clock edge, carry chains,
and the five input mux of an ECP5 slice. Not inferred: block RAM, DSP, LUT RAM, latches.
"""
import itertools
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
MIN_CHAIN = 3

BOXES = {
    "ice40": """(* blackbox *) module ICE_CARRY (input i1, i2, ci, output co, cx); parameter [1:0] MODE = 0; endmodule
(* blackbox *) module ICE_FF (input d, e, r, clk, output q); parameter [4:0] MODE = 0; endmodule
""",
    "ecp5": """(* blackbox *) module ECP_CARRY (input s, di, ci, output o, co); parameter [0:0] MODE = 0; endmodule
(* blackbox *) module ECP_PFUMX (input i0, i1, s, output o); endmodule
(* blackbox *) module ECP_FF (input d, e, r, clk, output q); parameter [4:0] MODE = 0; endmodule
"""}

# One bit of a chain: the sum from a LUT, its carry in from the bit before
BITS = {
    # LUT input I3 takes the carry; the first bit takes a constant one from its mode
    "ice40": """
  localparam START = _TECHMAP_CONSTMSK_CI_ === 1'b0;     // a carry in that is a signal takes a bit
  wire [WIDTH+START-1:0] co, cx;
  generate
    if (START) ICE_CARRY #(.MODE(2'b10)) first (.i1(CI), .i2(CI), .co(co[0]));
    for (i = 0; i < WIDTH; i = i + 1) begin : bits
      if (i + START == 0)
        ICE_CARRY #(.MODE({1'b1, _TECHMAP_CONSTVAL_CI_ === 1'b1})) c (.i1(AA[i]), .i2(BB[i]), .co(co[i]), .cx(cx[i]));
      else
        ICE_CARRY #(.MODE(2'b00)) c (.i1(AA[i]), .i2(BB[i]), .ci(co[i+START-1]), .co(co[i+START]), .cx(cx[i]));
      SUM_LUT sum (.a(AA[i]), .b(BB[i]), .c(cx[i]), .o(Y[i]));
    end
  endgenerate
""",
    # the first bit only brings in the carry
    "ecp5": """
  wire [WIDTH:0] co;
  wire [WIDTH-1:0] s;
  ECP_CARRY #(.MODE(1'b1)) first (.di(CI), .co(co[0]));
  generate
    for (i = 0; i < WIDTH; i = i + 1) begin : bits
      HALF_LUT half (.a(AA[i]), .b(BB[i]), .o(s[i]));
      ECP_CARRY #(.MODE(1'b0)) c (.s(s[i]), .di(AA[i]), .ci(co[i]), .o(Y[i]), .co(co[i+1]));
    end
  endgenerate
"""}

ALU = """(* techmap_celltype = "$alu" *)
module _80_fabric_alu (A, B, CI, BI, X, Y, CO);
  parameter A_SIGNED = 0, B_SIGNED = 0, A_WIDTH = 1, B_WIDTH = 1, Y_WIDTH = 1;
  parameter _TECHMAP_CONSTMSK_CI_ = 0, _TECHMAP_CONSTVAL_CI_ = 0;
  localparam WIDTH = Y_WIDTH;
  input [A_WIDTH-1:0] A;
  input [B_WIDTH-1:0] B;
  input CI, BI;
  output [Y_WIDTH-1:0] X, Y, CO;
  wire _TECHMAP_FAIL_ = Y_WIDTH < MIN_CHAIN || Y_WIDTH > `MAX_CHAIN;
  wire [Y_WIDTH-1:0] AA, B_buf;
  \\$pos #(.A_SIGNED(A_SIGNED), .A_WIDTH(A_WIDTH), .Y_WIDTH(Y_WIDTH)) pa (.A(A), .Y(AA));
  \\$pos #(.A_SIGNED(B_SIGNED), .A_WIDTH(B_WIDTH), .Y_WIDTH(Y_WIDTH)) pb (.A(B), .Y(B_buf));
  wire [Y_WIDTH-1:0] BB = B_buf ^ {Y_WIDTH{BI}};
  genvar i;
BITS
  assign X = AA ^ BB;
  // the carry leaves the chain only through a sum, so a carry out is worked back from it
  assign CO = (AA & BB) | ((AA | BB) & (Y ^ AA ^ BB));
endmodule
"""

CELLS = """(* keep_hierarchy, blackbox *) module SUM_LUT (input a, b, c, output o); endmodule
(* keep_hierarchy, blackbox *) module HALF_LUT (input a, b, output o); endmodule
"""


def ff_map(family):
    """techmap rules of the flip-flops. MODE: e used, r used, asynchronous, value, falling edge."""
    model, text = {"ice40": "ICE_FF", "ecp5": "ECP_FF"}[family], []

    def rule(kind, pins, mode):
        ports = {"D": "d", "C": "clk", "E": "e", "R": "r"}
        text.append(f"module \\$_{kind}_ (input {', '.join(pins)}, output Q);\n"
                    "  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;\n  wire _TECHMAP_REMOVEINIT_Q_ = 1;\n"
                    f"  {model} #(.MODE({{{mode}}})) _TECHMAP_REPLACE_ ("
                    + ", ".join(f".{ports[p]}({p})" for p in pins) + ", .q(Q));\nendmodule\n")

    for clock, edge in (("P", "1'b0"), ("N", "1'b1")):
        start = "_TECHMAP_WIREINIT_Q_ === 1'b1"
        rule(f"DFF_{clock}", "DC", f"3'b000, {start}, {edge}")
        rule(f"DFFE_{clock}P", "DCE", f"3'b100, {start}, {edge}")
        for v in "01":
            rule(f"DFF_{clock}P{v}", "DCR", f"3'b011, 1'b{v}, {edge}")
            rule(f"DFFE_{clock}P{v}P", "DCRE", f"3'b111, 1'b{v}, {edge}")
            rule(f"SDFF_{clock}P{v}", "DCR", f"3'b010, 1'b{v}, {edge}")
            rule(f"{'SDFFCE' if family == 'ice40' else 'SDFFE'}_{clock}P{v}P", "DCRE", f"3'b110, 1'b{v}, {edge}")
    return "".join(text)


LEGAL = {"ice40": "DFF_?_ DFFE_?P_ DFF_?P?_ DFFE_?P?P_ SDFF_?P?_ SDFFCE_?P?P_",
         "ecp5": "DFF_?_ DFFE_?P_ DFF_?P?_ DFFE_?P?P_ SDFF_?P?_ SDFFE_?P?P_"}

LUT5 = """module \\$lut (A, Y);
  parameter WIDTH = 0, LUT = 0;
  input [WIDTH-1:0] A;
  output Y;
  generate if (WIDTH == 5) begin
    wire low, high;
    \\$lut #(.WIDTH(4), .LUT(LUT[15:0])) l (.A(A[3:0]), .Y(low));
    \\$lut #(.WIDTH(4), .LUT(LUT[31:16])) h (.A(A[3:0]), .Y(high));
    ECP_PFUMX m (.i0(low), .i1(high), .s(A[4]), .o(Y));
  end else wire _TECHMAP_FAIL_ = 1;
  endgenerate
endmodule
"""


def script(family, sources, top, work, max_chain):
    def init(kind):
        # iCE40 always starts at 0; ECP5 at the set/reset value, or at either without one
        return "0" if family == "ice40" else "01" if "P?" not in kind else "r"

    legal = " ".join(f"-cell $_{kind} {init(kind)}" for kind in LEGAL[family].split())
    lines = [f"read_verilog -lib {work}/boxes.v", *(f"read_verilog {s}" for s in sources),
             f"synth -top {top} -flatten -run begin:fine", "memory_map", "opt -full",
             f"techmap -map +/techmap.v -map {work}/alu.v -D MAX_CHAIN={max_chain}", "opt -fast",
             f"dfflegalize {legal}", f"techmap -map {work}/ff.v", "opt -fast", "simplemap"]
    lines += ["abc -luts 2,2,2,2,4", "opt_clean", f"techmap -map {work}/lut5.v"] if family == "ecp5" else ["abc -lut 4"]
    lines += ["opt_clean", "splitnets -ports -format __", "opt_clean", "check -assert",
              f"write_blif -param {work}/yosys.blif"]
    return "\n".join(lines) + "\n"


def synthesize(family, sources, top, work, max_chain=32):
    """Write <top>.eblif into work and return its text."""
    work = Path(work).resolve()
    (work / "boxes.v").write_text(BOXES[family] + CELLS)
    (work / "alu.v").write_text(ALU.replace("BITS", BITS[family]).replace("MIN_CHAIN", str(MIN_CHAIN)))
    (work / "ff.v").write_text(ff_map(family))
    (work / "lut5.v").write_text(LUT5)
    (work / "synth.ys").write_text(script(family, sources, top, work, max_chain))
    done = subprocess.run(["yosys", "-q", "-l", str(work / "yosys.log"), str(work / "synth.ys")], capture_output=True, text=True)
    assert done.returncode == 0, f"yosys failed: {done.stderr[-2000:]}"
    text = (work / "yosys.blif").read_text()

    def lut(line):
        """The LUT of an adder bit: the odd parity of its inputs, without constants and pairs."""
        pins = dict(pin.split("=", 1) for pin in line[2].split())
        odd = [pins[p] for p in "ab" if pins[p] != "$false"]
        odd = [] if len(odd) == 2 and odd[0] == odd[1] else odd
        # on iCE40 the carry has to be on input I3, and I0 to I2 are free
        given = ["unconn"] * (3 - len(odd)) + odd + [pins["c"]] if "c" in pins else odd
        if not given:               # VPR cannot pack a carry with a LUT that has no inputs
            return f".names $false {pins['o']}\n1 1\n"
        cover = ["".join(row) for row in itertools.product(*("-" if n == "unconn" else "01" for n in given))]
        return f".names {' '.join(given)} {pins['o']}\n" + "".join(f"{row} 1\n" for row in cover if row.count("1") % 2)

    text = re.sub(r"^\.subckt (SUM_LUT|HALF_LUT) (.*)\n", lut, text, flags=re.M)
    boxes = "".join(f".model {name}\n.inputs {' '.join(ins.replace(',', ' ').split())}\n.outputs {' '.join(outs.replace(',', ' ').split())}"
                    "\n.blackbox\n.end\n" for name, ins, outs in
                    re.findall(r"module (\w+) \(input (.*?), output (.*?)\);", BOXES[family]))
    text = text[:text.index(".end") + 5] + boxes
    (work / f"{top}.eblif").write_text(text)
    return text
