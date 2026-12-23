"""Golden test vectors shared by the Verilog, HLS and MATLAB test benches.

Layout of ``vectors/<architecture>/<set>/`` with architecture ``core`` or
``row_parallel`` and the sets

    exact      TSC off
    tsc        settings of the paper: 0.005, step 0.001, maximum 0.010
    ladder0-2  step 0.003 from 0.000, 0.001 and 0.002: every entry of the
               threshold table is probed on both sides; ladder1 has the second
               stage switched off

Files of a set:

    config.txt           key = value parameters of the run
    input_rows.hex       one 8x8 block = 8 lines; a line is one row of 8 pixels,
                         16 hex digits, pixel k in bits [8k+7:8k]
    expected_cols.hex    one block = 8 lines; line u holds column u of the output
                         words, word [v][u] in bits [12v+11:12v] (two's complement)
    expected_status.hex  one line per block: {thr[3:0], skipped, similar[7:0]}
    expected_coefs.csv   readable copy: block, v, u, word

Output words: core 2*F (LSB 1/2), row_parallel F, with F the orthonormal 2-D DCT.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from .core_model import CoreProcessor, dct8_ssu
from .fixed_point import dct8_fixed
from .processor import BlockProcessor, BlockResult
from .row_parallel import RowParallelProcessor
from .tsc import EXACT, TSCConfig, threshold_table

OUT_BITS = 12
MODES = {"exact": EXACT, "tsc": TSCConfig()}
LADDERS = {
    "ladder0": TSCConfig(t0=0, step=3, tmax=15),
    "ladder1": TSCConfig(t0=1, step=3, tmax=14, skip=False),
    "ladder2": TSCConfig(t0=2, step=3, tmax=15),
}
ARCHITECTURES: dict[str, type[BlockProcessor]] = {"core": CoreProcessor, "row_parallel": RowParallelProcessor}


def pack(values, bits: int) -> int:
    word = 0
    for i, v in enumerate(values):
        word |= (int(v) & ((1 << bits) - 1)) << (bits * i)
    return word


def unpack(word: int, bits: int, n: int = 8, signed: bool = True) -> list[int]:
    out = []
    for i in range(n):
        v = (word >> (bits * i)) & ((1 << bits) - 1)
        if signed and v >> (bits - 1):
            v -= 1 << bits
        out.append(v)
    return out


def hex_lines(values: np.ndarray, bits: int) -> str:
    """One line per row of ``values``; element 0 in the least significant bits."""
    v = np.asarray(values, dtype=np.int64) & ((1 << bits) - 1)
    if bits % 4 == 0:  # digit by digit, fast enough for full photos
        nib = [(v[:, k] >> (4 * d)) & 15 for k in range(v.shape[1]) for d in range(bits // 4)]
        digits = np.frombuffer(b"0123456789abcdef", np.uint8)[np.stack(nib[::-1], axis=1)]
        lines = np.concatenate([digits, np.full((len(v), 1), 10, np.uint8)], axis=1)
        return lines.astype(np.uint8).tobytes().decode()
    n = (bits * v.shape[1] + 3) // 4
    return "".join(f"{pack(r, bits):0{n}x}\n" for r in v)


def read_hex(path: Path) -> list[int]:
    return [int(line, 16) for line in Path(path).read_text().split() if line.strip()]


def status_words(res: BlockResult) -> np.ndarray:
    sim = (res.similar * (1 << np.arange(8))).sum(axis=-1)
    return sim | (res.skipped.astype(np.int64) << 8) | (res.tsc.tfinal << 9)


def config_text(arch: str, tsc: TSCConfig, n_blocks: int) -> str:
    proc = ARCHITECTURES[arch](tsc)
    if arch == "core":
        words = {"word": proc.cfg.word, "coef_frac": proc.cfg.coef_frac, "output_lsb": proc.coef_lsb}
        lsb = proc.cfg.row_lsb
    else:
        words = {"coef_frac": proc.fixed.coef_frac, "row_frac": proc.fixed.row_frac, "output_lsb": proc.coef_lsb}
        lsb = proc.fixed.row_lsb
    kv = {
        "architecture": arch, "n_blocks": n_blocks, **words, "tsc_enable": int(tsc.enable), "tsc_skip": int(tsc.skip),
        "t0": tsc.t0, "step": tsc.step, "tmax": tsc.tmax,
        "threshold_table": " ".join(map(str, threshold_table(lsb))),
    }
    return "".join(f"{k} = {v}\n" for k, v in kv.items())


def write_set(d: Path, blocks: np.ndarray, arch: str, tsc: TSCConfig, write_csv: bool = False) -> BlockResult:
    """Write one vector set for ``blocks`` (n, 8, 8) and return the model result."""
    blocks = np.asarray(blocks, dtype=np.int64)
    res = ARCHITECTURES[arch](tsc).transform_blocks(blocks)
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    (d / "input_rows.hex").write_text(hex_lines(blocks.reshape(-1, 8), 8))
    (d / "expected_cols.hex").write_text(hex_lines(np.swapaxes(res.words, 1, 2).reshape(-1, 8), OUT_BITS))
    (d / "expected_status.hex").write_text("".join(f"{w:04x}\n" for w in status_words(res)))
    (d / "config.txt").write_text(config_text(arch, tsc, len(blocks)))
    if write_csv:
        lines = ["block,v,u,word"]
        lines += [f"{b},{v},{u},{int(res.words[b, v, u])}"
                  for b in range(len(blocks)) for v in range(8) for u in range(8)]
        (d / "expected_coefs.csv").write_text("\n".join(lines) + "\n")
    return res


def write_engine_set(d: Path, arch: str, n: int = 512, seed: int = 11) -> None:
    """Vectors of the stand-alone 1-D engine: random words and extreme sign patterns.

    core          full-range 12-bit words, not only shifted pixels
    row_parallel  10-bit row-engine input (pixel - 128) * 4
    """
    rng = np.random.default_rng(seed)
    if arch == "core":
        w_in, w_out, lo, hi = 12, 12, -2048, 2047
    else:
        w_in, w_out, lo, hi = 10, 13, -512, 508
    x = rng.integers(lo, hi + 1, (n, 8))
    x[:64] = np.where(rng.integers(0, 2, (64, 8)) > 0, hi, lo)
    y = dct8_ssu(x) if arch == "core" else dct8_fixed(x)
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    (d / "input.hex").write_text(hex_lines(x, w_in))
    (d / "expected.hex").write_text(hex_lines(y, w_out))
    (d / "config.txt").write_text(f"n_vectors = {n}\nw_in = {w_in}\nw_out = {w_out}\n"
                                  f"coef_frac = {10 if arch == 'core' else 13}\n")
