# Random regression

`python3 python/scripts/random_regression.py --rounds 60`: random blocks, TSC settings and stall patterns.
60 rounds, seed 2019: 24000 blocks through both architectures (Verilog, HLS C++); 0 failures, 102 s.

| | core | row_parallel |
|---|---|---|
| similar rows | 81786 | 81978 |
| blocks with rows 4..7 skipped | 6228 | 6263 |
