# MATLAB / Octave model

Bit-accurate model of both architectures, equal to `python/loeffler2d`, `rtl/` and `hls/`.

| file | content |
|---|---|
| `loeffler_dct8.m` | floating-point 8-point Loeffler data flow (4 stages, 11 mult, 29 add), returns every stage |
| `core_dct8.m`, `ssu.m` | the paper's 12-bit engine: safe scaling unit in front of every stage |
| `loeffler_dct8_fixed.m` | engine of the row-parallel variant: no scaling, growing words |
| `tsc_unit.m`, `threshold_table.m` | Threshold Set and Comparison unit: similar rows, adaptive threshold, skipped rows, register-bank lines |
| `dct2d_modified_loeffler.m` | complete 2-D processor for an 8x8xN stack of blocks |
| `dct_config.m` | word lengths and TSC settings of the two architectures |
| `dct2d_image.m`, `idct2d_image.m` | image wrappers (edge padding, blockwise inverse) |
| `ldct_constants.m`, `dct_matrix8.m`, `jpeg_qtable.m`, `psnr_u8.m` | constants, tables, metric |
| `read_vectors.m`, `check_vector_dir.m` | golden-vector reader and checker, also for the photo sets |
| `smoke_test_matlab.m` | self-test against `vectors/` |
| `demo_modified_loeffler.m` | TSC off and on for one image, JPEG-style quantisation, decision maps |

```matlab
cd matlab
smoke_test_matlab            % PASS: MATLAB model matches the golden vectors
demo_modified_loeffler       % figures and PSNR report

cfg = dct_config('core', 'tsc');
[Z, info] = dct2d_modified_loeffler(uint8(255 * rand(8, 8, 4)), cfg);   % Z * cfg.out_lsb = 2-D DCT
```

Octave: `octave --no-gui --eval "cd matlab; smoke_test_matlab"`. No toolbox is needed; the demo uses
`cameraman.tif` when the Image Processing Toolbox is installed and a synthetic scene otherwise.
