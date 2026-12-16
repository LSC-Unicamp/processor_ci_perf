# PicoRV32 unpublished neutral source candidate and historical comparison boundary

This is a local Phase 0 source-selection experiment. It does not publish a
Discover core document, execute a neutral Perf final job, or change any frozen
check. The selected PicoRV32 source is the one prepared `picorv32.v` at core
commit `87c89acc18994c8cf9a2311e871818e87d304568`, SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
The current flat config has SHA-256
`5d1ebde8a445dccafb619c42a8c10780b9bbcf96d79c13728da13091216d50d1`.

The [draft neutral base](artifacts/picorv32_unpublished_neutral_candidate.json)
contains one file, no include directories, no selected parameters, and core
top `picorv32`. It is deliberately outside Discover's `published/` tree.
For each of `asic`, `fpga_metrics`, and `fpga_hardware`, the existing
`propose_stage_delta` and `resolve_stage_candidate` functions accepted a
no-delta `include=[]`, `exclude=[]` candidate. The
[candidate receipts](artifacts/picorv32_unpublished_stage_receipts.json) retain
the original and candidate digests, full effective-job projection, and
`capture_source_snapshot` output. All three resolutions have exactly one RTL
file with the pinned hash, zero include paths, zero VHDL libraries and no
missing source path. Their compile outcome is correctly `not_run`, and
include closure remains `unverified`.

The receipt also pins the three archived `run.json` and `job.log` members in
`results.zip` (archive SHA-256
`665f635d3e0b72bee985cfb7159a842bb02c61e65f1866b5f1915e990c8695a3`).
Each archived `run.json` has `provenance_complete=false` and names config hash
`c8690e584721565f03e697c2c55d98565b0b82b5b4fd98ce19018eb65368abe4`,
which differs from the current flat config bytes.

| Stage | What can be compared now | Exact final-job boundary |
| --- | --- | --- |
| ASIC OpenROAD/asap7 | Candidate core path and byte hash match the selected prepared source. | The archived command names a generated `rtl.f` whose bytes are absent, and the archived ORFS/PDK inputs and toolchain receipts are incomplete. Current candidate has no executed ASIC final job. Historical equality is unavailable. |
| FPGA metrics Yosys/colorlight_i9 | The archived command names the one selected `picorv32.v`; candidate has the same core path and bytes. | Archived config bytes differ; current candidate does not pin the target constraint, final frontend argv or executed outcome. Historical final-job equality is unavailable. |
| FPGA hardware Yosys/colorlight_i9 | The archived command names the selected core plus Wrapper/Controller assets. Current hardware elaboration has a separate 16-file input manifest. | The candidate core top is `picorv32`, while the executed hardware top is `fpga_top`. Current Wrapper/Controller bytes also differ after wiring repairs. The neutral core `resolve_job` request cannot replace `top`; a reviewed target integration-top projection is needed. Historical final-job equality is unavailable. |

The ASIC and metrics graph checks, qualified target assets, current neutral
frontend commands and outcomes, and independent stage review remain to be
joined to this candidate. `P0A-01`, `P0B-01` through `P0B-03`, `P0C-01`,
`P0C-03`, and `P0D-01` through `P0D-03` remain open. This experiment establishes
only that the shared contract can structurally resolve the three PicoRV32
one-file, no-delta candidates without silently treating historical source or
target provenance as complete.

| Artifact | SHA-256 |
| --- | --- |
| Unpublished neutral base | `3658ab380d86e935a047fe4a0dba1974374fa17671326c9fd6637f1aac3ca792` |
| Candidate and source-snapshot receipts | `c13b1b6847d45f8210c93b7457faaea80ff9164b9130fa75ad0deb397864821d` |
