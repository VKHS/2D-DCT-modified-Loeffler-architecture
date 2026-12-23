# Contributing

Questions, bug reports and pull requests are welcome. If you build something on top of this design, open an issue with a link to it.

## Set-up

[Open a Codespace](https://codespaces.new/VKHS/2D-DCT-modified-Loeffler-architecture) with all tools installed, or work locally:

```bash
python3 -m pip install -r python/requirements.txt
sudo apt-get install iverilog yosys octave   # simulator, synthesis and proofs, MATLAB model
make smoke                                   # everything against the golden vectors
```

## How the code is organised

The Python model in [`python/loeffler2d`](python/loeffler2d) defines every output word. The golden vectors in
[`vectors`](vectors) come from it, and the Verilog, the HLS code, the MATLAB model and the browser demo have to reproduce them.
A change of the function therefore starts in the model:

1. change the model and its unit tests, `make test`;
2. write new vectors, `make vectors`;
3. change the other implementations until `make smoke` passes;
4. after a change of the RTL also run `make random formal mutation`.

[docs/verification.md](docs/verification.md) says what each test can find. The workflow runs all of them for every pull request.

## Ideas for extensions

| idea | size | where to start |
|---|---|---|
| **Zig-zag output.** The core delivers `u` and `v` in the order 0, 4, 2, 6, 7, 3, 5, 1. A double buffer behind it gives raster or zig-zag order | small | `m_axis_tuser` of [`dct2d_axis.v`](rtl/axi/dct2d_axis.v) holds `{v, u}` |
| **Raster input.** A buffer of eight lines turns a camera stream into 8×8 blocks | small | `s_axis` of [`dct2d_axis.v`](rtl/axi/dct2d_axis.v) |
| **More FPGA families.** Cells and clock on Gowin, iCE40 or Intel devices | small | `route` in [`make_artifacts.sh`](scripts/make_artifacts.sh) does it for the ECP5 |
| **PYNQ overlay.** AXI DMA, the core and a notebook on a PYNQ-Z2 | medium | [`dct2d_axis.v`](rtl/axi/dct2d_axis.v), [`notebooks`](notebooks) |
| **Baseline JPEG encoder.** Quantiser, run-length and Huffman coder behind the core | medium | [`codec.py`](python/loeffler2d/codec.py) is the reference for the quantiser |
| **Inverse DCT.** The same flow graph backwards on the same engine | medium | [`core_dct_engine.v`](rtl/core/core_dct_engine.v), [`loeffler.py`](python/loeffler2d/loeffler.py) |
| **A safer second stage.** Most of the quality loss comes from blocks whose lower half differs from the upper half. A look at row 7 before the skip would find them | research | [`tsc.py`](python/loeffler2d/tsc.py), [results](README.md#quality) |
| **Thresholds that follow the quantiser.** A coarse quantiser hides larger differences between rows | research | [`size_study.py`](python/scripts/size_study.py) |
| **Larger blocks.** 16- and 32-point engines for HEVC and VVC | large | [`loeffler.py`](python/loeffler2d/loeffler.py), [`test_reference.py`](python/tests/test_reference.py) |

## Style

* Verilog-2005 for the design, no vendor primitives; synchronous reset; one module per file with a header that explains it.
* Python follows PEP 8 with lines of up to 150 characters.
* Every number in a document comes from a script or a report in the repository.
