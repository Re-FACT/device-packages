"""The block RAM of iCE40 and ECP5, on the parts of hard.py of the Spartan-6 model.

iCE40 (tile "ram"): one RAM of 4 Kb, two tiles tall.
ECP5 (tile "ebr"): four RAMs of 18 Kb side by side, nine tiles wide and one tall. They share
three of the tiles.

The switch box of a RAM tile is that of a logic tile: its inputs hear the wires of the
logic input with the same name, and its outputs drive what the logic outputs drive. An
input is one tile pin, on top or on the right. Outputs of the block as sources of its own
inputs, and the other channel, are left out.

Each clock pin is the one global clock, with an inversion in MODE. A control input that is
constant has a mode bit, so it needs no wire. Not modelled: initial contents (they are 0),
the output register and the chip selects of the ECP5, the cascade of the iCE40 UltraPlus.
"""
import re

import database
import fabric

HERE = fabric.HERE
hard = fabric.load(fabric.SPARTAN6 / "hard.py")
g = fabric.g
hard.MODE_BITS = {"ram": 10, "ebr": 21}
hard.SOURCES = {name: [HERE / f"lattice_{name}.v"] for name in hard.MODE_BITS}


class Memory:
    """A tile of one or more equal RAMs.

    cells   offsets (x, y) of its tiles
    one     hard.Block of one RAM; places are (tile, kind, name of the mux or number of the output)
    tile    hard.Block with the pins of all, "s0_<port>" and so on when there is more than one
    """

    def __init__(self, name, model, cells, rams):
        self.name, self.model, self.cells, self.count = name, model, cells, len(rams)
        self.width, self.height = (max(c[axis] for c in cells) + 1 for axis in (0, 1))
        self.one = hard.Block(name, *rams[0])
        self.tile = self.one
        if self.count > 1:
            self.tile = hard.Block(name, *({f"s{k}_{port}": places for k, ram in enumerate(rams) for port, places in ram[way].items()}
                                           for way in (0, 1)))
        for ports in (self.tile.inputs, self.tile.outputs):
            places = [place for found in ports.values() for place in found]
            assert len(set(places)) == len(places), f"{name}: two pins on one wire"


def pins(family, tile):
    """{(bel, pin): (tile, wire)} of a tile class of the database."""
    found, bel = {}, None
    for line in database.body(f"tile_class {tile}", database.text(family)).split("\n"):
        start = re.match(r"\s*bel (\w+) \{", line)
        bel = start[1] if start else bel
        pin = re.match(r"\s*(?:input|output) (\S+) = CELL\[?(\d)\]?\.(\S+);", line)
        if pin:
            found[bel, pin[1]] = int(pin[2]), pin[3]
    return found


def place(found, bel, pin, outputs):
    tile, wire = found[bel, pin]
    return (tile, "out", outputs(wire)) if wire.startswith("OUT") else (tile, "in", wire)


def ice40(tile_class):
    found = pins("ice40", tile_class)

    def port(name, width=None):
        return [place(found, "BRAM", f"{name}[{i}]" if width else name, lambda wire: int(re.search(r"\[(\d)", wire)[1]))
                for i in range(width or 1)]

    inputs = {"we": port("WE"), "wclke": port("WCLKE"), "re": port("RE"), "rclke": port("RCLKE"),
              "waddr": port("WADDR", 11), "raddr": port("RADDR", 11), "wdata": port("WDATA", 16), "mask": port("MASK", 16)}
    return Memory("ram", "ICE_RAM", [(0, 0), (0, 1)], [(inputs, {"rdata": port("RDATA", 16)})])


def ecp5():
    found = pins("ecp5", "EBR")

    def ram(bel):
        def port(name, width=None):
            return [place(found, bel, f"{name}{i}" if width else name, lambda wire: int(wire[-1]) + 8 * (wire[-2] == "Q"))
                    for i in range(width or 1)]
        inputs = {}
        for x in "AB":
            inputs.update({f"{p}{x}".lower(): port(f"{p}{x}", width) for p, width in
                           (("CE", None), ("WE", None), ("RST", None), ("AD", 14), ("DI", 18))})
        return inputs, {f"do{x}".lower(): port(f"DO{x}", 18) for x in "AB"}

    return Memory("ebr", "ECP_EBR", [(x, 0) for x in range(9)], [ram(f"EBR{k}") for k in range(4)])


# ---------------------------------------------------------------------------

def templates(memory, model, base):
    """{<name>_<tile>: switch block template}. Also sets the side of every input pin."""
    found = []
    for _ in memory.cells:
        template = g.Template()
        template.cells = dict(base.cells)
        found.append(template)
    for port, places in memory.tile.outputs.items():
        for bit, (tile, _, number) in enumerate(places):
            wires = [wire for wire, sources in model.wires.items() if ("out", number) in sources]
            assert wires, (port, number)
            for wire in wires:
                found[tile].output(f"{memory.name}.{port}[{bit}]", g.start_column(wire))
    used = {}
    for signal, _, _, (tile, _, name) in memory.tile.signals():
        sources = [s for s in sorted(model.pin(name)) if s[0] != "out" and fabric.heard(s)]
        heard = {side: sum(s[0] in g.PIN_CHANNEL[side] for s in sources) for side in ("top", "right")}
        side = max(heard, key=lambda side: heard[side] / (1 + used.get((tile, side), 0)))
        assert heard[side], f"no wire reaches {memory.name}.{signal}"
        used[tile, side] = used.get((tile, side), 0) + 1
        memory.tile.sides[signal] = side
        for source in sources:
            found[tile].block_input(f"{memory.name}.{signal}[0]", side, source)
    return {f"{memory.name}_{tile}": template for tile, template in enumerate(found)}


def vpr_tile(memory):
    name, block = memory.name, memory.tile
    sides = {}
    for signal, _, _, (tile, _, _) in block.signals():
        sides.setdefault((block.sides[signal], tile), []).append(f"{name}.{signal}")
    for port, places in block.outputs.items():
        for bit, (tile, _, number) in enumerate(places):
            sides.setdefault((("top", "right")[number % 2], tile), []).append(f"{name}.{port}[{bit}]")
    sides.setdefault(("top", 0), []).append(f"{name}.clk")
    # a pin on the top or right of a tile inside the block: the channels run through it
    locations = "".join(f'<loc side="{side}" xoffset="{memory.cells[tile][0]}" yoffset="{memory.cells[tile][1]}">{" ".join(found)}</loc>'
                        for (side, tile), found in sorted(sides.items()))
    return (f'<tile name="{name}" width="{memory.width}" height="{memory.height}"><sub_tile name="{name}">'
            f'<equivalent_sites><site pb_type="{name}"/></equivalent_sites>{hard.block_ports(block)}'
            '<fc in_type="frac" in_val="0.15" out_type="frac" out_val="0.10"/>'
            f'<pinlocations pattern="custom">{locations}</pinlocations></sub_tile></tile>')


def vpr_block(memory):
    name, one = memory.name, memory.one
    prim = hard.primitive_pb("prim", memory.model, one.all_inputs(), one.all_outputs()).replace('num_pb="1"', f'num_pb="{memory.count}"', 1)
    wires = [f'<complete name="clks" input="{name}.clk" output="prim[{memory.count - 1}:0].clk"/>']

    def inner(port):
        k, inside = (port[1], port[3:]) if memory.count > 1 else (0, port)
        return f"prim[{k}:{k}].{inside}"
    for signal, port, bit, _ in memory.tile.signals():
        wires.append(fabric.direct(f"i_{signal}", f"{name}.{signal}", f"{inner(port)}[{bit}:{bit}]"))
    wires += [fabric.direct(f"o_{port}", inner(port), f"{name}.{port}") for port in memory.tile.outputs]
    return f'<pb_type name="{name}">{hard.block_ports(memory.tile)}{prim}<interconnect>{"".join(wires)}</interconnect></pb_type>'


def add(memory, out, arch, openfpga):
    """(arch, openfpga, bitstream settings) with the RAM added."""
    one = memory.one
    arch = g.sub_once("</tiles>", vpr_tile(memory) + "</tiles>", arch)
    arch = g.sub_once("</complexblocklist>", vpr_block(memory) + "</complexblocklist>", arch)
    arch = g.sub_once("</models>", hard.model_xml(memory.model, one.all_inputs(), one.all_outputs()) + "</models>", arch)
    arch = g.sub_once('tileable="true"', 'tileable="true" through_channel="true"', arch)
    netlist = (out / f"lattice_{memory.name}_block.v").resolve()
    netlist.write_text(hard.block_netlist(one).replace("s6_", "lattice_"))
    openfpga = hard.openfpga_arch(openfpga, [one], [netlist]).replace("s6_", "lattice_")
    return arch, openfpga, re.search(r"  <pb_type.*\n", hard.bitstream_setting([one]))[0]
