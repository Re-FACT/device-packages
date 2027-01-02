#!/usr/bin/env python3
"""Make the package of a Spartan-7 or Artix-7 part, or make it again, in one step.

Usage: new_device.py <part>... --openfpga <OpenFPGA tree>
                     [--out <directory>]     Xilinx/Spartan7 or Xilinx/Artix7 by default
                     [--no-build]            leave out step 3
                     [--references]          step 4 too
                     [--jobs <n>]            netlists at once in step 4, by default 8

  1. build <out>/s7_<part>, or a7_<part>, with the columns, rows and areas without logic that
     database.py finds for the part
  2. write its checksums and run "weft package check"
  3. take its reference design, counter8, to a bitstream and record the result
     in the manifest
  4. do the same with every netlist in reference/, into reference/expected.json

"database.py" prints the parts. Steps 2 to 4 import weft, so run this with the
Python that has it. Results recorded before are replaced; what differs is printed.
"""
import argparse
import sys
from pathlib import Path

import make_package

HERE = Path(__file__).resolve().parent
steps = make_package.new_device     # those of the Spartan-6 parts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("parts", nargs="+", metavar="part")
    parser.add_argument("--openfpga", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--no-build", action="store_true")
    parser.add_argument("--references", action="store_true")
    parser.add_argument("--jobs", type=int, default=8)
    options = parser.parse_args()
    try:
        found = [make_package.s7.database.device(part) for part in options.parts]     # before anything is written
    except ValueError as error:
        parser.error(str(error))
    for device in found:
        print(f"{device.package}: {device.layout}, {device.luts} LUT6, {device.brams} RAMB36, {device.dsps} DSP48E1", flush=True)
        out = options.out or HERE.parents[2] / "Xilinx" / device.family.replace("-", "")
        package = make_package.build(device.part, options.openfpga, out)
        steps.check(package)
        if not options.no_build:
            steps.record(package)
            steps.check(package)
        if options.references:
            if steps.check_references.main(["package", str(package), "--record", "--jobs", str(options.jobs)]):
                return 1
            make_package.build(device.part, options.openfpga, out)     # its README says whether the results are there
            steps.check(package)
    return 0


if __name__ == "__main__":
    sys.exit(main())
