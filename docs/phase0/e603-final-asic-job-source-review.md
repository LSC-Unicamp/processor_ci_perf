# e603 source delta against a pinned final ASIC job

The earlier [model-assisted graph replay](e603-model-assisted-source-delta.md)
selected eight ASIC core files and six FPGA metrics files at the same
`e603_core_rams` top. This check constructed one isolated, pinned
ORFS/asap7 synthesis-only job to verify the ASIC side at its final frontend
boundary. Its [job receipt](artifacts/e603_final_asic_compile_input_review.json)
and [raw job bundle](artifacts/e603_final_asic_job.tar.gz) retain the exact
filelist, Make exports, ORFS Tcl, logs and first failure. The
[bundle manifest](artifacts/e603_final_asic_job_manifest.json) pins each raw
file's SHA-256.

RV-Bench retained e603 validate and LOC evidence but no earlier final ASIC
synthesis job, so historical job equality is unavailable. This is a new
source-pinned final-job attempt.

The job used image `rv-bench:cf84007` at image ID
`sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c`,
platform `asap7`, `make -j1`, `e603_core_rams`, and the original eight source
files in the RV-Bench config order. `rtl.f` has SHA-256
`83dab3608e57968c7beb386e1dbf14bd62266cf3d0252b26295680ca988daede`.
The Make exports select Slang, the three pinned include directories and
`SYNTHESIS`; there are no additional core libraries or top parameters. The
ORFS target clock-gate cell is a separate pinned platform input. The
discovery-only standard-cell model was **absent** from this job.

The final ORFS preamble and Make exports reconstruct the Slang input command;
the expanded frontend argv was not printed as one line in the job log. The
canonicalize log confirms Slang ran, and a separate dependency replay of
those inputs opened only the pinned `design/core/global.v` header. The
model-assisted graph was also repeated with the final `SYNTHESIS` define and
still selected all eight files. Thus the final ASIC compile-input membership
and header comparison supports the candidate delta: the ASIC-only core files
are `design/tech/e603_gnrl_tech_ram.v` and the original `std_lvt.v`; the six
other sources and `global.v` bytes are common with FPGA metrics.

The **ASIC synthesis job failed after frontend parsing**. The Yosys log
reports 19 inferred memories, with 562,952 total bits and a largest instance
of 131,072 bits, against the default `SYNTH_MEMORY_MAX_BITS=4096`. The outer
Make exit was 2, inner Yosys exit was 1, and no mapped output was produced.
The config also defaults to `CLK_PORT=clk`, while this top exposes
`core_clk_aon`; that may affect later timing work. This check qualifies the
source-list boundary, not successful ASIC synthesis, mapping, timing or
physical routing. The frozen Phase 0 checklist is unchanged.

A [pinned corrected synthesis job](e603-corrected-asic-synthesis.md) subsequently
raised the memory threshold, selected `core_clk_aon`, and completed mapped
ORFS synthesis with zero Yosys check problems. The original failed receipt
above remains unchanged.

The later [technology-library provenance rerun](e603-technology-library-provenance.md)
retains the original `std_lvt.v` when standalone Slang's dependency trim omits
it, while keeping the checked final job as the authority for its membership.
