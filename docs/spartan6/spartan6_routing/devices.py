#!/usr/bin/env python3
"""The Spartan-6 parts as column types and rows, read from the prjcombine database.

Usage: devices.py      print every part with what the model of it holds
"""
import re
from pathlib import Path

DATABASE = Path(__file__).resolve().parent.parent / "prjcombine/spartan6.txt"
# column of the database -> column type of hard.py; the I/O columns are the ring
KINDS = {"clexm": "M", "clexl": "L", "clexm_clk": "M", "clexl_clk": "L",
         "bram": "B", "dsp": "D", "dsp_gt": "D"}
HEIGHT = 4      # rows of a block RAM or DSP site

# LUT6, block RAMs of 18 Kb and DSP48A1 of the real part (Xilinx DS160). Only the
# README of the package uses them; a part that is not here gets no comparison.
REAL = {"xc6slx4": (2400, 12, 8), "xc6slx9": (5720, 32, 16), "xc6slx16": (9112, 32, 32),
        "xc6slx25": (15032, 52, 38), "xc6slx45": (27288, 116, 58), "xc6slx75": (46648, 172, 132),
        "xc6slx100": (63288, 268, 180), "xc6slx150": (92152, 268, 180)}


class Device:
    def __init__(self, part, columns, rows):
        self.part, self.columns, self.rows = part, columns, rows
        self.package = f"s6_{part}"
        self.layout = f"{len(columns)}x{rows}"
        self.real = REAL.get(part)
        count = {kind: columns.count(kind) for kind in "MLBD"}
        self.count = count
        self.luts = (count["M"] + count["L"]) * rows * 8
        self.ram_luts = count["M"] * rows * 4
        self.flip_flops = 2 * self.luts
        self.sites = rows // HEIGHT                 # of one block RAM or DSP column
        self.brams, self.dsps = count["B"] * self.sites, count["D"] * self.sites


def body(text, header):
    """The lines between the braces of the block that starts with this line."""
    start = re.search(rf"^(\t*){re.escape(header)} \{{\n", text, re.M)
    if not start:
        raise ValueError(f"no '{header}' in {DATABASE.name}")
    return text[start.end():text.index(f"\n{start[1]}}}", start.end())]


def parts():
    return re.findall(r"^device (xc6slx\d+) \{", DATABASE.read_text(), re.M)


def device(part):
    """The Device of a part such as xc6slx25."""
    text = DATABASE.read_text()
    if part not in parts():
        raise ValueError(f"unknown part {part}: one of {', '.join(parts())}")
    chip = body(text, "chip " + re.search(r"chip (\w+);", body(text, f"device {part}"))[1])
    columns = [line.split("//")[0].strip(" \t,").split(" + ")[0]
               for line in body(chip, "columns").split("\n")]
    rows = len(re.findall(r"^\t*[\w +]+,", body(chip, "rows"), re.M))
    if columns[0] != "io" or columns[-1] != "io" or set(columns[1:-1]) - set(KINDS):
        raise ValueError(f"{part}: column types this model does not have: {sorted(set(columns) - set(KINDS))}")
    if rows % HEIGHT:
        raise ValueError(f"{part}: {rows} rows are not a multiple of {HEIGHT}")
    return Device(part, "".join(KINDS[c] for c in columns[1:-1]), rows)


if __name__ == "__main__":
    for name in parts():
        d = device(name)
        print(f"{name:10} {d.layout:>7}  LUT6 {d.luts:6} RAMB16 {d.brams:4} DSP48A1 {d.dsps:4}  "
              f"real {d.real}  {d.columns}")
