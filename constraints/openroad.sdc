set clk_name main_clk
# set clk_port clk 
set clk_port $::env(CLK_PORT)
set clk_ports_list [list $clk_port]
# ASAP7 Liberty uses picoseconds. Keep the intended 10 ns clock and the
# 0.46/0.11 ns I/O delays in physical time across all platforms.
set time_scale 1
if {[info exists ::env(PLATFORM)] && $::env(PLATFORM) eq "asap7"} {
    set time_scale 1000
}
set clk_period [expr {10 * $time_scale}]
set input_delay [expr {0.46 * $time_scale}]
set output_delay [expr {0.11 * $time_scale}]
create_clock [get_ports $clk_port] -name $clk_name -period $clk_period
