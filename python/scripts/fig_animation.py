#!/usr/bin/env python3
"""Animation of the paper's processor at work: docs/figures/processor.gif.

Three blocks of a photo pass the processor, one frame per group of eight clocks,
then the decisions of the TSC unit are shown for all blocks of the photo.  Every
number comes from the bit-accurate model and its controller schedule.

    python3 python/scripts/fig_animation.py [--out docs/figures/processor.gif]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from matplotlib.colors import LinearSegmentedColormap, to_rgba
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "python"), str(Path(__file__).resolve().parent)]
import figstyle as fs  # noqa: E402
from figstyle import INK, INK2, ROLE, S  # noqa: E402

from loeffler2d import EXACT, CoreProcessor  # noqa: E402
from loeffler2d.codec import codec_psnr  # noqa: E402
from loeffler2d.core_model import OUTPUT_ORDER, block_clocks  # noqa: E402
from loeffler2d.images import available_samples  # noqa: E402
from loeffler2d.reference import blockify, idct2d  # noqa: E402

plt = fs.plt
BLUE, ORANGE = S[0], S[1]
VALUE = LinearSegmentedColormap.from_list("value", ["#b8431a", "#f7a57f", "#f3f3f3", "#8fbdf5", "#14509b"])
W, H = 1172, 470                                  # pixels


def shade(words) -> np.ndarray:
    """Signed words on a symmetric logarithmic scale, -1 .. 1."""
    w = np.asarray(words, float)
    return np.sign(w) * np.log1p(np.abs(w) / 6) / np.log1p(2048 / 6)


class Stage:
    """The picture: photo, block, engine, register bank, output and a status line."""

    def __init__(self, img: np.ndarray):
        self.fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
        self.img, (h, w) = img, img.shape
        self.nb = (h // 8, w // 8)
        t = self.fig.text
        t(0.018, 0.955, "2-D DCT processor on one modified Loeffler engine", fontsize=15, fontweight="bold", color=INK, va="center")
        self.photo = self._axes(20, 62, 344, 344)
        self.photo.imshow(img, cmap="gray", vmin=0, vmax=255, extent=(0, w, h, 0), interpolation="lanczos")
        self.overlay = self.photo.imshow(np.zeros((*self.nb, 4)), extent=(0, w, h, 0), interpolation="nearest")
        self.cursor = self.photo.add_patch(Rectangle((0, 0), 20, 20, fill=False, ec="#ffd21f", lw=2.8))
        self.photo.set_xlim(0, w)
        self.photo.set_ylim(h, 0)

        y0, side = 180, 152
        self.block = self._axes(400, y0, side, side)
        self.pixels = self.block.imshow(np.zeros((8, 8)), cmap="gray", vmin=0, vmax=255, extent=(0, 8, 8, 0))
        self.reading = self.block.add_patch(Rectangle((0, 0), 8, 1, fill=False, ec="#ffd21f", lw=3, clip_on=False))
        self.dropped = [self.block.add_patch(Rectangle((0, r), 8, 1, fc=to_rgba("#ffffff", 0.82), ec="none", hatch="////", lw=0))
                        for r in range(8)]
        self._head(400, "8×8 pixels")

        self.engine = self._axes(588, y0 - 18, 150, side + 36)
        self.engine.set_xlim(0, 150)
        self.engine.set_ylim(side + 36, 0)
        self.engine.add_patch(FancyBboxPatch((3, 3), 144, side + 30, boxstyle="round,pad=0,rounding_size=9", fc=ROLE["engine"][0],
                                             ec=ROLE["engine"][1], lw=1.8))
        self.engine.text(75, 25, "DCT engine", ha="center", va="center", fontsize=12.5, fontweight="bold", color=INK)
        self.engine.text(75, 43, "11 mult · 29 add", ha="center", va="center", fontsize=9.5, color=INK2)
        self.vector = self.engine.text(75, 73, "", ha="center", va="center", fontsize=11.5, color=INK)
        self.cells = [self.engine.add_patch(Rectangle((11 + 16 * k, 87), 16, 24, fc="#ffffff", ec="white", lw=1.2)) for k in range(8)]
        self.verdict = self.engine.text(75, 133, "", ha="center", va="center", fontsize=11.5, fontweight="bold", color=INK)
        self.reason = self.engine.text(75, 153, "", ha="center", va="center", fontsize=9.5, color=INK2)

        self.bank = self._axes(778, y0, side, side)
        self.stored = self.bank.imshow(np.zeros((8, 8)), cmap=VALUE, vmin=-1, vmax=1, extent=(0, 8, 8, 0))
        self.lines = [self.bank.text(8.25, r + 0.5, "", ha="left", va="center", fontsize=9.5, color=INK) for r in range(8)]
        self.used = [self.bank.add_patch(Rectangle((0, r), 8, 1, fc="#f7f7f7", ec="#dcdcdc", lw=0.8)) for r in range(8)]
        self.column = self.bank.add_patch(Rectangle((0, 0), 1, 8, fill=False, ec="#ffd21f", lw=3, clip_on=False))
        self._head(778, "register bank")
        self.bank.text(8.2, -0.45, "rows", ha="left", va="center", fontsize=9.5, color=INK2)

        self.out = self._axes(1004, y0, side, side)
        self.words = self.out.imshow(np.zeros((8, 8)), cmap=VALUE, vmin=-1, vmax=1, extent=(0, 8, 8, 0))
        self.empty = [self.out.add_patch(Rectangle((u, 0), 1, 8, fc="#f7f7f7", ec="#dcdcdc", lw=0.6)) for u in range(8)]
        self._head(1004, "2-D DCT")

        over = self._axes(0, 0, W, H)
        over.set_xlim(0, W)
        over.set_ylim(0, H)
        mid = y0 + side / 2
        for a, b, y in ((556, 588, mid), (738, 774, mid), (966, 1000, mid)):
            over.add_patch(FancyArrowPatch((a, y), (b, y), arrowstyle="-|>", mutation_scale=15, color=INK2, lw=1.6, shrinkA=0, shrinkB=0))
        # way back of the column pass
        over.plot([854, 854, 663, 663], [y0 - 6, 128, 128, y0 - 20], color=INK2, lw=1.6)
        over.add_patch(FancyArrowPatch((663, 140), (663, y0 - 17), arrowstyle="-|>", mutation_scale=15, color=INK2, lw=1.6))
        over.text(759, 134, "columns, second pass", ha="center", va="bottom", fontsize=9.5, color=INK2)
        self.status = t(400 / W, 84 / H, "", fontsize=12.5, color=INK, va="center", fontweight="bold")
        self.detail = t(400 / W, 60 / H, "", fontsize=11, color=INK2, va="center")
        self.caption = t(20 / W, 40 / H, "", fontsize=10, color=INK2, va="center")
        for x, mark, text in ((20, BLUE, "similar rows"), (136, ORANGE, "rows 4 to 7 skipped")):
            t(x / W, 18 / H, "■", fontsize=11, color=mark, va="center")
            t((x + 17) / W, 18 / H, text, fontsize=10, color=INK, va="center")

    def select(self, y: int, x: int) -> None:
        self.cursor.set_xy((8 * x - 6, 8 * y - 6))

    def _axes(self, x, y, w, h):
        ax = self.fig.add_axes((x / W, y / H, w / W, h / H))
        ax.axis("off")
        return ax

    def _head(self, x, text, w=152):
        self.fig.text((x + w / 2) / W, 348 / H, text, ha="center", va="center", fontsize=11.5, fontweight="bold", color=INK)

    def frame(self) -> Image.Image:
        self.fig.canvas.draw()
        return Image.fromarray(np.asarray(self.fig.canvas.buffer_rgba())[..., :3].copy())


def block_frames(stage: Stage, pos, pixels, res, rows, clock0: int):
    """One frame per group of eight clocks for one block; ``res`` holds the results of this block."""
    similar, skipped, words, line = res
    vectors = [("row", r) for r in range(5 if skipped else 8)] + [("col", u) for u in OUTPUT_ORDER]
    y, x = pos
    stage.select(y, x)
    stage.pixels.set_data(pixels)
    bank, members, done, skip_seen = np.zeros((8, 8)), {}, np.zeros(8, bool), False
    for g in range(len(vectors) + 2):
        a = vectors[g] if g < len(vectors) else None
        b = vectors[g - 1] if 0 < g <= len(vectors) else None
        c = vectors[g - 2] if g >= 2 else None
        if c and c[0] == "row" and not (skipped and c[1] == 4):
            r = c[1]
            if not similar[r]:
                bank[line[r]] = shade(rows[r])
            members.setdefault(int(line[r]), []).append(r)
            if skipped and r == 3:
                members[int(line[r])] += [4, 5, 6, 7]
        if c and c[0] == "col":
            done[c[1]] = True
        stage.reading.set_visible(bool(a and a[0] == "row"))
        if a and a[0] == "row":
            stage.reading.set_xy((0, a[1]))
        stage.column.set_visible(bool(a and a[0] == "col"))
        if a and a[0] == "col":
            stage.column.set_xy((a[1], 0))
        drop = bool(b and b == ("row", 4) and skipped)
        skip_seen = skip_seen or drop
        for r, p in enumerate(stage.dropped):
            p.set_visible(skip_seen and r >= 4)
        value = shade(rows[b[1]]) if b and b[0] == "row" else shade(words[:, b[1]]) if b else np.zeros(8)
        for k, cell in enumerate(stage.cells):
            cell.set_facecolor(VALUE(0.5 + 0.5 * value[k]) if b and not drop else "#ffffff")
        stage.vector.set_text("" if not b else f"row {b[1]}" if b[0] == "row" else f"column {b[1]}")
        verdict, reason, color = "", "", INK
        if drop:
            verdict, reason, color = "dropped", "rows 1–3 similar", ORANGE
        elif b and b[0] == "row":
            verdict, reason, color = (("similar", "not stored", ORANGE) if similar[b[1]] else ("stored", "differs", BLUE))
        elif b:
            verdict, reason, color = "output", "eight coefficients", ROLE["out"][1]
        stage.verdict.set_text(verdict)
        stage.verdict.set_color(color)
        stage.reason.set_text(reason)
        stage.stored.set_data(bank)
        for r in range(8):
            stage.used[r].set_visible(r not in members)
            m = members.get(r, [])
            stage.lines[r].set_text(f"{m[0]}–{m[-1]}" if len(m) > 2 else ", ".join(map(str, m)))
        stage.words.set_data(shade(words))
        for u in range(8):
            stage.empty[u].set_visible(not done[u])
        group = "00" if not c else "01" if c[0] == "col" or not (similar[c[1]] or (skipped and c[1] == 4)) else "10"
        stage.status.set_text(f"clock {8 * g:3d} of {104 if skipped else 128}")
        stage.detail.set_text({"00": "state 00: read", "01": "state 01: read and write", "10": "state 10: read, nothing to write"}[group])
        yield stage.frame(), 210 if g else 500


def make(out: Path) -> None:
    fs.setup()
    img = available_samples()["camera"]
    b = blockify(img)
    proc = CoreProcessor()
    res = proc.transform_blocks(b)
    n_sim, skipped = res.similar.sum(-1), res.skipped
    contrast = b.reshape(*b.shape[:2], -1).std(-1)

    def pick(mask):
        ij = np.argwhere(mask)
        return tuple(ij[np.argmax([contrast[tuple(p)] for p in ij])])

    error = np.abs(idct2d(res.words * proc.coef_lsb) + 128 - b).max((-2, -1))
    picks = [pick((n_sim == 0) & (contrast < 60)), pick((n_sim >= 3) & ~skipped), pick(skipped & (error < 6) & (b.mean((-2, -1)) > 100))]
    stage = Stage(img)
    overlay = np.zeros((*stage.nb, 4))
    color = np.where(skipped[..., None], np.array(to_rgba(ORANGE, 0.85)), np.array(to_rgba(BLUE, 1.0)))
    color[..., 3] = np.where(skipped, 0.85, 0.72 * n_sim / 7 + 0.12 * (n_sim > 0))
    frames, times = [], []
    captions = ("a block with texture: every row is stored", "a block with similar rows", "a uniform block: rows 4 to 7 are not computed")
    for p, text in zip(picks, captions):
        stage.caption.set_text(text)
        for f, t in block_frames(stage, p, b[p], (res.similar[p], bool(skipped[p]), res.words[p], res.tsc.line[p]), res.row_words[p], 0):
            frames.append(f)
            times.append(t)
        overlay[p] = color[p]
        stage.overlay.set_data(overlay)
    # all blocks of the photo
    stage.caption.set_text("decisions for all blocks of the photo")
    order, clocks = np.arange(n_sim.size), block_clocks(skipped).ravel()
    steps = np.linspace(0, n_sim.size, 27).astype(int)[1:]
    for last in steps:
        m = order.reshape(stage.nb) < last
        overlay[m] = color[m]
        stage.overlay.set_data(overlay)
        y, x = divmod(int(last) - 1, stage.nb[1])
        stage.select(y, x)
        stage.status.set_text(f"{last:,} blocks in {clocks[:last].sum():,} clocks".replace(",", " "))
        stage.detail.set_text(f"{100 * n_sim.ravel()[:last].sum() / (7 * last):.0f} % of the rows are similar and not stored")
        frames.append(stage.frame())
        times.append(80)
    exact = CoreProcessor(EXACT).forward(img)[0]
    loss = codec_psnr(img, proc.forward(img)[0], 75)[0] - codec_psnr(img, exact, 75)[0]
    stage.cursor.set_visible(False)
    stage.detail.set_text(f"{100 * n_sim.mean() / 7:.0f} % of the rows are similar and not stored; "
                          f"JPEG quality 75 changes by {loss:.2f} dB".replace("-", "−"))
    frames.append(stage.frame())
    times.append(3200)

    # one palette for all frames keeps the file small
    sheet = Image.new("RGB", (W, 6 * H))
    for i, k in enumerate(np.linspace(0, len(frames) - 1, 6).astype(int)):
        sheet.paste(frames[k], (0, i * H))
    palette = sheet.quantize(160, method=Image.Quantize.MEDIANCUT)
    colors = np.array(palette.getpalette()).reshape(-1, 3)
    colors[(colors > 246).all(1)] = 255               # the background stays white
    palette.putpalette(colors.ravel().tolist())
    gif = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    out.parent.mkdir(parents=True, exist_ok=True)
    gif[0].save(out, save_all=True, append_images=gif[1:], duration=times, loop=0, disposal=1)
    plt.close(stage.fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "figures" / "processor.gif")
    make(ap.parse_args().out)
