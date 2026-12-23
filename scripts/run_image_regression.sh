#!/usr/bin/env bash
# =============================================================================
#  Full-photo regression: 16 photos x 4 sizes, both architectures, TSC off and
#  on, through the Verilog RTL (Icarus Verilog), the HLS C++ (g++) and, at 1/8
#  size, the MATLAB model (Octave or MATLAB). Missing tools are skipped.
#
#      bash scripts/run_image_regression.sh                 # everything
#      bash scripts/run_image_regression.sh --scales 4 8    # smaller sizes only
#
#  Results: build/image_regression/summary.md and rtl_clocks.csv
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 python/scripts/image_regression.py "$@"
