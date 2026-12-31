#!/usr/bin/env python3
"""The reference netlists of references/, one for each feature of the slices,
the block RAM and the DSP (those two from make_hard_references.py).

    check_references.py sim <interconnect index.html> <int.json> <OpenFPGA tree with
                            build/> <empty work directory>
    check_references.py package <package directory> [--record] [--jobs <n>]

sim builds a small fabric with all column types for every netlist, checks that the packer used
the feature, and simulates the programmed fabric against references/<name>.v.
It needs iverilog or xrun.

package runs every netlist of the device package through the Weft flow and
compares with reference/expected.json; --record writes that file and the
checksums again. It needs weft and the OpenFPGA python modules on PYTHONPATH.
Each run takes about 20 minutes and 4 GB; they run in parallel.

One netlist only: add --only <name>.
"""
import collections
import concurrent.futures
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NETLISTS = HERE / "references"
LICENSES = 3    # simulator licenses are few
COLUMNS, ROWS = "MLBMLDML", 8    # the fabric of sim: see hard.py

# name -> (block instances the packer must use, at least so many of each,
#          (old, new, what) that breaks the check model)
DESIGNS = {
    "lut6": ({"lut6": 4}, ("(x0 & x1) |", "(x0 & x1) &", "a changed LUT6 function")),
    "lut5x2": ({"lut5": 8}, ("| x4;", "& x4;", "a changed LUT5 function")),
    "muxf7": ({"f7a|f7b": 2}, ("y0 = d[s];", "y0 = d[s ^ 3'b100];", "a swapped F7 select")),
    "muxf8": ({"f8": 1, "f7a|f7b": 2}, ("{s3, s2, s1, s0}", "{!s3, s2, s1, s0}", "a swapped F8 select")),
    "carry": ({"carry": 13}, ("+ cin;", "+ 1'b0;", "an adder without its carry input")),
    "ff": ({"ff": 8}, ("if (ce) q3", "if (1) q3", "a flip-flop without its enable")),
    "latch": ({"ff": 5}, ("if (clk && ce) q2", "if (clk) q2", "a latch without its gate enable")),
    "gate_latch": ({"ff": 3}, ("d0 & !rs0", "d0 & rs0", "an inverted AND2B1L input")),
    "ff_pair": ({"ff5": 1}, ("if (rs) q0 <= 0; else", "", "a flip-flop without its reset")),
    "lutram": ({"ram64x1": 2, "ram32x2": 1}, ("if (we) begin", "begin", "a memory without its write enable")),
    "ram128": ({"ram128x1": 4, "f7a|f7b": 2}, ("if (we) begin", "begin", "a memory without its write enable")),
    "ram256": ({"ram256x1": 4, "f8": 1, "f7a|f7b": 2}, ("if (we) begin", "begin", "a memory without its write enable")),
    "srl": ({"srl32": 2, "srl16x2": 1}, ("if (ce) begin", "begin", "a shift register without its enable")),
    "bram_x1": ({"ramb16": 1}, ("if (aw0", "if (0", "a RAM that ignores its first write enable")),
    "bram_x2": ({"ramb16": 1}, ("if (aw0", "if (0", "a RAM that ignores its first write enable")),
    "bram_x4": ({"ramb16": 1}, ("if (aw0", "if (0", "a RAM that ignores its first write enable")),
    "bram_x9": ({"ramb16": 1}, ("if (aw0", "if (0", "a RAM that ignores its first write enable")),
    "bram_x18": ({"ramb16": 1}, ("if (aw0", "if (0", "a RAM that ignores its first write enable")),
    "bram_x36": ({"ramb16": 1}, ("if (aw0", "if (0", "a RAM that ignores its first write enable")),
    "bram_read_first": ({"ramb16": 1}, ("out_a <= old_a;", "out_a <= new_a;", "a write-first port")),
    "bram_no_change": ({"ramb16": 1}, ("if (!(aw0)) out_a", "out_a", "an output that follows writes")),
    "bram_outreg": ({"ramb16": 1}, ("else if (arce) late_a", "else late_a", "an output register without its enable")),
    "bram_mixed": ({"ramb16": 1}, ("4 * {", "4 * {!sub0, ", "the wrong quarter of a word")),
    "bram_pair": ({"ramb16": 2}, ("if (we) begin one", "begin one", "a RAM without its write enable")),
    "bram_split": ({"lower": 1, "upper": 1}, ("if (we20) two", "two", "a lane written without its enable")),
    "dsp_mult": ({"dsp48a1": 1}, ("va * vb", "va * (vb ^ 18'sd1)", "a changed operand")),
    "dsp_preadd": ({"dsp48a1": 1}, ("vd - vb", "vd + vb", "a pre-adder that adds")),
    "dsp_mac": ({"dsp48a1": 1}, ("else if (en) begin", "else begin", "an accumulator without its enable")),
    "dsp_opmode": ({"dsp48a1": 1}, ("code[6] ?", "1'b0 ?", "a pre-adder that only adds")),
    "dsp_pipeline": ({"dsp48a1": 1}, ("if (rs_p) rp <= 0; else", "", "a P register without reset")),
    "dsp_cascade": ({"dsp48a1": 2}, ("+ first[48];", ";", "a lost cascade carry")),
}


def netlist(name):
    """The netlist file: EBLIF when it carries parameters of hard blocks."""
    found = NETLISTS / f"{name}.eblif"
    return found if found.exists() else NETLISTS / f"{name}.blif"


def ports(name):
    """The inputs and outputs of the netlist, clk first."""
    text = netlist(name).read_text()
    return (re.search(r"^\.inputs (.*)$", text, re.M)[1].split(),
            re.search(r"^\.outputs (.*)$", text, re.M)[1].split())


def simulate(name, index_html, int_json, openfpga, work):
    spec = importlib.util.spec_from_file_location("check_seq", HERE / "check_seq.py")
    seq = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seq)
    work.mkdir(parents=True)
    hard_spec = importlib.util.spec_from_file_location("hard", HERE / "hard.py")
    hard = importlib.util.module_from_spec(hard_spec)
    hard_spec.loader.exec_module(hard)
    hard.generate(index_html, int_json, openfpga, work, COLUMNS, ROWS)
    os.chdir(work)
    check_netlist(name, openfpga, seq)


def check_netlist(name, openfpga, seq):
    """Program the fabric in this directory with a netlist, and simulate it. seq: check_seq."""
    wanted, mutation = DESIGNS[name]
    source = netlist(name)
    shutil.copyfile(source, source.name)
    shutil.copyfile(NETLISTS / f"{name}.v", "ref.v")
    seq.run_openfpga(openfpga, source.name)
    used = collections.Counter(re.findall(r'<block name="(?!open)[^"]*" instance="(\w+)\[\d\]"',
                                          Path(f"{name}.net").read_text()))
    for instances, least in wanted.items():
        found = sum(used[i] for i in instances.split("|"))
        assert found >= least, f"{name}: {found} of {instances} used, wanted {least}: {dict(used)}"
    inputs, outputs = ports(name)
    seq.check_fabric(openfpga, inputs, outputs, f"ref_{name}", mutation)


def run_package(name, package):
    """The results of one netlist in the package, in the shape of reference.expected."""
    from weft.package import observe

    with tempfile.TemporaryDirectory() as work:
        copy = Path(work) / package.name
        shutil.copytree(package, copy)
        manifest = json.loads((copy / "device_package.json").read_text())
        manifest["reference"] = {"design": f"reference/{netlist(name).name}", "top": name}
        (copy / "device_package.json").write_text(json.dumps(manifest, indent=2) + "\n")
        write_checksums(copy)
        return observe(copy)


def write_checksums(package):
    import hashlib

    files = sorted(p for p in package.rglob("*") if p.is_file() and p.name != "CHECKSUMS.sha256")
    (package / "CHECKSUMS.sha256").write_text("".join(
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(package).as_posix()}\n" for p in files))


def main(argv):
    only = None
    if "--only" in argv:
        at = argv.index("--only")
        only = argv[at + 1]
        del argv[at:at + 2]
    names = [only] if only else list(DESIGNS)
    jobs_at_once = len(names)
    if "--jobs" in argv:
        at = argv.index("--jobs")
        jobs_at_once = int(argv[at + 1])
        del argv[at:at + 2]
    record = "--record" in argv
    argv = [a for a in argv if a != "--record"]
    mode, paths = argv[0], [Path(a).resolve() for a in argv[1:]]

    if mode == "sim" and only:
        simulate(only, *paths[:3], paths[3] / only)
        return 0
    failed, found = [], {}
    if mode == "sim":
        def one(name):
            done = subprocess.run([sys.executable, __file__, *argv, "--only", name], capture_output=True, text=True)
            return done.returncode, done.stdout + done.stderr
        with concurrent.futures.ThreadPoolExecutor(min(len(names), LICENSES)) as pool:
            for name, (code, text) in zip(names, pool.map(one, names)):
                print(f"{name}: {'ok' if not code else 'FAILED'}")
                if code:
                    failed.append(name)
                    print(text[-3000:])
                else:
                    print("".join(f"  {line}\n" for line in text.splitlines() if line.startswith("fabric:")), end="")
    else:
        from weft.package import compare

        package = paths[0]
        # a logic-only package has no block RAM or DSP netlists
        names = [n for n in names if (package / "reference" / netlist(n).name).exists()]
        results = package / "reference/expected.json"
        expected = json.loads(results.read_text()) if results.exists() else {}
        with concurrent.futures.ProcessPoolExecutor(min(len(names), jobs_at_once)) as pool:
            jobs = {pool.submit(run_package, name, package): name for name in names}
            for job in concurrent.futures.as_completed(jobs):
                name = jobs[job]
                try:
                    found[name] = job.result()
                except Exception as error:
                    failed.append(name)
                    print(f"{name}: FAILED: {error}", flush=True)
                    continue
                if record:
                    print(f"{name}: recorded {found[name]['netlist_blocks']}", flush=True)
                    continue
                lines = compare(expected[name], found[name]) if name in expected else ["error: nothing recorded"]
                bad = [line for line in lines if line.startswith("error")]
                failed += [name] if bad else []
                print(f"{name}: {'FAILED ' + '; '.join(bad) if bad else 'ok'}", flush=True)
        if record and not failed:
            expected.update(found)
            results.write_text(json.dumps({k: expected[k] for k in sorted(expected)}, indent=2) + "\n")
            manifest = json.loads((package / "device_package.json").read_text())
            entry = {"type": "x_reference_results", "path": "reference/expected.json"}
            if entry not in manifest["files"]:
                manifest["files"].append(entry)
                (package / "device_package.json").write_text(json.dumps(manifest, indent=2) + "\n")
            write_checksums(package)
    print(f"{len(names) - len(failed)} of {len(names)} netlists passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
