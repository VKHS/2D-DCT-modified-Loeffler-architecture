#!/usr/bin/env python3
"""Regenerate every figure of docs/figures.

    python3 python/scripts/make_figures.py                    # everything
    python3 python/scripts/make_figures.py --only diagrams    # one group

Groups
    diagrams    block diagrams of both architectures
    results     paper results, TSC decisions and quality, accuracy, savings, photos
    sizes       size study (results/size_study.csv), frame rate (results/rtl_clocks.csv)
    waveforms   timing diagrams from build/tb_core.vcd, tb_row_parallel.vcd and tb_axis.vcd,
                written by DCT_VCD=1 bash scripts/run_rtl_sim.sh; skipped without them
    synthesis   cells per module from artifacts/synthesis
    animation   the processor at work (processor.gif)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import fig_animation  # noqa: E402
import fig_core  # noqa: E402
import fig_results  # noqa: E402
import fig_row_parallel  # noqa: E402
import fig_sizes  # noqa: E402
import fig_waveform  # noqa: E402
import synth_report  # noqa: E402


def diagrams(out: Path) -> None:
    fig_core.make_all(out)
    fig_row_parallel.make_all(out)


def waveforms(out: Path) -> None:
    fig_waveform.make_all(out, *(ROOT / "build" / f"tb_{n}.vcd" for n in ("core", "row_parallel", "axis")))


def synthesis(out: Path) -> None:
    synth_report.figure(ROOT / "artifacts" / "synthesis", out / "resources.png")


def animation(out: Path) -> None:
    fig_animation.make(out / "processor.gif")


GROUPS = {"diagrams": diagrams, "results": fig_results.make_all, "sizes": fig_sizes.make_all, "waveforms": waveforms,
          "synthesis": synthesis, "animation": animation}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "figures")
    ap.add_argument("--only", choices=tuple(GROUPS), nargs="+", default=list(GROUPS))
    a = ap.parse_args()
    for name in a.only:
        GROUPS[name](a.out)
        print(f"{name:10s} -> {a.out}", flush=True)


if __name__ == "__main__":
    main()
