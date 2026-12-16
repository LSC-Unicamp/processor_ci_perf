# RISCuinho final ASIC and FPGA compile inputs

The [verifier](../../scripts/verify_final_compile_inputs.py) compares the
checked fixed-top discovery result with retained final-run artifacts. Its
[machine receipt](artifacts/riscuinho_final_compile_input_comparison.json)
contains the exact input lists, byte hashes and command evidence.
It rebuilds the checked-job discovery result from the saved effective jobs
and the retained prepared source bytes before comparing the final runs:

```text
python -m scripts.verify_final_compile_inputs \
  /home/gabcro/.cache/processorci-perf/p0-riscuinho-asic-discovered \
  /tmp/perf-riscuinho-metrics-discovered \
  docs/phase0/artifacts/riscuinho_final_compile_input_comparison.json
```

For ASIC, the retained `rv-bench:cf84007` scratch tree has the eight-file
`rtl.f` with SHA-256 `a365830f8fb95b527f87fb8d9b8330f82ed83322c18793656a236b0e17e3a810`,
matching the saved successful synthesis receipt. Its generated `openroad.mk`
has SHA-256 `b6be3e57f2192616d5af72cad9677bd27d02d10fa60bd05ee45c8f166183ff61`.
The verifier reads the effective ORFS Make exports inside that pinned image:
`DESIGN_NAME=RISCuin`, `SYNTH_HDL_FRONTEND=slang`,
`VERILOG_FILES_FILE=/work/prepared/src/rtl.f`,
`SYNTH_SLANG_ARGS=-F /work/prepared/src/rtl.f`, and
`VERILOG_INCLUDE_DIRS=/work/prepared/src`. The selected top parameters,
extra defines, blackboxes and additional libraries are empty.

The byte-pinned ORFS preamble constructs this `read_slang` argument list:

```text
-D SYNTHESIS --keep-hierarchy --compat=vcs --ignore-assertions
--top RISCuin -I/work/prepared/src
/rv-bench/toolchain/openroad-flow-scripts/flow/platforms/asap7/yoSys/cells_clkgate_R.v
-F /work/prepared/src/rtl.f
```

The clock-gate cell source is an **additional ASIC target input**, outside
the eight core source files. Its SHA-256 is
`e65a51575b36be6d1ddc330a0df9805ec5737dd987d4e2227fa058018cca00ad`.
A bounded Yosys Slang replay of that argument list passed hierarchy checking.
A Slang dependency run with the same source list, `SYNTHESIS`, include path,
compatibility mode and clock-gate source reported the same four checked
headers. The retained original canonicalization log confirms execution of
the Slang frontend, and its mapped Verilog and ODB hashes match the saved
successful-run receipt.

For FPGA metrics, the generated `yosys_verilog.tcl` and effective-parser file
confirm `read_verilog -sv`, `SIMULATION`, `src` includes, fixed `RISCuin` top,
and exactly the six checked sources. The executed synthesis log lists those
six source reads in the same order and reports zero structural problems.
Their source and four header hashes match the checked input receipt and the
saved final metrics argv.

The comparison is six common core sources, two ASIC-only core sources
(`DataBusControl.v` and `ProgramMemory.v`), no FPGA-only core source, and
four common consumed headers with identical bytes. ASIC additionally reads
the asap7 clock-gate definition; FPGA synthesis loads its own ECP5 target
library. The stages intentionally differ in frontend and macro set.

The original ORFS log did **not** print the expanded Tcl `read_slang` list.
The list above is reconstructed from the exact retained Make exports and
byte-pinned ORFS preamble, then independently replayed. This provides
source-backed command evidence, not a claim that the historical run logged
every argv token. It does not extend the fixed-top result to unseen files,
other stages, or final physical-route equivalence. The frozen Phase 0 checks
are unchanged.
