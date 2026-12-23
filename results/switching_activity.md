# Switching activity

`python3 python/scripts/switching_activity.py`: register bits that toggle per 8×8 block in the RTL of the paper's
processor, counted clock by clock in the simulation of 128 × 128 pixel crops. TSC off / on
with the settings of the paper.

| photo | similar rows | skipped blocks | input register x | engine P1..P7 | kept spectrum | TSC unit | controller, address generator | register bank | all registers | change | bank words written |
|---|---|---|---|---|---|---|---|---|---|---|---|
| moon | 60 % | 2 % | 476 / 475 | 3956 / 3878 | 451 / 439 | 121 / 118 | 556 / 429 | 293 / 140 | 5853 / 5479 | −6.4 % | 64 / 30 |
| retina | 39 % | 1 % | 435 / 432 | 4093 / 3946 | 575 / 493 | 107 / 109 | 556 / 475 | 315 / 210 | 6080 / 5664 | −6.8 % | 64 / 42 |
| rocket | 44 % | 3 % | 435 / 432 | 4262 / 4053 | 579 / 478 | 120 / 118 | 556 / 462 | 311 / 197 | 6262 / 5739 | −8.4 % | 64 / 39 |
| camera | 11 % | 1 % | 502 / 502 | 4624 / 4552 | 639 / 609 | 166 / 165 | 556 / 532 | 354 / 323 | 6841 / 6684 | −2.3 % | 64 / 58 |
| coffee | 9 % | 0 % | 499 / 501 | 4756 / 4735 | 670 / 648 | 159 / 159 | 556 / 538 | 340 / 315 | 6980 / 6897 | −1.2 % | 64 / 59 |
| gravel | 0 % | 0 % | 576 / 576 | 4900 / 4900 | 679 / 679 | 187 / 187 | 556 / 556 | 359 / 359 | 7257 / 7257 | 0.0 % | 64 / 64 |

Mean of the 6 photos: 6545 toggles per block without and 6287 with the TSC unit (−4.0 %). 68 % of the toggles are in engine P1..P7.

Similar rows still pass the engine, because the comparison needs their DCT. The saving comes from the words that are
not written, from equal samples in the column pass and from the rows that are not computed at all in skipped blocks.

The counts have no weights for wire length and fan-out: they show where activity goes away, not how many mW.
