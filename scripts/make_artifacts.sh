#!/usr/bin/env bash
# =============================================================================
#  Design artifacts of the Verilog RTL, written to build/artifacts/
#
#    synthesis/    Yosys synth_xilinx -family xc7, hierarchy kept:
#                    core_lut      the paper's processor, multipliers in LUTs
#                    core_dsp      the same with DSP48E1 slices
#                    row_parallel  the row-parallel variant with DSP48E1 slices
#                    axis          core_lut with AXI4-Stream ports
#                  each with cell statistics and netlist;
#                  <design>_inventory.txt: operators and registers per module
#                  <design>_timing.txt: logic delay of the longest paths (static
#                  timing analysis with the cell delays of Yosys, no routing)
#                  <design>_ecp5.txt: placed and routed with nextpnr for a Lattice
#                  ECP5-25F, speed grade 8, three seeds
#    schematics/   Yosys schematics of every module (DOT and SVG)
#    waveforms/    simulation of the tsc vectors (87 blocks), both designs, FST
#
#      bash scripts/make_artifacts.sh
#
#  Needs yosys, graphviz (dot), nextpnr-ecp5 and Icarus Verilog; the parts whose
#  tool is missing are skipped.
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=build/artifacts
mkdir -p "$OUT/synthesis" "$OUT/schematics" "$OUT/waveforms"
CORE="$(tr '\n' ' ' < rtl/core/files.f)"
RP="$(tr '\n' ' ' < rtl/row_parallel/files.f)"
AXI="$(tr '\n' ' ' < rtl/axi/files.f)"

inventory() {                              # inventory <name> <top> <files>
    yosys -q -p "
        read_verilog $3
        hierarchy -check -top $2
        proc; opt -full; wreduce; opt_clean; memory -nomap; opt_clean
        tee -o $OUT/synthesis/$1_inventory.txt stat -width"
}
synth() {                                  # synth <name> <top> <options> <files>
    yosys -q -l "$OUT/synthesis/$1.log" -p "
        read_verilog $4
        synth_xilinx -family xc7 $3 -top $2
        tee -o $OUT/synthesis/$1_stat.txt stat
        tee -o $OUT/synthesis/$1_lc.txt stat -tech xilinx
        write_verilog -noattr $OUT/synthesis/$1.v"
    echo "$1: synthesized"
}
timing() {                                 # timing <name> <top> <options> <files>
    yosys -q -l "$OUT/synthesis/$1_timing.log" -p "
        read_verilog $4
        synth_xilinx -family xc7 -abc9 -flatten -noiopad $3 -top $2
        tee -o $OUT/synthesis/$1_timing.txt sta" || echo "$1: no timing analysis"
    grep -m2 -i 'latest arrival\|delay\|arrival time' "$OUT/synthesis/$1_timing.txt" || true
}
route() {                                  # route <name> <top> <options> <files>
    command -v nextpnr-ecp5 >/dev/null 2>&1 || return 0
    local base="$OUT/synthesis/$1_ecp5" seed
    yosys -q -p "
        read_verilog $4
        synth_ecp5 -abc9 $3 -top $2 -json $base.json"
    nextpnr-ecp5 --version 2>&1 | head -1 > "$base.txt"
    for seed in 1 2 3; do
        nextpnr-ecp5 --25k --speed 8 --package CABGA381 --seed "$seed" --freq 250 --timing-allow-fail \
            --lpf-allow-unconstrained --json "$base.json" > "${base}_$seed.log" 2>&1
        echo "seed $seed: $(grep 'Max frequency for clock' "${base}_$seed.log" | tail -1 | grep -o '[0-9.]* MHz' | head -1)" \
             "$(awk '/Critical path report for clock/ {on = 1}
                     on && /clk-to-q/ {from = $NF}
                     on && /setup/    {to = $NF}
                     on && /ns logic/ {path = "longest path " from " -> " to ", " $2 " ns logic, " $5 " ns routing"; on = 0}
                     END {print path}' "${base}_$seed.log")" >> "$base.txt"
    done
    grep -E 'Total (LUT4s|DFFs)|MULT18X18D:|TRELLIS_(COMB|FF|RAMW):' "${base}_3.log" | sed 's/^Info:[[:space:]]*//' >> "$base.txt"
    echo "--- $1, ECP5"; cat "$base.txt"
}
schematic() {                              # schematic <module> <files>
    yosys -q -p "
        read_verilog $2
        hierarchy -check -top $1
        proc; opt -full; wreduce; opt_clean; memory -nomap; opt_clean
        show -format dot -prefix $OUT/schematics/$1 -width -signed -stretch $1"
    if command -v dot >/dev/null 2>&1; then
        timeout 300 dot -Tsvg "$OUT/schematics/$1.dot" -o "$OUT/schematics/$1.svg" || rm -f "$OUT/schematics/$1.svg"
    fi
}

if command -v yosys >/dev/null 2>&1; then
    yosys -V | tee "$OUT/synthesis/version.txt"
    inventory core         dct2d_core_top "$CORE"
    inventory row_parallel dct2d_top      "$RP"
    synth core_lut      dct2d_core_top "-nodsp" "$CORE"
    synth core_dsp      dct2d_core_top ""       "$CORE"
    synth row_parallel  dct2d_top      ""       "$RP"
    synth axis          dct2d_axis     "-nodsp" "$AXI"
    timing core_lut     dct2d_core_top "-nodsp" "$CORE"
    timing row_parallel dct2d_top      ""       "$RP"
    route core_lut      dct2d_core_top "-nodsp" "$CORE"
    route core_dsp      dct2d_core_top ""       "$CORE"
    route row_parallel  dct2d_top      ""       "$RP"
    for m in dct2d_core_top core_controller core_dct_engine core_ssu core_tsc core_register_bank; do
        schematic "$m" "$CORE"
    done
    for m in dct2d_top dct2d_controller loeffler_dct8 tsc_unit transpose_buffer; do
        schematic "$m" "$RP"
    done
    schematic dct2d_axis "$AXI"
else
    echo "yosys not found: synthesis and schematics skipped"
fi

if command -v iverilog >/dev/null 2>&1; then
    mkdir -p build
    iverilog -g2005 -o build/wave_core.vvp rtl/tb/tb_core.v rtl/tb/core_monitor.v -f rtl/core/files.f
    iverilog -g2005 -o build/wave_rp.vvp rtl/tb/tb_row_parallel.v -f rtl/row_parallel/files.f
    vvp -n build/wave_core.vvp -fst +vec=vectors/core/tsc "+vcd=$OUT/waveforms/tb_core.fst"
    vvp -n build/wave_rp.vvp -fst +vec=vectors/row_parallel/tsc "+vcd=$OUT/waveforms/tb_row_parallel.fst"
    cp artifacts/waveforms/*.gtkw "$OUT/waveforms/" 2>/dev/null || true
else
    echo "iverilog not found: waveforms skipped"
fi
ls -lR "$OUT"
