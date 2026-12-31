#!/usr/bin/env python3
"""Print the configuration chain length of each part, from the bitstream of counter8 at full size.

Usage: chain_length.py <part>...

Reads the packages in Xilinx/Spartan7. Run it with the Python that has weft. A large
part takes as long as the build step of new_device.py.
"""
import concurrent.futures
import contextlib
import io
import os
import sys
import tempfile
from pathlib import Path

PACKAGES = Path(__file__).resolve().parents[3] / "Xilinx/Spartan7"


def measure(part):
    from weft.session import Session

    package = PACKAGES / f"s7_{part}"
    with tempfile.TemporaryDirectory() as work:
        os.chdir(work)
        with contextlib.redirect_stdout(io.StringIO()):
            session = Session()
            session.read_device_package(package)
            session.synthesize("counter8", [str(package / "reference/counter8.v")])
            steps = session.run_flow(bitstream=True)
        lines = (line.strip() for line in Path(steps[4]["file"]).read_text().splitlines())
        bits = sum(len(line) for line in lines if line and set(line) <= set("01"))
        os.chdir("/")
    return bits


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    with concurrent.futures.ProcessPoolExecutor(max_tasks_per_child=1) as pool:
        for name, length in zip(sys.argv[1:], pool.map(measure, sys.argv[1:])):
            print(f"{name}: {length} bits", flush=True)
