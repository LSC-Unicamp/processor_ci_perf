# Keep paths and frontend flags as distinct Tcl arguments. A source or include
# directory may contain spaces; joining them into a command string loses that
# boundary before the Yosys frontend receives the arguments.
set rvbench_files [list "/home/gabcro/Code/Processor_CI/RV-Bench/work/picorv32/src/picorv32.v"]
set rvbench_includes [list ]
set rvbench_synlig_args [list ]
set rvbench_defines [list ]
set rvbench_effective_parser read_verilog_sv
yosys read_verilog -sv {*}$rvbench_includes {*}$rvbench_defines {*}$rvbench_files


# RV-Bench local patch (not upstream): Surelog's read_systemverilog only emits
# modules it elects as top level. A parameterized module that is also
# instantiated by a sibling (e.g. picorv32, instantiated by
# picorv32_axi/picorv32_wb) therefore comes out only as
# `$paramod$...\<name>`, and `synth_ecp5 -top <name>` then fails with
# "Module `<name>' not found!". Yosys's own Verilog frontend emits every
# module, so if the requested top is missing after the Surelog read, re-read
# the same files with it. This runs only on the failure path, so cores that
# already synthesise through Surelog are unchanged. (`hierarchy -top` raises a
# recoverable TCL error, unlike the Surelog parse/elaborate failures that
# abort the process -- those are retried in YosysFlow.run_tool instead, see
# templates/yosys_verilog.j2.)
if {[catch {yosys "hierarchy -top picorv32"} rvbench_msg]} {
    yosys "design -reset"
    yosys read_verilog -sv {*}$rvbench_includes {*}$rvbench_defines {*}$rvbench_files
    set rvbench_effective_parser read_verilog_sv
}

# RV-Bench local addition (not upstream): mark that the read step
# succeeded, so run_tool() can tell a failed read from a failed
# `-abc9` synth step and only retry the latter with `-noabc9`.
set _rvbench_fh [open "build/rvbench_read_ok" w]
close $_rvbench_fh
set _rvbench_fh [open "build/rvbench_effective_parser" w]
puts $_rvbench_fh $rvbench_effective_parser
close $_rvbench_fh

# Síntese para ECP5
yosys synth_ecp5 -json build/colorlight_i9.synth.json -top picorv32 -abc9
