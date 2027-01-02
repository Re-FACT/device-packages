"""Write a VPR/OpenFPGA fabric with LUT4 logic tiles from the description of its routing.

ice40.py and ecp5.py describe the two families; generate.py calls this. The method is
that of the Spartan-6 model (docs/spartan6/spartan6_routing/generate.py, whose switch
block templates are used here): one template per tile type lists every connection, and
a block input mux that hears both channels has two tile pins and a mux in the cluster.

A tile has two levels of block input muxes. A local mux hears wires and block outputs and
feeds many inputs of the tile; here it drives a one-tile wire that only those hear, so
that the router chooses it (docs/vpr-issues.md, issue 22). A sink mux drives one input of
the logic; it hears wires, the local ones included, and outputs of its own tile. The
sink muxes are in "plb", the one child of the cluster "clb".

A wire is (heading, length, lane). A source is a wire with a tap, or ("out", number). In
a Fabric:

  wires   wire -> sources of the mux at its start
  bends   wire -> the one wire end that drives it, without a mux
  hidden  wires the input pads leave alone
  sinks   name -> (input of the logic it drives, sources)
"""
import collections
import importlib.util
import itertools
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPARTAN6 = HERE.parents[1] / "spartan6/spartan6_routing"


def load(path):
    """A private copy of a module, as its settings are changed."""
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


g = load(SPARTAN6 / "generate.py")
direct, mux = g.slices.direct, g.slices.mux


class Fabric:
    name = ""
    lanes = {}              # segment length -> wires that start in a tile, per heading
    chain = (0, 1)          # offset of the tile the carry goes on to
    pad_step = 8            # an input pad drives every n-th lane
    pad_hears = ()          # the wires an output pad hears: the local muxes
    memory = None           # memory.Memory, the block RAM
    outputs = 0             # outputs of the logic of a tile
    cells = ""              # file with the cells, next to this one
    modes = {}              # configurable primitive: path below plb -> (cell, mode bits)

    def __init__(self):
        self.wires, self.bends, self.hidden, self.sinks = {}, {}, set(), {}
        self.dropped, self.kept = collections.Counter(), collections.Counter()
        g.LENGTHS, g.LANES = tuple(sorted(self.lanes)), dict(self.lanes)
        g.WIDTH = self.width = sum(2 * length * lanes for length, lanes in self.lanes.items())

    def logic(self):
        """The pb_types inside plb, and the wires between them and the ports of plb."""
        raise NotImplementedError

    def pin(self, name):
        """The sources of the input mux with this name in the database."""
        raise NotImplementedError

    def models(self):
        """The <model> entries of the primitives."""
        raise NotImplementedError


# ---------------------------------------------------------------------------
# what can be heard where

def heard(source):
    """Whether a block pin can hear this tap. VPR reads a "bottom" sink column as the
    first tile of the wire whatever tap it names (docs/vpr-issues.md)."""
    return source[0] != "S" or source[3] == 1


def tile_pins(sources):
    """[(side, sources)] of the one or two tile pins of a mux: the top side is next to
    the horizontal channel, the right side to the vertical one."""
    found = []
    for side, headings in (("top", "EW"), ("right", "NS")):
        mine = sorted(s for s in sources if s[0] in headings and heard(s))
        if mine:
            found.append((side, mine))
    return found


def muxes(fabric):
    """Every block input mux: (name, sources)."""
    for name, (_, sources) in fabric.sinks.items():
        yield name, sources


def memories():
    import memory           # it uses this module
    return memory


def templates(fabric):
    base = g.Template()
    for wire, sources in fabric.wires.items():
        for source in sources:
            if source[0] != "out":
                heading, *rest = source
                base.drive((g.ARRIVE[heading], *rest), g.start_column(wire))
    for wire, (heading, *rest) in fabric.bends.items():
        base.drive((g.ARRIVE[heading], *rest), g.start_column(wire), "0")      # 0 ps marks a plain wire

    clb = g.Template()
    clb.cells = dict(base.cells)
    for wire, sources in fabric.wires.items():
        for source in sorted(s for s in sources if s[0] == "out"):
            clb.output(f"clb.O[{source[1]}]", g.start_column(wire))
    for name, sources in muxes(fabric):
        for i, (side, mine) in enumerate(tile_pins(sources)):
            for source in mine:
                assert clb.block_input(f"clb.m_{name}[{i}]", side, source)

    # I/O is a stand-in: pad n uses every pad_step-th lane
    io = g.Template()
    io.cells = dict(base.cells)
    for pad in range(g.IO_CAPACITY):
        for length in g.LENGTHS:
            for lane, heading in itertools.product(range(1, g.LANES[length] + 1), "EWNS"):
                wire = (heading, length, lane)
                mine = wire in fabric.wires and wire not in fabric.hidden and (lane - 1 - pad) % fabric.pad_step == 0
                if mine:
                    io.output(f"io[{pad}].inpad[0]", g.start_column(wire))
                if heading in "EW" and wire in fabric.pad_hears:
                    for tap in range(1, length + 1):
                        io.block_input(f"io[{pad}].outpad[0]", "top", (*wire, tap))
    found = {"clb": clb, "io": io, "EMPTY": base}
    # In the last column and row VPR takes a tap in the middle of a westbound or southbound
    # wire for the cut wire that starts there, and OpenFPGA aborts: no such source there
    for name, edges, sides in (("io_e", "io", ("right",)), ("io_n", "io", ("top",)), ("EMPTY_e", "EMPTY", ("right",)),
                               ("EMPTY_n", "EMPTY", ("top",)), ("EMPTY_ne", "EMPTY", ("right", "top"))):
        found[name] = edge = g.Template()
        edge.opins, edge.ipin_rows, edge.ipin_cols = (getattr(found[edges], n) for n in ("opins", "ipin_rows", "ipin_cols"))
        edge.cells = {key: value for key, value in found[edges].cells.items() if key[0][0] not in sides}
    if fabric.memory:
        found.update(memories().templates(fabric.memory, fabric, base))
    return found


# ---------------------------------------------------------------------------
# VPR

def port(kind, name, width=1, equivalent="none"):
    return f'<{kind} name="{name}" num_pins="{width}"' + (f' equivalent="{equivalent}"' if equivalent else "") + "/>"


def comb_model(name, inputs, outputs):
    sinks = " ".join(outputs)
    return (f'<model name="{name}"><input_ports>'
            + "".join(f'<port name="{p}" combinational_sink_ports="{sinks}"/>' for p in inputs)
            + "</input_ports><output_ports>" + "".join(f'<port name="{p}"/>' for p in outputs)
            + "</output_ports></model>")


def ff_model(name, inputs):
    return (f'<model name="{name}"><input_ports>' + "".join(f'<port name="{p}" clock="clk"/>' for p in inputs)
            + '<port name="clk" is_clock="1"/></input_ports><output_ports><port name="q" clock="clk"/>'
              "</output_ports></model>")


def ff_pb(name, model, inputs, count=1):
    return (f'<pb_type name="{name}" blif_model=".subckt {model}" num_pb="{count}">'
            + "".join(f'<input name="{p}" num_pins="1"/>' for p in inputs)
            + '<output name="q" num_pins="1"/><clock name="clk" num_pins="1"/>'
            + "".join(f'<T_setup value="66e-12" port="{name}.{p}" clock="clk"/>' for p in inputs)
            + f'<T_clock_to_Q max="124e-12" port="{name}.q" clock="clk"/></pb_type>')


def cluster(fabric):
    """(ports of the tile, the pb_type)"""
    ports, outer, inner, plb = [], [], [], []
    for name, sources in muxes(fabric):
        pins = tile_pins(sources)
        if pins:
            ports.append(port("input", f"m_{name}", len(pins), "full" if len(pins) == 2 else "none"))
    for name, (target, sources) in fabric.sinks.items():
        pins = tile_pins(sources)
        inputs = []
        if pins:
            plb.append(port("input", f"d_{name}", len(pins), ""))
            outer.append(direct(f"d_{name}", f"clb.m_{name}", f"plb.d_{name}"))
            inputs.append(f"plb.d_{name}")
        inputs += [fabric.output_pin(s[1]) for s in sorted(s for s in sources if s[0] == "out")]
        inner.append(f'<complete name="s_{name}" input="{" ".join(inputs)}" output="{target}"/>')
    common = [("output", "O", fabric.outputs), ("clock", "clk", 1), ("input", "cin", 1), ("output", "cout", 1)]
    for kind, name, width in common:
        ports.append(f'<clock name="{name}" num_pins="1"/>' if kind == "clock" else port(kind, name, width))
        plb.append(port(kind, name, width, ""))
    outer += [direct("O", "plb.O", "clb.O"), direct("clk", "clb.clk", "plb.clk"),
              direct("cin", "clb.cin", "plb.cin", ["chain"]), direct("cout", "plb.cout", "clb.cout", ["chain"])]
    blocks, wires = fabric.logic()
    ports = "".join(ports)
    return ports, (f'<pb_type name="clb">{ports}<pb_type name="plb" num_pb="1">{"".join(plb)}{blocks}'
                   f'<interconnect>{"".join(inner + wires)}</interconnect></pb_type>'
                   f'<interconnect>{"".join(outer)}</interconnect></pb_type>')


def layout(columns, rows, memory=None, sites=()):
    """columns, rows: a letter each, "L" for logic; the rest has routing only, but for the
    block RAMs at the sites (column, row)."""
    width, height = len(columns) + 4, len(rows) + 4
    text = (f'<fixed_layout name="t" width="{width}" height="{height}">'
            f'<row type="io" starty="1" priority="100"/><row type="io" starty="{height - 2}" priority="100"/>'
            f'<col type="io" startx="1" priority="100"/><col type="io" startx="{width - 2}" priority="100"/>')
    text += "".join(f'<single type="EMPTY" x="{x}" y="{y}" priority="110"/>' for x in (1, width - 2) for y in (1, height - 2))
    text += "".join(f'<{tag} type="EMPTY" start{axis}="{at}" priority="111"/>' for tag, axis, last in
                    (("row", "y", height - 1), ("col", "x", width - 1)) for at in (0, last))
    text += f'<region type="clb" startx="2" endx="{width - 3}" starty="2" endy="{height - 3}" priority="10"/>'
    text += "".join(f'<region type="EMPTY" startx="{x}" endx="{x}" starty="2" endy="{height - 3}" priority="20"/>'
                    for x, kind in enumerate(columns, 2) if kind != "L")
    text += "".join(f'<region type="EMPTY" startx="2" endx="{width - 3}" starty="{y}" endy="{y}" priority="21"/>'
                    for y, kind in enumerate(rows, 2) if kind != "L")
    text += "".join(f'<single type="{memory.name}" x="{x + 2}" y="{y + 2}" priority="30"/>' for x, y in sites)
    return text + "</fixed_layout>"


def switch_block_map(columns, rows, memory=None, sites=()):
    """The first line that matches a switch block counts."""
    width, height = len(columns) + 4, len(rows) + 4
    lines = ["SB_0__*_: null", f"SB_{width - 1}__*_: null", "SB_*__0_: null", f"SB_*__{height - 1}_: null"]
    lines += ["SB_1__1_: EMPTY.csv", f"SB_{width - 2}__1_: EMPTY_e.csv", f"SB_1__{height - 2}_: EMPTY_n.csv",
              f"SB_{width - 2}__{height - 2}_: EMPTY_ne.csv"]
    lines += ["SB_1__*_: io.csv", f"SB_{width - 2}__*_: io_e.csv", "SB_*__1_: io.csv", f"SB_*__{height - 2}_: io_n.csv"]
    lines += [f"SB_{x + dx + 2}__{y + dy + 2}_: {memory.name}_{tile}.csv" for x, y in sites
              for tile, (dx, dy) in enumerate(memory.cells)]
    lines += [f"SB_{x}__*_: EMPTY.csv" for x, kind in enumerate(columns, 2) if kind != "L"]
    lines += [f"SB_*__{y}_: EMPTY.csv" for y, kind in enumerate(rows, 2) if kind != "L"]
    return "SB_MAPS:\n" + "".join(f"  {line}\n" for line in lines + ["SB_*__*_: clb.csv"])


def vpr_arch(text, fabric, columns, rows, sites):
    """Turn k6_N10_tileable_40nm.xml into the architecture of this fabric."""
    ports, block = cluster(fabric)
    top, right = ["clb.clk", "clb.cout"], ["clb.cin"]
    for name, sources in muxes(fabric):
        for i, (side, _) in enumerate(tile_pins(sources)):
            (top if side == "top" else right).append(f"clb.m_{name}[{i}]")
    for number in range(fabric.outputs):
        (right if number % 2 else top).append(f"clb.O[{number}]")

    def pins(top_pins, right_pins):
        return ('<pinlocations pattern="custom">'
                f'<loc side="top">{" ".join(top_pins)}</loc><loc side="right">{" ".join(right_pins)}</loc>'
                '<loc side="left"/><loc side="bottom"/></pinlocations>')

    text = g.sub_once(r'<sub_tile name="clb">.*?<pinlocations pattern="spread"/>',
                      '<sub_tile name="clb"><equivalent_sites><site pb_type="clb"/></equivalent_sites>'
                      + ports + '<fc in_type="frac" in_val="0.15" out_type="frac" out_val="0.10">'
                      '<fc_override port_name="cin" fc_type="frac" fc_val="0"/>'
                      '<fc_override port_name="cout" fc_type="frac" fc_val="0"/></fc>' + pins(top, right), text)
    text = g.sub_once(r'<pinlocations pattern="custom">.*?</pinlocations>(?=\s*</sub_tile>\s*</tile>\s*<tile name="clb")',
                      pins(["io.outpad"], ["io.inpad"]), text)
    text = g.sub_once(r"<auto_layout.*?</fixed_layout>", layout(columns, rows, fabric.memory, sites), text)
    segments = "".join(
        f'<segment name="L{n}" freq="{2 * n * lanes / fabric.width:.6f}" length="{n}" type="unidir" '
        f'Rmetal="101" Cmetal="22.5e-15"><mux name="0"/>'
        f'<sb type="pattern">{" ".join("1" * (n + 1))}</sb><cb type="pattern">{" ".join("1" * n)}</cb></segment>'
        for n, lanes in sorted(fabric.lanes.items()))
    text = g.sub_once(r"<segmentlist>.*?</segmentlist>", f"<segmentlist>{segments}</segmentlist>", text)
    text = g.sub_once(r'<pb_type name="clb">.*</pb_type>(?=\s*<!-- Define general purpose logic block \(CLB\) ends)',
                      block, text)
    dx, dy = fabric.chain
    text = g.sub_once("</complexblocklist>", '</complexblocklist><directlist><direct name="carry" from_pin="clb.cout" '
                      f'to_pin="clb.cin" x_offset="{dx}" y_offset="{dy}" z_offset="0"/></directlist>', text)
    return g.sub_once("</models>", fabric.models() + "</models>", text)


# ---------------------------------------------------------------------------
# OpenFPGA

def cell_model(name, ports, mode_bits, verilog, default):
    """A cell of the fabric. ports: (direction, name); clk and gsr are global."""
    text = (f'<circuit_model type="hard_logic" name="{name}" prefix="{name}" verilog_netlist="{verilog}" '
            f'is_default="{str(default).lower()}"><design_technology type="cmos"/>'
            '<input_buffer exist="true" circuit_model_name="INVTX1"/>'
            '<output_buffer exist="true" circuit_model_name="INVTX1"/>')
    for kind, pin in ports:
        text += (f'<port type="{kind}" prefix="{pin}" size="1"'
                 + (' is_global="true" default_val="0"' if pin in ("clk", "gsr") else "") + "/>")
    if mode_bits:
        text += (f'<port type="sram" prefix="mode" size="{mode_bits}" mode_select="true" circuit_model_name="DFFR" '
                 f'default_val="{"0" * mode_bits}"/>')
    return text + "</circuit_model>"


def openfpga_arch(text, fabric, verilog):
    """Turn k6_frac_N10_40nm_openfpga.xml into the matching file."""
    buffers = "".join(f'<{tag} exist="true" circuit_model_name="{model}"/>' for tag, model in
                      (("input_buffer", "INVTX1"), ("output_buffer", "INVTX1"), ("lut_input_inverter", "INVTX1"),
                       ("lut_input_buffer", "buf4")))
    text = g.sub_once(r'<circuit_model type="lut" name="frac_lut6".*?</circuit_model>',
                      '<circuit_model type="lut" name="lut4" prefix="lut4" dump_structural_verilog="true">'
                      f'<design_technology type="cmos"/>{buffers}<pass_gate_logic circuit_model_name="TGATE"/>'
                      '<port type="input" prefix="in" size="4"/><port type="output" prefix="out" size="1"/>'
                      '<port type="sram" prefix="sram" size="16"/></circuit_model>', text)
    found, bound, settings = {}, [], []
    for path, (cell, bits) in fabric.modes.items():
        found[cell] = bits
        mode = f' mode_bits="{"0" * bits}"' if bits else ""
        bound.append(f'<pb_type name="clb.plb.{path}" circuit_model_name="{cell}"{mode}/>')
        if bits:
            settings.append(f'  <pb_type name="clb.plb.{path}" source="eblif" content=".param MODE" '
                            'is_mode_select_bitstream="true" bitstream_offset="0"/>\n')
    bound += [f'<pb_type name="clb.plb.{path}" circuit_model_name="lut4"/>' for path in fabric.luts]
    text = g.sub_once("</circuit_library>", "".join(
        cell_model(cell, fabric.cell_ports[cell], bits, verilog, i == 0) for i, (cell, bits) in enumerate(found.items()))
        + "</circuit_library>", text)
    text = g.sub_once("<pb_type_annotations>", '<direct_connection><direct name="carry" circuit_model_name='
                      '"direct_interc"/></direct_connection><pb_type_annotations>', text)
    text = g.sub_once(r'<pb_type name="clb">.*(?=</pb_type_annotations>)', "".join(bound), text)
    text = g.sub_once(r'<segment name="L4" circuit_model_name="chan_segment"/>', "".join(
        f'<segment name="L{n}" circuit_model_name="chan_segment"/>' for n in sorted(fabric.lanes)), text)
    switch = re.search(r'<switch name="0" circuit_model_name="[^"]*"/>', text)[0]
    if fabric.bends:            # VPR names the 0 ps switch of the bend cells sw_zero
        text = g.sub_once(re.escape(switch), switch + switch.replace('"0"', '"sw_zero"'), text)
    return text, f"<openfpga_bitstream_setting>\n{''.join(settings)}</openfpga_bitstream_setting>\n"


def generate(fabric, openfpga, out, columns, rows, sites=(), quiet=False):
    out, flow = Path(out), Path(openfpga) / "openfpga_flow"
    (out / "tpl").mkdir(parents=True, exist_ok=True)
    for name, template in templates(fabric).items():
        template.write(out / "tpl" / f"{name}.csv")
    (out / "maps.yml").write_text(switch_block_map(columns, rows, fabric.memory, sites))
    arch = vpr_arch((flow / "vpr_arch/k6_N10_tileable_40nm.xml").read_text(), fabric, columns, rows, sites)
    (out / fabric.cells).write_text((HERE / fabric.cells).read_text())
    text, settings = openfpga_arch((flow / "openfpga_arch/k6_frac_N10_40nm_openfpga.xml").read_text(), fabric,
                                   (out / fabric.cells).resolve())
    if sites:
        arch, text, setting = memories().add(fabric.memory, out, arch, text)
        settings = settings.replace("</openfpga", setting + "</openfpga")
    (out / "arch.xml").write_text(arch)
    (out / "openfpga.xml").write_text(text)
    (out / "bitstream_setting.xml").write_text(settings)
    if not quiet:
        print(f"{fabric.name}: {len(columns)} x {len(rows)}, channel width {fabric.width}, {len(fabric.wires)} wire muxes, "
              f"{len(fabric.bends)} bends, {len(fabric.sinks)} sink muxes, {len(sites) * (fabric.memory.count if fabric.memory else 0)} block RAMs")
        for what, count in sorted(fabric.kept.items()):
            print(f"connected: {count} inputs of the {what} muxes")
        for (what, why), count in sorted(fabric.dropped.items()):
            print(f"left out of the {what} muxes: {count} ({why})")
