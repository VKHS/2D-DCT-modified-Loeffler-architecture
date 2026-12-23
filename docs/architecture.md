# Architecture

Two processors compute the 8×8 2-D DCT with the same algorithm:

* [`rtl/core`](../rtl/core) is the processor of the paper: one modified Loeffler engine, an 8×8 register
  bank, the TSC unit and a 24-state controller. One pixel in and one coefficient out per clock.
  [`rtl/axi`](../rtl/axi) adds AXI4-Stream ports.
* [`rtl/row_parallel`](../rtl/row_parallel) spends more hardware for throughput: two engines and a
  transpose buffer. One row in and one column out per clock.

Contents: [1 Processor of the paper](#1-processor-of-the-paper) ·
[2 Schedule](#2-schedule) · [3 DCT engine](#3-dct-engine-core_dct_enginev-core_ssuv) ·
[4 TSC unit](#4-tsc-unit-core_tscv) · [5 Register bank](#5-register-bank-and-address-generator-core_register_bankv) ·
[6 Controller](#6-controller-core_controllerv) · [7 Interface](#7-interface-of-dct2d_core_top) ·
[8 AXI4-Stream ports](#8-axi4-stream-ports) · [9 Row-parallel variant](#9-row-parallel-variant) ·
[10 Side by side](#10-side-by-side)

---

## 1 Processor of the paper

![Processor of the paper](figures/core_architecture.png)

```
dct2d_core_top                 rtl/core/dct2d_core_top.v      input register x, kept spectrum, handshake
├── u_ctrl     core_controller      24-state controller, three vector slots
├── u_engine   core_dct_engine      8-point modified Loeffler DCT, 7 pipeline registers
│   └── u_ssu* core_ssu             ranks of safe scaling units
├── u_tsc      core_tsc             threshold set and comparison
└── u_bank     core_register_bank   64 × 12 bit and the address generator
```

A block passes the engine twice. In the **row pass** eight pixels are shifted in, transformed and compared
with the row stored last. A row that differs is loaded into the *kept* register and written to the register
bank; a similar row is only noted in the address generator. In the **column pass** the bank is read column by
column, and the kept register feeds the output.

## 2 Schedule

![Schedule of a block](figures/core_schedule.png)

Every vector (a row or a column) moves through three slots of eight clocks:

| slot | work | registers |
|---|---|---|
| A, read | one sample per clock into `x` | `x`, 8 × 12 bit |
| B, compute | engine; for rows also the TSC decision in the last clock | P1 … P7, `kept` at the end |
| C, write | one word per clock from `kept` to the register bank (rows) or to the output (columns) | register bank |

Three vectors are in flight at any time, so reading and writing overlap completely.

| clocks of a block | slot A | slot B | slot C |
|---|---|---|---|
| 0 … 7 | row 0 | column 1 of the previous block | column 5 of the previous block |
| 8 … 15 | row 1 | row 0 | column 1 of the previous block |
| 16 … 23 | row 2 | row 1 | row 0 → bank |
| … | | | |
| 64 … 71 | column 0 | row 7 | row 6 → bank |
| 72 … 79 | column 4 | column 0 | row 7 → bank |
| 80 … 87 | column 2 | column 4 | column 0 → output |
| … | | | |
| 120 … 127 | column 1 | column 5 | column 3 → output |

* A block takes **128 clocks**. The last coefficient leaves 16 clocks after the block time.
* **Skipped block.** The decision about row 3 falls into clock 39, the last clock in which row 4 is read. Row 4
  is dropped and column 0 starts in clock 40: **104 clocks**. The 24 pixels of rows 5 … 7 are accepted and
  discarded in parallel with the first three columns.
* **Bypass.** Column 0 needs its eighth sample in the clock in which row 7 is decided. It takes the sample from
  the kept register one clock later, so no clock is lost between the two passes.

The simulated RTL shows the same schedule. Rows 1, 2 and 3 of this block are similar, the skip follows:

![Waveform of the core](figures/core_waveform.png)

## 3 DCT engine (`core_dct_engine.v`, `core_ssu.v`)

![DCT engine](figures/core_engine.png)

### Safe scaling

Every stage is preceded by a rank of safe scaling units. An SSU halves its input, so the sum or the difference
of two 12-bit words fits in 12 bits again:

```
ssu(x) = (x >>> 1) | x[0]          x / 2, ties to the odd neighbour
```

A one-bit shift is either exact or a tie. Ties to the odd neighbour have no bias and need one OR gate instead of
a rounding adder.

### Stages and pipeline

| register | enable | content | complete outputs |
|---|---|---|---|
| P1 | `start` | stage 1: `a0 … a3 = x(i) + x(7−i)`, `a4 … a7 = x(3−i) − x(4+i)` | |
| P2 | `v[0]` | stage 2: `b0 = a0 + a3`, `b3 = a0 − a3`, `b1 = a1 + a2`, `b2 = a1 − a2`; pre-additions `a4 + a7`, `a5 + a6` | |
| P3 | `v[1]` | six products of the rotations C3 and C1; stage 3: `b0 ± b1`; pre-addition `b2 + b3` | X(0), X(4) |
| P4 | `v[2]` | rotation outputs `b4 … b7`, rounded once; three products of √2·C6 | |
| P5 | `v[3]` | stage 3: `d4 … d7`; rotation √2·C6 rounded | X(2), X(6) |
| P6 | `v[4]` | stage 4: `d7 ± d4`; two √2 products | X(7), X(1) |
| P7 | `v[5]` | √2 products rounded | X(3), X(5) |

Additions use the scaled values, for example `a0 = ssu(x0) + ssu(x7)`. The enables follow a valid bit through the
pipeline. A register is loaded once per vector and keeps its value until the next one, at least seven clocks
later. The early outputs therefore need no alignment registers, and registers without work do not toggle.

### Rotations

Three multiplications per rotation, as in the paper:

```
z = K·(p + q),   P = z + A·q,   Q = z − B·p          products at full length, one rounding per output
```

| rotation | (p, q) → (P, Q) | K | A | B | 12-bit constants, 10 fractional bits |
|---|---|---|---|---|---|
| C3 | (a4, a7) → (b4, b7) | cos 3π/16 | cos 5π/16 − cos 3π/16 | cos 3π/16 + cos 5π/16 | 851, −283, 1420 |
| C1 | (a5, a6) → (b5, b6) | cos π/16 | cos 7π/16 − cos π/16 | cos π/16 + cos 7π/16 | 1004, −805, 1204 |
| √2·C6 | (b2, b3) → (X2, X6) | √2 cos 6π/16 | √2 (cos 2π/16 − cos 6π/16) | √2 (cos 2π/16 + cos 6π/16) | 554, 784, 1892 |
| √2 | d5 → X3, d6 → X5 | √2 | | | 1448 |

### Scale

The even half passes three SSU ranks, the odd half four. The output shifts the odd half up by one bit, so every
lane has the scale 1/√8 relative to the input. With pixels entering as `(p − 128) · 16` the words are

| word | scale | range used |
|---|---|---|
| row spectrum | 16/√8 · X(k), X the orthonormal row DCT | −2048 … 2040 |
| coefficient | 2 · F[v][u], F the orthonormal 2-D DCT | −2048 … 2040 |

No multiplication or division is needed for the normalisation. The RMS error of F is 0.5; the largest error in
148 000 random, extreme and photo blocks is 3.1. Panel a shows the RMS error of every coefficient:

![Accuracy of the 12-bit data path](figures/accuracy_12bit.png)

## 4 TSC unit (`core_tsc.v`)

![TSC unit](figures/core_tsc.png)

```
row 0:            m ← 5                                   threshold 0.005
row r = 1 … 7:    similar ⇔ |Y_r(k) − Y_kept(k)| < TI[m] for all k = 0 … 7
                  similar:      row r gets the register line of row r−1
                  not similar:  Y_kept ← Y_r,  m ← min(m + 1, 10)      0.001 more, at most 0.010
rows 1, 2, 3 similar:  rows 4 … 7 are taken as similar, the column pass starts
```

`TI[m] = ⌈m · 0.001 · 255 · 16/√8⌉` turns the threshold into an integer on the row words. The integer comparison
decides exactly like `|X_r(k) − X_kept(k)| / 255 < 0.001·m`; a unit test compares the two.

The comparison follows the order in which the flow graph completes the outputs:

| clock of slot B | work | registers |
|---|---|---|
| j = 5 | differences and magnitudes of X(0), X(1), X(2), X(4), X(6), X(7); the low five bits and one flag for the rest are stored | 6 × 6 bit |
| j = 6 | the same for X(3) and X(5); the other six are compared with the limit | 2 × 6 bit, `early_ok` |
| j = 7 | X(3) and X(5) are compared, an AND gives `similar`; `skip`; next threshold index | `thr`, 4 bit; `top_similar` |
| j = 0 of the next group | table look-up of the next limit | `limit`, 5 bit |

The decision is combinational in j = 7 because it steers the kept register, the address generator and the next state
of the controller in the same clock. Everything that can be known earlier is registered, so its path holds two
comparators, an AND gate and the select logic.

Four blocks of a photo, with the distance of every row to the kept row and the threshold in force:

![Decisions for four blocks](figures/tsc_trace.png)

In a skipped block all rows are equal, so only the eight coefficients with v = 0 remain. The second stage builds on the
concentration of the energy at low frequencies:

![Energy compaction](figures/energy_compaction.png)

Block d of the decisions above shows its limit: rows 0 … 3 are uniform, an edge follows in row 5, and the skip loses
it. Most of the quality loss of the TSC unit comes from such blocks ([results](../README.md#quality)). They are rare in
photos and frequent in drawings and text; `cfg_skip_en = 0` keeps only the first stage.

## 5 Register bank and address generator (`core_register_bank.v`)

![Register bank](figures/core_register_bank.png)

Stored rows occupy consecutive lines. `line_of[r]` holds the line of row *r*:

| decision about row r | line | `line_of[r]` |
|---|---|---|
| r = 0 | 0 | 0 |
| not similar | line + 1 | line + 1 |
| similar | unchanged | line |
| skip at r = 3 | unchanged | line, for rows 3 … 7 |

The bank has one write and one read port and maps to distributed RAM. The line of the next read is looked up one
clock ahead, so the read path starts at a register. A similar row costs no write; in the column pass it is read
from the line of its predecessor.

## 6 Controller (`core_controller.v`)

![Controller](figures/core_controller.png)

The state code is `{group, j}`: `j` counts the eight samples of a vector, the group tells what slot C does.

| code | read | write |
|---|---|---|
| `00 jjj` | x(j) | nothing: start-up, idle |
| `01 jjj` | x(j) of the next vector | word `order[j]` of the vector in slot C |
| `10 jjj` | x(j) of the next vector | nothing: the row was similar or dropped |

`order = 0, 4, 2, 6, 7, 3, 5, 1` is the order in which the flow graph completes the outputs. Transitions happen at
j = 7:

| vector in slot B | next group |
|---|---|
| column, or a row that is not similar | `01` |
| similar row, or the dropped row 4 | `10` |
| none | `00` |

After column 1, the last one, the next block starts if a pixel is waiting. Otherwise idle groups let the vectors in
flight finish, and the empty core waits in `00000`. Twenty flip-flops hold the whole control state: the state code,
the kind and the index of the vector in every slot.

## 7 Interface of `dct2d_core_top`

| port | dir | width | description |
|---|---|---|---|
| `clk`, `rst` | in | 1 | clock; synchronous reset, active high |
| `cfg_tsc_en` | in | 1 | first stage: replace similar rows |
| `cfg_skip_en` | in | 1 | second stage: skip rows 4 … 7 |
| `cfg_t0`, `cfg_step`, `cfg_tmax` | in | 4 | default threshold, step, maximum in units of 0.001; 5, 1, 10 in the paper |
| `px_valid`, `px_ready`, `px_data` | in, out, in | 1, 1, 8 | pixels, row by row, 64 per block |
| `coef_valid`, `coef_ready` | out, in | 1 | coefficient handshake |
| `coef_u`, `coef_v` | out | 3 | horizontal and vertical frequency of the word |
| `coef_data` | out | 12 | 2·F[v][u], two's complement |
| `coef_last` | out | 1 | 64th word of a block |
| `blk_similar`, `blk_skipped`, `blk_thr` | out | 8, 1, 4 | decisions about the rows, second stage, threshold index of the block |
| `state` | out | 5 | state code |

* A transfer happens in a clock with `valid` and `ready`. Coefficients come column by column, `u` and `v` both in
  the order 0, 4, 2, 6, 7, 3, 5, 1.
* A missing pixel or a busy sink stops the core as a whole (`ce = 0`). Nothing is lost and nothing toggles.
* `cfg_*` may change between blocks when the core is empty.
* Parameters: `W` word length, `CF` fractional bits of the constants, `WC` their width.
  `python/scripts/gen_rtl_constants.py --core --cf <CF>` prints the constants for another `CF`.

## 8 AXI4-Stream ports

![AXI4-Stream ports](figures/axis_ports.png)

```
dct2d_axis                     rtl/axi/dct2d_axis.v           end of frame, connections
├── u_in    axis_buffer        two entries of 9 bit
├── u_core  dct2d_core_top     processor of the paper
└── u_out   axis_buffer        two entries of 23 bit
```

| port | dir | width | description |
|---|---|---|---|
| `aclk`, `aresetn` | in | 1 | clock; synchronous reset, active low |
| `cfg_*` | in | | as above; all 0 gives the exact DCT |
| `s_axis_tdata` | in | 8 | pixel; blocks of 64 pixels, row by row |
| `s_axis_tlast` | in | 1 | last pixel of a frame; a frame is any number of whole blocks |
| `m_axis_tdata` | out | 16 | 2·F[v][u], sign-extended |
| `m_axis_tuser` | out | 6 | `{v, u}` |
| `m_axis_tlast` | out | 1 | last coefficient of the frame |
| `s_axis_tvalid`, `s_axis_tready`, `m_axis_tvalid`, `m_axis_tready` | | 1 | handshakes |

* **Buffers.** `axis_buffer` holds two words, so it passes one word per clock although `tready` comes from a register.
  The core alone has paths from `coef_ready` to `px_ready` and from `px_valid` to `coef_valid`; the buffers cut both.
* **Throughput.** That of the core. The last coefficient leaves two clocks later.
* **End of frame.** `tlast` of the 64th pixel of a block is kept until its last coefficient leaves. A skipped block can be
  finished before a slow source has sent rows 5 … 7; its last coefficient then waits for the 64th pixel.
* **Order.** Coefficients come column by column. In software they go back to raster order with one table:

```c
static const int order[8] = {0, 4, 2, 6, 7, 3, 5, 1};
for (int i = 0; i < 64; i++)
    F[order[i % 8]][order[i / 8]] = coef[i] / 2.0;            /* F[v][u] */
```

---

## 9 Row-parallel variant

![Row-parallel variant](figures/row_parallel_architecture.png)

```
dct2d_top                      rtl/row_parallel/dct2d_top.v   level shift, normalisation, output register
├── u_row_engine   loeffler_dct8      10-bit input, 13-bit data
├── u_tsc          tsc_unit           same rule as core_tsc, one row per clock
├── u_ctrl         dct2d_controller   row tags, block status, column counter
├── u_transpose    transpose_buffer   64 × 13 bit, written and read in the same clock
└── u_col_engine   loeffler_dct8      13-bit input, 16-bit data
```

| block | function | clocks |
|---|---|---|
| level shift | `(p − 128) · 4`: inverted MSB and two zero bits | 0 |
| row engine | Loeffler DCT without scaling, scale √8 | 7 |
| TSC unit | compare, replace, second stage | 2 |
| transpose buffer | write a row, read a column | 1 |
| column engine | Loeffler DCT, scale 8 for both passes | 7 |
| normalisation | `F = (Z + 16) >>> 5` | 1 |

One block every 8 clocks; column 0 leaves 18 clocks after row 7 has entered:

![Schedule of the row-parallel variant](figures/row_parallel_schedule.png)

**Engine.** Instead of scaling, the words grow by three bits per pass. The widths are the worst-case ranges for
8-bit pixels, computed by `engine_ranges` in [`fixed_point.py`](../python/loeffler2d/fixed_point.py). The constants
have 13 fractional bits; the result differs from the exact DCT by less than one unit.

![Engine of the row-parallel variant](figures/row_parallel_engine.png)

**TSC unit.** Row *r* arrives before row *r*−1 is decided. The unit compares it with both possible references, the
previous row and the kept row, and the decision about row *r*−1 selects one of the results. The feedback is a single
2:1 multiplexer. When the second stage applies, rows 4 … 7 are replaced; the engine has computed them already, so
the block time stays at 8 clocks.

![TSC unit of the row-parallel variant](figures/row_parallel_tsc.png)

**Transpose buffer.** A block that was written by rows is read by columns while the next block is written into the
cells that become free. The orientation alternates from block to block, and 64 words are enough:

![Transpose buffer](figures/row_parallel_transpose.png)

**Controller.** Rows are numbered on entry. The columns of a block start when its row 7 has been written; if the next
block is complete when column 7 is read, it follows without a gap.

| port of `dct2d_top` | dir | width | description |
|---|---|---|---|
| `clk`, `rst`, `cfg_*` | in | | as above |
| `in_valid`, `in_row` | in | 1, 64 | a row of eight pixels, pixel k at `[8k +: 8]`; gaps are allowed |
| `out_valid`, `out_col`, `out_last` | out | 1, 3, 1 | column u of a block, last column |
| `out_coef` | out | 96 | F[v][u] at `[12v +: 12]` |
| `out_similar`, `out_skipped` | out | 8, 1 | decisions about the block, valid with `out_last` |

The output has no back-pressure: a column leaves in every clock in which `out_valid` is high.

## 10 Side by side

| | processor of the paper | row-parallel variant |
|---|---|---|
| engines | 1, for both passes | 2 |
| multipliers / adders | 11 / 29 | 22 / 58 |
| words | 12 bit everywhere, safe scaling | 10 → 13 → 16 bit, growing |
| storage | 64 × 12 bit, one word per clock | 64 × 13 bit, one row and one column per clock |
| input / output per clock | 1 pixel / 1 coefficient | 8 pixels / 8 coefficients |
| clocks per block | 128; 104 with the second stage | 8 |
| effect of the TSC unit | fewer writes, less switching, shorter skipped blocks | equal rows in the column pass |
| output, RMS error | 2·F, 12 bit, 0.53 | F, 12 bit, 0.29 |
| frames per second at 207 MHz, 1920 × 1080 | 50 | 799 |
