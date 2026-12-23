#!/usr/bin/env python3
"""Switching activity of the paper's processor with the TSC unit off and on.

The dynamic power of the clocked logic follows the number of bits that toggle.
This script simulates rtl/core with 128 x 128 pixel crops of photos, once with
the TSC unit off and once with the settings of the paper, and counts from the
VCD dump, clock by clock:

    register toggles   bits of every register that change at a clock edge
    bank writes        words written to the register bank, and the bits they change

    python3 python/scripts/switching_activity.py              # needs iverilog
    python3 python/scripts/switching_activity.py --photos moon brick --crop 64

Result: results/switching_activity.{csv,md}.  Toggle counts carry no weights for
wire length or fan-out, so they rank the modules but are not a power estimate.
"""

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "python"), str(Path(__file__).resolve().parent)]

from loeffler2d.photos import load_photo  # noqa: E402
from loeffler2d.reference import blockify  # noqa: E402
from loeffler2d.vectors import MODES, write_set  # noqa: E402
from vcd import edges  # noqa: E402

SCOPE = "tb_core.dut"
#: photos from many similar rows to none
PHOTOS = ("moon", "retina", "rocket", "camera", "coffee", "gravel")
#: registers of rtl/core by function
REGISTERS = {
    "input register x": ["x"],
    "engine P1..P7": ["u_engine." + n for n in (
        "v a0 a1 a2 a3 a4 a5 a6 a7 b0 b1 b2 b3 s47 s56 t4 t5 t6 t7 p3k p3a p3b p1k p1a p1b y0 y4 s23 u2 u3 "
        "b4 b5 b6 b7 pek pea peb d4 d5 d6 d7 y2 y6 y1 y7 pr3 pr5 y3 y5").split()],
    "kept spectrum": ["kept"],
    "TSC unit": ["u_tsc.low_q", "u_tsc.big_q", "u_tsc.limit", "u_tsc.early_ok", "u_tsc.thr", "u_tsc.top_similar"],
    "controller, address generator": ["state", "u_ctrl.a_row", "u_ctrl.a_col", "u_ctrl.a_idx", "u_ctrl.b_row",
                                      "u_ctrl.b_col", "u_ctrl.b_drop", "u_ctrl.b_idx", "u_ctrl.c_is_col", "u_ctrl.c_idx",
                                      "u_bank.line", "u_bank.rd_line", "drop_cnt", "blk_similar", "blk_skipped"],
}
BANK = "register bank"
MODULES = [*REGISTERS, BANK]
WRITE = ("rst", "ce", "c_row", "bank_line", "order", "write_word")


def count(vcd: Path) -> dict[str, float]:
    """Toggles per module, bank writes and clocks of one dump."""
    module = {n: m for m, names in REGISTERS.items() for n in names}
    out = {m: 0 for m in MODULES}
    out |= {"bank writes": 0, "clocks": 0}
    last: dict[str, int] = {}
    bank = [0] * 64
    for value, changed in edges(vcd, [*module, *WRITE], SCOPE):
        if value["rst"] != 0:
            continue
        out["clocks"] += 1
        for n in changed:
            if n in module and value[n] is not None:
                out[module[n]] += (value[n] ^ last.get(n, value[n])).bit_count()
                last[n] = value[n]
        if value["ce"] and value["c_row"]:
            cell = 8 * value["bank_line"] + value["order"]
            out[BANK] += (bank[cell] ^ value["write_word"]).bit_count()
            out["bank writes"] += 1
            bank[cell] = value["write_word"]
    return out


def crop(name: str, size: int) -> np.ndarray:
    img = load_photo(name)
    h, w = img.shape
    size = min(size, h // 8 * 8, w // 8 * 8)
    y, x = (h - size) // 2 // 8 * 8, (w - size) // 2 // 8 * 8
    return img[y:y + size, x:x + size]


def simulate(d: Path) -> Path:
    exe, dump = ROOT / "build" / "tb_core_activity.vvp", d / "core.vcd"
    if not exe.exists():
        subprocess.run(["iverilog", "-g2005", "-o", str(exe), "rtl/tb/tb_core.v", "rtl/tb/core_monitor.v", "-f",
                        "rtl/core/files.f"], cwd=ROOT, check=True)
    text = subprocess.run(["vvp", "-n", str(exe), f"+vec={d}", f"+vcd={dump}"], cwd=ROOT, capture_output=True,
                          text=True).stdout
    if "PASS" not in text:
        raise RuntimeError(text)
    return dump


def change(off: float, on: float) -> str:
    """Relative change in percent with a typographic minus, 0.0 without a sign."""
    p = round(100 * (on / off - 1), 1)
    return f"{p:+.1f} %".replace("-", "−") if p else "0.0 %"


def markdown(rows: list[dict]) -> str:
    n = len(rows)
    total = {k: sum(r[f"total_{k}"] for r in rows) for k in MODES}
    lines = [
        "# Switching activity",
        "",
        "`python3 python/scripts/switching_activity.py`: register bits that toggle per 8×8 block in the RTL of the paper's",
        f"processor, counted clock by clock in the simulation of {rows[0]['size']} × {rows[0]['size']} pixel crops. TSC off / on",
        "with the settings of the paper.",
        "",
        "| photo | similar rows | skipped blocks | " + " | ".join(MODULES) + " | all registers | change | bank words written |",
        "|---|---|---|" + "---|" * (len(MODULES) + 3),
    ]
    for r in rows:
        cells = [f"{r[f'{m}_exact']:.0f} / {r[f'{m}_tsc']:.0f}" for m in MODULES]
        lines.append(f"| {r['photo']} | {r['similar']:.0f} % | {r['skipped']:.0f} % | " + " | ".join(cells) +
                     f" | {r['total_exact']:.0f} / {r['total_tsc']:.0f} | "
                     f"{change(r['total_exact'], r['total_tsc'])} | {r['writes_exact']:.0f} / {r['writes_tsc']:.0f} |")
    share = {m: 100 * sum(r[f"{m}_exact"] for r in rows) / total["exact"] for m in MODULES}
    top = max(share, key=share.get)
    lines += [
        "",
        f"Mean of the {n} photos: {total['exact'] / n:.0f} toggles per block without and {total['tsc'] / n:.0f} with the TSC unit "
        f"({change(total['exact'], total['tsc'])}). {share[top]:.0f} % of the toggles are in {top}.",
        "",
        "Similar rows still pass the engine, because the comparison needs their DCT. The saving comes from the words that are",
        "not written, from equal samples in the column pass and from the rows that are not computed at all in skipped blocks.",
        "",
        "The counts have no weights for wire length and fan-out: they show where activity goes away, not how many mW.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--photos", nargs="+", default=list(PHOTOS))
    ap.add_argument("--crop", type=int, default=128)
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    ap.add_argument("--work", type=Path, default=ROOT / "build" / "activity")
    ap.add_argument("--reuse", action="store_true", help="use the dumps that are already in the work folder")
    a = ap.parse_args()
    rows = []
    for photo in a.photos:
        blocks = blockify(crop(photo, a.crop)).reshape(-1, 8, 8)
        rec = {"photo": photo, "size": int(np.sqrt(64 * len(blocks))), "blocks": len(blocks)}
        for mode, tsc in MODES.items():
            d = a.work / photo / mode
            res = write_set(d, blocks, "core", tsc)
            c = count(d / "core.vcd" if a.reuse else simulate(d))
            for m in MODULES:
                rec[f"{m}_{mode}"] = c[m] / len(blocks)
            rec[f"total_{mode}"] = sum(c[m] for m in MODULES) / len(blocks)
            rec[f"writes_{mode}"] = c["bank writes"] / len(blocks)
            if mode == "tsc":
                rec["similar"] = 100 * res.similar[:, 1:].mean()
                rec["skipped"] = 100 * res.skipped.mean()
        rows.append(rec)
        print(f"{photo:10s} similar {rec['similar']:5.1f} %  toggles per block {rec['total_exact']:7.0f} -> "
              f"{rec['total_tsc']:7.0f} ({change(rec['total_exact'], rec['total_tsc'])})", flush=True)
    a.out.mkdir(parents=True, exist_ok=True)
    with (a.out / "switching_activity.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.3f}" if isinstance(v, float) else v) for k, v in r.items()})
    (a.out / "switching_activity.md").write_text(markdown(rows))
    print(f"-> {a.out / 'switching_activity.md'}")


if __name__ == "__main__":
    main()
