# RISCuinho source deltas discovered from the active hierarchy

The earlier [RISCuinho qualification](riscuinho-differential-qualification.md)
verified the **declared** ten-file ASIC and nine-file FPGA metrics lists. It
did not discover the difference: the nine-file list came from RV-Bench's
`synth_fpga_metrics_exclude_files`. This checkpoint derives the module-provider
sets without using that exclusion list.

The [discovery inputs](artifacts/riscuinho_discovery_inputs.json) pin the ten
candidate RTL files, their SHA-256 bytes, top `RISCuin`, include directory
`src`, source revision `02ec99a8aae9d645face41c4d4e27f8529bf6f80`, and
patch SHA-256 `9367176813345ebb526e619dbdf2d828898bd995133bf41242cce1e957b820b7`.
The selected stage modes are no define for ASIC and `SIMULATION` for FPGA
metrics. The candidate universe and modes are inputs; file membership is the
discovered output. The [backend](../../core/verilog_source_discovery.py) runs
Yosys `read_verilog -defer`, `hierarchy -check -top RISCuin`, `proc`, and
`write_json` for each mode, then maps each retained module's `src` attribute
back to one checked candidate file. A missing provider, unsafe path or changed
candidate byte fails closed. The [runner](../../scripts/discover_verilog_stage_deltas.py)
records both exact tool commands and module mappings in the
[graph receipt](artifacts/riscuinho_discovered_module_closures.json).
The repeatable command is `python -m scripts.discover_verilog_stage_deltas
docs/phase0/artifacts/riscuinho_discovery_inputs.json SOURCE_ROOT OUTPUT` from
the Perf repository, where `SOURCE_ROOT` is the pinned prepared RISCuinho
tree. The runner checks the candidate hashes against the input receipt.

| Discovered class | Sources and consequence |
| --- | --- |
| Reachable in both modes | `BranchControlUnit.v`, `InstructionDecoderRV32I.v`, `IntegerBasicALU.v`, `ProgramCountControlUnit.v`, `RegisterBank.v`, `RISCuin.v` stay in both lists. |
| Reachable only in ASIC | `DataBusControl.v` and `ProgramMemory.v` are instantiated in the normal branch of `RISCuin.v`; `SIMULATION` bypasses both. The declared metrics list excluded only `ProgramMemory.v`, leaving `DataBusControl.v` as an unused extra. |
| Reachable in neither selected mode | `InstructionDecoderCSO.v` and `IVerilogInstructionTable.v` are not providers in the selected top hierarchy. They are a candidate base cleanup for Discover review, not evidence of a missing stage-specific module. |

The graph therefore yields an **eight-file ASIC** list and a **six-file FPGA
metrics** list. The [source-backed proposals](artifacts/riscuinho_discovered_stage_proposals.json)
give each exclusion a byte hash, reason and dependency on the selected
hierarchy. The [new neutral candidate](artifacts/riscuinho_discovered_neutral_candidate.json)
retains the ten-file Discover base for compatibility and proposes two ASIC
exclusions and four FPGA metrics exclusions. Discover's v1.1 schema and the
shared contracts resolver accepted both exact stage selections. The proposal
is pinned to this source revision, top and define pair. A later
[publication review](riscuinho-source-publication-review.md) accepted the two
stage selections and published the candidate's exact bytes in Discover.

Both minimal lists passed independent `hierarchy -check; proc; check -assert`
frontends with zero structural problems; their [ASIC](artifacts/riscuinho_discovered_asic_frontend_argv.json)
and [FPGA metrics](artifacts/riscuinho_discovered_fpga_metrics_frontend_argv.json)
commands and compressed logs are saved. A fresh six-file [FPGA final job](artifacts/riscuinho_discovered_metrics_argv.json)
exited 0 in 5.24 seconds at 258,136 KiB peak RSS. Its [report](artifacts/riscuinho_fpga_metrics_final_report.csv.gz)
is **byte-identical** to the declared nine-file run (SHA-256
`a1751364ec79404552c75ca8e71dab6372beb532d9f85cf742941ae90c7c1fb3`).
The [flow record](artifacts/riscuinho_discovered_metrics_flow.json) and
[time record](artifacts/riscuinho_discovered_metrics.time) preserve the new
execution.

The eight-file ASIC selection passed the pinned ORFS Slang/Yosys synthesis
and ODB step with zero structural problems. Its mapped Verilog SHA-256 is
`e9d0fe5c95893e1e24dfdb80c315bb0aff6d4603c02f809c015f586aa5f7d404`
and synthesis ODB SHA-256 is
`37bf4bc12a7b6d68c7551eb8677cdb6e780ebf0bfa0532522a509e817c2495fd`:
both are **byte-identical** to the declared ten-file run. The
[ASIC receipt](artifacts/riscuinho_discovered_asic_synth_receipt.json) pins the
image, flags, exact file order and all three launch outcomes. The first two
attempts exposed missing target setup (`/perf` mount, then `CLK_PORT`); the
corrected `make -j1 synth` completed. This minimal-list run did not attempt a
physical route. The earlier ten-file route was bounded at CTS, so timing,
power and signoff remain unqualified.

This backend discovers **active Verilog module providers** within a supplied
candidate universe. It does not infer stage defines, arbitrary textual
include dependencies, memory assets, VHDL libraries or unseen source files.
The selected Yosys frontends resolved the RISCuinho includes under both modes,
and the independent final builds check that removing these four files did not
alter the selected outputs. A different top, macro set or source revision needs
a new graph and review. The frozen Phase 0 check IDs and denominator are
unchanged.

The later [fixed-top runner extension](fixed-top-verilog-stage-discovery.md)
replays these selected lists and derives their include/exclude candidates
directly from the graph while retaining this publication's separate review
and frontend evidence.
