# ============================================================================
#  Vitis HLS flow of the two designs
#
#      cd <repository root>
#      vitis_hls -f hls/run_hls.tcl                          # dct2d_core: csim + csynth
#      DCT_TOP=dct2d_row_parallel vitis_hls -f hls/run_hls.tcl
#      DCT_COSIM=1  vitis_hls -f hls/run_hls.tcl             # + C/RTL co-simulation
#      DCT_EXPORT=1 vitis_hls -f hls/run_hls.tcl             # + IP-catalog export
#
#  Part and clock can be changed with DCT_PART / DCT_CLK_NS.
# ============================================================================
proc env {name default} { return [expr {[info exists ::env($name)] ? $::env($name) : $default}] }
set root   [file normalize [file join [file dirname [info script]] ..]]
set top    [env DCT_TOP dct2d_core]
set part   [env DCT_PART xc7a100tcsg324-1]
set clk_ns [env DCT_CLK_NS 5.0]
set arch   [string range $top 6 end]
set other  [expr {$top eq "dct2d_core" ? "dct2d_row_parallel" : "dct2d_core"}]
set flags  "-std=c++14 -I[file join $root hls]"

open_project -reset [file join $root build hls_$top]
set_top $top
add_files     [file join $root hls $top.cpp]    -cflags $flags
add_files -tb [file join $root hls $other.cpp]  -cflags $flags
add_files -tb [file join $root hls tb_dct2d.cpp] -cflags $flags

open_solution -reset artix7 -flow_target vivado
set_part $part
create_clock -period $clk_ns -name default

# only vector sets of the selected architecture: co-simulation calls the top function alone
set sets ""
foreach s {exact tsc ladder0 ladder1 ladder2} { append sets [file join $root vectors $arch $s] " " }

csim_design -argv $sets
csynth_design
if {[info exists ::env(DCT_COSIM)]}  { cosim_design -argv $sets -trace_level port }
if {[info exists ::env(DCT_EXPORT)]} {
    export_design -format ip_catalog -description "Modified Loeffler 2-D DCT with TSC, $top" -vendor "liu.se" -version "2.0"
}
exit
