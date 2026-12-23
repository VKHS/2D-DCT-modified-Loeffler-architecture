#!/usr/bin/env bash
# =============================================================================
#  Vivado simulator (xsim) regression with the same test benches as
#  scripts/run_rtl_sim.sh.  Run from anywhere; needs the Vivado tools in PATH.
#
#      bash scripts/run_xsim.sh
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/.."
CORE="$(tr '\n' ' ' < rtl/axi/files.f)"           # rtl/core and the AXI4-Stream ports
RP="$(tr '\n' ' ' < rtl/row_parallel/files.f)"

xvlog $CORE $RP rtl/tb/core_monitor.v rtl/tb/tb_core.v rtl/tb/tb_row_parallel.v rtl/tb/tb_engines.v \
    rtl/tb/tb_axis.v
for tb in tb_engines tb_core tb_row_parallel tb_axis; do xelab "$tb" -s "$tb"; done

sim() {                                    # sim <bench> <plusargs without +...>
    local tb="$1"; shift
    local args=(); for a in "$@"; do args+=(-testplusarg "$a"); done
    xsim "$tb" "${args[@]}" -R | grep -E '^(PASS|FAIL|MISMATCH|STATUS|SEQUENCE|MONITOR|CYCLE|PROTOCOL)'
}
sim tb_engines
for set in exact tsc ladder0 ladder1 ladder2; do
    sim tb_core "vec=vectors/core/$set"
    sim tb_core "vec=vectors/core/$set" stall_in=30 stall_out=30
    sim tb_row_parallel "vec=vectors/row_parallel/$set"
    sim tb_row_parallel "vec=vectors/row_parallel/$set" stall_in=30
done
sim tb_core vec=vectors/core/tsc resets=25
sim tb_row_parallel vec=vectors/row_parallel/tsc resets=25
sim tb_axis vec=vectors/core/tsc frame=3
sim tb_axis vec=vectors/core/tsc frame=2 stall_in=90 stall_out=20
