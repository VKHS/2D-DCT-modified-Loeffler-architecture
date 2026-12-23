#!/usr/bin/env python3
"""Random regression: random blocks, random TSC settings, random stalls.

Every round draws TSC settings over their whole range (enable, second stage, t0,
step and maximum 0..15) and a mixture of blocks that reaches all paths of the
TSC unit, computes the expected words with the Python models and runs

    rtl/core           Icarus Verilog, random stalls on both streams, a third of
                       the rounds with random resets, a third without stalls so
                       that the number of clocks is checked
    rtl/row_parallel   Icarus Verilog, random gaps between rows
    hls/               g++, both designs

    python3 python/scripts/random_regression.py                   # 40 rounds, 400 blocks each
    python3 python/scripts/random_regression.py --rounds 200 --seed 7
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from loeffler2d import TSCConfig  # noqa: E402
from loeffler2d.vectors import ARCHITECTURES, write_set  # noqa: E402

BENCH = {
    "core": ["rtl/tb/tb_core.v", "rtl/tb/core_monitor.v", "-f", "rtl/core/files.f"],
    "row_parallel": ["rtl/tb/tb_row_parallel.v", "-f", "rtl/row_parallel/files.f"],
}


def random_blocks(rng: np.random.Generator, n: int) -> np.ndarray:
    """Noise, flat, repeated rows with and without small changes, ramps, edges."""
    out = np.empty((n, 8, 8), dtype=np.int64)
    for i in range(n):
        rows = np.tile(rng.integers(0, 256, 8), (8, 1))
        kind = rng.integers(0, 8)
        if kind == 0:
            b = rng.integers(0, 256, (8, 8))
        elif kind == 1:
            b = np.full((8, 8), rng.integers(0, 256))
        elif kind == 2:
            b = rows
        elif kind == 3:
            b = rows + rng.integers(-2, 3, (8, 8))
        elif kind == 4:
            b = rows + rng.integers(-1, 2, (8, 8)) * (rng.random((8, 1)) < 0.5)
        elif kind == 5:
            b = rng.integers(40, 200) + np.rint(np.arange(8)[:, None] * rng.normal(0, 2)) + np.zeros((8, 8))
        elif kind == 6:
            b = rng.choice([0, 255], (8, 8))
        else:
            b = rows.copy()
            b[rng.integers(1, 8):] = rng.integers(0, 256, 8)
        out[i] = np.clip(b, 0, 255)
    return out


def random_settings(rng: np.random.Generator, k: int) -> TSCConfig:
    if k == 0:
        return TSCConfig()                                 # the paper
    t0, step, tmax = (int(v) for v in rng.integers(0, 16, 3))
    return TSCConfig(enable=bool(rng.random() < 0.9), t0=t0, step=step, tmax=tmax, skip=bool(rng.random() < 0.7))


def run(cmd) -> str:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=3600).stdout


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rounds", type=int, default=40)
    ap.add_argument("--blocks", type=int, default=400)
    ap.add_argument("--seed", type=int, default=2019)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "random")
    a = ap.parse_args()
    shutil.rmtree(a.out, ignore_errors=True)
    a.out.mkdir(parents=True)
    t0 = time.time()

    have_iv = bool(shutil.which("iverilog"))
    have_gpp = bool(shutil.which("g++"))
    if have_iv:
        for arch, src in BENCH.items():
            subprocess.run(["iverilog", "-g2005", "-o", str(a.out / f"{arch}.vvp"), *src], cwd=ROOT, check=True)
    if have_gpp:
        subprocess.run(["g++", "-std=c++17", "-O2", "-w", "-DDCT_CHECK_WIDTHS", "-Ihls", "hls/dct2d_core.cpp",
                        "hls/dct2d_row_parallel.cpp", "hls/tb_dct2d.cpp", "-o", str(a.out / "hls_csim")],
                       cwd=ROOT, check=True)

    def one(k: int) -> dict:
        rng = np.random.default_rng([a.seed, k])
        cfg, blocks = random_settings(rng, k), random_blocks(rng, a.blocks)
        rec = {"round": k, "cfg": cfg, "fail": []}
        dirs = []
        for arch in ARCHITECTURES:
            d = a.out / f"{k}" / arch
            res = write_set(d, blocks, arch, cfg)
            dirs.append(str(d))
            rec[arch] = (int(res.similar[:, 1:].sum()), int(res.skipped.sum()))
            args = [f"+vec={d}", f"+seed={int(rng.integers(1, 1 << 20))}"]
            if k % 3:
                args.append(f"+stall_in={int(rng.integers(5, 80))}")
                if arch == "core":
                    args.append(f"+stall_out={int(rng.integers(5, 80))}")
            if k % 3 == 1:
                args.append(f"+resets={int(rng.integers(5, 30))}")
            if have_iv:
                text = run(["vvp", "-n", str(a.out / f"{arch}.vvp"), *args])
                if not re.search(r"^PASS", text, re.M):
                    rec["fail"].append(f"{arch} {' '.join(args)}: {text.strip()[:400]}")
        if have_gpp:
            text = run([str(a.out / "hls_csim"), *dirs])
            if "HLS C-SIM PASSED" not in text:
                rec["fail"].append(f"hls: {text.strip()[:400]}")
        if not rec["fail"]:
            shutil.rmtree(a.out / f"{k}")
        return rec

    with ThreadPoolExecutor(a.jobs) as pool:
        recs = list(pool.map(one, range(a.rounds)))
    fails = [f for r in recs for f in r["fail"]]
    n = a.rounds * a.blocks
    tools = ", ".join(t for t, h in (("Verilog", have_iv), ("HLS C++", have_gpp)) if h) or "no simulator found"
    lines = [
        "# Random regression", "",
        f"`python3 python/scripts/random_regression.py --rounds {a.rounds}`: random blocks, TSC settings and stall patterns.",
        f"{a.rounds} rounds, seed {a.seed}: {n} blocks through both architectures ({tools}); "
        f"{len(fails)} failures, {time.time() - t0:.0f} s.", "",
        "| | core | row_parallel |", "|---|---|---|",
        "| similar rows | " + " | ".join(str(sum(r[x][0] for r in recs)) for x in ARCHITECTURES) + " |",
        "| blocks with rows 4..7 skipped | " + " | ".join(str(sum(r[x][1] for r in recs)) for x in ARCHITECTURES) + " |",
    ]
    (a.out / "summary.md").write_text("\n".join(lines + [""] + fails) + "\n")
    print("\n".join(lines + fails))
    print("FAILED" if fails else "PASSED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
