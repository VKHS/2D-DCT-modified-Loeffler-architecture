#!/usr/bin/env bash
# =============================================================================
#  Icarus Verilog regression of rtl/ against vectors/
#
#      bash scripts/run_rtl_sim.sh            # 37 runs
#      DCT_VCD=1 bash scripts/run_rtl_sim.sh  # also writes build/tb_*.vcd
#
#  engines         both 1-D engines, random stalls
#  core            the paper's processor: TSC off and on, stalls on either side,
#                  pixel stream that runs dry, threshold ladders, random resets
#  row_parallel    the same vector sets, with and without gaps
#  axis            the core with AXI4-Stream ports: frames of several lengths, slow
#                  sources and sinks
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
status=0
runs=0

run() {                                    # run <binary> <plusargs...>
    local log="build/run_$runs.log"
    vvp -n "$@" > "$log" || true
    cat "$log"
    if ! grep -q '^PASS' "$log" || grep -q '^FAIL' "$log"; then status=1; fi
    runs=$((runs + 1))
}

IV="iverilog -g2005 -Wall -Wno-timescale -Wno-sensitivity-entire-array"
$IV -o build/tb_engines.vvp rtl/tb/tb_engines.v rtl/core/core_ssu.v rtl/core/core_dct_engine.v \
    rtl/row_parallel/loeffler_dct8.v
$IV -o build/tb_core.vvp rtl/tb/tb_core.v rtl/tb/core_monitor.v -f rtl/core/files.f
$IV -o build/tb_row_parallel.vvp rtl/tb/tb_row_parallel.v -f rtl/row_parallel/files.f
$IV -o build/tb_axis.vvp rtl/tb/tb_axis.v -f rtl/axi/files.f

run build/tb_engines.vvp
for mode in exact tsc; do
    v="+vec=vectors/core/$mode"
    run build/tb_core.vvp $v
    run build/tb_core.vvp $v +stall_in=35
    run build/tb_core.vvp $v +stall_out=35 +seed=2
    run build/tb_core.vvp $v +stall_in=60 +stall_out=60 +seed=3
    run build/tb_core.vvp $v +split=1
done
for set in ladder0 ladder1 ladder2; do      # every entry of the threshold table, other settings
    run build/tb_core.vvp +vec=vectors/core/$set
    run build/tb_core.vvp +vec=vectors/core/$set +stall_in=25 +stall_out=25 +seed=4
done
run build/tb_core.vvp +vec=vectors/core/tsc +resets=25
run build/tb_core.vvp +vec=vectors/core/tsc +resets=25 +stall_in=20 +stall_out=20 +seed=5
for set in exact tsc ladder0 ladder1 ladder2; do
    v="+vec=vectors/row_parallel/$set"
    run build/tb_row_parallel.vvp $v
    run build/tb_row_parallel.vvp $v +stall_in=30
done
run build/tb_row_parallel.vvp +vec=vectors/row_parallel/tsc +resets=25
run build/tb_row_parallel.vvp +vec=vectors/row_parallel/tsc +resets=25 +stall_in=20 +seed=5
v="+vec=vectors/core/tsc"
run build/tb_axis.vvp $v +frame=1
run build/tb_axis.vvp $v +frame=3 +stall_in=40
run build/tb_axis.vvp $v +frame=3 +stall_out=40 +seed=2
run build/tb_axis.vvp $v +frame=2 +stall_in=90 +stall_out=20 +seed=3   # blocks finish before their last pixels
run build/tb_axis.vvp +vec=vectors/core/exact +frame=87
run build/tb_axis.vvp +vec=vectors/core/ladder1 +frame=1 +stall_in=50 +stall_out=50 +seed=4

if [ "${DCT_VCD:-0}" = 1 ]; then
    vvp -n build/tb_core.vvp +vec=vectors/core/tsc +vcd=build/tb_core.vcd > /dev/null
    vvp -n build/tb_row_parallel.vvp +vec=vectors/row_parallel/tsc +vcd=build/tb_row_parallel.vcd > /dev/null
    vvp -n build/tb_axis.vvp +vec=vectors/core/tsc +frame=2 +vcd=build/tb_axis.vcd > /dev/null
    echo "waveforms: build/tb_core.vcd build/tb_row_parallel.vcd build/tb_axis.vcd"
fi
echo "$runs runs, $([ "$status" = 0 ] && echo 'all passed' || echo 'FAILURES')"
exit "$status"
