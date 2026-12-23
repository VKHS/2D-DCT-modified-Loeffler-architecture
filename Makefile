# Shortcuts, run from the repository root
PY  ?= python3
CXX ?= g++

.PHONY: smoke test vectors rtl rtl-vcd hls-csim hls matlab random formal gates mutation verify \
        figures sizes claims activity photo-regression artifacts synth eval clean

smoke:                 ## every available implementation against the golden vectors
	bash scripts/smoke_test.sh

test:                  ## Python unit tests
	$(PY) -m pytest -q python/tests

vectors:               ## write vectors/ from the Python model
	$(PY) python/scripts/gen_vectors.py

rtl:                   ## Icarus Verilog, 37 runs
	bash scripts/run_rtl_sim.sh

rtl-vcd:               ## the same with waveforms build/tb_core.vcd, tb_row_parallel.vcd and tb_axis.vcd
	DCT_VCD=1 bash scripts/run_rtl_sim.sh

hls-csim:              ## HLS C simulation with g++ and width checks
	@mkdir -p build
	$(CXX) -std=c++17 -O2 -Wall -Wextra -Wno-unknown-pragmas -Wno-unused-label -DDCT_CHECK_WIDTHS -Ihls \
	    hls/dct2d_core.cpp hls/dct2d_row_parallel.cpp hls/tb_dct2d.cpp -o build/hls_csim
	./build/hls_csim

hls:                   ## Vitis HLS: C simulation and synthesis (DCT_TOP, DCT_COSIM=1, DCT_EXPORT=1)
	vitis_hls -f hls/run_hls.tcl

matlab:                ## MATLAB model in Octave against the vectors
	octave --no-gui --quiet --eval "cd matlab; smoke_test_matlab"

random:                ## random blocks, settings and stalls through RTL and HLS
	$(PY) python/scripts/random_regression.py

formal:                ## proofs of the control logic (yosys)
	bash scripts/run_formal.sh

gates:                 ## simulation of the synthesized netlist (yosys, iverilog)
	bash scripts/run_gate_sim.sh

mutation:              ## inserted errors have to be detected (iverilog)
	$(PY) python/scripts/mutation_test.py

verify: smoke random formal gates mutation

photo-regression:      ## 64 photo sets through RTL, HLS and MATLAB
	bash scripts/run_image_regression.sh

figures: rtl-vcd       ## all figures of docs/figures
	$(PY) python/scripts/make_figures.py

sizes:                 ## size study: results/size_study.{csv,md}
	$(PY) python/scripts/size_study.py

claims:                ## statements of the paper: results/paper_claims.md
	$(PY) python/scripts/paper_claims.py

activity:              ## switching activity: results/switching_activity.{csv,md}
	$(PY) python/scripts/switching_activity.py

artifacts:             ## synthesis, schematics, waveforms in build/artifacts
	bash scripts/make_artifacts.sh

synth:                 ## Vivado synthesis and implementation on Artix-7
	vivado -mode batch -source rtl/synth/synth_artix7.tcl

eval:                  ## quality and operations for eight images
	$(PY) python/scripts/evaluate.py

clean:
	rm -rf build .pytest_cache python/.pytest_cache xsim.dir .Xil *.jou *.log *.pb
