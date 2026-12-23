"""One photo through the bit-accurate model of the processor.

    python3 -m loeffler2d photo.jpg                       # what the TSC unit does with it
    python3 -m loeffler2d photo.jpg --map decisions.png   # similar rows blue, skipped blocks orange
    python3 -m loeffler2d photo.jpg --vectors build/photo # test vectors for rtl/tb/tb_core.v
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

from . import EXACT, CoreProcessor, TSCConfig
from .codec import codec_psnr
from .core_model import stream_clocks
from .photos import to_luma
from .processor import BlockResult
from .reference import blockify
from .vectors import write_set

F_CLK = 207e6  # clock frequency reported in the paper
BENCH_BLOCKS = 32768  # capacity of rtl/tb/tb_core.v


def read_photo(path) -> np.ndarray:
    """8-bit luma, cropped to whole blocks."""
    im = Image.open(path)
    img = to_luma(np.asarray(im if im.mode in ("L", "RGB") else im.convert("RGB")))
    h, w = (n // 8 * 8 for n in img.shape)
    if not h * w:
        raise SystemExit("the photo is smaller than one block")
    return img[:h, :w]


def decision_map(img: np.ndarray, res: BlockResult) -> np.ndarray:
    """RGB image: blue = similar rows (stronger = more), orange = rows 4..7 skipped."""
    n = res.similar.sum(-1)
    alpha = np.where(res.skipped, 0.8, np.where(n > 0, 0.2 + 0.5 * n / 7, 0.0))
    color = np.where(res.skipped[..., None], (244, 114, 48), (37, 125, 224))
    up = np.ones((8, 8, 1))
    a = np.kron(alpha[..., None], up)
    return np.rint(np.kron(color, up) * a + img[..., None] * (1 - a)).astype(np.uint8)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="loeffler2d", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photo", type=Path)
    ap.add_argument("--t0", type=int, default=5, help="start threshold in units of 0.001 (default 5)")
    ap.add_argument("--step", type=int, default=1, help="step after a stored row (default 1)")
    ap.add_argument("--tmax", type=int, default=10, help="largest threshold (default 10)")
    ap.add_argument("--no-skip", action="store_true", help="second stage off")
    ap.add_argument("--quality", type=int, nargs="+", default=[50, 75], help="JPEG qualities (default 50 75)")
    ap.add_argument("--map", type=Path, metavar="PNG", help="write the decisions as an image")
    ap.add_argument("--vectors", type=Path, metavar="DIR", help="write the photo as test vectors for the RTL")
    a = ap.parse_args(argv)

    tsc = TSCConfig(t0=a.t0, step=a.step, tmax=a.tmax, skip=not a.no_skip)
    img = read_photo(a.photo)
    coefs, res = CoreProcessor(tsc).forward(img)
    exact, _ = CoreProcessor(EXACT).forward(img)
    clocks = stream_clocks(res.skipped)
    print(f"{a.photo.name}: {img.shape[1]} x {img.shape[0]} pixels, {res.skipped.size} blocks")
    print(f"similar rows      {100 * res.similar[..., 1:].mean():6.1f} %")
    print(f"skipped blocks    {100 * res.skipped.mean():6.1f} %")
    print(f"bank writes saved {100 * res.similar.mean():6.1f} %")
    print(f"clocks            {clocks:8d}  = {F_CLK / clocks:.0f} frames per second at {F_CLK / 1e6:.0f} MHz")
    for q in a.quality:
        on, off = codec_psnr(img, coefs, q)[0], codec_psnr(img, exact, q)[0]
        print(f"JPEG quality {q:3d}  {on:6.2f} dB, TSC unit off {off:.2f} dB, change {on - off:+.2f} dB")
    if a.map:
        Image.fromarray(decision_map(img, res)).save(a.map)
        print(f"decisions -> {a.map}")
    if a.vectors:
        if res.skipped.size > BENCH_BLOCKS:
            raise SystemExit(f"the test bench holds {BENCH_BLOCKS} blocks, use a photo of up to 2 megapixels")
        write_set(a.vectors, blockify(img).reshape(-1, 8, 8), "core", tsc)
        print(f"test vectors -> {a.vectors}")


if __name__ == "__main__":
    main()
