"""Figures of the image-size study (results/size_study.csv) and of the frame rate."""

from __future__ import annotations

import csv
import sys
import textwrap
from pathlib import Path

import numpy as np
from matplotlib import patheffects
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LinearSegmentedColormap, Normalize, to_rgba
from matplotlib.patches import Patch

import figstyle as fs
from figstyle import BLUE, INK, INK2, S, plt, save

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from loeffler2d import CoreProcessor  # noqa: E402
from loeffler2d.photos import PHOTOS, pyramid  # noqa: E402

from size_study import F_CLK_HZ, read_csv  # noqa: E402

SEQ = LinearSegmentedColormap.from_list("seq_blue", [BLUE[k] for k in (100, 200, 300, 400, 500, 600, 700)])
FIGURE_PHOTOS = ("retina", "moon", "cell", "camera", "brick", "coffee")
COLOR = {name: S[i] for i, name in enumerate(FIGURE_PHOTOS)}
LABEL = {"hubble_deep_field": "hubble deep field", "immunohistochemistry": "immunohisto."}
FORMATS = [("QCIF", 176, 144), ("CIF", 352, 288), ("VGA", 640, 480), ("720p", 1280, 720),
           ("1080p", 1920, 1080), ("4K UHD", 3840, 2160), ("8K UHD", 7680, 4320)]


def _label(name: str) -> str:
    return LABEL.get(name, name)


def _thousands(n) -> str:
    return f"{int(n):,}".replace(",", "\u2009")


def _bare(ax):
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)


# ---------------------------------------------------------------------------
def photo_set(out: Path, rows):
    """The 16 photos at the size of their 1/1 crop, with resolution, blocks and content."""
    full = {r["photo"]: r for r in rows if int(r["k"]) == 1}
    fw, fh = 16.6, 6.3
    fig = plt.figure(figsize=(fw, fh))
    ncol, w, h, gx = 8, 1.82, 1.5, 0.24
    cell_h = 0.25 + h + 0.95
    for i, p in enumerate(PHOTOS):
        rr, cc = divmod(i, ncol)
        x = 0.1 + cc * (w + gx)
        top = fh - 0.55 - rr * cell_h
        fig.text(x / fw, top / fh, _label(p.name), fontsize=9.8, fontweight="bold", color=INK, va="top")
        ax = fig.add_axes((x / fw, (top - 0.25 - h) / fh, w / fw, h / fh))
        ax.set_anchor("NW")
        ax.imshow(pyramid(p.name, (1,))[1], cmap="gray", vmin=0, vmax=255, interpolation="lanczos")
        _bare(ax)
        r = full[p.name]
        ytxt = top - 0.25 - h - 0.07
        fig.text(x / fw, ytxt / fh, f"{int(r['width'])}×{int(r['height'])} · {_thousands(r['blocks'])} blocks",
                 fontsize=8.3, color=INK, va="top")
        fig.text(x / fw, (ytxt - 0.2) / fh, "\n".join(textwrap.wrap(p.content, 30)), fontsize=7.8, color=INK2,
                 va="top", linespacing=1.2)
    fig.text(0.006, 1 - 0.12 / fh, "Photo set of the size study: 16 photos as 8-bit luma, cropped to a multiple "
             "of 64 px; each runs at this size and at 1/2, 1/4 and 1/8 of it", ha="left", va="top",
             fontsize=11.5, fontweight="bold", color=INK)
    save(fig, out, dpi=135)


# ---------------------------------------------------------------------------
def size_pyramid(out: Path, names=("retina", "rocket")):
    """Same scene at four sizes with the TSC decision of every block."""
    proc = CoreProcessor()
    side, gap, left = 3.55, 0.3, 0.3
    data = {name: pyramid(name) for name in names}
    heights = [side * min(im.shape[0] / im.shape[1] for im in data[n].values()) for n in names]
    t_title, t_cap, t_gap, t_head = 0.32, 0.36, 0.32, 0.62
    fh = t_head + sum(t_title + h + t_cap for h in heights) + t_gap * (len(names) - 1)
    fw = 16.9
    fig = plt.figure(figsize=(fw, fh))
    top = fh - t_head
    for r, name in enumerate(names):
        ph = heights[r]
        for c, k in enumerate(sorted(data[name])):
            img = data[name][k]
            x = left + c * (side + gap)
            ax = fig.add_axes((x / fw, (top - t_title - ph) / fh, side / fw, ph / fh))
            res = proc.forward(img)[1]
            n_sim = res.similar.sum(-1)
            overlay = SEQ(n_sim / 7.0)
            overlay[..., 3] = np.where(n_sim > 0, 0.62, 0.0)
            overlay[res.skipped] = to_rgba(S[1], 0.92)
            ext = (0, img.shape[1], img.shape[0], 0)
            ax.imshow(img, cmap="gray", vmin=0, vmax=255, interpolation="nearest", extent=ext)
            ax.imshow(overlay, interpolation="nearest", extent=ext)
            if k >= 4:  # block grid where a block is large enough to see
                for g in range(8, img.shape[1], 8):
                    ax.axvline(g, color="white", lw=0.35, alpha=0.6)
                for g in range(8, img.shape[0], 8):
                    ax.axhline(g, color="white", lw=0.35, alpha=0.6)
            ax.set_xlim(0, img.shape[1])
            ax.set_ylim(img.shape[0], 0)
            _bare(ax)
            ax.set_title(f"{'abcdefgh'[r * 4 + c]}  {_label(name)} 1/{k}: {img.shape[1]}×{img.shape[0]} px, "
                         f"{_thousands(n_sim.size)} blocks", fontsize=9.8)
            ax.text(0.0, -0.03, f"{100 * res.similar[..., 1:].mean():.0f} % similar rows · "
                                f"{100 * res.skipped.mean():.0f} % skipped blocks",
                    transform=ax.transAxes, fontsize=8.8, color=INK2, va="top")
        top -= t_title + ph + t_cap + t_gap
    xl = left + 4 * (side + gap) + 0.05
    cax = fig.add_axes((xl / fw, 0.42, 0.16 / fw, 0.42))
    cb = fig.colorbar(ScalarMappable(Normalize(0, 7), SEQ), cax=cax)
    cb.set_label("similar rows in the block", color=INK2)
    cb.outline.set_visible(False)
    fig.legend(handles=[Patch(color=S[1], alpha=0.92, label="rows 4..7\nskipped")],
               loc="upper left", bbox_to_anchor=(xl / fw - 0.004, 0.36), fontsize=8.8, handlelength=1.2)
    fig.text(0.006, 1 - 0.1 / fh, "The same scenes at four sizes: at lower resolution an 8×8 block covers more of "
             "the scene and fewer of its rows are similar", ha="left", va="top",
             fontsize=11.5, fontweight="bold", color=INK)
    save(fig, out, dpi=140)


# ---------------------------------------------------------------------------
def size_metrics(out: Path, rows):
    by = {}
    for r in rows:
        by.setdefault(r["photo"], []).append(r)
    fig, axs = plt.subplots(1, 4, figsize=(17.2, 4.6), gridspec_kw={"wspace": 0.28, "left": 0.045, "right": 0.99})
    panels = [
        ("similar_tsc", "similar rows (%)", "a  similar rows"),
        ("skipped_tsc", "skipped blocks (%)", "b  blocks with rows 4..7 skipped"),
        ("clocks", "clocks per block", "c  clocks per block"),
        ("dq", "PSNR change, JPEG quality 75 (dB)", "d  cost inside a codec"),
    ]
    for ax, (key, ylab, title) in zip(axs, panels):
        for name in FIGURE_PHOTOS:
            rr = sorted(by[name], key=lambda r: r["width"] * r["height"])
            x = [r["width"] * r["height"] / 1e6 for r in rr]
            y = {"clocks": lambda r: (r["clocks_tsc"] - 16) / r["blocks"],
                 "dq": lambda r: r["q75_tsc"] - r["q75_off"]}.get(key, lambda r, key=key: r[key])
            ax.plot(x, [y(r) for r in rr], "-o", color=COLOR[name], ms=5, lw=1.6, label=_label(name), mec="white", mew=0.8)
        ax.set_xscale("log")
        ax.set_xlabel("image size (megapixels)")
        ax.set_ylabel(ylab)
        ax.set_title(title)
        ax.set_xticks([0.003, 0.01, 0.03, 0.1, 0.3, 1, 2], ["0.003", "0.01", "0.03", "0.1", "0.3", "1", "2"])
        ax.minorticks_off()
    axs[2].axhline(128, color=INK, lw=1.0, ls=(0, (3, 3)))
    axs[2].set_ylim(119.5, 129.2)
    axs[2].text(1.95, 128.15, "128: nothing skipped", fontsize=8.6, color=INK2, ha="right", va="bottom")
    axs[3].axhline(-0.1, color=S[7], lw=1.2)
    axs[3].text(2.5, -0.09, "−0.1 dB", fontsize=8.6, color=INK2, ha="right", va="bottom")
    axs[0].legend(loc="upper left", fontsize=8.6, handlelength=1.6, borderaxespad=0.2)
    fig.text(0.0, -0.035, "Each line is one photo at 1/8, 1/4, 1/2 and 1/1 of its resolution (area averaging). TSC settings of the "
                          "paper: 0.005, step 0.001, maximum 0.010. All 16 photos: results/size_study.md.", fontsize=8.8, color=INK2)
    save(fig, out)


# ---------------------------------------------------------------------------
def throughput(out: Path, rows, measured: dict | None = None):
    """Frame rate at the clock of the paper for both architectures."""
    fig, ax = plt.subplots(figsize=(11, 5.6))
    px = np.logspace(3, 7.6, 300)
    curves = [("core", 128, 16, S[0], "processor of the paper: 1 sample per clock, 128 clocks per block"),
              ("row_parallel", 8, 25, S[2], "row-parallel variant: 8 samples per clock, 8 clocks per block")]
    for arch, per_block, extra, col, lab in curves:
        ax.plot(px / 1e6, F_CLK_HZ / (px / 64 * per_block + extra), color=col, lw=2.0, label=lab)
        if measured and measured.get(arch):
            p = np.array(measured[arch], float)
            ax.plot(p[:, 0] / 1e6, F_CLK_HZ / p[:, 1], "o", color=col, ms=5, mec="white", mew=0.8, zorder=3)
        for name, w, h in FORMATS:
            f = F_CLK_HZ / (w * h / 64 * per_block + extra)
            ax.plot([w * h / 1e6], [f], "s", color=INK, ms=4.5, zorder=4)
            text = f"{name}, {_thousands(round(f)) if f >= 100 else f'{f:.1f}'} fps" if arch == "core" else f"{_thousands(round(f))}"
            ax.annotate(text, (w * h / 1e6, f), xytext=(7, 6), textcoords="offset points", fontsize=8.6, color=INK,
                        path_effects=[patheffects.withStroke(linewidth=2.6, foreground="white")])
    if measured:
        ax.plot([], [], "o", color="#8f8f8f", ms=5, label="clocks measured in the RTL simulation of the 64 photo sets")
    for ref in (30, 60):
        ax.axhline(ref, color=fs.AXIS, lw=1.0)
        ax.text(1.05e-3, ref * 1.08, f"{ref} fps", fontsize=8.4, color=INK2)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(1e-3, 80)
    ax.set_ylim(2, 3e6)
    ax.set_xlabel("frame size (megapixels)")
    ax.set_ylabel("frames per second")
    ax.set_title(f"Frame rate at the {F_CLK_HZ / 1e6:.0f} MHz clock of the paper")
    ax.legend(loc="upper right", fontsize=8.8)
    save(fig, out)


def measured_clocks(path: Path) -> dict | None:
    """{architecture: [(pixels, clocks), ...]} of the photo regression, or None."""
    if not path.exists():
        return None
    out = {"core": [], "row_parallel": []}
    with path.open() as f:
        for r in csv.DictReader(f):
            for arch, pts in out.items():
                for mode in ("exact", "tsc"):
                    if r[f"rtl_{arch}_{mode}"] == "PASS":
                        pts.append((int(r["blocks"]) * 64, int(r[f"clocks_{arch}_{mode}"])))
    return out


def make_all(outdir: Path):
    fs.setup()
    rows = read_csv(ROOT / "results" / "size_study.csv")
    photo_set(outdir / "photo_set.png", rows)
    size_pyramid(outdir / "size_pyramid.png")
    size_metrics(outdir / "size_metrics.png", rows)
    throughput(outdir / "throughput.png", rows, measured_clocks(ROOT / "results" / "rtl_clocks.csv"))
