# Clock constraint for the runs of rtl/synth/synth_artix7.tcl.
# The paper used a 5 ns constraint and reached 4.83 ns (207 MHz) on Artix-7.
create_clock -period 5.000 -name clk [get_ports -quiet {clk aclk}]
