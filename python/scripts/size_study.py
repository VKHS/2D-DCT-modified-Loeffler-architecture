#!/usr/bin/env python3
"""Image-size study: 16 photos at 4 sizes through the paper's processor.

Every photo of loeffler2d.photos is centre-cropped to a multiple of 64 pixels and
area-averaged to 1/1, 1/2, 1/4 and 1/8 of that resolution.  Each of the 64 images
runs through the bit-accurate 12-bit core with the TSC unit off and with the
settings of the paper (0.005, step 0.001, maximum 0.010), and once more with the
first stage only.  Recorded: image quality, TSC decisions, arithmetic operations
and the clock cycles of the controller schedule.

    python3 python/scripts/size_study.py            # results/size_study.{csv,md}
    python3 python/scripts/size_study.py --quick    # 1/4 and 1/8 sizes only
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from loeffler2d import EXACT, CoreProcessor, TSCConfig, float_dct_image, psnr  # noqa: E402
from loeffler2d.codec import codec_psnr  # noqa: E402
from loeffler2d.core_model import stream_clocks  # noqa: E402
from loeffler2d.opcount import image_counts  # noqa: E402
from loeffler2d.paper import PROPOSED  # noqa: E402
from loeffler2d.photos import PHOTOS, SCALES, pyramid  # noqa: E402

F_CLK_HZ = PROPOSED.fmax_mhz * 1e6  # clock reported in the paper
SETTINGS = {"off": EXACT, "stage1": TSCConfig(skip=False), "tsc": TSCConfig()}
QUALITIES = (50, 75)


def study_image(img: np.ndarray) -> dict:
    ref = float_dct_image(img)
    row = {"width": img.shape[1], "height": img.shape[0], "blocks": img.size // 64}
    for q in QUALITIES:
        row[f"q{q}_float"] = codec_psnr(img, ref, q)[0]
    for tag, tsc in SETTINGS.items():
        proc = CoreProcessor(tsc)
        c, res = proc.forward(img)
        ops = image_counts(res.similar, res.skipped)
        row[f"psnr_{tag}"] = psnr(img, proc.inverse(c, img.shape))
        for q in QUALITIES:
            row[f"q{q}_{tag}"], nz = codec_psnr(img, c, q)
            row[f"nz{q}_{tag}"] = nz / img.size
        if tag == "off":
            row["max_err_off"] = float(np.abs(c - ref).max())
        else:
            row[f"similar_{tag}"] = 100.0 * res.similar[..., 1:].mean()
        row[f"skipped_{tag}"] = 100.0 * res.skipped.mean()
        row[f"mult_{tag}"] = ops["row_mult"] + ops["col_mult"]
        row[f"add_{tag}"] = ops["row_add"] + ops["col_add"]
        row[f"writes_{tag}"] = 100.0 * (~res.similar).mean()
        row[f"clocks_{tag}"] = stream_clocks(res.skipped.ravel())
    row["ms_tsc"] = 1e3 * row["clocks_tsc"] / F_CLK_HZ
    return row


def run(scales=SCALES) -> list[dict]:
    rows = []
    for photo in PHOTOS:
        for k, img in pyramid(photo.name, scales).items():
            t = time.time()
            r = {"photo": photo.name, "scale": f"1/{k}", "k": k, **study_image(img)}
            rows.append(r)
            print(f"{photo.name:22s} 1/{k}  {img.shape[1]:5d}x{img.shape[0]:<5d} similar {r['similar_tsc']:5.1f} %  "
                  f"skipped {r['skipped_tsc']:4.1f} %  q50 {r['q50_tsc'] - r['q50_off']:+.3f} dB  "
                  f"q75 {r['q75_tsc'] - r['q75_off']:+.3f} dB  ({time.time() - t:.1f} s)", flush=True)
    return rows


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})


def read_csv(path: Path) -> list[dict]:
    with path.open() as f:
        return [{k: (v if k in ("photo", "scale") else float(v)) for k, v in r.items()} for r in csv.DictReader(f)]


def markdown(rows: list[dict]) -> str:
    def mean(sub, key):
        return float(np.mean([r[key] for r in sub]))

    def loss(sub, q, tag="tsc"):
        return float(np.mean([r[f"q{q}_{tag}"] - r[f"q{q}_off"] for r in sub]))

    n = len(rows)
    below = {q: sum(r[f"q{q}_off"] - r[f"q{q}_tsc"] < 0.1 for r in rows) for q in QUALITIES}
    lines = [
        "# Image-size study",
        "",
        "`python3 python/scripts/size_study.py`: 16 photos, each centre-cropped to a multiple of 64 pixels and",
        "area-averaged to 1/2, 1/4 and 1/8, through the bit-accurate model of the paper's 12-bit processor. TSC",
        "settings of the paper: 0.005, step 0.001, maximum 0.010. Without the TSC unit a block takes 128 clocks,",
        f"176 multiplications and 464 additions. Times use the {PROPOSED.fmax_mhz} MHz clock of the paper.",
        "",
        f"Loss of the TSC unit below 0.1 dB: {below[50]} of {n} images at JPEG quality 50, {below[75]} of {n} at quality 75.",
        "",
        "## By resolution (mean of the photos)",
        "",
        "| scale | similar rows | blocks with rows 4..7 skipped | register-bank writes | mult / block | add / block "
        "| clocks / block | JPEG q50 ΔPSNR (dB) | JPEG q75 ΔPSNR (dB) | first stage only, q50 / q75 (dB) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for k in sorted({int(r["k"]) for r in rows}):
        sub = [r for r in rows if int(r["k"]) == k]
        clk = float(np.mean([(r["clocks_tsc"] - 16) / r["blocks"] for r in sub]))
        lines.append(
            f"| 1/{k} | {mean(sub, 'similar_tsc'):.1f} % | {mean(sub, 'skipped_tsc'):.1f} % | {mean(sub, 'writes_tsc'):.1f} % "
            f"| {mean(sub, 'mult_tsc'):.1f} | {mean(sub, 'add_tsc'):.1f} | {clk:.1f} | {loss(sub, 50):+.3f} "
            f"| {loss(sub, 75):+.3f} | {loss(sub, 50, 'stage1'):+.3f} / {loss(sub, 75, 'stage1'):+.3f} |")
    lines += [
        "",
        "## Every photo and size",
        "",
        "PSNR columns: TSC off / on. *Fixed-point loss* is the 12-bit core without TSC against a floating-point DCT.",
        "",
        "| photo | scale | size | blocks | similar rows | skipped blocks | PSNR (dB) | JPEG q50 (dB) | JPEG q75 (dB) "
        "| fixed-point loss q75 (dB) | clocks, TSC on | time (ms) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['photo']} | {r['scale']} | {int(r['width'])}×{int(r['height'])} | {int(r['blocks'])} "
            f"| {r['similar_tsc']:.1f} % | {r['skipped_tsc']:.1f} % | {r['psnr_off']:.2f} / {r['psnr_tsc']:.2f} "
            f"| {r['q50_off']:.2f} / {r['q50_tsc']:.2f} | {r['q75_off']:.2f} / {r['q75_tsc']:.2f} "
            f"| {r['q75_off'] - r['q75_float']:+.3f} | {int(r['clocks_tsc'])} | {r['ms_tsc']:.3f} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    ap.add_argument("--quick", action="store_true", help="only the 1/4 and 1/8 sizes")
    a = ap.parse_args()
    rows = run((4, 8) if a.quick else SCALES)
    stem = "size_study_quick" if a.quick else "size_study"
    write_csv(rows, a.out / f"{stem}.csv")
    (a.out / f"{stem}.md").write_text(markdown(rows))
    print(f"-> {a.out / stem}.csv, .md")


if __name__ == "__main__":
    main()
