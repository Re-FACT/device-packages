#!/usr/bin/env python3
"""Write the VPR/OpenFPGA fabric of an iCE40 or ECP5 part: logic, block RAM and routing.

Usage: generate.py <family> <OpenFPGA tree> <output directory> [--part <part> | --size <columns>x<rows>]
A number of columns or rows is that many of logic; a word has a letter for each: L logic,
B block RAM (columns on iCE40, rows on ECP5), D routing only.
"database.py" prints the parts.
"""
import argparse

import database
import ecp5
import fabric
import ice40

FAMILIES = {"ice40": ice40.Ice40, "ecp5": ecp5.Ecp5}


def build(family, openfpga, out, part=None, size="6x6", quiet=False):
    part = part or (size if size in database.PARTS[family][0] else None)
    if part:
        columns, rows, sites = database.part(family, part)
    else:
        columns, rows = ("L" * int(n) if n.isdigit() else n for n in size.split("x"))
        sites = database.sites(family, columns, rows)
    made = FAMILIES[family](*(["BRAM_P08"] if part in ("hx8k", "up5k") else []))
    fabric.generate(made, openfpga, out, columns, rows, sites, quiet)
    return made


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("family", choices=FAMILIES)
    parser.add_argument("openfpga")
    parser.add_argument("out")
    parser.add_argument("--part")
    parser.add_argument("--size", default="6x6")
    options = parser.parse_args()
    build(options.family, options.openfpga, options.out, options.part, options.size)
