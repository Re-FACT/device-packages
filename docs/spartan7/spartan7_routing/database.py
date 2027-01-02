#!/usr/bin/env python3
"""The Spartan-7 and Artix-7 parts and their switch box, read from the prjcombine database.

Usage: database.py      print every part with what the model of it holds

A part is a row of column types over 50 rows per clock region:
  L  CLBLL, two SLICEL            B  block RAM, one RAMB36 site per 5 rows
  M  CLBLM, a SLICEM and a SLICEL D  DSP, two DSP48E1 per 5 rows
The I/O, clock management, clock spine and configuration columns are left out.

Some areas inside have no logic. The model has routing only there:
  - the configuration block covers the six CLB columns to the left of its own, in the
    region the database names (reg_cfg) and the one below
  - the PCIe block of the Artix-7 part on the same die, where the database has it (pcie2)
  - its transceivers, in their region: at the right edge (gt) they take the last block RAM
    column and all to the right of it, in the middle (mid) 19 columns from two beside the
    column with the name on
A column that is empty from top to bottom is left out.

The database does not say how far the first and the last reach. The rules are those of
the XC7S50, XC7A100T and XC7A200T in the prjxray database, and with them every die has
the CLBs, block RAMs and DSPs of its largest part (Xilinx DS180), which device() checks.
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
CFG_COLUMNS = 6             # CLB columns the configuration block covers
MID_COLUMNS = 19            # columns transceivers in the middle of the die cover

# LUT6, LUT6 usable as RAM, 36 Kb block RAMs and DSP48E1 of the real part (Xilinx DS180)
REAL = {"xc7s6": (3750, 1120, 5, 10), "xc7s15": (8000, 2400, 10, 20), "xc7s25": (14600, 5000, 45, 80),
        "xc7s50": (32600, 9600, 75, 120), "xc7s75": (48000, 13312, 90, 140), "xc7s100": (64000, 17600, 120, 160),
        "xc7a12t": (8000, 2736, 20, 40), "xc7a15t": (10400, 3200, 25, 45), "xc7a25t": (14600, 5000, 45, 80),
        "xc7a35t": (20800, 6400, 50, 90), "xc7a50t": (32600, 9600, 75, 120), "xc7a75t": (47200, 14272, 105, 180),
        "xc7a100t": (63400, 19000, 135, 240), "xc7a200t": (134600, 46200, 365, 740)}
# parts that are a larger one with less of it enabled: which part of it is not known, so the model is the whole die
SAME_DIE = {"xc7s6": "xc7s15", "xc7s75": "xc7s100", "xc7a12t": "xc7a25t", "xc7a15t": "xc7a50t",
            "xc7a35t": "xc7a50t", "xc7a75t": "xc7a100t"}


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
    """columns: a letter each. holes: areas without logic, as (first column, last column,
    first row, last row), all counted from 0."""
    def __init__(self, part, columns, rows, holes=()):
        self.part, self.columns, self.rows, self.holes = part, columns, rows, tuple(holes)
        self.family = {"s": "Spartan-7", "a": "Artix-7"}[part[3]]
        self.package = f"{part[3]}7_{part}"
        self.layout = f"{len(columns)}x{rows}"
        self.real = REAL.get(part)
        self.die = SAME_DIE.get(part, part)
        # tiles of each kind with logic in them
        self.count = {kind: columns.count(kind) * rows for kind in "MLBD"}
        for x0, x1, y0, y1 in self.holes:
            for kind in columns[x0:x1 + 1]:
                self.count[kind] -= y1 - y0 + 1
        self.luts = (self.count["M"] + self.count["L"]) * 8
        self.ram_luts = self.count["M"] * 4
        self.flip_flops = 2 * self.luts
        self.brams = self.count["B"] // HEIGHT
        self.dsps = 2 * self.count["D"] // HEIGHT


def parts():
    return re.findall(r"^device (xc7s\d+|xc7a\d+t) \{", text(), re.M)


def device(part):
    if part not in parts():
        raise ValueError(f"unknown part {part}: one of {', '.join(parts())}")
    chip = body("chip " + re.search(r"chip (\w+);", body(f"device {part}"))[1])
    columns = re.findall(r"^\t\t(\w+)(?: \+ gt)?(?:,| \{)", chip, re.M)
    with_gt = [(len(re.findall(r"^\t\t\w+(?: \+ gt)?(?:,| \{)", chip[:found.start()], re.M)), found[1])
               for found in re.finditer(r"^\t\t\w+ \+ gt \{\n(.*?)\n\t\t\}", chip, re.M | re.S)]
    rows = REGION * int(re.search(r"^\tregs (\d+);", chip, re.M)[1])
    if set(columns) - set(KINDS) - set(LEFT_OUT):
        raise ValueError(f"{part}: unknown column types {sorted(set(columns) - set(KINDS) - set(LEFT_OUT))}")

    holes = []          # with the columns of the database
    region, at = int(re.search(r"^\treg_cfg REG(\d+)", chip, re.M)[1]), columns.index("cfg")
    assert set(columns[at - CFG_COLUMNS:at]) == {"clbll"}, part
    holes.append((at - CFG_COLUMNS, at - 1, REGION * max(region - 1, 0), min(REGION * (region + 1), rows) - 1))
    for x0, x1, y0, y1 in re.findall(r"^\tpcie2 E X(\d+):X(\d+) Y(\d+):Y(\d+);", chip, re.M):
        holes.append((int(x0), int(x1) - 1, int(y0), int(y1) - 1))
    for at, inside in with_gt:
        x0, x1 = at, len(columns) - 1
        if " mid " in inside:       # they extend towards the middle of the die
            x0, x1 = (at - 2, at - 3 + MID_COLUMNS) if at < len(columns) / 2 else (at + 3 - MID_COLUMNS, at + 2)
        else:
            assert columns[at] == "bram" and "bram" not in columns[at + 1:], part
        holes += [(x0, x1, int(y), int(y) + REGION - 1) for y in re.findall(r"gt Y(\d+)", inside)]

    # leave out the columns without logic, and count again
    empty = {x for x0, x1, y0, y1 in holes if y1 - y0 + 1 == rows for x in range(x0, x1 + 1)}
    kept = [x for x, kind in enumerate(columns) if kind in KINDS and x not in empty]
    place = {x: i for i, x in enumerate(kept)}
    inside = []
    for x0, x1, y0, y1 in holes:
        xs = [place[x] for x in range(x0, x1 + 1) if x in place]
        if xs:
            assert xs == list(range(xs[0], xs[-1] + 1)) and y0 % HEIGHT == (y1 + 1) % HEIGHT == 0, (part, xs)
            inside.append((xs[0], xs[-1], y0, y1))
    found = Device(part, "".join(KINDS[columns[x]] for x in kept), rows, inside)
    assert (found.luts, found.ram_luts, found.brams, found.dsps) == REAL[found.die], (part, vars(found))
    return found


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
              f"real {d.real}  {d.columns} {d.holes}")
