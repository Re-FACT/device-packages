"""Synthesize Verilog to the primitives of the iCE40 or ECP5 fabric, with Yosys.

Inferred: LUT4, flip-flops with enable and set/reset on either clock edge, carry chains,
the five input mux of an ECP5 slice, and block RAM. A memory with initial contents is built
of logic, as the block RAM of the fabric starts at 0. Not inferred: DSP, LUT RAM, latches.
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
(* blackbox *) module ICE_RAM (input clk, we, wclke, re, rclke, input [10:0] waddr, raddr, input [15:0] wdata, mask, output [15:0] rdata);
  parameter [9:0] MODE = 0; endmodule
""",
    "ecp5": """(* blackbox *) module ECP_CARRY (input s, di, ci, output o, co); parameter [0:0] MODE = 0; endmodule
(* blackbox *) module ECP_PFUMX (input i0, i1, s, output o); endmodule
(* blackbox *) module ECP_FF (input d, e, r, clk, output q); parameter [4:0] MODE = 0; endmodule
(* blackbox *) module ECP_EBR (input clk, cea, wea, rsta, ceb, web, rstb, input [13:0] ada, input [17:0] dia, input [13:0] adb, input [17:0] dib,
  output [17:0] doa, dob); parameter [20:0] MODE = 0; endmodule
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


def ram_map(family):
    """techmap rules from the vendor cells, that the rules of Yosys give, to those of the fabric.
    MODE is written with its first bit on the left. A constant control input becomes a mode bit."""
    if family == "ice40":
        text = ""
        for cell, falls_w, falls_r in (("SB_RAM40_4K", 0, 0), ("SB_RAM40_4KNW", 1, 0), ("SB_RAM40_4KNR", 0, 1), ("SB_RAM40_4KNRNW", 1, 1)):
            w, r = ("WCLKN" if falls_w else "WCLK"), ("RCLKN" if falls_r else "RCLK")
            text += f"""
module {cell} (input {r}, RCLKE, RE, {w}, WCLKE, WE, input [10:0] RADDR, WADDR, input [15:0] MASK, WDATA, output [15:0] RDATA);
  parameter [1:0] READ_MODE = 0, WRITE_MODE = 0;
  parameter {', '.join(f'INIT_{i:X} = 0' for i in range(16))};
  parameter _TECHMAP_CONSTMSK_RCLKE_ = 0, _TECHMAP_CONSTMSK_RE_ = 0, _TECHMAP_CONSTMSK_WCLKE_ = 0, _TECHMAP_CONSTMSK_WE_ = 0;
  parameter _TECHMAP_CONSTVAL_RCLKE_ = 0, _TECHMAP_CONSTVAL_RE_ = 0, _TECHMAP_CONSTVAL_WCLKE_ = 0, _TECHMAP_CONSTVAL_WE_ = 0;
  localparam [0:0] RC = !(_TECHMAP_CONSTMSK_RCLKE_ && _TECHMAP_CONSTVAL_RCLKE_), R = !(_TECHMAP_CONSTMSK_RE_ && _TECHMAP_CONSTVAL_RE_);
  localparam [0:0] WC = !(_TECHMAP_CONSTMSK_WCLKE_ && _TECHMAP_CONSTVAL_WCLKE_), W = !(_TECHMAP_CONSTMSK_WE_ && _TECHMAP_CONSTVAL_WE_);
  ICE_RAM #(.MODE({{WRITE_MODE[0], WRITE_MODE[1], READ_MODE[0], READ_MODE[1], 1'b{falls_w}, 1'b{falls_r}, W, WC, R, RC}})) _TECHMAP_REPLACE_ (
    .clk({w}), .we(W ? WE : 1'bx), .wclke(WC ? WCLKE : 1'bx), .re(R ? RE : 1'bx), .rclke(RC ? RCLKE : 1'bx),
    .waddr(WADDR), .raddr(RADDR), .wdata(WDATA), .mask(MASK), .rdata(RDATA));
endmodule
"""
        return text
    buses = {f"{p}{x}": n for x in "AB" for p, n in (("AD", 14), ("DI", 18), ("DO", 18))}
    controls = [f"{p}{x}" for x in "AB" for p in ("CE", "WE", "RST")]
    pins = [f"{b}{i}" for b, n in buses.items() if b[:2] != "DO" for i in range(n)]
    outs = [f"{b}{i}" for b, n in buses.items() if b[:2] == "DO" for i in range(n)]
    idle = [f"{p}{x}{i}" for x in "AB" for p, n in (("CS", 3),) for i in range(n)] + ["OCEA", "OCEB"]
    strings = ("REGMODE_A REGMODE_B RESETMODE ASYNC_RESET_RELEASE CSDECODE_A CSDECODE_B CLKAMUX CLKBMUX "
               "WRITEMODE_A WRITEMODE_B GSR").split()
    text = f"module DP16KD (input CLKA, CLKB, {', '.join(controls + pins + idle)}, output {', '.join(outs)});\n"
    text += "  parameter DATA_WIDTH_A = 18, DATA_WIDTH_B = 18;\n"
    text += "".join(f'  parameter {s} = "{"NORMAL" if "WRITE" in s else "SYNC"}";\n' for s in strings)
    text += "".join(f"  parameter INITVAL_{i:02X} = 0;\n" for i in range(64))
    text += "".join(f"  parameter _TECHMAP_CONSTMSK_{c}_ = 0, _TECHMAP_CONSTVAL_{c}_ = 0;\n" for c in controls)
    # a pin is used unless it is a constant that the mode can stand for
    for c in controls:
        idle_at = {"C": " && _TECHMAP_CONSTVAL_X_", "R": " && !_TECHMAP_CONSTVAL_X_", "W": ""}[c[0]].replace("X", c)
        text += f"  localparam [0:0] U_{c} = !(_TECHMAP_CONSTMSK_{c}_{idle_at});\n"
    text += """  function [0:2] wide(input integer w);      // first bit on the left
    wide = w == 1 ? 3'b000 : w == 2 ? 3'b100 : w == 4 ? 3'b010 : w == 9 ? 3'b110 : w == 18 ? 3'b001 : 3'b101;
  endfunction
"""
    def write_mode(x):
        return f'(WRITEMODE_{x} == "WRITETHROUGH"), (WRITEMODE_{x} == "READBEFOREWRITE")'
    mode = ["wide(DATA_WIDTH_A)", "wide(DATA_WIDTH_B)", write_mode("A"), write_mode("B"), '(CLKAMUX == "INV")', '(CLKBMUX == "INV")',
            '(RESETMODE == "ASYNC")', "U_CEA", "U_CEB", "U_WEA", "(_TECHMAP_CONSTVAL_WEA_ === 1'b1)",
            "U_WEB", "(_TECHMAP_CONSTVAL_WEB_ === 1'b1)", "U_RSTA", "U_RSTB"]
    text += f"  ECP_EBR #(.MODE({{{', '.join(mode)}}})) _TECHMAP_REPLACE_ (\n    .clk(CLKA)"
    text += "".join(f", .{c.lower()}(U_{c} ? {c} : 1'bx)" for c in controls)
    text += "".join(f",\n    .{b.lower()}({{{', '.join(f'{b}{i}' for i in reversed(range(n)))}}})" for b, n in buses.items())
    return text + ");\nendmodule\n"


RULES = {"ice40": ("ice40/brams.txt", "ice40/brams_map.v", "init any;"),
         "ecp5": ("lattice/brams_16kd.txt", "lattice/brams_map_16kd.v", "init no_undef;")}


def script(family, sources, top, work, max_chain):
    def init(kind):
        # iCE40 always starts at 0; ECP5 at the set/reset value, or at either without one
        return "0" if family == "ice40" else "01" if "P?" not in kind else "r"

    legal = " ".join(f"-cell $_{kind} {init(kind)}" for kind in LEGAL[family].split())
    lines = [f"read_verilog -lib {work}/boxes.v", *(f"read_verilog {s}" for s in sources),
             f"synth -top {top} -flatten -run begin:fine", f"memory_libmap -lib {work}/rams.txt", f"techmap -map +/{RULES[family][1]}",
             f"techmap -map {work}/rams.v", "memory_map", "opt -full",
             f"techmap -map +/techmap.v -map {work}/alu.v -D MAX_CHAIN={max_chain}", "opt -fast",
             f"dfflegalize {legal}", f"techmap -map {work}/ff.v", "opt -fast", "simplemap"]
    lines += ["abc -luts 2,2,2,2,4", "opt_clean", f"techmap -map {work}/lut5.v"] if family == "ecp5" else ["abc -lut 4"]
    lines += ["opt_clean", "splitnets -ports -format __", "opt_clean", "check -assert",
              f"write_blif -param {work}/yosys.blif"]
    return "\n".join(lines) + "\n"


def pins(declared):
    """The bits of "a, b, input [3:0] c, d"."""
    width, found = None, []
    for item in declared.split(","):
        bus = re.search(r"\[(\d+):0\]", item)
        width = int(bus[1]) + 1 if bus else None if "input" in item else width
        name = item.split()[-1]
        found += [name] if width is None else [f"{name}[{i}]" for i in range(width)]
    return found


def synthesize(family, sources, top, work, max_chain=32):
    """Write <top>.eblif into work and return its text."""
    work = Path(work).resolve()
    (work / "boxes.v").write_text(BOXES[family] + CELLS)
    (work / "alu.v").write_text(ALU.replace("BITS", BITS[family]).replace("MIN_CHAIN", str(MIN_CHAIN)))
    (work / "ff.v").write_text(ff_map(family))
    (work / "lut5.v").write_text(LUT5)
    share = Path(subprocess.run(["yosys-config", "--datdir"], capture_output=True, text=True, check=True).stdout.strip())
    rules, _, contents = RULES[family]
    text = (share / rules).read_text()
    assert contents in text, f"{rules} of this Yosys has no '{contents}'"
    (work / "rams.txt").write_text(text.replace(contents, "init zero;"))
    (work / "rams.v").write_text(ram_map(family))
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
    boxes = "".join(f".model {name}\n.inputs {' '.join(pins(ins))}\n.outputs {' '.join(pins(outs))}\n.blackbox\n.end\n"
                    for name, ins, outs in re.findall(r"module (\w+) \(input (.*?),\s+output (.*?)\);", BOXES[family], re.S)
                    if f".subckt {name} " in text)       # an array without block RAM does not know its cell
    text = text[:text.index(".end") + 5] + boxes
    (work / f"{top}.eblif").write_text(text)
    return text
