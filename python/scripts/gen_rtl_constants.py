#!/usr/bin/env python3
"""Print the Verilog/HLS constants and threshold tables of both architectures.

    python3 python/scripts/gen_rtl_constants.py --core            # 12-bit core, CF = 10
    python3 python/scripts/gen_rtl_constants.py --core --cf 9     # other constant width
    python3 python/scripts/gen_rtl_constants.py --cf 13 --rf 2    # row-parallel variant
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from loeffler2d.constants import LOEFFLER_CONSTANTS, constant_bits, quantized_constants  # noqa: E402
from loeffler2d.core_model import CoreConfig  # noqa: E402
from loeffler2d.fixed_point import FixedPointConfig, engine_ranges, required_engine_width  # noqa: E402
from loeffler2d.tsc import threshold_table  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--core", action="store_true", help="the paper's 12-bit core (default: row-parallel variant)")
    ap.add_argument("--cf", type=int, default=None, help="fractional bits of the constants")
    ap.add_argument("--rf", type=int, default=2, help="guard bits of the row-parallel variant")
    a = ap.parse_args()
    cf = a.cf if a.cf is not None else (10 if a.core else 13)
    q = quantized_constants(cf)
    wc = constant_bits(cf)

    if a.core:
        lsb = CoreConfig(coef_frac=cf).row_lsb
        print(f"// 12-bit core: CF = {cf}, WC = {wc}  (rtl/core/core_dct_engine.v, hls/dct2d_core.cpp)")
    else:
        cfg = FixedPointConfig(coef_frac=cf, row_frac=a.rf)
        lsb = cfg.row_lsb
        lo, hi = -128 << a.rf, 127 << a.rf
        yr = engine_ranges(lo, hi, cf)
        ylo = min(v[0] for k, v in yr.items() if k.startswith("Y"))
        yhi = max(v[1] for k, v in yr.items() if k.startswith("Y"))
        print(f"// row-parallel: CF = {cf}, RF = {a.rf}, WC = {wc}, row engine WI = {8 + a.rf} "
              f"WD = {required_engine_width(lo, hi, cf)}, column engine WD = {required_engine_width(ylo, yhi, cf)}")
    for name, (value, expr, _) in LOEFFLER_CONSTANTS.items():
        print(f"    parameter signed [WC-1:0] {name:<4s} = {q[name]:6d},      // {expr} = {value:+.10f}")
    for name, (_, expr, _) in LOEFFLER_CONSTANTS.items():
        print(f"static const int {name} = {q[name]};  // {expr}")
    t = threshold_table(lsb)
    w = max(t).bit_length()
    print(f"// TSC thresholds TI[m] = ceil(m * 0.001 * 255 * {lsb:.5f}), m = 0..15")
    print(f"parameter [16*{w}-1:0] TI = {{" + ", ".join(f"{w}'d{v}" for v in reversed(t)) + "};")
    print("static const uint8_t TI[16] = {" + ", ".join(map(str, t)) + "};")


if __name__ == "__main__":
    main()
