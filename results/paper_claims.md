# Statements of the paper, recomputed

`python3 python/scripts/paper_claims.py`. Numbers of the FPGA implementation (Table I, Fig. 6) are quoted from
the paper; everything else is computed here.

## 1. Operations of the DCT algorithms in Table I

Counted while the algorithms run (`python/loeffler2d/algorithms.py`):

| algorithm | multiplications | additions | Table I | max deviation from the DCT |
|---|---|---|---|---|
| Chen | 16 | 26 | 16 / 26, same | 2.4e-13 |
| Lee | 12 | 29 | 12 / 29, same | 2.3e-13 |
| Hou | 12 | 29 | 12 / 29, same | 2.4e-13 |
| Loeffler | 11 | 29 | 11 / 29, same | 2.3e-13 |

## 2. 12-bit words with safe scaling units

Extreme values over all 256 sign patterns of full-range 12-bit inputs, with the tests of
`python/tests/test_core_model.py` (exhaustive over both operands of every rotation) and the SAT proof of
`formal/ssu_props.vh` for all butterflies:

| nodes | smallest value | largest value | 12-bit range |
|---|---|---|---|
| stage 1, butterflies | -2048 | 2047 | inside |
| stage 2, butterflies and pre-additions | -2048 | 2047 | inside |
| stage 2, rotations C3 and C1 | -1419 | 1419 | inside |
| stage 3, X(0), X(4), X(2), X(6) | -2048 | 2047 | inside |
| stage 3, odd butterflies | -1310 | 1310 | inside |
| stage 4, X(1), X(7), X(3), X(5) | -1852 | 1852 | inside |

## 3. Controller

The schedule of the golden vectors visits 24 states (paper: 24), reads one sample and
writes one coefficient per clock. A block takes 128 clocks, 104 when rows 4..7 are skipped. At the clock of the
paper (207 MHz) that is 103.5 million pixels per second, 50 frames of 1920 × 1080 per second.

## 4. 8-point against 512-point transform

The paper reports 297 dB between the outputs of a 512-point and an 8-point DCT/IDCT chain on 512 × 512
images. Both chains are orthonormal and lossless, so the value measures the rounding of double-precision numbers;
it depends on the FFT library. With `scipy.fft`:

| image, 512×512 | PSNR of the 8-point against the 512-point chain |
|---|---|
| camera | 314 dB |
| brick | 317 dB |
| grass | 316 dB |
| gravel | 316 dB |
| moon | 317 dB |

## 5. Loss of the TSC unit

The paper states a loss below 0.1 dB. The text leaves two details open: how the difference of two spectra is
measured, and whether a raised threshold is applied to the row that caused it or to the next one. The table compares
the possible readings on the 16 photos at full size (JPEG-style quantisation after the 12-bit core, TSC on minus TSC
off). The hardware implements the reading in bold: of all readings that keep the mean loss at quality 50 below
0.1 dB it replaces the most rows (22 %).

| difference | raised threshold is used for | similar rows | blocks skipped | JPEG q50 (dB) | JPEG q75 (dB) | worst photo q50 / q75 (dB) | photos below 0.1 dB, of 16, q50 / q75 |
|---|---|---|---|---|---|---|---|
| **largest coefficient difference** | **next comparison** | 21.6 % | 3.0 % | -0.047 | -0.107 | -0.24 / -0.68 | 13 / 11 |
| largest coefficient difference, first stage only | next comparison | 21.2 % | 0.0 % | -0.013 | -0.037 | -0.12 / -0.33 | 15 / 14 |
| largest coefficient difference | same comparison | 32.6 % | 16.4 % | -0.325 | -0.623 | -1.77 / -2.79 | 9 / 9 |
| RMS difference | next comparison | 37.0 % | 16.5 % | -0.365 | -0.703 | -1.82 / -3.74 | 10 / 8 |
| RMS difference | same comparison | 45.7 % | 36.3 % | -1.064 | -1.738 | -4.80 / -7.80 | 6 / 5 |
| mean absolute difference | next comparison | 43.6 % | 27.4 % | -0.792 | -1.364 | -4.67 / -7.66 | 7 / 6 |
| mean absolute difference | same comparison | 50.6 % | 42.4 % | -1.805 | -2.712 | -7.66 / -10.98 | 5 / 3 |
| sum of absolute differences | next comparison | 6.9 % | 1.4 % | -0.008 | -0.014 | -0.12 / -0.22 | 15 / 15 |
| sum of absolute differences | same comparison | 7.8 % | 1.5 % | -0.009 | -0.017 | -0.12 / -0.23 | 15 / 15 |

With this reading the mean loss is 0.047 dB at quality 50 and 0.107 dB at quality 75. Without the second
stage it is 0.013 and 0.037 dB: most of the loss comes from blocks whose upper half is uniform and
whose lower half is not.

## 6. Power and energy

Fig. 6 adds up: 16 + 51 + 31 + 244 mW dynamic and 132 mW static power are 474 mW, the value of Table I. The I/O pins account for 71 % of the dynamic power.
Power divided by frequency gives the energy per clock:

| design | mult | add | LUT | FF | power (mW) | f_max (MHz) | energy per clock (nJ) |
|---|---|---|---|---|---|---|---|
| **Proposed** | 11 | 29 | 1190 | 1304 | 474 | 207 | 2.29 |
| Kajagar (2018) | 11 | 29 | 1410 | 1048 | 440 | 168 | 2.62 |
| Wu (2009) | CORDIC | 48 | 1240 | 991 | 484 | 184 | 2.63 |
| El Aakif (2011) | 11 | 29 | 1225 | 1402 | 450 | 161 | 2.80 |
| Jridi (2012) | 11 | 29 | 1521 | 1471 | 573 | 171 | 3.35 |
| Hou (1987) | 12 | 29 | 1240 | 1295 | 535 | 151 | 3.54 |
| Lee (1984) | 12 | 29 | 1233 | 1345 | 544 | 152 | 3.58 |
| Kok (1997) | 12 | 29 | 1145 | 1355 | 542 | 143 | 3.79 |
| Liang and Tran (2001) | 16 | 26 | 1307 | 1397 | 590 | 146 | 4.04 |
| Chen (1977) | 16 | 26 | 1222 | 1412 | 765 | 104 | 7.36 |

The proposed design has the highest frequency and the lowest energy per clock, 13 % below the next design (Kajagar).
