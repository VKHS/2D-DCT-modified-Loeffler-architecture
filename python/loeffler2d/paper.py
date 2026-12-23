"""Numbers reported in the paper (facts only), used by the reports and figures.

A. Khalili Sadaghiani and M. Ghanbari, "An Optimized Hardware Design for high
speed 2D-DCT processor based on modified Loeffler architecture", 27th Iranian
Conference on Electrical Engineering (ICEE), 2019, pp. 1476-1480.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Design:
    """One row of Table I (Artix-7, 12-bit words, all designs on the same platform)."""

    name: str
    year: int
    mult: int  # multipliers (CORDIC-based designs: 0)
    add: int
    lut: int
    ff: int
    power_mw: int
    fmax_mhz: int

    @property
    def energy_nj(self) -> float:
        """Energy per clock: power / frequency."""
        return self.power_mw / self.fmax_mhz


TABLE_I = (
    Design("Proposed", 2019, 11, 29, 1190, 1304, 474, 207),
    Design("Liang and Tran", 2001, 16, 26, 1307, 1397, 590, 146),
    Design("Chen", 1977, 16, 26, 1222, 1412, 765, 104),
    Design("Lee", 1984, 12, 29, 1233, 1345, 544, 152),
    Design("Hou", 1987, 12, 29, 1240, 1295, 535, 151),
    Design("Kok", 1997, 12, 29, 1145, 1355, 542, 143),
    Design("El Aakif", 2011, 11, 29, 1225, 1402, 450, 161),
    Design("Jridi", 2012, 11, 29, 1521, 1471, 573, 171),
    Design("Wu", 2009, 0, 48, 1240, 991, 484, 184),
    Design("Kajagar", 2018, 11, 29, 1410, 1048, 440, 168),
)
PROPOSED = TABLE_I[0]

#: Fig. 6, on-chip power in W
POWER_W = {
    "dynamic": {"clocks": 0.016, "signals": 0.051, "logic": 0.031, "I/O": 0.244},
    "static": 0.132,
    "total": 0.474,
}

WORD_LENGTH = 12
CLOCK_NS = 4.83
CONSTRAINT_NS = 5.0
CONTROLLER_STATES = 24
THRESHOLD_DEFAULT, THRESHOLD_STEP, THRESHOLD_MAX = 0.005, 0.001, 0.010
#: "TSC effect on quality" claimed for 8x8 blocks, dB
TSC_LOSS_DB = 0.1
#: PSNR between the outputs of the 512-point and the 8-point DCT/IDCT chains, dB
CHAIN_PSNR_DB = 297
