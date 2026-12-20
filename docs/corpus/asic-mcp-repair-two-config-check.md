# ASIC MCP repair check: macro and no-macro configs

Checked on 2026-12-19 against the selected `riscv_fpga` ASAP7 macro-area and
`picorv32` ASAP7 ordinary catalogs. This check reused completed real synthesis
receipts; it did not launch another ASIC synthesis or claim a successful repair
replay. The two configs are distinct: the first has eight selected FakeRAM
instances and staged LEF/Liberty views, while the second has no external macro.

| Config | MCP inspection | MCP result | MCP repair |
| --- | --- | --- | --- |
| `riscv_fpga`, `riscv-fpga-asap7-area` | `supported`, selected macro area, plan `8fa30e423f3fc1527e126b593d86dad3fd04a107173c4064c4e327b1f80dfdb0` | `qualified_stage_result`, eight FakeRAM instances, synthesis area only | `code=null`, no proposal because the selected job succeeded |
| `picorv32`, `asap7-orfs-picorv32` | `supported`, ordinary ASIC | `qualified_stage_result`, final filelist and synthesis stages qualified | `code=null`, no proposal because the selected job succeeded |

The MCP `replay_asic` call on the successful macro job returned
`no_repair_proposal`, as required. The macro job ID is
`4e1c39ec937cd69f4af32cca2152b4c02a5a5f4563abb87c235efc79910ff162`;
the PicoRV32 job ID is
`17807601d2b905c4d287e407b6556a7735741b199917f437a2c9601d893969d5`.
Their immutable job directories are under the local `macro-service-state` and
`asic-production-gate-20261219-current` roots respectively. PicoRV32's earlier
`phase2-ordinary-run` catalog predates the required ASIC inspection fields;
it returned `missing_asic_evidence`, so this check used the current catalog at
`/tmp/perf-asic-live-gate-current-catalog.json`.

An earlier real `riscv_fpga` synthesis without a FakeRAM LEF view failed with
`[ERROR ORD-2013] ... LEF master fakeram7_1024x8 not found`. Its saved
`synth.log` SHA-256 is
`c3125a1bd75eee448cfedbef1b8db79229200e1055da845faffb5c1dae4b7646`.
The ASIC classifier maps this exact log to `missing_macro_binding`, owner
`Perf`, change kind `memory`, and gate `macro_binding_and_memdiag_replay`.
That earlier failure is an ORFS artifact, not a selected MCP job receipt; a
repair proposal was not attributed to a fabricated MCP job.

For a different failure without a macro, the archived RISCuinho ASIC frontend
stderr at `docs/phase0/artifacts/riscuinho_asic_frontend_stderr.log.gz`
(compressed SHA-256
`23f5f1282dcade7ff9602a773ffd3df22d8cc1b203a04c8ac9aae4a1974d60cb`)
reports a missing `prog_32.hex` readmem image. The classifier maps the
decompressed, pinned evidence to `readmem_image`, owner `Perf`, change kind
`target`, and `stage_pinned_image_and_replay`. RISCuinho is not in the selected
ASIC MCP catalog, so this is a failure-taxonomy check rather than an MCP
replay. PicoRV32 remains the selected no-macro MCP execution check above.

This check exposed a service defect: the selected macro runner writes tool
diagnostics to `synth.log`, while `repair_asic` formerly read only runner
stdout and stderr. The service now reads the receipt-pinned `synth.log` and
rejects changed bytes. It attributes the fatal LEF error ahead of a matching
warning. One focused service test covers the diagnosis and changed-log
rejection.

**Remaining loop gap:** the exact selected-macro catalog currently admits
only the successful macro profile. Its inspector rejects a record with
`replay_of` and `reviewed_change`, so the MCP cannot yet execute a failed
no-LEF job followed by a reviewed memory-only candidate. The ordinary ASIC
inspector is likewise limited to the selected PicoRV32 final job. Thus this
check verifies both selected successful paths and the missing-macro diagnosis
path, but not end-to-end MCP repair or physical/timing equivalence.
