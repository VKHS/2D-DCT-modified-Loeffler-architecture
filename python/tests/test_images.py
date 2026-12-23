"""Images, codec and the photo experiments."""

import sys
from pathlib import Path

import numpy as np
import pytest

from loeffler2d import EXACT, CoreProcessor, TSCConfig, float_dct_image, paper, psnr
from loeffler2d.codec import codec_psnr, quant_table, zigzag_order
from loeffler2d.images import synthetic_scene
from loeffler2d.reference import blockify, unblockify

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_blockify_round_trip_with_padding():
    img = np.random.default_rng(0).integers(0, 256, (37, 50))
    b = blockify(img)
    assert b.shape == (5, 7, 8, 8) and np.array_equal(unblockify(b, img.shape), img)


def test_quality_scaling_and_zigzag():
    assert quant_table(50)[0, 0] == 16 and quant_table(100).max() == 1 and quant_table(75)[7, 7] == 50
    assert zigzag_order()[:6].tolist() == [0, 1, 8, 16, 9, 2]


def test_reconstruction_quality_of_the_12_bit_core():
    img = synthetic_scene(256, seed=3)
    p = CoreProcessor(EXACT)
    c, _ = p.forward(img)
    assert np.abs(c - float_dct_image(img)).max() < 3.0
    assert psnr(img, p.inverse(c, img.shape)) > 50.0
    q75 = [codec_psnr(img, x, 75)[0] for x in (float_dct_image(img), c)]
    assert abs(q75[0] - q75[1]) < 0.05


def test_row_replacement_loses_less_than_the_paper_bound():
    img = synthetic_scene(256, seed=3)
    exact, _ = CoreProcessor(EXACT).forward(img)
    first_stage, res = CoreProcessor(TSCConfig(skip=False)).forward(img)
    assert res.similar[..., 1:].mean() > 0.15
    for q in (50, 75):
        assert codec_psnr(img, exact, q)[0] - codec_psnr(img, first_stage, q)[0] < paper.TSC_LOSS_DB


def test_row_skipping_misses_an_edge_in_the_lower_half_of_a_block():
    """The second stage assumes that rows 4..7 follow row 3; an edge at row 4 is lost."""
    img = np.full((8, 8), 60)
    img[4:] = 200
    for shift, skipped in ((0, True), (1, False)):      # the same edge one row higher is kept
        block = np.vstack([img[shift:], np.full((shift, 8), 200)])
        c, res = CoreProcessor().forward(block)
        assert bool(res.skipped.all()) == skipped
        assert (psnr(block, CoreProcessor.inverse(c)) < 10) == skipped


def test_photo_pyramid_sizes_and_averaging():
    pytest.importorskip("skimage")
    from loeffler2d.photos import downscale, pyramid

    pyr = pyramid("camera")
    assert [im.shape for im in pyr.values()] == [(512, 512), (256, 256), (128, 128), (64, 64)]
    a = pyr[1].astype(float)
    assert np.array_equal(pyr[2], np.floor(a.reshape(256, 2, 256, 2).mean((1, 3)) + 0.5).astype(np.uint8))
    assert np.array_equal(downscale(pyr[1], 4), pyr[4])
