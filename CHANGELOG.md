# Changelog

## 2.0.0, 2026-12-23

The main design now follows the paper block by block; [docs/paper_mapping.md](docs/paper_mapping.md) lists where every statement is implemented.

* **Processor of the paper** in Verilog, HLS, Python and MATLAB: one modified Loeffler engine for rows and columns, safe scaling in front of
  every stage, 12-bit words, 8×8 register bank with an address generator, 24-state controller, one pixel and one coefficient per clock.
* **TSC unit** with the rule of the paper: threshold 0.005, step 0.001, maximum 0.010, reset for every block; second stage that skips rows 4 to 7.
* The design of version 1 with two engines and a transpose buffer stays as the [row-parallel variant](README.md#row-parallel-variant), with
  the same TSC rule.
* **For reuse:** AXI4-Stream ports, FuseSoC core, Python package with a command-line tool, browser demo, Colab notebook, Codespace.
* **Verification:** formal proofs, mutation test, random regression with stalls and resets, simulation of the netlist, 64 photos through the RTL
  and the HLS code.
* **Results:** statements of the paper recomputed, comparison of readings of the similarity rule, size study, switching activity, place and route
  with open tools.

## 1.1.0, 2026-11-29

* Experiments with 16 photos at four sizes, implementation details, design artifacts.

## 1.0.0, 2026-11-25

* First version: Python and MATLAB models, Verilog, HLS code, smoke test, block diagrams.
