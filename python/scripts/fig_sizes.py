"""Figures of the image-size study (results/size_study.csv)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

import figstyle as fs
from figstyle import BLUE, INK, INK2, S, plt, save

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from loeffler2d import FixedPointConfig, ModifiedLoeffler2D, TSCConfig  # noqa: E402
from loeffler2d.photos import FIGURE_PHOTOS, PHOTOS, pyramid  # noqa: E402

from size_study import F_CLK_HZ, FILL_CYCLES, read_csv  # noqa: E402

SEQ = LinearSegmentedColormap.from_list("seq_blue", [BLUE[k] for k in (100, 200, 300, 400, 500, 600, 700)])
COLOR = {name: S[i] for i, name in enumerate(FIGURE_PHOTOS)}
LABEL = {"hubble_deep_field": "hubble deep field", "immunohistochemistry": "immunohisto."}
FORMATS = [("QCIF", 176, 144), ("CIF", 352, 288), ("VGA", 640, 480), ("720p", 1280, 720),
           ("1080p", 1920, 1080), ("4K UHD", 3840, 2160), ("8K UHD", 7680, 4320)]


def _label(name: str) -> str:
    return LABEL.get(name, name)


def _rows(csv_path: Path):
    rows = read_csv(csv_path)
    by = {}
    for r in rows:
        by.setdefault(r["photo"], []).append(r)
    for v in by.values():
        v.sort(key=lambda r: r["width"] * r["height"])
    return rows, by


# ---------------------------------------------------------------------------
def _thousands(n) -> str:
    return f"{int(n):,}".replace(",", "\u2009")


def fig_photo_set(out: Path, rows):
    """The 16 photos at the size of their 1/1 crop, with resolution, blocks and content."""
    import textwrap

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
        img = pyramid(p.name, (1,))[1]
        ax.imshow(img, cmap="gray", vmin=0, vmax=255, interpolation="lanczos")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for sp in ax.spines.values():
            sp.set_visible(False)
        r = full[p.name]
        ytxt = top - 0.25 - h - 0.07
        fig.text(x / fw, ytxt / fh, f"{int(r['width'])}×{int(r['height'])} · {_thousands(r['blocks'])} blocks",
                 fontsize=8.3, color=INK, va="top")
        fig.text(x / fw, (ytxt - 0.2) / fh, "\n".join(textwrap.wrap(p.content, 30)), fontsize=7.8, color=INK2,
                 va="top", linespacing=1.2)
    fig.text(0.006, 1 - 0.12 / fh, "Photo set of the size study: 16 photos as 8-bit luma, cropped to a multiple "
             "of 64 px; each runs at this size and at 1/2, 1/4 and 1/8 of it", ha="left", va="top",
             fontsize=11.5, fontweight="bold", color=INK)
    save(fig, out / "photo_set.png", dpi=135)


# ---------------------------------------------------------------------------
def _decision_overlay(nrep: np.ndarray, apx: np.ndarray, alpha: float = 0.62) -> np.ndarray:
    """RGBA per block: orange if approximated, blue by replaced rows, clear otherwise."""
    from matplotlib.colors import to_rgba

    rgba = SEQ(np.clip(nrep, 0, 7) / 7.0)
    rgba[..., 3] = np.where(nrep > 0, alpha, 0.0)
    rgba[apx.astype(bool)] = to_rgba(S[1], alpha)
    return rgba


def fig_size_pyramid(out: Path, names=("retina", "rocket")):
    """Same scene at four sizes with the TSC decision of every block."""
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize
    from matplotlib.patches import Patch

    proc = ModifiedLoeffler2D(FixedPointConfig(), TSCConfig())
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
            _, res = proc.forward(img)
            bh, bw = img.shape[0] // 8, img.shape[1] // 8
            nrep = res.replaced.sum(-1).reshape(bh, bw)
            apx = res.approx.reshape(bh, bw)
            ext = (0, img.shape[1], img.shape[0], 0)
            ax.imshow(img, cmap="gray", vmin=0, vmax=255, interpolation="nearest", extent=ext)
            ax.imshow(_decision_overlay(nrep, apx), interpolation="nearest", extent=ext)
            if k >= 4:  # block grid where a block is large enough to see
                for gxx in range(8, img.shape[1], 8):
                    ax.axvline(gxx, color="white", lw=0.35, alpha=0.6)
                for gyy in range(8, img.shape[0], 8):
                    ax.axhline(gyy, color="white", lw=0.35, alpha=0.6)
            ax.set_xlim(0, img.shape[1])
            ax.set_ylim(img.shape[0], 0)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.grid(False)
            letter = "abcdefgh"[r * 4 + c]
            ax.set_title(f"{letter}  {_label(name)} 1/{k}: {img.shape[1]}×{img.shape[0]} px, "
                         f"{_thousands(bh * bw)} blocks", fontsize=9.8)
            ax.text(0.0, -0.03, f"{100 * res.replaced[..., 1:].mean():.0f} % rows replaced · "
                                f"{100 * res.approx.mean():.1f} % blocks approximated",
                    transform=ax.transAxes, fontsize=8.8, color=INK2, va="top")
        top -= t_title + ph + t_cap + t_gap
    xl = left + 4 * (side + gap) + 0.05
    cax = fig.add_axes((xl / fw, 0.42, 0.16 / fw, 0.42))
    cb = fig.colorbar(ScalarMappable(Normalize(0, 7), SEQ), cax=cax)
    cb.set_label("rows replaced in the block", color=INK2)
    cb.outline.set_visible(False)
    fig.legend(handles=[Patch(color=S[1], alpha=0.75, label="approximated\nblock (stage 2)")],
               loc="upper left", bbox_to_anchor=(xl / fw - 0.004, 0.36), fontsize=8.8, handlelength=1.2)
    fig.text(0.006, 1 - 0.1 / fh, "The same scenes at four sizes: at lower resolution an 8×8 block spans more of "
             "the scene, its rows differ more and fewer are replaced (t0 = 0.001)", ha="left", va="top",
             fontsize=11.5, fontweight="bold", color=INK)
    save(fig, out / "size_pyramid.png", dpi=140)


# ---------------------------------------------------------------------------
def fig_size_metrics(out: Path, rows, by):
    fig, axs = plt.subplots(1, 4, figsize=(17.2, 4.6), gridspec_kw={"wspace": 0.32})
    panels = [
        ("rows_replaced_t1", "rows replaced (%)", "a  rows replaced"),
        ("blocks_approx_t1", "blocks approximated (%)", "b  blocks approximated (stage 2)"),
        ("ops", "column-pass operations (% of exact)", "c  column-pass mult + add"),
        ("dq", "JPEG q75 PSNR change (dB)", "d  cost inside a codec (q75)"),
    ]
    for ax, (key, ylab, title) in zip(axs, panels):
        for name in FIGURE_PHOTOS:
            rr = by[name]
            x = [r["width"] * r["height"] / 1e6 for r in rr]
            if key == "ops":
                y = [100 * (r["col_mult_t1"] + r["col_add_t1"]) / 320 for r in rr]
            elif key == "dq":
                y = [r["q75_t1"] - r["q75_exact"] for r in rr]
            else:
                y = [r[key] for r in rr]
            ax.plot(x, y, "-o", color=COLOR[name], ms=4.5, lw=1.6, label=_label(name),
                    mec="white", mew=0.8)
        ax.set_xscale("log")
        ax.set_xlabel("image size (megapixels)")
        ax.set_ylabel(ylab)
        ax.set_title(title)
        ax.set_xticks([0.003, 0.01, 0.03, 0.1, 0.3, 1, 2])
        ax.set_xticklabels(["0.003", "0.01", "0.03", "0.1", "0.3", "1", "2"])
    axs[2].axhline(100, color=fs.AXIS, lw=1.2)
    lo = axs[2].get_ylim()[0]
    axs[2].text(0.0032, lo + 0.6, "100 % = exact transform\n(88 mult + 232 add per block)", fontsize=8.5,
                color=INK2, va="bottom")
    axs[3].axhline(0, color=fs.AXIS, lw=1.2)
    for name in ("cell", "retina"):
        r = by[name][-1]
        axs[3].annotate(f"{_label(name)} {r['q75_t1'] - r['q75_exact']:+.2f} dB".replace("-", "\u2212"),
                        (r["width"] * r["height"] / 1e6, r["q75_t1"] - r["q75_exact"]), xytext=(-8, -2),
                        textcoords="offset points", ha="right", va="top", fontsize=8.5, color=INK)
    axs[0].legend(loc="upper left", ncol=1, fontsize=8.6, handlelength=1.6, borderaxespad=0.2)
    fig.text(0.0, -0.035, "Each line is one photo at 1/8, 1/4, 1/2 and 1/1 of its resolution (area averaging, no "
                          "upsampling); t0 = 0.001, step 0.001, tmax 0.010, min_sim 3, zone 5. "
                          "All 16 photos: results/size_study.md.", fontsize=8.8, color=INK2)
    save(fig, out / "size_metrics.png")


# ---------------------------------------------------------------------------
def fig_throughput(out: Path, rows, measured=None):
    """Frame rate at the paper's 207 MHz clock: 8 cycles per block + pipeline fill."""
    fig, ax = plt.subplots(figsize=(10.5, 5.0))
    px = np.logspace(3, 7.6, 300)
    fps = F_CLK_HZ / (px / 8 + FILL_CYCLES)
    ax.plot(px / 1e6, fps, color=S[0], lw=2.0, label="8 cycles per 8×8 block + 25 fill cycles, 207 MHz")
    pts = np.array([[r["width"] * r["height"], r["cycles"]] for r in rows])
    if measured is not None:
        pts = np.array(measured, float)
    ax.plot(pts[:, 0] / 1e6, F_CLK_HZ / pts[:, 1], "o", color=S[1], ms=5, mec="white", mew=0.8,
            label="the 64 photo sizes of the study" + (" (cycles measured in RTL simulation)" if measured is not None
                                                        else " (cycle model)"), zorder=3)
    for name, w, h in FORMATS:
        p = w * h
        f = F_CLK_HZ / (p / 8 + FILL_CYCLES)
        ax.plot([p / 1e6], [f], "s", color=INK, ms=4.5, zorder=3)
        ax.annotate(f"{name} {w}×{h}\n{f:,.0f} fps".replace(",", " "), (p / 1e6, f), xytext=(7, 6),
                    textcoords="offset points", fontsize=8.4, color=INK, linespacing=1.15)
    for ref in (30, 60):
        ax.axhline(ref, color=fs.AXIS, lw=1.0)
        ax.text(1.05e-3, ref * 1.08, f"{ref} fps", fontsize=8.4, color=INK2)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(1e-3, 60)
    ax.set_ylim(15, 3e6)
    ax.set_xlabel("frame size (megapixels)")
    ax.set_ylabel("frames per second")
    ax.set_title("Frame rate of the processor at the paper's 207 MHz clock (1.656 Gpixel/s in steady state)")
    ax.legend(loc="upper right", fontsize=8.8)
    save(fig, out / "throughput.png")


def measured_cycles(path: Path):
    """[(pixels, cycles)] of every passing RTL run of the photo regression, or None."""
    import csv

    if not path.exists():
        return None
    pts = []
    with path.open() as f:
        for r in csv.DictReader(f):
            for mode in ("exact", "tsc"):
                if r.get(f"rtl_{mode}") == "PASS" and r.get(f"cycles_{mode}"):
                    pts.append((int(r["width"]) * int(r["height"]), int(r[f"cycles_{mode}"])))
    return pts or None


def make_all(outdir: Path, csv_path: Path = ROOT / "results" / "size_study.csv", measured=None):
    fs.setup()
    rows, by = _rows(csv_path)
    fig_photo_set(outdir, rows)
    fig_size_pyramid(outdir)
    fig_size_metrics(outdir, rows, by)
    fig_throughput(outdir, rows, measured)
