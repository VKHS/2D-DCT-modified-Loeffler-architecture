# Design artifacts

Outputs of the design tools for the Verilog in [`rtl/`](../rtl), readable without the tools. Written by

```bash
bash scripts/make_artifacts.sh      # yosys, graphviz, nextpnr-ecp5, iverilog; output in build/artifacts
```

The workflow runs the script and attaches the folder, with the mapped netlists and all logs, to the run
as **design-artifacts**.

## Synthesis

[`synthesis/`](synthesis) holds the reports of Yosys 0.52 for the Xilinx 7 series. Tables per module:
[results/synthesis.md](../results/synthesis.md).

| file | design |
|---|---|
| `core_lut_*` | processor of the paper, multipliers in LUTs |
| `core_dsp_*` | processor of the paper, multipliers in DSP48E1 slices |
| `row_parallel_*` | row-parallel variant, multipliers in DSP48E1 slices |
| `axis_*` | processor of the paper with AXI4-Stream ports, multipliers in LUTs |

| ending | content |
|---|---|
| `_stat.txt` | cells after technology mapping, per module and in total |
| `_lc.txt` | the same with the estimated number of logic cells |
| `_timing.txt` | longest paths, logic delay without routing |
| `_ecp5.txt` | placed and routed for a Lattice ECP5-25F with nextpnr: cells and maximum frequency for three seeds |
| `core_inventory.txt`, `row_parallel_inventory.txt` | word-level operators and registers before mapping |

## Schematics

[`schematics/`](schematics) shows every module before technology mapping, as SVG and as Graphviz source.

| processor of the paper | row-parallel variant |
|---|---|
| [`dct2d_core_top`](schematics/dct2d_core_top.svg) | [`dct2d_top`](schematics/dct2d_top.svg) |
| [`core_dct_engine`](schematics/core_dct_engine.svg), [`core_ssu`](schematics/core_ssu.svg) | [`loeffler_dct8`](schematics/loeffler_dct8.svg) |
| [`core_tsc`](schematics/core_tsc.svg) | [`tsc_unit`](schematics/tsc_unit.svg) |
| [`core_register_bank`](schematics/core_register_bank.svg) | [`transpose_buffer`](schematics/transpose_buffer.svg) |
| [`core_controller`](schematics/core_controller.svg) | [`dct2d_controller`](schematics/dct2d_controller.svg) |
| [`dct2d_axis`](schematics/dct2d_axis.svg), AXI4-Stream ports | |

## Waveforms

Icarus Verilog simulation of the 87 blocks of `vectors/*/tsc`, every signal, with a layout for GTKWave:

```bash
gtkwave artifacts/waveforms/tb_core.fst         artifacts/waveforms/core.gtkw
gtkwave artifacts/waveforms/tb_row_parallel.fst artifacts/waveforms/row_parallel.gtkw
```

The clock period is 4.83 ns, the clock of the paper. The block of the [waveform figure](../docs/figures/core_waveform.png) is block
37 of the set; its first pixel is taken 4400 clocks after the first pixel of the run.
