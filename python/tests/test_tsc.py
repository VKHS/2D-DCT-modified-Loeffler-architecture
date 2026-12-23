"""Threshold Set and Comparison unit."""

import numpy as np
import pytest

from loeffler2d import (EXACT, CoreProcessor, RowParallelProcessor, TSCConfig, apply_tsc, dct_matrix, paper,
                        threshold_table)
from loeffler2d.images import tsc_blocks, vector_blocks

CORE_LSB = 16 / np.sqrt(8)
RP_LSB = 4 * np.sqrt(8)
RNG = np.random.default_rng(4321)


def test_defaults_are_the_values_of_the_paper():
    t = TSCConfig()
    assert (t.t0 * 0.001, t.step * 0.001, t.tmax * 0.001) == pytest.approx(
        (paper.THRESHOLD_DEFAULT, paper.THRESHOLD_STEP, paper.THRESHOLD_MAX))
    assert t.enable and t.skip


@pytest.mark.parametrize("lsb, first", [(CORE_LSB, [0, 2, 3, 5, 6, 8]), (RP_LSB, [0, 3, 6, 9, 12, 15])])
def test_integer_thresholds_decide_like_the_real_inequality(lsb, first):
    t = threshold_table(lsb)
    assert t[:6] == first
    for m in range(16):
        for d in range(4 * t[-1]):
            assert (d < t[m]) == (d / lsb / 255 < m * 0.001 - 1e-12)


def random_rows(n):
    """Row spectra whose neighbours are often, but not always, within the threshold."""
    y = RNG.integers(-600, 600, (n, 8, 8))
    for r in range(1, 8):
        near = RNG.random(n) < 0.6
        y[near, r] = y[near, r - 1] + RNG.integers(-9, 10, (int(near.sum()), 8))
    return y


@pytest.mark.parametrize("cfg", [TSCConfig(), TSCConfig(skip=False), TSCConfig(t0=0, step=3, tmax=15),
                                 TSCConfig(t0=12, step=1, tmax=7), TSCConfig(t0=15, step=0, tmax=15), EXACT])
def test_rule_against_a_row_by_row_reference(cfg):
    y = random_rows(400)
    res = apply_tsc(y, cfg, CORE_LSB)
    ti = threshold_table(CORE_LSB)
    for b in range(len(y)):
        kept, m, run, skipped, line = y[b, 0], cfg.t0, True, False, 0
        for r in range(1, 8):
            similar = cfg.enable and (skipped or max(abs(y[b, r] - kept)) < ti[m])
            if not similar:
                kept, m, line = y[b, r], min(m + cfg.step, cfg.tmax), line + 1
            if r <= 3:
                run = run and similar
            if r == 3:
                skipped = cfg.enable and cfg.skip and run
            assert res.similar[b, r] == similar and res.line[b, r] == line
            assert np.array_equal(res.rows[b, r], kept)
        assert res.skipped[b] == skipped and res.tfinal[b] == m


def test_threshold_rises_after_every_dissimilar_row_and_restarts_per_block():
    y = RNG.integers(-1500, 1500, (3, 8, 8))
    res = apply_tsc(y, TSCConfig(), CORE_LSB)
    assert not res.similar.any()
    assert res.tindex.tolist() == [[5, 5, 6, 7, 8, 9, 10, 10]] * 3


def test_identical_rows_use_one_register_line():
    y = np.tile(RNG.integers(-900, 900, 8), (8, 1))
    res = apply_tsc(y, TSCConfig(), CORE_LSB)
    assert res.similar.tolist() == [False] + [True] * 7 and res.line.tolist() == [0] * 8 and bool(res.skipped)


def test_second_stage_needs_three_similar_rows():
    res = CoreProcessor().transform_blocks(tsc_blocks()[:8])
    assert (res.similar[:, 1:4] @ [1, 2, 4]).tolist() == list(range(8))
    assert res.skipped.tolist() == [False] * 7 + [True]


def test_disabled_unit_changes_nothing():
    b = RNG.integers(0, 256, (200, 8, 8))
    for proc in (CoreProcessor, RowParallelProcessor):
        r = proc(EXACT).transform_blocks(b)
        assert not r.similar.any() and np.array_equal(r.tsc.rows, r.row_words)


@pytest.mark.parametrize("proc", [CoreProcessor, RowParallelProcessor])
def test_golden_blocks_cover_both_decisions_at_every_threshold(proc):
    r = proc().transform_blocks(vector_blocks())
    seen = {(int(r.tsc.tindex[b, k]), bool(r.similar[b, k])) for b in range(len(r.skipped)) for k in range(1, 8)
            if not (r.skipped[b] and k > 3)}
    assert seen == {(m, s) for m in range(5, 11) for s in (False, True)}


def test_replacement_error_is_bounded_by_the_threshold():
    """A replaced row differs from its own spectrum by less than the maximum threshold."""
    b = vector_blocks()
    r = CoreProcessor(TSCConfig(skip=False)).transform_blocks(b)
    d = np.abs(r.tsc.rows - r.row_words).max(axis=-1) / CORE_LSB / 255
    assert d.max() < 0.010 and (d[r.similar] > 0).any()


def test_max_metric_on_the_unit_intensity_scale():
    """One grey level in one pixel moves no coefficient by 0.005, in all pixels it moves X(0) by 0.011."""
    c = dct_matrix(8)
    assert np.abs(c).max() / 255 < 0.002
    assert np.abs(c @ np.ones(8)).max() / 255 == pytest.approx(np.sqrt(8) / 255)
