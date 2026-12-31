#!/usr/bin/env python3
"""Write the block RAM and DSP reference netlists of references/.

For each a <name>.eblif, whose blocks take their configuration from ".param
MODE", and a <name>.v: the check model ref_<name>, plain behaviour written from
the netlist's purpose, not from the cell models.

Usage: make_hard_references.py
"""
from pathlib import Path

NETLISTS = Path(__file__).resolve().parent / "references"

WIDTH_CODE = {1: 0, 2: 1, 4: 2, 9: 3, 18: 4, 36: 5}
DATA_BITS = {1: 1, 2: 2, 4: 4, 9: 8, 18: 16, 36: 32}
WRITE_FIRST, READ_FIRST, NO_CHANGE = 0, 1, 2
RAM_INPUTS = {"ena": 1, "wea": 4, "rsta": 1, "regcea": 1, "addra": 14, "dia": 32, "dipa": 4,
              "enb": 1, "web": 4, "rstb": 1, "regceb": 1, "addrb": 14, "dib": 32, "dipb": 4}
DSP_INPUTS = {"a": 18, "b": 18, "c": 48, "d": 18, "opmode": 8, "cea": 1, "ceb": 1, "cec": 1, "ced": 1,
              "cem": 1, "cep": 1, "ceopmode": 1, "cecarryin": 1, "rsta": 1, "rstb": 1, "rstc": 1,
              "rstd": 1, "rstm": 1, "rstp": 1, "rstopmode": 1, "rstcarryin": 1}


class Netlist:
    def __init__(self, name):
        self.name, self.inputs, self.outputs = name, ["clk"], []
        self.body, self.verilog, self.models = [], [], {}

    def input(self, name, width=None):
        names = [name] if width is None else [f"{name}{i}" for i in range(width)]
        self.inputs += names
        return names[0] if width is None else names

    def output(self, net):
        self.outputs.append(net)

    def gate(self, inputs, output, cover):
        self.body.append(f".names {' '.join(inputs)} {output}\n{cover}\n")
        return output

    def block(self, primitive, ports, inputs, outputs, mode):
        """inputs: port -> net or list of nets, shorter lists and missing ports
        are tied to 0 (1 for a clock enable); outputs: port -> net or nets."""
        pins = ["clk=clk"]
        for port, width in ports.items():
            tie = "vcc" if port.startswith(("ce", "regce", "en")) else "gnd"
            nets = inputs.get(port, [])
            nets = [nets] if isinstance(nets, str) else list(nets)
            nets += [tie] * (width - len(nets))
            pins += [f"{port}{f'[{i}]' if width > 1 else ''}={net}" for i, net in enumerate(nets)]
        for port in [p for p in inputs if p not in ports]:      # cascades
            nets = inputs[port] if isinstance(inputs[port], list) else [inputs[port]]
            pins += [f"{port}{f'[{i}]' if len(nets) > 1 else ''}={net}" for i, net in enumerate(nets)]
        for port, nets in outputs.items():
            if isinstance(nets, str):
                pins.append(f"{port}={nets}")
            else:
                pins += [f"{port}[{i}]={net}" for i, net in enumerate(nets) if net]
        self.body.append(f".subckt {primitive} {' '.join(pins)}\n.param MODE {mode}\n")

    def write(self):
        constants = ".names gnd\n.names vcc\n1\n"
        (NETLISTS / f"{self.name}.eblif").write_text(
            f".model {self.name}\n.inputs {' '.join(self.inputs)}\n.outputs {' '.join(self.outputs)}\n"
            + constants + "".join(self.body) + ".end\n")
        ports = [f"input {n}" for n in self.inputs] + [f"output {n}_o" for n in self.outputs]
        (NETLISTS / f"{self.name}.v").write_text(
            f"// check model of {self.name}.eblif, written by make_hard_references.py\n"
            "`default_nettype wire\n`timescale 1ns/1ps\n"
            f"module ref_{self.name}({', '.join(ports)});\n" + "".join(self.verilog)
            + "".join(f"  assign {o}_o = {o};\n" for o in self.outputs) + "endmodule\n")


def bus(nets):
    """A Verilog vector of nets, bit 0 given first."""
    return "{" + ", ".join(reversed(nets)) + "}"


# ---------------------------------------------------------------------------
# block RAM

def ram_mode(width_a, width_b, write_a=WRITE_FIRST, write_b=WRITE_FIRST, reg_a=0, reg_b=0):
    return (f"{WIDTH_CODE[width_a]:03b}{WIDTH_CODE[width_b]:03b}{write_a:02b}{write_b:02b}{reg_a}{reg_b}")


def ram(name, width, write=WRITE_FIRST, registered=False):
    """One RAMB16, both ports alike, 32 words in use. Port A writes only the
    lower 16 words and port B the upper ones; both read all of them."""
    n = Netlist(name)
    ram_block(n, width, write, registered)
    n.write()


def ram_block(n, width, write, registered):
    data_bits, parity = DATA_BITS[width], DATA_BITS[width] // 8
    lanes = max(1, data_bits // 8)
    low = (data_bits).bit_length() - 1          # first address bit of a word
    inputs, outputs = {}, {}
    for port in "ab":
        p = port
        address = n.input(f"{p}ad", 4)
        top = n.input(f"{p}top")
        enable = n.input(f"{p}en")
        inputs[f"en{port}"] = enable
        inputs[f"addr{port}"] = ["gnd"] * low + address + ["gnd"] * (9 - low) + [top]
        writes = []
        for lane in range(lanes):
            request = n.input(f"{p}we{lane}")
            cover = "10 1" if port == "a" else "11 1"
            writes.append(n.gate([request, top], f"{p}w{lane}", cover))
        inputs[f"we{port}"] = writes
        din = n.input(f"{p}d", data_bits)
        dip = n.input(f"{p}p", parity) if parity else []
        inputs[f"di{port}"], inputs[f"dip{port}"] = din, dip
        reset = n.input(f"rs{p}") if registered or width in (9, 36) else None
        if reset:
            inputs[f"rst{port}"] = reset
        if registered:
            inputs[f"regce{port}"] = n.input(f"{p}rce")
        q = [f"{p}q{i}" for i in range(data_bits)]
        qp = [f"{p}qp{i}" for i in range(parity)]
        for net in q + qp:
            n.output(net)
        outputs[f"do{port}"], outputs[f"dop{port}"] = q, qp

        total = data_bits + parity
        word = bus(din + dip)
        new = []
        for lane in reversed(range(lanes)):     # most significant first
            step = min(8, data_bits)
            if parity:
                new.append(f"{p}w{lane} ? {dip[lane]} : old_{p}[{data_bits + lane}]")
            new.append(f"{p}w{lane} ? wd_{p}[{step * lane + step - 1}:{step * lane}] : "
                       f"old_{p}[{step * lane + step - 1}:{step * lane}]")
        if parity:      # parity bits sit above the data bits
            new = new[0::2] + new[1::2]
        any_write = " | ".join(writes)
        text = f"  wire [4:0] at_{p} = {{{top}, {bus(address)}}};\n"
        text += f"  wire [{total - 1}:0] wd_{p} = {word};\n"
        text += f"  wire [{total - 1}:0] old_{p} = store[at_{p}];\n"
        text += f"  wire [{total - 1}:0] new_{p} = {{{', '.join(f'({x})' for x in new)}}};\n"
        text += f"  reg [{total - 1}:0] out_{p} = 0, late_{p} = 0;\n"
        read = {WRITE_FIRST: f"out_{p} <= new_{p};", READ_FIRST: f"out_{p} <= old_{p};",
                NO_CHANGE: f"if (!({any_write})) out_{p} <= old_{p};"}[write]
        clear = f"if ({reset}) out_{p} <= 0; else " if reset else ""
        text += (f"  always @(posedge clk) if ({enable}) begin\n"
                 f"    if ({any_write}) store[at_{p}] <= new_{p};\n    {clear}{read}\n  end\n")
        source = f"out_{p}"
        if registered:
            text += (f"  always @(posedge clk)\n"
                     f"    if ({reset}) late_{p} <= 0; else if ({p}rce) late_{p} <= out_{p};\n")
            source = f"late_{p}"
        text += f"  wire [{total - 1}:0] seen_{p} = {source};\n"
        for i, net in enumerate(q + qp):
            text += f"  wire {net} = seen_{p}[{i}];\n"
        n.verilog.append(text)
    total = data_bits + parity
    n.verilog.insert(0, f"  reg [{total - 1}:0] store [0:31];\n  integer i;\n"
                        f"  initial for (i = 0; i < 32; i = i + 1) store[i] = 0;\n"
                        + "".join(f"  wire {port}w{lane};\n" for port in "ab" for lane in range(lanes)))
    for port in "ab":
        for lane in range(lanes):
            n.verilog.insert(1, f"  assign {port}w{lane} = {port}we{lane} & {'!' if port == 'a' else ''}{port}top;\n")
    n.block("RAMB16", RAM_INPUTS, inputs, outputs,
            ram_mode(width, width, write, write, int(registered), int(registered)))


def ram_mixed():
    """Port A writes 36 bit words, port B reads them as 4 bit ones: the address
    and data bits of the two widths must line up."""
    n = Netlist("bram_mixed")
    word, sub = n.input("wad", 3), n.input("sub", 3)
    read = n.input("rad", 3)
    enable, write = n.input("wen"), n.input("we")
    data, parity = n.input("d", 32), n.input("p", 4)
    q = [f"q{i}" for i in range(4)]
    for net in q:
        n.output(net)
    n.block("RAMB16", RAM_INPUTS,
            {"ena": enable, "wea": [write] * 4, "addra": ["gnd"] * 5 + word, "dia": data, "dipa": parity,
             "addrb": ["gnd"] * 2 + sub + read},
            {"dob": q + [None] * 28}, ram_mode(36, 4))
    n.verilog.append(f"""  reg [31:0] store [0:7];
  reg [3:0] out = 0;
  integer i;
  initial for (i = 0; i < 8; i = i + 1) store[i] = 0;
  always @(posedge clk) begin
    if (wen && we) store[{bus(word)}] <= {bus(data)};
    out <= store[{bus(read)}] >> (4 * {bus(sub)});
  end
""" + "".join(f"  wire q{i} = out[{i}];\n" for i in range(4)))
    n.write()


def ram_pair():
    """Two 18 bit RAMs in a row: the second is written with what the first reads."""
    n = Netlist("bram_pair")
    address, late = n.input("ad", 3), n.input("bd", 3)
    write, data = n.input("we"), n.input("d", 16)
    middle = [f"m{i}" for i in range(16)]
    q = [f"q{i}" for i in range(16)]
    for net in q:
        n.output(net)
    for source, at, din, out in ((write, address, data, middle), (write, late, middle, q)):
        n.block("RAMB16", RAM_INPUTS, {"wea": [source] * 2, "addra": ["gnd"] * 4 + at, "dia": din},
                {"doa": out + [None] * 16}, ram_mode(18, 18, READ_FIRST))
    n.verilog.append(f"""  reg [15:0] one [0:7], two [0:7];
  reg [15:0] x = 0, y = 0;
  integer i;
  initial for (i = 0; i < 8; i = i + 1) begin one[i] = 0; two[i] = 0; end
  always @(posedge clk) begin
    x <= one[{bus(address)}];
    y <= two[{bus(late)}];
    if (we) begin one[{bus(address)}] <= {bus(data)}; two[{bus(late)}] <= x; end
  end
""" + "".join(f"  wire q{i} = y[{i}];\n" for i in range(16)))
    n.write()


RAM8_INPUTS = {"ena": 1, "wea": 2, "rsta": 1, "regcea": 1, "addra": 13, "dia": 16, "dipa": 2,
               "enb": 1, "web": 2, "rstb": 1, "regceb": 1, "addrb": 13, "dib": 16, "dipb": 2}


def ram_split():
    """Two RAMB8 that can share a site, unlike each other: a 9 bit one with a
    write port and a read port, and an 18 bit read-first one."""
    n = Netlist("bram_split")
    at, read, write, data = n.input("a", 3), n.input("b", 3), n.input("we"), n.input("d", 8)
    parity = n.input("p")
    q = [f"q{i}" for i in range(9)]
    for net in q:
        n.output(net)
    n.block("RAMB8", RAM8_INPUTS,
            {"wea": [write] * 2, "addra": ["gnd"] * 3 + at, "dia": data, "dipa": [parity],
             "addrb": ["gnd"] * 3 + read},
            {"dob": q[:8] + [None] * 8, "dopb": [q[8], None]}, ram_mode(9, 9))
    other, half, more = n.input("c", 3), n.input("we2", 2), n.input("e", 16)
    r = [f"r{i}" for i in range(16)]
    for net in r:
        n.output(net)
    n.block("RAMB8", RAM8_INPUTS, {"wea": half, "addra": ["gnd"] * 4 + other, "dia": more},
            {"doa": r}, ram_mode(18, 18, READ_FIRST))
    n.verilog.append(f"""  reg [8:0] one [0:7];
  reg [15:0] two [0:7];
  reg [8:0] x = 0;
  reg [15:0] y = 0;
  integer i;
  initial for (i = 0; i < 8; i = i + 1) begin one[i] = 0; two[i] = 0; end
  always @(posedge clk) begin
    x <= one[{bus(read)}];
    if (we) one[{bus(at)}] <= {{{parity}, {bus(data)}}};
    y <= two[{bus(other)}];
    if (we20) two[{bus(other)}][7:0] <= {bus(more[:8])};
    if (we21) two[{bus(other)}][15:8] <= {bus(more[8:])};
  end
""" + "".join(f"  wire q{i} = x[{i}];\n" for i in range(9)) + "".join(f"  wire r{i} = y[{i}];\n" for i in range(16)))
    n.write()


# ---------------------------------------------------------------------------
# DSP

def dsp_mode(registers=(), bcin=False, carryin=False):
    names = ("a0", "a1", "b0", "b1", "c", "d", "m", "p", "opmode", "carryin", "carryout")
    assert set(registers) <= set(names)
    return "".join(str(int(r in registers)) for r in names) + f"{int(bcin)}{int(carryin)}"


def constant_opmode(value):
    return ["vcc" if value >> i & 1 else "gnd" for i in range(8)]


def signed(nets, width):
    """Sign extend a list of nets, bit 0 first."""
    return nets + [nets[-1]] * (width - len(nets))


def vector(n, name, nets):
    n.verilog.append(f"  wire signed [{len(nets) - 1}:0] {name} = {bus(nets)};\n")


def bits(n, prefix, width, source):
    nets = [f"{prefix}{i}" for i in range(width)]
    for i, net in enumerate(nets):
        n.output(net)
        n.verilog.append(f"  wire {net} = {source}[{i}];\n")
    return nets


def dsp_mult():
    """An 18 x 18 signed multiplier, all 36 product bits."""
    n = Netlist("dsp_mult")
    a, b = n.input("a", 18), n.input("b", 18)
    vector(n, "va", a)
    vector(n, "vb", b)
    n.verilog.append("  wire signed [35:0] product = va * vb;\n")
    m = bits(n, "m", 36, "product")
    n.block("DSP48A1", DSP_INPUTS, {"a": a, "b": b, "opmode": constant_opmode(0b00000001)},
            {"m": m}, dsp_mode())
    n.write()


def dsp_preadd():
    """C + (D - B) * A: pre-adder, multiplier and post-adder."""
    n = Netlist("dsp_preadd")
    a, b, d, c = n.input("a", 18), n.input("b", 18), n.input("d", 18), n.input("c", 48)
    for name, nets in (("va", a), ("vb", b), ("vd", d), ("vc", c)):
        vector(n, name, nets)
    n.verilog.append("  wire signed [17:0] difference = vd - vb;\n"
                     "  wire signed [47:0] wide = difference * va;\n"
                     "  wire [47:0] sum = vc + wide;\n")
    p = bits(n, "p", 48, "sum")
    # use the pre-adder, subtract; Z = C, X = M
    n.block("DSP48A1", DSP_INPUTS, {"a": a, "b": b, "d": d, "c": c, "opmode": constant_opmode(0b01011101)},
            {"p": p}, dsp_mode())
    n.write()


def dsp_mac():
    """A multiply-accumulator with registered operands, product and sum."""
    n = Netlist("dsp_mac")
    a, b = n.input("a", 8), n.input("b", 8)
    enable, reset = n.input("en"), n.input("rs")
    vector(n, "va", a)
    vector(n, "vb", b)
    n.verilog.append(f"""  reg signed [7:0] ra = 0, rb = 0;
  reg signed [15:0] rm = 0;
  reg signed [47:0] acc = 0;
  always @(posedge clk)
    if ({reset}) begin ra <= 0; rb <= 0; rm <= 0; acc <= 0; end
    else if ({enable}) begin ra <= va; rb <= vb; rm <= ra * rb; acc <= acc + rm; end
""")
    p = bits(n, "p", 48, "acc")
    inputs = {"a": signed(a, 18), "b": signed(b, 18), "opmode": constant_opmode(0b00001001)}
    inputs.update({f"ce{x}": enable for x in "abmp"})
    inputs.update({f"rst{x}": reset for x in "abmp"})
    n.block("DSP48A1", DSP_INPUTS, inputs, {"p": p}, dsp_mode(("a1", "b1", "m", "p")))
    n.write()


def dsp_opmode():
    """OPMODE from the fabric: every source of both adder inputs, both adders
    adding and subtracting, and the carry in."""
    n = Netlist("dsp_opmode")
    a, b, c, d = n.input("a", 6), n.input("b", 6), n.input("c", 10), n.input("d", 6)
    op = n.input("op", 8)
    # Z = 1 is PCIN, which nothing drives here: bit 2 only counts with bit 3
    selected = op[:2] + [n.gate([op[2], op[3]], "zlow", "11 1")] + op[3:]
    vector(n, "va", a)
    vector(n, "vb", b)
    vector(n, "vc", c)
    vector(n, "vd", d)
    n.verilog.append(f"""  wire zlow = {op[2]} & {op[3]};
  wire [7:0] code = {bus(selected)};
  reg [47:0] acc = 0;
  wire signed [17:0] ea = va, eb = vb, ed = vd;
  wire signed [17:0] pre = code[6] ? ed - eb : ed + eb;
  wire signed [17:0] factor = code[4] ? pre : eb;
  wire signed [35:0] product = ea * factor;
  wire signed [47:0] wide = product, third = vc;
  wire [47:0] x = code[1:0] == 1 ? wide : code[1:0] == 2 ? acc
                : code[1:0] == 3 ? {{ed[11:0], ea, factor}} : 48'd0;
  wire [47:0] z = code[3:2] == 2 ? acc : code[3:2] == 3 ? third : 48'd0;
  wire [48:0] sum = code[7] ? {{1'b0, z}} - ({{1'b0, x}} + code[5]) : {{1'b0, z}} + {{1'b0, x}} + code[5];
  // P is registered, so that feeding it back is not a loop
  always @(posedge clk) acc <= sum[47:0];
  wire carry = sum[48];
""")
    p = bits(n, "p", 48, "acc")
    n.output("carry")
    n.block("DSP48A1", DSP_INPUTS,
            {"a": signed(a, 18), "b": signed(b, 18), "c": signed(c, 48), "d": signed(d, 18), "opmode": selected},
            {"p": p, "carryoutf": "carry"}, dsp_mode(("p",)))
    n.write()


def dsp_pipeline():
    """Every register of the slice, with its own enable and reset."""
    n = Netlist("dsp_pipeline")
    a, b, c, d = n.input("a", 6), n.input("b", 6), n.input("c", 8), n.input("d", 6)
    op = n.input("op", 2)
    groups = ("a", "b", "c", "d", "m", "p", "opmode", "carryin")
    enable = {g: n.input(f"en_{g}") for g in groups}
    reset = {g: n.input(f"rs_{g}") for g in groups}
    # OPMODE: pre-adder on, Z = C, X = M; its bit 6 (subtract) and 5 (carry) move
    code = ["vcc", "gnd", "vcc", "vcc", "vcc", op[0], op[1], "gnd"]
    for name, nets in (("va", a), ("vb", b), ("vc", c), ("vd", d)):
        vector(n, name, nets)
    n.verilog.append(f"""  reg signed [17:0] ra0 = 0, ra1 = 0, rb0 = 0, rb1 = 0, rd = 0;
  reg signed [47:0] rc = 0, rp = 0;
  reg signed [35:0] rm = 0;
  // live: the OPMODE register holds the code, not the zeros of its reset
  reg live = 0, subtract = 0, carried = 0, ci = 0, co = 0;
  wire signed [17:0] ea = va, eb = vb, ed = vd;
  wire signed [47:0] ec = vc, wide = rm;
  wire signed [17:0] pre = subtract ? rd - rb0 : rd + rb0;
  wire [47:0] x = live ? wide : 48'b0, z = live ? rc : 48'b0;
  wire [48:0] sum = {{1'b0, z}} + {{1'b0, x}} + ci;
  always @(posedge clk) begin
    if ({reset["a"]}) begin ra0 <= 0; ra1 <= 0; end else if ({enable["a"]}) begin ra0 <= ea; ra1 <= ra0; end
    if ({reset["b"]}) begin rb0 <= 0; rb1 <= 0; end else if ({enable["b"]}) begin rb0 <= eb; rb1 <= live ? pre : rb0; end
    if ({reset["c"]}) rc <= 0; else if ({enable["c"]}) rc <= ec;
    if ({reset["d"]}) rd <= 0; else if ({enable["d"]}) rd <= ed;
    if ({reset["m"]}) rm <= 0; else if ({enable["m"]}) rm <= ra1 * rb1;
    if ({reset["p"]}) rp <= 0; else if ({enable["p"]}) rp <= sum[47:0];
    if ({reset["opmode"]}) begin live <= 0; subtract <= 0; carried <= 0; end
    else if ({enable["opmode"]}) begin live <= 1; subtract <= {op[1]}; carried <= {op[0]}; end
    if ({reset["carryin"]}) begin ci <= 0; co <= 0; end
    else if ({enable["carryin"]}) begin ci <= carried; co <= sum[48]; end
  end
  wire carry = co;
""")
    p = bits(n, "p", 48, "rp")
    n.output("carry")
    inputs = {"a": signed(a, 18), "b": signed(b, 18), "c": signed(c, 48), "d": signed(d, 18), "opmode": code}
    inputs.update({f"ce{g}": net for g, net in enable.items()})
    inputs.update({f"rst{g}": net for g, net in reset.items()})
    n.block("DSP48A1", DSP_INPUTS, inputs, {"p": p, "carryoutf": "carry"},
            dsp_mode(("a0", "a1", "b0", "b1", "c", "d", "m", "p", "opmode", "carryin", "carryout")))
    n.write()


def dsp_cascade():
    """Two slices of a column through the cascade wires: the second multiplies
    the first one's B (BCIN) and adds its P (PCIN) and carry (CARRYIN)."""
    n = Netlist("dsp_cascade")
    a, b, a2, c = n.input("a", 8), n.input("b", 8), n.input("e", 8), n.input("c", 48)
    bc = [f"bc{i}" for i in range(18)]
    pc = [f"pc{i}" for i in range(48)]
    vector(n, "va", a)
    vector(n, "vb", b)
    vector(n, "ve", a2)
    vector(n, "vc", c)
    n.verilog.append("""  wire signed [47:0] m1 = va * vb, m2 = ve * vb;
  wire [48:0] first = {1'b0, vc} + {1'b0, m1};
  wire [47:0] second = first[47:0] + m2 + first[48];
""")
    p = bits(n, "p", 48, "second")
    # Z = C and X = M in the first, Z = PCIN and X = M in the second
    n.block("DSP48A1", DSP_INPUTS,
            {"a": signed(a, 18), "b": signed(b, 18), "c": c, "opmode": constant_opmode(0b00001101)},
            {"bcout": bc, "pcout": pc, "carryout": "co"}, dsp_mode())
    n.block("DSP48A1", DSP_INPUTS,
            {"a": signed(a2, 18), "opmode": constant_opmode(0b00000101), "bcin": bc, "pcin": pc, "carryin": "co"},
            {"p": p}, dsp_mode(bcin=True, carryin=True))
    n.write()


if __name__ == "__main__":
    for width in WIDTH_CODE:
        ram(f"bram_x{width}", width)
    ram("bram_read_first", 18, READ_FIRST)
    ram("bram_no_change", 9, NO_CHANGE)
    ram("bram_outreg", 36, registered=True)
    ram_mixed()
    ram_pair()
    ram_split()
    for make in (dsp_mult, dsp_preadd, dsp_mac, dsp_opmode, dsp_pipeline, dsp_cascade):
        make()
