#!/usr/bin/env python3
"""Check the block RAM and DSP cells against the check models of references/, without a
fabric: each .eblif becomes a Verilog netlist of the cells, simulated with iverilog.

Usage: check_references.py <work directory> [netlist name...]
"""
import concurrent.futures
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NETLISTS = HERE / "references"
spec = importlib.util.spec_from_file_location("s6_check_hard", HERE.parents[1] / "spartan6/spartan6_routing/check_hard.py")
hard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hard)

# netlist -> what a fabric must hold at least {complex block instance: count}, and the
# change to the check model that the fabric check must notice
RAMB36, DSP = {"ramb36": 1}, {"dsp48e1": 1}
DESIGNS = {
    **{f"ram36_x{w}": (RAMB36, ("if (rsa) out_a <= 0; else ", "")) for w in (1, 2, 4, 9, 18, 36)},
    "ram_no_change": (RAMB36, ("if (!(aw0 | aw1)) out_a", "out_a")),
    "ram_outreg": (RAMB36, ("if (rsra && arce) late_a", "if (rsra) late_a")),
    "ram18_x1": (RAMB36, ("out_a <= store[at_a]", "out_a <= new_a")),
    "ram18_pair": (RAMB36, ("out_ub <= storeu[at_ub]", "out_ub <= new_ub")),
    "ram36_x72": (RAMB36, ("if (rs) begin", "if (0) begin")),
    "ram36_x72_x18": (RAMB36, ("if (rs) begin", "if (0) begin")),
    "ram18_x9_x36": (RAMB36, ("if (rs) begin", "if (0) begin")),
    "ram_mixed": (RAMB36, ("if (wen && we)", "if (we)")),
    "dsp_mult": (DSP, ("va * vb", "va * vb + 1")),
    "dsp_preadd": (DSP, ("vd - va", "vd + va")),
    "dsp_mac": (DSP, ("acc <= acc + rm", "acc <= acc + ra * rb")),
    "dsp_simd": (DSP, ("vx[12 +: 12] + vc[12 +: 12]", "vx[12 +: 12] + vc[12 +: 12] + four[12]")),
    "dsp_logic": (DSP, ("15: y = ~vx & vc", "15: y = vx & vc")),
    "dsp_pattern": (DSP, ("rs || hit", "rs")),
    "dsp_pipeline": (DSP, ("rm <= rad * rb2", "rm <= rad * rb1")),
    "dsp_cascade": ({"dsp48e1": 2}, ("x2 <= x1", "x2 <= x0")),
    "dsp_wide": (DSP, ("second[95:48] + carry", "second[95:48]")),
}
# the third part is what the fabric check calls it
DESIGNS = {name: (least, (old, new, f"a reference with '{new}' for '{old}'")) for name, (least, (old, new)) in DESIGNS.items()}


def module_ports(path, module):
    """{port: (direction, width)}"""
    text = re.search(rf"^module {module}\b.*?^\);", path.read_text(), re.M | re.S)[0]
    return {name: (kind, int(high or 0) + 1)
            for kind, high, name in re.findall(r"\b(input|output) (?:\[0:(\d+)\] )?(\w+)", text)}


def site(primitive, nets, mode):
    """(cell, {port: nets}, MODE) of a primitive; a RAMB18 is in the lower half."""
    if primitive == "DSP48E1":
        return "s7_dsp48e1", nets, mode
    found = {}
    for port, bits in nets.items():
        name = port
        if primitive == "RAMB36" and re.match(r"d[io]p?[ab][01]$", port):
            name, half = port[:-1], int(port[-1])
            offset = half * (2 if "p" in port else 16)
        else:
            offset = 0
        found.setdefault(name, {}).update({bit + offset: net for bit, net in bits.items()})
    return "s7_bram", found, mode + "0" * 53 if primitive == "RAMB36" else "0" * 26 + "1" + mode + "0" * 26


def netlist(name):
    inputs, outputs, gates, blocks = hard.parse(NETLISTS / f"{name}.eblif")
    text, nets = [], {g[1] for g in gates}
    for sources, output, rows in gates:
        terms = ["(" + (" & ".join(("" if bit == "1" else "!") + s for s, bit in zip(sources, row[0]) if bit != "-") or "1") + ")"
                 for row in (rows if sources else [])]
        text.append(f"  assign {output} = {' | '.join(terms) or int(bool(rows))};\n")
    for i, (primitive, pins, mode) in enumerate(blocks):
        found = {}
        for pin, net in pins.items():
            port, bit = re.match(r"(\w+)(?:\[(\d+)\])?$", pin).groups()
            found.setdefault(port, {})[int(bit or 0)] = net
            nets |= {net} - set(inputs)
        cell, found, mode = site(primitive, found, mode)
        ports = module_ports(HERE / f"{cell}.v", cell)
        assert not set(found) - set(ports), f"{name}: no pins {set(found) - set(ports)}"
        assert len(mode) == ports["mode"][1], f"{name}: MODE has {len(mode)} bits"
        connections = [f".mode({len(mode)}'b{mode})", ".gsr(gsr)"]
        for port, (kind, width) in ports.items():
            if port in ("mode", "gsr"):
                continue
            assert max(found.get(port, {0: 0})) < width, f"{name}: {port} has {width} pins"
            if kind == "output":        # each open pin needs a net
                text.append(f"  wire [0:{width - 1}] open{i}_{port};\n")
            other = "1'b1" if kind == "input" else None         # an open input reads 1
            bits = [found.get(port, {}).get(k) or other or f"open{i}_{port}[{k}]" for k in range(width)]
            connections.append(f".{port}({{{', '.join(bits)}}})")
        text.append(f"  {cell} u{i}({', '.join(connections)});\n")
    ports = [f"input {n}" for n in inputs] + [f"output {n}_o" for n in outputs] + ["input gsr"]
    return (f"module dut_{name}({', '.join(ports)});\n" + "".join(f"  wire {n};\n" for n in sorted(nets)) + "".join(text)
            + "".join(f"  assign {o}_o = {o};\n" for o in outputs) + "endmodule\n"), inputs, outputs


def check(name, work):
    """(failure or None, outputs that never changed)"""
    text, inputs, outputs = netlist(name)
    (work / f"{name}_tb.v").write_text(text + hard.testbench(name, inputs, outputs))
    old, new, _ = DESIGNS[name][1]
    reference = (NETLISTS / f"{name}.v").read_text()
    assert old in reference, f"{name}: no '{old}' to break in the check model"
    (work / f"{name}_broken.v").write_text(reference.replace(old, new, 1))
    found = []
    for model in (NETLISTS / f"{name}.v", work / f"{name}_broken.v"):
        out = work / f"{model.stem}.vvp"
        subprocess.run(["iverilog", "-g2012", "-o", out, "-s", "tb", model, work / f"{name}_tb.v",
                        HERE / "s7_bram.v", HERE / "s7_dsp48e1.v"], check=True)
        found.append(subprocess.run(["vvp", out], check=True, capture_output=True, text=True).stdout)
    constant = re.findall(r"^constant (\w+)", found[0], re.M)
    if not re.search(r"^errors=0$", found[0], re.M):
        return found[0][:900] + found[0][-60:], constant
    return None if "MISMATCH" in found[1] else "the broken check model is not noticed", constant


def main(argv):
    work = Path(argv[0]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    names = argv[1:] or list(DESIGNS)
    assert set(DESIGNS) == {p.stem for p in NETLISTS.glob("*.eblif")}
    failed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for name, (failure, constant) in zip(names, pool.map(lambda n: check(n, work), names)):
            failed += bool(failure)
            print(f"{name}: {'FAILED' if failure else 'ok'}" + (f", never changed: {' '.join(constant)}" if constant else ""))
            print(failure or "", end="\n" if failure else "")
    print(f"{len(names) - failed} of {len(names)} netlists agree with their check models")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
