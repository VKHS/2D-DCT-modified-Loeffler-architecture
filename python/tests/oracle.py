"""Second, independent implementation of the paper's algorithm for the tests.

Plain Python integers and loops, written from the description of the algorithm
and not from the vectorised model: one block, one row, one operation at a time.
"""

from fractions import Fraction
from math import cos, pi, sqrt

ORDER = (0, 4, 2, 6, 7, 3, 5, 1)


def c(k):
    return cos(k * pi / 16)


def rnd(x):
    """Nearest integer, no ties occur for the irrational constants."""
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


def halve(x):
    """x / 2 rounded to the nearest integer, ties to the odd neighbour."""
    half = Fraction(x, 2)
    if half.denominator == 1:
        return int(half)
    lower = (x - 1) // 2
    return lower if lower % 2 else lower + 1


def rotate(p, q, cp, cq, frac):
    """(cp*p + cq*q, cp*q - cq*p) with three multiplications, rounded once per output."""
    k, a, b = rnd(cp * 2 ** frac), rnd((cq - cp) * 2 ** frac), rnd((cq + cp) * 2 ** frac)
    shared = k * (p + q)
    half = 2 ** (frac - 1)
    return (shared + a * q + half) // 2 ** frac, (shared - b * p + half) // 2 ** frac


def engine(x, frac=10):
    """8-point modified Loeffler DCT with a safe scaling unit in front of every stage."""
    s = [halve(v) for v in x]
    a = [s[i] + s[7 - i] for i in range(4)] + [s[3 - i] - s[4 + i] for i in range(4)]
    s = [halve(v) for v in a]
    b = [s[0] + s[3], s[1] + s[2], s[1] - s[2], s[0] - s[3], 0, 0, 0, 0]
    b[4], b[7] = rotate(s[4], s[7], c(3), c(5), frac)
    b[5], b[6] = rotate(s[5], s[6], c(1), c(7), frac)
    s = [halve(v) for v in b]
    y = [0] * 8
    y[0], y[4] = s[0] + s[1], s[0] - s[1]
    y[2], y[6] = rotate(s[2], s[3], sqrt(2) * c(6), sqrt(2) * c(2), frac)
    d4, d5, d6, d7 = (halve(v) for v in (s[4] + s[6], s[7] - s[5], s[4] - s[6], s[7] + s[5]))
    r2, half = rnd(sqrt(2) * 2 ** frac), 2 ** (frac - 1)
    y[1], y[7] = 2 * (d7 + d4), 2 * (d7 - d4)
    y[3], y[5] = 2 * ((r2 * d5 + half) // 2 ** frac), 2 * ((r2 * d6 + half) // 2 ** frac)
    return y


def core_block(pixels, enable=True, skip=True, t0=5, step=1, tmax=10):
    """One 8x8 block through the paper's processor.

    Returns (words[v][u], similar flags, skipped, final threshold index, clocks).
    The threshold test uses the real-valued inequality on the [0, 1] scale.
    """
    bank, line_of, similar = [], [], []
    threshold, skipped = t0, False
    for r in range(8):
        if skipped:                                  # second stage: the row is not computed
            line_of.append(line_of[-1])
            similar.append(True)
            continue
        y = engine([(p - 128) * 16 for p in pixels[r]])
        is_similar = False
        if r > 0 and enable:
            kept = bank[line_of[-1]]
            worst = max(abs(a - b) for a, b in zip(y, kept)) * sqrt(8) / 16 / 255
            is_similar = worst < threshold * 0.001 - 1e-12
        if is_similar:
            line_of.append(line_of[-1])              # both rows get the same address
        else:
            bank.append(y)
            line_of.append(len(bank) - 1)
            if r > 0:
                threshold = min(threshold + step, tmax)
        similar.append(is_similar)
        if r == 3 and skip and all(similar[1:4]):
            skipped = True
    words = [[0] * 8 for _ in range(8)]
    for u in ORDER:
        z = engine([bank[line_of[r]][u] for r in range(8)])
        for v in ORDER:
            words[v][u] = z[v]
    return words, similar, skipped, threshold, 104 if skipped else 128
