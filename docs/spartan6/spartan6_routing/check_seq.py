#!/usr/bin/env python3
"""Prove the storage elements work, by simulation with iverilog.

1. s6_cell.v, with each primitive's configuration bits, against a behavioural
   model of that primitive written from its name.
2. A design using every primitive, through VPR and OpenFPGA, with the
   programmed fabric simulated against the same models.

Usage: check_seq.py <interconnect index.html> <int.json> <OpenFPGA tree with
                    build/> <empty work directory> [--slicem | --mixed]
"""
import collections
import importlib.util
import os
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("generate", HERE / "generate.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
PRIMITIVES = g.slices.PRIMITIVES

SIZE = 8
PREFIX = "s6"     # of the cells
PER_PRIMITIVE = 3
CELL = HERE / "s6_cell.v"
LUT, LUT_OUTPUTS = "frac_lut6", ("lut5_out", "lut6_out")      # the LUT of the fabric
HALF_CYCLES = 1500


def reference_model(name):
    """Behaviour of a primitive, from its name alone (not from the config bits)."""
    _, clocked, has_ce, has_sr = PRIMITIVES[name]
    ports = ["d"] + ["clk"] * clocked + ["ce"] * has_ce + ["sr"] * has_sr
    head = f"module ref_{name}({', '.join('input ' + p for p in ports)}, output "
    if name in ("AND2B1L", "OR2L"):
        return head + f"q);\n  assign q = {'d & ~sr' if name == 'AND2B1L' else 'd | sr'};\nendmodule\n"
    given = re.search(r"_INIT(\d)", name)
    core = re.sub(r"_INIT\d", "", name).replace("_1", "")
    latch, kind = core[:2] == "LD", core[2:].rstrip("E")
    value = int(kind in ("S", "P"))
    start = int(given[1]) if given else value
    falling = name.endswith("_1")
    enable = "ce" if has_ce else "1'b1"
    # the second assignment stands in for the global set/reset: it undoes any
    # edge the simulator makes of the clock's own initialisation
    text = head + f"reg q);\n  initial q = 1'b{start};\n  initial #2 q = 1'b{start};\n"
    if latch:
        gate = "!clk" if falling else "clk"
        clear = f"if (sr) q = 1'b{value}; else " if has_sr else ""
        text += f"  always @* {clear}if ({gate} && {enable}) q = d;\n"
        # a latch that is open from the start shows its input, not its initial value
        text += f"  initial #5 if ({gate} && {enable}) q = d;\n"
    else:
        edge = "negedge clk" if falling else "posedge clk"
        asynchronous = kind in ("C", "P")
        events = edge + (" or posedge sr" if asynchronous else "")
        reset = f"if (sr) q <= 1'b{value}; else " if has_sr else ""
        text += f"  always @({events}) {reset}if ({enable}) q <= d;\n"
    return text + "endmodule\n"


def simulate(files, top, log):
    """Run with Xcelium when there is one: iverilog takes far too long to
    elaborate a whole fabric."""
    files = [str(f) for f in files]
    if shutil.which("xrun"):
        command = ["xrun", "-q", "-sv", "-nocopyright", "-timescale", "1ns/1ps", "-top", top, *files]
        out = subprocess.run(command, check=True, capture_output=True, text=True).stdout
    else:
        subprocess.run(["iverilog", "-g2012", "-o", f"{top}.vvp", "-s", top, *files], check=True)
        out = subprocess.run(["vvp", f"{top}.vvp"], check=True, capture_output=True, text=True).stdout
    Path(log).write_text(out)
    return out


def check_cell():
    text = "`timescale 1ns/1ps\n" + "".join(reference_model(n) for n in PRIMITIVES)
    text += "module tb_cell;\n  reg d=0, ce=0, sr=0, clk=0, gsr=0; integer i, errors=0;\n  always #10 clk = !clk;\n"
    compare = []
    for name, (config, clocked, has_ce, has_sr) in PRIMITIVES.items():
        ports = ["d(d)"] + ["clk(clk)"] * clocked + ["ce(ce)"] * has_ce + ["sr(sr)"] * has_sr
        text += f"  wire r_{name}, c_{name};\n"
        text += f"  ref_{name} m_{name}({', '.join('.' + p for p in ports)}, .q(r_{name}));\n"
        # unused CE and SR get the live signals: the cell must ignore them
        text += (f"  {PREFIX}_cell u_{name}(.d(d), .ce(ce), .sr(sr), .clk(clk), .gsr(gsr), .q(c_{name}), "
                 f".mode({len(config)}'b{config}));\n")
        compare.append(f'    if (c_{name} !== r_{name}) begin errors = errors + 1; '
                       f'if (errors < 10) $display("MISMATCH {name} at %0t", $time); end\n')
    text += ("  initial begin\n    #1 gsr = 1; #1 gsr = 0;\n    #9;\n"
             "    for (i = 0; i < 20000; i = i + 1) begin\n"
             # one signal at a time: data and enable changing together is a race
             "      #2 d = $random; #1 ce = $random; #1 sr = ($random % 4) == 0;\n"
             "      #1 check; #1 d = $random; #2 check; #2;\n    end\n"
             '    $display("errors=%0d", errors); $finish;\n  end\n'
             "  task check; begin\n" + "".join(compare) + "  end endtask\nendmodule\n")
    Path("tb_cell.v").write_text(text)
    out = simulate(["tb_cell.v", CELL], "tb_cell", "tb_cell.log")
    assert "errors=0" in out, out[:2000]
    print(f"cell: {len(PRIMITIVES)} primitives match their reference models over 20000 random steps")


def make_design():
    """Netlist using every primitive, as BLIF and as reference Verilog."""
    rng = random.Random(1)
    data = [f"x{i}" for i in range(8)]
    controls = ["ce0", "ce1", "rs0", "rs1"]
    blif, verilog, outputs = [], [], []
    registered = []   # flip-flop outputs, safe to feed back

    def lut(inputs):
        name = f"n{len(blif)}"
        rows = 1 << len(inputs)
        table = rng.getrandbits(rows)
        cover = "".join(f"{format(row, f'0{len(inputs)}b')} 1\n" for row in range(rows) if table >> row & 1)
        blif.append(f".names {' '.join(inputs)} {name}\n{cover}")
        # the first input is the most significant row bit
        verilog.append(f"  wire [{rows - 1}:0] t_{name} = {rows}'h{table:x};\n"
                       f"  wire {name} = t_{name}[{{{', '.join(inputs)}}}];\n")
        return name

    # enough plain flip-flops sharing 5-input logic to fill the O5 elements
    names = list(PRIMITIVES) * PER_PRIMITIVE + ["FDRE"] * 16
    for i, name in enumerate(names):
        config, clocked, has_ce, has_sr = PRIMITIVES[name]
        transparent = name.startswith("LD") or name in ("AND2B1L", "OR2L")
        # latches take only primary inputs: an edge in front of one would race
        pool = data + ([] if transparent else registered[-30:])
        shape = rng.choice(("pin", "lut5", "lut5", "lut6"))
        if shape == "pin":
            d = rng.choice(pool)
        else:
            d = lut(rng.sample(pool, int(shape[-1])))
        q = f"q{i}"
        pins = [("d", d)] + [("clk", "clk")] * clocked
        pins += [("ce", rng.choice(controls[:2]))] * has_ce + [("sr", rng.choice(controls[2:]))] * has_sr
        blif.append(f".subckt {name} " + " ".join(f"{p}={n}" for p, n in pins) + f" q={q}\n")
        verilog.append(f"  ref_{name} u{i}({', '.join(f'.{p}({n})' for p, n in pins)}, .q({q}));\n")
        outputs.append(q)
        if not transparent:
            registered.append(q)
    # a few combinational outputs, so LUTs reach pads without a storage element
    for i in range(8):
        outputs.append(lut(rng.sample(data, 6)))

    inputs = ["clk"] + data + controls
    boxes = "".join(
        f".model {name}\n.inputs d{' clk' * clocked}{' ce' * ce}{' sr' * sr}\n.outputs q\n.blackbox\n.end\n"
        for name, (_, clocked, ce, sr) in PRIMITIVES.items())
    Path("seq.blif").write_text(f".model seq\n.inputs {' '.join(inputs)}\n.outputs {' '.join(outputs)}\n"
                                + "".join(blif) + ".end\n" + boxes)
    wires = [o for o in outputs if o.startswith("q")]
    ports = [f"input {n}" for n in inputs] + [f"output {n}_o" for n in outputs]
    text = "`default_nettype wire\n`timescale 1ns/1ps\n" + "".join(reference_model(n) for n in PRIMITIVES)
    text += f"module ref_seq({', '.join(ports)});\n  wire {', '.join(wires)};\n" + "".join(verilog)
    text += "".join(f"  assign {o}_o = {o};\n" for o in outputs) + "endmodule\n"
    Path("ref.v").write_text(text)
    return inputs, outputs


def run_openfpga(openfpga, blif="seq.blif"):
    flow = openfpga / "openfpga_flow"
    # hard blocks take their configuration from netlist parameters
    setting = ("read_openfpga_bitstream_setting -f bitstream_setting.xml\n"
               if Path("bitstream_setting.xml").exists() else "")
    Path("run.openfpga").write_text(f'''vpr arch.xml {blif} --pack --place --route --device t --route_chan_width {g.WIDTH} --clock_modeling ideal --sb_maps maps.yml --sb_templates tpl --annotated_rr_graph on --remove_dangling_nodes off --absorb_buffer_luts off --constant_net_method route
read_openfpga_arch -f openfpga.xml
{setting}read_openfpga_simulation_setting -f {flow}/openfpga_simulation_settings/fixed_sim_openfpga.xml
link_openfpga_arch --sort_gsb_chan_node_in_edges
pb_pin_fixup
lut_truth_table_fixup
build_fabric --compress_routing
repack
build_architecture_bitstream
build_fabric_bitstream
write_fabric_verilog --file verilog --explicit_port_mapping
write_preconfigured_fabric_wrapper --file verilog --embed_bitstream iverilog --explicit_port_mapping
exit
''')
    with open("openfpga.log", "w") as log:
        code = subprocess.run([str(openfpga / "build/openfpga/openfpga"), "-batch", "-f", "run.openfpga"],
                              stdout=log, stderr=log, env={**os.environ, "OPENFPGA_PATH": str(openfpga)}).returncode
    assert code == 0, f"OpenFPGA failed, see {Path.cwd()}/openfpga.log"


def coverage():
    """Count the placed atoms by the slice element they landed in."""
    used = collections.Counter()
    packed = Path("seq.net").read_text()
    for name, position, mode in re.findall(r'<block name="[^"]*" instance="(ff5?)\[(\d)\]" mode="(\w+)">', packed):
        used[name, mode] += 1
    return used


def check_fabric(openfpga, inputs, outputs, reference="ref_seq", mutation=None):
    """mutation: (old, new) text that breaks the reference; the check must see it."""
    wrapper = next(Path("verilog").rglob("*top_formal_verification.v")).read_text()
    module = re.search(r"module\s+(\w*top_formal_verification)", wrapper)[1]
    declared = dict((name, kind) for kind, name in re.findall(r"^(input|output)\s+(?:\[0:0\]\s+)?(\w+)\s*[,;)]", wrapper, re.M))
    ports = {}
    for name in inputs + outputs:
        found = [p for p in (name, f"{name}_fm", f"out_{name}_fm", f"out_{name}", f"{name}_gfpga") if p in declared]
        assert found, f"no wrapper port for {name}: {sorted(declared)[:20]}"
        ports[name] = found[0]
    reset = re.search(r"\.gsr\((\w+)", wrapper)[1]

    stimulus = inputs[1:]
    text = "`default_nettype wire\n`timescale 1ns/1ps\nmodule tb;\n  reg clk = 0;\n  integer i, errors = 0;\n"
    text += "".join(f"  reg {n} = 0;\n" for n in stimulus)
    text += "".join(f"  wire f_{n}, r_{n};\n  reg seen0_{n} = 0, seen1_{n} = 0;\n" for n in outputs)
    text += f"  {module} dut({', '.join(f'.{ports[n]}({n})' for n in inputs)}, "
    text += ", ".join(f".{ports[n]}(f_{n})" for n in outputs) + ");\n"
    text += f"  {reference} ref_i({', '.join(f'.{n}({n})' for n in inputs)}, "
    text += ", ".join(f".{n}_o(r_{n})" for n in outputs) + ");\n"
    # one input at a time: data and enable changing together is a race for a latch
    # all of them inside 1 ns, so that no change falls on a clock edge
    step = min(0.05, int(1000 / len(stimulus)) / 1000)
    change = "".join(f"      #{step} {n} = {'($random % 6) == 0' if n.startswith('rs') else '$random'};\n"
                     for n in stimulus)
    text += ("  always #10 clk = !clk;\n  initial begin\n"
             f"    #1 force dut.{reset} = 1'b1;\n    #2 force dut.{reset} = 1'b0;\n    #7;\n"
             f"    for (i = 0; i < {HALF_CYCLES}; i = i + 1) begin\n"
             # start from the clock edge, so the changes cannot drift onto one
             "      @(clk);\n      #2 check;\n      #1;\n" + change +
             "      #3 check;\n      #1;\n" + change + "    end\n")
    text += "".join(f'    if (!(seen0_{n} && seen1_{n})) $display("constant {n}");\n' for n in outputs)
    text += '    $display("errors=%0d", errors); $finish;\n  end\n  task check; begin\n'
    for n in outputs:
        text += (f"    if (r_{n}) seen1_{n} = 1; else seen0_{n} = 1;\n"
                 f'    if (f_{n} !== r_{n}) begin errors = errors + 1; if (errors < 20) '
                 f'$display("MISMATCH {n} at %0t: fabric %b, reference %b", $time, f_{n}, r_{n}); end\n')
    text += "  end endtask\nendmodule\n"
    Path("tb.v").write_text(text)
    top = Path("verilog/fabric_netlists.v")
    top.write_text(top.read_text().replace("${OPENFPGA_PATH}", str(openfpga)))
    # The fabric can close a loop through a LUT input that the LUT ignores (a
    # route-through sharing its inputs with other logic). Silicon does not care;
    # simulation would hold x there for ever, so every LUT output starts at 0.
    luts = Path("verilog/sub_module/luts.v")
    text = luts.read_text()
    kick = (f"initial begin {' '.join(f'force {o} = 0;' for o in LUT_OUTPUTS)} #1.5; "
            f"{' '.join(f'release {o};' for o in LUT_OUTPUTS)} end\nendmodule")
    start = text.index(f"module {LUT}(")
    end = text.index("endmodule", start)
    luts.write_text(text[:end] + kick + text[end + len("endmodule"):])
    mlut = Path(f"{PREFIX}_mlut.v")    # the SLICEM LUT, when the fabric has one
    if mlut.exists():
        text = mlut.read_text()
        kick = ("initial begin force lut5_out = 0; force lut6_out = 0; #1.5; "
                "release lut5_out; release lut6_out; end\nendmodule")
        end = text.index("endmodule", text.index(f"module {PREFIX}_mlut ("))
        mlut.write_text(text[:end] + kick + text[end + len("endmodule"):])
    netlists = ["verilog/fabric_netlists.v", next(Path("verilog").rglob("*top_formal_verification.v"))]
    out = simulate([*netlists, "ref.v", "tb.v"], "tb", "tb.log")
    assert re.search(r"^errors=0$", out, re.M), out[:3000]
    constant = re.findall(r"^constant (\w+)", out, re.M)
    print(f"fabric: {len(outputs)} outputs match the reference over {HALF_CYCLES} half cycles; "
          f"{len(constant)} never changed")

    # the testbench must be able to fail: break the reference
    old, new, what = mutation or ("always @(posedge clk) if (sr) q <= 1'b0; else if (ce) q <= d;",
                                  "always @(posedge clk) if (ce) q <= d;", "a reference FDRE without reset")
    text = Path("ref.v").read_text()
    assert old in text
    Path("ref_broken.v").write_text(text.replace(old, new, 1))
    out = simulate([*netlists, "ref_broken.v", "tb.v"], "tb", "tb_broken.log")
    assert "MISMATCH" in out, f"the testbench did not notice {what}"
    print(f"fabric: {what} is reported as a mismatch")


if __name__ == "__main__":
    index_html, int_json, openfpga, work = (Path(a).resolve() for a in sys.argv[1:5])
    g.generate(index_html, int_json, openfpga, work, SIZE, slicem="--slicem" in sys.argv, mixed="--mixed" in sys.argv)
    os.chdir(work)
    check_cell()
    inputs, outputs = make_design()
    run_openfpga(openfpga)
    used = coverage()
    main = sum(n for (element, _), n in used.items() if element == "ff")
    five = sum(n for (element, _), n in used.items() if element == "ff5")
    missing = set(PRIMITIVES) - {mode for _, mode in used}
    assert not missing and five, (missing, five)
    print(f"packed: all {len(PRIMITIVES)} primitives placed; {main} in the FF/latch elements, {five} in the O5 flip-flops")
    check_fabric(openfpga, inputs, outputs)
