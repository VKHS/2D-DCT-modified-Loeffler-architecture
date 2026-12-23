"""Figures drawn from the VCD dumps of the test benches.

    vvp build/tb_core.vvp         +vec=vectors/core/tsc         +vcd=build/tb_core.vcd
    vvp build/tb_row_parallel.vvp +vec=vectors/row_parallel/tsc +vcd=build/tb_row_parallel.vcd
    vvp build/tb_axis.vvp         +vec=vectors/core/tsc +frame=2 +vcd=build/tb_axis.vcd

(DCT_VCD=1 bash scripts/run_rtl_sim.sh writes all three.)
"""

from __future__ import annotations

import sys
from itertools import islice
from pathlib import Path

import numpy as np
from matplotlib.patches import Polygon, Rectangle

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import figstyle as fs  # noqa: E402
from figstyle import INK, INK2, ROLE, S, SURF, arrow, block, poly, reg_glyph, save  # noqa: E402
from vcd import edges  # noqa: E402

from loeffler2d import CoreProcessor  # noqa: E402
from loeffler2d.core_model import OUTPUT_ORDER, block_clocks  # noqa: E402
from loeffler2d.images import vector_blocks  # noqa: E402

plt = fs.plt
GROUP_COLOR = {0: ROLE["io"], 1: ROLE["out"], 2: ROLE["tsc"]}


def read(vcd: Path, names, scope: str, first: int, count: int) -> dict[str, list]:
    """Values of ``count`` clocks, the first one ``first`` clocks after the first accepted input."""
    start = {"tb_core.dut": ("px_valid", "px_ready"), "tb_row_parallel.dut": ("in_valid", "in_valid"),
             "tb_axis.dut": ("s_axis_tvalid", "s_axis_tready")}[scope]
    stream = (dict(v) for v, _ in edges(vcd, [*names, *start], scope))
    for v in stream:
        if v[start[0]] == 1 and v[start[1]] == 1:
            break
    rows = [v, *islice(stream, first + count - 1)][first:first + count]
    return {n: [r[n] for r in rows] for n in names}


def signed(v: int, bits: int = 12) -> int:
    return v - (1 << bits) if v >> (bits - 1) else v


class Timing:
    """Timing diagram: one row per signal, clocks on the x axis."""

    def __init__(self, n_rows: int, n_clocks: int, width: float = 17.0, row: float = 0.40, label: float = 9.2):
        self.n, self.clocks, self.h, self.y = n_rows, n_clocks, 0.62, n_rows
        self.fig, self.ax = plt.subplots(figsize=(width, row * n_rows + 1.0))
        self.label = label
        self.ax.set_xlim(-0.1, n_clocks)
        self.ax.set_ylim(-0.25, n_rows + 0.05)
        self.ax.set_yticks([])
        self.ax.grid(visible=False)
        for side in ("left", "bottom"):
            self.ax.spines[side].set_visible(False)

    def _row(self, name: str) -> float:
        self.y -= 1
        self.ax.text(-0.5, self.y + self.h / 2, name, ha="right", va="center", fontsize=self.label, color=INK)
        return self.y

    def bit(self, name: str, v, color=None):
        y, color = self._row(name), color or S[0]
        v = [int(x or 0) for x in v]
        xs = np.repeat(np.arange(len(v) + 1), 2)[1:-1]
        self.ax.plot(xs, y + self.h * np.repeat(v, 2), color=color, lw=1.4)
        for c, x in enumerate(v):
            if x:
                self.ax.add_patch(Rectangle((c, y), 1, self.h, fc=color, alpha=0.14, ec="none"))

    def bus(self, name: str, v, text=str, color=lambda v: ("#eef4fd", S[0]), fs_=7.4, merge=True):
        """``None`` entries draw an idle line."""
        y, c = self._row(name), 0
        while c < len(v):
            e = c + 1
            while merge and e < len(v) and v[e] == v[c]:
                e += 1
            if v[c] is None:
                while e < len(v) and v[e] is None:
                    e += 1
                self.ax.plot([c, e], [y + self.h / 2] * 2, color=fs.AXIS, lw=1.0)
            else:
                fc, ec = color(v[c])
                d = 0.14
                self.ax.add_patch(Polygon([(c, y + self.h / 2), (c + d, y + self.h), (e - d, y + self.h),
                                           (e, y + self.h / 2), (e - d, y), (c + d, y)], closed=True, fc=fc, ec=ec, lw=0.9))
                self.ax.text((c + e) / 2, y + self.h / 2, text(v[c]), ha="center", va="center", fontsize=fs_, color=INK)
            c = e


def core_waveform(vcd: Path, out: Path, block: int = 37, groups: tuple[int, int] = (1, 9)):
    """The clocks around a skip: rows 1..3 of the block are similar, rows 4..7 differ."""
    skipped = CoreProcessor().transform_blocks(vector_blocks()).skipped
    start = int(block_clocks(skipped[:block]).sum())
    n = 8 * (groups[1] - groups[0])
    names = ["state", "px_data", "px_valid", "px_ready", "a_row", "a_col", "a_idx", "b_row", "b_col", "u_ctrl.b_drop", "b_idx",
             "y_valid", "dec_en", "similar", "skip", "blk_thr", "u_tsc.low_q", "u_tsc.big_q", "c_row", "c_col", "bank_line",
             "order", "coef_valid", "coef_u", "coef_v", "coef_data", "dropping", "start_row", "start_col", "last"]
    d = read(vcd, names, "tb_core.dut", start + 8 * groups[0], n)

    def vec(row, col, idx, drop=None):
        out_ = []
        for i in range(n):
            if d[row][i]:
                out_.append(f"r{d[idx][i]}")
            elif d[col][i]:
                out_.append(f"c{OUTPUT_ORDER[d[idx][i]]}")
            else:
                out_.append("r4 dropped" if drop and d[drop][i] else None)
        return out_

    def vector_color(v):
        return ROLE["tsc"] if "dropped" in v else (("#e2eefc", fs.BLUE[550]) if v[0] == "r" else ROLE["out"])

    distance = []
    for i in range(n):
        if d["dec_en"][i]:
            low = [(d["u_tsc.low_q"][i] >> (5 * k)) & 31 for k in range(8)]
            distance.append("> 31" if d["u_tsc.big_q"][i] else str(max(low)))
        else:
            distance.append(None)
    from loeffler2d.core_model import CoreConfig
    from loeffler2d.tsc import threshold_table

    ti = threshold_table(CoreConfig().row_lsb)
    t = Timing(18, n, row=0.42)
    label = {0: "00 start", 1: "01 write", 2: "10 no write"}
    t.bus("state group", [(i // 8, s >> 3) for i, s in enumerate(d["state"])], text=lambda v: label[v[1]],
          color=lambda v: GROUP_COLOR[v[1]], fs_=8.4)
    t.bus("state j", [(s >> 3, s & 7) for s in d["state"]], text=lambda v: str(v[1]), color=lambda v: GROUP_COLOR[v[0]],
          merge=False)
    t.bus("slot A, read", vec("a_row", "a_col", "a_idx"), color=vector_color, fs_=8.4)
    px = [v if d["px_valid"][i] and d["px_ready"][i] else None for i, v in enumerate(d["px_data"])]
    taken = [("drop " if d["dropping"][i] else "") + f"{v}" if v is not None else None for i, v in enumerate(px)]
    t.bus("px_data", taken, text=lambda v: v.replace("drop ", ""), merge=False, fs_=6.4,
          color=lambda v: ROLE["warn"] if v.startswith("drop") else ("#eef4fd", S[0]))
    t.bit("engine start", [a or b for a, b in zip(d["start_row"], d["start_col"])])
    t.bus("slot B, compute", vec("b_row", "b_col", "b_idx", "u_ctrl.b_drop"), color=vector_color, fs_=8.4)
    t.bit("all outputs complete", d["y_valid"])
    t.bus("max |y − kept|", distance, fs_=6.4, merge=False, color=lambda v: ROLE["tsc"])
    t.bus("limit TI[thr]", [ti[v] if d["b_row"][i] else None for i, v in enumerate(d["blk_thr"])], fs_=7.6,
          color=lambda v: ROLE["ctrl"])
    t.bit("similar", [a and b for a, b in zip(d["similar"], d["dec_en"])], color=S[1])
    t.bit("skip", d["skip"], color=S[1])
    t.bit("load kept", [a and (c or (b and not s)) for a, b, c, s in zip(d["last"], d["b_row"], d["b_col"], d["similar"])])
    writes = [f"{d['bank_line'][i]}:{d['order'][i]}" if d["c_row"][i] else None for i in range(n)]
    t.bus("bank write, line:u", writes, merge=False, fs_=6.4, color=lambda v: ROLE["mem"])
    t.bit("dropping pixels", d["dropping"], color=S[3])
    t.bit("coef_valid", d["coef_valid"], color=S[5])
    cv = [d["coef_valid"][i] == 1 for i in range(n)]
    t.bus("coef_u", [d["coef_u"][i] if cv[i] else None for i in range(n)], color=lambda v: ROLE["out"])
    t.bus("coef_v", [d["coef_v"][i] if cv[i] else None for i in range(n)], color=lambda v: ROLE["out"], merge=False)
    t.bus("coef_data", [signed(d["coef_data"][i]) if cv[i] else None for i in range(n)], color=lambda v: ROLE["out"],
          merge=False, fs_=6.0)
    ax = t.ax
    for g in range(0, n + 1, 8):
        ax.axvline(g, color="#d3d3d3", lw=0.8, zorder=0)
    ax.set_xticks(range(0, n + 1, 8))
    ax.set_xticklabels([str(8 * groups[0] + g) for g in range(0, n + 1, 8)])
    ax.set_xlabel("clock of the block (a vertical line every eight clocks)")
    ax.set_title("RTL simulation: rows 1, 2 and 3 are similar, the skip drops row 4 and starts the columns", pad=10)
    save(t.fig, out)


def row_parallel_schedule(vcd: Path, out: Path, clocks: int = 48):
    names = ["in_valid", "ctl_in_row", "row_v", "row_tag", "tsc_v", "tsc_row", "ctl_rd_valid", "ctl_rd_col", "col_v",
             "out_valid", "out_col"]
    d = read(vcd, names, "tb_row_parallel.dut", 0, clocks)
    streams = [("rows in", "in_valid", "ctl_in_row", "r"), ("row engine out", "row_v", "row_tag", "r"),
               ("TSC out, buffer write", "tsc_v", "tsc_row", "r"), ("buffer read, columns", "ctl_rd_valid", "ctl_rd_col", "c"),
               ("column engine out", "col_v", None, "c"), ("coefficient columns out", "out_valid", "out_col", "c")]
    fig, ax = plt.subplots(figsize=(17, 3.9))
    for i, (label, valid, index, kind) in enumerate(streams):
        y, count = len(streams) - 1 - i, 0
        ax.text(-0.5, y, label, ha="right", va="center", fontsize=9.4, color=INK)
        for c in range(clocks):
            if d[valid][c] != 1:
                continue
            b, k = count // 8, count % 8 if index is None else d[index][c]
            count += 1
            ax.add_patch(Rectangle((c + 0.05, y - 0.36), 0.9, 0.72, fc=S[b] if b < 4 else "#d9d9d9", ec="none"))
            ax.text(c + 0.5, y, f"{kind}{k}", ha="center", va="center", fontsize=7.4, color=SURF if b == 0 else INK)
    first = d["out_valid"].index(1)
    ax.plot([7, 7, first, first], [len(streams) - 1.38, -0.62, -0.62, -0.42], color=INK2, lw=1.0, ls=(0, (2, 2)))
    ax.text((7 + first) / 2, -0.58, f"{first - 7} clocks from row 7 to column 0", ha="center", va="bottom", fontsize=8.8,
            color=INK2)
    for b in range(4):
        x, y = clocks - 14.5 + 3.7 * b, len(streams) - 0.22
        ax.add_patch(Rectangle((x, y - 0.2), 0.8, 0.4, fc=S[b], ec="none", clip_on=False))
        ax.text(x + 1.0, y, f"block {b}", fontsize=8.8, color=INK2, va="center")
    ax.set_xlim(-0.2, clocks)
    ax.set_ylim(-0.75, len(streams) - 0.4)
    ax.set_yticks([])
    ax.set_xlabel("clock")
    ax.grid(visible=False)
    ax.spines["left"].set_visible(False)
    ax.set_title("Row-parallel variant, RTL simulation: one row in and one column out per clock", pad=10)
    save(fig, out)


def axis_ports(vcd: Path, out: Path, first: int = 36, blocks: int = 3):
    """Structure of dct2d_axis and the transfers on both streams; the second block shown is a skipped one."""
    fig = plt.figure(figsize=(17, 8.1))
    ax = fig.add_axes((0, 0.42, 1, 0.58))
    ax.set_xlim(0, 170)
    ax.set_ylim(0, 47)
    ax.axis("off")
    ax.text(2, 43.6, "AXI4-Stream ports", fontsize=15, fontweight="bold", color=INK, va="center")
    ax.text(2, 39.6, "every output is a register, so no path runs from one stream to the other; the end of a frame travels beside the core",
            fontsize=10.5, color=INK2, va="center")
    y, h = 17, 15
    mid = y + h / 2
    for x, name, bits in ((26, "input buffer", "8 b + TLAST"), (124, "output buffer", "16 b, u, v, TLAST")):
        ax.add_patch(Rectangle((x, y), 24, h, fc=ROLE["mem"][0], ec=ROLE["mem"][1], lw=1.4, zorder=2))
        ax.text(x + 12, y + h - 2.5, name, ha="center", va="center", fontsize=10.6, fontweight="bold", color=INK, zorder=3)
        ax.text(x + 12, y + 1.9, bits, ha="center", va="center", fontsize=8.4, color=INK2, zorder=3)
        for dx, dy, t in ((3.4, 1.0, "spare"), (13.6, -2.4, "out")):
            ax.add_patch(Rectangle((x + dx, mid + dy - 1.7), 7.0, 3.4, fc=SURF, ec=ROLE["mem"][1], lw=1.0, zorder=3))
            ax.text(x + dx + 3.5, mid + dy, t, ha="center", va="center", fontsize=8.4, color=INK, zorder=4)
        arrow(ax, (x + 10.4, mid + 1.0), (x + 13.4, mid - 1.6), lw=1.0, ms=8, zorder=4)
    block(ax, 66, y, 42, h, "dct2d_core_top", ["engine, TSC unit, register bank, controller", "stops when a pixel is missing or the output is full"],
          role="engine", fs=8.8, title_fs=11.4)
    for x0, x1 in ((4, 26), (50, 66), (108, 124), (148, 166)):
        arrow(ax, (x0, mid), (x1, mid), lw=2.0, color=INK)
    ax.text(3.6, mid + 2.2, "s_axis", fontsize=10.6, fontweight="bold", color=INK, va="center")
    ax.text(3.6, mid - 2.4, "pixels", fontsize=8.8, color=INK2, va="center")
    ax.text(151, mid + 2.2, "m_axis", fontsize=10.6, fontweight="bold", color=INK, va="center")
    ax.text(151, mid - 2.4, "coefficients", fontsize=8.8, color=INK2, va="center")
    block(ax, 66, 2.6, 42, 9.4, "end of frame", ["pixel counter, TLAST of the 64th pixel"], role="ctrl", fs=8.8, title_fs=10.6)
    poly(ax, [(56, mid), (56, 7.3), (66, 7.3)], color=ROLE["ctrl"][1], lw=1.4)
    poly(ax, [(108, 7.3), (116, 7.3), (116, mid - 1)], color=ROLE["ctrl"][1], lw=1.4)
    reg_glyph(ax, 109.4, 7.3, color=ROLE["ctrl"][1])
    ax.text(117.2, 9.6, "TLAST, or wait: a skipped block can be", fontsize=8.6, color=INK2, va="center")
    ax.text(117.2, 7.2, "finished before its 64th pixel has arrived", fontsize=8.6, color=INK2, va="center")

    # transfers of the simulation
    skipped = CoreProcessor().transform_blocks(vector_blocks()).skipped
    lengths = block_clocks(skipped)
    start, n = int(lengths[:first].sum()), int(lengths[first:first + blocks].sum()) + 24
    names = [f"{side}_axis_{t}" for side in "sm" for t in ("tvalid", "tready", "tlast")]
    d = read(vcd, names, "tb_axis.dut", 0, start + n)
    bx = fig.add_axes((0.075, 0.085, 0.905, 0.25))
    for row, (side, label) in enumerate((("s", "s_axis"), ("m", "m_axis"))):
        yb = 1 - row
        moved = [bool(d[f"{side}_axis_tvalid"][c] and d[f"{side}_axis_tready"][c]) for c in range(start + n)]
        count = np.cumsum(moved) - 1
        bx.text(-3, yb + 0.03, label, ha="right", va="center", fontsize=10, fontweight="bold", color=INK)
        for b in range(first - 1, first + blocks + 1):
            clocks = [c - start for c in range(start, start + n) if moved[c] and count[c] // 64 == b]
            if not clocks:
                continue
            runs = np.split(clocks, np.flatnonzero(np.diff(clocks) > 1) + 1)
            shown = first <= b < first + blocks
            color = S[b - first] if shown else "#d9d9d9"
            for r in runs:
                bx.add_patch(Rectangle((r[0], yb - 0.28), r[-1] + 1 - r[0], 0.56, fc=color, ec="none"))
            big = max(runs, key=len)
            if shown:
                bx.text((big[0] + big[-1] + 1) / 2, yb, f"block {b - first}", ha="center", va="center", fontsize=9.4,
                        color=SURF if b == first else INK)
        for c in range(start, start + n):
            if moved[c] and d[f"{side}_axis_tlast"][c]:
                bx.annotate("TLAST", (c - start + 0.5, yb + 0.28), (c - start + 0.5, yb + 0.47), ha="center", va="bottom", fontsize=8.6,
                            color=INK, arrowprops={"arrowstyle": "-|>", "color": INK, "lw": 1.1, "shrinkA": 0, "shrinkB": 0})
    x = 0
    for b in range(first, first + blocks):
        bx.axvline(x, color="#cfcfcf", lw=0.9, zorder=0)
        text = f"{lengths[b]} clocks" + (", rows 4 to 7 skipped" if skipped[b] else "")
        bx.text(x + lengths[b] / 2, -0.62, text, ha="center", va="center", fontsize=9, color=INK2)
        x += int(lengths[b])
    bx.axvline(x, color="#cfcfcf", lw=0.9, zorder=0)
    bx.set_xlim(-2, n)
    bx.set_ylim(-0.85, 1.85)
    bx.set_yticks([])
    bx.set_xticks(range(0, n, 32))
    bx.grid(visible=False)
    bx.spines["left"].set_visible(False)
    bx.set_xlabel("clock")
    bx.set_title("RTL simulation, source and sink always ready, frames of two blocks: transfers on both streams", pad=6)
    save(fig, out)


def make_all(outdir: Path, core_vcd: Path | None, row_parallel_vcd: Path | None, axis_vcd: Path | None = None):
    fs.setup()
    outdir.mkdir(parents=True, exist_ok=True)
    if core_vcd and core_vcd.exists():
        core_waveform(core_vcd, outdir / "core_waveform.png")
    if row_parallel_vcd and row_parallel_vcd.exists():
        row_parallel_schedule(row_parallel_vcd, outdir / "row_parallel_schedule.png")
    if axis_vcd and axis_vcd.exists():
        axis_ports(axis_vcd, outdir / "axis_ports.png")
