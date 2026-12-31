#!/usr/bin/env python3
"""Compare s7_bram.v and s7_dsp48e1.v with the simulation models of the vendor.

Usage: check_vendor.py <directory with the vendor files> <work directory> [--seeds <n>]

The files are RAMB18E1.v, RAMB36E1.v, DSP48E1.v and glbl.v of
https://github.com/Xilinx/XilinxUnisimLibrary (Apache-2.0, verilog/src). They are
not kept here. Each seed is one simulation of random configurations of a block, each
with random stimulus of its own. An output bit that the vendor model leaves at X is
not compared; the count of compared bits is printed. Needs iverilog.

Left out, as the vendor model gives X or stops: opmodes it calls invalid, the feedback
of an unregistered P, and two ports at one word of a RAM in the same cycle. The flag
with which it calls an opmode invalid is held, as it also fires for an instant while
its inputs change. The first 50 cycles are not compared: some of its nets start at X.
"""
import concurrent.futures
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CYCLES = {"ramb36": 3000, "ramb18": 3000, "dsp": 4000}
INSTANCES = {"ramb36": 5, "ramb18": 6, "dsp": 12}
WIDTHS = [1, 2, 4, 9, 18, 36, 72]
WRITE_MODES = ["WRITE_FIRST", "READ_FIRST", "NO_CHANGE"]


def bits(value, width):
    """A number as a field of mode, bit 0 first."""
    return "".join(str(value >> i & 1) for i in range(width))


def reverse(name, width):
    """A descending vector as a port of the models here."""
    return "{" + ", ".join(f"{name}[{i}]" for i in range(width)) + "}"


class Bench:
    def __init__(self):
        self.declare, self.body, self.change, self.check = [], [], [], []

    def drive(self, name, width, value="$random"):
        self.declare.append(f"  reg [{width - 1}:0] {name} = 0;")
        self.change.append(f"      {name} = {value};")

    def compare(self, name, width):
        self.declare.append(f"  wire [{width - 1}:0] v_{name}; wire [0:{width - 1}] m_{name};")
        ours = ", ".join(f"m_{name}[{i}]" for i in reversed(range(width)))
        self.check.append(f'    cmp({{{{{64 - width}{{1\'bx}}}}, v_{name}}}, {{{{{64 - width}{{1\'b0}}}}, {ours}}}, "{name}");')

    def text(self, cycles):
        return ("`timescale 1ps/1ps\nmodule tb;\n  reg clk = 0, gsr = 0;\n  integer n = 0, i, errors = 0, compared = 0;\n"
                + "\n".join(self.declare) + "\n" + "\n".join(self.body)
                + "\n  task cmp(input [63:0] v, input [63:0] m, input [127:0] what); begin\n"
                "    for (i = 0; i < 64; i = i + 1) if (n >= 50 && v[i] !== 1'bx) begin\n      compared = compared + 1;\n"
                "      if (v[i] !== m[i]) begin errors = errors + 1; if (errors < 12) "
                '$display("MISMATCH %0s[%0d] at %0t: %b, vendor %b", what, i, $time, m[i], v[i]); end\n    end\n  end endtask\n'
                f"  initial begin\n    #1000 gsr = 1; #109000 gsr = 0; #20000;\n    for (n = 0; n < {cycles}; n = n + 1) begin\n"
                + "\n".join(self.change) + "\n      #4000;\n" + "\n".join(self.check)
                + "\n      #1000 clk = 1; #4000;\n" + "\n".join(self.check) + "\n      #1000 clk = 0;\n    end\n"
                '    $display("compared=%0d errors=%0d", compared, errors); $finish;\n  end\nendmodule\n')


def ram(bench, k, rng, half):
    """One RAMB36E1 or RAMB18E1."""
    aw, d, top = (14, 16, 18) if half else (15, 32, 36)
    dual = rng.random() < 0.35
    port_widths = [w for w in WIDTHS if w <= top]
    if dual:
        full = 2 * top
        read_a, write_b = rng.choice([(full, full), (full, rng.choice(port_widths)), (rng.choice(port_widths), full)])
        write_a = read_b = 0
        mode_a = mode_b = rng.choice(WRITE_MODES[:2])
    else:
        read_a, write_a, read_b, write_b = (rng.choice(port_widths) for _ in range(4))
        mode_a, mode_b = rng.choice(WRITE_MODES), rng.choice(WRITE_MODES)
    registers = [rng.randrange(2) for _ in "ab"]
    priority = [rng.randrange(2) for _ in "ab"]
    inverted = [rng.randrange(2) for _ in range(6)]
    code = {w: i for i, w in enumerate(WIDTHS)}
    code[0] = 0
    mode = "".join(f"{code[w]:03b}" for w in (read_a, write_a, read_b, write_b))
    mode += f"{WRITE_MODES.index(mode_a):02b}{WRITE_MODES.index(mode_b):02b}"
    mode += "".join(map(str, registers + priority + inverted))
    p = f"r{k}_"
    # controls, mostly in the state that lets data through
    for name, on, i in (("ena", "!=", 0), ("enb", "!=", 1), ("rstrama", "==", 2), ("rstramb", "==", 3),
                        ("rstrega", "==", 4), ("rstregb", "==", 5)):
        bench.drive(p + name, 1, f"(($random & 7) {on} 0) ^ {inverted[i]}")
    bench.drive(p + "regcea", 1, "($random & 3) != 0")
    bench.drive(p + "regceb", 1, "($random & 3) != 0")
    for x, low in (("a", "0"), ("b", "1")):     # each port in its own half, which change now and then
        # two blocks of 256 bits, so that what is written is read
        bench.drive(p + "addr" + x, aw, f"((n[6] ^ 1'b{low}) << {aw - 1}) | (($random & 1) << {aw - 3}) | ($random & 255)")
        bench.drive(p + "di" + x, d)
        bench.drive(p + "dip" + x, d // 8)
    for x, width, lanes in (("a", write_a, 4), ("b", write_b, 8)):
        enables = max(1, width // 9)
        # the enables of the word, repeated over all pins
        bench.drive(f"{p}e{x}", enables, "0" if x == "a" and dual else "($random & 1) ? $random : 0")
        bench.drive(f"{p}we{x}", lanes, f"{{{lanes // enables}{{{p}e{x}}}}}")
    for name, width in (("doa", d), ("dob", d), ("dopa", d // 8), ("dopb", d // 8)):
        bench.compare(p + name, width)
    cell = "RAMB18E1" if half else "RAMB36E1"
    address = (lambda x: f"{p}addr{x}") if half else (lambda x: f"{{1'b1, {p}addr{x}}}")
    web = f"{p}web[3:0]" if half else f"{p}web"
    wea = f"{p}wea[1:0]" if half else f"{p}wea"
    names = ("ENARDEN", "ENBWREN", "RSTRAMARSTRAM", "RSTRAMB", "RSTREGARSTREG", "RSTREGB")
    parameters = [f'.RAM_MODE("{"SDP" if dual else "TDP"}")', f".READ_WIDTH_A({read_a})", f".WRITE_WIDTH_A({write_a})",
                  f".READ_WIDTH_B({read_b})", f".WRITE_WIDTH_B({write_b})", f'.WRITE_MODE_A("{mode_a}")',
                  f'.WRITE_MODE_B("{mode_b}")', f".DOA_REG({registers[0]})", f".DOB_REG({registers[1]})",
                  '.SIM_DEVICE("7SERIES")', '.SIM_COLLISION_CHECK("NONE")']
    parameters += [f'.RSTREG_PRIORITY_{x}("{("RSTREG", "REGCE")[v]}")' for x, v in zip("AB", priority)]
    parameters += [f".IS_{n}_INVERTED(1'b{v})" for n, v in zip(names, inverted)]
    bench.body.append(
        f"  {cell} #({', '.join(parameters)}) v{k} (.CLKARDCLK(clk), .CLKBWRCLK(clk), .ENARDEN({p}ena), .ENBWREN({p}enb), "
        f".RSTRAMARSTRAM({p}rstrama), .RSTRAMB({p}rstramb), .RSTREGARSTREG({p}rstrega), .RSTREGB({p}rstregb), "
        f".REGCEAREGCE({p}regcea), .REGCEB({p}regceb), .ADDRARDADDR({address('a')}), .ADDRBWRADDR({address('b')}), "
        f".WEA({wea}), .WEBWE({web}), .DIADI({p}dia), .DIPADIP({p}dipa), .DIBDI({p}dib), .DIPBDIP({p}dipb), "
        f".DOADO(v_{p}doa), .DOPADOP(v_{p}dopa), .DOBDO(v_{p}dob), .DOPBDOP(v_{p}dopb));")
    ports = [("ena", 1), ("enb", 1), ("rstrama", 1), ("rstramb", 1), ("rstrega", 1), ("rstregb", 1), ("regcea", 1),
             ("regceb", 1), ("addra", aw), ("addrb", aw), ("wea", 4), ("web", 8), ("dia", d), ("dib", d),
             ("dipa", d // 8), ("dipb", d // 8)]
    if half:                        # on the upper half of a site, so that its wiring is checked too
        site = {name: 2 for name, width in ports if width == 1}
        site.update(addra=29, addrb=29, wea=6, web=12, dia=32, dib=32, dipa=4, dipb=4)
        used = {"wea": 2, "web": 4}
        joined = ", ".join(
            f".{name}({{{site[name] - used.get(name, width)}'b0, "
            + reverse(p + name, used.get(name, width))[1:] + ")" for name, width in ports)
        outs = ", ".join(f".{n}({{x_{p}{n}, m_{p}{n}}})" for n in ("doa", "dob", "dopa", "dopb"))
        bench.declare += [f"  wire [0:15] x_{p}doa, x_{p}dob; wire [0:1] x_{p}dopa, x_{p}dopb;"]
        mode = "0" * 26 + "1" + "0" * 26 + mode
    else:
        site = {name: 2 for name, width in ports if width == 1}
        site.update(addra=29, addrb=29, wea=6, web=12)

        def wired(name, width):
            if name[:2] in ("di",):         # even bits, then odd bits
                return f".{name}({{" + ", ".join(f"{p}{name}[{i}]" for i in [*range(0, width, 2), *range(1, width, 2)]) + "})"
            return f".{name}({{" + reverse(p + name, width)[1:-1] + f", {site[name] - width}'b0}})"
        joined = ", ".join(wired(name, width) for name, width in ports)
        outs = ", ".join(f".{n}({{" + ", ".join(f"m_{p}{n}[{i}]" for i in [*range(0, w, 2), *range(1, w, 2)]) + "})"
                         for n, w in (("doa", d), ("dob", d), ("dopa", d // 8), ("dopb", d // 8)))
        mode += "0" * 53
    bench.body.append(f"  s7_bram m{k} (.clk(clk), .gsr(gsr), {joined}, {outs}, .mode({len(mode)}'b{mode}));")
    return f"{cell} {'SDP' if dual else 'TDP'} read {read_a}/{read_b} write {write_a}/{write_b} {mode_a}/{mode_b}"


DSP_IN = {"a": 30, "b": 18, "c": 48, "d": 25, "opmode": 7, "alumode": 4, "inmode": 5, "carryinsel": 3, "carryin": 1,
          **{n: 1 for n in "cea1 cea2 ceb1 ceb2 cec ced cead cem cep cectrl cecarryin cealumode ceinmode rsta rstb rstc "
             "rstd rstm rstp rstctrl rstallcarryin rstalumode rstinmode".split()},
          "acin": 30, "bcin": 18, "pcin": 48, "carrycascin": 1, "multsignin": 1}
DSP_OUT = {"p": 48, "carryout": 4, "patterndetect": 1, "patternbdetect": 1, "overflow": 1, "underflow": 1,
           "acout": 30, "bcout": 18, "pcout": 48, "carrycascout": 1, "multsignout": 1}
REGISTERS = "C D AD INMODE M OPMODE CARRYINSEL CARRYIN ALUMODE P".split()


def valid_opmodes(vendor):
    """[(opmode, carryinsel)] of the arithmetic modes and [opmode] of the logic ones."""
    text = (vendor / "DSP48E1.v").read_text()
    both = re.findall(r"10'b([01]{10}) : deassign_xyz_mux", text)
    return [(int(t[:7], 2), int(t[7:], 2)) for t in both], [int(t, 2) for t in re.findall(r"7'b([01]{7}) : deassign_xyz_mux", text)]


def dsp(bench, k, rng, valid):
    arithmetic, logic = valid
    areg, breg = rng.randrange(3), rng.randrange(3)
    acasc = 1 if areg == 1 else rng.choice([1, 2]) if areg else 0
    bcasc = 1 if breg == 1 else rng.choice([1, 2]) if breg else 0
    a_in, b_in, dport = (rng.randrange(2) for _ in range(3))
    register = {name: rng.randrange(2) if name != "P" else int(rng.random() < 0.8) for name in REGISTERS}
    register["OPMODE"] = register["CARRYINSEL"] = register["ALUMODE"] = rng.randrange(2)    # they belong together
    simd = rng.choice([0, 0, 0, 1, 2])
    register["M"] = int(register["M"] and not simd)     # the multiplier is not available then
    select_pattern, select_mask, reset = rng.randrange(2), rng.randrange(4), rng.randrange(3) if register["P"] else 0
    # few enough unmasked bits that the detector fires
    pattern = rng.choice([0, 0, 2 ** 48 - 1, rng.getrandbits(48)])
    mask = 2 ** 48 - 1
    for _ in range(3):
        mask &= ~(1 << rng.randrange(48))
    inverted = rng.getrandbits(17)

    def usable(op, sel=0):
        loops = op & 3 == 2 or op >> 4 in (2, 4, 6) or sel in (4, 5, 7)
        return (register["P"] or not loops) and not (simd and op & 15 == 5) and not (sel == 2 and op & 15 == 5) and sel != 6
    cases = [(op, sel, 0) for op, sel in arithmetic if usable(op, sel)] + [(op, sel, 0) for op, sel in arithmetic if sel == 6
             and usable(op) and not simd]
    # carryinsel 2 makes the product X in the vendor model: only where no product is used
    if rng.random() < 0.7:
        cases = [c for c in cases if c[1] != 2]
    else:
        cases = [c for c in cases if c[0] & 15 != 5]
    cases += [(op, 0, 4 * rng.choice([1, 3])) for op in logic if usable(op)]
    rng.shuffle(cases)
    cases = cases[:16] + [cases[0]] * max(0, 16 - len(cases))
    p = f"d{k}_"
    bench.declare.append(f"  reg [3:0] {p}case = 0;\n  reg [13:0] {p}table [0:15];\n  initial begin "
                         + " ".join(f"{p}table[{i}] = {{7'd{op}, 3'd{sel}, 4'd{alu}}};" for i, (op, sel, alu) in enumerate(cases)) + " end")
    bench.change.append(f"      if (($random & 3) == 0) {p}case = $random;")
    for name, width in DSP_IN.items():
        value = "$random" if width <= 32 else "{$random, $random}"
        if name.startswith("rst"):
            value = "($random & 15) == 0"
        elif name.startswith("ce"):
            value = "($random & 7) != 0"
        elif name in ("a", "b", "c", "d", "acin", "bcin", "pcin"):      # small numbers too
            value = f"($random & 3) ? {value} : $random & 3"
        elif name == "opmode":
            value = f"{p}table[{p}case][13:7] ^ 7'd{inverted >> 9 & 127}"
        elif name == "carryinsel":
            value = f"{p}table[{p}case][6:4]"
        elif name == "alumode":
            value = f"({p}table[{p}case][3:0] | ($random & 3)) ^ 4'd{inverted & 15}"
        elif name == "inmode":      # the first register is there from one stage on
            allowed = 14 | (areg > 0) | (breg > 0) << 4
            value = f"($random & {allowed}) ^ 5'd{inverted >> 4 & 31}"
        bench.drive(p + name, width, value)
    for name, width in DSP_OUT.items():
        bench.compare(p + name, width)
    text = lambda values, index: f'"{values[index]}"'
    parameters = [f".AREG({areg})", f".ACASCREG({acasc})", f".BREG({breg})", f".BCASCREG({bcasc})",
                  f".A_INPUT({text(('DIRECT', 'CASCADE'), a_in)})", f".B_INPUT({text(('DIRECT', 'CASCADE'), b_in)})",
                  f".USE_DPORT({text(('FALSE', 'TRUE'), dport)})", f".USE_MULT({text(('DYNAMIC', 'NONE'), int(simd > 0))})",
                  f".USE_SIMD({text(('ONE48', 'TWO24', 'FOUR12'), simd)})", '.USE_PATTERN_DETECT("PATDET")',
                  f".SEL_PATTERN({text(('PATTERN', 'C'), select_pattern)})",
                  f".SEL_MASK({text(('MASK', 'C', 'ROUNDING_MODE1', 'ROUNDING_MODE2'), select_mask)})",
                  f".AUTORESET_PATDET({text(('NO_RESET', 'RESET_MATCH', 'RESET_NOT_MATCH'), reset)})",
                  f".PATTERN(48'h{pattern:x})", f".MASK(48'h{mask:x})", f".IS_ALUMODE_INVERTED(4'd{inverted & 15})",
                  f".IS_INMODE_INVERTED(5'd{inverted >> 4 & 31})", f".IS_OPMODE_INVERTED(7'd{inverted >> 9 & 127})",
                  f".IS_CARRYIN_INVERTED(1'd{inverted >> 16})"]
    parameters += [f".{n}REG({v})" for n, v in register.items()]
    mode = (f"{areg:02b}{int(areg == 2 and acasc == 1)}{a_in}{breg:02b}{int(breg == 2 and bcasc == 1)}{b_in}"
            + "".join(str(register[n]) for n in REGISTERS) + f"{dport}{simd:02b}{select_pattern}{select_mask:02b}{reset:02b}"
            + bits(inverted, 17) + bits(pattern, 48) + bits(mask, 48))
    pins = ", ".join(f".{n.upper()}({p}{n})" for n in DSP_IN) + ", " + ", ".join(f".{n.upper()}(v_{p}{n})" for n in DSP_OUT)
    bench.body.append(f"  DSP48E1 #({', '.join(parameters)}) v{k} (.CLK(clk), {pins});\n"
                      f"  initial force v{k}.opmode_valid_flag = 1;")
    pins = ", ".join(f".{n}({reverse(p + n, w)})" for n, w in DSP_IN.items()) + ", " + ", ".join(f".{n}(m_{p}{n})" for n in DSP_OUT)
    bench.body.append(f"  s7_dsp48e1 m{k} (.clk(clk), .gsr(gsr), {pins}, .mode({len(mode)}'b{mode}));")
    return f"AREG {areg} BREG {breg} DPORT {dport} SIMD {simd} " + " ".join(n for n, v in register.items() if v)


def run(job):
    kind, seed, vendor, work = job
    rng, bench = random.Random(f"{kind}{seed}"), Bench()
    told = [dsp(bench, k, rng, valid_opmodes(vendor)) if kind == "dsp" else ram(bench, k, rng, kind == "ramb18")
            for k in range(INSTANCES[kind])]
    stem = work / f"{kind}_{seed}"
    stem.with_suffix(".v").write_text(bench.text(CYCLES[kind]))
    primitive = {"dsp": "DSP48E1", "ramb36": "RAMB36E1", "ramb18": "RAMB18E1"}[kind]
    subprocess.run(["iverilog", "-g2012", "-o", stem.with_suffix(".vvp"), "-s", "tb", "-s", "glbl", stem.with_suffix(".v"),
                    vendor / f"{primitive}.v", vendor / "glbl.v", HERE / "s7_bram.v", HERE / "s7_dsp48e1.v"], check=True, stderr=subprocess.DEVNULL)
    out = subprocess.run(["vvp", stem.with_suffix(".vvp")], check=True, capture_output=True, text=True).stdout
    return kind, seed, told, out


def main():
    argv = sys.argv[1:]
    seeds = 6
    if "--seeds" in argv:
        at = argv.index("--seeds")
        seeds = int(argv[at + 1])
        del argv[at:at + 2]
    vendor, work = (Path(a).resolve() for a in argv)
    work.mkdir(parents=True, exist_ok=True)
    failed, compared = 0, {}
    jobs = [(kind, seed, vendor, work) for kind in INSTANCES for seed in range(seeds)]
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        for kind, seed, told, out in pool.map(run, jobs):
            found = re.search(r"compared=(\d+) errors=(\d+)", out)
            compared[kind] = compared.get(kind, 0) + (int(found[1]) if found else 0)
            if not found or int(found[2]) or not int(found[1]):
                failed += 1
                print(f"{kind} {seed}: FAILED\n  " + "\n  ".join(told) + "\n"
                      + "\n".join([t for t in out.splitlines() if "Warning" not in t][:14]))
    for kind, count in compared.items():
        print(f"{kind}: {seeds * INSTANCES[kind]} configurations, {count} output bits compared")
    print(f"{len(jobs) - failed} of {len(jobs)} simulations agree")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
