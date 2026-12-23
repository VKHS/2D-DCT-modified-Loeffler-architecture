"""Test images: scikit-image samples (if installed) and deterministic synthetic scenes."""

from __future__ import annotations

import numpy as np

#: scikit-image sample images used in the evaluation (all CC0 / public domain)
SAMPLE_IMAGES = ("camera", "moon", "coffee", "chelsea", "brick", "gravel", "clock", "rocket")


def _to_gray_u8(im: np.ndarray) -> np.ndarray:
    im = np.asarray(im)
    if im.dtype == bool:
        im = im.astype(np.uint8) * 255
    if im.ndim == 3:
        im = im[..., :3].astype(float) @ np.array([0.299, 0.587, 0.114])
    if im.dtype != np.uint8:
        im = np.asarray(im, float)
        if im.max() <= 1.0:
            im = im * 255.0
        im = np.clip(np.round(im), 0, 255).astype(np.uint8)
    h, w = im.shape
    return np.ascontiguousarray(im[: h - h % 8, : w - w % 8])


def load_sample(name: str) -> np.ndarray:
    """Grey 8-bit sample image cropped to a multiple of 8 (synthetic fallback)."""
    try:
        import skimage.data as skd

        return _to_gray_u8(getattr(skd, name)())
    except Exception:  # pragma: no cover - fallback without scikit-image
        return synthetic_scene(256, seed=sum(map(ord, name)))


def available_samples() -> dict[str, np.ndarray]:
    return {n: load_sample(n) for n in SAMPLE_IMAGES}


def _fractal_noise(n: int, beta: float, rng: np.random.Generator) -> np.ndarray:
    f = np.fft.fftfreq(n)
    r = np.sqrt(f[:, None] ** 2 + f[None, :] ** 2)
    r[0, 0] = 1.0
    spec = (rng.standard_normal((n, n)) + 1j * rng.standard_normal((n, n))) / r ** (beta / 2)
    spec[0, 0] = 0
    img = np.real(np.fft.ifft2(spec))
    return (img - img.mean()) / (img.std() + 1e-12)


def synthetic_scene(n: int = 256, seed: int = 7) -> np.ndarray:
    """Natural-looking test scene: 1/f^2 texture, sky gradient, disc, bars, text-like edges."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n] / n
    img = 128 + 38 * _fractal_noise(n, 3.0, rng)
    sky = y < 0.32
    img[sky] = (210 - 60 * y[sky] / 0.32 + 1.5 * _fractal_noise(n, 4.0, rng)[sky])
    disc = (x - 0.72) ** 2 + (y - 0.62) ** 2 < 0.018
    img[disc] = 235
    bars = (x > 0.08) & (x < 0.40) & (y > 0.70) & (y < 0.92)
    img[bars] = np.where((np.floor(x[bars] * 48) % 2) == 0, 30, 220)
    return np.clip(np.round(img), 0, 255).astype(np.uint8)


# --------------------------------------------------------------------------
# blocks for the RTL / HLS / MATLAB golden vectors
# --------------------------------------------------------------------------

def _row_at_threshold(kept: np.ndarray, m: int, rng: np.random.Generator) -> np.ndarray:
    """A row close to ``kept`` that is similar at threshold index m but not at m - 1.

    The integer comparison of both architectures is evaluated, so the decision is
    exactly on the wanted side of the threshold in both of them.
    """
    from .core_model import CoreProcessor
    from .row_parallel import RowParallelProcessor
    from .tsc import EXACT, threshold_table

    rows = np.clip(kept + rng.integers(-1, 2, (16384, 8)), 0, 255)
    rows = rows[: len(rows) // 8 * 8].reshape(-1, 8, 8)
    ok = np.ones(rows.shape[:2], dtype=bool)
    for proc, lsb in ((CoreProcessor(EXACT), CoreProcessor().cfg.row_lsb),
                      (RowParallelProcessor(EXACT), RowParallelProcessor().fixed.row_lsb)):
        ref = proc.transform_blocks(np.tile(kept, (8, 1))).row_words[0]
        d = np.abs(proc.transform_blocks(rows).row_words - ref).max(axis=-1)
        t = threshold_table(lsb, 17)
        ok &= (d >= t[m - 1]) & (d < t[m])
    return rows[ok][0]


def tsc_blocks(seed: int = 2019) -> np.ndarray:
    """Directed blocks for the TSC unit.

    * eight blocks with every similar / not similar combination of rows 1, 2, 3
      (only the last one triggers the second stage) and random rows 4..7;
    * for every threshold m = 0.005 .. 0.010 a block that raises the threshold to
      m with dissimilar rows, then applies one difference just below m (similar)
      and one just above m (not similar);
    * drifts: every row is close to its neighbour, but the distance to the kept
      row grows until the row is stored.
    """
    rng = np.random.default_rng(seed)
    out = []
    for pattern in range(8):
        kept = rng.integers(40, 216, 8)
        rows = [kept]
        for r in range(1, 4):
            if (pattern >> (r - 1)) & 1:
                rows.append(_row_at_threshold(kept, 3, rng))
            else:
                kept = rng.integers(40, 216, 8)
                rows.append(kept)
        out.append(rows + [rng.integers(0, 256, 8) for _ in range(4)])
    for m in range(5, 11):
        rows = [rng.integers(40, 216, 8) for _ in range(1 + m - 5)]  # every new row raises the threshold
        kept = rows[-1]
        rows += [_row_at_threshold(kept, m, rng), _row_at_threshold(kept, m + 1, rng)]
        while len(rows) < 8:
            rows.append(_row_at_threshold(rows[-1], 4, rng))
        out.append(rows)
    for amplitude in (1, 2):
        base = rng.integers(60, 180, 8)
        step = (_row_at_threshold(base, 4, rng) - base) * amplitude
        out.append([base + r * step for r in range(8)])
    ramp = np.zeros((8, 8), dtype=int) + rng.integers(60, 180, 8)
    ramp[5:] += 3
    out.append(ramp)
    return np.clip(np.asarray(out), 0, 255).astype(np.uint8)


def ladder_blocks(proc, cfg, seed: int = 7) -> np.ndarray:
    """Blocks that probe the threshold table of one processor entry by entry.

    With the settings ``cfg`` row r of a block of unrelated rows is compared with
    threshold index m = min(t0 + (r - 1) * step, tmax).  For every m that can be
    reached one block holds, at that row, a row at distance TI[m] - 1 from the kept
    one (similar) followed by a row at distance TI[m] (not similar): an entry of
    the table that is wrong by one changes the result.  A flat block and a block of
    equal rows follow, which also exercise the second stage.
    """
    from .tsc import EXACT, threshold_table

    rng = np.random.default_rng(seed)
    exact = type(proc)(EXACT)
    lsb = proc.cfg.row_lsb if hasattr(proc, "cfg") else proc.fixed.row_lsb
    ti = threshold_table(lsb)

    def at_distance(kept, want):
        """Pixel row whose integer spectrum differs from the kept one by max |d| = want."""
        if want == 0:
            return kept
        ref = exact.transform_blocks(np.tile(kept, (8, 1))).row_words[0]
        for span in (1, 1, 1, 2, 2, 3, 3, 4):
            rows = kept + rng.integers(-span, span + 1, (4096, 8, 8))
            d = np.abs(exact.transform_blocks(rows).row_words - ref).max(axis=-1)
            hit = rows[d == want]
            if len(hit):
                return hit[0]
        return None

    out = []
    for r in range(1, 7):
        m = min(cfg.t0 + (r - 1) * cfg.step, cfg.tmax)
        for _ in range(2):
            rows = [rng.integers(40, 216, 8) for _ in range(r)]
            kept = rows[-1]
            for want in (ti[m] - 1, ti[m]):
                row = at_distance(kept, want) if want >= 0 else None
                if row is not None:
                    rows.append(row)
            while len(rows) < 8:
                rows.append(rng.integers(40, 216, 8))
            out.append(rows)
    out += [np.full((8, 8), 77), np.tile(rng.integers(0, 256, 8), (8, 1))]
    return np.asarray(out).astype(np.uint8)


def vector_blocks(seed: int = 2019, n_random: int = 24) -> np.ndarray:
    """Deterministic 8x8 uint8 blocks of the golden vectors.

    Constant and extreme blocks, worst-case sign patterns of the DCT basis
    (maximum coefficient magnitudes), gradients, edges, checkerboards, directed
    TSC cases (:func:`tsc_blocks`), blocks of a synthetic scene and uniform noise.
    """
    rng = np.random.default_rng(seed)
    from .reference import dct_matrix

    c = dct_matrix(8)
    blocks = [
        np.zeros((8, 8)), np.full((8, 8), 255), np.full((8, 8), 128), np.full((8, 8), 127),
    ]
    for v, u in [(0, 1), (1, 0), (1, 1), (3, 5), (7, 7), (2, 6), (5, 2), (4, 4)]:
        basis = np.outer(c[v], c[u])
        blocks.append(np.where(basis >= 0, 255, 0))
        blocks.append(np.where(basis >= 0, 0, 255))
    r, q = np.mgrid[0:8, 0:8]
    blocks += [
        16 + 28 * q, 16 + 28 * r, 8 * (q + r) + 10,
        np.where(q < 4, 20, 230), np.where(r < 3, 200, 60),
        np.where((q + r) % 2 == 0, 0, 255), np.where((q // 2 + r // 2) % 2 == 0, 40, 210),
    ]
    row = rng.integers(0, 256, 8)
    blocks.append(np.tile(row, (8, 1)))  # all rows identical
    row = rng.integers(60, 200, 8)
    blocks.append(np.clip(np.tile(row, (8, 1)) + rng.integers(-1, 2, (8, 8)), 0, 255))
    blocks.append(np.clip(150 + np.round(4 * np.sin(q / 2.0)) + 0 * r, 0, 255))
    blocks += list(tsc_blocks(seed))
    for _ in range(n_random):
        blocks.append(rng.integers(0, 256, (8, 8)))
    smooth = synthetic_scene(64, seed=seed)
    for i in range(0, 64, 4):
        x = (i * 3) % 56
        blocks.append(smooth[i - i % 8:i - i % 8 + 8, x:x + 8])
    return np.asarray(blocks, dtype=np.int64).astype(np.uint8)
