"""Measured figures of the paper's processor and the numbers reported in the paper."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
from matplotlib import patheffects
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

import figstyle as fs
from figstyle import BLUE, INK, INK2, S, save

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from loeffler2d import (EXACT, CoreConfig, CoreProcessor, TSCConfig, algorithms, dct2d, dct_matrix,  # noqa: E402
                        float_dct_image, paper, psnr)
from loeffler2d import core_model  # noqa: E402
from loeffler2d.codec import codec_psnr, codec_roundtrip  # noqa: E402
from loeffler2d.images import available_samples  # noqa: E402
from loeffler2d.photos import PHOTO_NAMES, pyramid  # noqa: E402
from loeffler2d.reference import blockify  # noqa: E402

plt = fs.plt
SEQ = LinearSegmentedColormap.from_list("seq_blue", [BLUE[k] for k in (100, 200, 300, 400, 500, 600, 700)])
OFF, ON, FIRST = S[0], S[1], S[2]          # TSC off, both stages, first stage only
SHORT = {"hubble_deep_field": "hubble", "immunohistochemistry": "immunohisto."}


def _short(name: str) -> str:
    return SHORT.get(name, name)


def _bare(ax):
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)


# ---------------------------------------------------------------------------
# results of the paper: Table I and Fig. 6
# ---------------------------------------------------------------------------
def paper_results(out: Path):
    designs = sorted(paper.TABLE_I, key=lambda d: d.energy_nj)
    fig = plt.figure(figsize=(17, 8.6))
    gs = fig.add_gridspec(2, 3, width_ratios=[1.25, 0.8, 0.8], height_ratios=[1, 0.2], hspace=0.42, wspace=0.12)

    ax = fig.add_subplot(gs[0, 0])
    f = np.array([90, 225])
    for e in (2.3, 3, 4, 5, 6, 7):
        ax.plot(f, e * f, color=fs.AXIS, lw=0.9, zorder=1)
        x = min(222, 812 / e)
        ax.text(x, e * x, f"{e:g} nJ" + ("/clock" if e == 2.3 else ""), fontsize=8, color=INK2, ha="right", va="bottom",
                rotation=np.degrees(np.arctan(e * (135 / 560) * (5.6 / 6.6))), rotation_mode="anchor")
    offs = {"Proposed": (-10, -16), "Liang and Tran": (8, 3), "Chen": (9, 0), "Lee": (9, 7), "Hou": (9, -10), "Kok": (-9, 0),
            "El Aakif": (-9, 0), "Jridi": (9, 0), "Wu": (7, 6), "Kajagar": (9, -5)}
    for d in designs:
        me = d is paper.PROPOSED
        ax.plot(d.fmax_mhz, d.power_mw, "o", ms=11 if me else 7.5, color=S[0] if me else "#8f8f8f", mec="white", mew=1.2, zorder=3)
        dx, dy = offs[d.name]
        ax.annotate(d.name, (d.fmax_mhz, d.power_mw), xytext=(dx, dy), textcoords="offset points", fontsize=9.4 if me else 8.8,
                    fontweight="bold" if me else "normal", color=INK, ha="right" if dx < 0 else "left", va="center")
    ax.set_xlim(90, 225)
    ax.set_ylim(300, 830)
    ax.set_xlabel("maximum clock frequency (MHz)")
    ax.set_ylabel("power (mW)")
    ax.set_title("a  power and frequency, lines of equal energy per clock")

    y = np.arange(len(designs))[::-1]
    names = [d.name for d in designs]
    ax = fig.add_subplot(gs[0, 1])
    ax.barh(y, [d.energy_nj for d in designs], height=0.62, color=[S[0] if d is paper.PROPOSED else "#c9c9c9" for d in designs])
    for yy, d in zip(y, designs):
        ax.text(d.energy_nj + 0.12, yy, f"{d.energy_nj:.2f}", va="center", fontsize=9, color=INK)
    ax.set_yticks(y, names, fontsize=9.4)
    ax.get_yticklabels()[0].set_fontweight("bold")
    for lab in ax.get_yticklabels():
        lab.set_color(INK)
    ax.set_xlim(0, 8.4)
    ax.set_ylim(-0.6, len(designs) - 0.2)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("power / frequency (nJ per clock)")
    ax.set_title("b  energy per clock")

    ax = fig.add_subplot(gs[0, 2])
    for yy, d in zip(y, designs):
        ax.plot([d.lut, d.ff], [yy, yy], color="#d5d5d5", lw=2.0, zorder=1)
    ax.plot([d.lut for d in designs], y, "o", ms=8, color=S[0], mec="white", mew=1.0, label="LUT", zorder=3)
    ax.plot([d.ff for d in designs], y, "s", ms=7, color=S[1], mec="white", mew=1.0, label="flip-flops", zorder=3)
    ax.set_yticks(y, [""] * len(y))
    ax.set_xlim(930, 1580)
    ax.set_ylim(-0.6, len(designs) - 0.2)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("cells")
    ax.legend(loc="upper right", ncol=1, borderaxespad=0.1)
    ax.set_title("c  LUTs and flip-flops")

    ax = fig.add_subplot(gs[1, :])
    p = paper.POWER_W
    parts = [("static", p["static"], "#bdbdbd"), ("I/O", p["dynamic"]["I/O"], S[3]), ("signals", p["dynamic"]["signals"], S[0]),
             ("logic", p["dynamic"]["logic"], S[2]), ("clocks", p["dynamic"]["clocks"], S[1])]
    left = 0.0
    for name, w, c in parts:
        mw = 1000 * w
        ax.barh(0, mw, left=left, height=0.62, color=c, edgecolor="white", linewidth=2)
        inside = mw > 30
        ax.text(left + mw / 2, 0 if inside else 0.0, f"{name}\n{mw:.0f}" if inside else f"{mw:.0f}", ha="center", va="center",
                fontsize=9, color=INK, linespacing=1.15)
        if not inside:
            ax.text(left + mw / 2, 0.42, name, ha="center", va="bottom", fontsize=9, color=INK)
        left += mw
    ax.plot([132, 132, 474, 474], [-0.42, -0.54, -0.54, -0.42], color=INK2, lw=1.0)
    ax.text(303, -0.6, "dynamic 342 mW", ha="center", va="top", fontsize=9, color=INK2)
    ax.set_xlim(0, 474)
    ax.set_ylim(-1.0, 0.62)
    ax.set_yticks([])
    ax.set_xticks([])
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title("d  where the 474 mW of the proposed design go (mW)", pad=14)
    save(fig, out)


# ---------------------------------------------------------------------------
# what the TSC unit does with four blocks of a photo
# ---------------------------------------------------------------------------
def _pick_blocks():
    """Four 8x8 blocks of the photo 'camera': texture, some similar rows, a good and a bad skip."""
    img = available_samples()["camera"]
    b = blockify(img)
    res = CoreProcessor().transform_blocks(b)
    raw = CoreProcessor(EXACT).transform_blocks(b)
    err = np.abs(res.words - raw.words).max(axis=(-1, -2)) / 2
    n = res.similar.sum(-1)
    contrast = b.reshape(*b.shape[:2], -1).std(-1)

    def first(mask, key):
        ij = np.argwhere(mask)
        return tuple(ij[np.argmax([key[tuple(p)] for p in ij])])

    return img, b, res, [
        ("no similar row", first((n == 0) & (contrast < 45), contrast)),
        ("three similar rows", first((n == 3) & ~res.skipped, contrast)),
        ("rows 4..7 skipped, small error", first(res.skipped & (err < 6), contrast)),
        ("rows 4..7 skipped, large error", first(res.skipped, err)),
    ]


def tsc_trace(out: Path):
    img, b, res, picks = _pick_blocks()
    lsb = CoreConfig().row_lsb
    fig = plt.figure(figsize=(17, 6.3))
    gs = fig.add_gridspec(2, 4, height_ratios=[0.62, 1.0], hspace=0.36, wspace=0.26, left=0.06, right=0.985, top=0.86, bottom=0.115)
    halo = [patheffects.withStroke(linewidth=2.6, foreground="white")]
    for c, (title, ij) in enumerate(picks):
        block, sim, skipped = b[ij], res.similar[ij], bool(res.skipped[ij])
        rows = res.row_words[ij]
        sub = gs[0, c].subgridspec(1, 2, wspace=0.12)
        off = CoreProcessor.inverse(CoreProcessor(EXACT).transform_blocks(block).words * 0.5)
        on = CoreProcessor.inverse(res.words[ij] * 0.5)
        for k, (im, t) in enumerate(((off, "TSC off"), (on, "TSC on"))):
            ax = fig.add_subplot(sub[k])
            lo, hi = int(block.min()), int(block.max())
            pad = max(4, (hi - lo) // 10)
            ax.imshow(im, cmap="gray", vmin=lo - pad, vmax=hi + pad, interpolation="nearest")
            ax.set_xticks([])
            ax.set_yticks(range(8), [str(r) for r in range(8)] if k == 0 else [""] * 8, fontsize=8)
            ax.tick_params(length=0)
            ax.grid(False)
            for sp in ax.spines.values():
                sp.set_visible(False)
            if k == 0:
                ax.set_title(f"{'abcd'[c]}  {title}", fontsize=10.5)
                ax.set_ylabel("row", fontsize=9)
            ax.set_xlabel(t if k == 0 else f"TSC on, error {np.abs(on.astype(int) - off.astype(int)).max()}", fontsize=9)
        # distance to the kept row against the threshold
        ax = fig.add_subplot(gs[1, c])
        kept, dist = rows[0], []
        for r in range(1, 8):
            dist.append(np.abs(rows[r] - kept).max() / lsb / 255)
            if not sim[r]:
                kept = rows[r]
        thr = res.tsc.tindex[ij][1:] * 0.001
        x = np.arange(1, 8)
        used = x <= (3 if skipped else 7)
        ax.step(np.append(x - 0.5, 7.5), np.append(thr, thr[-1]), where="post", color=INK, lw=1.6)
        top = 0.05
        for xx, d, s, u in zip(x, dist, sim[1:], used):
            v = np.clip(d, 0.0008, top)
            col = "#d2d2d2" if not u else (ON if s else OFF)
            ax.bar(xx, v, width=0.62, color=col)
            ax.text(xx, v * 1.12, f"{d:.3f}" if d < 0.0995 else f"{d:.2f}", ha="center", va="bottom", fontsize=7.8,
                    color=INK if u else INK2, path_effects=halo, zorder=5)
        ax.set_yscale("log")
        ax.set_ylim(0.0008, 0.09)
        ax.set_yticks([0.001, 0.002, 0.005, 0.01, 0.02, 0.05], ["0.001", "0.002", "0.005", "0.010", "0.020", "0.050"])
        ax.minorticks_off()
        ax.set_xticks(x)
        ax.set_xlabel("row r")
        if c == 0:
            ax.set_ylabel("max |ΔX| / 255 to the kept row")
        ax.grid(axis="x", visible=False)
    handles = [plt.Line2D([], [], color=INK, lw=1.6), Rectangle((0, 0), 1, 1, color=OFF), Rectangle((0, 0), 1, 1, color=ON),
               Rectangle((0, 0), 1, 1, color="#d2d2d2")]
    fig.legend(handles, ["threshold in force", "row stored", "row similar", "not looked at (rows 4..7 of a skipped block)"],
               loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.02), fontsize=9.4)
    fig.suptitle("Decisions of the TSC unit for four blocks of the photo camera: the threshold starts at 0.005 and rises by 0.001 "
                 "after every stored row", x=0.06, y=0.975, ha="left", fontsize=11.5, fontweight="bold", color=INK)
    save(fig, out)


# ---------------------------------------------------------------------------
# quality: readings of the text, loss per photo, threshold sweep
# ---------------------------------------------------------------------------
def tsc_quality(out: Path):
    from paper_claims import readings_table

    _, detail = readings_table()
    imgs = {n: pyramid(n, (1,))[1] for n in PHOTO_NAMES}
    base = {n: CoreProcessor(EXACT).forward(im)[0] for n, im in imgs.items()}
    ref = {(n, q): codec_psnr(im, base[n], q)[0] for n, im in imgs.items() for q in (50, 75)}

    def loss(cfg):
        out_ = {}
        for n, im in imgs.items():
            c, r = CoreProcessor(cfg).forward(im)
            out_[n] = [codec_psnr(im, c, q)[0] - ref[n, q] for q in (50, 75)] + [100 * r.similar[..., 1:].mean(),
                                                                                  100 * r.skipped.mean()]
        return out_

    both, first = loss(TSCConfig()), loss(TSCConfig(skip=False))
    fig = plt.figure(figsize=(17, 10.4))
    gs = fig.add_gridspec(2, 1, height_ratios=[1, 0.82], hspace=0.34)
    top = gs[0].subgridspec(1, 2, width_ratios=[1.0, 1.35], wspace=0.24)

    ax = fig.add_subplot(top[0])
    marker = {"next": "o", "same": "s"}
    name = {"max": "largest", "rms": "RMS", "mean": "mean", "sum": "sum"}
    for d in detail:
        if not d["skip"]:
            continue
        me = d["metric"] == "max" and d["adapt"] == "next"
        ax.plot(d["similar"], -d["q50"], marker[d["adapt"]], ms=11 if me else 8, color=S[0] if me else "#8f8f8f", mec="white", mew=1.0,
                zorder=3)
        left = (d["metric"], d["adapt"]) in (("sum", "same"), ("max", "same"))
        ax.annotate(name[d["metric"]] + (" (implemented)" if me else ""), (d["similar"], -d["q50"]),
                    xytext=(-9 if left else 9, 9 if left else -3), textcoords="offset points", fontsize=9, color=INK,
                    ha="right" if left else "left", fontweight="bold" if me else "normal")
    ax.axhline(0.1, color=S[7], lw=1.2)
    ax.text(59, 0.108, "0.1 dB, bound stated in the paper", fontsize=8.8, color=INK2, ha="right", va="bottom")
    ax.set_yscale("log")
    ax.set_ylim(0.005, 3)
    ax.set_yticks([0.01, 0.1, 1], ["0.01", "0.1", "1"])
    ax.set_xlim(0, 60)
    ax.set_xlabel("similar rows, mean of 16 photos (%)")
    ax.set_ylabel("mean loss, JPEG quality 50 (dB)")
    h = [plt.Line2D([], [], marker=m, ls="", ms=8, color="#8f8f8f") for m in "os"]
    ax.legend(h, ["raised threshold acts on the next row", "raised threshold acts on the same row"], loc="lower right", fontsize=8.8)
    ax.set_title("a  readings of “DCT difference”: norm of the 8 differences")

    ax = fig.add_subplot(top[1])
    order = sorted(PHOTO_NAMES, key=lambda n: both[n][0])
    x = np.arange(len(order))
    for k, q in enumerate((50, 75)):
        dx = -0.18 if k == 0 else 0.18
        for xx, n in zip(x, order):
            ax.plot([xx + dx] * 2, [first[n][k], both[n][k]], color="#d5d5d5", lw=2.2, zorder=1)
        kw = {"mec": "white", "mew": 0.9, "zorder": 3, "ls": ""}
        ax.plot(x + dx, [both[n][k] for n in order], marker="os"[k], ms=8, color=ON, label=f"both stages, quality {q}", **kw)
        ax.plot(x + dx, [first[n][k] for n in order], marker="os"[k], ms=8, color=FIRST, label=f"first stage only, quality {q}", **kw)
    ax.axhline(-0.1, color=S[7], lw=1.2)
    ax.text(15.45, -0.112, "−0.1 dB", fontsize=8.8, color=INK2, ha="right", va="top")
    ax.set_xticks(x, [_short(n) for n in order], rotation=35, ha="right")
    ax.set_ylabel("PSNR change by the TSC unit (dB)")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower right", ncol=2, fontsize=8.8)
    ax.set_title("b  loss of every photo at full size: most of it comes from the second stage")

    low = gs[1].subgridspec(1, 3, wspace=0.26)
    t0s = list(range(0, 16))
    sweep = {t: {s: loss(TSCConfig(t0=t, tmax=min(15, t + 5), skip=s)) for s in (True, False)} for t in t0s}
    panels = [(2, "similar rows (%)", "c  similar rows"), (3, "skipped blocks (%)", "d  blocks with rows 4..7 skipped"),
              (0, "PSNR change, quality 50 (dB)", "e  loss, JPEG quality 50")]
    for i, (key, ylab, title) in enumerate(panels):
        ax = fig.add_subplot(low[i])
        for s, col, lab in ((True, ON, "both stages"), (False, FIRST, "first stage only")):
            if key == 3 and not s:
                continue
            m = [np.mean([v[key] for v in sweep[t][s].values()]) for t in t0s]
            ax.plot(np.array(t0s) / 1000, m, "-o", color=col, ms=5, mec="white", mew=0.9, label=lab)
        ax.axvline(0.005, color=INK, lw=1.0, ls=(0, (3, 3)))
        ax.set_xlabel("default threshold (maximum 0.005 above it, up to 0.015)")
        ax.set_ylabel(ylab)
        ax.set_xticks([0, 0.005, 0.010, 0.015], ["0", "0.005", "0.010", "0.015"])
        ax.set_title(title)
        if key == 0:
            ax.axhline(-0.1, color=S[7], lw=1.2)
        if key == 2:
            ax.legend(loc="lower right")
            ax.text(0.0053, ax.get_ylim()[1] * 0.99, "value of the paper", fontsize=8.8, color=INK2, va="top")
    save(fig, out)


# ---------------------------------------------------------------------------
# accuracy of the 12-bit data path
# ---------------------------------------------------------------------------
def accuracy(out: Path):
    imgs = available_samples()
    names = ("camera", "moon", "coffee", "brick")
    blocks = np.concatenate([blockify(imgs[n]).reshape(-1, 8, 8)[:4096] for n in names] +
                            [np.random.default_rng(5).integers(0, 256, (8000, 8, 8))])
    ref = dct2d(blocks - 128.0)
    proc = CoreProcessor(EXACT)
    err = proc.transform_blocks(blocks).words * proc.coef_lsb - ref
    fig = plt.figure(figsize=(17, 4.7))
    a, ca, b, c, d = fs.axes_row(fig, widths=[3.5, 0.15, 2.9, 3.2, 3.2], gaps=[0.12, 1.75, 0.95, 0.95], height=3.5, left=0.6, bottom=0.75)

    rms = np.sqrt((err ** 2).mean(axis=0))
    im = a.imshow(rms, cmap=SEQ, vmin=0.15, vmax=0.75)
    for v in range(8):
        for u in range(8):
            a.text(u, v, f"{rms[v, u]:.2f}", ha="center", va="center", fontsize=7.6, color="white" if rms[v, u] > 0.48 else INK)
    a.set_xticks(range(8))
    a.set_yticks(range(8))
    a.grid(False)
    a.set_xlabel("u")
    a.set_ylabel("v")
    a.set_title("a  RMS error of F[v][u]")
    cb = fig.colorbar(im, cax=ca)
    cb.outline.set_visible(False)

    # rounding of the scaling unit
    rules = [("truncate", lambda x: x >> 1), ("round half up", lambda x: (x + 1) >> 1), ("ties to odd", core_model.ssu)]
    keep = core_model.ssu
    stats = []
    for _, rule in rules:
        core_model.ssu = rule
        e = CoreProcessor(EXACT).transform_blocks(blocks).words * 0.5 - ref
        stats.append((e.mean(axis=0)[0, 0], np.sqrt((e ** 2).mean())))
    core_model.ssu = keep
    y = np.arange(3)[::-1]
    b.barh(y + 0.19, [s[1] for s in stats], height=0.34, color=S[0], label="RMS error, all coefficients")
    b.barh(y - 0.19, [abs(s[0]) for s in stats], height=0.34, color=S[1], label="|mean error| of F[0][0]")
    for yy, (m, r) in zip(y, stats):
        b.text(r + 0.015, yy + 0.19, f"{r:.2f}", va="center", fontsize=9, color=INK)
        b.text(abs(m) + 0.015, yy - 0.19, f"{abs(m):.2f}", va="center", fontsize=9, color=INK)
    b.set_yticks(y, [r[0] for r in rules])
    for lab in b.get_yticklabels():
        lab.set_color(INK)
    b.set_xlim(0, 1.2 * max(max(abs(m), r) for m, r in stats))
    b.set_ylim(-0.5, 3.1)
    b.grid(axis="y", visible=False)
    b.set_xlabel("error (units of F)")
    b.legend(loc="upper right", fontsize=8.4)
    b.set_title("b  rounding rule of the scaling units")

    photos = {n: imgs[n] for n in names}
    fl = {(n, q): codec_psnr(im_, float_dct_image(im_), q)[0] for n, im_ in photos.items() for q in (50, 75, 90)}

    def loss(cfg):
        p = CoreProcessor(EXACT, cfg)
        coefs = {n: p.forward(im_)[0] for n, im_ in photos.items()}
        return [np.mean([codec_psnr(im_, coefs[n], q)[0] - fl[n, q] for n, im_ in photos.items()]) for q in (50, 75, 90)]

    words = list(range(9, 17))
    lw = np.array([loss(CoreConfig(word=w, coef_frac=10)) for w in words])
    cfs = list(range(4, 13))
    lc = np.array([loss(CoreConfig(coef_frac=f)) for f in cfs])
    for ax, xs, ls, mark, xlab, title in ((c, words, lw, 12, "word length (bits)", "c  codec loss and word length"),
                                          (d, [f + 2 for f in cfs], lc, 12, "width of the constants (bits)", "d  codec loss and constants")):
        for k, q in enumerate((50, 75, 90)):
            ax.plot(xs, ls[:, k], "-o", color=S[k], ms=5, mec="white", mew=0.9, label=f"JPEG quality {q}")
        ax.axvline(mark, color=INK, lw=1.0, ls=(0, (3, 3)))
        ax.set_xlabel(xlab)
        ax.set_ylabel("PSNR change to a float DCT (dB)")
        ax.set_title(title)
        ax.set_xticks(xs)
    c.legend(loc="lower right", fontsize=8.6)
    c.text(11.9, c.get_ylim()[0] * 0.97, "paper", ha="right", va="bottom", fontsize=8.6, color=INK2)
    save(fig, out)


# ---------------------------------------------------------------------------
# savings: algorithm, schedule, switching activity
# ---------------------------------------------------------------------------
def savings(out: Path, activity: Path = ROOT / "results" / "switching_activity.csv"):
    fig = plt.figure(figsize=(17, 5.0))
    gs = fig.add_gridspec(1, 3, width_ratios=[0.8, 1.0, 1.5], wspace=0.3)
    ax = fig.add_subplot(gs[0])
    x = np.random.default_rng(0).normal(0, 1, (4, 8))
    ops = {n: algorithms.run(n, x)[1] for n in algorithms.ALGORITHMS}
    y = np.arange(len(ops))[::-1]
    ax.barh(y + 0.2, [o["mult"] for o in ops.values()], height=0.36, color=S[0], label="multiplications")
    ax.barh(y - 0.2, [o["add"] for o in ops.values()], height=0.36, color=S[1], label="additions")
    for yy, o in zip(y, ops.values()):
        ax.text(o["mult"] + 0.5, yy + 0.2, o["mult"], va="center", fontsize=9, color=INK)
        ax.text(o["add"] + 0.5, yy - 0.2, o["add"], va="center", fontsize=9, color=INK)
    ax.set_yticks(y, list(ops))
    for lab in ax.get_yticklabels():
        lab.set_color(INK)
    ax.set_xlim(0, 34)
    ax.set_ylim(-0.6, 4.2)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("operations per 8-point DCT, counted")
    ax.legend(loc="upper right", ncol=2, fontsize=8.8)
    ax.set_title("a  algorithms of Table I")

    from size_study import read_csv

    rows = [r for r in read_csv(ROOT / "results" / "size_study.csv") if int(r["k"]) == 1]
    rows.sort(key=lambda r: r["writes_tsc"])
    ax = fig.add_subplot(gs[1])
    yy = np.arange(len(rows))[::-1]
    series = [("bank writes", [r["writes_tsc"] for r in rows], S[1], "o"),
              ("operations", [100 * (r["mult_tsc"] + r["add_tsc"]) / 640 for r in rows], S[0], "s"),
              ("clocks", [100 * (r["clocks_tsc"] - 16) / (r["clocks_off"] - 16) for r in rows], S[2], "D")]
    for yk in yy:
        ax.plot([30, 100], [yk, yk], color=fs.GRID, lw=0.8, zorder=0)
    for lab, v, col, m in series:
        ax.plot(v, yy, m, color=col, ms=7, mec="white", mew=0.9, label=lab, zorder=3)
    ax.set_yticks(yy, [_short(r["photo"]) for r in rows], fontsize=8.8)
    ax.set_xlim(35, 102)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("TSC on, percent of TSC off")
    ax.legend(loc="lower left", fontsize=8.8)
    ax.set_title("b  16 photos at full size")

    ax = fig.add_subplot(gs[2])
    with activity.open() as f:
        act = list(csv.DictReader(f))
    from switching_activity import MODULES

    cols = [S[0], S[1], S[2], S[3], S[4], S[5]]
    order = ["engine P1..P7", "kept spectrum", "input register x", "controller, address generator", "register bank", "TSC unit"]
    assert sorted(order) == sorted(MODULES)
    pos = 0.0
    ticks, labels = [], []
    for r in act:
        for mode, t in (("exact", "off"), ("tsc", "on")):
            bottom = 0.0
            for m, col in zip(order, cols):
                v = float(r[f"{m}_{mode}"])
                ax.bar(pos, v, bottom=bottom, width=0.82, color=col, edgecolor="white", linewidth=1.2,
                       label=m if not ticks else None)
                bottom += v
            ticks.append(pos)
            labels.append(t)
            if mode == "tsc":
                change = 100 * (float(r["total_tsc"]) / float(r["total_exact"]) - 1)
                ax.text(pos - 0.5, float(r["total_exact"]) + 90, f"{change:+.1f} %".replace("-", "−").replace("+0.0", "0.0"), ha="center",
                        fontsize=8.8, color=INK)
                ax.text(pos - 0.5, -620, f"{r['photo']}\n{float(r['similar']):.0f} %", ha="center", va="top", fontsize=8.8,
                        color=INK, linespacing=1.25)
            pos += 1.0
        pos += 0.7
    ax.set_xticks(ticks, labels, fontsize=8.6)
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel("register bits that toggle per block")
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, 8600)
    ax.text(-1.0, -960, "similar", ha="right", va="top", fontsize=8.8, color=INK2)
    ax.legend(loc="upper left", ncol=3, fontsize=8.6, handlelength=1.1, columnspacing=1.2)
    ax.set_title("c  switching activity in the RTL simulation, TSC off and on")
    save(fig, out)


# ---------------------------------------------------------------------------
def energy_compaction(out: Path):
    imgs = available_samples()
    names = ("camera", "moon", "coffee", "brick")
    fig = plt.figure(figsize=(17, 5.2))
    a, b, cb, c = fs.axes_row(fig, widths=[4.1, 4.1, 0.16, 5.0], gaps=[0.9, 0.14, 1.5], height=4.1, left=0.7, bottom=0.7)
    m = dct_matrix(8)
    sheet = np.ones((73, 73))
    for v in range(8):
        for u in range(8):
            t = np.outer(m[v], m[u])
            sheet[1 + 9 * v:9 + 9 * v, 1 + 9 * u:9 + 9 * u] = (t - t.min()) / (np.ptp(t) + 1e-12)
    a.imshow(sheet, cmap="gray", vmin=0, vmax=1, interpolation="nearest")
    a.add_patch(Rectangle((0.0, -0.4), 72.6, 9.4, fill=False, ec=ON, lw=2.2, clip_on=False))
    a.set_xticks([4.5 + 9 * k for k in range(8)], range(8))
    a.set_yticks([4.5 + 9 * k for k in range(8)], range(8))
    a.tick_params(length=0)
    a.grid(False)
    for sp in a.spines.values():
        sp.set_visible(False)
    a.set_xlabel("horizontal frequency u")
    a.set_ylabel("vertical frequency v")
    a.set_title("a  DCT basis; outlined: all a skipped block keeps")
    share = np.zeros((8, 8))
    curves = {}
    for n in names:
        f2 = (dct2d(blockify(imgs[n]) - 128.0) ** 2).reshape(-1, 8, 8).mean(0)
        share += f2 / f2.sum() / len(names)
        ac = f2.copy()
        ac[0, 0] = 0
        s = np.add.outer(np.arange(8), np.arange(8))
        curves[n] = [100 * ac[s <= z].sum() / ac.sum() for z in range(15)]
    im = b.imshow(np.log10(share), cmap=SEQ, vmin=-5, vmax=0)
    b.set_xticks(range(8))
    b.set_yticks(range(8))
    b.grid(False)
    b.set_xlabel("u")
    b.set_ylabel("v")
    b.set_title("b  mean share of the block energy, log scale")
    bar = fig.colorbar(im, cax=cb)
    bar.set_ticks([-5, -4, -3, -2, -1, 0])
    bar.set_ticklabels(["0.001 %", "0.01 %", "0.1 %", "1 %", "10 %", "100 %"])
    bar.outline.set_visible(False)
    for i, n in enumerate(names):
        c.plot(range(15), curves[n], "-o", color=S[i], ms=5, mec="white", mew=0.9, label=n)
    c.set_xlabel("size of the upper-left triangle, u + v ≤ s")
    c.set_ylabel("AC energy inside (%)")
    c.set_ylim(0, 102)
    c.set_xticks(range(0, 15, 2))
    c.legend(loc="lower right")
    c.set_title("c  AC energy in the upper-left triangle")
    save(fig, out)


# ---------------------------------------------------------------------------
def image_results(out: Path):
    imgs = available_samples()
    q = 75
    fig, axs = plt.subplots(2, 5, figsize=(17, 7.6))
    fig.subplots_adjust(wspace=0.05, hspace=0.2)
    crops = {"camera": (slice(0, 256), slice(128, 384)), "moon": (slice(128, 384), slice(128, 384))}
    for r, (name, crop) in enumerate(crops.items()):
        img = imgs[name]
        c0, _ = CoreProcessor(EXACT).forward(img)
        c1, res = CoreProcessor(TSCConfig()).forward(img)
        j0, j1 = codec_roundtrip(c0, q, img.shape)[0], codec_roundtrip(c1, q, img.shape)[0]
        diff = np.abs(j0.astype(int) - j1.astype(int))
        panels = [(img, name, "gray", 0, 255), (j0, f"TSC off, JPEG q{q}: {psnr(img, j0):.2f} dB", "gray", 0, 255),
                  (j1, f"TSC on, JPEG q{q}: {psnr(img, j1):.2f} dB", "gray", 0, 255),
                  (diff, "|difference|, darkest: 8 or more", SEQ, 0, 8)]
        for k, (im, title, cmap, lo, hi) in enumerate(panels):
            axs[r, k].imshow(im[crop], cmap=cmap, vmin=lo, vmax=hi, interpolation="nearest")
            axs[r, k].set_title(title, fontsize=9.8, fontweight="bold" if k == 0 else "normal", color=INK)
            _bare(axs[r, k])
        ax = axs[r, 4]
        ax.imshow(img[crop], cmap="gray", vmin=0, vmax=255, interpolation="nearest")
        up = np.ones((8, 8))
        n = np.kron(res.similar.sum(-1), up)[crop]
        ax.imshow(np.ma.masked_where(n == 0, n), cmap=SEQ, vmin=0, vmax=7, alpha=0.72, interpolation="nearest")
        sk = np.kron(res.skipped, up)[crop]
        ax.imshow(np.ma.masked_where(sk == 0, sk), cmap=LinearSegmentedColormap.from_list("o", [ON, ON]), alpha=0.9,
                  interpolation="nearest")
        ax.set_title(f"similar {100 * res.similar[..., 1:].mean():.0f} % (blue), skipped {100 * res.skipped.mean():.0f} % (orange)",
                     fontsize=9.4, fontweight="normal", color=INK)
        _bare(ax)
    save(fig, out)


# ---------------------------------------------------------------------------
def rate_distortion(out: Path):
    imgs = available_samples()
    qs = [10, 20, 30, 40, 50, 60, 70, 80, 90, 95]
    setups = [("floating-point DCT", None, "#bdbdbd"), ("12-bit core, TSC off", EXACT, OFF),
              ("first stage only", TSCConfig(skip=False), FIRST), ("both stages", TSCConfig(), ON)]
    fig, axs = plt.subplots(1, 4, figsize=(17, 4.4))
    fig.subplots_adjust(wspace=0.26)
    for ax, name in zip(axs, ("camera", "moon", "coffee", "brick")):
        img = imgs[name]
        for lab, tsc, col in setups:
            coef = float_dct_image(img) if tsc is None else CoreProcessor(tsc).forward(img)[0]
            pts = np.array([codec_psnr(img, coef, q) for q in qs], float)
            ax.plot(pts[:, 1] / img.size, pts[:, 0], "-" if tsc is None else "-o", color=col, label=lab, ms=4, lw=4 if tsc is None else 1.6,
                    mec="white", mew=0.8, zorder=2 if tsc is None else 3)
        ax.set_title(name)
        ax.set_xlabel("nonzero quantised coefficients per pixel")
        ax.set_ylabel("PSNR (dB)")
    axs[0].legend(loc="lower right", fontsize=8.6)
    save(fig, out)


def make_all(outdir: Path):
    fs.setup()
    outdir.mkdir(parents=True, exist_ok=True)
    paper_results(outdir / "paper_results.png")
    tsc_trace(outdir / "tsc_trace.png")
    tsc_quality(outdir / "tsc_quality.png")
    accuracy(outdir / "accuracy_12bit.png")
    savings(outdir / "tsc_savings.png")
    energy_compaction(outdir / "energy_compaction.png")
    image_results(outdir / "image_results.png")
    rate_distortion(outdir / "rate_distortion.png")
