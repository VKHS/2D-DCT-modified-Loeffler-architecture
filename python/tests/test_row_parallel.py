"""Bit-accurate model of the row-parallel variant."""

import itertools

import numpy as np

from loeffler2d import EXACT, FixedPointConfig, RowParallelProcessor, TSCConfig, dct2d, dct2d_fixed_exact
from loeffler2d import quantized_constants
from loeffler2d.constants import constant_bits
from loeffler2d.fixed_point import engine_ranges, required_engine_width, row_pass
from loeffler2d.images import vector_blocks
from loeffler2d.row_parallel import stream_clocks

RNG = np.random.default_rng(99)


def test_constants_fit_15_bits_for_cf13():
    q = quantized_constants(13)
    assert q["E_B"] == 15137 and q["R2"] == 11585 and constant_bits(13) == 15


def test_fixed_point_matches_float_within_one_lsb():
    blocks = RNG.integers(0, 256, (5000, 8, 8))
    f = dct2d_fixed_exact(blocks)
    r = dct2d(blocks - 128.0)
    assert np.abs(f - r).max() < 1.0 and np.mean(f != np.round(r)) < 0.06


def test_engine_widths_13_and_16():
    cfg = FixedPointConfig()
    lo, hi = -128 << cfg.row_frac, 127 << cfg.row_frac
    assert required_engine_width(lo, hi) == 13
    yr = engine_ranges(lo, hi)
    ylo = min(v[0] for k, v in yr.items() if k.startswith("Y"))
    yhi = max(v[1] for k, v in yr.items() if k.startswith("Y"))
    assert required_engine_width(ylo, yhi) == 16
    pats = np.array(list(itertools.product([0, 255], repeat=8)))
    y = row_pass(pats[:, None, :].repeat(8, axis=1), cfg)
    assert y.min() >= -(1 << 12) and y.max() < (1 << 12)


def test_outputs_fit_12_bits():
    for tsc in (EXACT, TSCConfig()):
        w = RowParallelProcessor(tsc).transform_blocks(vector_blocks()).words
        assert w.min() >= -2048 and w.max() <= 2047


def test_tsc_off_equals_exact_fixed_point():
    blocks = RNG.integers(0, 256, (300, 8, 8))
    assert np.array_equal(RowParallelProcessor(EXACT).transform_blocks(blocks).words, dct2d_fixed_exact(blocks))


def test_stream_clocks():
    assert stream_clocks(87) == 721
