#!/usr/bin/env python3
"""Full-photo regression of the Verilog RTL, the HLS C++ and the MATLAB model.

Every photo of the size study at every size (64 sets, 123 505 blocks per mode)
runs through the Verilog test bench (Icarus Verilog) in both modes, and the
cycle count of every run is checked against 8 cycles per block + 25. The HLS
C++ (g++) runs every set as well, and the MATLAB model (Octave or MATLAB) the
sets at 1/8 size. A tool that is not installed is skipped.

    python3 python/scripts/image_regression.py
    python3 python/scripts/image_regression.py --scales 4 8 --matlab-scales 8

Results in build/image_regression/: summary.md, rtl_cycles.csv, one log per run.
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RTL = ["rtl/loeffler_dct8.v", "rtl/tsc_unit.v", "rtl/transpose_buffer.v", "rtl/dct2d_controller.v",
       "rtl/dct2d_top.v"]
FILL_CYCLES = 25
MODES = ("exact", "tsc")


def run(cmd, log: Path | None = None, cwd: Path = ROOT, timeout: int = 3600) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    if log is not None:
        log.write_text(p.stdout)
    return p.returncode, p.stdout


def rtl_run(vec: Path, out: Path, tag: str, nb: int, mode: str) -> dict:
    d = vec / tag / mode
    binary = out / f"tb_{tag}_{mode}.vvp"
    cmd = ["iverilog", "-g2005", f"-Ptb_dct2d_top.NB={nb}",
           f'-DVEC_ROWS="{d / "input_rows.hex"}"', f'-DVEC_COLS="{d / "expected_cols.hex"}"',
           f'-DVEC_STATUS="{d / "expected_status.hex"}"', "-o", str(binary), "rtl/tb/tb_dct2d_top.v", *RTL]
    if mode == "tsc":
        cmd.insert(2, "-DMODE_TSC")
    rc, text = run(cmd, out / f"rtl_{tag}_{mode}.build.log")
    if rc != 0:
        return {"result": "FAIL (build)"}
    rc, text = run(["vvp", "-n", str(binary)], out / f"rtl_{tag}_{mode}.log")
    binary.unlink(missing_ok=True)
    m = re.search(r"^PASS: .*$", text, re.M)
    if not m:
        return {"result": "FAIL"}
    kv = dict(re.findall(r"(\w+)=(\d+)", m.group(0)))
    r = {"result": "PASS", **{k: int(kv[k]) for k in ("first_input_cycle", "first_output_cycle",
                                                       "last_output_cycle", "cycles")}}
    if r["cycles"] != 8 * nb + FILL_CYCLES:
        r["result"] = "FAIL (cycles)"
    return r


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vectors", type=Path, default=ROOT / "build" / "image_vectors")
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "image_regression")
    ap.add_argument("--scales", type=int, nargs="+", default=[1, 2, 4, 8])
    ap.add_argument("--matlab-scales", type=int, nargs="+", default=[8])
    ap.add_argument("--no-generate", action="store_true", help="reuse existing vector sets")
    a = ap.parse_args()
    vec, out = a.vectors.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    if not a.no_generate:
        rc, text = run([sys.executable, "python/scripts/gen_image_vectors.py", "--out", str(vec),
                        "--scales", *map(str, a.scales)])
        print(text.strip())
        if rc:
            return rc
    index = [line.split() for line in (vec / "index.txt").read_text().splitlines() if line.strip()]

    have_iv = bool(shutil.which("iverilog") and shutil.which("vvp"))
    have_gpp = bool(shutil.which("g++"))
    matlab = ["octave", "--no-gui", "--quiet", "--eval"] if shutil.which("octave") else (
        ["matlab", "-batch"] if shutil.which("matlab") else None)
    versions = []
    if have_iv:
        versions.append(run(["iverilog", "-V"])[1].splitlines()[0])
    if have_gpp:
        versions.append(run(["g++", "--version"])[1].splitlines()[0])
        rc, _ = run(["g++", "-std=c++17", "-O2", "-Wall", "-Wno-unknown-pragmas", "-Wno-unused-label", "-Ihls",
                     "hls/dct2d_loeffler.cpp", "hls/tb_dct2d_loeffler.cpp", "-o", str(out / "hls_csim")],
                    out / "hls_build.log")
        have_gpp = rc == 0
    if matlab:
        if matlab[0] == "octave":
            text = run(["octave", "--no-gui", "--version"])[1]
            versions.append(next((ln for ln in text.splitlines() if ln.startswith("GNU Octave")), "GNU Octave"))
        else:
            versions.append("MATLAB")

    rows, failures = [], 0
    for tag, photo, k, w, h, nb in index:
        nb = int(nb)
        rec = {"set": tag, "photo": photo, "k": int(k), "width": int(w), "height": int(h), "blocks": nb}
        for mode in MODES:
            r = rtl_run(vec, out, tag, nb, mode) if have_iv else {"result": "skipped"}
            rec[f"rtl_{mode}"] = r["result"]
            rec[f"cycles_{mode}"] = r.get("cycles", "")
            rec[f"first_out_{mode}"] = r.get("first_output_cycle", "")
            rec[f"first_in_{mode}"] = r.get("first_input_cycle", "")
            failures += r["result"].startswith("FAIL")
        if have_gpp:
            rc, text = run([str(out / "hls_csim"), str(vec / tag)], out / f"hls_{tag}.log")
            rec["hls"] = "PASS" if "HLS C-SIM PASSED" in text else "FAIL"
            failures += rec["hls"] == "FAIL"
        else:
            rec["hls"] = "skipped"
        rec["matlab"] = "—"
        rows.append(rec)
        print(f"{tag:26s} {nb:6d} blocks  RTL {rec['rtl_exact']}/{rec['rtl_tsc']} "
              f"cycles {rec['cycles_exact']}/{rec['cycles_tsc']}  HLS {rec['hls']}", flush=True)

    msets = [r for r in rows if r["k"] in a.matlab_scales]
    if matlab and msets:
        dirs = ", ".join(f"'{vec / r['set']}'" for r in msets)
        rc, text = run([*matlab, f"cd matlab; check_vector_dir({{{dirs}}})"], out / "matlab.log",
                       timeout=7200)
        for r in msets:
            ok = all(re.search(rf"^PASS: matlab set=\S*{re.escape(r['set'])} mode={m} ", text, re.M) for m in MODES)
            r["matlab"] = "PASS" if ok else "FAIL"
            failures += not ok
    elif msets:
        for r in msets:
            r["matlab"] = "skipped"

    with (out / "rtl_cycles.csv").open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    nblk = sum(r["blocks"] for r in rows)
    n_rtl = sum(r[f"rtl_{m}"] == "PASS" for r in rows for m in MODES)
    lines = [
        "# Full-photo regression",
        "",
        f"Generated by `python3 python/scripts/image_regression.py` in {time.time() - t_start:.0f} s: "
        f"{len(rows)} photo sets, {nblk:,} blocks per mode.".replace(f"{nblk:,}", f"{nblk:,}".replace(",", " ")),
        "",
        "Tools: " + "; ".join(versions) if versions else "Tools: none found",
        "",
        (f"- Verilog RTL (`rtl/tb/tb_dct2d_top.v`): {n_rtl} of {2 * len(rows)} runs pass; every passing run "
         f"takes 8 × blocks + {FILL_CYCLES} cycles from the first row in to the last column out."
         if have_iv else "- Verilog RTL: skipped, Icarus Verilog is not installed."),
        (f"- HLS C++ (`hls/`): {sum(r['hls'] == 'PASS' for r in rows)} of {len(rows)} sets pass in both modes."
         if have_gpp else "- HLS C++: skipped, g++ is not installed."),
        (f"- MATLAB model (`matlab/check_vector_dir.m`): {sum(r['matlab'] == 'PASS' for r in rows)} of "
         f"{len(msets)} sets at {', '.join('1/' + str(s) for s in a.matlab_scales)} size pass in both modes."
         if matlab else "- MATLAB model: skipped, neither Octave nor MATLAB is installed."),
        "",
        "| set | size | blocks | RTL exact | RTL tsc | cycles (both modes) | 8 × blocks + 25 | HLS | MATLAB |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        cyc = r["cycles_exact"] if r["cycles_exact"] == r["cycles_tsc"] else f"{r['cycles_exact']} / {r['cycles_tsc']}"
        lines.append(f"| {r['set']} | {r['width']}×{r['height']} | {r['blocks']} | {r['rtl_exact']} | {r['rtl_tsc']} "
                     f"| {cyc} | {8 * r['blocks'] + FILL_CYCLES} | {r['hls']} | {r['matlab']} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:9]))
    print(f"\n{'FAILED' if failures else 'PASSED'}: {failures} failing checks -> {out / 'summary.md'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
