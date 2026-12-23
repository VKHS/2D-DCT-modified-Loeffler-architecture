"""Bit-accurate model of the row-parallel variant (rtl/row_parallel).

One row of eight pixels enters and one column of eight coefficients leaves per
clock.  Two Loeffler engines and a transpose buffer replace the shared engine
and the register bank of the paper's processor; the words grow by three bits per
pass instead of being scaled.  The TSC rule is the one of the paper.

    row engine -> TSC unit -> transpose buffer -> column engine -> rounding

All rows have entered the row engine before row 3 is decided, so the second TSC
stage does not shorten the schedule here.  It forces rows 4..7 to the kept
spectrum, which gives the same result as skipping them.
"""

from __future__ import annotations

from .fixed_point import FixedPointConfig, column_pass, final_scale, row_pass
from .processor import BlockProcessor, BlockResult
from .tsc import TSCConfig, apply_tsc

#: clocks from the first row in to the last column out: 8 per block + 25
FILL_CLOCKS = 25


class RowParallelProcessor(BlockProcessor):
    coef_lsb = 1.0

    def __init__(self, tsc: TSCConfig = TSCConfig(), fixed: FixedPointConfig = FixedPointConfig()):
        self.tsc = tsc
        self.fixed = fixed

    def transform_blocks(self, blocks) -> BlockResult:
        y = row_pass(blocks, self.fixed)
        t = apply_tsc(y, self.tsc, self.fixed.row_lsb)
        return BlockResult(final_scale(column_pass(t.rows, self.fixed), self.fixed), t, y)


def stream_clocks(n_blocks: int) -> int:
    """First row in to last column out for back-to-back blocks."""
    return 8 * n_blocks + FILL_CLOCKS
