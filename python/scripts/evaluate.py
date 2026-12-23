#!/usr/bin/env python3
"""Quality and arithmetic of the processor models on the sample images (Markdown table).

    python3 python/scripts/evaluate.py                       # the paper's core and settings
    python3 python/scripts/evaluate.py --no-skip             # first TSC stage only
    python3 python/scripts/evaluate.py --arch row_parallel --t0 3 --tmax 12
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loeffler2d import EXACT, TSCConfig, float_dct_image, psnr  # noqa: E402
from loeffler2d.codec import codec_psnr  # noqa: E402
from loeffler2d.images import available_samples  # noqa: E402
from loeffler2d.opcount import image_counts  # noqa: E402
from loeffler2d.vectors import ARCHITECTURES  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arch", choices=list(ARCHITECTURES), default="core")
    ap.add_argument("--t0", type=int, default=5, help="default threshold, unit 0.001")
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--tmax", type=int, default=10)
    ap.add_argument("--no-skip", action="store_true", help="switch the second stage off")
    a = ap.parse_args()
    tsc = TSCConfig(t0=a.t0, step=a.step, tmax=a.tmax, skip=not a.no_skip)
    print(f"{a.arch}: threshold {a.t0 / 1000:.3f}, step {a.step / 1000:.3f}, maximum {a.tmax / 1000:.3f}, "
          f"second stage {'off' if a.no_skip else 'on'}\n")
    print("| image | size | max \\|F − F_float\\| | similar rows | rows 4..7 skipped | PSNR off / on (dB) "
          "| JPEG q50 off / on (dB) | JPEG q75 off / on (dB) | mult / add per block |")
    print("|---|---|---|---|---|---|---|---|---|")
    tot = []
    for name, img in available_samples().items():
        off, on = ARCHITECTURES[a.arch](EXACT), ARCHITECTURES[a.arch](tsc)
        c0, _ = off.forward(img)
        c1, res = on.forward(img)
        ops = image_counts(res.similar, res.skipped)
        q = [codec_psnr(img, c, quality)[0] for quality in (50, 75) for c in (c0, c1)]
        sim, skip = 100 * res.similar[..., 1:].mean(), 100 * res.skipped.mean()
        mult, add = ops["row_mult"] + ops["col_mult"], ops["row_add"] + ops["col_add"]
        tot.append((sim, skip, q[1] - q[0], q[3] - q[2], mult, add))
        print(f"| {name} | {img.shape[1]}×{img.shape[0]} | {np.abs(c0 - float_dct_image(img)).max():.2f} | {sim:.1f} % "
              f"| {skip:.1f} % | {psnr(img, off.inverse(c0, img.shape)):.2f} / {psnr(img, on.inverse(c1, img.shape)):.2f} "
              f"| {q[0]:.2f} / {q[1]:.2f} | {q[2]:.2f} / {q[3]:.2f} | {mult:.1f} / {add:.1f} |")
    m = np.mean(tot, axis=0)
    print(f"\nmean: similar rows {m[0]:.1f} %, blocks with rows 4..7 skipped {m[1]:.1f} %, JPEG q50 {m[2]:+.3f} dB, "
          f"q75 {m[3]:+.3f} dB, {m[4]:.1f} mult / {m[5]:.1f} add per block (TSC off: 176 / 464)")


if __name__ == "__main__":
    main()
