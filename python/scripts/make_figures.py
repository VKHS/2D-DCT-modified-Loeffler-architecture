#!/usr/bin/env python3
"""Regenerate every figure of docs/figures.

    python3 python/scripts/make_figures.py                 # diagrams + measured plots
    python3 python/scripts/make_figures.py --vcd build/tb_dct2d_top.vcd   # + waveform, schedule
    python3 python/scripts/make_figures.py --only sizes    # size study (results/size_study.csv)

The waveform and schedule figures need a VCD of rtl/tb/tb_dct2d_top.v run with
the tsc vectors and +vcd (see scripts/run_rtl_sim.sh). The size-study figures
read results/size_study.csv (python/scripts/size_study.py) and, for the
throughput plot, the RTL cycle counts of the photo regression if present.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fig_analysis  # noqa: E402
import fig_diagrams  # noqa: E402
import fig_sizes  # noqa: E402
import plot_waveform  # noqa: E402

ROOT = HERE.parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "figures"))
    ap.add_argument("--vcd", default=None)
    ap.add_argument("--only", choices=("diagrams", "analysis", "sizes", "waveform"), default=None)
    ap.add_argument("--rtl-cycles", default=str(ROOT / "results" / "rtl_cycles.csv"),
                    help="rtl_cycles.csv of the photo regression (measured cycles for the throughput plot)")
    a = ap.parse_args()
    out = Path(a.out)
    if a.only in (None, "diagrams"):
        fig_diagrams.make_all(out)
        print("diagrams  ->", out)
    if a.only in (None, "analysis"):
        fig_analysis.make_all(out)
        print("analysis  ->", out)
    if a.only in (None, "sizes"):
        fig_sizes.make_all(out, measured=fig_sizes.measured_cycles(Path(a.rtl_cycles)))
        print("sizes     ->", out)
    if a.vcd:
        plot_waveform.main(a.vcd, str(out))
        print("waveform  ->", out)


if __name__ == "__main__":
    main()
