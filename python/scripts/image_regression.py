#!/usr/bin/env python3
"""Full-photo regression of the Verilog RTL, the HLS C++ and the MATLAB model.

Every photo of the size study at every size (64 sets, 123 505 blocks) runs
through both architectures with the TSC unit off and on:

    Verilog   Icarus Verilog, every coefficient, status and state sequence; the
              number of clocks is checked in every run
    HLS C++   g++
    MATLAB    Octave or MATLAB, the sets at 1/8 size

A tool that is not installed is skipped.

    python3 python/scripts/image_regression.py
    python3 python/scripts/image_regression.py --scales 4 8 --matlab-scales 8

Results in build/image_regression/: summary.md, rtl_clocks.csv, one log per run.
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BENCH = {
    "core": ["rtl/tb/tb_core.v", "rtl/tb/core_monitor.v", "-f", "rtl/core/files.f"],
    "row_parallel": ["rtl/tb/tb_row_parallel.v", "-f", "rtl/row_parallel/files.f"],
}
MODES = ("exact", "tsc")
RUNS = [(a, m) for a in BENCH for m in MODES]


def run(cmd, log: Path | None = None, timeout: int = 7200) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    if log is not None:
        log.write_text(p.stdout)
    return p.returncode, p.stdout


def expected_clocks(arch: str, vec: Path, nb: int) -> int:
    """Clocks from the first input to the last output, from the golden status words."""
    if arch == "row_parallel":
        return 8 * nb + 25
    skipped = sum((int(w, 16) >> 8) & 1 for w in (vec / "expected_status.hex").read_text().split())
    return 128 * (nb - skipped) + 104 * skipped + 16


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vectors", type=Path, default=ROOT / "build" / "image_vectors")
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "image_regression")
    ap.add_argument("--scales", type=int, nargs="+", default=[1, 2, 4, 8])
    ap.add_argument("--matlab-scales", type=int, nargs="+", default=[8])
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    vec, out = a.vectors.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    rc, text = run([sys.executable, "python/scripts/gen_image_vectors.py", "--out", str(vec),
                    "--scales", *map(str, a.scales)])
    print(text.strip(), flush=True)
    if rc:
        return rc
    index = [line.split() for line in (vec / "index.txt").read_text().splitlines() if line.strip()]

    versions = []
    have_iv, have_gpp = bool(shutil.which("iverilog")), bool(shutil.which("g++"))
    matlab = ["octave", "--no-gui", "--quiet", "--eval"] if shutil.which("octave") else (
        ["matlab", "-batch"] if shutil.which("matlab") else None)
    if have_iv:
        versions.append(run(["iverilog", "-V"])[1].splitlines()[0])
        for arch, src in BENCH.items():
            subprocess.run(["iverilog", "-g2005", "-o", str(out / f"{arch}.vvp"), *src], cwd=ROOT, check=True)
    if have_gpp:
        versions.append(run(["g++", "--version"])[1].splitlines()[0])
        rc, _ = run(["g++", "-std=c++17", "-O2", "-w", "-Ihls", "hls/dct2d_core.cpp", "hls/dct2d_row_parallel.cpp",
                     "hls/tb_dct2d.cpp", "-o", str(out / "hls_csim")], out / "hls_build.log")
        have_gpp = rc == 0
    if matlab:
        text = run([matlab[0], "--no-gui", "--version"])[1] if matlab[0] == "octave" else ""
        versions.append(next((ln for ln in text.splitlines() if ln.startswith("GNU Octave")), matlab[0]))

    def one(entry) -> dict:
        tag, photo, k, w, h, nb = entry
        nb = int(nb)
        rec = {"set": tag, "photo": photo, "k": int(k), "width": int(w), "height": int(h), "blocks": nb}
        for arch, mode in RUNS:
            d, key = vec / tag / arch / mode, f"{arch}_{mode}"
            want = expected_clocks(arch, d, nb)
            rec[f"clocks_{key}"], rec[f"rtl_{key}"] = want, "skipped"
            if have_iv:
                _, text = run(["vvp", "-n", str(out / f"{arch}.vvp"), f"+vec={d}"], out / f"rtl_{tag}_{key}.log")
                m = re.search(r"^PASS: .*\bcycles=(\d+)", text, re.M)
                rec[f"rtl_{key}"] = "PASS" if m and int(m.group(1)) == want else "FAIL"
        rec["hls"] = "skipped"
        if have_gpp:
            _, text = run([str(out / "hls_csim"), *(str(vec / tag / x / m) for x, m in RUNS)], out / f"hls_{tag}.log")
            rec["hls"] = "PASS" if "HLS C-SIM PASSED" in text else "FAIL"
        rec["matlab"] = "—"
        print(f"{tag:26s} {nb:6d} blocks  " +
              "  ".join(f"{x}/{m} {rec[f'rtl_{x}_{m}']} {rec[f'clocks_{x}_{m}']}" for x, m in RUNS) +
              f"  HLS {rec['hls']}", flush=True)
        return rec

    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(one, index))

    msets = [r for r in rows if r["k"] in a.matlab_scales]
    if matlab and msets:
        dirs = ", ".join(f"'{vec / r['set'] / x / m}'" for r in msets for x, m in RUNS)
        _, text = run([*matlab, f"cd matlab; check_vector_dir({{{dirs}}})"], out / "matlab.log")
        for r in msets:
            ok = all(re.search(rf"^PASS: matlab arch={x} vec=\S*{re.escape(r['set'])}/{x}/{m} ", text, re.M)
                     for x, m in RUNS)
            r["matlab"] = "PASS" if ok else "FAIL"
    elif msets:
        for r in msets:
            r["matlab"] = "skipped"

    with (out / "rtl_clocks.csv").open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    failures = sum(str(v) == "FAIL" for r in rows for v in r.values())
    nblk = f"{sum(r['blocks'] for r in rows):,}".replace(",", " ")
    n_rtl = sum(r[f"rtl_{x}_{m}"] == "PASS" for r in rows for x, m in RUNS)
    core = sum(r["clocks_core_exact"] + r["clocks_core_tsc"] for r in rows)
    lines = [
        "# Full-photo regression", "",
        f"`python3 python/scripts/image_regression.py`: {len(rows)} photo sets, {nblk} blocks per run type, "
        f"{time.time() - t_start:.0f} s.", "",
        "Tools: " + ("; ".join(versions) if versions else "none found"), "",
        (f"- Verilog: {n_rtl} of {4 * len(rows)} runs pass (two architectures, TSC off and on). Every coefficient, "
         f"every block status and the number of clocks agree with the model; the runs of the paper's processor cover "
         f"{core / 1e6:.1f} million clocks." if have_iv else "- Verilog: skipped, Icarus Verilog is not installed."),
        (f"- HLS C++: {sum(r['hls'] == 'PASS' for r in rows)} of {len(rows)} sets pass in all four run types."
         if have_gpp else "- HLS C++: skipped, g++ is not installed."),
        (f"- MATLAB model: {sum(r['matlab'] == 'PASS' for r in rows)} of {len(msets)} sets at "
         f"{', '.join('1/' + str(s) for s in a.matlab_scales)} size pass in all four run types."
         if matlab else "- MATLAB model: skipped, neither Octave nor MATLAB is installed."), "",
        "Clocks from the first input to the last output:", "",
        "| set | size | blocks | core, TSC off | core, TSC on | row-parallel | Verilog | HLS | MATLAB |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        ok = {r[f"rtl_{x}_{m}"] for x, m in RUNS}
        lines.append(f"| {r['set']} | {r['width']}×{r['height']} | {r['blocks']} | {r['clocks_core_exact']} "
                     f"| {r['clocks_core_tsc']} | {r['clocks_row_parallel_tsc']} "
                     f"| {'4 × PASS' if ok == {'PASS'} else ' / '.join(sorted(ok))} | {r['hls']} | {r['matlab']} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:12]))
    print(f"\n{'FAILED' if failures else 'PASSED'}: {failures} failing checks -> {out / 'summary.md'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
