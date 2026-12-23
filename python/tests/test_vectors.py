"""Golden vector files and the constants shared by all languages."""

import re
from pathlib import Path

import numpy as np
import pytest

from loeffler2d import TSCConfig, quantized_constants, threshold_table
from loeffler2d.constants import CONSTANT_ORDER
from loeffler2d.vectors import (ARCHITECTURES, MODES, hex_lines, pack, read_hex, status_words, unpack, write_set)

ROOT = Path(__file__).resolve().parents[2]
SETS = [(a, m) for a in ARCHITECTURES for m in MODES]


@pytest.mark.parametrize("arch, mode", SETS)
def test_committed_vectors_match_the_model(arch, mode):
    d = ROOT / "vectors" / arch / mode
    rows, cols, status = (read_hex(d / f"{n}.hex") for n in ("input_rows", "expected_cols", "expected_status"))
    nb = len(status)
    blocks = np.array([unpack(w, 8, signed=False) for w in rows]).reshape(nb, 8, 8)
    res = ARCHITECTURES[arch](MODES[mode]).transform_blocks(blocks)
    exp = np.array([unpack(w, 12) for w in cols]).reshape(nb, 8, 8)            # [block, u, v]
    assert np.array_equal(np.swapaxes(exp, 1, 2), res.words)
    assert status == status_words(res).tolist()
    csv = np.loadtxt(d / "expected_coefs.csv", delimiter=",", skiprows=1, dtype=int)
    assert np.array_equal(csv[:, 3].reshape(nb, 8, 8), res.words)


@pytest.mark.parametrize("bits", [8, 10, 12, 13])
def test_hex_round_trip(bits):
    v = np.random.default_rng(bits).integers(-(1 << (bits - 1)), 1 << (bits - 1), (50, 8))
    lines = hex_lines(v, bits).split()
    assert [unpack(int(w, 16), bits) for w in lines] == v.tolist()
    assert [int(w, 16) for w in lines] == [pack(r, bits) for r in v]


def test_vector_set_describes_itself(tmp_path):
    cfg = TSCConfig(t0=7, step=2, tmax=12, skip=False)
    write_set(tmp_path, np.zeros((3, 8, 8), int), "core", cfg)
    kv = dict(line.split(" = ") for line in (tmp_path / "config.txt").read_text().splitlines())
    assert kv["architecture"] == "core" and kv["n_blocks"] == "3" and kv["output_lsb"] == "0.5"
    assert [kv[k] for k in ("tsc_enable", "tsc_skip", "t0", "step", "tmax")] == ["1", "0", "7", "2", "12"]


# ----------------------------------------------- one set of constants in four languages
CORE = {"cf": 10, "lsb": 16 / np.sqrt(8)}
RP = {"cf": 13, "lsb": 4 * np.sqrt(8)}


def numbers(text):
    return [int(v) for v in re.findall(r"-?\d+", text)]


@pytest.mark.parametrize("path, spec", [("rtl/core/core_dct_engine.v", CORE), ("rtl/row_parallel/loeffler_dct8.v", RP)])
def test_verilog_constants(path, spec):
    src = (ROOT / path).read_text()
    got = {n: int(v) for n, v in re.findall(r"parameter signed \[WC-1:0\] (\w+)\s*=\s*(-?\d+)", src)}
    assert got == quantized_constants(spec["cf"])


@pytest.mark.parametrize("path, spec", [("hls/dct2d_core.cpp", CORE), ("hls/dct2d_row_parallel.cpp", RP)])
def test_hls_constants_and_thresholds(path, spec):
    src = (ROOT / path).read_text()
    got = {n: int(v) for n, v in re.findall(r"static const int (\w+) = (-?\d+);", src)}
    assert got == quantized_constants(spec["cf"])
    assert numbers(re.search(r"TI\[16\] = \{([^}]*)\}", src).group(1)) == threshold_table(spec["lsb"])


@pytest.mark.parametrize("path, spec", [("rtl/core/core_tsc.v", CORE), ("rtl/row_parallel/tsc_unit.v", RP)])
def test_verilog_thresholds(path, spec):
    src = (ROOT / path).read_text()
    table = re.search(r"TI = \{([^}]*)\}", src).group(1)
    assert [int(v) for v in re.findall(r"'d(\d+)", table)][::-1] == threshold_table(spec["lsb"])


def test_matlab_self_test_uses_the_same_constants():
    src = (ROOT / "matlab" / "smoke_test_matlab.m").read_text()
    lists = [numbers(m) for m in re.findall(r"~= \[([-\d ]+)\]", src)]
    want = [[quantized_constants(cf)[n] for n in CONSTANT_ORDER] for cf in (10, 13)]
    assert lists == want
