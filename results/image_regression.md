# Full-photo regression

`python3 python/scripts/image_regression.py`: 64 photo sets, 123 505 blocks per run type, 565 s.

Tools: Icarus Verilog version 12.0 (stable) (); g++ (Ubuntu 15.2.0-16ubuntu1) 15.2.0; GNU Octave (x86_64-pc-linux-gnu) version 11.1.0

- Verilog: 256 of 256 runs pass (two architectures, TSC off and on). Every coefficient, every block status and the number of clocks agree with the model; the runs of the paper's processor cover 31.4 million clocks.
- HLS C++: 64 of 64 sets pass in all four run types.
- MATLAB model: 16 of 16 sets at 1/8 size pass in all four run types.

Clocks from the first input to the last output:

| set | size | blocks | core, TSC off | core, TSC on | row-parallel | Verilog | HLS | MATLAB |
|---|---|---|---|---|---|---|---|---|
| retina_1 | 1408×1408 | 30976 | 3964944 | 3807240 | 247833 | 4 × PASS | PASS | — |
| retina_2 | 704×704 | 7744 | 991248 | 955992 | 61977 | 4 × PASS | PASS | — |
| retina_4 | 352×352 | 1936 | 247824 | 239808 | 15513 | 4 × PASS | PASS | — |
| retina_8 | 176×176 | 484 | 61968 | 60192 | 3897 | 4 × PASS | PASS | PASS |
| hubble_deep_field_1 | 960×832 | 12480 | 1597456 | 1597456 | 99865 | 4 × PASS | PASS | — |
| hubble_deep_field_2 | 480×416 | 3120 | 399376 | 399376 | 24985 | 4 × PASS | PASS | — |
| hubble_deep_field_4 | 240×208 | 780 | 99856 | 99856 | 6265 | 4 × PASS | PASS | — |
| hubble_deep_field_8 | 120×104 | 195 | 24976 | 24976 | 1585 | 4 × PASS | PASS | PASS |
| cell_1 | 512×640 | 5120 | 655376 | 646664 | 40985 | 4 × PASS | PASS | — |
| cell_2 | 256×320 | 1280 | 163856 | 163784 | 10265 | 4 × PASS | PASS | — |
| cell_4 | 128×160 | 320 | 40976 | 40976 | 2585 | 4 × PASS | PASS | — |
| cell_8 | 64×80 | 80 | 10256 | 10256 | 665 | 4 × PASS | PASS | PASS |
| china_1 | 640×384 | 3840 | 491536 | 488248 | 30745 | 4 × PASS | PASS | — |
| china_2 | 320×192 | 960 | 122896 | 121696 | 7705 | 4 × PASS | PASS | — |
| china_4 | 160×96 | 240 | 30736 | 30544 | 1945 | 4 × PASS | PASS | — |
| china_8 | 80×48 | 60 | 7696 | 7696 | 505 | 4 × PASS | PASS | PASS |
| flower_1 | 640×384 | 3840 | 491536 | 490576 | 30745 | 4 × PASS | PASS | — |
| flower_2 | 320×192 | 960 | 122896 | 122680 | 7705 | 4 × PASS | PASS | — |
| flower_4 | 160×96 | 240 | 30736 | 30688 | 1945 | 4 × PASS | PASS | — |
| flower_8 | 80×48 | 60 | 7696 | 7696 | 505 | 4 × PASS | PASS | PASS |
| coffee_1 | 576×384 | 3456 | 442384 | 442288 | 27673 | 4 × PASS | PASS | — |
| coffee_2 | 288×192 | 864 | 110608 | 110512 | 6937 | 4 × PASS | PASS | — |
| coffee_4 | 144×96 | 216 | 27664 | 27664 | 1753 | 4 × PASS | PASS | — |
| coffee_8 | 72×48 | 54 | 6928 | 6928 | 457 | 4 × PASS | PASS | PASS |
| rocket_1 | 640×384 | 3840 | 491536 | 486616 | 30745 | 4 × PASS | PASS | — |
| rocket_2 | 320×192 | 960 | 122896 | 122608 | 7705 | 4 × PASS | PASS | — |
| rocket_4 | 160×96 | 240 | 30736 | 30688 | 1945 | 4 × PASS | PASS | — |
| rocket_8 | 80×48 | 60 | 7696 | 7696 | 505 | 4 × PASS | PASS | PASS |
| camera_1 | 512×512 | 4096 | 524304 | 521760 | 32793 | 4 × PASS | PASS | — |
| camera_2 | 256×256 | 1024 | 131088 | 130368 | 8217 | 4 × PASS | PASS | — |
| camera_4 | 128×128 | 256 | 32784 | 32760 | 2073 | 4 × PASS | PASS | — |
| camera_8 | 64×64 | 64 | 8208 | 8208 | 537 | 4 × PASS | PASS | PASS |
| chelsea_1 | 448×256 | 1792 | 229392 | 229296 | 14361 | 4 × PASS | PASS | — |
| chelsea_2 | 224×128 | 448 | 57360 | 57360 | 3609 | 4 × PASS | PASS | — |
| chelsea_4 | 112×64 | 112 | 14352 | 14352 | 921 | 4 × PASS | PASS | — |
| chelsea_8 | 56×32 | 28 | 3600 | 3600 | 249 | 4 × PASS | PASS | PASS |
| immunohistochemistry_1 | 512×512 | 4096 | 524304 | 523416 | 32793 | 4 × PASS | PASS | — |
| immunohistochemistry_2 | 256×256 | 1024 | 131088 | 130896 | 8217 | 4 × PASS | PASS | — |
| immunohistochemistry_4 | 128×128 | 256 | 32784 | 32736 | 2073 | 4 × PASS | PASS | — |
| immunohistochemistry_8 | 64×64 | 64 | 8208 | 8208 | 537 | 4 × PASS | PASS | PASS |
| coins_1 | 384×256 | 1536 | 196624 | 196624 | 12313 | 4 × PASS | PASS | — |
| coins_2 | 192×128 | 384 | 49168 | 49168 | 3097 | 4 × PASS | PASS | — |
| coins_4 | 96×64 | 96 | 12304 | 12304 | 793 | 4 × PASS | PASS | — |
| coins_8 | 48×32 | 24 | 3088 | 3088 | 217 | 4 × PASS | PASS | PASS |
| clock_1 | 384×256 | 1536 | 196624 | 196624 | 12313 | 4 × PASS | PASS | — |
| clock_2 | 192×128 | 384 | 49168 | 48496 | 3097 | 4 × PASS | PASS | — |
| clock_4 | 96×64 | 96 | 12304 | 11848 | 793 | 4 × PASS | PASS | — |
| clock_8 | 48×32 | 24 | 3088 | 3064 | 217 | 4 × PASS | PASS | PASS |
| moon_1 | 512×512 | 4096 | 524304 | 519936 | 32793 | 4 × PASS | PASS | — |
| moon_2 | 256×256 | 1024 | 131088 | 131088 | 8217 | 4 × PASS | PASS | — |
| moon_4 | 128×128 | 256 | 32784 | 32784 | 2073 | 4 × PASS | PASS | — |
| moon_8 | 64×64 | 64 | 8208 | 8208 | 537 | 4 × PASS | PASS | PASS |
| brick_1 | 512×512 | 4096 | 524304 | 523368 | 32793 | 4 × PASS | PASS | — |
| brick_2 | 256×256 | 1024 | 131088 | 130920 | 8217 | 4 × PASS | PASS | — |
| brick_4 | 128×128 | 256 | 32784 | 32784 | 2073 | 4 × PASS | PASS | — |
| brick_8 | 64×64 | 64 | 8208 | 8208 | 537 | 4 × PASS | PASS | PASS |
| grass_1 | 512×512 | 4096 | 524304 | 524304 | 32793 | 4 × PASS | PASS | — |
| grass_2 | 256×256 | 1024 | 131088 | 131088 | 8217 | 4 × PASS | PASS | — |
| grass_4 | 128×128 | 256 | 32784 | 32784 | 2073 | 4 × PASS | PASS | — |
| grass_8 | 64×64 | 64 | 8208 | 8208 | 537 | 4 × PASS | PASS | PASS |
| gravel_1 | 512×512 | 4096 | 524304 | 524304 | 32793 | 4 × PASS | PASS | — |
| gravel_2 | 256×256 | 1024 | 131088 | 131088 | 8217 | 4 × PASS | PASS | — |
| gravel_4 | 128×128 | 256 | 32784 | 32784 | 2073 | 4 × PASS | PASS | — |
| gravel_8 | 64×64 | 64 | 8208 | 8208 | 537 | 4 × PASS | PASS | PASS |
