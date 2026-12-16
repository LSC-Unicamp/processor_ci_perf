export DESIGN_NICKNAME = picorv32
export DESIGN_NAME     = picorv32
export PLATFORM        = asap7

export SYNTH_HIERARCHICAL ?= True
export SYNTH_MINIMUM_KEEP_SIZE ?= 10


export VERILOG_FILES_FILE = /tmp/perf-p0-asic-final-job/rtl.f
export VERILOG_FILES =
export SDC_FILE      = /tmp/perf-p0-asic-followup/constraints/openroad.sdc

export SYNTH_SLANG_ARGS =   -F $(VERILOG_FILES_FILE)


export ABC_AREA           = 1
export CORE_MARGIN        = 2
export MACRO_PLACE_HALO   = 3 3
export CORE_UTILIZATION   = 5
export PLACE_DENSITY      = 0.1


export SYNTH_HDL_FRONTEND = slang
export TNS_END_PERCENT    = 100