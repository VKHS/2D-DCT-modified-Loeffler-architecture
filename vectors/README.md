# Golden vectors

Written by `python3 python/scripts/gen_vectors.py` from the Python model and read by the test benches of the Verilog, HLS and MATLAB
code. The files are plain text and can be used to check any other implementation.

| folder | output words |
|---|---|
| `core/` | processor of the paper: 2·F[v][u], 12-bit two's complement |
| `row_parallel/` | row-parallel variant: F[v][u], 12-bit two's complement |

F is the orthonormal 2-D DCT of the pixels minus 128, u the horizontal and v the vertical frequency.

| set | blocks | TSC settings |
|---|---|---|
| `exact` | 87 | off |
| `tsc` | 87 | settings of the paper: 0.005, step 0.001, maximum 0.010 |
| `ladder0`, `ladder1`, `ladder2` | 14 | step 0.003 from 0.000, 0.001, 0.002; second stage off in `ladder1` |
| `engine` | 512 vectors | one-dimensional engine alone, `input.hex` and `expected.hex` |

| file | content |
|---|---|
| `config.txt` | architecture, number of blocks, word lengths, TSC settings and threshold table as `key = value` |
| `input_rows.hex` | 8 lines per block, one per pixel row; pixel k in bits 8k+7 … 8k |
| `expected_cols.hex` | 8 lines per block, line u holds column u; word [v][u] in bits 12v+11 … 12v |
| `expected_status.hex` | 1 line per block: bits 7 … 0 similar rows, bit 8 rows 4 … 7 skipped, bits 12 … 9 threshold index after the block |
| `expected_coefs.csv` | the same words for reading: block, v, u, word |
