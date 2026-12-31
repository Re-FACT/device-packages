#!/usr/bin/env python3
"""Write the datasheet of a part: Xilinx/Spartan7/s7_<part>/docs with the markdown, figures and PDF.

Usage: CHROME=<chrome or chrome-headless-shell> datasheet.py <part>...

The text is datasheet.md, with the figures of database.py and of FACTS below in
it. A new part needs an entry in FACTS. Run "new_device.py <part> --no-build"
afterwards: it lists the files in the manifest and the README and writes the
checksums. Needs Python-Markdown, Graphviz and Chrome.
"""
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


database = load(HERE.parent / "spartan7_routing/database.py", "s7_database")
figures = load(HERE / "figures.py", "s7_figures")
build_pdf = load(HERE.parents[1] / "spartan6/datasheet/build_pdf.py", "build_pdf")

RECORDED = "all complete; results recorded in `reference/expected.json`"
NOT_RUN = "**not run**"
# chain: bits, from chain_length.py. io, cmt: the real part, from DS180.
# references: the result of the 36 netlists at full size.
FACTS = {
    "xc7s15": dict(date="2026-12-31", chain=3224622, io=100, cmt=2, references=RECORDED),
    "xc7s25": dict(date="2026-12-31", chain=6466499, io=150, cmt=3, references=RECORDED),
    "xc7s50": dict(date="2026-12-31", chain=14048385, io=250, cmt=5, references=NOT_RUN),
    "xc7s100": dict(date="2026-12-31", chain=25986360, io=400, cmt=8, references=NOT_RUN),
}
TABLE_COLUMNS = 19      # of the floorplan table before it goes on in another


def column_table(columns):
    tables = []
    for first in range(0, len(columns), TABLE_COLUMNS):
        part = columns[first:first + TABLE_COLUMNS]
        xs = range(first + 2, first + 2 + len(part))
        tables.append(f"| Column x | {' | '.join(map(str, xs))} |\n|{'---|' * (len(part) + 1)}\n"
                      f"| Type | {' | '.join(part)} |")
    return "\n\n".join(tables)


def places(columns, kind):
    xs = [f"x = {x}" for x, found in enumerate(columns, 2) if found == kind]
    return "column " + xs[0] if len(xs) == 1 else f"columns {', '.join(xs[:-1])} and {xs[-1]}"


def hole_table(d):
    if not d.holes:
        return ("The configuration block of the part covers six CLBLL columns from top to bottom. The model leaves "
                "these\ncolumns out, so wires cross their place as if it had no width.")
    text = ("Some areas have no logic in the part. The model has routing only there, which the figure shows hatched:\n\n"
            "| Columns x | Rows y | What the die has there |\n|---|---|---|\n")
    for x0, x1, y0, y1 in d.holes:
        what = ("transceivers of the Artix-7 part on the same die" if x1 == len(d.columns) - 1 else
                "configuration block" if set(d.columns[x0:x1 + 1]) == {"L"} else
                "PCIe block of the Artix-7 part on the same die")
        text += f"| {x0 + 2} to {x1 + 2} | {y0 + 2} to {y1 + 2} | {what} |\n"
    return text + ("\nThe database does not give the extent of the configuration block and the transceivers. It was worked "
                   "out from\nlarger dies in the prjxray database, and it gives the resource counts of the real part.")


def text(d):
    fact = FACTS[d.part]
    luts, ram_luts, brams, dsps = d.real
    tiles = 2 * (len(d.columns) + d.rows)
    clbs, pads = d.luts // 8, 8 * tiles
    bits = {"B_LUT": d.luts * 64, "B_FF": d.flip_flops * 8, "B_RAM": d.ram_luts * 8,
            "PLAIN_LUTS": d.luts - d.ram_luts, "B_BRAM": d.brams * 79, "B_DSP": d.dsps * 139, "PADS": pads}
    assert fact["chain"] > sum(bits.values()), f"{d.part}: chain length"
    values = {
        **bits, "PACKAGE": d.package, "PART": d.part.upper(), "DATE": fact["date"],
        "CLBS": clbs, "REAL_CLBS": luts // 8, "CLBLL": d.count["L"], "CLBLM": d.count["M"],
        "SLICES": f"{d.count['M']:,} / {2 * d.count['L'] + d.count['M']:,}",
        "REAL_SLICES": f"{ram_luts // 4:,} / {(luts - ram_luts) // 4:,}",
        "LUTS": d.luts, "REAL_LUTS": luts, "FFS": d.flip_flops, "REAL_FFS": 2 * luts,
        "RAM_LUTS": d.ram_luts, "REAL_RAM_LUTS": ram_luts, "LUTRAM_KB": d.ram_luts // 16,
        "BRAMS": d.brams, "BRAM_KB": d.brams * 36, "RAMB18S": 2 * d.brams, "REAL_BRAMS": brams,
        "DSPS": d.dsps, "REAL_DSPS": dsps, "REAL_IO": fact["io"], "REAL_CMT": fact["cmt"], "IO_TILES": tiles,
        "NCOLUMNS": len(d.columns), "ROWS": d.rows, "WIDTH": len(d.columns) + 4, "HEIGHT": d.rows + 4,
        "LAST_SITE": d.rows // 5 - 1, "COLUMN_TABLE": column_table(d.columns), "HOLES": hole_table(d),
        "LONG_CARRY": 4 * d.count["L"],
        "BRAM_X": places(d.columns, "B"), "DSP_X": places(d.columns, "D"),
        "CHAIN": fact["chain"], "CHAIN_KB": round(fact["chain"] / 8192), "B_REST": fact["chain"] - sum(bits.values()),
        "REFERENCES": fact["references"],
    }
    return re.sub(r"@([A-Z0-9_]+)@", lambda word: f"{values[word[1]]:,}" if isinstance(values[word[1]], int)
                  else values[word[1]], (HERE / "datasheet.md").read_text())


def main():
    parts = sys.argv[1:]
    if not parts or parts[0].startswith("-"):
        sys.exit(__doc__)
    missing = [part for part in parts if part not in FACTS]
    if missing:
        sys.exit(f"no entry in FACTS for {', '.join(missing)}")
    for part in parts:
        device = database.device(part)
        docs = HERE.parents[2] / "Xilinx/Spartan7" / device.package / "docs"
        (docs / "figures").mkdir(parents=True, exist_ok=True)
        (docs / f"{device.package}-datasheet.md").write_text(text(device))
        figures.write(docs / "figures", device)
        build_pdf.build(docs, device.package)


if __name__ == "__main__":
    main()
