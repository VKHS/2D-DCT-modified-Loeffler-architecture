# From the paper to the code

Where every statement of the paper is implemented, how it is checked, and which choices the
implementation adds. The paper: A. K. Sadaghiani and M. Ghanbari, *An Optimized Hardware Design for
high speed 2D-DCT processor based on modified Loeffler architecture*, ICEE 2019, pp. 1476–1480,
[doi 10.1109/IranianCEE.2019.8786608](https://doi.org/10.1109/IranianCEE.2019.8786608),
[full text](https://www.researchgate.net/publication/334991904_An_Optimized_Hardware_Design_for_high_speed_2D-DCT_processor_based_on_modified_Loeffler_architecture).

## Structure

| paper | content | implementation | check |
|---|---|---|---|
| Fig. 2 | one DCT engine for rows and columns, 8×8 register bank, TSC unit between them | [`rtl/core/dct2d_core_top.v`](../rtl/core/dct2d_core_top.v), [`hls/dct2d_core.cpp`](../hls/dct2d_core.cpp), [`core_model.py`](../python/loeffler2d/core_model.py), [`dct2d_modified_loeffler.m`](../matlab/dct2d_modified_loeffler.m) | all four produce the same words for all [vector sets](../vectors) |
| Fig. 3 | modified Loeffler flow graph in four stages with safe scaling units (SSU) in front of every stage; 11 multiplications, 29 additions | [`core_dct_engine.v`](../rtl/core/core_dct_engine.v), [`core_ssu.v`](../rtl/core/core_ssu.v) | operations counted while the algorithm runs; no node leaves 12 bits, proven for all operands |
| Fig. 3 | outputs 0, 4, 2, 6 after stage 3, outputs 7, 3, 5, 1 after stage 4 | registers P3 … P7, `order` in [`core_controller.v`](../rtl/core/core_controller.v) | write order asserted in the proof of the controller |
| Fig. 4 | controller with 24 states: read; read and write; read without write | [`core_controller.v`](../rtl/core/core_controller.v) | 36 assertions proven; the test bench checks every transition and counts the visited states |
| section on the TSC unit | default threshold 0.005, raised by 0.001 up to 0.010, back to the default for every block | [`core_tsc.v`](../rtl/core/core_tsc.v), `cfg_t0`, `cfg_step`, `cfg_tmax` | threshold ladders probe every table entry on both sides |
| section on the TSC unit | a similar row is not stored, it gets the address of its predecessor | [`core_register_bank.v`](../rtl/core/core_register_bank.v) | address rule proven |
| section on the TSC unit | first four rows similar: the other four rows are taken as similar and not computed | `skip` in `core_tsc.v`, slot control in `core_controller.v` | block time of 104 instead of 128 clocks measured in every run |
| section on the implementation | 12-bit words, one sample per clock | `W = 12`, `px_*` and `coef_*` streams | cycle-exact test bench |

## Numbers

| paper | value | here |
|---|---|---|
| Table I, operations | Chen 16 / 26, Lee and Hou 12 / 29, Loeffler and the proposed engine 11 / 29 | the four algorithms run in [`algorithms.py`](../python/loeffler2d/algorithms.py) with counted operations: same numbers |
| Table I, proposed design | 1190 LUT, 1304 FF, 474 mW, 207 MHz | quoted in [`paper.py`](../python/loeffler2d/paper.py); [`rtl/synth/synth_artix7.tcl`](../rtl/synth/synth_artix7.tcl) runs the same flow for this RTL |
| Fig. 6, power | 342 mW dynamic (I/O 244, signals 51, logic 31, clocks 16), 132 mW static | adds up to the 474 mW of Table I; 2.29 nJ per clock, the lowest of the ten designs |
| timing | 5 ns constraint, 4.83 ns reached on Artix-7 with Vivado 2018.2 | [`clock.xdc`](../rtl/synth/clock.xdc) uses the same constraint, the test bench the 4.83 ns clock |
| 8-point against 512-point DCT chain | 297 dB | 314–317 dB with `scipy.fft`; both chains are lossless, the value is the rounding of double precision |
| loss of the TSC unit | below 0.1 dB | mean of 16 photos 0.047 dB at JPEG quality 50 and 0.107 dB at quality 75, [details](../results/paper_claims.md#5-loss-of-the-tsc-unit) |

`python3 python/scripts/paper_claims.py` recomputes this column:
[results/paper_claims.md](../results/paper_claims.md).

## Choices of this implementation

The five pages of the paper leave some details to the implementer. Each of them is one parameter or
a few lines in the code.

| question | choice | reason |
|---|---|---|
| How is the difference of two row spectra measured? | the largest of the eight coefficient differences, for the orthonormal DCT of intensities in [0, 1] | of all norms with a mean loss below 0.1 dB at quality 50 it finds the most similar rows (22 %); the mean, the RMS and the sum are compared in [paper_claims.md](../results/paper_claims.md#5-loss-of-the-tsc-unit) |
| Which row uses a raised threshold? | the next one | used for the row that raised it, the mean loss is 0.33 dB instead of 0.05 dB |
| With which row is row *r* compared? | with the row stored last | it is the row that would replace it, so the error never exceeds the threshold |
| Fig. 4 has no exit from 10111 for similarity = 0 | 10111 → 01000 | the row has to be stored |
| What happens to row 4 when row 3 completes the skip? | it is read already and dropped, the columns start | the decision about row 3 falls into the last clock in which row 4 is read |
| How does an SSU round? | ties go to the odd neighbour, `(x >>> 1) \| x[0]` | no bias and one OR gate per lane; truncation raises the RMS error from 0.51 to 0.68 and shifts the DC coefficient by 0.46 |
| Word length of the constants | 12 bits, 10 of them fractional | longer constants no longer change the codec loss ([figure](figures/accuracy_12bit.png)) |
| Scale of the output | 12-bit words 2·F | the scale that the SSU ranks leave after two passes |

![Readings of the text and their loss](figures/tsc_quality.png)

## Beyond the paper

* [`rtl/row_parallel`](../rtl/row_parallel): the same algorithm with two engines and a transpose buffer,
  one block every 8 clocks.
* `cfg_skip_en` switches the second stage off. The mean loss at quality 75 falls from 0.107 to 0.037 dB, a
  block then always takes 128 clocks.
* Valid/ready handshakes on both streams; a stall freezes the core without losing a word.
  [`rtl/axi`](../rtl/axi) turns them into [AXI4-Stream ports](architecture.md#8-axi4-stream-ports).
