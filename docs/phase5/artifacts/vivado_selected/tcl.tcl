# Keep Tcl arguments as separate words. Paths may contain spaces or Tcl
# metacharacters; the caller has encoded each value with _tcl_word().
set rvbench_include_dirs [list ]

# Declared headers precede RTL, preserving the configured source order.
read_verilog "/home/gabcro/Code/Processor_CI/RV-Bench/cores/picorv32/picorv32.v"


# Hardware uses the board pin constraints. Metrics synthesize the bare core
# out of context, so its unconstrained ports must not trigger bitstream DRC.

# Vivado's -generic overrides a top-level Verilog parameter. The adapter
# rejects named parameter presets for the fixed hardware wrapper, so these
# options apply only when the chosen core is itself the synthesis top.
synth_design -top "picorv32" -part "xc7a100tcsg324-1" -mode out_of_context
# Save synthesis utilization before implementation. A core may elaborate and
# map correctly but exceed placement resources; that remains a useful
# utilization-only metrics result, without a timing claim.
report_utilization -hierarchical -file reports/digilent_nexys4_ddr_synthesis_utilization.xml -format xml
report_utilization -file reports/digilent_nexys4_ddr_synthesis_utilization.rpt
foreach clk [get_ports -quiet -filter {DIRECTION == IN && (name =~ "*clk*" || name =~ "*clock*" || name =~ "*CLK*" || name =~ "*CLOCK*")}] {
    create_clock -name $clk -period 10.0 $clk
}
set rvbench_implementation_complete 1
if {[catch {opt_design; place_design; route_design} rvbench_implementation_error]} {
    set rvbench_implementation_complete 0
    puts stderr "RV-Bench metrics: placement or routing failed; reporting synthesis utilization only: $rvbench_implementation_error"
}
if {$rvbench_implementation_complete} {

report_utilization -hierarchical -file reports/digilent_nexys4_ddr_utilization.xml -format xml
report_utilization -hierarchical -file reports/digilent_nexys4_ddr_utilization_hierarchical_place.rpt
report_utilization -file reports/digilent_nexys4_ddr_utilization_place.rpt
report_io -file reports/digilent_nexys4_ddr_io.rpt
report_control_sets -verbose -file reports/digilent_nexys4_ddr_control_sets.rpt
report_clock_utilization -file reports/digilent_nexys4_ddr_clock_utilization.rpt

report_timing_summary -no_header -no_detailed_paths
report_route_status -file reports/digilent_nexys4_ddr_route_status.rpt
report_drc -file reports/digilent_nexys4_ddr_drc.rpt
report_timing_summary -max_paths 10 -file reports/digilent_nexys4_ddr_timing.rpt
report_power -file reports/digilent_nexys4_ddr_power.rpt
report_timing_summary -no_header -file reports/digilent_nexys4_ddr_timing_resumed.rpt -no_detailed_paths

}
set rvbench_stage_file [open reports/digilent_nexys4_ddr_metrics_stage.txt w]
if {$rvbench_implementation_complete} {
    puts $rvbench_stage_file "placed_routed"
} else {
    puts $rvbench_stage_file "synthesis_only"
    puts $rvbench_stage_file $rvbench_implementation_error
}
close $rvbench_stage_file
exit
