#!/usr/bin/env python3
"""The configuration chain length of a part, without building it at full size.

Usage: chain_length.py <part>... --openfpga <OpenFPGA tree>

With the columns fixed, every four rows add the same bits. So this takes counter8
to a bitstream on 16, 20 and 24 rows of the part's columns, checks that the two
steps are equal, and goes on to the rows of the part. For xc6slx9 it gives the
2,577,120 bits of the full-size bitstream. Run it with the Python that has weft.
"""
import argparse
import concurrent.futures
import contextlib
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROUTING = Path(__file__).resolve().parent.parent / "spartan6_routing"
PRJCOMBINE = ROUTING.parent / "prjcombine"
sys.path.insert(0, str(ROUTING))
ROWS = (16, 20, 24)


def measure(part, rows, openfpga, int_json):
    """Bits in the bitstream of counter8 on this many rows of the part."""
    import check_references
    import devices
    import make_package
    from weft.session import Session

    short = devices.device(part)
    short = devices.Device(part, short.columns, rows)
    load = make_package.load

    def patched(name):
        module = load(name)
        if name == "devices":
            module.device = lambda _: short
        return module

    make_package.load = patched
    with tempfile.TemporaryDirectory() as work:
        with contextlib.redirect_stdout(io.StringIO()):
            package, _ = make_package.build(PRJCOMBINE / "interconnect_index.html", int_json, openfpga, work, part=part)
        check_references.write_checksums(package)
        run = Path(work) / "run"
        run.mkdir()
        os.chdir(run)
        session = Session()
        session.read_device_package(package)
        session.synthesize("counter8", [str(package / "reference/counter8.v")])
        steps = session.run_flow(bitstream=True)
        lines = Path(steps[4]["file"]).read_text().splitlines()
        bits = sum(len(line.strip()) for line in lines if line.strip() and set(line.strip()) <= set("01"))
        os.chdir("/")
    return bits


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("parts", nargs="+", metavar="part")
    parser.add_argument("--openfpga", required=True, type=Path)
    options = parser.parse_args()
    import devices

    openfpga = options.openfpga.resolve()
    with tempfile.TemporaryDirectory() as work, concurrent.futures.ProcessPoolExecutor(max_tasks_per_child=1) as pool:
        int_json = Path(work) / "int.json"
        subprocess.run([sys.executable, ROUTING / "parse_int_muxes.py", PRJCOMBINE / "interconnect_tiles-int.html",
                        int_json], check=True, stdout=subprocess.DEVNULL)
        jobs = {part: [pool.submit(measure, part, rows, openfpga, int_json) for rows in ROWS] for part in options.parts}
        for part, found in jobs.items():
            first, second, third = (job.result() for job in found)
            step = second - first
            assert third - second == step > 0, f"{part}: not linear in the rows: {first}, {second}, {third}"
            print(f"{part}: {first + step * (devices.device(part).rows - ROWS[0]) // 4} bits, {step} for every 4 rows",
                  flush=True)


if __name__ == "__main__":
    main()
