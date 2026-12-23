"""Common interface of the two processor models.

Both architectures run the same algorithm: row DCT, TSC unit, column DCT.

    CoreProcessor         one engine, 12-bit words, SSU scaling (the paper)
    RowParallelProcessor  two engines, eight pixels per clock, growing words

``transform_blocks`` returns the integer output words of the hardware;
``coef_lsb`` is the weight of one output LSB in units of the orthonormal 2-D DCT.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .reference import blockify, dct2d, idct2d, unblockify
from .tsc import TSCConfig, TSCResult


@dataclass
class BlockResult:
    words: np.ndarray  # (..., 8, 8) output words [v, u]
    tsc: TSCResult = field(repr=False)
    row_words: np.ndarray = field(repr=False)  # row spectra before the TSC unit

    @property
    def similar(self) -> np.ndarray:
        """(..., 8) bool: row r uses the DCT of row r-1."""
        return self.tsc.similar

    @property
    def skipped(self) -> np.ndarray:
        """(...,) bool: second TSC stage, rows 4..7 not computed."""
        return self.tsc.skipped


class BlockProcessor:
    """Block transform plus the image-level helpers shared by both models."""

    coef_lsb: float = 1.0
    tsc: TSCConfig

    def transform_blocks(self, blocks) -> BlockResult:
        """Transform (..., 8, 8) blocks of 8-bit pixels."""
        raise NotImplementedError

    def forward(self, img) -> tuple[np.ndarray, BlockResult]:
        """Coefficient image (orthonormal 2-D DCT units) and the block results."""
        img = np.asarray(img)
        res = self.transform_blocks(blockify(img))
        return unblockify(res.words, img.shape) * self.coef_lsb, res

    @staticmethod
    def inverse(coef_img, shape=None) -> np.ndarray:
        """Floating-point inverse DCT, +128, rounded and clipped to 8 bits."""
        rec = idct2d(blockify(coef_img).astype(float)) + 128.0
        return np.clip(np.round(unblockify(rec, shape)), 0, 255).astype(np.uint8)


def float_dct_image(img) -> np.ndarray:
    """Floating-point orthonormal blockwise DCT of (img - 128)."""
    b = blockify(np.asarray(img, float)) - 128.0
    return unblockify(dct2d(b), np.asarray(img).shape)
