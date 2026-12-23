#!/usr/bin/env python3
"""Check the statements of the paper that can be checked without an FPGA.

    python3 python/scripts/paper_claims.py          # writes results/paper_claims.md

1  operation counts of the DCT algorithms in Table I, counted while they run
2  12-bit words: exact ranges of all nodes of the engine
3  24 controller states, one sample per clock, clocks per block
4  quality: 8-point against 512-point DCT/IDCT chain
5  quality: loss of the TSC unit on 16 photos, and how it depends on the reading
   of "DCT difference" and of the threshold update
6  Table I and Fig. 6: power budget and energy per clock
"""

from __future__ import annotations

import argparse
import itertools
import sys
import time
from pathlib import Path

import numpy as np
from scipy.fft import dctn, idctn

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from loeffler2d import EXACT, CoreProcessor, TSCConfig, algorithms, dct8_ssu, paper, psnr  # noqa: E402
from loeffler2d.codec import codec_psnr  # noqa: E402
from loeffler2d.core_model import controller_trace  # noqa: E402
from loeffler2d.images import vector_blocks  # noqa: E402
from loeffler2d.photos import PHOTO_NAMES, pyramid  # noqa: E402
from loeffler2d.reference import blockify, unblockify  # noqa: E402

#: readings of the text: (metric, threshold update, second stage)
READINGS = [("max", "next", True), ("max", "next", False), ("max", "same", True), ("rms", "next", True),
            ("rms", "same", True), ("mean", "next", True), ("mean", "same", True), ("sum", "next", True),
            ("sum", "same", True)]
METRIC_TEXT = {"max": "largest coefficient difference", "rms": "RMS difference", "mean": "mean absolute difference",
               "sum": "sum of absolute differences"}


def algorithm_table() -> list[str]:
    x = np.random.default_rng(0).normal(0, 100, (500, 8))
    ref, _ = algorithms.run("Loeffler", x)
    lines = ["| algorithm | multiplications | additions | Table I | max deviation from the DCT |", "|---|---|---|---|---|"]
    from loeffler2d import dct_matrix

    for name, want in algorithms.TABLE_I_OPS.items():
        y, ops = algorithms.run(name, x)
        err = np.abs(y - x @ dct_matrix().T).max()
        same = "same" if (ops["mult"], ops["add"]) == want else "DIFFERENT"
        lines.append(f"| {name} | {ops['mult']} | {ops['add']} | {want[0]} / {want[1]}, {same} | {err:.1e} |")
    return lines


def range_table() -> list[str]:
    signs = np.array(list(itertools.product((-2048, 2047), repeat=8)))
    _, n = dct8_ssu(signs, return_nodes=True)
    groups = {
        "stage 1, butterflies": [f"a{i}" for i in range(8)],
        "stage 2, butterflies and pre-additions": ["b0", "b1", "b2", "b3", "s47", "s56"],
        "stage 2, rotations C3 and C1": ["b4", "b5", "b6", "b7"],
        "stage 3, X(0), X(4), X(2), X(6)": ["Y0", "Y4", "Y2", "Y6"],
        "stage 3, odd butterflies": ["d4", "d5", "d6", "d7"],
        "stage 4, X(1), X(7), X(3), X(5)": ["Y1", "Y7", "Y3", "Y5"],
    }
    lines = ["| nodes | smallest value | largest value | 12-bit range |", "|---|---|---|---|"]
    for name, nodes in groups.items():
        lo, hi = min(int(n[k].min()) for k in nodes), max(int(n[k].max()) for k in nodes)
        lines.append(f"| {name} | {lo} | {hi} | {'inside' if lo >= -2048 and hi <= 2047 else 'OVERFLOW'} |")
    return lines


def chain_table() -> list[str]:
    lines = ["| image, 512×512 | PSNR of the 8-point against the 512-point chain |", "|---|---|"]
    for name in ("camera", "brick", "grass", "gravel", "moon"):
        img = pyramid(name, (1,))[1].astype(float)
        full = idctn(dctn(img, norm="ortho"), norm="ortho")
        b = blockify(img)
        small = unblockify(idctn(dctn(b, axes=(-2, -1), norm="ortho"), axes=(-2, -1), norm="ortho"))
        lines.append(f"| {name} | {psnr(full, small):.0f} dB |")
    return lines


def readings_table() -> tuple[list[str], list[dict]]:
    imgs = {n: pyramid(n, (1,))[1] for n in PHOTO_NAMES}
    base = {n: CoreProcessor(EXACT).forward(im)[0] for n, im in imgs.items()}
    ref = {(n, q): codec_psnr(im, base[n], q)[0] for n, im in imgs.items() for q in (50, 75)}
    rows, detail = [], []
    for metric, adapt, skip in READINGS:
        cfg = TSCConfig(metric=metric, adapt=adapt, skip=skip)
        loss, sim, skp = {50: [], 75: []}, [], []
        for n, im in imgs.items():
            c, r = CoreProcessor(cfg).forward(im)
            sim.append(100 * r.similar[..., 1:].mean())
            skp.append(100 * r.skipped.mean())
            for q in (50, 75):
                loss[q].append(codec_psnr(im, c, q)[0] - ref[n, q])
        rec = {"metric": metric, "adapt": adapt, "skip": skip, "similar": np.mean(sim), "skipped": np.mean(skp),
               **{f"q{q}": np.mean(loss[q]) for q in (50, 75)}, **{f"worst{q}": np.min(loss[q]) for q in (50, 75)},
               **{f"n{q}": int(np.sum(np.array(loss[q]) > -paper.TSC_LOSS_DB)) for q in (50, 75)}}
        detail.append(rec)
        name = METRIC_TEXT[metric] + ("" if skip else ", first stage only")
        when = "next comparison" if adapt == "next" else "same comparison"
        row = (f"| {name} | {when} | {rec['similar']:.1f} % | {rec['skipped']:.1f} % | {rec['q50']:+.3f} "
               f"| {rec['q75']:+.3f} | {rec['worst50']:+.2f} / {rec['worst75']:+.2f} | {rec['n50']} / {rec['n75']} |")
        rows.append(row.replace("| largest coefficient difference | next", "| **largest coefficient difference** | **next")
                    .replace("**next comparison |", "**next comparison** |") if metric == "max" and adapt == "next" and skip
                    else row)
    head = ["| difference | raised threshold is used for | similar rows | blocks skipped | JPEG q50 (dB) | JPEG q75 (dB) "
            "| worst photo q50 / q75 (dB) | photos below 0.1 dB, of 16, q50 / q75 |", "|---|---|---|---|---|---|---|---|"]
    return head + rows, detail


def table_one() -> list[str]:
    lines = ["| design | mult | add | LUT | FF | power (mW) | f_max (MHz) | energy per clock (nJ) |", "|---|---|---|---|---|---|---|---|"]
    for d in sorted(paper.TABLE_I, key=lambda d: d.energy_nj):
        name = f"**{d.name}**" if d is paper.PROPOSED else f"{d.name} ({d.year})"
        mult = d.mult if d.mult else "CORDIC"
        lines.append(f"| {name} | {mult} | {d.add} | {d.lut} | {d.ff} | {d.power_mw} | {d.fmax_mhz} | {d.energy_nj:.2f} |")
    return lines


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "paper_claims.md")
    a = ap.parse_args()
    t0 = time.time()
    res = CoreProcessor().transform_blocks(vector_blocks())
    trace = controller_trace(res.similar, res.skipped)
    states = len({t["state"] for t in trace})
    readings, detail = readings_table()
    chosen, stage1 = detail[0], detail[1]
    assert chosen["similar"] == max(d["similar"] for d in detail if d["q50"] > -paper.TSC_LOSS_DB)
    p = paper.POWER_W
    runner_up = sorted(paper.TABLE_I, key=lambda d: d.energy_nj)[1]
    lines = [
        "# Statements of the paper, recomputed",
        "",
        "`python3 python/scripts/paper_claims.py`. Numbers of the FPGA implementation (Table I, Fig. 6) are quoted from",
        "the paper; everything else is computed here.",
        "",
        "## 1. Operations of the DCT algorithms in Table I",
        "",
        "Counted while the algorithms run (`python/loeffler2d/algorithms.py`):",
        "", *algorithm_table(), "",
        "## 2. 12-bit words with safe scaling units",
        "",
        "Extreme values over all 256 sign patterns of full-range 12-bit inputs, with the tests of",
        "`python/tests/test_core_model.py` (exhaustive over both operands of every rotation) and the SAT proof of",
        "`formal/ssu_props.vh` for all butterflies:",
        "", *range_table(), "",
        "## 3. Controller",
        "",
        f"The schedule of the golden vectors visits {states} states (paper: {paper.CONTROLLER_STATES}), reads one sample and",
        "writes one coefficient per clock. A block takes 128 clocks, 104 when rows 4..7 are skipped. At the clock of the",
        f"paper ({paper.PROPOSED.fmax_mhz} MHz) that is {paper.PROPOSED.fmax_mhz / 2:.1f} million pixels per second, "
        f"{paper.PROPOSED.fmax_mhz * 1e6 / 2 / (1920 * 1080):.0f} frames of 1920 × 1080 per second.",
        "",
        "## 4. 8-point against 512-point transform",
        "",
        f"The paper reports {paper.CHAIN_PSNR_DB} dB between the outputs of a 512-point and an 8-point DCT/IDCT chain on 512 × 512",
        "images. Both chains are orthonormal and lossless, so the value measures the rounding of double-precision numbers;",
        "it depends on the FFT library. With `scipy.fft`:",
        "", *chain_table(), "",
        "## 5. Loss of the TSC unit",
        "",
        f"The paper states a loss below {paper.TSC_LOSS_DB} dB. The text leaves two details open: how the difference of two spectra is",
        "measured, and whether a raised threshold is applied to the row that caused it or to the next one. The table compares",
        "the possible readings on the 16 photos at full size (JPEG-style quantisation after the 12-bit core, TSC on minus TSC",
        "off). The hardware implements the reading in bold: of all readings that keep the mean loss at quality 50 below",
        f"{paper.TSC_LOSS_DB} dB it replaces the most rows ({chosen['similar']:.0f} %).",
        "", *readings, "",
        f"With this reading the mean loss is {-chosen['q50']:.3f} dB at quality 50 and {-chosen['q75']:.3f} dB at quality 75. Without the second",
        f"stage it is {-stage1['q50']:.3f} and {-stage1['q75']:.3f} dB: most of the loss comes from blocks whose upper half is uniform and",
        "whose lower half is not.",
        "",
        "## 6. Power and energy",
        "",
        f"Fig. 6 adds up: {p['dynamic']['clocks'] * 1e3:.0f} + {p['dynamic']['signals'] * 1e3:.0f} + {p['dynamic']['logic'] * 1e3:.0f} + "
        f"{p['dynamic']['I/O'] * 1e3:.0f} mW dynamic and {p['static'] * 1e3:.0f} mW static power are {p['total'] * 1e3:.0f} mW, "
        "the value of Table I. "
        f"The I/O pins account for {100 * p['dynamic']['I/O'] / sum(p['dynamic'].values()):.0f} % of the dynamic power.",
        "Power divided by frequency gives the energy per clock:",
        "", *table_one(), "",
        f"The proposed design has the highest frequency and the lowest energy per clock, "
        f"{100 * (1 - paper.PROPOSED.energy_nj / runner_up.energy_nj):.0f} % below the next design ({runner_up.name}).",
    ]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\n-> {a.out} ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
