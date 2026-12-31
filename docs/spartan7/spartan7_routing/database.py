#!/usr/bin/env python3
"""The Spartan-7 parts and their switch box, read from the prjcombine database.

Usage: database.py      print every part with what the model of it holds

A part is a row of column types over 50 rows per clock region:
  L  CLBLL, two SLICEL            B  block RAM, one RAMB36 site per 5 rows
  M  CLBLM, a SLICEM and a SLICEL D  DSP, two DSP48E1 per 5 rows
The I/O, clock management, clock spine and configuration columns are left out.
The configuration block takes up more than its own column: no logic exists in
the CLB columns next to it, in the regions it covers. In a part of one region those
columns are empty from top to bottom, so they are left out too.
"""
import functools
import gzip
import re
from pathlib import Path

DATABASE = Path(__file__).resolve().parent.parent / "prjcombine/virtex7.txt.gz"
KINDS = {"clbll": "L", "clblm": "M", "bram": "B", "dsp": "D"}
LEFT_OUT = ("io", "cmt", "clk", "cfg")
REGION = 50     # rows of a clock region
HEIGHT = 5      # rows of a block RAM or DSP site
# CLB columns to the left of the configuration column that its block covers. The
# database does not say so; this gives the CLB count of the real part.
HOLE = {"xc7s15": 6}

# LUT6, LUT6 usable as RAM, 36 Kb block RAMs and DSP48E1 of the real part (Xilinx DS180)
REAL = {"xc7s15": (8000, 2400, 10, 20)}


@functools.lru_cache
def text():
    return gzip.decompress(DATABASE.read_bytes()).decode()


def body(header, inside=None):
    """The lines between the braces of the block that starts with this line."""
    inside = text() if inside is None else inside
    start = re.search(rf"^(\t*){re.escape(header)} \{{\n", inside, re.M)
    if not start:
        raise ValueError(f"no '{header}' in {DATABASE.name}")
    return inside[start.end():inside.index(f"\n{start[1]}}}", start.end())]


# ---------------------------------------------------------------------------
# parts

class Device:
    def __init__(self, part, columns, rows):
        self.part, self.columns, self.rows = part, columns, rows
        self.package = f"s7_{part}"
        self.layout = f"{len(columns)}x{rows}"
        self.real = REAL.get(part)
        self.count = {kind: columns.count(kind) for kind in "MLBD"}
        self.luts = (self.count["M"] + self.count["L"]) * rows * 8
        self.ram_luts = self.count["M"] * rows * 4
        self.flip_flops = 2 * self.luts
        self.brams = self.count["B"] * rows // HEIGHT
        self.dsps = 2 * self.count["D"] * rows // HEIGHT


def parts():
    return re.findall(r"^device (xc7s\d+) \{", text(), re.M)


def device(part):
    if part not in parts():
        raise ValueError(f"unknown part {part}: one of {', '.join(parts())}")
    if part not in HOLE:
        raise ValueError(f"{part}: the area of its configuration block is not worked out yet; done: {', '.join(HOLE)}")
    chip = body("chip " + re.search(r"chip (\w+);", body(f"device {part}"))[1])
    columns = re.findall(r"^\t\t(\w+)(?:,| \{)", chip, re.M)
    rows = REGION * int(re.search(r"^\tregs (\d+);", chip, re.M)[1])
    if set(columns) - set(KINDS) - set(LEFT_OUT):
        raise ValueError(f"{part}: unknown column types {sorted(set(columns) - set(KINDS) - set(LEFT_OUT))}")
    at = columns.index("cfg")
    hole = columns[at - HOLE[part]:at]
    assert rows == REGION and set(hole) == {"clbll"}, (part, rows, hole)
    columns = columns[:at - HOLE[part]] + columns[at:]
    return Device(part, "".join(KINDS[c] for c in columns if c in KINDS), rows)


# ---------------------------------------------------------------------------
# the switch box of one INT tile

def muxes():
    """{wire: [sources]} of every programmable mux."""
    found = {}
    for name, inside in re.findall(r"^\t+mux (\S+) @.*? \{\n(.*?)\n\t+\}$", body("switchbox INT", body("tile_class INT")),
                                   re.M | re.S):
        found[name] = [line.split("=")[0].strip() for line in inside.split("\n") if not line.strip().startswith("off")]
    return found


def buffers():
    """{wire: the wire it follows} of the fixed buffers."""
    return dict(re.findall(r"^\t+permabuf (\S+) = (\S+);$", body("switchbox INT", body("tile_class INT")), re.M))


def steps(wire):
    """The headings a wire such as HEX_NE takes, a tile each, from its mux to its end."""
    back = {"N": "S", "S": "N", "E": "W", "W": "E"}
    found = []
    while True:
        branch = re.search(rf"^\twire {wire}{len(found) + 1}\[0\]: branch (\w);", text(), re.M)
        if not branch:
            return "".join(found)
        found.append(back[branch[1]])       # "branch S": it comes in from the tile below


def pins(tile, bel):
    """{pin: wire} of a slice, the wires as muxes() names them."""
    return {name: wire for name, wire in
            re.findall(r"^\t+(?:input|output) (\S+) = \^?([A-Z_]+\[\d+\])", body(f"bel {bel}", body(f"tile_class {tile}")), re.M)}


if __name__ == "__main__":
    for name in parts():
        try:
            d = device(name)
        except (ValueError, AssertionError) as error:
            print(f"{name:10} {error}")
            continue
        print(f"{name:10} {d.layout:>7}  LUT6 {d.luts:6} ({d.ram_luts} RAM) RAMB36 {d.brams:4} DSP48E1 {d.dsps:4}  "
              f"real {d.real}  {d.columns}")
