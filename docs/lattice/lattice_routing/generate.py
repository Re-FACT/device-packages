#!/usr/bin/env python3
"""Write the VPR/OpenFPGA fabric of an iCE40 or ECP5 part, logic and routing only.

Usage: generate.py <family> <OpenFPGA tree> <output directory> [--part <part> | --size <columns>x<rows>]
"database.py" prints the parts.
"""
import argparse
import re

import database
import ecp5
import fabric
import ice40

FAMILIES = {"ice40": ice40.Ice40, "ecp5": ecp5.Ecp5}


def build(family, openfpga, out, part=None, size="6x6", quiet=False):
    if part or not re.fullmatch(r"\d+x\d+", size):
        columns, rows = database.PARTS[family][1](part or size)
    else:
        columns, rows = ("L" * int(n) for n in size.split("x"))
    made = FAMILIES[family]()
    fabric.generate(made, openfpga, out, columns, rows, quiet)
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
