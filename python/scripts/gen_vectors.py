#!/usr/bin/env python3
"""Generate the golden vectors in vectors/ used by every test bench."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from loeffler2d.images import ladder_blocks, vector_blocks  # noqa: E402
from loeffler2d.vectors import ARCHITECTURES, LADDERS, MODES, write_engine_set, write_set  # noqa: E402


def main() -> None:
    common = vector_blocks()
    for arch, proc in ARCHITECTURES.items():
        for name, tsc in {**MODES, **LADDERS}.items():
            blocks = ladder_blocks(proc(tsc), tsc) if name in LADDERS else common
            r = write_set(ROOT / "vectors" / arch / name, blocks, arch, tsc, write_csv=name in MODES)
            print(f"{arch}/{name}: {len(blocks)} blocks, {int(r.similar[:, 1:].sum())} similar rows, "
                  f"{int(r.skipped.sum())} blocks with rows 4..7 skipped")
        write_engine_set(ROOT / "vectors" / arch / "engine", arch)
        print(f"{arch}/engine: 512 vectors")


if __name__ == "__main__":
    main()
