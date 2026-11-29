# Implementation details

This document complements [architecture.md](architecture.md) (what each block computes)
with how the blocks are built: number formats, registers and operators, synthesis results,
interface timing, the HLS structure, the software models and the experiment pipeline.
Every number below comes from a file in the repository; the source is named with it.

1. [Number formats along the datapath](#1-number-formats-along-the-datapath)
2. [Registers and operators per module](#2-registers-and-operators-per-module)
3. [Synthesis for Xilinx 7-series (Yosys)](#3-synthesis-for-xilinx-7-series-yosys)
4. [Interface protocol and measured timing](#4-interface-protocol-and-measured-timing)
5. [HLS implementation](#5-hls-implementation)
6. [Software models](#6-software-models)
7. [Experiment pipeline for the photo study](#7-experiment-pipeline-for-the-photo-study)
8. [Design artifacts](#8-design-artifacts)

---

## 1. Number formats along the datapath

The processor is integer-only. With RF = 2 guard bits and CF = 13 constant fraction bits
(`dct2d_top.v` parameters), every word carries a known scale relative to the orthonormal
DCT of the level-shifted pixels:

| signal | RTL name | width | value |
|---|---|---|---|
| pixel | `in_row[8k +: 8]` | 8, unsigned | p, 0 … 255 |
| row-engine input | `row_x` | 10, two's complement | 4 (p − 128): MSB inverted, two zero LSBs, no adder |
| row-engine nodes | `a*`, `b*`, `s*`, `d*` | 13 | Loeffler intermediate values × 4 |
| row-engine products | `p_o3k` … `p_r5` | 28 (WD + WC) | node × 15-bit constant (CF = 13) |
| rounded rotation outputs | `b4` … `b7`, `y2`, `y6`, `o3`, `o5` | 13 | `(Σ products + 2^12) >>> 13`, one rounding per output |
| row spectrum | `row_y`, `tsc_y` | 13 | 4 √8 · X<sub>r</sub>, −4096 … 4064 (X<sub>r</sub>: orthonormal row DCT) |
| SAD | `sad_a`, `sad_b` | 17, unsigned | Σ<sub>k</sub> \|ΔY<sub>k</sub>\| |
| threshold | `TINT[m]` | 10, unsigned | 0, 23, 46, …, 346 for m = 0 … 15 |
| transpose words | `mem[0:63]` | 13 | row spectra after replacement |
| column-engine nodes | — | 16 | 4 · 8 · F at the output, −32768 … 32640 |
| column-engine products | — | 31 | node × constant |
| coefficient | `out_coef[12v +: 12]` | 12, two's complement | F = (Z + 16) >>> 5, −1024 … 1020 |

The widths are the worst-case ranges of every node for 8-bit pixels
(`python/loeffler2d/fixed_point.py::engine_ranges`), so no node can overflow for any input.

## 2. Registers and operators per module

Word-level statistics before technology mapping
([`artifacts/synthesis/inventory.txt`](../artifacts/synthesis/inventory.txt), Yosys
`proc; opt; wreduce; memory -nomap; stat -width`):

| module | multipliers | adders / subtractors | other operators | register bits |
|---|---|---|---|---|
| row engine (`loeffler_dct8`, WI 10, WD 13) | 11 (22–26 bit) | 29 of the flow graph + 8 rounding adds | — | 945 |
| column engine (`loeffler_dct8`, WI 13, WD 16) | 11 (25–29 bit) | 29 + 8 rounding adds | — | 1 201 |
| TSC unit | 1 (7-bit table index) | 16 subtractors, 14 adders (two 7-adder trees), 2 small adders (threshold step, pair count) | 16 negations + 16 muxes (absolute values), one 17-bit comparator, threshold table | 263 |
| transpose buffer | — | — | 64 × 13-bit memory, 8 × 13-bit orientation muxes | 834 |
| controller | — | 2 counters | mask and FSM logic | 26 |
| top level | — | 8 rounding adds (normalisation) | 8 zone comparators | 110 (output registers) |

* **Engines.** The eight extra adders are the `+2^12` rounding constants of the six
  rotation outputs and the two √2 outputs; Yosys keeps them as separate adders. Of the
  register bits, 7 are the `valid` pipe and 7 × TAGW the side band (21 bits in the row
  engine, 91 in the column engine); the data registers have no enable or reset, so the
  pipeline runs every clock and `valid` marks the meaningful words. Technology mapping
  turns these bits into flip-flops, SRL16E shift registers for the multi-cycle delays and
  DSP48E1 slices (section 3).
* **TSC unit.** The RTL holds four 104-bit words (`prev_raw`, `y_a`, `ref_y`, `out_y`).
  Synthesis merges `prev_raw` with `y_a` (both load the incoming spectrum) and `out_y`
  with `ref_y` (both load "kept or incoming spectrum" under the same decision), leaving
  two 104-bit registers. The two SAD paths are the 16 subtractors, the 16 absolute values
  and the 14 adders.
* **Transpose buffer.** One 64 × 13-bit memory written eight words at a time (a row) and
  read eight words at a time (a column), in one of two orientations.

## 3. Synthesis for Xilinx 7-series (Yosys)

`scripts/make_artifacts.sh` runs Yosys 0.52 `synth_xilinx -family xc7 -top dct2d_top`
with the hierarchy kept ([`artifacts/synthesis/stat_xc7.txt`](../artifacts/synthesis/stat_xc7.txt);
table by `python3 python/scripts/synth_report.py`):

| module | LUT | FF | SRL | CARRY4 | DSP48E1 | MUXF7/8 | INV |
|---|---|---|---|---|---|---|---|
| row engine | 556 | 299 | 55 | 120 | 11 | 0 | 0 |
| column engine | 646 | 341 | 77 | 136 | 11 | 0 | 0 |
| TSC unit | 819 | 263 | 0 | 142 | 0 | 98 | 224 |
| transpose buffer | 2193 | 834 | 0 | 0 | 0 | 470 | 7 |
| controller | 15 | 24 | 0 | 3 | 0 | 3 | 5 |
| top level | 19 | 110 | 0 | 38 | 0 | 3 | 19 |
| **total** | **4248** | **1871** | **132** | **439** | **22** | **574** | **255** |

Plus 88 IBUF, 110 OBUF and 1 BUFG for an unconstrained top level.

![Resources per module](figures/resources_xc7.png)

* **Every multiplier maps to a DSP48E1**: 11 per engine, 22 in total. The side band and
  the delayed odd inputs become SRL16E shift registers.
* **The transpose buffer takes 52 % of the LUTs and 45 % of the flip-flops.** A row write
  touches eight words and a column read eight words in the same clock, in either
  orientation, so the 64 words cannot sit in LUT RAM: they are 832 flip-flops with a 16:1
  read multiplexer per output bit (eight columns × two orientations) and an
  orientation-dependent write path into every cell. These multiplexers are its 2 193 LUTs
  and 470 MUXF7/F8 cells. The in-place scheme needs half the storage of a ping-pong pair
  and lets the read FSM run independently of the input. A shift-register transpose, which
  moves the block one column per clock instead of addressing it, needs only a 2:1
  multiplexer per cell; it reads a column only when a row is written, so idle input
  cycles would also pause the output and the last block has to be flushed.
* **The TSC unit takes 19 % of the LUTs**, mostly the two SAD datapaths that let it decide
  one row per clock.
* **Comparison with the paper.** The paper reports 1 190 LUTs and 1 304 flip-flops for its
  VHDL design with Vivado 2018.2. The counts above are for this Verilog with Yosys, whose
  packing and DSP absorption differ from Vivado's; `vivado -mode batch -source
  rtl/synth/synth_artix7.tcl` gives the Vivado figures of this RTL (utilisation, timing at
  207 MHz, power) in `build/vivado/`.

Yosys schematics of every module (word level, before mapping) are in
[`artifacts/schematics/`](../artifacts/schematics/): [`dct2d_top.svg`](../artifacts/schematics/dct2d_top.svg)
shows the five submodule instances and the glue logic (level shift, normalisation, zone
masks, output registers), [`dct2d_controller.svg`](../artifacts/schematics/dct2d_controller.svg)
the row counter, mask accumulator and read FSM.

## 4. Interface protocol and measured timing

* **Input.** `in_valid` qualifies `in_row`; the rows of a block arrive in order 0 … 7, and
  any number of idle cycles may separate two rows (checked by the `GAPS=1` runs).
* **Output.** A completed block leaves as eight consecutive columns: `out_valid` stays high
  for 8 clocks per block, `out_col` counts 0 … 7, `out_last` marks column 7 and carries the
  block's `out_replaced` and `out_approx`. There is no back-pressure: the consumer takes
  one column per clock while `out_valid` is high.
* **Latency.** 7 clocks per engine, 2 in the TSC unit, 1 in the buffer write and 1 output
  register: column 0 of a block leaves 18 clocks after its row 7 is sampled and 25 clocks
  after its row 0.
* **Frame time.** A frame of N blocks fed without gaps takes **8 N + 25 clocks** from the
  first row in to the last column out. The full-photo regression measured this in all 128
  RTL runs (64 photos and sizes × 2 modes, 30 976 blocks in the largest run;
  [`results/image_regression.md`](../results/image_regression.md)). At the 207 MHz of the
  paper this is 1.656 Gpixel/s in steady state, e.g. 799 frames/s for 1920 × 1080 and
  200 frames/s for 3840 × 2160 ([`figures/throughput.png`](figures/throughput.png)).
* **Reset.** `rst` is synchronous and active high. It clears the `valid` pipes, the TSC
  state, the controller and the buffer orientation; data registers are not reset.
* **Configuration.** The `cfg_*` inputs are read every row (threshold, trigger) and every
  output column (`cfg_zone`); hold them constant within a frame.

The VCD of the `tsc` test-bench run is in
[`artifacts/waveforms/`](../artifacts/waveforms/) with a GTKWave save file that groups the
signals by block:

```bash
gtkwave artifacts/waveforms/tb_dct2d_top_tsc.vcd.gz artifacts/waveforms/dct2d_top.gtkw
```

## 5. HLS implementation

`hls/dct2d_loeffler.cpp` describes one 8 × 8 block per call of
`dct2d_modified_loeffler(in, out, cfg, status)`:

| element | implementation |
|---|---|
| interface | `in[8][8]` and `out[8][8]` as `ap_memory`; `in` partitioned along dimension 2 (a row of 8 pixels per access), `out` along dimension 1 (a column of 8 coefficients per access) |
| dataflow | `#pragma HLS DATAFLOW` between `row_pass` and `col_pass`; the 8 × 8 array `rows` between them is fully partitioned (registers) |
| `ROW_LOOP` | 8 iterations, `PIPELINE II=1`: level shift, inlined `dct8_loeffler<row_t>`, TSC decision, write of the (replaced) row |
| `COL_LOOP` | 8 iterations, `PIPELINE II=1`: inlined `dct8_loeffler<col_t>`, normalisation `(z + 16) >> 5`, triangular zone |
| types | `ap_int<13>` row words, `ap_int<16>` column words, `ap_int<12>` coefficients, `ap_int<33>` products and fused sums, `ap_uint<17>` SAD |
| constants | the RTL's 15-bit rotation constants and threshold table |

* The TSC state (`ref[8]`, threshold index, mask, similar-pair count) is carried from one
  `ROW_LOOP` iteration to the next. The recurrence SAD → compare → select → `ref` has
  distance 1; the RTL shortens it with the dual SAD, while in HLS the scheduler must close
  it within one initiation interval at the requested clock. The csynth report
  (`build/hls_dct2d/artix7/syn/report/`) gives the achieved II and latency.
* Without the Xilinx headers the same source compiles with `int32_t` / `int64_t` types.
  No value exceeds its `ap_int` width, so both builds produce identical integers; the
  g++ build passes the golden vectors and all 64 photo sets in both modes.
* `hls/run_hls.tcl` runs `csim_design` on `vectors/`, `csynth_design`, and with
  `DCT_COSIM=1` / `DCT_EXPORT=1` co-simulation and IP export; `DCT_PART` and `DCT_CLK_NS`
  select the part (default `xc7a100tcsg324-1`) and the clock (default 5 ns).

## 6. Software models

| Python (`python/loeffler2d/`) | MATLAB (`matlab/`) | content |
|---|---|---|
| `constants.py` | `ldct_constants.m` | rotation constants, quantised to CF bits |
| `loeffler.py` | `loeffler_dct8.m` | floating-point Loeffler flow graph (scale √8) |
| `fixed_point.py` | `loeffler_dct8_fixed.m` | bit-accurate engine, row and column passes, word-length analysis |
| `tsc.py` | `tsc_unit.m`, `threshold_table.m`, `triangle_mask.m` | TSC decisions, stage 2, zone |
| `processor.py` | `dct2d_modified_loeffler.m`, `dct2d_image.m` | 2-D processor on blocks and images |
| `reference.py` | `dct_matrix8.m`, `idct2d_image.m`, `psnr_u8.m` | orthonormal DCT, inverse, blocks, PSNR |
| `codec.py` | `jpeg_qtable.m` | JPEG-style quantisation loop |
| `opcount.py` | — | operation counting on the Loeffler graph |
| `photos.py`, `images.py` | — | photo set, size pyramid, synthetic scenes, vector blocks |
| `vectors.py` | `read_vectors.m`, `check_vector_dir.m` | golden-vector files |

Both models are bit-exact with the RTL: the Python model generates the vectors, and the
MATLAB model passes `vectors/` and the 16 photo sets at 1/8 size.

## 7. Experiment pipeline for the photo study

1. **Photos** (`photos.py`): 16 photos shipped with scikit-image and scikit-learn
   ([sources and licences](image_sources.md)). Colour photos become 8-bit luma with the
   BT.601 weights (0.299, 0.587, 0.114), rounded half up.
2. **Crop**: centred, to a multiple of 64 pixels in both directions, so that every size
   of the pyramid is a multiple of 8.
3. **Size pyramid**: the mean of every k × k square (k = 2, 4, 8), rounded half up. All
   sizes show the same scene; nothing is upsampled. Sizes range from 48 × 32 to
   1408 × 1408 (24 to 30 976 blocks).
4. **Model runs** (`size_study.py`): the exact transform and TSC with t0 = 0.001 and 0.003
   on every image; PSNR of the inverse transform of unquantised coefficients; PSNR after
   quantisation with the standard luminance table scaled to quality 50 and 75 (IJG
   scaling) and a floating-point inverse; column-pass operations from `opcount.py`.
5. **Hardware runs** (`gen_image_vectors.py`, `image_regression.py`): golden vectors of
   every image in both modes, then the Verilog test bench (Icarus Verilog, cycle counts),
   the HLS C++ (g++) and, at 1/8 size, the MATLAB model.

Outputs: [`results/size_study.md`](../results/size_study.md) and `.csv`,
[`results/image_regression.md`](../results/image_regression.md) and
[`results/rtl_cycles.csv`](../results/rtl_cycles.csv).

## 8. Design artifacts

[`artifacts/`](../artifacts/) holds the outputs of the design flow that are useful without
the tools: synthesis statistics, schematics and the test-bench waveform. Every push also
produces them as downloadable workflow artifacts (`design-artifacts`, `photo-regression`),
together with the mapped netlists (JSON and Verilog) and every simulation log; see
[artifacts/README.md](../artifacts/README.md).
