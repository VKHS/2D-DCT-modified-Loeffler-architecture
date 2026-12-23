#!/usr/bin/env python3
"""Social preview of the repository, 1280 x 640 pixels: docs/social_preview.png.

    python3 python/scripts/fig_social.py

GitHub shows it with every link once it is uploaded in Settings > General > Social preview.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "python"), str(Path(__file__).resolve().parent)]
import figstyle as fs  # noqa: E402
from fig_animation import VALUE, shade  # noqa: E402

from loeffler2d import CoreProcessor  # noqa: E402
from loeffler2d.__main__ import decision_map  # noqa: E402
from loeffler2d.images import available_samples  # noqa: E402
from loeffler2d.reference import blockify  # noqa: E402

plt = fs.plt
W, H = 1280, 640
BACK, TEXT, SOFT, BLUE = "#11161d", "#ffffff", "#b4bfcc", "#4b97ee"


def make(out: Path) -> None:
    fs.setup()
    img = available_samples()["camera"]
    res = CoreProcessor().transform_blocks(blockify(img))
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=BACK)

    def axes(x, y, w, h):
        ax = fig.add_axes((x / W, y / H, w / W, h / H))
        ax.axis("off")
        return ax

    axes(660, 0, 620, 640).imshow(decision_map(img, res)[:496, 16:496], extent=(0, 620, 0, 640), aspect="auto", interpolation="lanczos")
    over = axes(0, 0, W, H)
    over.set_xlim(0, W)
    over.set_ylim(0, H)
    over.text(56, 540, "2-D DCT processor", fontsize=39, fontweight="bold", color=TEXT, va="center")
    over.text(58, 474, "on one modified Loeffler engine", fontsize=24, color=SOFT, va="center")

    # one block: pixels -> engine -> coefficients
    b = blockify(img)
    n = res.similar.sum(-1)
    y, x = max(np.argwhere((n >= 3) & ~res.skipped), key=lambda p: b[tuple(p)].std())
    side, y0 = 150, 228
    axes(58, y0, side, side).imshow(b[y, x], cmap="gray", vmin=0, vmax=255)
    axes(434, y0, side, side).imshow(shade(res.words[y, x]), cmap=VALUE, vmin=-1, vmax=1)
    over.add_patch(FancyBboxPatch((254, y0 + 27), 134, side - 54, boxstyle="round,pad=0,rounding_size=12", fc="#1d2b3d", ec=BLUE, lw=2.4))
    over.text(321, y0 + side / 2 + 13, "DCT", fontsize=19, fontweight="bold", color=TEXT, ha="center", va="center")
    over.text(321, y0 + side / 2 - 17, "11 mult · 29 add", fontsize=11.5, color=SOFT, ha="center", va="center")
    for a in ((212, 250), (392, 430)):
        over.add_patch(FancyArrowPatch((a[0], y0 + side / 2), (a[1], y0 + side / 2), arrowstyle="-|>", mutation_scale=20, color=SOFT, lw=2.4,
                                       shrinkA=0, shrinkB=0))
    over.text(58, 150, "Verilog · HLS · Python · MATLAB", fontsize=22, fontweight="bold", color=TEXT, va="center")
    over.text(58, 100, "bit-exact, with a demo in the browser", fontsize=19, color=SOFT, va="center")
    fig.savefig(out, dpi=100, facecolor=BACK)
    plt.close(fig)


if __name__ == "__main__":
    make(ROOT / "docs" / "social_preview.png")
