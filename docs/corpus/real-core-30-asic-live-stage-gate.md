# Early live-design gate and synthesis-stage receipts

The exploratory ASIC corpus runner now checks optimized design liveness **between ORFS canonicalization and ASAP7 cell mapping**. It builds the exact `1_1_yosys_canonicalize.rtlil` target, runs bounded Yosys `synth -top <audited top> -noabc; check; stat` on that checkpoint, and records `live_design.log` plus `live_design.json`. The liveness receipt is bound to the canonical RTLIL and generic-synthesis log hashes. It admits cell mapping only when the exact canonical top has an output or inout port, the optimized hierarchy retains cells, and Yosys reports zero structural problems. An absent, malformed, or incomplete checkpoint fails closed. This gate establishes observability and retained logic, not functional behavior, physical memory, timing, or final ASIC cell mapping.

Every new `result.json` also contains a versioned `synthesis_stages` receipt. It hashes and classifies canonicalization, live-design qualification, cell mapping, structural check, and mapped report independently, and records the last completed stage and the observed stop. A timeout during ABC stays a cell-mapping timeout with `substage=abc`; a memory limit failure stays distinct. A failed or missing intermediate artifact cannot promote `synthesis_completed`. Existing command arguments and selected source inputs are unchanged, and the frozen roadmap denominator is unchanged.

Fresh pinned runner checks under `/home/gabcro/.cache/processorci-perf/asic-stage-gates-20261219/` measured the relevant outcomes across the ordinary, Synlig bridge, and VHDL conversion paths:

| Run | Status and stage boundary | Evidence |
| --- | --- | --- |
| `nf5-default-fixed/runs/18-NF5` | `non_live_design`: zero optimized cells, only clock/reset input ports; stops after canonicalization before ABC | `result.json` SHA-256 `5498831057c775067e87bc8d44b7b1a9fe9cdbcca8ac33cddef57b8a3e19337b` |
| `nf5-external/runs/18-NF5` | Live: 25,303 generic cells and nine top ports; 30-second run stops at `cell_mapping/abc`, with no final mapped claim | `result.json` SHA-256 `73e859a579701e1b0d496a1c92c210ffc096b0600b86660d5c730125eb51616c` |
| `pico/runs/01-picorv32` | `synthesis_completed`: 8,118 generic cells, 12,055 mapped cells, five stage checkpoints completed | `result.json` SHA-256 `caac6396bceadd75d86fa0e0e29f713cd88c21f1cf8e1aa8bc8da28aacc693e7` |
| `rv12/runs/14-RV12` | Synlig bridge `synthesis_completed`: 51,163 generic cells, 27,649 mapped cells, five stage checkpoints completed | `result.json` SHA-256 `1bbf89b47ec8e96f489ac61ac9eee14310e59c36942e4fb9ca781af3b82453f6` |
| `neorv32/runs/21-neorv32` | VHDL conversion `synthesis_completed`: 8,101 generic cells, 12,139 mapped cells, five stage checkpoints completed | `result.json` SHA-256 `08a377b9877fe6106b31cddb2159a4c05bfac2695d2e3963f1f1a02a8fa19118` |

These five raw receipts were captured before adding the `schema_version: 1` key to future stage records; their stage classifications and artifact hashes use the same rules. Archived corpus receipts remain immutable and can be read with `live_design=not_run`. NF5's separate [external-memory interface checkpoint](real-core-30-asic-nf5-external-memory.md) remains unqualified for final ASAP7 mapping.
