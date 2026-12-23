# Implementation details

[architecture.md](architecture.md) says what every block does. This page says how the blocks are built: number
formats, operators and registers, synthesis results, timing, switching activity, the HLS code, the software models
and the experiments. Every number comes from a file in the repository, named next to it.

1. [Number formats](#1-number-formats)
2. [Operators and registers](#2-operators-and-registers)
3. [Synthesis](#3-synthesis)
4. [Timing](#4-timing)
5. [Switching activity](#5-switching-activity)
6. [HLS code](#6-hls-code)
7. [Software models](#7-software-models)
8. [Experiments with photos](#8-experiments-with-photos)
9. [Design artifacts](#9-design-artifacts)

---

## 1 Number formats

### Processor of the paper

| signal | RTL name | bits | value |
|---|---|---|---|
| pixel | `px_data` | 8, unsigned | p, 0 … 255 |
| engine input, row pass | `x`, `px_word` | 12 | (p − 128) · 16: inverted MSB and four zero bits, no adder |
| scaled words | `s1_*` … `s4_*` | 12, 11 significant | half of the word in front of the SSU |
| nodes of the flow graph | `a*`, `b*`, `d*`, `s47`, `s56`, `s23` | 12 | sum or difference of two scaled words |
| constants | `E_*`, `O3_*`, `O1_*`, `R2` | 12 | c · 2¹⁰, largest 1892 |
| products and rotation sums | `p3*`, `p1*`, `pe*`, `pr*` | 22 | constant × 12-bit word |
| rotation outputs | `b4 … b7`, `y2`, `y6`, `y3`, `y5` | 12 | (sum + 2⁹) >>> 10, rounded once |
| row spectrum, register bank | `y`, `kept`, `bank` | 12 | 16/√8 · X(k) |
| difference for the TSC unit | `low_q`, `big_q` | 5 + 1 per coefficient | magnitude below 32, or a flag |
| threshold index, limit | `thr`, `limit` | 4, 5 | m, TI[m] = 0, 2, 3, 5, 6, 8, 9, 11, 12, 13, 15, 16, 18, 19, 21, 22 |
| coefficient | `coef_data` | 12 | 2 · F[v][u] |

Every node fits its word for every input. The butterflies are proven with a SAT solver
([`formal/ssu_props.vh`](../formal/ssu_props.vh)); the rotations are checked for both operands over their whole range
in [`test_core_model.py`](../python/tests/test_core_model.py).

### Row-parallel variant

| signal | RTL name | bits | value |
|---|---|---|---|
| row-engine input | `row_x` | 10 | (p − 128) · 4 |
| row-engine data, row spectrum | `row_y`, `tsc_y`, `mem` | 13 | 4 · √8 · X(k) |
| column-engine data | `col_z` | 16 | 32 · F at the output |
| constants, products | | 15; 28 and 31 | c · 2¹³ |
| limit | `limit` | 6 | TI[m] = 0, 3, 6, 9, 12, 15, 18, 21, 24, 26, 29, 32, 35, 38, 41, 44 |
| coefficient | `out_coef` | 12 | F = (Z + 16) >>> 5 |

## 2 Operators and registers

Before technology mapping ([`artifacts/synthesis/core_inventory.txt`](../artifacts/synthesis/core_inventory.txt)):

| processor of the paper | multipliers | adders, subtractors | comparators | register bits |
|---|---|---|---|---|
| DCT engine | 11 | 29 of the flow graph, 8 for rounding | | 661 |
| TSC unit | | 8 subtractors, 8 negations | 8 of 5 bits, 1 of the threshold set | 59 |
| register bank | | line + 1 | | 30, and 64 × 12 bit distributed RAM |
| controller | | 2 counters of 3 bits | | 20 |
| top level | | pixel counter | | 206 |

Where the register bits are:

| bits | registers |
|---|---|
| 96 | `x`: input register of slot A |
| 661 | engine: words between the stages 434, products 220, valid bits 7 |
| 96 | `kept`: last stored row, output register of the column pass |
| 59 | TSC unit: differences 48, limit 5, threshold index 4, result of the first six comparisons 1, flag of the second stage 1 |
| 30 | address generator: line of every row 24, current line 3, line of the next read 3 |
| 20 | controller: state code 5, kind and index of the vectors in the slots 15 |
| 14 | pixel counter for skipped rows 5, block status 9 |

The register bank itself takes four RAM64M cells. A similar row writes nothing into it.

## 3 Synthesis

`bash scripts/make_artifacts.sh` runs Yosys for the Xilinx 7 series. The full tables per module are in
[results/synthesis.md](../results/synthesis.md).

| design | LUT cells | estimated logic cells | FF | DSP48E1 |
|---|---|---|---|---|
| processor of the paper, multipliers in LUTs | 1804 | 1368 | 964 | 0 |
| the same with AXI4-Stream ports | 1851 | 1390 | 1040 | 0 |
| processor of the paper, multipliers in DSP slices | 825 | 505 | 654 | 11 |
| row-parallel variant, multipliers in DSP slices | 3845 | 2583 | 1943 | 22 |
| *paper, Vivado 2018.2 on Artix-7* | *1190* | | *1304* | |

![Cells per module](figures/resources.png)

* The engine holds 78 % of the LUT cells of the paper's processor; 988 of them are the eleven constant multipliers,
  as the version with DSP slices shows. The TSC unit adds 12 %.
* The control is small: 19 LUTs and 20 flip-flops for the 24-state controller, 34 LUTs for the address generator.
* In the row-parallel variant the transpose buffer dominates. It writes a row and reads a column of eight words in
  every clock, in either orientation, so its 832 bits are flip-flops behind 16:1 multiplexers.

Yosys and Vivado count differently, so the rows of the table are for comparing the designs with each other. The flow
of the paper for this RTL:

```bash
vivado -mode batch -source rtl/synth/synth_artix7.tcl            # processor of the paper, logic only
DCT_IO=1 vivado -mode batch -source rtl/synth/synth_artix7.tcl   # with I/O buffers, as in the power figures of the paper
DCT_TOP=dct2d_top DCT_DSP=1 vivado -mode batch -source rtl/synth/synth_artix7.tcl
```

The constraint is 5 ns as in the paper. Reports for utilisation, timing and power go to `build/vivado/`.

## 4 Timing

**Clocks.** Measured in the simulation of the RTL for 64 photos
([results/image_regression.md](../results/image_regression.md)):

| | processor of the paper | row-parallel variant |
|---|---|---|
| block | 128 clocks, 104 with rows 4 … 7 skipped | 8 clocks |
| N blocks without stalls, first input to last output | 128·N − 24·N<sub>skipped</sub> + 16 | 8·N + 25 |
| first coefficient after the first pixel or row | 80 clocks, 56 when skipped | 25 clocks |
| 1920 × 1080 at 207 MHz | 50 frames per second | 799 frames per second |

![Frame rate](figures/throughput.png)

**Long paths.** The decision of the TSC unit has to steer the kept register, the controller and the address generator in
one clock. Four details keep this path short:

* the comparison follows the flow graph: X(3) and X(5) are complete one clock after the other six outputs, so six comparisons are
  finished and registered before the clock of the decision, which has to do only two;
* the differences are registered with five bits and a flag instead of twelve bits per coefficient;
* the limit TI[m] is registered, because the threshold is set eight clocks before it is used;
* the kept register, the controller and the address generator use the decision directly, none of them waits for another.

Every arithmetic stage holds one 12-bit addition behind an OR gate, one constant multiplication, or one 22-bit addition of
three operands. On the 7 series the longest path takes 2.4 ns of logic, without routing: a constant multiplier
([timing report](../artifacts/synthesis/core_lut_timing.txt)). Placed and routed with open tools for a Lattice ECP5, a 40 nm device:

| design | clock, three seeds | longest path after routing |
|---|---|---|
| processor of the paper, multipliers in LUTs | 140 … 147 MHz | constant multiplier of rotation C1; with one seed the TSC decision to the kept register |
| processor of the paper, multipliers in DSP blocks | 134 … 155 MHz | TSC decision to the address generator or the kept register |
| row-parallel variant, multipliers in DSP blocks | 103 … 116 MHz | read multiplexer of the transpose buffer and first adder of the column engine |

**Stalls.** `ce` stops every register of the core when a pixel is missing or the sink is busy. The skipped pixels are
the exception: they are taken while the column pass runs.

## 5 Switching activity

`python3 python/scripts/switching_activity.py` counts, clock by clock, the register bits that toggle in the simulated
core for 128 × 128 crops of six photos ([results/switching_activity.md](../results/switching_activity.md)):

| photo | similar rows | toggles per block, TSC off → on | change | words written to the bank |
|---|---|---|---|---|
| moon | 60 % | 5853 → 5479 | −6.4 % | 30 of 64 |
| retina | 39 % | 6080 → 5664 | −6.8 % | 42 |
| rocket | 44 % | 6262 → 5739 | −8.4 % | 39 |
| camera | 11 % | 6841 → 6684 | −2.3 % | 58 |
| coffee | 9 % | 6980 → 6897 | −1.2 % | 59 |
| gravel | 0 % | 7257 → 7257 | 0.0 % | 64 |

*Moon* contains every pixel row twice. Two thirds of the toggles are in the engine, which has to transform a row before the TSC unit can compare it. The
savings are the words that are not written, equal samples in the column pass, and the rows of skipped blocks that
are not transformed at all.

![Savings](figures/tsc_savings.png)

## 6 HLS code

[`hls/dct2d_core.cpp`](../hls/dct2d_core.cpp) follows the RTL. One call processes one block:

| element | implementation |
|---|---|
| interface | AXI4-Stream for pixels and coefficients, settings and block status as arguments |
| `GROUP` loop | one iteration per group of eight clocks, with the slots A, B, C of the controller |
| `transfer()` | slots A and C: eight samples in, eight words out, `PIPELINE II=1` |
| `compute()` | slot B: engine and comparison, one instance (`ALLOCATION limit=1`) |
| register bank | `bank[64]` in LUT RAM, `line_of[8]` as address generator |
| types | `ap_int<12>` words, `ap_int<22>` products |

[`hls/dct2d_row_parallel.cpp`](../hls/dct2d_row_parallel.cpp) is a `DATAFLOW` region of a row pass and a column pass,
each a loop with `II = 1`.

Without the Vitis headers the same source compiles with 64-bit integers. `-DDCT_CHECK_WIDTHS` replaces them with a
class that stops at the first value outside the declared width; the smoke test runs both builds.

```bash
vitis_hls -f hls/run_hls.tcl                               # dct2d_core: C simulation and synthesis
DCT_TOP=dct2d_row_parallel vitis_hls -f hls/run_hls.tcl
DCT_COSIM=1 vitis_hls -f hls/run_hls.tcl                   # with C/RTL co-simulation
make hls-csim                                              # C simulation with g++
```

## 7 Software models

| Python, `python/loeffler2d/` | MATLAB, `matlab/` | content |
|---|---|---|
| `core_model.py` | `core_dct8.m`, `ssu.m` | 12-bit engine with safe scaling; schedule and state codes of the controller |
| `row_parallel.py`, `fixed_point.py` | `loeffler_dct8_fixed.m` | engine with growing words, word-length analysis |
| `tsc.py` | `tsc_unit.m`, `threshold_table.m` | decisions, thresholds, register lines |
| `processor.py` | `dct2d_modified_loeffler.m`, `dct2d_image.m` | 2-D processor for blocks and images |
| `loeffler.py`, `constants.py`, `reference.py` | `loeffler_dct8.m`, `ldct_constants.m`, `dct_matrix8.m` | floating-point flow graph, constants, orthonormal DCT |
| `algorithms.py`, `opcount.py` | | algorithms of Table I with counted operations; operations and writes per block |
| `paper.py` | | Table I, power budget and settings of the paper |
| `codec.py` | `jpeg_qtable.m`, `psnr_u8.m` | JPEG-style quantisation, PSNR |
| `vectors.py` | `read_vectors.m`, `check_vector_dir.m` | golden vectors |
| `__main__.py` | `demo_modified_loeffler.m` | one photo: decisions, PSNR, clocks, test vectors |
| `photos.py`, `images.py` | | photo set, size pyramid, directed blocks |

[`docs/demo/dct2d_core.js`](demo/dct2d_core.js) is the 12-bit processor in JavaScript for the [browser demo](index.html).

Both processors have the same interface:

```python
from loeffler2d import CoreProcessor, RowParallelProcessor, TSCConfig, EXACT

coefs, blocks = CoreProcessor(TSCConfig()).forward(image_u8)     # coefs in units of the orthonormal DCT
blocks.similar, blocks.skipped                                    # decisions per block
CoreProcessor(EXACT).transform_blocks(b).words                    # output words of the RTL, TSC off
```

## 8 Experiments with photos

1. **Photos.** 16 photos from scikit-image and scikit-learn ([sources and licences](image_sources.md)), converted to
   8-bit luma with the BT.601 weights.
2. **Sizes.** Every photo is cropped to a multiple of 64 pixels and averaged over 2 × 2, 4 × 4 and 8 × 8 pixels: 64
   images from 48 × 32 to 1408 × 1408, 123 505 blocks. Nothing is upsampled.
3. **Quality.** The coefficients are quantised with the luminance table of JPEG at quality 50 and 75 and transformed
   back in floating point. The loss of the TSC unit is the PSNR with the unit on minus the PSNR with the unit off.
4. **Hardware.** The same 64 images run through the RTL, the HLS code and, at 1/8 size, the MATLAB model.

![Photo set](figures/photo_set.png)

| script | output |
|---|---|
| `size_study.py` | [results/size_study.md](../results/size_study.md), `.csv` |
| `paper_claims.py` | [results/paper_claims.md](../results/paper_claims.md) |
| `switching_activity.py` | [results/switching_activity.md](../results/switching_activity.md), `.csv` |
| `image_regression.py` | [results/image_regression.md](../results/image_regression.md), [`rtl_clocks.csv`](../results/rtl_clocks.csv) |
| `synth_report.py` | [results/synthesis.md](../results/synthesis.md) |
| `make_figures.py` | [figures](figures) |

## 9 Design artifacts

[`artifacts/`](../artifacts) holds the outputs of the tools: synthesis reports, schematics of all modules and the waveforms
of both designs with GTKWave layouts. Every push builds them again and attaches them to the workflow run, together with
the mapped netlists and all logs.
