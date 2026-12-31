#!/usr/bin/env python3
"""Synthesize Verilog to a BLIF netlist for the logic block of slices.py.

Yosys maps arithmetic to CARRY1, wide functions to MUXF7/MUXF8, storage to the
FD*/LD* primitives and the rest to LUT6. The netlist is then adjusted for what
the slice wiring allows: the data inputs of a wide mux and the S input of a
carry bit need a LUT of their own.

Usage: synth.py --top <module> --out <netlist.blif> <design.v> [<design.v> ...]
"""
import argparse
import collections
import importlib.util
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("slices", HERE / "slices.py")
slices = importlib.util.module_from_spec(spec)
spec.loader.exec_module(slices)

# chain length limits in bits; the longest is a column of an 8 x 8 array
MIN_CHAIN, MAX_CHAIN = 3, 32

LOGIC_CELLS = {
    "CARRY1": (["ci", "cyinit", "s", "di"], ["o", "co", "cout"]),
    "MUXF7": (["i0", "i1", "s"], ["o"]),
    "MUXF8": (["i0", "i1", "s"], ["o"]),
}


def cells():
    """name -> (inputs, outputs) of every primitive the netlist may hold."""
    found = dict(LOGIC_CELLS)
    for name, (_, clocked, ce, sr) in slices.PRIMITIVES.items():
        found[name] = (["d"] + ["clk"] * clocked + ["ce"] * ce + ["sr"] * sr, ["q"])
    return found


def blackboxes():
    return "".join(
        f"(* blackbox *)\nmodule {name}({', '.join([f'input {p}' for p in ins] + [f'output {p}' for p in outs])});\n"
        "endmodule\n" for name, (ins, outs) in cells().items())


def ff_map():
    """techmap rules from the flip-flops and latches dfflegalize leaves."""
    text = []

    def rule(kind, ports, connect, names):
        """names: primitive for an initial value of 0 and of 1."""
        if names[0] != names[1]:
            body = (f"  generate if (_TECHMAP_WIREINIT_Q_ === 1'b1) begin : one\n"
                    f"    {names[1]} _TECHMAP_REPLACE_ ({connect});\n  end else begin : zero\n"
                    f"    {names[0]} _TECHMAP_REPLACE_ ({connect});\n  end endgenerate\n")
        else:
            body = f"  {names[0]} _TECHMAP_REPLACE_ ({connect});\n"
        inputs = ", ".join(ports)
        text.append(f"module \\$_{kind}_ (input {inputs}, output Q);\n"
                    "  parameter [0:0] _TECHMAP_WIREINIT_Q_ = 1'bx;\n"
                    "  wire _TECHMAP_REMOVEINIT_Q_ = 1;\n" + body + "endmodule\n")

    name = slices.primitive_name

    def reset(latch, ce, sr, edge, v):
        """The primitives that a set or reset to v makes, for an initial value of 0 and of 1."""
        return [name(latch, ce, sr, edge, v, start if slices.OWN_INIT else None) for start in (0, 1)]

    for edge, clock in ((0, "P"), (1, "N")):
        base = ".d(D), .clk(C), .q(Q)"
        rule(f"DFF_{clock}", ["D", "C"], base, [name(0, 0, None, edge, v) for v in (0, 1)])
        rule(f"DFFE_{clock}P", ["D", "C", "E"], base + ", .ce(E)", [name(0, 1, None, edge, v) for v in (0, 1)])
        gate = ".d(D), .clk(E), .q(Q)"
        rule(f"DLATCH_{clock}", ["E", "D"], gate, [name(1, 0, None, edge, v) for v in (0, 1)])
        for v in (0, 1):
            sr = ", .sr(R)"
            rule(f"SDFF_{clock}P{v}", ["D", "C", "R"], base + sr, reset(0, 0, "sync", edge, v))
            rule(f"SDFFE_{clock}P{v}P", ["D", "C", "R", "E"], base + sr + ", .ce(E)",
                 reset(0, 1, "sync", edge, v))
            rule(f"DFF_{clock}P{v}", ["D", "C", "R"], base + sr, reset(0, 0, "async", edge, v))
            rule(f"DFFE_{clock}P{v}P", ["D", "C", "R", "E"], base + sr + ", .ce(E)",
                 reset(0, 1, "async", edge, v))
            rule(f"DLATCH_{clock}P{v}", ["E", "R", "D"], gate + sr, reset(1, 0, "async", edge, v))
    return "".join(text)


def script(sources, top, netlist, prims, ffs):
    # 01: any initial value; r: the initial value is the reset value
    legal = (("DFF_?_", "01"), ("DFFE_?P_", "01"), ("SDFF_?P?_", "r"), ("SDFFE_?P?P_", "r"),
             ("DFF_?P?_", "r"), ("DFFE_?P?P_", "r"), ("DLATCH_?_", "01"), ("DLATCH_?P?_", "r"))
    if slices.OWN_INIT:
        legal = [(kind, "01") for kind, _ in legal]
    reads = "".join(f"read_verilog {s}\n" for s in sources)
    return f"""read_verilog -lib {prims}
read_verilog -lib {HERE / "s6_carry_cells.v"}
{reads}synth -top {top} -flatten -run begin:fine
memory_map
opt -full
techmap -map +/techmap.v -map {HERE / "s6_arith_map.v"} -D S6_MIN_CHAIN={MIN_CHAIN} -D S6_MAX_CHAIN={MAX_CHAIN}
opt -fast
dfflegalize {" ".join(f"-cell $_{kind} {init}" for kind, init in legal)}
techmap -map {ffs}
opt -fast
abc -luts 1,1,1,1,1,1,2,4
opt_clean
techmap -map {HERE / "s6_lut_map.v"} -map {HERE / "s6_carry_lut.v"}
opt_clean
splitnets -ports -format __
opt_clean
check -assert
write_blif {netlist}
"""


class Netlist:
    def __init__(self, text):
        self.inputs, self.outputs, self.luts, self.subckts = [], [], {}, []
        current = None
        for line in text.splitlines():
            word = line.split()
            if not word or word[0].startswith("#"):
                continue
            if word[0] == ".names":
                current = self.luts[word[-1]] = (word[1:-1], [])
            elif word[0] == ".subckt":
                self.subckts.append((word[1], dict(w.split("=", 1) for w in word[2:])))
            elif word[0] == ".inputs":
                self.inputs += word[1:]
            elif word[0] == ".outputs":
                self.outputs += word[1:]
            elif word[0] in (".model", ".end"):
                continue
            else:
                assert not word[0].startswith("."), f"unexpected {line}"
                current[1].append(line)
        self.count = 0
        self.uses = collections.Counter(self.outputs)
        for inputs, _ in self.luts.values():
            self.uses.update(inputs)
        for model, pins in self.subckts:
            self.uses.update(net for pin, net in pins.items() if pin in cells()[model][0])
        self.muxes = {pins["o"]: (model, pins) for model, pins in self.subckts if model.startswith("MUXF")}
        self.added = collections.Counter()

    def fresh(self):
        self.count += 1
        return f"s6_copy{self.count}"

    def lut(self, inputs, cover):
        out = self.fresh()
        self.luts[out] = (list(inputs), list(cover))
        self.uses.update(inputs)
        self.uses[out] = 1
        return out

    def buffer(self, net):
        """A LUT passing net on; it takes over one use of net."""
        self.uses[net] -= 1
        self.added["route-through LUT"] += 1
        return self.lut([net], ["1 1"])

    def own_lut(self, net, size):
        """A net with the value of net, from a LUT of at most size inputs that drives
        nothing else."""
        driver = self.luts.get(net)
        if driver is None or len(driver[0]) > size:
            return self.buffer(net)
        if self.uses[net] == 1:
            return net
        self.uses[net] -= 1
        self.added["copied LUT"] += 1
        return self.lut(*driver)

    def own_mux(self, net):
        """The same for an F7 mux in front of an F8 mux."""
        model, pins = self.muxes[net]
        assert model == "MUXF7", f"{net}: an F8 data input has to come from an F7 mux"
        if self.uses[net] == 1:
            return net
        self.uses[net] -= 1
        self.added["copied F7 mux"] += 1
        copy = dict(pins, o=self.fresh())
        self.uses.update([copy["i0"], copy["i1"], copy["s"]])
        self.uses[copy["o"]] = 1
        self.subckts.append((model, copy))
        self.muxes[copy["o"]] = (model, copy)
        return copy["o"]

    def legalize(self):
        for model, pins in list(self.subckts):
            if model == "MUXF8":
                pins["i0"], pins["i1"] = self.own_mux(pins["i0"]), self.own_mux(pins["i1"])
        for model, pins in self.subckts:
            if model == "MUXF7":
                for pin in ("i0", "i1"):
                    # VPR cannot pack a mux whose data LUT has no inputs
                    if pins[pin] in self.luts and not self.luts[pins[pin]][0]:
                        pins[pin] = self.buffer(pins[pin])
                    pins[pin] = self.own_lut(pins[pin], 6)
        for model, pins in self.subckts:
            if model != "CARRY1":
                continue
            # S sits in a 5-input half of its LUT
            pins["s"] = self.own_lut(pins["s"], 5)
            if "cyinit" in pins:
                # the AX pin carries cyinit, so DI of this bit comes from the other half
                pins["di"] = self.own_lut(pins["di"], 5)
                if len(set(self.luts[pins["s"]][0]) | set(self.luts[pins["di"]][0])) > 5:
                    pins["s"], pins["di"] = self.buffer(pins["s"]), self.buffer(pins["di"])
        # drop LUTs left without a reader
        while True:
            unused = [net for net in self.luts if not self.uses[net]]
            if not unused:
                return
            for net in unused:
                self.uses.subtract(self.luts.pop(net)[0])

    def blif(self, top):
        text = f".model {top}\n.inputs {' '.join(self.inputs)}\n.outputs {' '.join(self.outputs)}\n"
        text += "".join(f".names {' '.join(inputs + [out])}\n" + "".join(c + "\n" for c in cover)
                        for out, (inputs, cover) in self.luts.items())
        text += "".join(f".subckt {model} " + " ".join(f"{p}={n}" for p, n in pins.items()) + "\n"
                        for model, pins in self.subckts)
        text += ".end\n"
        for name in sorted({model for model, _ in self.subckts}):
            ins, outs = cells()[name]
            text += f".model {name}\n.inputs {' '.join(ins)}\n.outputs {' '.join(outs)}\n.blackbox\n.end\n"
        return text


def find_yosys():
    found = shutil.which("yosys") or "/localcad/opensource/oss-cad-suite/bin/yosys"
    assert Path(found).exists(), "yosys not found: add it to PATH"
    return found


def synthesize(sources, top, out):
    """Write the netlist to out and return it."""
    out = Path(out).resolve()
    prims, ffs, netlist, commands, log = (out.with_suffix(s) for s in
                                          (".prims.v", ".ff_map.v", ".yosys.blif", ".ys", ".yosys.log"))
    prims.write_text(blackboxes())
    ffs.write_text(ff_map())
    commands.write_text(script([Path(s).resolve() for s in sources], top, netlist, prims, ffs))
    code = subprocess.run([find_yosys(), "-q", "-l", str(log), str(commands)]).returncode
    assert code == 0, f"yosys failed, see {log}"
    result = Netlist(netlist.read_text())
    result.legalize()
    out.write_text(result.blif(top))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sources", nargs="+", type=Path)
    parser.add_argument("--top", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    result = synthesize(args.sources, args.top, args.out)
    used = collections.Counter(model for model, _ in result.subckts)
    used["LUT"] = len(result.luts)
    print(", ".join(f"{n} {name}" for name, n in sorted(used.items())))
    if result.added:
        print("added for the slice wiring: " + ", ".join(f"{n} {name}" for name, n in result.added.items()))
