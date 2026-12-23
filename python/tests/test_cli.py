"""python3 -m loeffler2d: output, decision map, test vectors."""

import numpy as np
import pytest
from PIL import Image

from loeffler2d import CoreProcessor, TSCConfig
from loeffler2d.__main__ import decision_map, main, read_photo
from loeffler2d.images import synthetic_scene
from loeffler2d.vectors import read_hex, status_words


@pytest.fixture
def photo(tmp_path):
    grey = synthetic_scene(128, seed=5)
    rgb = np.dstack([grey, grey, grey])[:125, :122]        # not a multiple of 8
    Image.fromarray(rgb).save(tmp_path / "photo.png")
    return tmp_path / "photo.png", grey[:120, :120]


def test_statistics_and_files(photo, tmp_path, capsys):
    path, grey = photo
    main([str(path), "--map", str(tmp_path / "map.png"), "--vectors", str(tmp_path / "vec"), "--t0", "7"])
    text = capsys.readouterr().out
    res = CoreProcessor(TSCConfig(t0=7)).forward(grey)[1]
    assert "120 x 120 pixels, 225 blocks" in text
    assert f"similar rows      {100 * res.similar[..., 1:].mean():6.1f} %" in text
    assert "t0 = 7\n" in (tmp_path / "vec" / "config.txt").read_text()
    assert np.array_equal(read_hex(tmp_path / "vec" / "expected_status.hex"), status_words(res).ravel())
    assert Image.open(tmp_path / "map.png").size == (120, 120)


def test_map_keeps_the_photo_where_nothing_is_similar(photo):
    img = read_photo(photo[0])
    assert np.array_equal(img, photo[1])
    res = CoreProcessor(TSCConfig(enable=False, skip=False)).forward(img)[1]
    assert np.array_equal(decision_map(img, res), np.dstack([img] * 3))
