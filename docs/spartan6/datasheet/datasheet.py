#!/usr/bin/env python3
"""Write the datasheet of a part: Xilinx/Spartan6/s6_<part>/docs with the markdown, figures and PDF.

Usage: CHROME=<chrome or chrome-headless-shell> datasheet.py <part>...

The text is datasheet.md, with the figures of devices.py and of FACTS below in
it. A new part needs an entry in FACTS. Run "new_device.py <part> --no-build"
afterwards: it lists the files in the manifest and the README and writes the
checksums. Needs Python-Markdown, Graphviz and Chrome.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "spartan6_routing"))
import build_pdf
import devices
import figures

RECORDED = "all complete; results recorded in `reference/expected.json`"
NOT_RUN = "**not run**"
# chain: bits, from chain_length.py. slices, io, cmt: the real part, from DS160.
# references: the result of the 31 netlists at full size.
FACTS = {
    "xc6slx9": dict(date="2026-12-29", chain=2577120, slices="360 / 355 / 715", io=200, cmt=2,
                    counter="reproduces the recorded bitstream and results",
                    references="reproduce the recorded results and bitstreams"),
    "xc6slx25": dict(date="2026-12-29", chain=6921738, slices="3,758 in all", io=266, cmt=2, references=RECORDED),
    "xc6slx45": dict(date="2026-12-29", chain=12317878, slices="1,602 / 1,809 / 3,411", io=358, cmt=4, references=NOT_RUN),
    "xc6slx75": dict(date="2026-12-29", chain=20918508, slices="11,662 in all", io=408, cmt=6, references=NOT_RUN),
    "xc6slx100": dict(date="2026-12-29", chain=27769088, slices="15,822 in all", io=480, cmt=6, references=NOT_RUN),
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
    return xs[0] if len(xs) == 1 else f"{', '.join(xs[:-1])} and {xs[-1]}"


def text(d):
    fact, first = FACTS[d.part], d.part == "xc6slx9"
    luts, brams, dsps = d.real
    tiles = 2 * (len(d.columns) + d.rows)
    clbs, pads = d.luts // 8, 8 * tiles
    bits = {"B_LUT": d.luts * 64, "B_FF": d.flip_flops * 7, "B_RAM": d.ram_luts * 8,
            "PLAIN_LUTS": d.luts - d.ram_luts, "B_BRAM": d.brams * 37, "B_DSP": d.dsps * 13, "PADS": pads}
    full_size = ("| Reference design `counter8` through synthesis, place, route and bitstream | full size | "
                 f"{fact.get('counter', 'completes; result recorded in `device_package.json`')} |\n"
                 f"| 31 reference netlists through place, route and bitstream | full size | {fact['references']} |\n")
    if not first:
        full_size += ("| A Verilog design with 24 DSP48A1 and 40 block RAMs, more than an `s6_xc6slx9` holds, to a "
                      "bitstream | full size | completes |\n")
    values = {
        **bits, "PACKAGE": d.package, "PART": d.part.upper(), "DATE": fact["date"],
        "CLBS": clbs, "REAL_CLBS": luts // 8, "CLB_COLUMNS": d.count["M"] + d.count["L"],
        "SLICES": f"{d.count['M'] * d.rows:,} / {d.count['L'] * d.rows:,} / {clbs:,}", "REAL_SLICES": fact["slices"],
        "LUTS": d.luts, "REAL_LUTS": luts, "FFS": d.flip_flops, "REAL_FFS": 2 * luts,
        "RAM_LUTS": d.ram_luts, "LUTRAM_KB": d.ram_luts // 16,
        "BRAMS": d.brams, "BRAM_KB": d.brams * 18, "RAMB8S": 2 * d.brams, "REAL_BRAMS": brams,
        "DSPS": d.dsps, "REAL_DSPS": dsps, "REAL_IO": fact["io"], "REAL_CMT": fact["cmt"], "IO_TILES": tiles,
        "FIT": "" if (brams, dsps) == (d.brams, d.dsps) else
               "A design that fits this model may not fit the real part, which has fewer sites of every kind.\n\n",
        "NCOLUMNS": len(d.columns), "ROWS": d.rows, "WIDTH": len(d.columns) + 4, "HEIGHT": d.rows + 4,
        "SITES": d.sites, "LAST_SITE": d.sites - 1, "COLUMN_TABLE": column_table(d.columns),
        "BRAM_X": places(d.columns, "B"),
        "DSP_X": ("column " if d.count["D"] == 1 else "columns ") + places(d.columns, "D"),
        "CHAIN": fact["chain"], "CHAIN_KB": round(fact["chain"] / 8192),
        "B_REST": fact["chain"] - sum(bits.values()),
        "CHAIN_SOURCE": "The length is measured from the bitstream of the reference design." if first else
                        "The length is calculated from bitstreams of 16, 20 and 24 rows of these columns, as every four "
                        "rows add\nthe same number of bits. For the `s6_xc6slx9` this gives the length of its full-size "
                        "bitstream.",
        "FULL_SIZE": full_size,
        "TILES_NOTE": "" if first else
                      "\n\nThe small array has the tiles and routing of this part, but not its column order. The "
                      "simulations were run\nonce for all the `s6_xc6slx*` packages, which have these in common.",
        "SIZES": f"{clbs:,} CLBs instead of {luts // 8:,}" + ("" if first else
                 f", {d.brams} block RAMs instead of {brams}, {d.dsps} DSP48A1 instead of {dsps}"),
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
        device = devices.device(part)
        docs = HERE.parents[2] / "Xilinx/Spartan6" / device.package / "docs"
        (docs / "figures").mkdir(parents=True, exist_ok=True)
        (docs / f"{device.package}-datasheet.md").write_text(text(device))
        figures.write(docs / "figures", device.columns, device.rows)
        build_pdf.build(docs, device.package)


if __name__ == "__main__":
    main()
