# ============================================================================
#  Vivado non-project flow: synthesis and implementation on Artix-7 with
#  utilisation, timing and power reports.
#
#      cd <repository root>
#      vivado -mode batch -source rtl/synth/synth_artix7.tcl
#
#  Environment
#      DCT_TOP   dct2d_core_top (default, the paper's processor) | dct2d_axis (the
#                same with AXI4-Stream ports) | dct2d_top (row-parallel variant)
#      DCT_DSP   0 (default): multipliers in LUTs, as in the paper | 1: DSP48E1
#      DCT_IO    0 (default): out of context, logic only | 1: with I/O buffers
#      DCT_PART  default xc7a100tcsg324-1
#
#  Table I of the paper: 1190 LUT, 1304 FF, 207 MHz, 474 mW.  The power includes
#  244 mW of the I/O pins, so compare it with a run with DCT_IO=1.
#  Reports: build/vivado/<top>_dsp<0|1>_io<0|1>/
# ============================================================================
proc env {name default} { return [expr {[info exists ::env($name)] ? $::env($name) : $default}] }
set root [file normalize [file join [file dirname [info script]] .. ..]]
set top  [env DCT_TOP dct2d_core_top]
set dsp  [env DCT_DSP 0]
set io   [env DCT_IO 0]
set part [env DCT_PART xc7a100tcsg324-1]
set out  [file join $root build vivado ${top}_dsp${dsp}_io${io}]
file mkdir $out

set list [file join $root rtl [dict get {dct2d_core_top core dct2d_axis axi dct2d_top row_parallel} $top] files.f]
set fd [open $list]
foreach f [split [string trim [read $fd]] "\n"] { read_verilog [file join $root $f] }
close $fd
read_xdc [file join $root rtl synth clock.xdc]

set options [list -top $top -part $part -flatten_hierarchy rebuilt]
if {!$dsp} { lappend options -max_dsp 0 }
if {!$io}  { lappend options -mode out_of_context }
synth_design {*}$options
report_utilization -hierarchical -file [file join $out utilization_synth.rpt]
opt_design
place_design
phys_opt_design
route_design
report_utilization               -file [file join $out utilization.rpt]
report_utilization -hierarchical -file [file join $out utilization_hierarchical.rpt]
report_timing_summary -max_paths 10 -file [file join $out timing.rpt]
report_power                     -file [file join $out power.rpt]
write_checkpoint -force [file join $out routed.dcp]

set slack [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -setup]]
puts [format "%s: worst setup slack %.3f ns, minimum clock period %.3f ns" $top $slack [expr {5.0 - $slack}]]
puts "Reports in $out"
