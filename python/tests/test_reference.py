"""Floating-point references: DCT matrix, Loeffler flow graph, algorithms of Table I."""

import numpy as np
import pytest

from loeffler2d import dct2d, dct_matrix, idct2d, loeffler_dct2d, loeffler_dct8, loeffler_dct8_orthonormal
from loeffler2d import algorithms, paper
from loeffler2d.constants import ENGINE_ADDITIONS, ENGINE_MULTIPLICATIONS
from loeffler2d.opcount import block_counts, count_ops, full_counts, image_counts, labels_from_similar

RNG = np.random.default_rng(1234)


def test_dct_matrix_is_orthonormal():
    c = dct_matrix(8)
    assert np.allclose(c @ c.T, np.eye(8))


def test_2d_inverse():
    x = RNG.normal(0, 60, (50, 8, 8))
    assert np.allclose(idct2d(dct2d(x)), x)


def test_loeffler_equals_orthonormal_dct():
    x = RNG.normal(0, 100, (2000, 8))
    assert np.allclose(loeffler_dct8_orthonormal(x), x @ dct_matrix().T, atol=1e-10)


def test_loeffler_scale_is_sqrt8_and_2d_scale_is_8():
    x = RNG.normal(0, 50, (100, 8, 8))
    assert np.allclose(loeffler_dct8(x[..., 0, :]) / np.sqrt(8), x[..., 0, :] @ dct_matrix().T)
    assert np.allclose(loeffler_dct2d(x), dct2d(x), atol=1e-9)


def test_engine_has_11_multiplications_and_29_additions():
    assert full_counts() == {"mult": ENGINE_MULTIPLICATIONS, "add": ENGINE_ADDITIONS} == {"mult": 11, "add": 29}
    assert (paper.PROPOSED.mult, paper.PROPOSED.add) == (11, 29)


@pytest.mark.parametrize("name", list(algorithms.ALGORITHMS))
def test_table_1_algorithms_compute_the_dct_with_the_stated_operations(name):
    x = RNG.normal(0, 100, (200, 8))
    y, ops = algorithms.run(name, x)
    assert np.allclose(y, x @ dct_matrix().T, atol=1e-9)
    assert (ops["mult"], ops["add"]) == algorithms.TABLE_I_OPS[name]


def test_paper_numbers_are_consistent():
    p = paper.POWER_W
    dynamic = sum(p["dynamic"].values())
    assert dynamic == pytest.approx(0.342) and dynamic + p["static"] == pytest.approx(p["total"])
    assert paper.PROPOSED.power_mw == pytest.approx(1000 * p["total"])
    assert paper.PROPOSED.fmax_mhz == round(1000 / paper.CLOCK_NS)
    assert min(paper.TABLE_I, key=lambda d: d.energy_nj) is paper.PROPOSED
    assert max(paper.TABLE_I, key=lambda d: d.fmax_mhz) is paper.PROPOSED


def test_equal_inputs_reduce_operations():
    assert count_ops(tuple(range(8))) == (11, 29)
    assert count_ops((0,) * 8) == (0, 0)
    assert count_ops((0, 0, 1, 1, 2, 2, 3, 3)) == (11, 17)
    assert labels_from_similar([0, 1, 0, 1, 1, 0, 0, 1]) == (0, 0, 1, 1, 1, 2, 3, 3)
    assert count_ops(tuple(range(8)), ("Y0",)) == (0, 7)


def test_block_and_image_operation_counts():
    full = block_counts([0] * 8, False)
    assert (full["row_mult"], full["row_add"], full["col_mult"], full["col_add"]) == (88, 232, 88, 232)
    skipped = block_counts([0] + [1] * 7, True)
    assert (skipped["row_dcts"], skipped["row_mult"], skipped["col_mult"], skipped["col_add"]) == (4, 44, 0, 0)
    similar = np.array([[0] * 8, [0] + [1] * 7])
    mean = image_counts(similar, np.array([False, True]))
    assert mean["row_mult"] == 66 and mean["col_add"] == 116
