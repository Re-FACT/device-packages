#!/usr/bin/env python3
"""The figures of a datasheet (needs Graphviz). datasheet.py calls it."""
import subprocess

FILL = {"M": "#bcd9f5", "L": "#dcecfb", "B": "#f6d9a8", "D": "#cbe8c4", "IO": "#e4e4e4"}
FONT = 'font-family="Helvetica, Arial, sans-serif"'


def svg(width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" {FONT} font-size="12">'
            f'<rect width="{width}" height="{height}" fill="white"/>{body}</svg>\n')


def rect(x, y, w, h, fill, stroke="#555"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="0.6"/>'


def text(x, y, value, anchor="middle", size=12, weight="normal"):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}">{value}</text>'


def grid(name, height, stroke):
    """A pattern of one tile, to fill a column with: a rectangle for each would be megabytes."""
    return (f'<pattern id="{name}" width="100" height="{height}" patternUnits="userSpaceOnUse" y="30">'
            f'<path d="M0 0H100" stroke="#555" stroke-width="{stroke}"/></pattern>')


def floorplan(columns, rows):
    small = len(columns) <= 17 and rows <= 64
    cw, ch, left, top = (36, 6, 48, 30) if small else (18, 384 / rows, 48, 30)
    last = len(columns) + 2
    body = "" if small else f'<defs>{grid("tile", ch, 0.15)}{grid("site", 4 * ch, 0.6)}</defs>'
    xs = list(range(1, last + 1))
    for i, x in enumerate(xs):
        px = left + i * cw
        body += text(px + cw / 2, top - 8, x, size=10)
        io_top, io_bottom = top, top + (rows + 1) * ch
        if not small:
            io = x in (1, last)
            kind = "IO" if io else columns[x - 2]
            if not io:
                body += rect(px, io_top, cw - 3, ch, FILL["IO"]) + rect(px, io_bottom, cw - 3, ch, FILL["IO"])
                body += text(px + (cw - 3) / 2, top + (rows + 2) * ch + 14, kind, weight="bold")
            # the pattern starts at y=30, as the rows do; sites start one row further up
            shift = f' transform="translate(0 {ch})"' if kind in "BD" else ""
            y = top if shift else top + ch
            body += rect(px, top + ch, cw - 3, rows * ch, FILL[kind])
            body += (f'<rect x="{px}" y="{y}" width="{cw - 3}" height="{rows * ch}" '
                     f'fill="url(#{"site" if kind in "BD" else "tile"})"{shift}/>')
            continue
        if x in (1, last):
            for r in range(rows):
                body += rect(px, top + (r + 1) * ch, cw - 4, ch, FILL["IO"])
            continue
        body += rect(px, io_top, cw - 4, ch, FILL["IO"]) + rect(px, io_bottom, cw - 4, ch, FILL["IO"])
        kind = columns[x - 2]
        step = 4 if kind in "BD" else 1
        for r in range(0, rows, step):
            body += rect(px, top + (r + 1) * ch, cw - 4, ch * step, FILL[kind])
        body += text(px + (cw - 4) / 2, top + (rows + 2) * ch + 14, kind, weight="bold")
    height = top + (rows + 2) * ch + 70
    body += text(left - 8, top + ch + 4, f"y={rows + 1}", "end", 10) + text(left - 8, top + (rows + 1) * ch, "y=2", "end", 10)
    legend = [("M", "CLB: SLICEM + SLICEX"), ("L", "CLB: SLICEL + SLICEX"), ("B", "block RAM, 4 rows"),
              ("D", "DSP48A1, 4 rows"), ("IO", "I/O, 8 pads")]
    px = left
    for key, label in legend:
        body += rect(px, height - 34, 14, 14, FILL[key]) + text(px + 19, height - 23, label, "start", 11)
        px += 170
    return svg(left + max(len(xs) * cw, 5 * 170) + 10, height, body)


def wires():
    """Every wire shape, drawn from the driving switch box."""
    cell = 34
    panels = [("Single (L1)", 1, [(0, 1)], [(1, 0)]),
              ("Double straight (L2)", 2, [(0, 1), (0, 2)], [(1, 0), (2, 0)]),
              ("Quad straight (L4)", 4, [(0, 1), (0, 2), (0, 3), (0, 4)], [(1, 0), (2, 0), (3, 0), (4, 0)]),
              ("Double diagonal (L1+L1)", 2, [(0, 1), (1, 1)], None),
              ("Quad diagonal (L2+L2)", 4, [(0, 1), (0, 2), (1, 2), (2, 2)], None)]
    body, px = "", 16
    for title, _, north, east in panels:
        span_x = 4 if east else 2
        span_y = 4
        width = max((span_x + 1) * cell, 160)
        ox, oy = px + 12, 40 + span_y * cell
        for gx in range(span_x + 1):
            for gy in range(span_y + 1):
                body += f'<circle cx="{ox + gx * cell}" cy="{oy - gy * cell}" r="2" fill="#bbb"/>'
        for path, color in ((north, "#1f5fa8"), (east, "#b35c00")):
            if not path:
                continue
            points = " ".join(f"{ox + x * cell},{oy - y * cell}" for x, y in [(0, 0)] + path)
            body += f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5"/>'
            for x, y in path:
                body += f'<circle cx="{ox + x * cell}" cy="{oy - y * cell}" r="4.5" fill="white" stroke="{color}" stroke-width="2"/>'
        body += rect(ox - 6, oy - 6, 12, 12, "#222", "none")
        body += text(px + width / 2 - 8, oy + 30, title, size=11)
        px += width + 8
    body += text(16, 18, "Square: driving switch box. Circles: taps. Blue: north (or diagonal NE). "
                         "Orange: east. The other directions mirror these.", "start", 11)
    return svg(px + 8, 40 + 4 * cell + 46, body)


DOT_HEAD = ('digraph g { graph [fontname="Helvetica", nodesep=0.3, ranksep=0.45]; '
            'node [fontname="Helvetica", fontsize=11, shape=box, style="rounded,filled", fillcolor="#eef3f8"]; '
            'edge [fontname="Helvetica", fontsize=9, color="#444444"];\n')

TILE = DOT_HEAD + r'''
rankdir=LR; nodesep=0.35; ranksep=0.9;
wires [label="Incoming wires\nL1, L2, L4"];
below [label="COUT of the\nCLB below", fillcolor=white];
imux [label="Block input muxes\nof the switch box\nand the cluster"];
s0 [label="SLICE 0: SLICEM or SLICEL\n4 LUT6, 8 FF, carry, F7/F8", fillcolor="#bcd9f5"];
s1 [label="SLICE 1: SLICEX\n4 LUT6, 8 FF", fillcolor="#dcecfb"];
route [label="96 routing muxes\n1,686 inputs"];
above [label="CIN of the\nCLB above", fillcolor=white];
out [label="Outgoing wires\nL1, L2, L4"];
{ rank=same; wires; below; }
wires -> imux; imux -> s0; imux -> s1;
below -> s0 [constraint=false];
s0 -> route [label="12"]; s1 -> route [label="12"];
wires -> route [constraint=false];
s0 -> imux [style=dashed, constraint=false, label="feedback"]; s1 -> imux [style=dashed, constraint=false];
s0 -> above; route -> out;
}
'''

DSP = DOT_HEAD + r'''
rankdir=LR;
d [label="D[17:0]"]; b [label="B[17:0] / BCIN"]; a [label="A[17:0]"]; c [label="C[47:0]"];
pre [label="pre-adder\nD ± B", shape=invtrapezium, orientation=90];
bsel [label="B path\nOPMODE[4]"];
mul [label="18 x 18\nsigned multiply", fillcolor="#cbe8c4"];
x [label="X mux\n0, M, P, D:A:B"]; z [label="Z mux\n0, PCIN, P, C"];
post [label="post-adder\nZ ± (X + CIN)", fillcolor="#cbe8c4"];
p [label="P[47:0], PCOUT"]; m [label="M[35:0]"]; bc [label="BCOUT[17:0]"]; co [label="CARRYOUT(F)"];
d -> pre; b -> pre; pre -> bsel; b -> bsel; bsel -> mul; a -> mul; bsel -> bc;
mul -> m; mul -> x; c -> z; x -> post; z -> post; post -> p; post -> co;
}
'''


def write(out, columns, rows):
    (out / "floorplan.svg").write_text(floorplan(columns, rows))
    (out / "wires.svg").write_text(wires())
    for name, source in (("tile", TILE), ("dsp", DSP)):
        subprocess.run(["dot", "-Tsvg", "-o", str(out / f"{name}.svg")], input=source, text=True, check=True)

