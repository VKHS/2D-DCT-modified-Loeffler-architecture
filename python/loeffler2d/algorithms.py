"""Fast 8-point DCT algorithms of the paper's Table I, with counted operations.

Every function takes eight samples and returns the eight outputs in natural
order; ``SCALE[name]`` holds the factor of each output relative to the
orthonormal DCT-II.  Run on :class:`Counted` numbers they report the additions
and non-trivial multiplications they execute (products by 2 are shifts).
"""

from __future__ import annotations

import math

import numpy as np

from .constants import LOEFFLER_CONSTANTS

_C = [math.cos(k * math.pi / 16.0) for k in range(17)]
_R8 = math.sqrt(8.0)


class Counted:
    """Array value that counts the additions and multiplications applied to it."""

    __slots__ = ("v", "ops")

    def __init__(self, v, ops):
        self.v, self.ops = v, ops

    def __add__(self, o):
        self.ops["add"] += 1
        return Counted(self.v + o.v, self.ops)

    def __sub__(self, o):
        self.ops["add"] += 1
        return Counted(self.v - o.v, self.ops)

    def __mul__(self, c):
        if c not in (0.5, 2.0):
            self.ops["mult"] += 1
        return Counted(self.v * c, self.ops)

    __rmul__ = __mul__


def chen(x):
    """Chen, Smith and Fralick, 1977: 16 multiplications, 26 additions."""
    s = [x[i] + x[7 - i] for i in range(4)]
    d = [x[i] - x[7 - i] for i in range(4)]
    b0, b1, b2, b3 = s[0] + s[3], s[1] + s[2], s[1] - s[2], s[0] - s[3]
    u, w = (d[1] - d[2]) * _C[4], (d[1] + d[2]) * _C[4]
    f0, f1, f2, f3 = d[3] + u, d[3] - u, d[0] - w, d[0] + w
    return [
        (b0 + b1) * _C[4], f3 * _C[1] + f0 * _C[7], b3 * _C[2] + b2 * _C[6], f2 * _C[3] - f1 * _C[5],
        (b0 - b1) * _C[4], f2 * _C[5] + f1 * _C[3], b3 * _C[6] - b2 * _C[2], f3 * _C[7] - f0 * _C[1],
    ]


def lee(x):
    """Lee, 1984: recursive, 12 multiplications, 29 additions."""
    n = len(x)
    if n == 1:
        return [x[0]]
    g = [x[i] + x[n - 1 - i] for i in range(n // 2)]
    h = [(x[i] - x[n - 1 - i]) * (0.5 / math.cos((2 * i + 1) * math.pi / (2 * n))) for i in range(n // 2)]
    gg, hh = lee(g), lee(h)
    out = [None] * n
    for k in range(n // 2):
        out[2 * k] = gg[k]
        out[2 * k + 1] = hh[k] + hh[k + 1] if k + 1 < n // 2 else hh[k]
    return out


def _hou_rec(x):
    n = len(x)
    if n == 1:
        return [x[0]]
    half = n // 2
    even = _hou_rec([x[i] + x[i + half] for i in range(half)])
    z = _hou_rec([(x[i] - x[i + half]) * math.cos(2 * math.pi * (4 * i + 1) / (4 * n)) for i in range(half)])
    out = [None] * n
    for k in range(half):
        out[2 * k] = even[k]
        out[2 * k + 1] = z[0] if k == 0 else z[k] * 2.0 - out[2 * k - 1]
    return out


def hou(x):
    """Hou, 1987: recursive on the permuted input, 12 multiplications, 29 additions."""
    return _hou_rec([x[0], x[2], x[4], x[6], x[7], x[5], x[3], x[1]])


def loeffler(x):
    """Loeffler, Ligtenberg and Moschytz, 1989: 11 multiplications, 29 additions."""
    k = {name: value for name, (value, _, _) in LOEFFLER_CONSTANTS.items()}

    def rot(p, q, kk, ka, kb):
        z = (p + q) * kk
        return z + q * ka, z - p * kb

    a = [x[0] + x[7], x[1] + x[6], x[2] + x[5], x[3] + x[4], x[3] - x[4], x[2] - x[5], x[1] - x[6], x[0] - x[7]]
    b0, b3, b1, b2 = a[0] + a[3], a[0] - a[3], a[1] + a[2], a[1] - a[2]
    b4, b7 = rot(a[4], a[7], k["O3_K"], k["O3_A"], k["O3_B"])
    b5, b6 = rot(a[5], a[6], k["O1_K"], k["O1_A"], k["O1_B"])
    y2, y6 = rot(b2, b3, k["E_K"], k["E_A"], k["E_B"])
    d4, d6, d7, d5 = b4 + b6, b4 - b6, b7 + b5, b7 - b5
    return [b0 + b1, d7 + d4, y2, d5 * k["R2"], b0 - b1, d6 * k["R2"], y6, d7 - d4]


_UNNORMALISED = [_R8] + [2.0] * 7  # sum x cos(...) relative to the orthonormal DCT
ALGORITHMS = {"Chen": chen, "Lee": lee, "Hou": hou, "Loeffler": loeffler}
SCALE = {"Chen": [2.0] * 8, "Lee": _UNNORMALISED, "Hou": _UNNORMALISED, "Loeffler": [_R8] * 8}
#: operation counts of the DCT engines in Table I of the paper
TABLE_I_OPS = {"Chen": (16, 26), "Lee": (12, 29), "Hou": (12, 29), "Loeffler": (11, 29)}


def run(name: str, x) -> tuple[np.ndarray, dict[str, int]]:
    """Orthonormal 8-point DCT along the last axis with algorithm ``name`` and its operation count."""
    x = np.asarray(x, dtype=float)
    ops = {"mult": 0, "add": 0}
    out = ALGORITHMS[name]([Counted(x[..., i], ops) for i in range(8)])
    return np.stack([o.v / s for o, s in zip(out, SCALE[name])], axis=-1), ops
