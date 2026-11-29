#!/usr/bin/env bash
# =============================================================================
#  Design artifacts of the Verilog RTL, written to build/artifacts/
#
#    yosys/        Yosys synthesis with the Xilinx 7-series flow (synth_xilinx,
#                  hierarchy kept): cell statistics per module, LC estimate,
#                  word-level operator inventory, netlists (JSON, Verilog), logs
#    schematics/   Yosys schematics of every module (DOT and SVG)
#    waveforms/    VCD of the tsc test bench run (gzip) for GTKWave
#
#      bash scripts/make_artifacts.sh
#
#  Needs yosys, graphviz (dot) and Icarus Verilog; a missing tool is skipped.
#  The GitHub workflow runs this script and uploads the folder as the
#  "design-artifacts" artifact of every run.
# =============================================================================
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=build/artifacts
mkdir -p "$OUT/yosys" "$OUT/schematics" "$OUT/waveforms"
RTL="rtl/loeffler_dct8.v rtl/tsc_unit.v rtl/transpose_buffer.v rtl/dct2d_controller.v rtl/dct2d_top.v"
MODULES="dct2d_top loeffler_dct8 tsc_unit transpose_buffer dct2d_controller"

if command -v yosys >/dev/null 2>&1; then
    yosys -V | tee "$OUT/yosys/version.txt"

    # word-level operators and registers of every module, before technology mapping
    yosys -q -l "$OUT/yosys/inventory.log" -p "
        read_verilog $RTL
        hierarchy -check -top dct2d_top
        proc; opt -full; wreduce; opt_clean; memory -nomap; opt_clean
        tee -o $OUT/yosys/inventory.txt stat -width"

    # Xilinx 7-series technology mapping (LUT, FF, CARRY4, DSP48E1, LUTRAM)
    yosys -q -l "$OUT/yosys/synth_xc7.log" -p "
        read_verilog $RTL
        synth_xilinx -family xc7 -top dct2d_top
        tee -o $OUT/yosys/stat_xc7.txt stat
        tee -o $OUT/yosys/stat_xc7_lc.txt stat -tech xilinx
        write_json $OUT/yosys/dct2d_top_xc7.json
        write_verilog -noattr $OUT/yosys/dct2d_top_xc7.v"

    # schematics: each module elaborated on its own with its default parameters
    for m in $MODULES; do
        yosys -q -p "
            read_verilog $RTL
            hierarchy -check -top $m
            proc; opt -full; wreduce; opt_clean; memory -nomap; opt_clean
            show -format dot -prefix $OUT/schematics/$m -width -signed -stretch $m"
        if command -v dot >/dev/null 2>&1; then
            dot -Tsvg "$OUT/schematics/$m.dot" -o "$OUT/schematics/$m.svg"
        fi
    done
else
    echo "yosys not found: synthesis and schematics skipped"
fi

if command -v iverilog >/dev/null 2>&1; then
    DCT_VCD=1 bash scripts/run_rtl_sim.sh > "$OUT/waveforms/rtl_sim.log"
    gzip -9 -c build/tb_dct2d_top.vcd > "$OUT/waveforms/tb_dct2d_top_tsc.vcd.gz"
    cp artifacts/waveforms/dct2d_top.gtkw "$OUT/waveforms/" 2>/dev/null || true
    echo "waveform: $OUT/waveforms/tb_dct2d_top_tsc.vcd.gz"
else
    echo "iverilog not found: waveform skipped"
fi
ls -lR "$OUT"
