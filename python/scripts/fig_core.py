"""Block diagrams of the paper's processor (rtl/core)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle

import figstyle as fs
from figstyle import INK, INK2, ROLE, SURF, arrow, block, bus_label, canvas, poly, reg_glyph, save

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ENGINE, TSC, MEM, CTRL, IO, OUT, WARN = (ROLE[k][1] for k in ("engine", "tsc", "mem", "ctrl", "io", "out", "warn"))


def _title(ax, y, title, sub, dy=3.8):
    ax.text(2, y, title, fontsize=15, fontweight="bold", color=INK, va="center")
    ax.text(2, y - dy, sub, fontsize=10.5, color=INK2, va="center")


def _mux(ax, x, y0, y1, w=4.0, role="io", label="", slope=2.0):
    f, e = ROLE[role]
    ax.add_patch(Polygon([(x, y0), (x, y1), (x + w, y1 - slope), (x + w, y0 + slope)], closed=True, fc=f, ec=e,
                         lw=1.3, zorder=3))
    ax.text(x + w / 2, (y0 + y1) / 2, label, rotation=90, ha="center", va="center", fontsize=8, color=INK, zorder=4)


def _panel(ax, x, y, w, h, title="", fc=None, r=1.0):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc or fs.PLANE,
                                ec=fs.AXIS, lw=0.8, zorder=0))
    if title:
        ax.text(x + 1.6, y + h - 2.4, title, fontsize=10, fontweight="bold", color=INK, va="center")


# ---------------------------------------------------------------------------
# overview: Fig. 2 of the paper with registers, widths and the three slots
# ---------------------------------------------------------------------------
def architecture(out: Path):
    fig, ax = canvas(17, 9.6, (0, 170), (0, 96))
    _title(ax, 92.5, "The processor of the paper: one modified Loeffler engine computes rows and columns",
           "12-bit words  ·  one sample in and one coefficient out per clock  ·  128 clocks per 8×8 block, 104 when "
           "the TSC unit skips rows 4..7")

    # slots
    for x, w, t in ((24, 32, "slot A   read 8 samples"), (58, 62, "slot B   compute and compare"),
                    (122, 25, "slot C   write 8 words")):
        ax.add_patch(Rectangle((x, 20), w, 64, fc="#f7f9fc", ec="none", zorder=0))
        ax.text(x + w / 2, 81.6, t, ha="center", fontsize=9.6, color=INK2, fontweight="bold")

    yc = 60.0
    # input
    ax.text(0.6, yc + 1.6, "px_data", fontsize=8.6, color=INK)
    arrow(ax, (1.5, yc), (7, yc), lw=2.0, color=INK)
    bus_label(ax, 4.0, yc, "8 b", dy=-3.6)
    block(ax, 7, yc - 6, 14, 12, "Level shift", ["(p − 128)·16"], role="io", fs=8.8, title_fs=10.2)
    arrow(ax, (21, yc), (27, yc), lw=1.8, color=INK)
    bus_label(ax, 24, yc, "12 b")
    _mux(ax, 27, yc - 9, yc + 5, label="row / column")
    block(ax, 36, yc - 10, 17, 20, "x", ["input register", "8 × 12 bit", "filled in the", "order 0..7"], role="mem",
          fs=8.8, title_fs=11)
    arrow(ax, (31, yc), (36, yc), lw=1.8, color=INK)
    # engine
    block(ax, 62, yc - 12, 24, 24, "DCT engine", ["modified Loeffler", "SSU before every stage", "11 mult · 29 add",
                                                    "registers P1..P7"], role="engine", fs=9.0, title_fs=11.5)
    arrow(ax, (53, yc), (62, yc), lw=2.2, color=INK)
    bus_label(ax, 57.4, yc, "8 × 12 b")
    # kept
    block(ax, 101, yc - 10, 16, 20, "kept", ["spectrum of", "the last row", "that was stored", "8 × 12 bit"], role="mem",
          fs=8.8, title_fs=11)
    arrow(ax, (86, yc), (101, yc), lw=2.2, color=INK)
    bus_label(ax, 93.4, yc, "y   8 × 12 b", dy=-3.6)
    # TSC
    block(ax, 74, 74.4, 43, 6.0, "", [], role="tsc")
    ax.text(95.5, 77.4, "TSC unit:  |y − kept| < T  for all 8", ha="center", va="center", fontsize=9.6,
            fontweight="bold", color=INK, zorder=4)
    poly(ax, [(90.5, yc), (90.5, 74.4)], color=TSC, lw=1.4)
    poly(ax, [(113.5, yc + 10), (113.5, 74.4)], color=TSC, lw=1.4)
    poly(ax, [(105, 74.4), (105, yc + 10)], color=TSC, lw=1.4)
    ax.text(103.9, 72.0, "load if not similar", fontsize=8.2, color=TSC, ha="right", va="center")
    # write mux and outputs
    _mux(ax, 126, yc - 7, yc + 7, label="order")
    arrow(ax, (117, yc), (126, yc), lw=2.2, color=INK)
    ax.plot([130, 137], [yc, yc], color=INK, lw=1.8)
    ax.add_patch(Circle((137, yc), 0.6, fc=INK, ec=INK, zorder=4))
    bus_label(ax, 133.4, yc, "12 b")
    arrow(ax, (137, yc), (152, yc), lw=1.8, color=INK)
    ax.text(143, yc + 1.4, "column pass", fontsize=8.4, color=OUT, ha="center")
    block(ax, 152, yc - 8, 17, 16, "Output", ["coef_data = 2·F[v][u]", "coef_u, coef_v, last", "valid / ready"],
          role="out", fs=8.2, title_fs=10.4)

    # register bank
    bx, by, bw, bh = 70, 24, 47, 18
    block(ax, bx, by, bw, bh, "", [], role="mem")
    ax.text(bx + bw / 2, by + bh - 2.8, "8 × 8 register bank, 12 bit", ha="center", fontsize=11, fontweight="bold",
            color=INK, zorder=4)
    for i in range(8):
        ax.add_patch(Rectangle((bx + 25 + 2.4 * i, by + 3.2), 2.4, 9.6, fc=SURF, ec=MEM, lw=0.7, zorder=4))
    for i in range(8):
        ax.plot([bx + 25, bx + 44.2], [by + 3.2 + 1.2 * i] * 2, color=MEM, lw=0.5, zorder=5)
    ax.add_patch(FancyBboxPatch((bx + 2, by + 2.4), 20.5, 10.6, boxstyle="round,pad=0,rounding_size=0.8", fc=SURF,
                                ec=MEM, lw=1.0, zorder=4))
    for i, t in enumerate(("address generator", "line_of[r]: line of row r", "similar row: same line")):
        ax.text(bx + 12.2, by + 10.6 - 3.0 * i, t, ha="center", va="center", fontsize=8.0,
                color=INK if i == 0 else INK2, fontweight="bold" if i == 0 else "normal", zorder=5)
    poly(ax, [(137, yc), (137, by + 8), (bx + bw, by + 8)], color=INK, lw=1.8)
    ax.text(138.2, 40, "row pass", fontsize=8.4, color=MEM)
    bus_label(ax, 122, by + 8, "12 b")
    poly(ax, [(bx, by + 8), (24.6, by + 8), (24.6, yc - 5.4), (27, yc - 5.4)], color=INK, lw=1.8)
    bus_label(ax, 48, by + 8, "12 b")
    ax.text(50.5, by + 9.6, "column samples", fontsize=8.4, color=MEM)
    # bypass kept[0] -> x7
    poly(ax, [(109, yc - 10), (109, 45.2), (59.4, 45.2), (59.4, yc - 3.4), (62, yc - 3.4)], color=INK2, lw=1.0, ms=9)
    ax.text(107.8, 46.2, "sample 7 of the first column", fontsize=7.8, color=INK2, ha="right")

    # controller
    cy, ch = 4, 11.5
    block(ax, 24, cy, 123, ch, "", [], role="ctrl")
    ax.text(26.5, cy + 8.2, "Controller", fontsize=11, fontweight="bold", color=INK, va="center", zorder=4)
    ax.text(26.5, cy + 3.6, "24 states {group, j}", fontsize=9, color=INK2, va="center", zorder=4)
    groups = [("00 jjj", "start, idle", IO), ("01 jjj", "write while reading", OUT), ("10 jjj", "similar row, no write", TSC)]
    for i, (c, t, col) in enumerate(groups):
        x = 52 + 31.5 * i
        ax.add_patch(FancyBboxPatch((x, cy + 2), 29.5, 7.5, boxstyle="round,pad=0,rounding_size=0.8", fc=SURF, ec=col,
                                    lw=1.1, zorder=4))
        ax.text(x + 2, cy + 5.8, c, fontsize=9.4, family="DejaVu Sans Mono", fontweight="bold", color=INK, va="center",
                zorder=5)
        ax.text(x + 12.2, cy + 5.8, t, fontsize=8.4, color=INK2, va="center", zorder=5)
    for x, y1, t in ((29, yc - 8, "read index j"), (65, yc - 12, "start"), (128, yc - 6, "order(j)")):
        poly(ax, [(x, cy + ch), (x, y1)], color=CTRL, lw=1.1, ms=9)
        ax.text(x + 0.9, 21.6, t, fontsize=8.2, color=CTRL)
    poly(ax, [(117, 77.4), (149.5, 77.4), (149.5, cy + ch / 2), (147, cy + ch / 2)], color=TSC, lw=1.4)
    ax.text(148.6, 74.9, "similar, skip", fontsize=8.6, color=TSC, ha="right")
    # drop counter
    block(ax, 3.5, 24, 17, 13, "Drop counter", ["24 pixels of rows 5..7", "of a skipped block"], role="warn", fs=7.8,
          title_fs=9.2)
    poly(ax, [(12, 37), (12, yc - 6)], color=WARN, lw=1.1, ms=9)
    ax.text(13, 45.5, "px_ready", fontsize=8.0, color=WARN)
    save(fig, out)


# ---------------------------------------------------------------------------
# engine: Fig. 3 of the paper with word lengths, constants and registers
# ---------------------------------------------------------------------------
LANE = [82 - 8.0 * k for k in range(8)]
OUT_LANES = ["X(0)", "X(4)", "X(2)", "X(6)", "X(7)", "X(3)", "X(5)", "X(1)"]


def _wire(ax, x0, x1, k):
    ax.plot([x0, x1], [LANE[k], LANE[k]], color=INK, lw=1.3, zorder=2)


def _butterfly(ax, x0, x1, i, j, neg):
    for a in (i, j):
        for b in (i, j):
            ax.plot([x0, x1], [LANE[a], LANE[b]], color=INK, lw=1.3, zorder=2)
    above = neg == i                                     # keep the label off the other leg of the butterfly
    ax.text(x1 - 2.6, LANE[neg] + (0.7 if above else -0.7), "−1", fontsize=7.8, color=TSC, ha="center",
            va="bottom" if above else "top", zorder=5)
    for k in (i, j):
        ax.add_patch(Circle((x1, LANE[k]), 0.5, fc=INK, ec=INK, zorder=4))


def _ssu_rank(ax, x, lanes, label):
    f, e = ROLE["warn"]
    for k in lanes:
        ax.add_patch(FancyBboxPatch((x - 2.1, LANE[k] - 1.9), 4.2, 3.8, boxstyle="round,pad=0,rounding_size=0.6", fc=f,
                                    ec=e, lw=1.2, zorder=3))
        ax.text(x, LANE[k] - 0.1, "½", ha="center", va="center", fontsize=9.4, color=INK, zorder=4)
    ax.text(x, LANE[lanes[0]] + 3.0, label, ha="center", fontsize=8.0, color=WARN, fontweight="bold")


def _rotation(ax, x, w, p, q, text):
    f, e = ROLE["engine"]
    ax.add_patch(Rectangle((x + w / 2 - 0.6, LANE[q]), 1.2, LANE[p] - LANE[q], fc=f, ec=e, lw=1.0, zorder=1))
    for k, t in ((p, text[0]), (q, text[1])):
        ax.add_patch(FancyBboxPatch((x, LANE[k] - 2.3), w, 4.6, boxstyle="round,pad=0,rounding_size=0.8", fc=f, ec=e,
                                    lw=1.3, zorder=3))
        ax.text(x + w / 2, LANE[k], t, ha="center", va="center", fontsize=8.6, color=INK, zorder=4)


def engine(out: Path):
    fig, ax = canvas(17, 13.4, (0, 170), (-38, 100))
    _title(ax, 97.5, "Modified Loeffler engine with safe scaling units",
           "8-point DCT  ·  11 multiplications, 29 additions  ·  every operand is halved before it enters a stage, so no "
           "sum leaves the 12-bit word")

    for i, (a, b) in enumerate(((11, 38), (38, 86), (86, 124), (124, 155))):
        ax.add_patch(Rectangle((a, 21), b - a, 67.4, fc="#f5f8fc" if i % 2 == 0 else SURF, ec="none", zorder=0))
        ax.text((a + b) / 2, 89.2, f"stage {i + 1}", ha="center", fontsize=10, color=INK2, fontweight="bold")
    for k in range(8):
        ax.text(8.6, LANE[k], f"x({k})", ha="right", va="center", fontsize=10.5, color=INK)

    # stage 1
    for k in range(8):
        _wire(ax, 9.5, 20, k)
        _wire(ax, 34, 44, k)
    _ssu_rank(ax, 14.5, range(8), "SSU 1")
    for i in range(4):
        _butterfly(ax, 20, 34, i, 7 - i, 7 - i)
    # stage 2
    _ssu_rank(ax, 42, range(8), "SSU 2")
    _butterfly(ax, 46, 60, 0, 3, 3)
    _butterfly(ax, 46, 60, 1, 2, 2)
    for k in range(4):
        _wire(ax, 44, 46, k)
        _wire(ax, 60, 92, k)
    for k in range(4, 8):
        _wire(ax, 44, 92, k)
    _rotation(ax, 48, 15, 4, 7, ("rotate C3", "3π/16"))
    _rotation(ax, 67, 15, 5, 6, ("rotate C1", "π/16"))
    # stage 3
    _ssu_rank(ax, 90, range(8), "SSU 3")
    _butterfly(ax, 94, 108, 0, 1, 1)
    f, e = ROLE["engine"]
    ax.add_patch(FancyBboxPatch((96, LANE[3] - 2.4), 18, LANE[2] - LANE[3] + 4.8, boxstyle="round,pad=0,rounding_size=0.8",
                                fc=f, ec=e, lw=1.3, zorder=3))
    ax.text(105, (LANE[2] + LANE[3]) / 2 + 1.3, "√2 · rotate C6", ha="center", va="center", fontsize=9, fontweight="bold",
            color=INK, zorder=4)
    ax.text(105, (LANE[2] + LANE[3]) / 2 - 1.8, "6π/16", ha="center", va="center", fontsize=8.4, color=INK2, zorder=4)
    for k in (2, 3):
        _wire(ax, 92, 96, k)
        _wire(ax, 114, 157, k)
    for k in (0, 1):
        _wire(ax, 92, 94, k)
        _wire(ax, 108, 157, k)
    _butterfly(ax, 94, 108, 4, 6, 6)
    _butterfly(ax, 94, 108, 5, 7, 5)
    for k in range(4, 8):
        _wire(ax, 92, 94, k)
        _wire(ax, 108, 132, k)
    # stage 4
    _ssu_rank(ax, 128, range(4, 8), "SSU 4")
    _butterfly(ax, 132, 145, 4, 7, 4)
    for k in (5, 6):
        _wire(ax, 132, 145, k)
        ax.add_patch(Circle((139, LANE[k]), 2.0, fc=f, ec=e, lw=1.3, zorder=3))
        ax.text(139, LANE[k], "×√2", ha="center", va="center", fontsize=8.2, color=INK, zorder=4)
    for k in range(4, 8):
        _wire(ax, 145, 157, k)
        ax.add_patch(FancyBboxPatch((148.4, LANE[k] - 1.8), 5.0, 3.6, boxstyle="round,pad=0,rounding_size=0.6",
                                    fc=ROLE["io"][0], ec=IO, lw=1.0, zorder=3))
        ax.text(150.9, LANE[k] - 0.1, "<< 1", ha="center", va="center", fontsize=7.8, color=INK, zorder=4)
    for k in range(8):
        ax.text(158, LANE[k], OUT_LANES[k], ha="left", va="center", fontsize=10.5, color=INK, fontweight="bold")
    for x, names in ((38, "a0 a1 a2 a3 a4 a5 a6 a7"), (86, "b0 b1 b2 b3 b4 b5 b6 b7"), (119, "· · · · d4 d5 d6 d7")):
        for k, n in enumerate(names.split()):
            if n != "·":
                ax.text(x - 0.4, LANE[k] + 1.1, n, fontsize=7.6, color=INK2, ha="center", zorder=5)
    for a, b, t in ((0, 3, "complete after 3 stages"), (4, 7, "complete after 4 stages")):
        ya, yb = LANE[a] + 2, LANE[b] - 2
        ax.plot([164.6, 165.6, 165.6, 164.6], [ya, ya, yb, yb], color=fs.AXIS, lw=1.0)
        ax.text(166.6, (ya + yb) / 2, t, ha="left", va="center", fontsize=8.5, color=INK2, rotation=90)
    ax.text(2.6, (LANE[0] + LANE[3]) / 2, "even half", rotation=90, ha="center", va="center", fontsize=8.5, color=INK2)
    ax.text(2.6, (LANE[4] + LANE[7]) / 2, "odd half", rotation=90, ha="center", va="center", fontsize=8.5, color=INK2)

    # pipeline registers
    ax.text(2, 16.6, "Registers P1..P7: loaded only when a vector passes, latency 7 clocks", fontsize=10, fontweight="bold",
            color=INK)
    steps = [("P1", "a0..a7"), ("P2", "b0..b3,\nsums for C3, C1"), ("P3", "6 products C3, C1\nX(0), X(4)"),
             ("P4", "b4..b7 rounded,\n3 products C6"), ("P5", "d4..d7\nX(2), X(6)"), ("P6", "X(1), X(7)\n2 products √2"),
             ("P7", "X(3), X(5)\nrounded")]
    w = 23.0
    for i, (tag, txt) in enumerate(steps):
        x = 2 + i * (w + 0.85)
        ax.add_patch(FancyBboxPatch((x, 5.2), w, 8.8, boxstyle="round,pad=0,rounding_size=0.8", fc=f, ec=e, lw=1.0))
        reg_glyph(ax, x + 2.2, 9.6, color=e)
        ax.text(x + 4.2, 11.8, tag, fontsize=9.6, fontweight="bold", color=e, va="center")
        ax.text(x + 9.2, 9.6, txt, fontsize=8.2, color=INK, va="center", linespacing=1.2)

    # inset 1: SSU
    y0 = -37
    _panel(ax, 2, y0, 50, 38, "Safe scaling unit: y = x / 2, ties to odd")
    ax.text(4, y0 + 29.6, "y = (x >>> 1) | x[0]", fontsize=10.5, family="DejaVu Sans Mono", color=INK, va="center")
    ax.text(4, y0 + 25.6, "one OR gate per lane, no carry chain", fontsize=8.8, color=INK2, va="center")
    rows = [("x", "x / 2", "y", "error")] + [(str(v), f"{v / 2:g}", str((v >> 1) | (v & 1)),
                                                f"{((v >> 1) | (v & 1)) - v / 2:+g}" if v % 2 else "0")
                                               for v in (4, 5, 6, 7, -5, -7)]
    for i, r in enumerate(rows):
        for j, t in enumerate(r):
            ax.text(12 + 10 * j, y0 + 21.4 - 2.75 * i, t, fontsize=8.8, ha="right", va="center",
                    color=INK2 if i == 0 else INK, fontweight="bold" if i == 0 else "normal",
                    family="DejaVu Sans" if i == 0 else "DejaVu Sans Mono")
    ax.plot([5, 44], [y0 + 19.9] * 2, color=fs.AXIS, lw=0.7)
    ax.text(4, y0 + 2.0, "mean error over all 12-bit words: 0", fontsize=8.6, color=INK2, va="center")

    # inset 2: rotation
    _panel(ax, 54, y0, 57, 38, "Rotation with three multipliers")
    ox, yp, yq = 56, y0 + 25, y0 + 11

    def op(x, y, t):
        ax.add_patch(Circle((x, y), 2.0, fc=f, ec=e, lw=1.2, zorder=3))
        ax.text(x, y, t, ha="center", va="center", fontsize=8.4, color=INK, zorder=4)

    ym = (yp + yq) / 2
    ax.text(ox + 0.5, yp, "p", fontsize=10, color=INK, va="center")
    ax.text(ox + 0.5, yq, "q", fontsize=10, color=INK, va="center")
    op(ox + 9, ym, "+")
    op(ox + 18, ym, "×K")
    op(ox + 18, yp + 4.0, "×B")
    op(ox + 18, yq - 4.0, "×A")
    op(ox + 29, yp, "−")
    op(ox + 29, yq, "+")
    for y, t in ((yp, "Q = z − B·p"), (yq, "P = z + A·q")):
        ax.add_patch(FancyBboxPatch((ox + 34.4, y - 2.0), 6.2, 4.0, boxstyle="round,pad=0,rounding_size=0.6",
                                    fc=ROLE["out"][0], ec=OUT, lw=1.1, zorder=3))
        ax.text(ox + 37.5, y, "round", ha="center", va="center", fontsize=7.4, color=INK, zorder=4)
        arrow(ax, (ox + 31, y), (ox + 34.4, y), lw=1.1, ms=9)
        ax.text(ox + 41.6, y, t, fontsize=8.6, color=INK, va="center")
    poly(ax, [(ox + 2, yp), (ox + 5, yp), (ox + 5, ym + 1.1), (ox + 7.1, ym + 1.1)], lw=1.1, ms=9)
    poly(ax, [(ox + 2, yq), (ox + 5, yq), (ox + 5, ym - 1.1), (ox + 7.1, ym - 1.1)], lw=1.1, ms=9)
    poly(ax, [(ox + 5, yp), (ox + 5, yp + 4.0), (ox + 16, yp + 4.0)], lw=1.1, ms=9)
    poly(ax, [(ox + 5, yq), (ox + 5, yq - 4.0), (ox + 16, yq - 4.0)], lw=1.1, ms=9)
    arrow(ax, (ox + 11, ym), (ox + 16, ym), lw=1.1, ms=9)
    poly(ax, [(ox + 20, ym), (ox + 24, ym), (ox + 24, yp), (ox + 27, yp)], lw=1.1, ms=9)
    poly(ax, [(ox + 24, ym), (ox + 24, yq), (ox + 27, yq)], lw=1.1, ms=9)
    poly(ax, [(ox + 20, yp + 4.0), (ox + 29, yp + 4.0), (ox + 29, yp + 2.0)], lw=1.1, ms=9)
    poly(ax, [(ox + 20, yq - 4.0), (ox + 29, yq - 4.0), (ox + 29, yq - 2.0)], lw=1.1, ms=9)
    ax.text(ox + 25, ym, "z = K·(p + q)", fontsize=8.4, color=INK2, va="center")
    ax.text(56, y0 + 2.0, "products 12 × 12 → 22 bit, one rounding per output", fontsize=8.6, color=INK2, va="center")

    # inset 3: constants and ranges
    _panel(ax, 113, y0, 55, 38, "Constants round(c · 2^10), 12 bit")
    table = [("", "K", "A", "B"), ("C3   lanes 4, 7", "851", "−283", "1420"), ("C1   lanes 5, 6", "1004", "−805", "1204"),
             ("√2·C6   lanes 2, 3", "554", "784", "1892"), ("√2   lanes 5, 6", "1448", "", "")]
    for i, r in enumerate(table):
        y = y0 + 31.2 - 2.9 * i
        ax.text(115, y, r[0], fontsize=8.6, color=INK, va="center")
        for j, t in enumerate(r[1:]):
            ax.text(147 + 9 * j, y, t, fontsize=8.6, ha="right", va="center", color=INK if i else INK2,
                    fontweight="bold" if i == 0 else "normal", family="DejaVu Sans" if i == 0 else "DejaVu Sans Mono")
    ax.text(115, y0 + 15.0, "Largest value for any 12-bit input", fontsize=9.4, fontweight="bold", color=INK, va="center")
    ranges = [("stage 1", "2048"), ("stage 2", "2048"), ("C3, C1", "1419"), ("stage 3", "2048"), ("stage 4", "1852")]
    for i, (n, v) in enumerate(ranges):
        x = 116 + 10.4 * i
        ax.text(x, y0 + 11.4, n, fontsize=8.0, color=INK2, va="center")
        ax.add_patch(Rectangle((x, y0 + 6.6), 8.4, 2.2, fc=fs.NEUTRAL, ec="none"))
        ax.add_patch(Rectangle((x, y0 + 6.6), 8.4 * int(v) / 2048, 2.2, fc=fs.S[0], ec="none"))
        ax.text(x, y0 + 4.4, v, fontsize=8.2, color=INK, va="center", family="DejaVu Sans Mono")
    ax.text(115, y0 + 1.8, "bar: share of the 12-bit range", fontsize=7.8, color=INK2, va="center")
    save(fig, out)


# ---------------------------------------------------------------------------
# controller: Fig. 4 of the paper with the function of every state
# ---------------------------------------------------------------------------
ORDER = (0, 4, 2, 6, 7, 3, 5, 1)


def controller(out: Path):
    fig, ax = canvas(17, 9.9, (0, 170), (0, 99))
    _title(ax, 96, "24-state controller",
           "state = {group, j}  ·  j counts the eight samples of a vector, the group says what is written while the next "
           "samples are read")
    rows = [("00", "start", "nothing to write: filling the\npipeline, or no block follows", IO, "x", "–"),
            ("01", "write", "the last vector was stored:\nwrite its coefficients", OUT, "x′", "X"),
            ("10", "keep", "the last row was similar:\nno write", TSC, "x″", "no write")]
    w, h, gx = 13.2, 11.6, 15.2
    ys = (74.5, 51.5, 28.5)
    for (code, name, text, col, xs, wr), y in zip(rows, ys):
        ax.add_patch(FancyBboxPatch((2, y - 1.6), 164, h + 3.2, boxstyle="round,pad=0,rounding_size=1.0", fc="#f8f9fb",
                                    ec="none", zorder=0))
        ax.text(4, y + h - 1.8, f"group {code}", fontsize=10.5, fontweight="bold", color=col, va="center")
        ax.text(17.8, y + h - 1.8, name, fontsize=10.5, color=INK, va="center")
        ax.text(4, y + 4.2, text, fontsize=8.6, color=INK2, va="center", linespacing=1.35)
        for j in range(8):
            x = 40 + gx * j
            ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.0", fc=SURF, ec=col, lw=1.4,
                                        zorder=2))
            ax.text(x + w / 2, y + h - 2.6, f"{code}{j:03b}", ha="center", va="center", fontsize=9.8, fontweight="bold",
                    color=INK, family="DejaVu Sans Mono", zorder=3)
            ax.text(x + w / 2, y + 5.4, f"read {xs}({j})", ha="center", va="center", fontsize=8.6, color=INK, zorder=3)
            t = f"write X({ORDER[j]})" if wr == "X" else wr
            ax.text(x + w / 2, y + 2.3, t, ha="center", va="center", fontsize=8.6, color=OUT if wr == "X" else INK2,
                    fontweight="bold" if wr == "X" else "normal", zorder=3)
            if j < 7:
                arrow(ax, (x + w, y + h / 2), (x + gx, y + h / 2), lw=1.2, ms=9)
    xr, xl = 40 + gx * 7 + w, 40.0
    y0, y1, y2 = ys
    # 00111 -> 01000
    poly(ax, [(xr - 4, y0), (xr - 4, y0 - 4.4), (xl + 4, y0 - 4.4), (xl + 4, y1 + h)], color=INK, lw=1.6)
    ax.text(100, y0 - 3.9, "row 0 is always stored", ha="center", va="bottom", fontsize=8.6, color=INK)
    # 01111 loop to 01000 and to 10000
    poly(ax, [(xr, y1 + 8.6), (168.2, y1 + 8.6), (168.2, y1 + 14.4), (xl + 9, y1 + 14.4), (xl + 9, y1 + h)], color=OUT,
         lw=1.6)
    ax.text(100, y1 + 14.9, "similarity = 0 or column", ha="center", va="bottom", fontsize=8.6, color=OUT)
    poly(ax, [(xr - 4, y1), (xr - 4, y1 - 8.0), (xl + 4, y1 - 8.0), (xl + 4, y2 + h)], color=TSC, lw=1.6)
    ax.text(100, y1 - 7.5, "similarity = 1", ha="center", va="bottom", fontsize=8.6, color=TSC)
    # 10111 loop to 10000 and to 01000
    poly(ax, [(xr, y2 + 3), (168.2, y2 + 3), (168.2, y2 - 4.0), (xl + 6.6, y2 - 4.0), (xl + 6.6, y2)], color=TSC, lw=1.6)
    ax.text(100, y2 - 3.2, "similarity = 1", ha="center", va="bottom", fontsize=8.6, color=TSC)
    poly(ax, [(xr - 9, y2 + h), (xr - 9, y1 - 4.4), (xl + 9, y1 - 4.4), (xl + 9, y1)], color=OUT, lw=1.6)
    ax.text(100, y1 - 3.9, "similarity = 0", ha="center", va="bottom", fontsize=8.6, color=OUT)

    # group sequence of two blocks
    ax.text(2, 16.4, "Groups of eight clocks for one block", fontsize=10, fontweight="bold", color=INK, va="center")
    ax.text(48, 16.4, "rows r0..r7, then columns in the order 0 4 2 6 7 3 5 1; the first two groups fill the pipeline", fontsize=8.8,
            color=INK2, va="center")
    seqs = [("rows 2, 5 similar", "00 00 01 01 10 01 01 10 01 01 01 01 01 01 01 01 01 01".split(),
             "– – r0 r1 r2 r3 r4 r5 r6 r7 c0 c4 c2 c6 c7 c3 c5 c1".split()),
            ("rows 1..3 similar: skip", "00 00 01 10 10 10 10 01 01 01 01 01 01 01 01".split(),
             "– – r0 r1 r2 r3 r4 c0 c4 c2 c6 c7 c3 c5 c1".split())]
    colr = {"00": (ROLE["io"][0], IO), "01": (ROLE["out"][0], OUT), "10": (ROLE["tsc"][0], TSC)}
    for i, (name, seq, vec) in enumerate(seqs):
        y = 8.6 - 7.2 * i
        ax.text(2, y + 2.4, name, fontsize=8.8, color=INK, va="center")
        for g, (c, v) in enumerate(zip(seq, vec)):
            fc, ec = colr[c]
            ax.add_patch(Rectangle((40 + 7.0 * g, y), 6.6, 4.8, fc=fc, ec=ec, lw=0.9, zorder=2))
            ax.text(43.3 + 7.0 * g, y + 2.4, f"{c} {v}" if v != "–" else c, ha="center", va="center", fontsize=8.0,
                    color=INK, zorder=3)
    ax.text(40 + 7.0 * 15 + 1.5, 3.8, "13 groups after the fill = 104 clocks", fontsize=8.6, color=INK2, va="center")
    save(fig, out)


# ---------------------------------------------------------------------------
# register bank and address generator, with a block of a real photo
# ---------------------------------------------------------------------------
def register_bank(out: Path, similar, similar_skip):
    """``similar``: decisions of an ordinary block, ``similar_skip``: of a skipped one."""
    fig, ax = canvas(17, 8.2, (0, 170), (0, 82))
    _title(ax, 79, "Register bank and address generator",
           "a similar row is not stored: the address generator gives it the line of its predecessor, and the column pass "
           "reads that line again")
    cols = [fs.S[0], fs.S[1], fs.S[2], fs.S[3], fs.S[4], fs.S[5], fs.S[6], fs.S[7]]

    def example(x0, sim, title, skipped):
        line, cur = [], 0
        for r in range(8):
            cur += r > 0 and not sim[r]
            line.append(cur)
        ax.text(x0, 69.6, title, fontsize=11, fontweight="bold", color=INK, va="center")
        used = max(line) + 1
        heads = ((x0, "DCT of row r"), (x0 + 26.5, "line_of[r]"), (x0 + 43, f"register bank: {used} of 8 lines written"))
        for x, t in heads:
            ax.text(x, 65.0, t, fontsize=9.2, color=INK2, va="center")
        rh, y0 = 5.6, 57.0
        for r in range(8):
            y = y0 - rh * r
            computed = not (skipped and r >= 4)
            stored = r == 0 or not sim[r]
            for u in range(8):
                ax.add_patch(Rectangle((x0 + 2.6 * u, y), 2.6, 4.2, ec=SURF, lw=0.9, zorder=2,
                                       fc=cols[line[r]] if computed else fs.NEUTRAL,
                                       alpha=1.0 if stored else (0.28 if computed else 1.0)))
            note = f"r{r}"
            ax.text(x0 - 1.0, y + 2.1, note, ha="right", va="center", fontsize=8.8, color=INK)
            if not computed:
                ax.text(x0 + 10.4, y + 2.1, "dropped" if r == 4 else "not computed", ha="center", va="center",
                        fontsize=7.8, color=INK2, zorder=3)
            elif not stored:
                ax.text(x0 + 10.4, y + 2.1, "similar", ha="center", va="center", fontsize=7.8, color=INK, zorder=3)
            ax.add_patch(FancyBboxPatch((x0 + 28.6, y), 6.6, 4.2, boxstyle="round,pad=0,rounding_size=0.6", fc=SURF,
                                        ec=MEM, lw=1.1, zorder=3))
            ax.text(x0 + 31.9, y + 2.1, str(line[r]), ha="center", va="center", fontsize=9.4, fontweight="bold",
                    color=INK, zorder=4)
            if stored:
                arrow(ax, (x0 + 21.2, y + 2.1), (x0 + 28.2, y + 2.1), lw=1.2, ms=9)
            yb = y0 - rh * line[r]
            ax.plot([x0 + 35.4, x0 + 42.6], [y + 2.1, yb + 2.1], color=cols[line[r]], lw=1.6 if stored else 1.1,
                    ls="-" if stored else (0, (3, 2)), zorder=2)
        for k in range(8):
            y = y0 - rh * k
            for u in range(8):
                ax.add_patch(Rectangle((x0 + 43 + 2.6 * u, y), 2.6, 4.2, fc=cols[k] if k < used else SURF,
                                       ec=SURF if k < used else "#d9d9d9", lw=0.9, zorder=2))
            ax.text(x0 + 65.0, y + 2.1, f"line {k}", va="center", fontsize=8.2, color=INK if k < used else "#a5a5a5")
        ax.add_patch(Rectangle((x0 + 43 + 2.6 * 2, y0 - rh * 7 - 0.6), 2.6, rh * 7 + 5.4, fc="none", ec=INK, lw=1.8, zorder=5))
        ax.text(x0 + 43 + 2.6 * 2.5, y0 - rh * 7 - 2.6, "u", ha="center", fontsize=9, color=INK)
        yv = 6.2
        ax.text(x0 - 3.6, yv + 2.1, "column u =", ha="left", va="center", fontsize=9, color=INK)
        for r in range(8):
            ax.add_patch(Rectangle((x0 + 14 + 7.0 * r, yv), 6.4, 4.2, fc=cols[line[r]], ec=SURF, lw=0.9, zorder=2))
            ax.text(x0 + 17.2 + 7.0 * r, yv - 1.7, f"r{r}", ha="center", va="center", fontsize=8, color=INK2)

    example(8, similar, "Ordinary block", False)
    example(94, similar_skip, "Rows 1..3 similar: rows 4..7 are skipped", True)
    ax.plot([86, 86], [3, 72], color=fs.AXIS, lw=0.8)
    save(fig, out)


# ---------------------------------------------------------------------------
# TSC unit
# ---------------------------------------------------------------------------
def tsc(out: Path):
    fig, ax = canvas(17, 10.4, (0, 170), (0, 104))
    _title(ax, 101, "Threshold Set and Comparison (TSC) unit",
           "the comparison follows the flow graph: X(3) and X(5) are complete one clock after the other six outputs, so only two "
           "comparators are left for the clock of the decision")
    f, e = ROLE["tsc"]
    bands = ((14, 38, "clock j = 5"), (55, 38, "clock j = 6"), (96, 50, "clock j = 7: decision"))
    for x, w, t in bands:
        ax.add_patch(Rectangle((x, 42), w, 51, fc="#fbf6f3", ec="none", zorder=0))
        ax.text(x + w / 2, 90.4, t, ha="center", va="center", fontsize=10, fontweight="bold", color=INK2)
    ya, yb, yo = 78, 57, 67

    def difference(x, y, layers, lanes):
        for i in reversed(range(layers)):
            ax.add_patch(FancyBboxPatch((x + 1.2 * i, y - 5.5 + 1.2 * i), 17, 11, boxstyle="round,pad=0,rounding_size=0.8", fc=f, ec=e,
                                        lw=1.2, zorder=3 + layers - i))
        ax.text(x + 8.5, y + 2.0, "|y − kept|", ha="center", va="center", fontsize=10.4, fontweight="bold", color=INK, zorder=9)
        ax.text(x + 8.5, y - 2.0, "5 low bits, 1 flag", ha="center", va="center", fontsize=8.4, color=INK2, zorder=9)
        ax.text(x + 8.5, y - 7.6, lanes, ha="center", va="center", fontsize=8.8, color=INK2)

    # six early lanes
    ax.text(3, ya + 5.0, "y, kept", fontsize=9.8, color=INK)
    for y in (ya + 2.6, ya - 2.6):
        arrow(ax, (3, y), (22, y), lw=1.8, color=INK)
    difference(22, ya, 3, "X(0) X(1) X(2) X(4) X(6) X(7)")
    ax.plot([41.4, 53.0], [ya, ya], color=INK2, lw=1.2, zorder=1)
    reg_glyph(ax, 53.5, ya, color=e)
    arrow(ax, (54, ya), (58, ya), lw=1.3, ms=9)
    ax.text(47.6, ya + 1.2, "6 × 6 b", fontsize=8.2, color=INK2, ha="center")
    block(ax, 58, ya - 5.5, 13, 11, "low < T ?", ["6 times"], role="tsc", fs=8.6, title_fs=9.8)
    arrow(ax, (71, ya), (77, ya), lw=1.3, ms=9)
    ax.text(74, ya + 1.2, "6", fontsize=8.2, color=INK2, ha="center")
    block(ax, 77, ya - 4.5, 11, 9, "AND", ["6 + enable"], role="tsc", fs=8.2, title_fs=9.8)
    ax.plot([88, 94], [ya, ya], color=INK2, lw=1.2, zorder=1)
    reg_glyph(ax, 94.5, ya, color=e)
    ax.text(97, ya + 1.4, "early_ok", fontsize=8.6, color=INK2)
    # two late lanes
    ax.text(3, yb + 5.0, "y, kept", fontsize=9.8, color=INK)
    for y in (yb + 2.6, yb - 2.6):
        arrow(ax, (3, y), (72, y), lw=1.8, color=INK)
    difference(72, yb, 2, "X(3) X(5)")
    ax.plot([90.2, 94], [yb, yb], color=INK2, lw=1.2, zorder=1)
    reg_glyph(ax, 94.5, yb, color=e)
    arrow(ax, (95, yb), (99.5, yb), lw=1.3, ms=9)
    block(ax, 99.5, yb - 5.5, 13, 11, "low < T ?", ["2 times"], role="tsc", fs=8.6, title_fs=9.8)
    # decision
    block(ax, 118, yo - 5, 10, 10, "AND", ["3"], role="tsc", fs=8.4, title_fs=10)
    poly(ax, [(95, ya), (115.2, ya), (115.2, yo + 2.4), (118, yo + 2.4)], lw=1.3, ms=9)
    poly(ax, [(112.5, yb), (115.2, yb), (115.2, yo - 2.4), (118, yo - 2.4)], lw=1.3, ms=9)
    arrow(ax, (128, yo), (168, yo), lw=1.8, color=INK)
    ax.text(159, yo + 1.4, "similar", fontsize=10, fontweight="bold", color=INK, ha="center")
    ax.text(159, yo - 3.2, "kept register, controller,\naddress generator", fontsize=8.0, color=INK2, ha="center", va="center",
            linespacing=1.25)
    block(ax, 122.5, 77, 22, 9.4, "second stage", ["rows 1, 2 and 3 similar"], role="warn", fs=8.4, title_fs=9.8)
    ax.add_patch(Circle((133.5, yo), 0.6, fc=INK, ec=INK, zorder=4))
    arrow(ax, (133.5, yo), (133.5, 77), lw=1.3, ms=9)
    arrow(ax, (144.5, 81.7), (168, 81.7), lw=1.8, color=INK)
    ax.text(159, 83.1, "skip", fontsize=10, fontweight="bold", color=INK, ha="center")
    ax.text(159, 78.9, "drop row 4, start the columns", fontsize=8.0, color=INK2, ha="center", va="center")
    # threshold loop, right to left
    block(ax, 134, 26, 23, 13.4, "threshold set", ["row 0:  m = 5", "not similar:  m + 1,", "at most 10"], role="ctrl", fs=8.4, title_fs=9.8)
    ax.add_patch(Circle((140.5, yo), 0.6, fc=INK, ec=INK, zorder=4))
    arrow(ax, (140.5, yo), (140.5, 39.4), lw=1.3, ms=9)
    block(ax, 116, 27.4, 12, 10.6, "thr", ["index m, 4 bit"], role="ctrl", fs=8.2, title_fs=10)
    arrow(ax, (134, 32.7), (128, 32.7), lw=1.3, ms=9)
    block(ax, 93, 27.4, 17, 10.6, "table TI[m]", ["16 × 5 bit"], role="io", fs=8.4, title_fs=9.6)
    arrow(ax, (116, 32.7), (110, 32.7), lw=1.3, ms=9)
    block(ax, 74, 27.4, 13, 10.6, "limit T", ["5 bit"], role="tsc", fs=8.4, title_fs=9.8)
    arrow(ax, (93, 32.7), (87, 32.7), lw=1.3, ms=9)
    poly(ax, [(80.5, 38), (80.5, 45), (64.5, 45), (64.5, ya - 5.5)], lw=1.3, ms=9)
    poly(ax, [(80.5, 45), (106, 45), (106, yb - 5.5)], lw=1.3, ms=9)
    ax.add_patch(Circle((80.5, 45), 0.6, fc=INK2, ec=INK2, zorder=4))
    ax.text(107.2, 47.4, "T", fontsize=10, color=INK, fontweight="bold")
    ax.text(65.7, 47.4, "T", fontsize=10, color=INK, fontweight="bold")
    ax.text(14, 36.4, "registers: 8 × (5 + 1) bit differences, early_ok, T, thr", fontsize=8.8, color=INK, va="center", fontweight="bold")
    ax.text(14, 33.2, "no limit is above 22: five low bits and one flag", fontsize=8.6, color=INK2, va="center")
    ax.text(14, 30.4, "for the rest replace the 12-bit magnitude;", fontsize=8.6, color=INK2, va="center")
    ax.text(14, 27.6, "T changes only with a decision", fontsize=8.6, color=INK2, va="center")

    # ruler of thresholds
    from loeffler2d.core_model import CoreConfig
    from loeffler2d.tsc import threshold_table

    ti = threshold_table(CoreConfig().row_lsb)
    _panel(ax, 2, 2, 166, 18.6, "Threshold m · 0.001 of the intensity range as an integer limit on 12-bit row words")
    ax.text(166, 18.2, "similar  ⇔  |ΔY(k)| < TI[m] for all k  ⇔  |ΔX(k)| / 255 < m · 0.001", fontsize=9, color=INK2,
            ha="right", va="center")
    for m in range(16):
        x = 20 + 9.1 * m
        used = 5 <= m <= 10
        ax.add_patch(Rectangle((x, 4), 8.4, 9.6, fc=f if used else SURF, ec=e if used else fs.AXIS, lw=1.2 if used else 0.8,
                               zorder=2))
        ax.text(x + 4.2, 11.4, f"{m / 1000:.3f}", ha="center", va="center", fontsize=8.4, color=INK if used else INK2,
                zorder=3)
        ax.text(x + 4.2, 7.0, str(ti[m]), ha="center", va="center", fontsize=10.5, fontweight="bold" if used else "normal",
                color=INK if used else INK2, zorder=3)
    ax.text(4, 11.4, "threshold", fontsize=8.6, color=INK2, va="center")
    ax.text(4, 7.0, "TI[m]", fontsize=8.6, color=INK2, va="center")
    save(fig, out)


# ---------------------------------------------------------------------------
# schedule of the three slots
# ---------------------------------------------------------------------------
def schedule(out: Path):
    from loeffler2d.core_model import controller_trace

    ordinary = [False, False, True, False, False, True, False, False]
    skipped = [False] + [True] * 7
    fig, ax = canvas(17, 6.6, (0, 170), (0, 66))
    _title(ax, 63, "Schedule: a block with stored and similar rows, then a block whose rows 4..7 are skipped",
           "one box is a group of eight clocks  ·  a vector is read in slot A, computed in slot B and written in slot C")
    trace = controller_trace(np.array([ordinary, skipped]), np.array([False, True]))
    n = len(trace) // 8
    x0, gw = 19.0, (168 - 19.0) / n
    ys = {"A": 43, "B": 34, "C": 25}
    for k, t in (("A", "slot A  read"), ("B", "slot B  compute"), ("C", "slot C  write")):
        ax.text(2, ys[k] + 3.4, t, fontsize=9.4, color=INK, va="center")
    fills = {("row", 0): fs.BLUE[200], ("col", 0): "#a9dcb1", ("row", 1): fs.BLUE[400], ("col", 1): "#4faf5e"}
    reads = [trace[8 * g]["read"] for g in range(n)]
    writes = [trace[8 * g]["write"] for g in range(n)]

    def cell(slot, g, v, kind="full"):
        b, k, i, _ = v
        fc = fills[(k, b)]
        x, y = x0 + g * gw, ys[slot]
        name = f"r{i}" if k == "row" else f"c{ORDER[i]}"
        dark = (b == 1)
        if kind == "none":
            ax.add_patch(Rectangle((x + 0.15, y), gw - 0.3, 6.8, fc=SURF, ec=TSC, lw=1.1, ls=(0, (2, 1.5)), zorder=2))
            ax.text(x + gw / 2, y + 3.4, name, ha="center", va="center", fontsize=8.4, color=TSC, zorder=3)
        else:
            ax.add_patch(Rectangle((x + 0.15, y), gw - 0.3, 6.8, fc=fc, ec="none", zorder=2))
            ax.text(x + gw / 2, y + 3.4, name, ha="center", va="center", fontsize=8.4, color=SURF if dark and k == "col" else INK,
                    zorder=3)

    for g, v in enumerate(reads):
        if v is None:
            continue
        cell("A", g, v)
        if g + 1 < n:
            cell("B", g + 1, v)
        if g + 2 < n:
            stored = writes[g + 2] is not None
            cell("C", g + 2, v, "full" if stored else "none")
    code = {0: ("00", IO), 1: ("01", OUT), 2: ("10", TSC)}
    for g in range(n):
        c, col = code[trace[8 * g]["state"] >> 3]
        ax.text(x0 + (g + 0.5) * gw, 21.4, c, ha="center", va="center", fontsize=8.8, color=col, fontweight="bold",
                family="DejaVu Sans Mono")
        ax.plot([x0 + g * gw] * 2, [23.4, 51.4], color=fs.GRID, lw=0.6, zorder=0)
    ax.text(2, 21.4, "state group", fontsize=9.4, color=INK, va="center")
    # brackets
    b1 = sum(1 for v in reads if v and v[0] == 0)
    b2 = sum(1 for v in reads if v and v[0] == 1)
    for a, b, t in ((0, b1, f"block 0: {8 * b1} clocks"), (b1, b1 + b2, f"block 1: {8 * b2} clocks"),
                    (b1 + b2, n, "+ 16")):
        xa, xb = x0 + a * gw + 0.3, x0 + b * gw - 0.3
        ax.plot([xa, xa, xb, xb], [52.0, 53.2, 53.2, 52.0], color=fs.AXIS, lw=1.0)
        ax.text((xa + xb) / 2, 54.8, t, ha="center", fontsize=9.2, color=INK2)
    # legend
    items = [(fs.BLUE[200], "row vector, darker in block 1"), ("#a9dcb1", "column vector, darker in block 1"),
             (None, "similar or dropped: not written")]
    x = x0
    for fc, t in items:
        if fc:
            ax.add_patch(Rectangle((x, 14.2), 3.2, 3.0, fc=fc, ec="none"))
        else:
            ax.add_patch(Rectangle((x, 14.2), 3.2, 3.0, fc=SURF, ec=TSC, lw=1.1, ls=(0, (2, 1.5))))
        ax.text(x + 4.2, 15.7, t, fontsize=8.8, color=INK2, va="center")
        x += 9 + 1.0 * len(t)
    # inside one group
    ax.text(2, 9.6, "slot B, clock j", fontsize=9.4, color=INK, va="center")
    steps = [("0", "P2"), ("1", "P3"), ("2", "P4"), ("3", "P5"), ("4", "P6"), ("5", "P7"), ("6", "compare"),
             ("7", "decide, load kept")]
    x, wdt = x0, [12, 12, 12, 12, 12, 12, 15, 24]
    for (j, t), w in zip(steps, wdt):
        role = "engine" if t[0] == "P" else "tsc"
        ax.add_patch(Rectangle((x, 6.6), w - 0.5, 6.0, fc=ROLE[role][0], ec=ROLE[role][1], lw=1.0))
        ax.text(x + 1.0, 9.6, j, fontsize=8.8, color=INK2, va="center", family="DejaVu Sans Mono")
        ax.text(x + (w + 1.6) / 2, 9.6, t, ha="center", fontsize=8.8, color=INK, va="center")
        x += w
    ax.text(x0, 3.2, "row vector: P1 is loaded with the eighth sample in the last clock of slot A; a column vector starts one clock "
            "later and is loaded into kept at j = 7", fontsize=8.6, color=INK2, va="center")
    save(fig, out)


def example_decisions():
    """Similar rows of an ordinary and of a skipped block of the photo 'camera'."""
    from loeffler2d import CoreProcessor
    from loeffler2d.images import load_sample
    from loeffler2d.reference import blockify

    r = CoreProcessor().transform_blocks(blockify(load_sample("camera")).reshape(-1, 8, 8))
    count = r.similar.sum(axis=1)
    ordinary = np.flatnonzero(~r.skipped & (count == 4) & ~r.similar[:, 1] & r.similar[:, 2])[0]
    return r.similar[ordinary], r.similar[np.flatnonzero(r.skipped)[0]]


def make_all(outdir: Path):
    fs.setup()
    outdir.mkdir(parents=True, exist_ok=True)
    architecture(outdir / "core_architecture.png")
    engine(outdir / "core_engine.png")
    controller(outdir / "core_controller.png")
    register_bank(outdir / "core_register_bank.png", *example_decisions())
    tsc(outdir / "core_tsc.png")
    schedule(outdir / "core_schedule.png")
