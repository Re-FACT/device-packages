"""The parts and switch boxes of iCE40 and ECP5, from the prjcombine databases."""
import functools
import gzip
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2]
FILES = {"ice40": DOCS / "ice40/prjcombine/siliconblue.txt.gz", "ecp5": DOCS / "ecp5/prjcombine/ecp5.txt.gz"}

# part -> (device of the database, LUT4, block RAMs, DSP blocks) of the real part. The block
# RAMs of ECP5 were compared with the tile grids of prjtrellis-db, the DSP blocks with nothing
ICE40 = {"lp384": ("iCE40LP384", 384, 0, 0), "hx1k": ("iCE40HX1K", 1280, 16, 0),
         "hx8k": ("iCE40HX8K", 7680, 32, 0), "up5k": ("iCE40UP5K", 5280, 30, 8)}
ECP5 = {"25f": ("LFE5U-25F", 24288, 56, 28), "45f": ("LFE5U-45F", 43848, 108, 72),
        "85f": ("LFE5U-85F", 83640, 208, 156)}


@functools.lru_cache
def text(family):
    return gzip.decompress(FILES[family].read_bytes()).decode()


def body(header, inside):
    start = re.search(rf"^(\t*){re.escape(header)} \{{\n", inside, re.M)
    if not start:
        raise ValueError(f"no '{header}'")
    return inside[start.end():inside.index(f"\n{start[1]}}}", start.end())]


def chip(family, device):
    return body("chip " + re.search(r"chip (\w+);", body(f"device {device}", text(family)))[1], text(family))


def ice40(part):
    """(columns, rows) inside the I/O ring: L logic, B block RAM, D DSP and the like."""
    device, luts, _, _ = ICE40[part]
    inside = chip("ice40", device)
    width, height = (int(re.search(rf"^\t{what} (\d+);", inside, re.M)[1]) for what in ("columns", "rows"))
    rams = re.search(r"^\tcols_bram (.*);", inside, re.M)
    rams = [int(x) for x in re.findall(r"X(\d+)", rams[1])] if rams else []
    dsp = "rows_mac16" in inside        # UltraPlus: the outer columns hold DSP, SPRAM and hard IP
    kinds = ["B" if x in rams else "D" if dsp and x in (0, width - 1) else "L" for x in range(width)]
    columns = "".join(kinds if dsp else kinds[1:-1])
    rows = "L" * (height - 2)
    found = 8 * columns.count("L") * len(rows)
    assert found == luts, (part, found, luts)
    return columns, rows


def ecp5(part):
    """(columns, rows): the block RAM (B) and DSP (D) blocks lie in rows."""
    device, luts, _, _ = ECP5[part]
    inside = chip("ecp5", device)
    columns = re.findall(r"^\t\t(\w+)", body("columns", inside), re.M)[1:-1]       # I/O at both ends
    kinds = {"plc": "L", "ebr": "B", "dsp": "D"}
    rows = [kinds[k] for k in re.findall(r"^\t\t(\w+)", body("rows", inside), re.M)[1:-1]]
    found = 8 * len(columns) * rows.count("L")
    assert found == luts, (part, found, luts)
    return "L" * len(columns), "".join(rows)


def sites(family, columns, rows, clock=None):
    """(column, row) of the first tile of every block RAM tile, from 0 inside the I/O ring.

    The prjcombine file has the rows of the ECP5 blocks but not their columns. In the tile
    grids of prjtrellis-db they are nine tiles wide from the third column on, without a gap
    but for the two columns at the clock column (clock)."""
    if family == "ice40":
        return [(x, y) for x, kind in enumerate(columns) if kind == "B" for y in range(0, len(rows) - 1, 2)]
    starts, x = [], 2
    while x + 9 <= len(columns):
        if clock is not None and x <= clock < x + 9:
            x = clock + 1
            continue
        starts.append(x)
        x += 9
    return [(x, y) for y, kind in enumerate(rows) if kind == "B" for x in starts]


def part(family, name):
    """(columns, rows, block RAM sites) of a part."""
    device, _, rams, _ = PARTS[family][0][name]
    columns, rows = PARTS[family][1](name)
    clock = family == "ecp5" and int(re.search(r"^\tcol_clk X(\d+);", chip(family, device), re.M)[1]) - 1
    found = sites(family, columns, rows, clock or None)
    assert len(found) * (4 if family == "ecp5" else 1) == rams, (name, len(found), rams)
    return columns, rows, found


PARTS = {"ice40": (ICE40, ice40), "ecp5": (ECP5, ecp5)}

if __name__ == "__main__":
    for family, (parts, _) in PARTS.items():
        for name, (device, luts, rams, _) in parts.items():
            columns, rows, _ = part(family, name)
            print(f"{device:12} {len(columns)} x {len(rows)}, {luts} LUT4 and {rams} block RAMs as in the part; columns {columns} rows {rows}")
