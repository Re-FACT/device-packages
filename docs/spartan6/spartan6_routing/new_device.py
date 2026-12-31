#!/usr/bin/env python3
"""Make the package of a Spartan-6 part, or make it again, in one step.

Usage: new_device.py <part>... --openfpga <OpenFPGA tree>
                     [--out <directory>]     Xilinx/Spartan6 by default
                     [--no-build]            leave out step 3
                     [--references]          step 4 too
                     [--jobs <n>]            netlists at once in step 4, by default 8

  1. build <out>/s6_<part> with the columns and rows the database gives the part
  2. write its checksums and run "weft package check"
  3. take its reference design, counter8, to a bitstream and record the result
     in the manifest
  4. do the same with every netlist in reference/, into reference/expected.json

"devices.py" prints the parts. Steps 2 to 4 import weft, so run this with the
Python that has it. A build takes from 5 minutes and 1 GB (xc6slx9) to an hour and
8 GB (xc6slx100), and step 4 is 31 of them. Results recorded before are replaced; what differs is printed.
"""
import argparse
import contextlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import check_references
import devices
import make_package

HERE = Path(__file__).resolve().parent
PRJCOMBINE = HERE.parent / "prjcombine"


def check(package):
    check_references.write_checksums(package)
    subprocess.run([sys.executable, "-m", "weft", "package", "check", str(package)], check=True)


def record(package):
    """Run counter8 and write its result into the manifest."""
    from weft.package import compare, observe

    found = observe(package)
    path = package / "device_package.json"
    manifest = json.loads(path.read_text())
    before = manifest["reference"].get("expected")
    for line in compare(before, found) if before else []:
        if not line.startswith("ok"):
            print(f"  changed: {line}")
    manifest["reference"]["expected"] = found
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"  counter8: {found['fmax_mhz']} MHz, wirelength {found['wirelength']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("parts", nargs="+", metavar="part")
    parser.add_argument("--openfpga", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=HERE.parents[2] / "Xilinx/Spartan6")
    parser.add_argument("--no-build", action="store_true")
    parser.add_argument("--references", action="store_true")
    parser.add_argument("--jobs", type=int, default=8)
    options = parser.parse_args()
    try:
        found = [devices.device(part) for part in options.parts]     # before anything is written
    except ValueError as error:
        parser.error(str(error))

    with tempfile.TemporaryDirectory() as work:
        int_json = Path(work) / "int.json"
        subprocess.run([sys.executable, HERE / "parse_int_muxes.py", PRJCOMBINE / "interconnect_tiles-int.html",
                        int_json], check=True, stdout=subprocess.DEVNULL)
        for device in found:
            print(f"{device.package}: {device.layout}, {device.luts} LUT6, {device.brams} RAMB16, "
                  f"{device.dsps} DSP48A1", flush=True)

            def build():
                with contextlib.redirect_stdout(io.StringIO()):     # the routing statistics, alike for all parts
                    return make_package.build(PRJCOMBINE / "interconnect_index.html", int_json,
                                              options.openfpga, options.out, part=device.part)[0]

            package = build()
            check(package)
            if not options.no_build:
                record(package)
                check(package)
            if options.references:
                if check_references.main(["package", str(package), "--record", "--jobs", str(options.jobs)]):
                    return 1
                build()     # its README says whether the results are there
                check(package)
    return 0


if __name__ == "__main__":
    sys.exit(main())
