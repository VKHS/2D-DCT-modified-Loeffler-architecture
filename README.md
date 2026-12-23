# 2-D DCT processor based on a modified Loeffler architecture

[![verification](https://github.com/VKHS/2D-DCT-modified-Loeffler-architecture/actions/workflows/ci.yml/badge.svg)](https://github.com/VKHS/2D-DCT-modified-Loeffler-architecture/actions/workflows/ci.yml)
[![DOI](https://img.shields.io/badge/DOI-10.1109%2FIranianCEE.2019.8786608-blue)](https://doi.org/10.1109/IranianCEE.2019.8786608)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/VKHS/2D-DCT-modified-Loeffler-architecture/blob/main/notebooks/dct2d_colab.ipynb)
[![Open in GitHub Codespaces](https://img.shields.io/badge/Codespaces-open-24292f?logo=github)](https://codespaces.new/VKHS/2D-DCT-modified-Loeffler-architecture)

An 8×8 2-D DCT core for FPGAs, the transform of JPEG and of many video codecs, in **Verilog, Vitis HLS, Python and MATLAB**. All four
give the same output words, bit by bit. One engine with 11 multiplications and 29 additions computes rows and columns in 12-bit words; a
comparison unit stores similar rows only once and ends uniform blocks early.

![The processor at work on a photo](docs/figures/processor.gif)

| try it | use it | understand it |
|---|---|---|
| [**Colab notebook**](https://colab.research.google.com/github/VKHS/2D-DCT-modified-Loeffler-architecture/blob/main/notebooks/dct2d_colab.ipynb): your photo through the Verilog, nothing to install | [**AXI4-Stream core**](#verilog) for a DMA engine, also as [FuseSoC package](dct2d_loeffler.core) | [**How it works**](#how-the-processor-works), with a diagram of every block |
| [**Interactive demo**](#interactive-demo): move the thresholds, look into every 8×8 block | [**HLS code**](#vitis-hls) for Vitis | [**From the paper to the code**](docs/paper_mapping.md), statement by statement |
| [**Codespace**](https://codespaces.new/VKHS/2D-DCT-modified-Loeffler-architecture): all tools installed | [**Python package**](#python) and [**MATLAB model**](#matlab--octave), bit-accurate | [**Verification**](docs/verification.md): proofs, 656 inserted errors, 64 photos |

The code belongs to the paper

> **A. K. Sadaghiani and M. Ghanbari, "An Optimized Hardware Design for high speed 2D-DCT processor based on
> modified Loeffler architecture,"** *2019 27th Iranian Conference on Electrical Engineering (ICEE)*, Yazd, Iran,
> 2019, pp. 1476–1480. doi: [10.1109/IranianCEE.2019.8786608](https://doi.org/10.1109/IranianCEE.2019.8786608) ·
> [IEEE Xplore](https://ieeexplore.ieee.org/document/8786608) ·
> [full text](https://www.researchgate.net/publication/334991904_An_Optimized_Hardware_Design_for_high_speed_2D-DCT_processor_based_on_modified_Loeffler_architecture)

![Processor of the paper](docs/figures/core_architecture.png)

| | |
|---|---|
| **transform** | orthonormal 8×8 2-D DCT, rows then columns, on one modified Loeffler engine with 11 multiplications and 29 additions |
| **words** | 12 bits everywhere; a safe scaling unit in front of every stage rules out overflow |
| **operation reduction** | the TSC unit compares the DCT of consecutive rows: a similar row is not stored, and when the first four rows are similar the other four are not computed |
| **control** | 24 states; one pixel in and one coefficient out per clock; 128 clocks per block, 104 for a skipped one |
| **FPGA result of the paper** | Artix-7, Vivado 2018.2: 1190 LUTs, 1304 flip-flops, 207 MHz, 474 mW |
| **second architecture** | [row-parallel variant](#row-parallel-variant): two engines, one block every 8 clocks |

## Quick start

```bash
git clone https://github.com/VKHS/2D-DCT-modified-Loeffler-architecture.git
cd 2D-DCT-modified-Loeffler-architecture
python3 -m pip install -r python/requirements.txt
bash scripts/smoke_test.sh
```

The smoke test runs the unit tests (pytest), the HLS code (g++), the Verilog (Icarus Verilog) and the MATLAB model
(Octave) against the golden vectors. A tool that is not installed is skipped.

Your own photo, first through the model, then through the Verilog:

```bash
python3 -m pip install .                                        # command-line tool
loeffler2d photo.jpg --map decisions.png --vectors build/photo  # decisions, PSNR, clocks
iverilog -g2005 -o build/tb_core.vvp rtl/tb/tb_core.v rtl/tb/core_monitor.v -f rtl/core/files.f
vvp -n build/tb_core.vvp +vec=build/photo                       # compares every coefficient
```

### Interactive demo

Open [`docs/index.html`](docs/index.html) of the clone in a browser. The page runs the 12-bit data path in JavaScript, with the same
words as the Verilog: load a photo, move the thresholds, click a block and follow its rows through the comparison unit.

[![Interactive demo](docs/figures/demo.jpg)](docs/index.html)

## Contents

| folder | content |
|---|---|
| [`rtl/core`](rtl/core) | Verilog of the paper's processor: engine, safe scaling, TSC unit, register bank, controller |
| [`rtl/axi`](rtl/axi) | the same processor with AXI4-Stream ports |
| [`rtl/row_parallel`](rtl/row_parallel) | Verilog of the row-parallel variant |
| [`rtl/tb`](rtl/tb), [`rtl/synth`](rtl/synth) | self-checking test benches; Vivado script and constraint |
| [`hls`](hls) | Vitis HLS C++ of both designs, C test bench, Tcl flow |
| [`python`](python) | models, command-line tool, 87 unit tests, experiments, figure generators |
| [`matlab`](matlab) | MATLAB / Octave model, self-test, demo |
| [`notebooks`](notebooks) | Colab notebook |
| [`vectors`](vectors) | golden vectors used by all test benches |
| [`formal`](formal) | properties of the control logic, proven with Yosys |
| [`results`](results) | reports and tables of all experiments |
| [`artifacts`](artifacts) | synthesis reports, schematics, waveforms |
| [`docs`](docs) | [from the paper to the code](docs/paper_mapping.md) · [architecture](docs/architecture.md) · [implementation](docs/implementation.md) · [verification](docs/verification.md) · [photo sources](docs/image_sources.md) |

---

## Using the code

### Verilog

```verilog
dct2d_axis dct (
    .aclk(aclk),              .aresetn(aresetn),
    .cfg_tsc_en(1'b1),        .cfg_skip_en(1'b1),       // both 0: exact DCT
    .cfg_t0(4'd5), .cfg_step(4'd1), .cfg_tmax(4'd10),   // 0.005, 0.001, 0.010 as in the paper
    .s_axis_tdata(px),        .s_axis_tlast(px_last),   // pixels, 64 per block
    .s_axis_tvalid(px_valid), .s_axis_tready(px_ready),
    .m_axis_tdata(coef),      .m_axis_tlast(c_last),    // coefficients, 16 bit
    .m_axis_tuser({v, u}),                              // their vertical and horizontal frequency
    .m_axis_tvalid(c_valid),  .m_axis_tready(c_ready)
);
```

The files are listed in [`rtl/axi/files.f`](rtl/axi/files.f). A coefficient is 2·F[v][u], F the orthonormal 2-D DCT.
[Ports, order of the coefficients and timing](docs/architecture.md#8-axi4-stream-ports).
[`dct2d_core_top`](docs/architecture.md#7-interface-of-dct2d_core_top) is the processor with plain valid/ready ports.

```bash
bash scripts/run_rtl_sim.sh        # Icarus Verilog
bash scripts/run_xsim.sh           # Vivado simulator
fusesoc --cores-root . run --target=sim_axis vkhs:dsp:dct2d_loeffler
```

### Vitis HLS

```bash
make hls-csim                      # C simulation with g++
vitis_hls -f hls/run_hls.tcl       # C simulation and synthesis; DCT_COSIM=1 adds co-simulation
```

### Python

```bash
pip install git+https://github.com/VKHS/2D-DCT-modified-Loeffler-architecture
```

```python
from loeffler2d import CoreProcessor, TSCConfig, EXACT

proc = CoreProcessor(TSCConfig())                     # 0.005, step 0.001, maximum 0.010
coefs, blocks = proc.forward(image_u8)                # blockwise 2-D DCT
image = proc.inverse(coefs, image_u8.shape)
print(blocks.similar.mean(), blocks.skipped.mean())   # decisions of the TSC unit

exact, _ = CoreProcessor(EXACT).forward(image_u8)     # TSC unit off
```

`RowParallelProcessor` has the same interface.

### MATLAB / Octave

```matlab
cd matlab
smoke_test_matlab                                             % golden vectors
[C, info] = dct2d_image(img, dct_config('core', 'tsc'));      % coefficients and decisions
demo_modified_loeffler                                        % figures and PSNR
```

---

## How the processor works

### One engine, two passes

A block passes the engine twice, first its rows, then its columns. Every row or column moves through three slots of
eight clocks: read, compute, write. The slots overlap, so a new vector starts every eight clocks.

![Schedule of a block](docs/figures/core_schedule.png)

### Modified Loeffler engine

Four stages compute an 8-point DCT with 11 multiplications and 29 additions. The even outputs are complete after stage 3, the
odd ones after stage 4, which gives the write order 0, 4, 2, 6, 7, 3, 5, 1. A safe scaling unit halves every
word in front of a stage: sums and differences then fit in 12 bits for every input, which is
[proven](formal/ssu_props.vh) for all operands. Every rotation takes three multiplications and is rounded once.

![DCT engine](docs/figures/core_engine.png)

### Threshold Set and Comparison

The unit compares the DCT of a row with the row stored last. If all eight coefficients differ by less than the threshold, the
row is similar. The threshold starts at 0.005 of the intensity range, rises by 0.001 after every row that is not similar, up to
0.010, and starts again in the next block.

![TSC unit](docs/figures/core_tsc.png)

* **First stage.** A similar row is not stored. The address generator gives it the register line of its predecessor.
* **Second stage.** If rows 1, 2 and 3 are similar, rows 4 to 7 are taken as similar as well and the column pass starts at once.

Four blocks of a photo show the decisions:

![Decisions for four blocks](docs/figures/tsc_trace.png)

### Register bank and controller

![Register bank](docs/figures/core_register_bank.png)

![Controller](docs/figures/core_controller.png)

The state code is a group of two bits and a counter of three. The group says what is written while the next eight samples are read:
nothing (`00`, start), a vector (`01`), or nothing because the row was similar (`10`).

The simulated RTL, around a block whose rows 1 to 3 are similar:

![Waveform](docs/figures/core_waveform.png)

[docs/architecture.md](docs/architecture.md) describes every module, register and port.
[docs/paper_mapping.md](docs/paper_mapping.md) links every statement of the paper to the code and lists the choices made
where the paper leaves room.

## Results

### Reported in the paper

![Results of the paper](docs/figures/paper_results.png)

The proposed design has the highest clock frequency of the ten designs in Table I and the lowest energy per clock: 474 mW at 207 MHz
are 2.29 nJ, 13 % below the next one. The I/O pins take 71 % of the dynamic power. The operation counts of the table are
confirmed by running the algorithms with counted operations ([results/paper_claims.md](results/paper_claims.md)).

### Quality

Loss of the TSC unit inside a JPEG-style codec, PSNR with the unit on minus PSNR with the unit off, for 16 photos at full size:

| | JPEG quality 50 | JPEG quality 75 | photos that lose less than 0.1 dB |
|---|---|---|---|
| both stages | −0.05 dB | −0.11 dB | 13 of 16 at quality 50, 11 at 75 |
| first stage only | −0.01 dB | −0.04 dB | 15 of 16 at quality 50, 14 at 75 |

![Quality of the TSC unit](docs/figures/tsc_quality.png)

* The paper states a loss below 0.1 dB. Among the ways to measure the difference of two rows that stay below it (a), the largest
  coefficient difference finds the most similar rows; it is the one implemented.
* Most of the loss comes from the second stage (b). It assumes that rows 4 to 7 look like the rows above them; an edge in the lower
  half of a uniform block is lost. `cfg_skip_en = 0` switches this stage off.
* Drawings and text have many such blocks. For [this picture](docs/social_preview.png) the second stage costs 13 dB at quality 75, the first
  stage 0.01 dB while it saves half of the writes to the register bank (`loeffler2d docs/social_preview.png`, then with `--no-skip`).
* The 12-bit data path itself costs 0.02 dB at quality 50 and 0.05 dB at quality 75 against a floating-point DCT
  ([accuracy](docs/figures/accuracy_12bit.png)).

![Image results](docs/figures/image_results.png)

![Rate and distortion](docs/figures/rate_distortion.png)

### Savings

On average 22 % of the rows are similar and the register bank is written 19 % less often; for *retina* it is 46 % and 40 % (b).
Counted in the RTL simulation, the registers toggle up to 8.4 % less (c). The engine has to transform a row before it can be
compared, so the saving is in the memory, in the column pass and in the skipped rows.

![Savings](docs/figures/tsc_savings.png)

### Image size

The 16 photos also run at 1/2, 1/4 and 1/8 of their size. An 8×8 block then covers more of the scene and its rows differ more:

| size | similar rows | skipped blocks | bank writes | loss at quality 50 / 75, both stages | first stage only |
|---|---|---|---|---|---|
| 1/1 | 21.6 % | 3.0 % | 81 % | −0.05 / −0.11 dB | −0.01 / −0.04 dB |
| 1/2 | 16.1 % | 2.4 % | 86 % | −0.05 / −0.11 dB | −0.01 / −0.03 dB |
| 1/4 | 11.4 % | 2.7 % | 90 % | −0.14 / −0.24 dB | −0.00 / −0.01 dB |
| 1/8 | 6.6 % | 1.2 % | 94 % | −0.14 / −0.21 dB | −0.00 / −0.00 dB |

![The same scenes at four sizes](docs/figures/size_pyramid.png)

![Metrics against image size](docs/figures/size_metrics.png)

The small versions of *retina* lose the most, up to 3.3 dB at quality 75: the border of the black surround falls into the lower half
of skipped blocks. At full size *moon* contains every pixel row twice, which explains its jump. All 64 images:
[results/size_study.md](results/size_study.md).

### Speed

At the 207 MHz of the paper the processor takes 103.5 million pixels per second, 50 frames of 1920 × 1080. The clocks are measured in the
simulation of the RTL for all 64 images.

![Frame rate](docs/figures/throughput.png)

## Row-parallel variant

![Row-parallel variant](docs/figures/row_parallel_architecture.png)

The same algorithm with a second engine and a transpose buffer takes a row of eight pixels and delivers a column of eight
coefficients in every clock.

| | processor of the paper | row-parallel variant |
|---|---|---|
| engines, multipliers | 1, 11 | 2, 22 |
| clocks per block | 128, or 104 | 8 |
| words | 12 bit, scaled | 13 and 16 bit, growing |
| RMS error of a coefficient | 0.53 | 0.29 |
| LUT cells / flip-flops / DSP slices (Yosys) | 825 / 654 / 11 | 3845 / 1943 / 22 |
| 1920 × 1080 at 207 MHz | 50 frames per second | 799 frames per second |

![Schedule of the row-parallel variant](docs/figures/row_parallel_schedule.png)

## Verification

| test | size |
|---|---|
| unit tests of the models | 87 |
| golden vectors through RTL, HLS, MATLAB and the browser demo | 10 sets; 37 RTL runs with stalls, dry streams and resets |
| random blocks, settings and stalls | 60 rounds, 24 000 blocks, both architectures |
| photos through RTL and HLS | 64 images, 123 505 blocks, four run types; clocks predicted exactly |
| formal proofs | 67 assertions; every proof fails when a bug is inserted |
| netlist after synthesis | 5 runs, same words, states and clocks |
| mutation test | 656 changes of the RTL: 580 detected, 76 without effect on the function, none undetected |

Everything runs in the [workflow](.github/workflows/ci.yml) for every pull request and every push to `main`.
[docs/verification.md](docs/verification.md) describes the tests and what each of them can find.

## Implementation and design artifacts

![Cells per module](docs/figures/resources.png)

Synthesis with Yosys for the Xilinx 7 series. The engine takes most of the logic; the TSC unit adds 12 %, the 24-state
controller 19 LUTs and 20 flip-flops. Vivado numbers for this RTL come from

```bash
vivado -mode batch -source rtl/synth/synth_artix7.tcl   # 5 ns constraint as in the paper
```

| artifact | location |
|---|---|
| cells, operators, registers and longest paths per module | [results/synthesis.md](results/synthesis.md), [`artifacts/synthesis`](artifacts/synthesis) |
| schematics of all modules | [`artifacts/schematics`](artifacts/schematics) |
| waveforms with GTKWave layouts | [`artifacts/waveforms`](artifacts/waveforms) |

[docs/implementation.md](docs/implementation.md) covers number formats, registers, timing, switching activity, the HLS code
and the experiments.

## Reproducing the results

| command | result |
|---|---|
| `make figures` | RTL simulation with waveforms, then every figure |
| `make sizes` | size study, [results/size_study.md](results/size_study.md) |
| `make claims` | statements of the paper, [results/paper_claims.md](results/paper_claims.md) |
| `make activity` | switching activity, [results/switching_activity.md](results/switching_activity.md) |
| `make photo-regression` | 64 images through all implementations, [results/image_regression.md](results/image_regression.md) |
| `make verify` | smoke test, random regression, proofs, netlist, mutation test |
| `make artifacts` | synthesis, schematics, waveforms in `build/artifacts` |

## Contributing

Questions, corrections and extensions are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) explains the set-up and lists ideas from an afternoon
to a thesis: zig-zag output, raster input, a PYNQ overlay, a JPEG encoder, a safer second stage. If the core is useful to you, a star helps
others to find it.

## Related designs

* [Memory-based DCT processor](https://github.com/VKHS/Low-power-hardware-efficient-memory-based-DCT-processor): 8-point and 8×8 DCT without
  multipliers, on a butterfly unit and a shared CORDIC unit
* [2-D DWT architectures](https://github.com/VKHS/2D-DWT-architectures-for-Image-decomposition): six schedules of the 5/3 wavelet transform,
  compared in storage and memory traffic

## Citation

```bibtex
@inproceedings{Sadaghiani2019DCT,
  author    = {Khalili Sadaghiani, AbdolVahab and Ghanbari, Mohammad},
  title     = {An Optimized Hardware Design for high speed {2D-DCT} processor based on modified {Loeffler} architecture},
  booktitle = {2019 27th Iranian Conference on Electrical Engineering (ICEE)},
  address   = {Yazd, Iran},
  pages     = {1476--1480},
  year      = {2019},
  doi       = {10.1109/IranianCEE.2019.8786608}
}
```

## License

[MIT](LICENSE)
