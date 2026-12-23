"""Bit-accurate model of the paper's processor: SSU, 12-bit engine, accuracy, schedule."""

import itertools

import numpy as np
import pytest
from oracle import core_block, engine, halve

from loeffler2d import EXACT, CoreProcessor, TSCConfig, dct2d, dct8_ssu, dct_matrix, quantized_constants, ssu
from loeffler2d import paper
from loeffler2d.constants import constant_bits
from loeffler2d.core_model import (FILL_GROUPS, GROUP, OUTPUT_ORDER, block_clocks, controller_trace,
                                   stream_clocks)
from loeffler2d.images import vector_blocks

WORDS = np.arange(-2048, 2048)


def signed(x, bits):
    return x.min() >= -(1 << (bits - 1)) and x.max() < (1 << (bits - 1))


def test_ssu_halves_and_sends_ties_to_odd():
    y = ssu(WORDS)
    assert np.all(np.abs(2 * y - WORDS) <= 1)
    assert np.all(y[WORDS % 2 != 0] % 2 != 0)
    assert np.array_equal(y, [halve(int(v)) for v in WORDS])
    assert abs(np.mean(2 * y - WORDS)) < 1e-12          # no bias over the whole word range


def test_ssu_makes_every_sum_and_difference_fit_12_bits():
    y = ssu(WORDS)
    assert signed(y, 11)
    lo, hi = y.min(), y.max()
    assert signed(np.array([lo + lo, hi + hi, lo - hi, hi - lo]), 12)


def test_constants_are_12_bit_words():
    q = quantized_constants(10)
    assert constant_bits(10) == paper.WORD_LENGTH == 12
    assert (q["E_K"], q["E_A"], q["E_B"], q["R2"]) == (554, 784, 1892, 1448)


@pytest.mark.parametrize("k, a, b", [("O3_K", "O3_A", "O3_B"), ("O1_K", "O1_A", "O1_B"), ("E_K", "E_A", "E_B")])
def test_rotations_never_leave_their_words(k, a, b):
    """Exhaustive over both operands: products and sums fit 22 bits, outputs 12 bits."""
    q = quantized_constants(10)
    p = np.arange(-1024, 1024)[:, None]                 # words behind an SSU
    r = np.arange(-1024, 1024)[None, :]
    shared, pa, pb = q[k] * (p + r), q[a] * r, q[b] * p
    up, lo = shared + pa + 512, shared - pb + 512
    for v in (shared, pa, pb, up, lo):
        assert signed(v, 22)
    assert signed(up >> 10, 12) and signed(lo >> 10, 12)


def test_no_node_overflows_for_any_12_bit_input():
    """Worst-case input of every node (sign pattern of its linear weights), full-range words."""
    signs = np.array(list(itertools.product((-2048, 2047), repeat=8)))
    y, nodes = dct8_ssu(signs, return_nodes=True)
    for name, v in nodes.items():
        assert signed(v, 22 if name[0] == "p" else 12), name
    assert signed(y, 12)
    rng = np.random.default_rng(5)
    assert signed(dct8_ssu(rng.integers(-2048, 2048, (300000, 8))), 12)


def test_engine_accuracy():
    x = np.random.default_rng(6).integers(-2048, 2048, (200000, 8))
    e = dct8_ssu(x) - x @ dct_matrix().T / np.sqrt(8)
    even, odd = e[:, ::2], e[:, 1::2]
    assert np.abs(e).max() < 6.0
    assert even.std() < 0.70 and odd.std() < 1.45       # LSB; the odd half passes one more SSU
    assert np.abs(e.mean(axis=0)).max() < 0.05


def test_engine_equals_the_scalar_oracle():
    rng = np.random.default_rng(7)
    x = np.vstack([rng.integers(-2048, 2048, (400, 8)), rng.choice([-2048, 2047], (100, 8))])
    y = dct8_ssu(x)
    for a, b in zip(x, y):
        assert engine([int(v) for v in a]) == b.tolist()


@pytest.mark.parametrize("cfg", [EXACT, TSCConfig(), TSCConfig(skip=False), TSCConfig(t0=3, step=2, tmax=13)])
def test_processor_equals_the_scalar_oracle(cfg):
    blocks = np.concatenate([vector_blocks(), np.random.default_rng(8).integers(0, 256, (30, 8, 8))])
    res = CoreProcessor(cfg).transform_blocks(blocks)
    for i, b in enumerate(blocks):
        words, similar, skipped, thr, clocks = core_block(b.astype(int).tolist(), cfg.enable, cfg.skip and cfg.enable,
                                                          cfg.t0, cfg.step, cfg.tmax)
        assert res.words[i].tolist() == words
        assert res.similar[i].tolist() == similar and bool(res.skipped[i]) == skipped
        assert int(res.tsc.tfinal[i]) == thr and int(block_clocks(res.skipped[i])) == clocks


def test_2d_accuracy():
    blocks = np.random.default_rng(9).integers(0, 256, (50000, 8, 8))
    p = CoreProcessor(EXACT)
    e = p.transform_blocks(blocks).words * p.coef_lsb - dct2d(blocks - 128.0)
    assert np.abs(e).max() < 3.0 and e.std() < 0.55 and np.abs(e.mean(axis=0)).max() < 0.06


def test_flat_blocks_are_exact():
    for level in range(256):
        w = CoreProcessor(EXACT).transform_blocks(np.full((8, 8), level)).words
        assert w[0, 0] == 16 * (level - 128) and np.count_nonzero(w) == (level != 128)


def test_skipped_blocks_have_only_the_first_coefficient_row():
    b = np.tile(np.random.default_rng(10).integers(0, 256, (200, 1, 8)), (1, 8, 1))
    r = CoreProcessor().transform_blocks(b)
    assert r.skipped.all() and np.all(r.words[:, 1:, :] == 0)


def test_controller_trace_visits_the_24_states_in_the_order_of_fig_4():
    res = CoreProcessor().transform_blocks(vector_blocks())
    trace = controller_trace(res.similar, res.skipped)
    codes = [t["state"] for t in trace]
    assert len(trace) == stream_clocks(res.skipped)
    assert set(codes) == set(range(paper.CONTROLLER_STATES))
    allowed = {0b00111: {0b00000, 0b01000}, 0b01111: {0b01000, 0b10000}, 0b10111: {0b10000, 0b01000}}
    for a, b in zip(codes, codes[1:]):
        assert b in allowed.get(a, {a + 1})


def test_controller_trace_writes_every_stored_row_and_all_coefficients():
    res = CoreProcessor().transform_blocks(vector_blocks())
    trace = controller_trace(res.similar, res.skipped)
    writes = [t["write"] for t in trace if t["write"]]
    rows = sum(1 for w in writes if w[1] == "row")
    assert rows == 8 * int((~res.similar).sum())
    assert sum(1 for w in writes if w[1] == "col") == 64 * len(res.skipped)
    assert [w[3] for w in writes[:8]] == list(OUTPUT_ORDER)
    read = [t["read"] for t in trace if t["read"]]
    assert sum(1 for r in read if r[1] == "row") == 8 * int(np.where(res.skipped, 5, 8).sum())


def test_every_bank_read_follows_its_write():
    """Replays the schedule: column samples are read after the commit of their row."""
    res = CoreProcessor().transform_blocks(vector_blocks())
    written, done = {}, {}
    for t in controller_trace(res.similar, res.skipped):
        if t["read"] and t["read"][1] == "col":
            b, _, col, r = t["read"]
            if (col, r) != (0, 7):                      # that sample comes from the kept spectrum
                assert written[(b, int(res.tsc.line[b, r]), OUTPUT_ORDER[col])] < t["clock"]
        if t["write"] and t["write"][1] == "row":
            b, _, r, u = t["write"]
            written[(b, int(res.tsc.line[b, r]), u)] = t["clock"]
            done[b] = t["clock"]
    assert len(done) == len(res.skipped)


def test_block_times():
    assert GROUP * 16 == int(block_clocks(False)) == 128 and int(block_clocks(True)) == 104
    assert stream_clocks([False, True]) == 128 + 104 + FILL_GROUPS * GROUP
