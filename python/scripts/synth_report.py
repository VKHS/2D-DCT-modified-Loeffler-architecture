#!/usr/bin/env python3
"""Tables and figure from the Yosys reports of scripts/make_artifacts.sh.

    python3 python/scripts/synth_report.py                      # Markdown on stdout
    python3 python/scripts/synth_report.py --out results/synthesis.md
    python3 python/scripts/synth_report.py --figure docs/figures/resources.png

Reports in artifacts/synthesis/: <design>_stat.txt (cells after technology mapping,
hierarchy kept), <design>_lc.txt (estimated logic cells), <design>_timing.txt
(static timing analysis without routing), <design>_ecp5.txt (place and route).
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESIGNS = {
    "core_lut": "processor of the paper, multipliers in LUTs",
    "core_dsp": "processor of the paper, multipliers in DSP48E1",
    "row_parallel": "row-parallel variant, multipliers in DSP48E1",
}
AXIS = "processor of the paper with AXI4-Stream ports, multipliers in LUTs"
#: module name -> label
MODULES = {
    "core_dct_engine": "DCT engine", "core_ssu": "DCT engine", "loeffler_dct8": "DCT engine",
    "core_tsc": "TSC unit", "tsc_unit": "TSC unit",
    "core_register_bank": "register bank / transpose buffer", "transpose_buffer": "register bank / transpose buffer",
    "core_controller": "controller", "dct2d_controller": "controller",
    "dct2d_core_top": "top level", "dct2d_top": "top level", "dct2d_axis": "top level", "axis_buffer": "top level",
}
ORDER = ["DCT engine", "TSC unit", "register bank / transpose buffer", "controller", "top level"]
GROUPS = {
    "LUT": ("LUT1", "LUT2", "LUT3", "LUT4", "LUT5", "LUT6"),
    "FF": ("FDRE", "FDSE", "FDCE", "FDPE"),
    "CARRY4": ("CARRY4",),
    "MUXF7/8": ("MUXF7", "MUXF8"),
    "RAM64M": ("RAM64M",),
    "DSP48E1": ("DSP48E1",),
}


def _name(text: str) -> str:
    """core_tsc from $paramod\\core_tsc\\W=..., $paramod$<hash>\\core_tsc or core_tsc."""
    return next((m for m in MODULES if re.search(rf"(^|\\){m}(\\|$)", text)), text)


def _instances(body: dict[str, str], tree: str) -> dict[str, int]:
    """Number of instances of every module from the indented hierarchy."""
    copies: dict[str, int] = {}
    stack: list[tuple[int, int]] = []
    for line in tree.splitlines():
        m = re.match(r"^( +)(\S+)\s+(\d+)$", line)
        if not m or m.group(2) not in body:
            continue
        depth, count = len(m.group(1)), int(m.group(3))
        while stack and stack[-1][0] >= depth:
            stack.pop()
        n = count * (stack[-1][1] if stack else 1)
        stack.append((depth, n))
        copies[m.group(2)] = copies.get(m.group(2), 0) + n
    return copies


def parse_stat(path: Path) -> dict[str, dict[str, int]]:
    """{module label or 'total': {cell type: count}}; a module counts as often as it is instantiated."""
    parts = re.split(r"^=== (.+?) ===$", path.read_text(), flags=re.M)
    body = dict(zip(parts[1::2], parts[2::2]))
    tree = body.pop("design hierarchy")
    copies = _instances(body, tree)

    def cells(text: str) -> dict[str, int]:
        return {c: int(n) for c, n in re.findall(r"^ +([A-Z][A-Z0-9_]+) +(\d+) *$", text, flags=re.M)}

    out: dict[str, dict[str, int]] = {label: {} for label in ORDER}
    for name, text in body.items():
        into = out[MODULES[_name(name)]]
        for c, n in cells(text).items():
            into[c] = into.get(c, 0) + n * copies.get(name, 0)
    out["total"] = cells(tree)
    return out


def parse_inventory(path: Path) -> dict[str, dict[str, int]]:
    """Word-level operators per module label: multipliers, adders / subtractors, comparators, register bits."""
    parts = re.split(r"^=== (.+?) ===$", path.read_text(), flags=re.M)
    body = dict(zip(parts[1::2], parts[2::2]))
    copies = _instances(body, body.pop("design hierarchy"))
    out = {label: dict.fromkeys(("multipliers", "adders", "comparators", "register bits"), 0) for label in ORDER}
    for name, text in body.items():
        into, n = out[MODULES[_name(name)]], copies.get(name, 0)
        for op, width, count in re.findall(r"^ +\$([a-z]+)_(\d+) +(\d+) *$", text, flags=re.M):
            w, k = int(width), n * int(count)
            if op == "mul" and w >= 16:                      # the narrow one is the index of the threshold table
                into["multipliers"] += k
            elif op in ("add", "sub") and w >= 11:
                into["adders"] += k
            elif op in ("lt", "gt", "le", "ge"):
                into["comparators"] += k
            elif op in ("dff", "dffe", "sdff", "sdffe", "sdffce", "adff", "adffe"):
                into["register bits"] += k * w
    return out


def grouped(cells: dict[str, int]) -> dict[str, int]:
    return {g: sum(cells.get(c, 0) for c in members) for g, members in GROUPS.items()}


def estimated_cells(path: Path) -> int:
    return int(re.findall(r"Estimated number of LCs:\s+(\d+)", path.read_text())[-1])


def logic_delay(path: Path) -> float | None:
    """Latest arrival time in ns, None without a report."""
    m = re.search(r"Latest arrival time in '\S+' is (\d+)", path.read_text()) if path.exists() else None
    return int(m.group(1)) / 1000 if m else None


def route_report(path: Path) -> dict | None:
    """Frequencies of the seeds and cells of a nextpnr run, None without a report."""
    if not path.exists():
        return None
    text = path.read_text()
    cells = {k: int(n) for k, n in re.findall(r"^(\w[\w ]*?):\s+(\d+)/", text, flags=re.M)}
    return {"MHz": sorted(float(f) for f in re.findall(r"^seed \d+: ([\d.]+) MHz", text, flags=re.M)), **cells}


def markdown(src: Path) -> str:
    version = (src / "version.txt").read_text().split(" (")[0].strip()
    lines = [
        "# Synthesis with open tools", "",
        f"{version}, `synth_xilinx -family xc7`, hierarchy kept, no placement: `bash scripts/make_artifacts.sh`, then",
        "`python3 python/scripts/synth_report.py`. *LUT* counts LUT cells before packing; *estimated LCs* is the estimate of",
        "Yosys after packing. The *logic delay* is the longest register-to-register path without routing (carry chains and",
        "distributed RAM carry no delay in the cell library of Yosys).", "",
        "| design | LUT | estimated LCs | FF | CARRY4 | RAM64M | DSP48E1 | logic delay |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for d, text in (*DESIGNS.items(), ("axis", AXIS)):
        g = grouped(parse_stat(src / f"{d}_stat.txt")["total"])
        delay = logic_delay(src / f"{d}_timing.txt")
        lines.append(f"| {text} | {g['LUT']} | {estimated_cells(src / f'{d}_lc.txt')} | {g['FF']} | {g['CARRY4']} | {g['RAM64M']} "
                     f"| {g['DSP48E1']} | {f'{delay:.2f} ns' if delay else '—'} |")
    lines += ["| *paper, Vivado 2018.2 after implementation* | *1190* | | *1304* | | | | *4.83 ns with routing* |", ""]
    for d, text in DESIGNS.items():
        mods = parse_stat(src / f"{d}_stat.txt")
        cols = [c for c in GROUPS if grouped(mods["total"])[c]]
        lines += [f"## {text[0].upper() + text[1:]}", "", "| module | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
        for label in [*ORDER, "total"]:
            g = grouped(mods[label])
            lines.append(f"| {f'**{label}**' if label == 'total' else label} | " + " | ".join(str(g[c]) for c in cols) + " |")
        lines.append("")
    routed = {d: route_report(src / f"{d}_ecp5.txt") for d in DESIGNS}
    if all(routed.values()):
        lines += ["## Placed and routed with open tools", "",
                  "Lattice ECP5-25F, speed grade 8, with Yosys and nextpnr, three seeds. The device family is not the one of the",
                  "paper; the numbers show that the RTL routes on another FPGA and how the designs compare.", "",
                  "| design | LUT4 | FF | multipliers 18 × 18 | maximum frequency |", "|---|---|---|---|---|"]
        for d, text in DESIGNS.items():
            r = routed[d]
            lines.append(f"| {text.replace('DSP48E1', 'DSP blocks')} | {r.get('Total LUT4s', 0)} | {r.get('Total DFFs', 0)} "
                         f"| {r.get('MULT18X18D', 0)} | {r['MHz'][0]:.0f} … {r['MHz'][-1]:.0f} MHz |")
        lines.append("")
    lines += ["## Operators and registers before mapping", "",
              "Word-level operators from the inventories: multipliers, adders and subtractors of 11 bits or more, comparators,",
              "register bits. Memories are not in the register bits: register bank 64 × 12 bit with its address table 8 × 3 bit,",
              "transpose buffer 64 × 13 bit.", ""]
    for d, text in (("core", "Processor of the paper"), ("row_parallel", "Row-parallel variant")):
        inv = parse_inventory(src / f"{d}_inventory.txt")
        cols = list(next(iter(inv.values())))
        lines += [f"| {text} | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
        lines += [f"| {m} | " + " | ".join(str(inv[m][c]) for c in cols) + " |" for m in ORDER]
        lines += ["| **total** | " + " | ".join(str(sum(inv[m][c] for m in ORDER)) for c in cols) + " |", ""]
    return "\n".join(lines).rstrip() + "\n"


def figure(src: Path, out: Path) -> None:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import figstyle as fs
    from figstyle import INK, S, plt, save

    fs.setup()
    rows = [("core_lut", "paper's processor\nmultipliers in LUTs"), ("core_dsp", "paper's processor\nmultipliers in DSP slices"),
            ("row_parallel", "row-parallel variant\nmultipliers in DSP slices")]
    fig, axs = plt.subplots(1, 2, figsize=(16, 3.7))
    fig.subplots_adjust(wspace=0.06)
    for ax, kind, title in zip(axs, ("LUT", "FF"), ("a  LUT cells (before packing)", "b  flip-flops")):
        top = max(grouped(parse_stat(src / f"{d}_stat.txt")["total"])[kind] for d, _ in rows)
        for i, (d, _) in enumerate(rows):
            mods, left = parse_stat(src / f"{d}_stat.txt"), 0
            for j, m in enumerate(ORDER):
                v = grouped(mods[m])[kind]
                ax.barh(i, v, left=left, height=0.62, color=S[j], edgecolor="white", linewidth=2, label=m if i == 0 else None)
                if v > 0.045 * top:
                    ax.text(left + v / 2, i, str(v), ha="center", va="center", fontsize=8.8, color=INK if j else "white")
                left += v
            dsp = grouped(mods["total"])["DSP48E1"]
            ax.text(left + 0.012 * top, i, f"{left}" + (f"  + {dsp} DSP48E1" if dsp and kind == "LUT" else ""), va="center", fontsize=9.5,
                    color=INK, fontweight="bold")
        ax.set_yticks(range(3), [t for _, t in rows] if kind == "LUT" else [""] * 3)
        for lab in ax.get_yticklabels():
            lab.set_color(INK)
        ax.invert_yaxis()
        ax.set_xlim(0, (1.42 if kind == "LUT" else 1.15) * top)
        ax.grid(axis="y", visible=False)
        ax.set_xlabel("cells")
        ax.set_title(title)
    fig.legend(*axs[0].get_legend_handles_labels(), ncol=5, loc="lower center", bbox_to_anchor=(0.5, -0.14), fontsize=9.2, handlelength=1.2)
    save(fig, out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reports", type=Path, default=ROOT / "artifacts" / "synthesis")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--figure", type=Path)
    a = ap.parse_args()
    text = markdown(a.reports)
    if a.out:
        a.out.write_text(text)
    else:
        print(text)
    if a.figure:
        figure(a.reports, a.figure)


if __name__ == "__main__":
    main()
