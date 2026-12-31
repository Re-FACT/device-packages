"""The logic block: a SLICEL and a SLICEX behind one switch box.

The SLICEL also has the F7 and F8 multiplexers and the carry chain, as four
one-bit CARRY1 primitives: VPR packs a chain only through links between
primitives, which a single CARRY4 block does not have.

Each slice has 4 fracturable LUT6 and 8 storage elements. A, B, C and D each
have a flip-flop/latch and a flip-flop fed by O5 or AX..DX. Clock polarity, CE, SR and
the reset type are common to the slice, so they are modes of the slice (in the
SLICEL, of a storage block inside it); the initial value is chosen per element.

With memory set, the "slicel" slice is a SLICEM: its LUTs are s6_lut6 cells,
which can also be a RAM or a shift register. Its four LUTs are then different
primitives in the packing mode, as a deep RAM depends on the LUT's position.
"""
import functools
import itertools
import re

# the two slices in block output order: name, SLICE number in the hardware
SLICES = (("slicex", 1), ("slicel", 0))
LETTERS = "ABCD"
# what differs in another family (docs/spartan7): the slices with a carry chain and
# wide muxes, those of them a SLICEM tile has as its SLICEM, and whether an element
# starts at a value of its own instead of at its reset value
CARRY_KINDS = {"slicel"}
MEMORY_KINDS = {"slicel"}
OWN_INIT = False
# whether the O5 flip-flops are physical cells of their own type. OpenFPGA numbers a
# primitive through the whole tile, so a tile with two slices of one type needs as
# many physical cells of a type in a slice as there are primitives
SPLIT_CELLS = False

# ---------------------------------------------------------------------------
# storage element behaviour

FIELDS = ("latch", "clk_inv", "sr_en", "sr_sync", "ce_en", "srval", "open")


def bits(**config):
    return "".join(str(int(config.get(field, 0))) for field in FIELDS)


def primitive_name(latch, ce, sr, edge, init, start=None):
    """Xilinx primitive name; _INIT1 marks an element without SR that starts at 1.
    start: the initial value where it is not the reset value init (OWN_INIT)."""
    name = "LD" if latch else "FD"
    if sr == "sync":
        name += "RS"[init]
    elif sr == "async":
        name += "CP"[init]
    name += "E" if ce else ""
    name += "_INIT1" if sr is None and init else ""
    name += f"_INIT{start}" if sr and start not in (None, init) else ""
    return name + ("_1" if edge else "")


def primitives():
    """name -> (config bits, has clock, has CE, has SR)"""
    found = {}
    for latch, ce, sr, edge, init in itertools.product((0, 1), (0, 1), (None, "sync", "async"), (0, 1), (0, 1)):
        if latch and sr == "sync":
            continue
        for start in (0, 1) if OWN_INIT and sr else (init,):
            found[primitive_name(latch, ce, sr, edge, init, start)] = (
                bits(latch=latch, clk_inv=edge, sr_en=sr is not None, sr_sync=sr == "sync", ce_en=ce, srval=init,
                     init=start), True, bool(ce), sr is not None)
    for name, init in (("AND2B1L", 0), ("OR2L", 1)):
        found[name] = (bits(latch=1, sr_en=1, srval=init, open=1), False, False, True)
    return found


PRIMITIVES = primitives()

# SLICEL only: wide mux -> (LUT or mux position feeding i0, i1, select pin X[n]).
# AX=1 takes LUT A, CX=1 takes LUT C, BX=1 takes F7A (the 7-series convention).
WIDE = {"f7a": (1, 0, 0), "f7b": (3, 2, 2), "f8": ("f7b", "f7a", 1)}
# wide mux that the xMUX output and the flip-flop of each letter can take
WIDE_OUT = {0: "f7a", 1: "f8", 2: "f7b"}


# SLICEM only: what a LUT can be besides logic.
# name -> (mode bits of s6_lut6, inputs, outputs); a port is
# (name, width, lut port, physical port)
MEMORY = {
    "RAM64X1": ("10000000",
                [("a", 6, "in", "in[0:5]"), ("wa", 6, "wa", "wa[0:5]"), ("d", 1, "di1", "di1"), ("we", 1, "we", "we")],
                [("o", 1, "o6", "lut6_out")]),
    "RAM32X2": ("11000000",
                [("a", 5, "in", "in[0:4]"), ("wa", 5, "wa", "wa[0:4]"), ("d1", 1, "di1", "di1"),
                 ("d2", 1, "di2", "di2"), ("we", 1, "we", "we")],
                [("o1", 1, "o5", "lut5_out[0:0]"), ("o2", 1, "o6", "lut6_out")]),
    "SRL32": ("00000001",
              [("a", 5, "in", "in[0:4]"), ("d", 1, "di1", "di1"), ("ce", 1, "we", "we")],
              [("q", 1, "o6", "lut6_out"), ("q31", 1, "mc31", "mc31")]),
    "SRL16X2": ("01000001",
                [("a", 4, "in", "in[0:3]"), ("d1", 1, "di1", "di1"), ("d2", 1, "di2", "di2"), ("ce", 1, "we", "we")],
                [("q1", 1, "o5", "lut5_out[0:0]"), ("q2", 1, "o6", "lut6_out")]),
}


# The 128 and 256 deep RAMs are one primitive per LUT, read through MUXF7 and
# MUXF8 with the upper read address on their selects. As in the hardware, the
# position of the LUT decides which upper write address (WA8, WA7) writes it:
# A 11, B 10, C 01, D 00, so that it is the one the muxes read at that address.
DEEP = {"RAM128X1": 1, "RAM256X1": 2}      # name -> upper address bits
for _name, _upper in DEEP.items():
    MEMORY[_name] = (None,
                     [("a", 6, "in", "in[0:5]"), ("wa", 6, "wa", "wa[0:5]")]
                     + [(f"wa{7 + bit}", 1, f"wa{7 + bit}", f"wa{7 + bit}") for bit in range(_upper)]
                     + [("d", 1, "di1", "di1"), ("we", 1, "we", "we")],
                     [("o", 1, "o6", "lut6_out")])


def memory_mode(name, position):
    """Mode bits of a memory in the LUT at position 0 (A) to 3 (D)."""
    if name not in DEEP:
        return MEMORY[name][0]
    wa7, wa8 = int(position in (0, 2)), int(position in (0, 1))
    return f"1001{wa7}" + (f"1{wa8}" if DEEP[name] == 2 else "00") + "0"


def deep_patterns(name, position):
    """Pack patterns that start at the output of a deep RAM. The LUTs of a
    SLICEM are different primitives, so each pattern is one tree of them."""
    if name == "RAM128X1":
        return ["ram128ab" if position < 2 else "ram128cd"]
    return ["ram256"] if name == "RAM256X1" else []

# mode bits of s6_lut6 as two LUT5
SPLIT = "01000000"
# the ports a SLICEM LUT has besides in, o6 and o5
MEMORY_PORTS = ('<input name="wa" num_pins="6"/><input name="di1" num_pins="1"/><input name="di2" num_pins="1"/>'
                '<input name="wa7" num_pins="1"/><input name="wa8" num_pins="1"/>'
                '<input name="we" num_pins="1"/><clock name="clk" num_pins="1"/><output name="mc31" num_pins="1"/>')


def memory_models():
    text = []
    for name, (_, inputs, outputs) in MEMORY.items():
        ins = "".join(f'<port name="{p}" combinational_sink_ports="{" ".join(o[0] for o in outputs if o[0] != "q31")}"/>'
                      if p == "a" else f'<port name="{p}" clock="clk"/>' for p, *_ in inputs)
        outs = "".join(f'<port name="{p}" clock="clk"/>' if p == "q31" else f'<port name="{p}"/>' for p, *_ in outputs)
        text.append(f'<model name="{name}"><input_ports>{ins}<port name="clk" is_clock="1"/></input_ports>'
                    f'<output_ports>{outs}</output_ports></model>')
    ins = "".join(f'<port name="{p}"/>' for p in ("in", "wa", "wa7", "wa8", "di1", "di2", "we"))
    text.append(f'<model name="s6_mlut"><input_ports>{ins}<port name="clk" is_clock="1"/></input_ports>'
                '<output_ports><port name="lut5_out"/><port name="lut6_out"/><port name="mc31"/></output_ports></model>')
    return "".join(text)


def memory_lut_modes(lut_name, position):
    """The RAM and shift register modes of a SLICEM LUT in the packing mode."""
    text = []
    for name, (_, inputs, outputs) in MEMORY.items():
        pb = name.lower()
        leaf = f'<pb_type name="{pb}" blif_model=".subckt {name}" num_pb="1">'
        leaf += "".join(f'<input name="{p}" num_pins="{n}"/>' for p, n, *_ in inputs)
        leaf += "".join(f'<output name="{p}" num_pins="{n}"/>' for p, n, *_ in outputs)
        leaf += '<clock name="clk" num_pins="1"/>'
        wires = []
        for p, width, lut, _ in inputs:
            source = f"{lut_name}.{lut}" + (f"[{width - 1}:0]" if width > 1 else "")
            wires.append(direct(p, source, f"{pb}.{p}"))
            if p != "a":
                leaf += f'<T_setup value="66e-12" port="{pb}.{p}" clock="clk"/>'
        for p, _, lut, _ in outputs:
            wires.append(direct(p, f"{pb}.{p}", f"{lut_name}.{lut}", deep_patterns(name, position)))
            if p == "q31":
                leaf += f'<T_clock_to_Q max="124e-12" port="{pb}.{p}" clock="clk"/>'
            else:
                leaf += f'<delay_constant max="260e-12" in_port="{pb}.a" out_port="{pb}.{p}"/>'
        wires.append(direct("clk", f"{lut_name}.clk", f"{pb}.clk"))
        text.append(f'<mode name="{pb}">{leaf}</pb_type><interconnect>{"".join(wires)}</interconnect></mode>')
    return "".join(text)


def memory_wiring(kind):
    """Slice pins to the write ports of the four LUTs. Every LUT takes its write
    address from the D inputs; a shift register chain runs from D down to A."""
    text = []
    for i in range(4):
        text.append(direct(f"wa{i}", f"{kind}.D", f"lut[{i}:{i}].wa"))
        sources = [f"{kind}.DI[{i}:{i}]"] + ([f"lut[{i + 1}:{i + 1}].mc31"] if i < 3 else [])
        text.append(mux(f"di1_{i}", sources, f"lut[{i}:{i}].di1"))
        text.append(direct(f"di2_{i}", f"{kind}.X[{i}:{i}]", f"lut[{i}:{i}].di2"))
        text.append(direct(f"we{i}", f"{kind}.WE", f"lut[{i}:{i}].we"))
        text.append(direct(f"wclk{i}", f"{kind}.clk", f"lut[{i}:{i}].clk"))
    # WA7 is CX and WA8 is BX, for the 128 and 256 deep RAMs
    text += [f'<complete name="wa7" input="{kind}.X[2:2]" output="lut[3:0].wa7"/>',
             f'<complete name="wa8" input="{kind}.X[1:1]" output="lut[3:0].wa8"/>']
    return text


def o5_data(kind, i, sink):
    """The O5 flip-flop takes O5 or the bypass pin. Without the bypass VPR can only
    reach it through an unused LUT, and then gives that LUT two modes."""
    return mux(f"d5{i}", [f"lut[{i}:{i}].o5", f"{kind}.X[{i}:{i}]"], sink)


def slice_modes():
    """(mode name, main elements' primitives, O5 elements' primitives)"""
    for latch, ce, sr, edge in itertools.product((0, 1), (0, 1), (None, "sync", "async"), (0, 1)):
        if latch and sr == "sync":
            continue
        names = [primitive_name(latch, ce, sr, edge, init, start) for init in (0, 1)
                 for start in ((0, 1) if OWN_INIT and sr else (init,))]
        kind = f"{'latch' if latch else 'ff'}_ce{ce}_{sr or 'nosr'}_{'n' if edge else 'p'}"
        # latches leave the four O5 flip-flops unusable
        yield kind, names, [] if latch else names
    yield "gate", ["AND2B1L", "OR2L"], []


# ---------------------------------------------------------------------------
# VPR

def models():
    """<model> entries for the .subckt primitives."""
    def port(name, clocked, **extra):
        if clocked:
            extra["clock"] = "clk"
        return f'<port name="{name}" ' + " ".join(f'{k}="{v}"' for k, v in extra.items()) + "/>"

    text = []
    for name, (_, clocked, ce, sr) in PRIMITIVES.items():
        sinks = {} if clocked else {"combinational_sink_ports": "q"}
        inputs = [port("d", clocked, **sinks)]
        inputs += [port("ce", clocked)] if ce else []
        inputs += [port("sr", clocked, **sinks)] if sr else []
        inputs += ['<port name="clk" is_clock="1"/>'] if clocked else []
        text.append(f'<model name="{name}"><input_ports>{"".join(inputs)}</input_ports>'
                    f'<output_ports>{port("q", clocked)}</output_ports></model>')
    text.append('<model name="frac_lut6"><input_ports><port name="in"/></input_ports>'
                '<output_ports><port name="lut5_out"/><port name="lut6_out"/></output_ports></model>')
    cell = "".join(f'<port name="{p}" clock="clk"/>' for p in ("d", "ce", "sr"))
    text.append(f'<model name="s6_cell"><input_ports>{cell}<port name="clk" is_clock="1"/></input_ports>'
                '<output_ports><port name="q" clock="clk"/></output_ports></model>')

    def comb(name, inputs, outputs):
        sinks = " ".join(outputs)
        return (f'<model name="{name}"><input_ports>'
                + "".join(f'<port name="{p}" combinational_sink_ports="{sinks}"/>' for p in inputs)
                + "</input_ports><output_ports>" + "".join(f'<port name="{p}"/>' for p in outputs)
                + "</output_ports></model>")

    for name in ("MUXF7", "MUXF8", "s6_mux2"):
        text.append(comb(name, ("i0", "i1", "s"), ("o",)))
    text.append(comb("CARRY1", ("ci", "cyinit", "s", "di"), ("o", "co", "cout")))
    text.append(comb("s6_carry1", ("ci", "s", "di"), ("o", "co", "cout")))
    return "".join(text)


def interconnect(tag, name, source, sink, patterns):
    """patterns: (pack pattern name, source pin it follows)"""
    text = f'<{tag} name="{name}" input="{source}" output="{sink}"'
    inner = "".join(f'<pack_pattern name="{p}" in_port="{pin}" out_port="{sink}"/>' for p, pin in patterns)
    return f"{text}>{inner}</{tag}>" if inner else text + "/>"


def direct(name, source, sink, patterns=()):
    return interconnect("direct", name, source, sink, [(p, source) for p in patterns])


def mux(name, sources, sink, patterns=()):
    if len(sources) == 1:
        return direct(name, sources[0], sink, [p for p, _ in patterns])
    return interconnect("mux", name, " ".join(sources), sink, patterns)


def delay(source, sink, seconds="260e-12"):
    pins = source.split("[")[0]
    return f'<delay_matrix type="max" in_port="{pins}" out_port="{sink}">{(seconds + " ") * int(source[-2])}</delay_matrix>'


def lut_leaf(name, size, count=1):
    matrix = "\n".join(["260e-12"] * size)
    return (f'<pb_type name="{name}" blif_model=".names" num_pb="{count}" class="lut">'
            f'<input name="in" num_pins="{size}" port_class="lut_in"/>'
            f'<output name="out" num_pins="1" port_class="lut_out"/>'
            f'<delay_matrix type="max" in_port="{name}.in" out_port="{name}.out">{matrix}</delay_matrix></pb_type>')


def operating_lut(patterns=(), five=(), memory=False, position=None):
    """patterns, five: pack patterns that start at a LUT6 or a LUT5 output.
    position: the one LUT of a SLICEM that this type is; else all four."""
    name, count = ("lut", 4) if position is None else (f"lut{LETTERS[position].lower()}", 1)
    return (f'<pb_type name="{name}" num_pb="{count}"><input name="in" num_pins="6"/>'
            '<output name="o6" num_pins="1"/><output name="o5" num_pins="1"/>'
            f'{MEMORY_PORTS if memory else ""}'
            f'<mode name="lut6">{lut_leaf("lut6", 6)}<interconnect>'
            f'{direct("i", f"{name}.in", "lut6.in")}{direct("o", "lut6.out", f"{name}.o6", patterns)}</interconnect></mode>'
            f'<mode name="lut5x2">{lut_leaf("lut5", 5, 2)}<interconnect>'
            f'{direct("i0", f"{name}.in[4:0]", "lut5[0:0].in")}{direct("i1", f"{name}.in[4:0]", "lut5[1:1].in")}'
            f'{direct("o5", "lut5[0:0].out", f"{name}.o5", five)}{direct("o6", "lut5[1:1].out", f"{name}.o6", five)}'
            f'</interconnect></mode>{memory_lut_modes(name, position) if memory else ""}</pb_type>')


def by_position(wiring):
    """Wiring written for lut[0..3], on the four LUT types of a SLICEM."""
    names = [f"lut{letter.lower()}[0:0]" for letter in LETTERS]
    for port in ("wa7", "wa8"):
        wiring = wiring.replace(f"lut[3:0].{port}", " ".join(f"{n}.{port}" for n in names))
    for i, name in enumerate(names):
        wiring = wiring.replace(f"lut[{i}:{i}]", name)
    return wiring


def element(pb, names, has_ce, has_sr, has_clock):
    """A storage element position: one mode per primitive it can be."""
    ports = '<input name="d" num_pins="1"/><output name="q" num_pins="1"/>'
    ports += '<input name="ce" num_pins="1"/>' if has_ce else ""
    ports += '<input name="sr" num_pins="1"/>' if has_sr else ""
    ports += '<clock name="clk" num_pins="1"/>' if has_clock else ""
    text = f'<pb_type name="{pb}" num_pb="4">{ports}'
    for name in names:
        _, clocked, ce, sr = PRIMITIVES[name]
        inner = ["d"] + (["ce"] if ce else []) + (["sr"] if sr else [])
        leaf = f'<pb_type name="prim" blif_model=".subckt {name}" num_pb="1">'
        leaf += "".join(f'<input name="{p}" num_pins="1"/>' for p in inner)
        leaf += '<output name="q" num_pins="1"/>'
        if clocked:
            leaf += '<clock name="clk" num_pins="1"/>'
            leaf += "".join(f'<T_setup value="66e-12" port="prim.{p}" clock="clk"/>' for p in inner)
            leaf += '<T_clock_to_Q max="124e-12" port="prim.q" clock="clk"/>'
        else:
            leaf += "".join(f'<delay_constant max="250e-12" in_port="prim.{p}" out_port="prim.q"/>' for p in inner)
        wires = "".join(direct(p, f"{pb}.{p}", f"prim.{p}") for p in inner + (["clk"] if clocked else []))
        wires += direct("q", "prim.q", f"{pb}.q")
        text += f'<mode name="{name}">{leaf}</pb_type><interconnect>{wires}</interconnect></mode>'
    return text + "</pb_type>"


def data_sources(kind, i, carry, wide):
    """Flip-flop data inputs of letter i. carry, wide: instance names."""
    sources = [f"lut[{i}:{i}].o6", f"{kind}.X[{i}:{i}]"]
    if kind in CARRY_KINDS:
        sources += [f"lut[{i}:{i}].o5", f"{carry}[{i}:{i}].o", f"{carry}[{i}:{i}].co"]
        sources += [f"{wide[i]}.o"] if i in wide else []
    return sources


def output_sources(kind, i, carry, wide, five, memory=False):
    """Inputs of the AMUX..DMUX output of letter i."""
    sources = [f"lut[{i}:{i}].o5"] + ([five] if five else [])
    if kind in CARRY_KINDS:
        sources += [f"lut[{i}:{i}].o6", f"{carry}[{i}:{i}].o", f"{carry}[{i}:{i}].co"]
        sources += [f"{wide[i]}.o"] if i in wide else []
        # the end of the shift register chain leaves on DMUX
        sources += ["lut[0:0].mc31"] if memory and i == 3 else []
    return sources


def carry_wiring(kind, packing, memory=False):
    """Wires of the carry chain and the wide muxes; patterns for packing modes."""
    chain = ["chain"] if packing else []
    if packing:
        # CARRY1 has a port for each source of the carry into bit 0: VPR would
        # otherwise bring a signal in through CIN, which only the chain reaches
        text = [direct("ci", f"{kind}.cin", "carry[0:0].ci", chain),
                direct("cyinit", f"{kind}.X[0:0]", "carry[0:0].cyinit")]
    else:
        text = [mux("ci", [f"{kind}.cin", f"{kind}.X[0:0]"], "carry[0:0].ci")]
    text.append(direct("cout", "carry[3:3].cout", f"{kind}.cout", chain))
    for i in range(4):
        text.append(direct(f"s{i}", f"lut[{i}:{i}].o6", f"carry[{i}:{i}].s", chain))
        text.append(mux(f"di{i}", [f"lut[{i}:{i}].o5", f"{kind}.X[{i}:{i}]"], f"carry[{i}:{i}].di",
                        [("chain", f"lut[{i}:{i}].o5")] if packing else []))
        if i:
            text.append(direct(f"ci{i}", f"carry[{i - 1}:{i - 1}].cout", f"carry[{i}:{i}].ci", chain))
    for name, (low, high, select) in WIDE.items():
        for port, source in (("i0", low), ("i1", high)):
            if name == "f8":
                text.append(direct(f"{name}{port}", f"{source}.o", f"{name}.{port}",
                                   (["f8"] + (["ram256"] if memory else [])) if packing else []))
            else:
                text.append(direct(f"{name}{port}", f"lut[{source}:{source}].o6", f"{name}.{port}",
                                   (["f7", "f8"] + (["ram256", "ram128ab" if name == "f7a" else "ram128cd"]
                                                     if memory else [])) if packing else []))
        text.append(direct(f"{name}s", f"{kind}.X[{select}:{select}]", f"{name}.s"))
    return text


def lut_wiring(kind, i, letter):
    return [direct(f"lut{i}", f"{kind}.{letter}", f"lut[{i}:{i}].in"),
            direct(f"o{i}", f"lut[{i}:{i}].o6", f"{kind}.O[{3 * i}:{3 * i}]")]


def control_wiring(parent, controls):
    """controls: (parent port, element port, elements)."""
    return [f'<complete name="{pb}_{port}" input="{parent}.{source}" output="{pb}[3:0].{port}"/>'
            for source, port, elements in controls for pb in elements]


def slice_wiring(kind, has_o5_elements, controls):
    """Interconnect of a SLICEX storage mode."""
    text = []
    for i, letter in enumerate(LETTERS):
        text += lut_wiring(kind, i, letter)
        text.append(mux(f"ffmux{i}", data_sources(kind, i, None, {}), f"ff[{i}:{i}].d"))
        five = f"ff5[{i}:{i}].q" if has_o5_elements else None
        text.append(mux(f"outmux{i}", output_sources(kind, i, None, {}, five), f"{kind}.O[{3 * i + 1}:{3 * i + 1}]"))
        text.append(direct(f"q{i}", f"ff[{i}:{i}].q", f"{kind}.O[{3 * i + 2}:{3 * i + 2}]"))
        if has_o5_elements:
            text.append(o5_data(kind, i, f"ff5[{i}:{i}].d"))
    text += control_wiring(kind, controls)
    return f'<interconnect>{"".join(text)}</interconnect>'


def storage_wiring(has_o5_elements, controls):
    """Interconnect of a mode of the SLICEL storage block."""
    text = []
    for i in range(4):
        text.append(direct(f"d{i}", f"regs.d[{i}:{i}]", f"ff[{i}:{i}].d"))
        text.append(direct(f"q{i}", f"ff[{i}:{i}].q", f"regs.q[{i}:{i}]"))
        if has_o5_elements:
            text.append(direct(f"d5{i}", f"regs.d5[{i}:{i}]", f"ff5[{i}:{i}].d"))
            text.append(direct(f"q5{i}", f"ff5[{i}:{i}].q", f"regs.q5[{i}:{i}]"))
    text += control_wiring("regs", controls)
    return f'<interconnect>{"".join(text)}</interconnect>'


def slice_ports(kind, memory=False):
    ports = "".join(f'<input name="{letter}" num_pins="6"/>' for letter in LETTERS)
    ports += ('<input name="X" num_pins="4"/><input name="CE" num_pins="1"/><input name="SR" num_pins="1"/>'
              '<clock name="clk" num_pins="1"/><output name="O" num_pins="12"/>')
    if kind in CARRY_KINDS:
        ports += '<input name="cin" num_pins="1"/><output name="cout" num_pins="1"/>'
        if memory:
            ports += '<input name="DI" num_pins="4"/><input name="WE" num_pins="1"/>'
    return ports


def comb_pb(name, model, inputs, outputs, count=1):
    """A combinational primitive. inputs, outputs: (port, width)."""
    text = f'<pb_type name="{name}" blif_model=".subckt {model}" num_pb="{count}">'
    text += "".join(f'<input name="{p}" num_pins="{n}"/>' for p, n in inputs)
    text += "".join(f'<output name="{p}" num_pins="{n}"/>' for p, n in outputs)
    for source, width in inputs:
        for sink, outs in outputs:
            row = " ".join(["100e-12"] * outs)
            text += (f'<delay_matrix type="max" in_port="{name}.{source}" out_port="{name}.{sink}">'
                     + "\n".join([row] * width) + "</delay_matrix>")
    return text + "</pb_type>"


def carry_pbs(models, packing=False):
    """The carry bits and the three wide muxes. models: mux name -> model, and "carry"."""
    inputs = (("ci", 1),) + ((("cyinit", 1),) if packing else ()) + (("s", 1), ("di", 1))
    text = comb_pb("carry", models["carry"], inputs, (("o", 1), ("co", 1), ("cout", 1)), 4)
    for name in WIDE:
        text += comb_pb(name, models[name], (("i0", 1), ("i1", 1), ("s", 1)), (("o", 1),))
    return text


OPERATING = {"carry": "CARRY1", "f7a": "MUXF7", "f7b": "MUXF7", "f8": "MUXF8"}
PHYSICAL = {"carry": "s6_carry1", "f7a": "s6_mux2", "f7b": "s6_mux2", "f8": "s6_mux2"}


def five_cell(i):
    """The physical cell of O5 flip-flop i."""
    return f"cell5[{i}:{i}]" if SPLIT_CELLS else f"cell[{i + 4}:{i + 4}]"


def physical_mode(kind, memory=False):
    """What the fabric is built from: fracturable LUTs and configurable elements."""
    lut = ('<pb_type name="lut" num_pb="4"><input name="in" num_pins="6"/>'
           '<output name="o6" num_pins="1"/><output name="o5" num_pins="1"/>'
           '<pb_type name="frac_lut6" blif_model=".subckt frac_lut6" num_pb="1"><input name="in" num_pins="6"/>'
           '<output name="lut5_out" num_pins="2"/><output name="lut6_out" num_pins="1"/></pb_type>'
           '<interconnect>' + direct("i", "lut.in", "frac_lut6.in")
           + mux("o6", ["frac_lut6.lut6_out", "frac_lut6.lut5_out[1:1]"], "lut.o6")
           + direct("o5", "frac_lut6.lut5_out[0:0]", "lut.o5") + '</interconnect></pb_type>')
    if memory:
        lut = ('<pb_type name="lut" num_pb="4"><input name="in" num_pins="6"/>'
               f'<output name="o6" num_pins="1"/><output name="o5" num_pins="1"/>{MEMORY_PORTS}'
               '<pb_type name="mlut" blif_model=".subckt s6_mlut" num_pb="1"><input name="in" num_pins="6"/>'
               '<input name="wa" num_pins="6"/>'
               + "".join(f'<input name="{p}" num_pins="1"/>' for p in ("wa7", "wa8", "di1", "di2", "we"))
               + '<clock name="clk" num_pins="1"/><output name="lut5_out" num_pins="2"/>'
               '<output name="lut6_out" num_pins="1"/><output name="mc31" num_pins="1"/></pb_type><interconnect>'
               + "".join(direct(p, f"lut.{p}", f"mlut.{p}") for p in ("in", "wa", "wa7", "wa8", "di1", "di2", "we", "clk"))
               + mux("o6", ["mlut.lut6_out", "mlut.lut5_out[1:1]"], "lut.o6")
               + direct("o5", "mlut.lut5_out[0:0]", "lut.o5") + direct("mc31", "mlut.mc31", "lut.mc31")
               + '</interconnect></pb_type>')
    cell = (f'<pb_type name="cell" blif_model=".subckt s6_cell" num_pb="{4 if SPLIT_CELLS else 8}">'
            '<input name="d" num_pins="1"/><input name="ce" num_pins="1"/><input name="sr" num_pins="1"/>'
            '<output name="q" num_pins="1"/><clock name="clk" num_pins="1"/>'
            + "".join(f'<T_setup value="66e-12" port="cell.{p}" clock="clk"/>' for p in ("d", "ce", "sr"))
            + '<T_clock_to_Q max="124e-12" port="cell.q" clock="clk"/></pb_type>')
    cell += re.sub(r"\bcell(?=[.\"])", "cell5", cell) if SPLIT_CELLS else ""
    wires = carry_wiring(kind, False) if kind in CARRY_KINDS else []
    if memory:
        wires += memory_wiring(kind)
    for i, letter in enumerate(LETTERS):
        wires.append(direct(f"lut{i}", f"{kind}.{letter}", f"lut[{i}:{i}].in"))
        wires.append(mux(f"ffmux{i}", data_sources(kind, i, "carry", WIDE_OUT), f"cell[{i}:{i}].d"))
        wires.append(o5_data(kind, i, f"{five_cell(i)}.d"))
        wires.append(direct(f"o{i}", f"lut[{i}:{i}].o6", f"{kind}.O[{3 * i}:{3 * i}]"))
        wires.append(mux(f"outmux{i}", output_sources(kind, i, "carry", WIDE_OUT, f"{five_cell(i)}.q", memory),
                         f"{kind}.O[{3 * i + 1}:{3 * i + 1}]"))
        wires.append(direct(f"q{i}", f"cell[{i}:{i}].q", f"{kind}.O[{3 * i + 2}:{3 * i + 2}]"))
    for source, port in (("CE", "ce"), ("SR", "sr"), ("clk", "clk")):
        cells = f"cell[3:0].{port} cell5[3:0].{port}" if SPLIT_CELLS else f"cell[7:0].{port}"
        wires.append(f'<complete name="{port}" input="{kind}.{source}" output="{cells}"/>')
    extra = carry_pbs(PHYSICAL) if kind in CARRY_KINDS else ""
    return f'<mode name="physical" disable_packing="true">{lut}{cell}{extra}<interconnect>{"".join(wires)}</interconnect></mode>'


def storage_modes(wiring):
    """One mode per slice control setting. wiring(has O5 elements, controls)."""
    text = []
    for mode, main, o5 in slice_modes():
        _, clocked, ce, sr = PRIMITIVES[main[0]]
        elements = ["ff"] + (["ff5"] if o5 else [])
        controls = [("CE", "ce", elements)] if ce else []
        controls += [("SR", "sr", elements)] if sr else []
        controls += [("clk", "clk", elements)] if clocked else []
        body = element("ff", main, ce, sr, clocked) + (element("ff5", o5, ce, sr, clocked) if o5 else "")
        text.append((mode, body + wiring(bool(o5), controls)))
    return text


def logic_mode(kind="slicel", memory=False):
    """The packing mode of a slice with carry. The carry chain, the wide muxes and their packing patterns
    are here once: VPR takes no pattern on wiring repeated in several modes."""
    storage = ('<pb_type name="regs" num_pb="1"><input name="d" num_pins="4"/><input name="d5" num_pins="4"/>'
               '<input name="CE" num_pins="1"/><input name="SR" num_pins="1"/><output name="q" num_pins="4"/>'
               '<output name="q5" num_pins="4"/><clock name="clk" num_pins="1"/>')
    storage += "".join(f'<mode name="{mode}">{body}</mode>'
                       for mode, body in storage_modes(storage_wiring)) + "</pb_type>"
    text = carry_wiring(kind, True, memory)
    if memory:
        text += memory_wiring(kind)
    for i, letter in enumerate(LETTERS):
        text += lut_wiring(kind, i, letter)
        text.append(mux(f"ffmux{i}", data_sources(kind, i, "carry", WIDE_OUT), f"regs.d[{i}:{i}]"))
        text.append(mux(f"outmux{i}", output_sources(kind, i, "carry", WIDE_OUT, f"regs.q5[{i}:{i}]", memory),
                        f"{kind}.O[{3 * i + 1}:{3 * i + 1}]"))
        text.append(direct(f"q{i}", f"regs.q[{i}:{i}]", f"{kind}.O[{3 * i + 2}:{3 * i + 2}]"))
        text.append(o5_data(kind, i, f"regs.d5[{i}:{i}]"))
    for port in ("CE", "SR", "clk"):
        text.append(direct(port, f"{kind}.{port}", f"regs.{port}"))
    wires = "".join(text)
    if memory:
        luts = "".join(operating_lut(("f7", "f8"), ("chain",), True, i) for i in range(4))
        wires = by_position(wires)
    else:
        luts = operating_lut(("f7", "f8"), ("chain",))
    return (f'<mode name="logic">{luts}{carry_pbs(OPERATING, True)}{storage}'
            f'<interconnect>{wires}</interconnect></mode>')


def slice_pb(kind, memory=False, count=1):
    memory = memory and kind in MEMORY_KINDS
    text = f'<pb_type name="{kind}" num_pb="{count}">{slice_ports(kind, memory)}{physical_mode(kind, memory)}'
    if kind in CARRY_KINDS:
        text += logic_mode(kind, memory)
    else:
        for mode, body in storage_modes(functools.partial(slice_wiring, kind)):
            text += f'<mode name="{mode}">{operating_lut()}{body}</mode>'
    return text + "</pb_type>"


# ---------------------------------------------------------------------------
# OpenFPGA

def circuit_model(verilog):
    return ('<circuit_model type="hard_logic" name="s6_cell" prefix="s6_cell" '
            f'verilog_netlist="{verilog}"><design_technology type="cmos"/>'
            '<input_buffer exist="true" circuit_model_name="INVTX1"/>'
            '<output_buffer exist="true" circuit_model_name="INVTX1"/>'
            '<port type="input" prefix="d" size="1"/><port type="input" prefix="ce" size="1"/>'
            '<port type="input" prefix="sr" size="1"/>'
            '<port type="clock" prefix="clk" size="1" is_global="true" default_val="0"/>'
            '<port type="input" prefix="gsr" size="1" is_global="true" default_val="0"/>'
            '<port type="output" prefix="q" size="1"/>'
            f'<port type="sram" prefix="mode" size="{len(FIELDS)}" mode_select="true" '
            f'circuit_model_name="DFFR" default_val="{"0" * len(FIELDS)}"/></circuit_model>')


def logic_circuit_models(verilog):
    """Circuit models of the cells without configuration bits."""
    text = []
    for name, inputs, outputs in (("s6_mux2", (("i0", 1), ("i1", 1), ("s", 1)), (("o", 1),)),
                                  ("s6_carry1", (("ci", 1), ("s", 1), ("di", 1)),
                                   (("o", 1), ("co", 1), ("cout", 1)))):
        ports = "".join(f'<port type="input" prefix="{p}" size="{n}"/>' for p, n in inputs)
        ports += "".join(f'<port type="output" prefix="{p}" size="{n}"/>' for p, n in outputs)
        text.append(f'<circuit_model type="hard_logic" name="{name}" prefix="{name}" verilog_netlist="{verilog}" '
                    f'is_default="{str(name == "s6_mux2").lower()}">'
                    '<design_technology type="cmos"/><input_buffer exist="true" circuit_model_name="INVTX1"/>'
                    f'<output_buffer exist="true" circuit_model_name="INVTX1"/>{ports}</circuit_model>')
    return "".join(text)


def memory_circuit_model(verilog):
    """The SLICEM LUT: OpenFPGA loads the table and mode bits, as for any LUT."""
    buffers = "".join(f'<{tag} exist="true" circuit_model_name="{model}"/>' for tag, model in
                      (("input_buffer", "INVTX1"), ("output_buffer", "INVTX1"), ("lut_input_inverter", "INVTX1"),
                       ("lut_input_buffer", "buf4")))
    hard = "".join(f'<port type="input" prefix="{p}" size="{n}" is_harden_lut_port="true"/>'
                   for p, n in (("wa", 6), ("wa7", 1), ("wa8", 1), ("di1", 1), ("di2", 1), ("we", 1)))
    return (f'<circuit_model type="lut" name="s6_mlut" prefix="s6_mlut" verilog_netlist="{verilog}">'
            f'<design_technology type="cmos" fracturable_lut="true"/>{buffers}'
            '<pass_gate_logic circuit_model_name="TGATE"/>'
            f'<port type="input" prefix="in" size="6"/>{hard}'
            '<port type="clock" prefix="clk" size="1" is_global="true" default_val="0"/>'
            # "harden": OpenFPGA would otherwise count it as a second LUT input
            '<port type="input" prefix="gsr" size="1" is_global="true" default_val="0" is_harden_lut_port="true"/>'
            '<port type="output" prefix="lut5_out" size="2" lut_frac_level="5" lut_output_mask="0,1"/>'
            '<port type="output" prefix="lut6_out" size="1" lut_output_mask="0"/>'
            '<port type="output" prefix="mc31" size="1" is_harden_lut_port="true"/>'
            '<port type="sram" prefix="sram" size="64"/>'
            '<port type="sram" prefix="mode" size="8" mode_select="true" circuit_model_name="DFFR" '
            'default_val="00000000"/></circuit_model>')


def annotations(memory=False):
    """<pb_type> entries binding every operating primitive to the physical one."""
    text = []
    for kind, _ in SLICES:
        base = f"clb.{kind}"
        frac, cell = f"{base}[physical].lut.frac_lut6", f"{base}[physical].cell"
        text.append(f'<pb_type name="{base}" physical_mode_name="physical"/>')
        text.append(f'<pb_type name="{frac}" circuit_model_name="frac_lut6" mode_bits="0"/>')
        text.append(f'<pb_type name="{cell}" circuit_model_name="s6_cell" mode_bits="{bits()}"/>')
        if SPLIT_CELLS:
            text.append(f'<pb_type name="{cell}5" circuit_model_name="s6_cell" mode_bits="{bits()}"/>')
        slicel = kind in CARRY_KINDS
        slicem = memory and kind in MEMORY_KINDS
        if slicem:
            frac = f"{base}[physical].lut.mlut"
            text[-3 if SPLIT_CELLS else -2] = f'<pb_type name="{frac}" circuit_model_name="s6_mlut" mode_bits="{"0" * 8}"/>'
        single, double = ("0" * 8, SPLIT) if slicem else ("0", "1")
        if slicel:
            for name, model in PHYSICAL.items():
                physical = f"{base}[physical].{name}"
                text.append(f'<pb_type name="{physical}" circuit_model_name="{model}"/>')
                ports = '<port name="cyinit" physical_mode_port="ci"/>' if name == "carry" else ""
                text.append(f'<pb_type name="{base}[logic].{name}" physical_pb_type_name="{physical}">{ports}</pb_type>')

        def lut(path, position=None):
            name, offset = ("lut", "") if position is None else (
                f"lut{LETTERS[position].lower()}", f' physical_pb_type_index_offset="{position}"')
            text.append(f'<pb_type name="{path}.{name}[lut6].lut6" physical_pb_type_name="{frac}" mode_bits="{single}"'
                        f'{offset}><port name="in" physical_mode_port="in[0:5]"/>'
                        '<port name="out" physical_mode_port="lut6_out"/></pb_type>')
            text.append(f'<pb_type name="{path}.{name}[lut5x2].lut5" physical_pb_type_name="{frac}" mode_bits="{double}" '
                        f'physical_pb_type_index_factor="0.5"{offset}><port name="in" physical_mode_port="in[0:4]"/>'
                        '<port name="out" physical_mode_port="lut5_out[0:0]" physical_mode_pin_rotate_offset="1"/>'
                        '</pb_type>')

        if slicel and not slicem:
            lut(f"{base}[logic]")
        if slicem:
            for position in range(4):
                lut(f"{base}[logic]", position)
                for name, (_, inputs, outputs) in MEMORY.items():
                    pb = name.lower()
                    ports = "".join(f'<port name="{p}" physical_mode_port="{physical}"/>'
                                    for p, _, _, physical in inputs + outputs)
                    text.append(f'<pb_type name="{base}[logic].lut{LETTERS[position].lower()}[{pb}].{pb}" '
                                f'physical_pb_type_name="{frac}" mode_bits="{memory_mode(name, position)}" '
                                f'physical_pb_type_index_offset="{position}">{ports}'
                                '<port name="clk" physical_mode_port="clk"/></pb_type>')
        for mode, main, o5 in slice_modes():
            path = f"{base}[logic].regs[{mode}]" if slicel else f"{base}[{mode}]"
            if not slicel:
                lut(path)
            for pb, names, offset in (("ff", main, 0), ("ff5", o5, 0 if SPLIT_CELLS else 4)):
                five = "5" if SPLIT_CELLS and pb == "ff5" else ""
                for name in names:
                    text.append(f'<pb_type name="{path}.{pb}[{name}].prim" physical_pb_type_name="{cell}{five}" '
                                f'mode_bits="{PRIMITIVES[name][0]}" physical_pb_type_index_offset="{offset}"/>')
    return "".join(text)
