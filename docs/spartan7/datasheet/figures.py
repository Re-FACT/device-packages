#!/usr/bin/env python3
"""The figures of a Spartan-7 datasheet (needs Graphviz). datasheet.py calls it.
The drawing functions are those of the Spartan-6 datasheets."""
import importlib.util
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("s6_figures", HERE.parents[1] / "spartan6/datasheet/figures.py")
s6 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s6)
rect, text = s6.rect, s6.text

FILL = {**s6.FILL, "hole": "#ffffff"}
SITE = 5        # rows of a block RAM or DSP site


def floorplan(columns, rows, holes):
    cw, ch, left, top = 18, 384 / rows, 48, 30
    last = len(columns) + 2
    bottom = top + (rows + 2) * ch
    body = (f'<defs>{s6.grid("tile", ch, 0.15)}{s6.grid("site", SITE * ch, 0.6)}'
            '<pattern id="none" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            '<path d="M0 0V6" stroke="#999" stroke-width="1"/></pattern></defs>')
    for x in range(1, last + 1):
        px = left + (x - 1) * cw
        body += text(px + cw / 2, top - 8, x, size=10)
        if x in (1, last):
            body += rect(px, top + ch, cw - 3, rows * ch, FILL["IO"])
            pattern, shift = "tile", ""
        else:
            kind = columns[x - 2]
            body += rect(px, top, cw - 3, ch, FILL["IO"]) + rect(px, bottom - ch, cw - 3, ch, FILL["IO"])
            body += text(px + (cw - 3) / 2, bottom + 14, kind, weight="bold")
            body += rect(px, top + ch, cw - 3, rows * ch, FILL[kind])
            pattern = "site" if kind in "BD" else "tile"
            shift = f' transform="translate(0 {ch})"'      # the pattern starts at y = 30, the rows one further down
        y = top if shift else top + ch
        body += f'<rect x="{px}" y="{y}" width="{cw - 3}" height="{rows * ch}" fill="url(#{pattern})"{shift}/>'
    for x0, x1, y0, y1 in holes:        # row 0 is the lowest
        px, py = left + (x0 + 1) * cw, top + (rows - y1) * ch
        size = f'x="{px}" y="{py}" width="{(x1 - x0 + 1) * cw - 3}" height="{(y1 - y0 + 1) * ch}"'
        body += f'<rect {size} fill="white"/><rect {size} fill="url(#none)" stroke="#555" stroke-width="0.6"/>'
    body += text(left - 8, top + ch + 6, f"y={rows + 1}", "end", 10) + text(left - 8, bottom - ch, "y=2", "end", 10)
    legend = [("M", "CLBLM: SLICEM + SLICEL"), ("L", "CLBLL: two SLICEL"), ("B", "block RAM, 5 rows"),
              ("D", "two DSP48E1, 5 rows"), ("IO", "I/O, 8 pads")] + ([("hole", "routing only")] if holes else [])
    per_row = 6 if (last * cw + left) > 900 else 3
    lines = -(-len(legend) // per_row)
    for i, (key, label) in enumerate(legend):
        px, py = left + 180 * (i % per_row), bottom + 28 + 22 * (i // per_row)
        body += rect(px, py, 14, 14, FILL[key]) + text(px + 19, py + 11, label, "start", 11)
        if key == "hole":
            body += f'<rect x="{px}" y="{py}" width="14" height="14" fill="url(#none)"/>'
    return s6.svg(left + max(last * cw, per_row * 180) + 10, round(bottom + 34 + 22 * lines), body)


def wires():
    """Every wire shape, drawn from the driving switch box."""
    cell, high, body, px = 26, 6, "", 16
    panels = [("Single (L1)", [(0, 1)], [(1, 0)]),
              ("Double (L2)", [(0, 2)], [(2, 0)]),
              ("Quad (L4)", None, [(4, 0)]),
              ("Hex (L6)", [(0, 6)], None),
              ("Diagonal double (L1+L1)", [(0, 1), (1, 1)], None),
              ("Diagonal hex (L1+L4+L1)", [(1, 0), (1, 4), (2, 4)], None)]
    oy = 44 + high * cell
    for title, north, east in panels:
        span = 4 if title.startswith("Quad") else 2
        width = max((span + 1) * cell, 150)
        ox = px + 14
        for gx in range(span + 1):
            for gy in range(high + 1):
                body += f'<circle cx="{ox + gx * cell}" cy="{oy - gy * cell}" r="2" fill="#bbb"/>'
        for path, color in ((north, "#1f5fa8"), (east, "#b35c00")):
            if path:
                points = " ".join(f"{ox + x * cell},{oy - y * cell}" for x, y in [(0, 0)] + path)
                body += f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5"/>'
                x, y = path[-1]
                body += (f'<circle cx="{ox + x * cell}" cy="{oy - y * cell}" r="4.5" fill="white" stroke="{color}" '
                         'stroke-width="2"/>')
        body += rect(ox - 6, oy - 6, 12, 12, "#222", "none") + text(px, oy + 30, title, "start", 11)
        px += width + 6
    body += text(16, 18, "Square: driving switch box. Circle: the end, the only place where the wire is heard. Blue: north "
                         "(or north-east). Orange: east. The other directions mirror these.", "start", 11)
    return s6.svg(px + 8, oy + 46, body)


TILE = s6.DOT_HEAD + r'''
rankdir=LR; nodesep=0.35; ranksep=0.9;
wires [label="Incoming wires\nL1, L2, L4, L6"];
below [label="COUT0, COUT1 of\nthe CLB below", fillcolor=white];
imux [label="Block input muxes\nof the switch box\nand the cluster"];
s0 [label="SLICE 0: SLICEM or SLICEL\n4 LUT6, 8 FF, carry, F7/F8", fillcolor="#bcd9f5"];
s1 [label="SLICE 1: SLICEL\n4 LUT6, 8 FF, carry, F7/F8", fillcolor="#dcecfb"];
route [label="96 routing muxes\n1,812 inputs"];
above [label="CIN0, CIN1 of\nthe CLB above", fillcolor=white];
out [label="Outgoing wires\nL1, L2, L4, L6"];
{ rank=same; wires; below; }
wires -> imux; imux -> s0; imux -> s1;
below -> s0 [constraint=false]; below -> s1 [constraint=false];
s0 -> route [label="12"]; s1 -> route [label="12"];
wires -> route [constraint=false];
s0 -> imux [style=dashed, constraint=false, label="feedback"]; s1 -> imux [style=dashed, constraint=false];
s0 -> above; s1 -> above; route -> out;
}
'''

DSP = s6.DOT_HEAD + r'''
rankdir=LR;
a [label="A[29:0] / ACIN"]; d [label="D[24:0]"]; b [label="B[17:0] / BCIN"]; c [label="C[47:0]"]; pcin [label="PCIN[47:0]"];
pre [label="pre-adder\nD ± A[24:0]", shape=invtrapezium, orientation=90];
mul [label="25 x 18\nsigned multiply", fillcolor="#cbe8c4"];
x [label="X mux\n0, M, P, A:B"]; y [label="Y mux\n0, M, ones, C"]; z [label="Z mux\n0, PCIN, P, C,\nPCIN or P >> 17"];
alu [label="48-bit ALU\nZ ± (X + Y + CIN), logic,\n2 x 24 or 4 x 12", fillcolor="#cbe8c4"];
pat [label="pattern detector"];
p [label="P[47:0], PCOUT\nCARRYOUT[3:0]"]; flags [label="PATTERNDETECT\nPATTERNBDETECT\nOVERFLOW, UNDERFLOW"];
d -> pre; a -> pre; pre -> mul; b -> mul; a -> x; b -> x;
mul -> x; mul -> y; c -> y; c -> z; pcin -> z; x -> alu; y -> alu; z -> alu; alu -> p; alu -> pat -> flags; c -> pat;
}
'''


def write(out, device):
    (out / "floorplan.svg").write_text(floorplan(device.columns, device.rows, device.holes))
    (out / "wires.svg").write_text(wires())
    for name, source in (("tile", TILE), ("dsp", DSP)):
        subprocess.run(["dot", "-Tsvg", "-o", str(out / f"{name}.svg")], input=source, text=True, check=True)
