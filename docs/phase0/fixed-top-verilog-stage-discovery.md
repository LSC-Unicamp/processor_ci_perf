# Fixed-top Verilog stage-source discovery

ASIC and FPGA core source discovery now uses one `top` value for every stage.
The stage modes may change defines and the *eligible source-file pool*; they
cannot specify a different top. The tool never proposes a top-module change.
Any separate board integration job remains outside this core source-delta
comparison and is not changed here.

The [runner](../../scripts/discover_verilog_stage_deltas.py) accepts the
original pinned candidate universe and SHA-256 map. Each stage may name a
subset as `candidate_files` so two same-name implementations need not enter
one Yosys compilation unit. It runs the existing
[module-provider backend](../../core/verilog_source_discovery.py) once per
stage with the shared core top, checks the entire candidate universe before
and after the graph passes, and returns reachable source lists. Even a file
ineligible for every stage must retain its pinned bytes. When `base_files`
is supplied, it
also returns candidate `include` and `exclude` lists, changed-file hashes,
possible same-module replacements observed across stages, and whether source
order needs separate review. A file reached in every stage but absent from
Discover's base is flagged as a common-source addition requiring Discover
review, rather than treated as a stage-only change. The status remains
`candidate_requires_frontend_and_review`; no neutral document is changed.

The focused same-name fixture has `top.v` instantiate `mem`, with distinct
ASIC and FPGA files defining that module. A separate `helper.v` is reached
in every stage but absent from the base. The three stage pools retain the
same top, elaborate independently, and produce a possible replacement of
`asic_mem.v` by `fpga_mem.v` plus a common-source finding for `helper.v`.
A stage-specific `top` field is rejected. The
focused source-discovery and proposal suite passed 9 tests, including changed
bytes in a candidate excluded from every stage pool.

I also replayed the pinned [RISCuinho discovery inputs](artifacts/riscuinho_discovery_inputs.json)
on a freshly prepared source tree, adding the ten pinned candidate files as
`base_files`. The fixed-top output selected eight ASIC and six FPGA metrics
files, with the same two and four exclusions recorded in the earlier
[reviewed publication](riscuinho-source-publication-review.md). Neither
stage required a new include, replacement, or order override. Both graph
passes used `RISCuin` as the core top. The earlier frontend and final-job
qualification remains the evidence for publishing those selections.

This extension does **not** infer which files are eligible for each stage:
those pools must come from a checked manifest or effective job. In
particular, ModelSim and Vivado directory names alone do not prove that
either `riscv_pipeline` variant is an ASIC source selection. It also does
not prove consumed include closure, VHDL library bindings, generated-file
provenance, or final ASIC/FPGA job equivalence. Ambiguous replacements and
the final source order still require independent review. The frozen Phase 0
check text, IDs, and denominator are unchanged.

The [checked-job follow-up](checked-job-stage-source-pools.md) now derives
the eligible stage pools, defines, and include directories from verified
effective jobs while retaining the same core top.
