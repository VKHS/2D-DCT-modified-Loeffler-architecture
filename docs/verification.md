# Verification

One model, written in Python, defines every output word. The Verilog RTL, the HLS code and the MATLAB model have to
reproduce it bit by bit; seven independent kinds of tests look for the cases in which they do not.

| layer | tool | size | what it finds |
|---|---|---|---|
| [unit tests](#unit-tests) | pytest | 87 tests | errors in the model itself: DCT, word lengths, TSC rule, controller schedule |
| [golden vectors](#golden-vectors) | Icarus Verilog, g++, Octave | 10 vector sets, 37 RTL runs | a wrong word, status bit, state, or clock count in any implementation |
| [random regression](#random-regression) | Icarus Verilog, g++ | 60 rounds, 24 000 blocks | settings and stall patterns nobody thought of |
| [photo regression](#photo-regression) | Icarus Verilog, g++, Octave | 64 images, 123 505 blocks in four run types | rare data |
| [formal proofs](#formal-proofs) | Yosys SAT | 67 assertions in 5 modules | any input sequence that breaks a rule of the control logic |
| [post-synthesis simulation](#post-synthesis-simulation) | Yosys, Icarus Verilog | 5 runs | differences between the RTL and its netlist |
| [mutation test](#mutation-test) | Icarus Verilog | 656 mutants | gaps in the tests above |

```bash
bash scripts/smoke_test.sh                        # unit tests, HLS, RTL, Octave; missing tools are skipped
python3 python/scripts/random_regression.py       # random blocks, settings and stalls
bash scripts/run_image_regression.sh              # 64 photo sets
bash scripts/run_formal.sh                        # proofs
bash scripts/run_gate_sim.sh                      # netlist
python3 python/scripts/mutation_test.py           # inserted errors
```

The workflow [`ci.yml`](../.github/workflows/ci.yml) runs all of them for every pull request and every push to `main`.

---

## Unit tests

`python3 -m pytest python/tests`

| file | subject |
|---|---|
| `test_reference.py` | orthonormal DCT, Loeffler flow graph, operations of the algorithms in Table I, consistency of the numbers of the paper |
| `test_core_model.py` | safe scaling for all 12-bit words, rotations for all operands, range of every node, accuracy, block times, the 24 states in the order of Fig. 4, every bank read after its write |
| `test_tsc.py` | settings of the paper, integer thresholds against the inequality in real numbers, rule against a row-by-row reference, threshold steps, register lines, second stage |
| `test_row_parallel.py` | word lengths, accuracy, output range |
| `test_vectors.py` | committed vectors equal the model; constants and threshold tables in the Verilog, HLS and MATLAB sources equal the model |
| `test_images.py` | codec, quality of the 12-bit core, loss bound of the first stage, a known failure case of the second stage, size pyramid |
| `test_demo.py` | JavaScript model of the browser demo: every word and decision of the five `core` vector sets, a whole image with the codec (needs Node.js) |
| `test_cli.py` | command-line tool: printed values, decision map, vectors |

`oracle.py` holds a second implementation of both processors, written with scalar integers and loops. The vectorised
model has to agree with it.

## Golden vectors

`python3 python/scripts/gen_vectors.py` writes [`vectors/`](../vectors):

| set | blocks | settings | purpose |
|---|---|---|---|
| `exact` | 87 | TSC off | transform |
| `tsc` | 87 | 0.005, step 0.001, maximum 0.010 | settings of the paper |
| `ladder0`, `ladder1`, `ladder2` | 14 each | 0.000, 0.001, 0.002 with step 0.003; second stage off in `ladder1` | both sides of every entry of the threshold table |
| `engine` | 512 vectors | | one-dimensional engine alone |

Every set exists for both architectures and describes itself in `config.txt`. The 87 blocks contain flat blocks, the
extreme sign patterns of eight basis functions, ramps, edges, checkerboards, repeated rows, noise, crops of a synthetic
scene, and 17 blocks made for the TSC unit: every combination of similar rows 1 … 3, differences just below and just
above every threshold from 0.005 to 0.010, and drifts in which each row is close to its neighbour but not to the
stored one.

| test bench | checks |
|---|---|
| [`tb_core.v`](../rtl/tb/tb_core.v) with [`core_monitor.v`](../rtl/tb/core_monitor.v) | every word, block status, number of pixels taken; every state transition and the group sequence `01`/`10` expected from the decisions; stable outputs during a stall; order of u and v; rest state after reset and after the last block; number of clocks |
| [`tb_axis.v`](../rtl/tb/tb_axis.v) | AXI4-Stream version: `tdata`, `tuser`, `tlast` of every word for frames of 1, 2, 3 and 87 blocks; a waiting word stays valid and unchanged; number of clocks |
| [`tb_row_parallel.v`](../rtl/tb/tb_row_parallel.v) | every word, column order, status, number of clocks |
| [`tb_engines.v`](../rtl/tb/tb_engines.v) | both engines alone, random stalls |
| [`tb_dct2d.cpp`](../hls/tb_dct2d.cpp) | both HLS designs with all sets, once with width checks |
| [`smoke_test_matlab.m`](../matlab/smoke_test_matlab.m) | MATLAB model with all sets |

`scripts/run_rtl_sim.sh` makes 37 runs: stalls on either side and on both, a pixel stream that runs dry after every block,
25 resets at random times, all threshold ladders, frames of several lengths through the AXI4-Stream ports. With the TSC unit on the core visits all 24 states, with the unit off the
16 states without `10xxx`. The 87 blocks take 10 768 clocks with and 11 152 clocks without the TSC unit.

## Random regression

Every round draws the settings of the TSC unit from their whole range, a mixture of 400 blocks and stall rates. A third of
the rounds adds resets, another third runs without stalls so that the clocks can be checked. The RTL and the HLS code of both
architectures have to match the model. Result of the committed run: [results/random_regression.md](../results/random_regression.md).

## Photo regression

`scripts/run_image_regression.sh` sends 16 photos at 4 sizes through both architectures with the TSC unit off and on:

| implementation | runs | blocks |
|---|---|---|
| Verilog RTL | 256 | 4 × 123 505 |
| HLS code | 256 | 4 × 123 505 |
| MATLAB model, photos at 1/8 size | 64 | 4 × 1453 |

Every run is compared word by word, and the number of clocks has to equal the prediction from the skipped blocks. The table
with all clocks: [results/image_regression.md](../results/image_regression.md).

## Formal proofs

The properties stand in include files inside the modules ([`formal/`](../formal)). Yosys proves them with its SAT solver,
for the sequential modules by induction over all input sequences.

| module | assertions | proven |
|---|---|---|
| `core_ssu` | 3 | the sum and the difference of two scaled words fit the word; scaling errs by half a unit at most; ties go to the odd neighbour |
| `core_controller` | 36 | only the 24 state codes and the transitions of Fig. 4; `ce = 0` changes nothing; vectors in the order rows 0 … 7, columns; every vector is written two groups after it was read; group `10` belongs to similar and dropped rows only; write order 0, 4, 2, 6, 7, 3, 5, 1 |
| `core_register_bank` | 8 | a similar row has the address of its predecessor, another row the next one; after a skip rows 3 … 7 share an address; a stored word stays until it is overwritten |
| `axis_buffer` | 6 | the buffer is a queue of two words: nothing lost, doubled or reordered; a word that is offered stays until it is taken |
| `core_tsc` | 14 | `similar` ⇔ all eight differences are below the limit, also with stalls between the clocks of the comparison; default, step and maximum of the threshold; a skip needs similar rows 1, 2 and 3; nothing happens with the unit switched off |

Every proof is repeated with an error in the module and has to fail then. This shows that the properties are not
satisfied for a trivial reason.

## Post-synthesis simulation

`scripts/run_gate_sim.sh` maps the core to 7-series cells without DSP slices and runs the netlist in the test bench of the
RTL: vectors with the TSC unit on and off, a ladder, stalls, resets. Words, states and clocks are the same.

## Mutation test

`mutation_test.py` changes one operator, constant or assignment of the RTL at a time and runs the test bench. A mutant
that passes is a gap in the tests, unless the change has no effect on the function; those cases are listed with their
reason.

| design | mutants | detected | without effect | undetected |
|---|---|---|---|---|
| `rtl/core` | 350 | 302 | 48 | 0 |
| `rtl/row_parallel` | 259 | 231 | 28 | 0 |
| `rtl/axi` | 47 | 47 | 0 | 0 |

The list with every mutant without effect: [results/mutation_test.md](../results/mutation_test.md).

## Packages and notebook

The workflow also installs the Python package in an empty environment, sends a picture through the command-line tool and the
Verilog, runs the two simulation targets of the FuseSoC package and executes the Colab notebook.

## Changing the design

1. Change the Python model first; the unit tests hold the rules.
2. `python3 python/scripts/gen_rtl_constants.py [--core] --cf <bits>` prints constants and threshold tables for Verilog and HLS.
3. `python3 python/scripts/gen_vectors.py` writes new vectors.
4. `bash scripts/smoke_test.sh`, then the regressions above.
