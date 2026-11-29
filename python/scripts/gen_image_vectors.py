#!/usr/bin/env python3
"""Golden vectors of every photo and size of the size study (full-photo regression).

    python3 python/scripts/gen_image_vectors.py                       # all 16 photos x 4 sizes
    python3 python/scripts/gen_image_vectors.py --scales 8 --photos retina camera

Writes <out>/<photo>_<k>/{exact,tsc}/ in the format of vectors/ (without the CSV
copy) and <out>/index.txt with one line per set: name photo k width height blocks.
The blocks of a photo are in raster order, rows of a block top to bottom.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from loeffler2d.photos import PHOTO_NAMES, SCALES, pyramid  # noqa: E402
from loeffler2d.reference import blockify  # noqa: E402
from loeffler2d.vectors import MODES, generate_mode  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "image_vectors")
    ap.add_argument("--scales", type=int, nargs="+", default=list(SCALES))
    ap.add_argument("--photos", nargs="+", default=list(PHOTO_NAMES))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    index = []
    total = 0
    t0 = time.time()
    for name in a.photos:
        for k, img in pyramid(name, tuple(a.scales)).items():
            tag = f"{name}_{k}"
            blocks = blockify(img).reshape(-1, 8, 8)
            for mode in MODES:
                generate_mode(a.out / tag, blocks, mode, write_csv=False)
            index.append(f"{tag} {name} {k} {img.shape[1]} {img.shape[0]} {len(blocks)}")
            total += len(blocks)
    (a.out / "index.txt").write_text("\n".join(index) + "\n")
    print(f"{len(index)} sets, {total} blocks per mode -> {a.out} ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
