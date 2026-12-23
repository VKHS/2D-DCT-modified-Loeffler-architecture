#!/usr/bin/env python3
"""Mutation test: do the test benches notice a small error anywhere in the RTL?

Every mutant is one of the designs with a single deliberate error: a swapped
operator, an inverted condition, a changed constant or a deleted assignment.  The
golden vectors must fail on each of them.  A mutant that still passes is a gap in
the test bench, unless the change does not alter the function of the circuit;
those cases are listed with the reason in EQUIVALENT.

    python3 python/scripts/mutation_test.py                       # all designs, needs iverilog
    python3 python/scripts/mutation_test.py --design core --list  # only print the mutants
    python3 python/scripts/mutation_test.py --file core_tsc --jobs 8

Result: build/mutation/summary.md; exit status 1 if an unlisted mutant survives.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Design:
    name: str
    files: tuple[Path, ...]
    bench: tuple[str, ...]
    runs: tuple[tuple[str, ...], ...]  # plusargs of the runs every mutant has to survive
    library: tuple[Path, ...] = ()  # compiled as well, but not changed


def file_list(path: str) -> tuple[Path, ...]:
    return tuple(ROOT / f for f in (ROOT / path).read_text().split())


DESIGNS = {
    "core": Design("core", file_list("rtl/core/files.f"), ("rtl/tb/tb_core.v", "rtl/tb/core_monitor.v"), (
        ("+vec=vectors/core/tsc",),
        ("+vec=vectors/core/ladder0",),
        ("+vec=vectors/core/ladder1", "+split=1"),
        ("+vec=vectors/core/ladder2", "+stall_out=30"),
        ("+vec=vectors/core/tsc", "+stall_in=40", "+stall_out=40", "+seed=5"),
        ("+vec=vectors/core/tsc", "+split=2", "+resets=150"),
        ("+vec=vectors/core/exact", "+stall_in=80", "+seed=6"),
    )),
    "row_parallel": Design("row_parallel", file_list("rtl/row_parallel/files.f"), ("rtl/tb/tb_row_parallel.v",), (
        ("+vec=vectors/row_parallel/tsc",),
        ("+vec=vectors/row_parallel/ladder0",),
        ("+vec=vectors/row_parallel/ladder1", "+stall_in=30"),
        ("+vec=vectors/row_parallel/ladder2",),
        ("+vec=vectors/row_parallel/tsc", "+stall_in=20", "+resets=80", "+seed=5"),
        ("+vec=vectors/row_parallel/exact", "+stall_in=20", "+seed=6"),
    )),
    "axi": Design("axi", (ROOT / "rtl/axi/axis_buffer.v", ROOT / "rtl/axi/dct2d_axis.v"), ("rtl/tb/tb_axis.v",), (
        ("+vec=vectors/core/tsc",),
        ("+vec=vectors/core/tsc", "+frame=3", "+stall_in=90"),
        ("+vec=vectors/core/ladder2", "+frame=2", "+stall_out=40", "+seed=2"),
        ("+vec=vectors/core/tsc", "+frame=2", "+stall_in=40", "+stall_out=40", "+seed=5"),
    ), file_list("rtl/core/files.f")),
}

#: files that the engine test bench rtl/tb/tb_engines.v covers as well, and what else it needs
ENGINES = ("core_ssu.v", "core_dct_engine.v", "loeffler_dct8.v")
ENGINE_BENCH = {"core": ("rtl/tb/tb_engines.v", "rtl/row_parallel/loeffler_dct8.v"),
                "row_parallel": ("rtl/tb/tb_engines.v", "rtl/core/core_dct_engine.v", "rtl/core/core_ssu.v")}

#: (kind, pattern, replacement); group 1 is replaced, None: another constant of the same width
OPERATORS = (
    ("add/sub", r"(?<=[\w)\]}] )(\+)(?= [\w({$-])", "-"),
    ("add/sub", r"(?<=[\w)\]}] )(-)(?= [\w({$])", "+"),
    ("compare", r"(?<= )(==)(?= )", "!="),
    ("compare", r"(?<= )(!=)(?= )", "=="),
    ("compare", r"(?<=[\w)\]}] )(<)(?= )", "<="),
    ("compare", r"(?<=[\w)\]}] )(>)(?= )", ">="),
    ("logic", r"(&&)", "||"),
    ("logic", r"(\|\|)", "&&"),
    ("logic", r"(?<=[\s(=])(!)(?=[\w(])", ""),
    ("reduction", r"(?<=[(\s])(&)(?=below)", "|"),
    ("reduction", r"(?<=[= ])(\|)(?=m[ab]|mag)", "&"),
    ("shift", r"(>>>)", ">>"),
    ("xor", r"(\^)", "|"),
    ("or", r"(?<=\] )(\|)(?= )", "&"),
    ("constant", r"(?<='d)(\d+)", None),
    ("constant", r"(?<=\d'b)([01]+)\b", None),
    ("constant", r"(?<= = )\s*(-?\d+)(?=,? +// (?:sqrt2|cos))", None),
)

#: mutants without effect on the function:
#: (file, kind, text of the line, text of the mutated line with * for anything, reason)
EQUIVALENT = (
    # rtl/core
    ("core_dct_engine.v", "deleted", "v <= 7'd0", "", "old valid bits leave the pipeline before the first vector starts"),
    ("core_dct_engine.v", "logic", "always @(posedge clk) if (ce &&", "if (ce ||",
     "loads values that nobody uses: more switching, same outputs"),
    ("core_dct_engine.v", "shift", ">>> CF", ">> CF", "the bits above the word are cut off"),
    ("core_tsc.v", "constant", "= {", "{(W+1){1'b1}}", "default of a loop variable, always overwritten"),
    ("core_tsc.v", "constant", "= {", "{W{1'b1}}", "default of a loop variable, always overwritten"),
    ("dct2d_core_top.v", "constant", "write_word = {", "{W{1'b1}}", "default of a loop variable, always overwritten"),
    ("core_tsc.v", "logic", "if (ce && (LATE[n]", "if (ce || (LATE[n]", "the last load before the decision is the same"),
    ("dct2d_core_top.v", "logic", ".cmp_early(b_row && y_early)", ".cmp_early(b_row || y_early)",
     "the last load before the comparison is the same"),
    ("dct2d_core_top.v", "logic", ".cmp_late(b_row && y_valid)", ".cmp_late(b_row || y_valid)",
     "similar is used only in the clock of the decision"),
    ("core_tsc.v", "logic", "else if (ce && cmp_late)", "else if (ce || cmp_late)", "similar is used only in the clock of the decision"),
    ("core_tsc.v", "", "early_ok <= 1'b0;", "", "similar is used only in the clock of the decision"),
    ("core_tsc.v", "", "<= 4'd0;", "", "row 0 sets the threshold before it is used"),
    ("core_tsc.v", "", "top_similar <= 1'b0;", "", "row 0 sets the flag before it is used"),
    ("core_tsc.v", "compare", "(raised > cfg_tmax)", ">=", "both branches give the same value when equal"),
    ("core_register_bank.v", "constant", "(dec_row == 3'd0) ? 3'd0", "? 3'd1", "only renames the lines"),
    ("core_register_bank.v", "add/sub", "line : line + 3'd1", "line - 3'd1", "only renames the lines"),
    ("core_register_bank.v", "", "line <= 3'd0;", "", "row 0 sets the line before it is used"),
    ("core_register_bank.v", "", "line_of[r] <= 3'd0;", "", "every entry is written before it is read"),
    ("core_controller.v", "", "b_idx <= 3'd0;   b_drop", "b_row <= 1'b0;   b_col <= 1'b0;*b_drop <= 1'b0;",
     "index of an empty slot"),
    ("core_controller.v", "", "c_is_col <= 1'b0;", "", "slot C is empty after reset"),
    ("core_controller.v", "logic", "b_drop   <= a_row &&  skip", "||", "b_drop is only looked at when b_row is 0"),
    ("dct2d_core_top.v", "", "blk_similar <= 8'd0;", "", "written again for every block"),
    ("dct2d_core_top.v", "", "blk_skipped <= 1'b0;", "", "written again for every block"),
    # rtl/row_parallel
    ("loeffler_dct8.v", "shift", ">>> CF", ">> CF", "the bits above the word are cut off"),
    ("tsc_unit.v", "constant", "6'd3,  6'd0}", "6'd4,  6'd0}", "no two rows of 8-bit pixels have the distance 3"),
    ("tsc_unit.v", "constant", "= {(W+1){1'b0}};", "", "default of a loop variable, always overwritten"),
    ("tsc_unit.v", "constant", "= {W{1'b0}};", "", "default of a loop variable, always overwritten"),
    ("dct2d_controller.v", "logic", "if (wr_valid && !blk_done)", "||", "writes the last decision once more"),
    ("dct2d_top.v", "constant", "zr = {(WK+1){1'b0}};", "", "default of a loop variable, always overwritten"),
    ("dct2d_top.v", "shift", ">>> (RF + 3)", ">> (RF + 3)", "the bits above the word are cut off"),
    ("tsc_unit.v", "compare", "(raised > cfg_tmax)", ">=", "both branches give the same value when equal"),
    ("tsc_unit.v", "", "last_similar <= 1'b0;", "", "row 0 sets the flag before it is used"),
    ("tsc_unit.v", "", "top_similar  <= 1'b0;", "", "row 0 sets the flag before it is used"),
    ("tsc_unit.v", "", "thr          <= 4'd0;", "", "row 0 sets the threshold before it is used"),
    ("tsc_unit.v", "", "out_skipped  <= 1'b0;", "", "row 3 sets the flag before it is used"),
    ("transpose_buffer.v", "", "wr_orient <= 1'b0;", "", "either orientation can come first"),
    ("transpose_buffer.v", "", "rd_orient <= 1'b0;", "", "set by the first complete block"),
)


@dataclass(frozen=True)
class Mutant:
    file: Path
    line: int  # 0-based
    kind: str
    before: str
    after: str

    def __str__(self) -> str:
        return f"{self.file.name}:{self.line + 1} [{self.kind}] {self.before.strip()}  ->  {self.after.strip()}"


def reason(m: Mutant) -> str:
    """Why the mutant does not change the function, or '' if that is not known."""
    for name, kind, before, after, why in EQUIVALENT:
        wanted = ".*".join(map(re.escape, after.split("*")))
        if m.file.name == name and kind in ("", m.kind) and before in m.before and re.search(wanted, m.after):
            return why
    return ""


def bump(token: str) -> str:
    """A different constant of the same width."""
    if re.fullmatch(r"[01]+", token) and len(token) > 1 or token in ("0", "1"):
        return token[:-1] + ("0" if token[-1] == "1" else "1")
    return str(int(token) + 1) if int(token) < 7 or int(token) > 63 else str(int(token) - 1)


def mutants(design: Design) -> list[Mutant]:
    out, seen = [], set()

    def add(path, i, kind, line, after) -> None:
        if after != line and (path, i, after) not in seen:
            seen.add((path, i, after))
            out.append(Mutant(path, i, kind, line, after))

    for path in design.files:
        body = False
        for i, line in enumerate(path.read_text().splitlines()):
            code = line.split("//")[0]
            if not body and code.strip() == ");":            # end of the port list
                body = True
                continue
            constant = "parameter signed" in code or re.search(r"\d'd\d+,", code)
            declaration = re.match(r"\s*(wire|reg|integer|localparam integer)\b[^=?]*$", code)
            if re.match(r"\s*for \(", code) or (declaration if body else not constant):
                continue
            for kind, pattern, repl in OPERATORS:
                target = line if "sqrt2" in pattern else code
                for m in re.finditer(pattern, target):
                    a, b = m.span(1)
                    if kind == "add/sub" and re.search(r"\[[^\]]*$", target[:a]):
                        continue                             # index arithmetic
                    new = bump(m.group(1)) if repl is None else repl
                    add(path, i, kind, line, line[:a] + new + line[b:])
            if body:                                         # one deleted nonblocking assignment
                for m in re.finditer(r"([\w\[\]:+*. {},-]+?)<=([^;]+);", code):
                    if not re.match(r"\s*(if|else|for|assign|wire)\b", m.group(0)) and "(" not in m.group(1) \
                            and not re.search(r"\b(rst|begin)\b", m.group(1)):
                        add(path, i, "deleted", line, line[:m.start()] + ";" + line[m.end():])
    return out


def simulate(design: Design, m: Mutant | None, workdir: Path, index: int) -> str:
    """'detected (...)' or 'passed'."""
    d = workdir / f"{design.name}{index}"
    d.mkdir()
    sources = []
    for f in design.files:
        if m is not None and f == m.file:
            text = f.read_text().splitlines()
            text[m.line] = m.after
            f = d / f.name
            f.write_text("\n".join(text) + "\n")
        sources.append(str(f))
    sources += map(str, design.library)
    exe = d / "tb.vvp"

    def passes(bench, runs) -> str:
        p = subprocess.run(["iverilog", "-g2005", "-s", Path(bench[0]).stem, "-o", str(exe), *bench, *sources],
                           cwd=ROOT, capture_output=True, text=True)
        if p.returncode:
            return "detected (does not compile)"
        try:
            for n, args in enumerate(runs):
                t = subprocess.run(["vvp", "-n", str(exe), *args], cwd=ROOT, capture_output=True, text=True,
                                   timeout=120)
                if not re.search(r"^PASS", t.stdout, re.M) or re.search(r"^FAIL", t.stdout, re.M):
                    return f"detected (run {n + 1})"
        except subprocess.TimeoutExpired:
            return "detected (timeout)"
        finally:
            exe.unlink(missing_ok=True)
        return "passed"

    result = passes(design.bench, design.runs)
    if result == "passed" and design.name in ENGINE_BENCH and (m is None or m.file.name in ENGINES):
        result = passes(ENGINE_BENCH[design.name], [()]).replace("run 1", "engine bench")
    return result


def report(design: Design, todo: list[Mutant], results: list[str]) -> tuple[list[str], list[Mutant]]:
    passed = [m for m, r in zip(todo, results) if r == "passed"]
    gaps = [m for m in passed if not reason(m)]
    lines = [f"## rtl/{design.name}", "",
             f"{len(todo)} mutants: {len(todo) - len(passed)} detected, {len(passed) - len(gaps)} without effect on "
             f"the function, {len(gaps)} undetected.", "",
             "| kind of error | mutants | detected | without effect | undetected |", "|---|---|---|---|---|"]
    total, same, missed = (Counter(m.kind for m in s) for s in (todo, passed, gaps))
    lines += [f"| {k} | {total[k]} | {total[k] - same[k]} | {same[k] - missed[k]} | {missed[k]} |" for k in sorted(total)]
    if passed:
        lines += ["", "| passes the test bench | reason |", "|---|---|"]
        lines += [f"| `{m}` | {reason(m) or '**gap in the test bench**'} |".replace("||", "\\|\\|") for m in passed]
    return lines + [""], gaps


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--design", choices=[*DESIGNS, "all"], default="all")
    ap.add_argument("--file", default="", help="only mutants of files whose name contains this text")
    ap.add_argument("--list", action="store_true", help="print the mutants and stop")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "mutation")
    a = ap.parse_args()
    lines, all_gaps, t0 = ["# Mutation test", "", "`python3 python/scripts/mutation_test.py` changes one operator, constant or "
                           "assignment of the RTL at a time and runs the test bench.", ""], [], time.time()
    for design in DESIGNS.values():
        if a.design not in ("all", design.name):
            continue
        todo = [m for m in mutants(design) if a.file in m.file.name]
        if a.list:
            print("\n".join(map(str, todo)) + f"\n{len(todo)} mutants of rtl/{design.name}")
            continue
        with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(a.jobs) as pool:
            if simulate(design, None, Path(tmp), -1) != "passed":
                print(f"FAILED: rtl/{design.name} does not pass without a mutation")
                return 1
            results = list(pool.map(lambda im: simulate(design, im[1], Path(tmp), im[0]), enumerate(todo)))
        text, gaps = report(design, todo, results)
        lines += text
        all_gaps += gaps
    if a.list:
        return 0
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "summary.md").write_text("\n".join(lines))
    print("\n".join(lines))
    print(f"{'FAILED' if all_gaps else 'PASSED'}: {len(all_gaps)} undetected mutants, {time.time() - t0:.0f} s "
          f"-> {a.out / 'summary.md'}")
    return 1 if all_gaps else 0


if __name__ == "__main__":
    sys.exit(main())
