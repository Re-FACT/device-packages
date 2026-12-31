#!/usr/bin/env python3
"""Write the block RAM and DSP reference netlists of references/.

For each a <name>.eblif, whose blocks take their configuration from ".param MODE",
and a <name>.v: the check model ref_<name>, plain behaviour written from the purpose
of the netlist, not from the cell models. MODE is in s7_bram.v and s7_dsp48e1.v.

An input that is not given stays open and reads 1. Constant mode pins are made with
that and their inversion bits; only the DSP resets need a net with 0.

Usage: make_references.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("s6_references", HERE.parents[1] / "spartan6/spartan6_routing/make_hard_references.py")
s6 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s6)
s6.NETLISTS = HERE / "references"
bus, signed, vector, bits = s6.bus, s6.signed, s6.vector, s6.bits

WRITE_FIRST, READ_FIRST, NO_CHANGE = 0, 1, 2
CODE = {0: 0, 1: 0, 2: 1, 4: 2, 9: 3, 18: 4, 36: 5, 72: 6}
RAM_PINS = ("ena", "enb", "rstrama", "rstramb", "rstrega", "rstregb")
REGISTERS = "c d ad inmode m opmode carryinsel carryin alumode p".split()
RESETS = "rsta rstb rstc rstd rstm rstp rstctrl rstallcarryin rstalumode rstinmode".split()


class Netlist(s6.Netlist):
    def cell(self, primitive, inputs, outputs, mode):
        """inputs and outputs: port -> net, or a list of nets with None for an open pin."""
        pins = ["clk=clk"]
        for port, nets in {**inputs, **outputs}.items():
            if isinstance(nets, str):
                pins.append(f"{port}={nets}")
            else:
                pins += [f"{port}[{i}]={net}" for i, net in enumerate(nets) if net]
        self.body.append(f".subckt {primitive} {' '.join(pins)}\n.param MODE {mode}\n")

    def write(self):
        super().write()
        # the generator named in the check model is this one
        path = s6.NETLISTS / f"{self.name}.v"
        path.write_text(path.read_text().replace("make_hard_references.py", "make_references.py"))


def ram_mode(inputs, read_a=0, write_a=0, read_b=0, write_b=0, write=WRITE_FIRST, registers=(0, 0), priority=(0, 0)):
    """An enable or reset that is not connected is off: open, and inverted."""
    return ("".join(f"{CODE[w]:03b}" for w in (read_a, write_a, read_b, write_b)) + f"{write:02b}{write:02b}"
            + "".join(map(str, (*registers, *priority))) + "".join(str(int(p not in inputs)) for p in RAM_PINS))


def halves(ports, half):
    """The data ports of a RAMB36: the even bits, then the odd ones."""
    if half:
        return ports
    split = {}
    for port, nets in ports.items():
        if port[:2] in ("di", "do"):
            split[f"{port}0"], split[f"{port}1"] = nets[0::2], nets[1::2]
        else:
            split[port] = nets
    return {port: nets for port, nets in split.items() if nets}


def true_dual(n, width, half, write=WRITE_FIRST, registered=False, priority=0, tag=""):
    """One RAM with two ports of one width, 32 words in use. Port A writes only the lower
    16 words and port B the upper ones; both read all of them."""
    data = {1: 1, 2: 2, 4: 4}.get(width, width // 9 * 8)
    parity = data // 8
    lanes, low, total = max(1, parity), data.bit_length() - 1, data + parity
    top_bit = 13 if half else 14
    inputs, outputs, text = {}, {}, []
    for x in "ab":
        p = f"{tag}{x}"
        address, top = n.input(f"{p}ad", 4), n.input(f"{p}top")
        inputs[f"en{x}"] = enable = n.input(f"{p}en")
        inputs[f"addr{x}"] = [None] * low + address + [None] * (top_bit - low - 4) + [top]
        requests = [n.input(f"{p}we{lane}") for lane in range(lanes)]
        writes = [n.gate([r, top], f"{p}w{i}", "10 1" if x == "a" else "11 1") for i, r in enumerate(requests)]
        pins = {("a", 0): 4, ("a", 1): 2, ("b", 0): 8, ("b", 1): 4}[x, int(half)]
        inputs[f"we{x}"] = (writes * pins)[:pins]
        din, dip = n.input(f"{p}d", data), n.input(f"{p}p", parity) if parity else []
        inputs[f"di{x}"], inputs[f"dip{x}"] = din, dip
        inputs[f"rstram{x}"] = reset = n.input(f"rs{p}")
        source = f"out_{p}"
        clear = ""
        if registered:
            inputs[f"rstreg{x}"], inputs[f"regce{x}"] = late, advance = n.input(f"rsr{p}"), n.input(f"{p}rce")
            source = f"late_{p}"
            condition = f"{late} && {advance}" if priority else late
            clear = (f"  always @(posedge clk) if ({condition}) late_{p} <= 0; else if ({advance}) late_{p} <= out_{p};\n")
        q = [f"{p}q{i}" for i in range(data)]
        qp = [f"{p}qp{i}" for i in range(parity)]
        outputs[f"do{x}"], outputs[f"dop{x}"] = q, qp
        lines = "".join(f"  wire {w} = {r} & {'!' if x == 'a' else ''}{top};\n" for w, r in zip(writes, requests))
        step = min(8, data)
        merge = "".join(f"    if ({w}) begin new_{p}[{step * i + step - 1}:{step * i}] = wd_{p}[{step * i + step - 1}:{step * i}];"
                        + (f" new_{p}[{data + i}] = wd_{p}[{data + i}];" if parity else "") + " end\n"
                        for i, w in enumerate(writes))
        read = {WRITE_FIRST: f"out_{p} <= new_{p};", READ_FIRST: f"out_{p} <= store{tag}[at_{p}];",
                NO_CHANGE: f"if (!({' | '.join(writes)})) out_{p} <= new_{p};"}[write]
        text.append(lines + f"""  wire [4:0] at_{p} = {{{top}, {bus(address)}}};
  wire [{total - 1}:0] wd_{p} = {bus(din + dip)};
  reg [{total - 1}:0] new_{p}, out_{p} = 0, late_{p} = 0;
  always @(*) begin
    new_{p} = store{tag}[at_{p}];
{merge}  end
  always @(posedge clk) if ({enable}) begin
    if ({' | '.join(writes)}) store{tag}[at_{p}] <= new_{p};
    if ({reset}) out_{p} <= 0; else {read}
  end
{clear}""" + "".join(f"  wire {net} = {source}[{i}];\n" for i, net in enumerate(q + qp)))
        for net in q + qp:
            n.output(net)
    n.verilog.append(f"  reg [{total - 1}:0] store{tag} [0:31];\n  integer i{tag};\n"
                     f"  initial for (i{tag} = 0; i{tag} < 32; i{tag} = i{tag} + 1) store{tag}[i{tag}] = 0;\n" + "".join(text))
    n.cell("RAMB18" if half else "RAMB36", halves(inputs, half), halves(outputs, half),
           ram_mode(inputs, width, width, width, width, write, (int(registered),) * 2, (priority,) * 2))


def ram(name, width, half=False, **options):
    n = Netlist(name)
    true_dual(n, width, half, **options)
    n.write()


def ram18_pair():
    """Two RAMB18 that can share a site, unlike each other."""
    n = Netlist("ram18_pair")
    true_dual(n, 9, True, READ_FIRST, tag="u")
    true_dual(n, 18, True, WRITE_FIRST, registered=True, tag="v")
    n.write()


def simple_dual(name, half, write_width, read_width):
    """Simple dual port: port B writes, port A reads; at least one of them has the full
    width. The word address of the wider port has 3 bits."""
    n = Netlist(name)
    top = 36 if half else 72
    size = {w: {1: 1, 2: 2, 4: 4}.get(w, w // 9 * 8) for w in (write_width, read_width)}
    wide, wd, rd = max(size.values()), size[write_width], size[read_width]
    low = wide.bit_length() - 1
    wsub, rsub = low - wd.bit_length() + 1, low - rd.bit_length() + 1
    parity = wide // 8 if min(wd, rd) >= 8 else 0
    word, back = n.input("wad", 3), n.input("rad", 3)
    ws, rs = n.input("ws", wsub) if wsub else [], n.input("rsel", rsub) if rsub else []
    rs_name = bus(rs) if rs else "1'b0"
    lanes = max(1, wd // 8)
    enables = n.input("we", lanes)
    wen, ren, reset = n.input("wen"), n.input("ren"), n.input("rs")
    data, dip = n.input("d", wd), n.input("p", wd // 8) if parity else []
    side = top // 9 * 4             # data bits of one side
    pins = 4 if half else 8
    zero = n.gate([], "zero", "")   # an open WEA is 1, and port A would write
    inputs = {"ena": ren, "enb": wen, "rstrama": reset, "wea": [zero] * (pins // 2), "web": (enables * pins)[:pins],
              "addrb": [None] * (low - wsub) + ws + word, "addra": [None] * (low - rsub) + rs + back}
    if wd > side:
        inputs.update(dia=data[:side], dib=data[side:], dipa=dip[:side // 8], dipb=dip[side // 8:])
    else:
        inputs.update(dib=data, dipb=dip)
    q, qp = [f"q{i}" for i in range(rd)], [f"qp{i}" for i in range(rd // 8 if parity else 0)]
    for net in q + qp:
        n.output(net)
    outputs = {"doa": q[:side], "dob": q[side:], "dopa": qp[:side // 8], "dopb": qp[side // 8:]}
    write = "".join(f"      if (we{i}) begin store[{bus(word)}][{min(8, wd)} * {i} + {wd} * {bus(ws) if ws else 0} +: {min(8, wd)}]"
                    f" <= {bus(data[8 * i:8 * i + 8])};" + (f" par[{bus(word)}][{i} + {wd // 8} * {bus(ws) if ws else 0}] <= p{i};" if parity else "")
                    + " end\n" for i in range(lanes))
    n.verilog.append(f"""  reg [{wide - 1}:0] store [0:7];
  reg [7:0] par [0:7];
  reg [{rd - 1}:0] out = 0;
  reg [7:0] pout = 0;
  integer i;
  initial for (i = 0; i < 8; i = i + 1) begin store[i] = 0; par[i] = 0; end
  always @(posedge clk) begin
    if (wen) begin
{write}    end
    if (ren) begin
      if (rs) begin out <= 0; pout <= 0; end
      else begin out <= store[{bus(back)}] >> ({rd} * {rs_name}); pout <= par[{bus(back)}] >> ({rd // 8} * {rs_name}); end
    end
  end
""" + "".join(f"  wire {net} = out[{i}];\n" for i, net in enumerate(q)) + "".join(f"  wire {net} = pout[{i}];\n" for i, net in enumerate(qp)))
    n.cell("RAMB18" if half else "RAMB36", halves(inputs, half), halves(outputs, half),
           ram_mode(inputs, read_a=read_width, write_b=write_width, write=READ_FIRST))
    n.write()


def ram_mixed():
    """Port A writes 36 bit words, port B reads them as 4 bit ones."""
    n = Netlist("ram_mixed")
    word, sub, back = n.input("wad", 3), n.input("sub", 3), n.input("rad", 3)
    enable, write, data = n.input("wen"), n.input("we"), n.input("d", 32)
    n.verilog.append("  reg [3:0] out = 0;\n")
    q = bits(n, "q", 4, "out")
    zero = n.gate([], "zero", "")
    inputs = {"ena": enable, "enb": zero, "wea": [write] * 4, "web": [zero] * 8, "dia": data,
              "addra": [None] * 5 + word, "addrb": [None] * 2 + sub + back}
    n.cell("RAMB36", halves(inputs, False), {"dob0": q[0::2], "dob1": q[1::2]},
           ram_mode({k for k in inputs if k != "enb"}, 36, 36, 4, 4))      # ENB is 0, inverted
    n.verilog.append(f"""  reg [31:0] store [0:7];
  integer i;
  initial for (i = 0; i < 8; i = i + 1) store[i] = 0;
  always @(posedge clk) begin
    if (wen && we) store[{bus(word)}] <= {bus(data)};
    out <= store[{bus(back)}] >> (4 * {bus(sub)});
  end
""")
    n.write()


# ---------------------------------------------------------------------------
# DSP

def dsp_mode(a=0, b=0, registers=(), acasc=0, bcasc=0, acin=0, bcin=0, dport=0, simd=0, select_pattern=0, select_mask=0,
             reset=0, opmode=None, alumode=None, inmode=None, carryin=None, pattern=0, mask=2 ** 48 - 1):
    """opmode, alumode, inmode, carryin: the value of the open pins; None where they are
    connected. An open pin reads 1, so its inversion bit is the complement."""
    assert set(registers) <= set(REGISTERS), registers

    def inversion(value, width):
        return "0" * width if value is None else "".join(str(1 - (value >> i & 1)) for i in range(width))

    def field(value):
        return "".join(str(value >> i & 1) for i in range(48))
    return (f"{a:02b}{acasc}{acin}{b:02b}{bcasc}{bcin}" + "".join(str(int(r in registers)) for r in REGISTERS)
            + f"{dport}{simd:02b}{select_pattern}{select_mask:02b}{reset:02b}" + inversion(alumode, 4) + inversion(inmode, 5)
            + inversion(opmode, 7) + inversion(carryin, 1) + field(pattern) + field(mask))


def dsp(n, inputs, outputs, mode, select=0):
    """One DSP48E1: its unused resets and CARRYINSEL at 0, its unused enables open."""
    if "zero" not in n.models:
        n.models["zero"] = n.gate([], "zero", "")
    pins = {r: "zero" for r in RESETS}
    pins["carryinsel"] = [None if select >> i & 1 else "zero" for i in range(3)]
    n.cell("DSP48E1", {**pins, **inputs}, outputs, mode)


MULTIPLY, ADD_C, ADD_PCIN, ADD_P = 0b0000101, 0b0110000, 0b0010000, 0b0100000     # OPMODE
AB, C_Y = 0b0000011, 0b0001100


def operands(n, **widths):
    """Inputs as signed vectors v<name>, sign extended lists of nets."""
    full, found = {"a": 30, "b": 18, "c": 48, "d": 25, "e": 30}, []
    for name, width in widths.items():
        nets = n.input(name, width)
        vector(n, f"v{name}", nets)
        found.append(signed(nets, full[name]))
    return found


def dsp_mult():
    n = Netlist("dsp_mult")
    a, b = operands(n, a=25, b=18)
    n.verilog.append("  wire signed [42:0] product = va * vb;\n")
    p = bits(n, "p", 43, "product")
    dsp(n, {"a": a, "b": b}, {"p": p}, dsp_mode(opmode=MULTIPLY, alumode=0, inmode=0, carryin=0))
    n.write()


def dsp_preadd():
    """C + (D - A) * B, with a carry in from the fabric."""
    n = Netlist("dsp_preadd")
    a, b, c, d = operands(n, a=24, b=18, c=48, d=24)
    carry = n.input("ci")
    n.verilog.append("  wire signed [24:0] difference = vd - va;\n  wire signed [47:0] wide = difference * vb;\n"
                     "  wire [47:0] sum = vc + wide + ci;\n")
    p = bits(n, "p", 48, "sum")
    dsp(n, {"a": a, "b": b, "c": c, "d": d, "carryin": carry}, {"p": p},
        dsp_mode(dport=1, opmode=MULTIPLY | ADD_C, alumode=0, inmode=0b01100))
    n.write()


def dsp_mac():
    """A multiply-accumulator with registered operands, product and sum."""
    n = Netlist("dsp_mac")
    a, b = operands(n, a=10, b=10)
    enable, reset = n.input("en"), n.input("rs")
    n.verilog.append(f"""  reg signed [9:0] ra = 0, rb = 0;
  reg signed [19:0] rm = 0;
  reg signed [47:0] acc = 0;
  always @(posedge clk)
    if ({reset}) begin ra <= 0; rb <= 0; rm <= 0; acc <= 0; end
    else if ({enable}) begin ra <= va; rb <= vb; rm <= ra * rb; acc <= acc + rm; end
""")
    p = bits(n, "p", 48, "acc")
    dsp(n, {"a": a, "b": b, "cea2": enable, "ceb2": enable, "cem": enable, "cep": enable,
            "rsta": reset, "rstb": reset, "rstm": reset, "rstp": reset}, {"p": p},
        dsp_mode(1, 1, ("m", "p"), opmode=MULTIPLY | ADD_P, alumode=0, inmode=0, carryin=0))
    n.write()


def dsp_simd():
    """Four 12 bit adders of A:B and C in one slice, and two of 24 bits in another."""
    n = Netlist("dsp_simd")
    ab, c = n.input("x", 48), n.input("c", 48)
    n.verilog.append(f"  wire [47:0] vx = {bus(ab)}, vc = {bus(c)};\n  wire [51:0] four;\n  wire [49:0] two;\n"
                     + "".join(f"  assign four[{13 * i} +: 13] = vx[{12 * i} +: 12] + vc[{12 * i} +: 12];\n" for i in range(4))
                     + "".join(f"  assign two[{25 * i} +: 25] = vc[{24 * i} +: 24] - vx[{24 * i} +: 24];\n" for i in range(2)))
    nets, carries, late = [], [], []
    for i in range(4):
        for k in range(12):
            nets.append(f"p{12 * i + k}")
            n.verilog.append(f"  wire p{12 * i + k} = four[{13 * i + k}];\n")
        carries.append(f"co{i}")
        n.verilog.append(f"  wire co{i} = four[{13 * i + 12}];\n")
    for i in range(48):
        late.append(f"t{i}")
        n.verilog.append(f"  wire t{i} = two[{i + i // 24}];\n")
    for net in nets + carries + late:
        n.output(net)
    pins = {"a": ab[18:], "b": ab[:18], "c": c}
    dsp(n, pins, {"p": nets, "carryout": carries}, dsp_mode(simd=2, opmode=AB | ADD_C, alumode=0, inmode=0, carryin=0))
    dsp(n, pins, {"p": late}, dsp_mode(simd=1, opmode=AB | ADD_C, alumode=3, inmode=0, carryin=0))
    n.write()


def dsp_logic():
    """The 48 bit logic functions of A:B and C, all sixteen codes from the fabric."""
    n = Netlist("dsp_logic")
    ab, c, f = n.input("x", 48), n.input("c", 48), n.input("f", 4)
    n.verilog.append(f"""  wire [47:0] vx = {bus(ab)}, vc = {bus(c)};
  reg [47:0] y;
  always_comb case ({bus(f)})      // f3: Y is all ones; f2: AND or OR, not XOR
    0: y = vx ^ vc;     1: y = ~(vx ^ vc);  2: y = ~(vx ^ vc);  3: y = vx ^ vc;
    4: y = vx & vc;     5: y = vx & ~vc;    6: y = ~(vx & vc);  7: y = ~vx | vc;
    8: y = ~(vx ^ vc);  9: y = vx ^ vc;    10: y = vx ^ vc;    11: y = ~(vx ^ vc);
   12: y = vx | vc;    13: y = vx | ~vc;   14: y = ~(vx | vc); 15: y = ~vx & vc;
  endcase
""")
    p = bits(n, "p", 48, "y")
    # OPMODE[3] and ALUMODE[3] come from the fabric next to open pins: no inversion
    opmode = [None, None, "zero", f[3], None, None, "zero"]
    dsp(n, {"a": ab[18:], "b": ab[:18], "c": c, "opmode": opmode, "alumode": [f[0], f[1], None, f[2]]},
        {"p": p}, dsp_mode(inmode=0, carryin=0))
    n.write()


def dsp_pattern():
    """A counter to 5 that starts again by itself: the pattern detector clears P."""
    n = Netlist("dsp_pattern")
    enable, reset, step = n.input("en"), n.input("rs"), n.input("st")
    n.verilog.append(f"""  reg [47:0] count = 0;
  reg hit = 0, last = 0, other = 0, last_other = 0;
  wire [47:0] next = count + {step};
  always @(posedge clk)
    if ({reset} || hit) begin count <= 0; hit <= 0; last <= 0; other <= 0; last_other <= 0; end
    else if ({enable}) begin
      count <= next; hit <= next[2:0] == 5; last <= hit; other <= next[2:0] == 2; last_other <= other;
    end
  wire over = last & !hit & !other, under = last_other & !hit & !other;
""")
    p = bits(n, "p", 3, "count")
    for net in ("hit", "other", "under"):
        n.output(net)
    dsp(n, {"carryin": step, "cep": enable, "rstp": reset},
        {"p": p, "patterndetect": "hit", "patternbdetect": "other", "underflow": "under"},
        dsp_mode(registers=("p",), reset=1, opmode=ADD_P, alumode=0, inmode=0, pattern=5, mask=2 ** 48 - 8))
    n.write()


def dsp_pipeline():
    """Every register of the slice, most with an enable and a reset of its own."""
    n = Netlist("dsp_pipeline")
    a, b, c, d = operands(n, a=6, b=6, c=8, d=6)
    op = n.input("op", 3)
    groups = ("a", "b", "c", "d", "m", "p", "ctrl", "carry", "alu", "in")
    enable = {g: n.input(f"en_{g}") for g in groups}
    reset = {g: n.input(f"rs_{g}") for g in groups}
    carry = n.input("ci")
    n.verilog.append(f"""  reg signed [24:0] ra1 = 0, ra2 = 0, rd = 0, rad = 0;
  reg signed [17:0] rb1 = 0, rb2 = 0;
  reg signed [47:0] rc = 0, rp = 0;
  reg signed [42:0] rm = 0;
  // live: OPMODE and INMODE hold their code, not the zeros of a reset
  reg live = 0, use_d = 0, subtract = 0, invert = 0, ci_q = 0, co = 0;
  wire signed [24:0] ea = va, ed = vd;
  wire signed [47:0] ec = vc, wide = rm;
  wire [47:0] x = live ? wide : 48'b0, z = live ? rc : 48'b0;
  // ALUMODE 0 or 3: Z - X is the inverse of ~Z + X
  wire [48:0] sum = {{1'b0, invert ? ~z : z}} + {{1'b0, x}} + ci_q;
  always @(posedge clk) begin
    if ({reset["a"]}) begin ra1 <= 0; ra2 <= 0; end else if ({enable["a"]}) begin ra1 <= ea; ra2 <= ra1; end
    if ({reset["b"]}) begin rb1 <= 0; rb2 <= 0; end else if ({enable["b"]}) begin rb1 <= vb; rb2 <= rb1; end
    if ({reset["c"]}) rc <= 0; else if ({enable["c"]}) rc <= ec;
    if ({reset["d"]}) begin rd <= 0; rad <= 0; end
    else if ({enable["d"]}) begin rd <= ed; rad <= subtract ? (use_d ? rd : 25'sd0) - ra2 : (use_d ? rd : 25'sd0) + ra2; end
    if ({reset["m"]}) rm <= 0; else if ({enable["m"]}) rm <= rad * rb2;
    if ({reset["p"]}) rp <= 0; else if ({enable["p"]}) rp <= invert ? ~sum[47:0] : sum[47:0];
    if ({reset["ctrl"]}) live <= 0; else if ({enable["ctrl"]}) live <= 1;
    if ({reset["in"]}) begin use_d <= 0; subtract <= 0; end else if ({enable["in"]}) begin use_d <= {op[0]}; subtract <= {op[1]}; end
    if ({reset["alu"]}) invert <= 0; else if ({enable["alu"]}) invert <= {op[2]};
    if ({reset["carry"]}) ci_q <= 0; else if ({enable["carry"]}) ci_q <= {carry};
  end
""")
    p = bits(n, "p", 48, "rp")
    ce = {"a": ("cea1", "cea2"), "b": ("ceb1", "ceb2"), "c": ("cec",), "d": ("ced", "cead"), "m": ("cem",), "p": ("cep",),
          "ctrl": ("cectrl",), "carry": ("cecarryin",), "alu": ("cealumode",), "in": ("ceinmode",)}
    rst = {"a": "rsta", "b": "rstb", "c": "rstc", "d": "rstd", "m": "rstm", "p": "rstp", "ctrl": "rstctrl",
           "carry": "rstallcarryin", "alu": "rstalumode", "in": "rstinmode"}
    inputs = {"a": a, "b": b, "c": c, "d": d, "carryin": carry, "alumode": [op[2], op[2], "zero", "zero"],
              "inmode": ["zero", "zero", op[0], op[1], "zero"]}
    inputs.update({pin: enable[g] for g in groups for pin in ce[g]})
    inputs.update({pin: reset[g] for g, pin in rst.items()})
    dsp(n, inputs, {"p": p}, dsp_mode(2, 2, REGISTERS, dport=1, opmode=MULTIPLY | ADD_C))
    n.write()


def dsp_cascade():
    """Three slices in a row, more than a tile: each multiplies the A of the one below by a B
    of its own and adds its P, a filter in the direct form with the samples on ACIN."""
    n = Netlist("dsp_cascade")
    a, = operands(n, a=12)
    factors = [n.input(f"k{i}_", 6) for i in range(3)]
    for i, nets in enumerate(factors):
        vector(n, f"f{i}", nets)
    n.verilog.append("""  reg signed [11:0] x0 = 0, x1 = 0, x2 = 0;
  reg signed [47:0] s0 = 0, s1 = 0, s2 = 0;
  always @(posedge clk) begin
    x0 <= va; x1 <= x0; x2 <= x1;
    s0 <= x0 * f0; s1 <= s0 + x1 * f1; s2 <= s1 + x2 * f2;
  end
""")
    p = bits(n, "p", 48, "s2")
    for i, factor in enumerate(factors):
        inputs = {"b": signed(factor, 18)}
        inputs.update({"acin": [f"ac{i - 1}_{k}" for k in range(30)], "pcin": [f"pc{i - 1}_{k}" for k in range(48)]} if i else {"a": a})
        outputs = {"p": p} if i == 2 else {"acout": [f"ac{i}_{k}" for k in range(30)], "pcout": [f"pc{i}_{k}" for k in range(48)]}
        dsp(n, inputs, outputs, dsp_mode(1, 0, ("p",), acin=int(i > 0), alumode=0, inmode=0, carryin=0,
                                         opmode=MULTIPLY | (ADD_PCIN if i else 0)))
    n.write()


def dsp_wide():
    """A 96 bit adder: the carry goes to the next slice on CARRYCASCIN. BCIN carries half
    of the second word."""
    n = Netlist("dsp_wide")
    x, c, e = n.input("x", 48), n.input("c", 48), n.input("e", 12)
    n.verilog.append(f"""  wire [47:0] vx = {bus(x)}, vc = {bus(c)};
  wire [95:0] first = {{18'b0, {bus(e)}, vx[17:0], vx}}, second = {{vc, vc}};
  reg [47:0] low = 0, high = 0;
  reg carry = 0;
  always @(posedge clk) begin
    {{carry, low}} <= first[47:0] + second[47:0];
    high <= first[95:48] + second[95:48] + carry;
  end
""")
    p = bits(n, "l", 48, "low") + bits(n, "h", 48, "high")
    dsp(n, {"a": x[18:], "b": x[:18], "c": c}, {"p": p[:48], "carrycascout": "cc", "bcout": [f"bc{i}" for i in range(18)],
                                              "pcout": ["pc0"] + [None] * 47},
        dsp_mode(registers=("p",), opmode=AB | ADD_C, alumode=0, inmode=0, carryin=0))
    dsp(n, {"a": e + ["zero"] * 18, "bcin": [f"bc{i}" for i in range(18)], "c": c, "carrycascin": "cc", "pcin": ["pc0"] + [None] * 47},
        {"p": p[48:]}, dsp_mode(registers=("p",), bcin=1, opmode=AB | ADD_C, alumode=0, inmode=0, carryin=0), select=2)
    n.write()


if __name__ == "__main__":
    for size in (1, 2, 4, 9, 18, 36):
        ram(f"ram36_x{size}", size)
    ram("ram_no_change", 18, write=NO_CHANGE)
    ram("ram_outreg", 9, registered=True, priority=1)
    ram("ram18_x1", 1, half=True, write=READ_FIRST)
    ram18_pair()
    simple_dual("ram36_x72", False, 72, 72)
    simple_dual("ram36_x72_x18", False, 72, 18)
    simple_dual("ram18_x9_x36", True, 9, 36)
    ram_mixed()
    for make in (dsp_mult, dsp_preadd, dsp_mac, dsp_simd, dsp_logic, dsp_pattern, dsp_pipeline, dsp_cascade, dsp_wide):
        make()
