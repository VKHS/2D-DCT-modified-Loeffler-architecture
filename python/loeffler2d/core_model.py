"""Bit- and cycle-accurate model of the paper's processor.

Architecture (Figs. 2-4 of the paper)::

    INPUT -> DCT engine -> OUTPUT
              |     ^
              v     |
          8x8 register bank <-> TSC unit          24-state controller

One modified Loeffler engine serves both passes.  In the row pass it writes the
row spectra into the register bank under control of the TSC unit; in the column
pass it reads the bank column by column and its results are the 2-D DCT.

Arithmetic (12-bit words)
-------------------------
* Input word: (pixel - 128) * 16, the full 12-bit range.
* A safe scaling unit (SSU) in front of each of the four stages halves every
  operand, so no sum can leave 12 bits.  The even outputs pass three SSU ranks,
  the odd outputs four.
* SSU rounding: ties to odd, ``y = (x >>> 1) | x[0]``.  A one-bit shift is
  either exact or a tie; sending ties to the odd neighbour is unbiased and
  needs one OR gate instead of a carry chain.
* Constants are 12-bit words with CF = 10 fractional bits; each rotation output
  is rounded once.
* The engine output re-aligns the odd half by one bit, so all eight outputs
  share the scale Y = X * 16 / sqrt(8) with X the orthonormal DCT in pixel units.
* Two passes give the 12-bit output word Z = 2 F, F the orthonormal 2-D DCT:
  one fractional bit, range -2048 .. 2032.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .constants import quantized_constants
from .processor import BlockProcessor, BlockResult
from .tsc import TSCConfig, apply_tsc

#: order in which the flow graph delivers the coefficients (states x1000..x1111)
OUTPUT_ORDER = (0, 4, 2, 6, 7, 3, 5, 1)
EVEN_OUTPUTS = (0, 4, 2, 6)  # complete after three stages
ODD_OUTPUTS = (7, 3, 5, 1)  # complete after four stages


@dataclass(frozen=True)
class CoreConfig:
    word: int = 12  # word length of the paper
    coef_frac: int = 10  # fractional bits of the 12-bit constants
    pixel_bits: int = 8

    @property
    def input_shift(self) -> int:
        return self.word - self.pixel_bits

    @property
    def row_lsb(self) -> float:
        """LSBs of a row word per unit of the orthonormal row DCT."""
        return (1 << self.input_shift) / np.sqrt(8.0)

    @property
    def coef_lsb(self) -> float:
        """Weight of the output LSB in units of the orthonormal 2-D DCT."""
        return 8.0 / (1 << self.input_shift)


def ssu(x):
    """Safe scaling unit: x / 2, ties to odd."""
    return (x >> 1) | (x & 1)


def dct8_ssu(x, coef_frac: int = 10, return_nodes: bool = False):
    """Integer 8-point engine of Fig. 3 along the last axis (common scale 1/sqrt(8))."""
    x = np.asarray(x, dtype=np.int64)
    k = quantized_constants(coef_frac)
    rnd = np.int64(1 << (coef_frac - 1))
    n = {}

    # SSU rank 1, stage 1
    s = [ssu(x[..., i]) for i in range(8)]
    a = [s[0] + s[7], s[1] + s[6], s[2] + s[5], s[3] + s[4],
         s[3] - s[4], s[2] - s[5], s[1] - s[6], s[0] - s[7]]

    # SSU rank 2, stage 2: even butterflies, rotations C3 and C1
    t = [ssu(v) for v in a]
    b0, b3 = t[0] + t[3], t[0] - t[3]
    b1, b2 = t[1] + t[2], t[1] - t[2]
    s47, s56 = t[4] + t[7], t[5] + t[6]
    p3k, p3a, p3b = k["O3_K"] * s47, k["O3_A"] * t[7], k["O3_B"] * t[4]
    p1k, p1a, p1b = k["O1_K"] * s56, k["O1_A"] * t[6], k["O1_B"] * t[5]
    b4 = (p3k + p3a + rnd) >> coef_frac
    b7 = (p3k - p3b + rnd) >> coef_frac
    b5 = (p1k + p1a + rnd) >> coef_frac
    b6 = (p1k - p1b + rnd) >> coef_frac

    # SSU rank 3, stage 3: outputs 0, 4, 2, 6 complete; odd butterflies
    u = [ssu(v) for v in (b0, b1, b2, b3, b4, b5, b6, b7)]
    y0, y4 = u[0] + u[1], u[0] - u[1]
    s23 = u[2] + u[3]
    pek, pea, peb = k["E_K"] * s23, k["E_A"] * u[3], k["E_B"] * u[2]
    y2 = (pek + pea + rnd) >> coef_frac
    y6 = (pek - peb + rnd) >> coef_frac
    d4, d6 = u[4] + u[6], u[4] - u[6]
    d7, d5 = u[7] + u[5], u[7] - u[5]

    # SSU rank 4 (odd half only), stage 4: outputs 7, 3, 5, 1 complete
    w4, w5, w6, w7 = (ssu(v) for v in (d4, d5, d6, d7))
    y1, y7 = w7 + w4, w7 - w4
    pr3, pr5 = k["R2"] * w5, k["R2"] * w6
    y3 = (pr3 + rnd) >> coef_frac
    y5 = (pr5 + rnd) >> coef_frac

    # common scale: the odd half passed one more SSU
    y = np.stack([y0, y1 << 1, y2, y3 << 1, y4, y5 << 1, y6, y7 << 1], axis=-1)
    if not return_nodes:
        return y
    n.update({f"a{i}": v for i, v in enumerate(a)})
    n.update(b0=b0, b1=b1, b2=b2, b3=b3, b4=b4, b5=b5, b6=b6, b7=b7, d4=d4, d5=d5, d6=d6, d7=d7)
    n.update({f"Y{i}": y[..., i] for i in range(8)})
    n.update(s47=s47, s56=s56, s23=s23, p3k=p3k, p3a=p3a, p3b=p3b, p1k=p1k, p1a=p1a, p1b=p1b,
             pek=pek, pea=pea, peb=peb, pr3=pr3, pr5=pr5)
    return y, n


class CoreProcessor(BlockProcessor):
    """The paper's processor: one engine, register bank, TSC unit."""

    def __init__(self, tsc: TSCConfig = TSCConfig(), cfg: CoreConfig = CoreConfig()):
        self.tsc = tsc
        self.cfg = cfg
        self.coef_lsb = cfg.coef_lsb

    def transform_blocks(self, blocks) -> BlockResult:
        half = 1 << (self.cfg.pixel_bits - 1)
        x = (np.asarray(blocks, dtype=np.int64) - half) << self.cfg.input_shift
        y = dct8_ssu(x, self.cfg.coef_frac)
        t = apply_tsc(y, self.tsc, self.cfg.row_lsb)
        z = dct8_ssu(np.swapaxes(t.rows, -1, -2), self.cfg.coef_frac)
        return BlockResult(np.swapaxes(z, -1, -2), t, y)


# --------------------------------------------------------------------------
# controller and timing
# --------------------------------------------------------------------------

GROUP = 8  # clocks per vector: one sample read and one coefficient written per clock
FILL_GROUPS = 2  # groups between reading a vector and committing its coefficients


def block_clocks(skipped) -> np.ndarray:
    """Clocks a block occupies the engine: 8 rows + 8 columns, or 5 + 8 with stage 2."""
    return np.where(np.asarray(skipped), 13 * GROUP, 16 * GROUP)


def stream_clocks(skipped) -> int:
    """First pixel in to last coefficient out for back-to-back blocks."""
    return int(block_clocks(np.atleast_1d(skipped)).sum()) + FILL_GROUPS * GROUP


def controller_trace(similar, skipped) -> list[dict]:
    """Clock-by-clock controller activity for back-to-back blocks without stalls.

    ``similar`` is (n, 8) and ``skipped`` (n,).  Every entry holds the 5-bit state
    code of Fig. 4, what is read in that clock and what is written.
    """
    vectors = []  # (block, kind, index, commit)
    for b, (sim, skip) in enumerate(zip(np.asarray(similar), np.atleast_1d(skipped))):
        rows = 5 if skip else 8
        for r in range(rows):
            vectors.append((b, "row", r, not bool(sim[r])))  # row 4 of a skipped block is dropped
        for c in range(8):
            vectors.append((b, "col", c, True))
    trace = []
    for g in range(len(vectors) + FILL_GROUPS):
        read = vectors[g] if g < len(vectors) else None
        done = vectors[g - FILL_GROUPS] if g >= FILL_GROUPS else None
        group = 0b00 if done is None else (0b01 if done[3] else 0b10)
        for j in range(GROUP):
            trace.append({
                "clock": len(trace), "state": (group << 3) | j,
                "read": None if read is None else (*read[:3], j),
                "write": None if done is None or not done[3] else (*done[:3], OUTPUT_ORDER[j]),
            })
    return trace
