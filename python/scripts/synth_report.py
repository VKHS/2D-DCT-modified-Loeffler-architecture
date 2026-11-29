#!/usr/bin/env python3
"""Tables and figure from the Yosys reports in artifacts/synthesis/.

    python3 python/scripts/synth_report.py            # Markdown tables on stdout
    python3 python/scripts/synth_report.py --figure docs/figures/resources_xc7.png

The reports come from scripts/make_artifacts.sh (Yosys synth_xilinx -family xc7,
hierarchy kept; word-level statistics before technology mapping).
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORDER = ["row engine", "column engine", "TSC unit", "transpose buffer", "controller", "top level"]
GROUPS = {
    "LUT": ("LUT1", "LUT2", "LUT3", "LUT4", "LUT5", "LUT6"),
    "FF": ("FDRE", "FDSE", "FDCE", "FDPE"),
    "SRL": ("SRL16E", "SRLC32E"),
    "CARRY4": ("CARRY4",),
    "DSP48E1": ("DSP48E1",),
    "MUXF7/8": ("MUXF7", "MUXF8"),
    "INV": ("INV",),
}


def parse_stat(path: Path) -> dict[str, dict[str, int]]:
    """{module label: {cell type: count}} for every module of a Yosys `stat` report."""
    mods: dict[str, dict[str, int]] = {}
    parts = re.split(r"^=== (.+?) ===$", path.read_text(), flags=re.M)
    for name, body in zip(parts[1::2], parts[2::2]):
        if name == "design hierarchy":
            label = "total"
        else:
            m = re.search(r"Number of port bits:\s+(\d+)", body)
            ports = int(m.group(1)) if m else 0
            if "loeffler_dct8" in name:
                label = "row engine" if ports < 220 else "column engine"
            elif "tsc_unit" in name:
                label = "TSC unit"
            elif "transpose_buffer" in name:
                label = "transpose buffer"
            elif "dct2d_controller" in name:
                label = "controller"
            elif name == "dct2d_top":
                label = "top level"
            else:
                label = name
        cells = {c: int(n) for c, n in re.findall(r"^\s{5}([A-Z][A-Z0-9_]+)\s+(\d+)\s*$", body, flags=re.M)}
        mods[label] = cells
    return mods


def grouped(cells: dict[str, int]) -> dict[str, int]:
    return {g: sum(cells.get(c, 0) for c in members) for g, members in GROUPS.items()}


def markdown(mods) -> str:
    cols = list(GROUPS)
    lines = ["| module | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for label in ORDER + ["total"]:
        g = grouped(mods[label])
        name = f"**{label}**" if label == "total" else label
        lines.append(f"| {name} | " + " | ".join(str(g[c]) for c in cols) + " |")
    io = mods["total"]
    lines.append("")
    lines.append(f"I/O buffers: {io.get('IBUF', 0)} IBUF, {io.get('OBUF', 0)} OBUF, {io.get('BUFG', 0)} BUFG.")
    return "\n".join(lines)


def figure(mods, out: Path) -> None:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import figstyle as fs
    from figstyle import INK, INK2, S, plt, save

    fs.setup()
    kinds = ["LUT", "FF", "CARRY4", "DSP48E1"]
    fig, ax = plt.subplots(figsize=(13.5, 3.9))
    for i, kind in enumerate(kinds):
        vals = [grouped(mods[m])[kind] for m in ORDER]
        tot = sum(vals)
        left = 0.0
        for j, (m, v) in enumerate(zip(ORDER, vals)):
            share = 100.0 * v / tot if tot else 0.0
            ax.barh(i, share, left=left, color=S[j], height=0.62, edgecolor="white", linewidth=2,
                    label=m if i == 0 else None)
            if share >= 7:
                ax.text(left + share / 2, i, f"{v}", ha="center", va="center", fontsize=8.8,
                        color="white" if j in (0, 5, 6) else INK)
            left += share
        ax.text(101.5, i, f"{tot}", va="center", fontsize=9.5, color=INK, fontweight="bold")
    ax.set_yticks(range(len(kinds)))
    ax.set_yticklabels([f"{k}" for k in kinds])
    ax.invert_yaxis()
    ax.set_xlim(0, 108)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("share of the processor (%) · bold: total cells")
    ax.grid(axis="y", visible=False)
    ax.legend(ncol=6, loc="lower left", bbox_to_anchor=(0.0, 1.0), fontsize=9, handlelength=1.2,
              columnspacing=1.4)
    ax.set_title("Where the resources go: Yosys synth_xilinx (xc7) per module of dct2d_top", pad=30)
    fig.text(0.0, -0.04, "Cell counts after technology mapping with hierarchy kept "
             "(artifacts/synthesis/stat_xc7.txt); numbers in a segment are cells of that module.",
             fontsize=8.6, color=INK2)
    save(fig, out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stat", type=Path, default=ROOT / "artifacts" / "synthesis" / "stat_xc7.txt")
    ap.add_argument("--figure", type=Path, default=None)
    a = ap.parse_args()
    mods = parse_stat(a.stat)
    print(markdown(mods))
    if a.figure:
        figure(mods, a.figure)
        print(f"-> {a.figure}")


if __name__ == "__main__":
    main()
