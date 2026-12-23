#!/usr/bin/env bash
# =============================================================================
#  Post-synthesis simulation of the paper's processor
#
#  Yosys maps rtl/core to 7-series cells (LUT, FDRE, CARRY4, distributed RAM, no
#  DSP slices).  The netlist then replaces the RTL in the same test bench and
#  has to reproduce the golden vectors, the state sequence and the cycle count.
#
#      bash scripts/run_gate_sim.sh
#
#  Needs yosys and Icarus Verilog.  Logs: build/gate/
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=build/gate
mkdir -p "$OUT"
CELLS="$(dirname "$(dirname "$(command -v yosys)")")/share/yosys/xilinx/cells_sim.v"
[ -f "$CELLS" ] || { echo "cell models not found: $CELLS"; exit 1; }

yosys -q -l "$OUT/synth.log" -p "
    read_verilog $(tr '\n' ' ' < rtl/core/files.f)
    synth_xilinx -family xc7 -flatten -nodsp -noiopad -noclkbuf -top dct2d_core_top
    tee -o $OUT/stat.txt stat
    write_verilog -noattr $OUT/dct2d_core_top_xc7.v"

iverilog -g2012 -s tb_core -o "$OUT/tb_core.vvp" rtl/tb/tb_core.v rtl/tb/core_monitor.v \
    "$OUT/dct2d_core_top_xc7.v" "$CELLS"
status=0
for args in "+vec=vectors/core/tsc" "+vec=vectors/core/exact" "+vec=vectors/core/ladder1 +stall_in=30" \
            "+vec=vectors/core/tsc +stall_in=30 +stall_out=30" "+vec=vectors/core/tsc +resets=10"; do
    vvp -n "$OUT/tb_core.vvp" $args | tee "$OUT/run.log" | sed 's/core vec/netlist vec/'
    grep -q '^PASS' "$OUT/run.log" || status=1
done
exit "$status"
