"""Threshold Set and Comparison (TSC) unit.

The unit reduces operations in two stages per 8x8 block (Section II of the paper):

Stage 1 - row replacement
    After the DCT of row r, its spectrum is compared with the spectrum kept for
    row r-1.  If the DCT difference is below the threshold, the row is similar:
    its DCT is replaced by the one of the previous row, and both rows get the
    same address in the register bank.
    The threshold starts at the default 0.005 in every block.  Each time two
    consecutive rows are not similar it is raised by one step (0.001) for the
    next comparison, up to the maximum 0.010.

Stage 2 - rows 4..7 skipped
    If the first four rows satisfy the threshold condition (rows 1, 2 and 3 are
    similar to their predecessors), the next four rows are assumed to have the
    same DCT.  They are not computed.

Difference measure
    Row r is similar when every one of the eight coefficients satisfies

        |X_r[k] - X_ref[k]| / 255 < T,

    with X the orthonormal 8-point row DCT of 8-bit pixels, i.e. the DCT of
    intensities on a [0, 1] scale.  The hardware compares integers: a row word
    has ``lsb`` LSBs per unit of X, so the test is |dY[k]| < TI[m] with

        TI[m] = ceil(m * 0.001 * 255 * lsb),     T = m * 0.001,

    which decides exactly like the real-valued inequality.  Threshold indices
    m = 5..10 stand for 0.005..0.010.

``metric`` and ``adapt`` select other readings of the paper's text for the
sensitivity study in docs/paper_mapping.md; the hardware implements the defaults.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

METRICS = ("max", "rms", "mean", "sum")
ADAPT_RULES = ("next", "same")
UNIT = 0.001


@dataclass(frozen=True)
class TSCConfig:
    """TSC settings; threshold indices count steps of 0.001."""

    enable: bool = True  # stage 1
    t0: int = 5  # default threshold  0.005
    step: int = 1  # adaptive step      0.001
    tmax: int = 10  # maximum threshold  0.010
    skip: bool = True  # stage 2
    metric: str = "max"
    adapt: str = "next"

    def __post_init__(self):
        if not all(0 <= v <= 15 for v in (self.t0, self.step, self.tmax)):
            raise ValueError("threshold indices are 4-bit values")
        if self.metric not in METRICS or self.adapt not in ADAPT_RULES:
            raise ValueError(f"metric in {METRICS}, adapt in {ADAPT_RULES}")


#: both stages off: the exact fixed-point transform
EXACT = TSCConfig(enable=False, skip=False)


def threshold_table(lsb: float, size: int = 16) -> list[int]:
    """Integer thresholds TI[m] for row words with ``lsb`` LSBs per unit of X."""
    return [math.ceil(round(m * UNIT * 255.0 * lsb, 9)) for m in range(size)]


@dataclass
class TSCResult:
    rows: np.ndarray  # (..., 8, 8) row spectra after replacement
    similar: np.ndarray  # (..., 8) bool: row r uses the DCT of row r-1
    skipped: np.ndarray  # (...,) bool: stage 2, rows 4..7 not computed
    tindex: np.ndarray  # (..., 8) threshold index in force for row r
    tfinal: np.ndarray  # (...,) threshold index after the block
    line: np.ndarray  # (..., 8) register-bank line that holds row r


def apply_tsc(row_coefs: np.ndarray, cfg: TSCConfig, lsb: float) -> TSCResult:
    """Run the TSC unit on integer row spectra of shape (..., 8, 8) = (row r, u)."""
    y = np.asarray(row_coefs, dtype=np.int64)
    lead = y.shape[:-2]
    out = y.copy()
    similar = np.zeros(lead + (8,), dtype=bool)
    tindex = np.zeros(lead + (8,), dtype=np.int64)
    line = np.zeros(lead + (8,), dtype=np.int64)
    table = np.asarray(threshold_table(lsb), dtype=np.int64)

    m = np.full(lead, cfg.t0, dtype=np.int64)
    ref = y[..., 0, :].copy()
    top_similar = np.ones(lead, dtype=bool)
    skipped = np.zeros(lead, dtype=bool)
    tindex[..., 0] = m
    for r in range(1, 8):
        tindex[..., r] = m
        d = np.abs(y[..., r, :] - ref)
        limit = np.full(lead, cfg.tmax) if cfg.adapt == "same" else m
        if cfg.metric == "max":
            below = d.max(axis=-1) < table[limit]
        else:
            real = {"rms": lambda: np.sqrt(np.mean(d.astype(float) ** 2, axis=-1)),
                    "mean": lambda: d.mean(axis=-1), "sum": lambda: d.sum(axis=-1)}[cfg.metric]()
            below = real < limit * UNIT * 255.0 * lsb
        sim = (below & bool(cfg.enable)) | skipped
        similar[..., r] = sim
        out[..., r, :] = np.where(sim[..., None], ref, y[..., r, :])
        ref = out[..., r, :]
        line[..., r] = line[..., r - 1] + ~sim
        m = np.where(sim, m, np.minimum(m + cfg.step, cfg.tmax))
        if r <= 3:
            top_similar &= sim
        if r == 3:
            skipped = top_similar & bool(cfg.skip) & bool(cfg.enable)
    return TSCResult(out, similar, skipped, tindex, m, line)
