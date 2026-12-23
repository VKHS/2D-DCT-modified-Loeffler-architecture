# Synthesis with open tools

Yosys 0.52, `synth_xilinx -family xc7`, hierarchy kept, no placement: `bash scripts/make_artifacts.sh`, then
`python3 python/scripts/synth_report.py`. *LUT* counts LUT cells before packing; *estimated LCs* is the estimate of
Yosys after packing. The *logic delay* is the longest register-to-register path without routing (carry chains and
distributed RAM carry no delay in the cell library of Yosys).

| design | LUT | estimated LCs | FF | CARRY4 | RAM64M | DSP48E1 | logic delay |
|---|---|---|---|---|---|---|---|
| processor of the paper, multipliers in LUTs | 1804 | 1368 | 964 | 235 | 4 | 0 | 2.43 ns |
| processor of the paper, multipliers in DSP48E1 | 825 | 505 | 654 | 163 | 4 | 11 | — |
| row-parallel variant, multipliers in DSP48E1 | 3845 | 2583 | 1943 | 421 | 0 | 22 | 2.53 ns |
| processor of the paper with AXI4-Stream ports, multipliers in LUTs | 1851 | 1390 | 1040 | 237 | 4 | 0 | — |
| *paper, Vivado 2018.2 after implementation* | *1190* | | *1304* | | | | *4.83 ns with routing* |

## Processor of the paper, multipliers in LUTs

| module | LUT | FF | CARRY4 | MUXF7/8 | RAM64M |
|---|---|---|---|---|---|
| DCT engine | 1415 | 649 | 170 | 319 | 0 |
| TSC unit | 214 | 59 | 58 | 2 | 0 |
| register bank / transpose buffer | 34 | 30 | 1 | 2 | 4 |
| controller | 19 | 20 | 2 | 0 | 0 |
| top level | 122 | 206 | 4 | 1 | 0 |
| **total** | 1804 | 964 | 235 | 324 | 4 |

## Processor of the paper, multipliers in DSP48E1

| module | LUT | FF | CARRY4 | MUXF7/8 | RAM64M | DSP48E1 |
|---|---|---|---|---|---|---|
| DCT engine | 427 | 339 | 98 | 0 | 0 | 11 |
| TSC unit | 223 | 59 | 58 | 7 | 0 | 0 |
| register bank / transpose buffer | 34 | 30 | 1 | 2 | 4 | 0 |
| controller | 19 | 20 | 2 | 0 | 0 | 0 |
| top level | 122 | 206 | 4 | 3 | 0 | 0 |
| **total** | 825 | 654 | 163 | 12 | 4 | 11 |

## Row-parallel variant, multipliers in DSP48E1

| module | LUT | FF | CARRY4 | MUXF7/8 | DSP48E1 |
|---|---|---|---|---|---|
| DCT engine | 1202 | 640 | 256 | 0 | 22 |
| TSC unit | 477 | 336 | 130 | 24 | 0 |
| register bank / transpose buffer | 2153 | 834 | 0 | 464 | 0 |
| controller | 12 | 23 | 3 | 1 | 0 |
| top level | 1 | 110 | 32 | 0 | 0 |
| **total** | 3845 | 1943 | 421 | 489 | 22 |

## Placed and routed with open tools

Lattice ECP5-25F, speed grade 8, with Yosys and nextpnr, three seeds. The device family is not the one of the
paper; the numbers show that the RTL routes on another FPGA and how the designs compare.

| design | LUT4 | FF | multipliers 18 × 18 | maximum frequency |
|---|---|---|---|---|
| processor of the paper, multipliers in LUTs | 2772 | 960 | 0 | 140 … 147 MHz |
| processor of the paper, multipliers in DSP blocks | 1452 | 960 | 11 | 134 … 155 MHz |
| row-parallel variant, multipliers in DSP blocks | 6091 | 3249 | 22 | 103 … 116 MHz |

## Operators and registers before mapping

Word-level operators from the inventories: multipliers, adders and subtractors of 11 bits or more, comparators,
register bits. Memories are not in the register bits: register bank 64 × 12 bit with its address table 8 × 3 bit,
transpose buffer 64 × 13 bit.

| Processor of the paper | multipliers | adders | comparators | register bits |
|---|---|---|---|---|
| DCT engine | 11 | 37 | 0 | 661 |
| TSC unit | 0 | 8 | 9 | 59 |
| register bank / transpose buffer | 0 | 0 | 0 | 3 |
| controller | 0 | 0 | 0 | 20 |
| top level | 0 | 0 | 0 | 206 |
| **total** | 11 | 45 | 9 | 949 |

| Row-parallel variant | multipliers | adders | comparators | register bits |
|---|---|---|---|---|
| DCT engine | 22 | 74 | 0 | 2173 |
| TSC unit | 0 | 16 | 17 | 336 |
| register bank / transpose buffer | 0 | 0 | 0 | 2 |
| controller | 0 | 0 | 0 | 23 |
| top level | 0 | 8 | 0 | 110 |
| **total** | 22 | 98 | 17 | 2644 |
