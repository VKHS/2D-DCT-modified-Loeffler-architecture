#!/usr/bin/env bash
# =============================================================================
#  Formal proofs with the SAT solver built into Yosys
#
#      bash scripts/run_formal.sh
#
#  core_ssu             safe scaling, all operands                (combinational)
#  core_controller      24-state controller, all input sequences  (induction)
#  core_register_bank   address generator and storage             (induction)
#  core_tsc             comparison, threshold set, second stage   (induction)
#  axis_buffer          stream buffer of the AXI4-Stream ports    (induction)
#
#  The properties are in formal/*.vh.  Every proof is repeated with a bug in the
#  module and has to fail then.  Logs: build/formal/*.log
# =============================================================================
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=build/formal
mkdir -p "$OUT"
status=0
command -v yosys >/dev/null 2>&1 || { echo "yosys not found"; exit 1; }

sat() {                                    # sat <module> <source> <options> <parameter setting>
    yosys -q -l "$OUT/$1.log" -p "
        read_verilog -formal -sv -I. $2
        $4
        hierarchy -check -top $1
        proc; opt_clean; memory_map; opt -full; async2sync; dffunmap; opt_clean
        sat -verify -prove-asserts -set-assumes $3 -show-ports $1" > "$OUT/$1.out" 2>&1
}
prove() {                                  # prove <module> <properties> <options> <parameter setting> <bug>
    local t0=$SECONDS source
    source="$(ls rtl/*/"$1".v)"
    if sat "$1" "$source" "$3" "$4"; then
        echo "PASS: $1, $(grep -o 'assert (' "formal/$2" | wc -l) assertions proven, $((SECONDS - t0)) s"
    else
        echo "FAIL: $1"; tail -60 "$OUT/$1.log"; status=1
        return
    fi
    # the same proof has to fail when the module contains a bug
    sed "$5" "$source" > "$OUT/$1_bug.v"
    if cmp -s "$source" "$OUT/$1_bug.v"; then
        echo "FAIL: $1, the bug was not inserted"; status=1
    elif sat "$1" "$OUT/$1_bug.v" "$3" "$4"; then
        echo "FAIL: $1, the proof does not notice the bug $5"; status=1
    else
        echo "PASS: $1, proof fails with the bug $5"
    fi
}

INDUCTION="-tempinduct -seq 1 -maxsteps 20"
prove core_ssu           ssu_props.vh        ""           "" 's/ | x\[i\*W\]//'
prove core_controller    controller_props.vh "$INDUCTION" "" "s/b_drop   <= a_row &&  skip/b_drop   <= 1'b0/"
prove core_controller    controller_props.vh "$INDUCTION" "" "s/a_row && !skip/a_row/"
prove core_register_bank bank_props.vh       "$INDUCTION" "chparam -set W 1 core_register_bank" "s/line + 3'd1/line/"
prove core_register_bank bank_props.vh       "$INDUCTION" "chparam -set W 1 core_register_bank" "s/r = 4; r < 8/r = 5; r < 8/"
prove core_tsc           tsc_props.vh        "$INDUCTION" "" "s/< limit)/<= limit)/"
prove core_tsc           tsc_props.vh        "$INDUCTION" "" "s/raised > cfg_tmax/raised > 5'd15/"
prove axis_buffer        axis_props.vh       "$INDUCTION" "" "s/full ? spare : in_data/in_data/"
exit "$status"
