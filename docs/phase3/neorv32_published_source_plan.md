# Published NEORV32 source-stage metrics plan

Discover commit `31c78fb` publishes the checked NEORV32 `fpga_metrics`
[neutral config](../../../processor_ci_discover/published/core-config/perf/v1/neorv32.json)
at SHA-256 `9c94af894d38db97b54ca880addd4b4b2d638c81ab7f72b6926887b123a11d6c`.
Its [accepted source-stage receipt](../../../processor_ci_discover/docs/evidence/perf-neorv32-fpga-source-stage-receipt.json)
has SHA-256 `8ee334d5afc9e4bc39664ab3a664262cbc6a2c82873b8c3bac4e9da05ba4769b`.
The receipt accepts the source membership and conversion/synthesis source
stage, with no implementation timing or board claim. Perf's earlier
[candidate plan](neorv32_vhdl_candidate_plan.md) and
[partial run](neorv32_vhdl_candidate_run.md) remain separate, immutable
history.

`core.phase3_vhdl_catalog.build_neorv32_published_catalog` now changes the
selection's config path to Discover's published file, checks the exact
published config and receipt hashes, compares all 20 ordered source entries
including bytes, sizes and `neorv32` library, and stages the accepted receipt
alongside the runner and source manifest. The staged runner verifies receipt
bytes and content again before conversion. `inspect_neorv32_published`
resolves the same 20 files through Phase 1, compares the effective-job source
digest and library map with Discover's receipt, and returns the exact Phase 1,
GHDL-plugin conversion and Perf argv without launching any tool.

The local source-only plan against Discover `31c78fb` returned status
`accepted_source_stage_target_candidate`, Phase 1 job ID
`3054ee608e8261c90b9b600d6827c875226c9b1a7ccdbd80521aa32e0003a2ab`,
and source-list digest
`2e353585640bad803a8513bcc0373fc22506294249143f7e86d19ba3817ff9f3`.
The exact target remains the earlier clock-only ECP5-45F candidate, with
`clk_i` at an assumed 25 MHz. It is not yet a reviewed Phase 3A VHDL target.
The corrected Perf driver is hashed at plan time and checked again at run
time. A previous candidate run converted and synthesized this exact source
but nextpnr aborted after routing; a new published-source run must be reviewed
separately, and valid placement timing is still absent. The frozen checklist
is unchanged.
