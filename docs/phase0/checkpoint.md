# Phase 0 implementation checkpoint

The [frozen roadmap](../../processorci_perf_roadmap.md) has 12 Phase 0 checks.
P0A-02 and P0A-03 are Done; the other ten remain Open. The evidence below
updates their disposition without changing the frozen check text, IDs, or
denominator. An executed frontend probe is not a final synthesis-stage job.

| Check | State | Current evidence and remaining boundary |
| --- | --- | --- |
| P0A-01 | Open | [Selected source pins](selected-baseline-source-pins.md), the [Pico archived baseline](compile-path-baseline.md), the [unpublished neutral candidate](picorv32-unpublished-neutral-candidate.md), and current [metrics](picorv32-current-metrics-final-job.md) and [hardware](picorv32_hardware_final_v2_checkpoint.md) receipts pin the known revisions, inputs, commands and results. The archived ASIC `rtl.f` and tool/PDK inputs are unavailable, so historical ASIC equality is recorded as unavailable, as the frozen check permits. Current ASIC final inputs and outcome are still absent. |
| P0A-02 | Done | [202-config pinned inventory](release_inventory.md) has exact selected keys, synthesis input fields, counts and unresolved-key groups. |
| P0A-03 | Done | [Seven-case matrix](release_inventory.md#pinned-representative-candidates) spans the three stages and distinct source/preparation risks. |
| P0B-01 | Open | The selected PicoRV32 [ASIC Slang](picorv32-asic-slang-frontend.md) and [FPGA metrics](picorv32-metrics-graph.md) one-file graphs resolve; the [hardware graph](hardware-design-preservation.md) retains the integrated hierarchy. The [Ibex active Verilator comparison](ibex-include-path-comparison.md) resolves its extra include directory for that profile only. [NOEL-V's 108-file VHDL graph](noelv-multilibrary-graph.md) analyzes in its declared libraries but retains 129 unbound technology-component warnings. Actual ASIC/FPGA variant graphs and qualified technology binding remain unproved. |
| P0B-02 | Open | [Classification helper](source-delta-candidate-boundary.md) and [Pico candidate](picorv32-unpublished-neutral-candidate.md) distinguish core no-delta inputs from external Wrapper, Controller and board assets. Review of the other representative stage changes and the unresolved NOEL-V library/conversion boundary is pending. |
| P0B-03 | Open | The Pico candidate has empty stage deltas, and the [versioned hardware target profile](neutral-hardware-target-projection.md) keeps fifteen external assets outside the core source list. There is no reviewed proposal for every selected stage/representative and no accepted publication. |
| P0C-01 | Open | [Shared-contract candidate resolution](stage-candidate-contract-resolution.md) accepts the unpublished Pico no-delta stages; [Ibex Verilator preprocessing](ibex-include-path-comparison.md) gives byte-identical output with five versus six include directories. Other selected frontends and VHDL libraries still need resolved stage proposals and review. |
| P0C-02 | Open | The [Pico metrics final job](picorv32-current-metrics-final-job.md) retains the core top, mapped logic and clock; the [corrected hardware final job](picorv32_hardware_final_v2_checkpoint.md) retains `fpga_top`, emits a bitstream, and reports zero undriven wires. The [first hardware run](picorv32_hardware_final_v1_checkpoint.md) preserved a real undriven-wire failure. The [ASIC Slang probe](picorv32-asic-slang-frontend.md) retains top, clock and memory but infers 68 latches where native Yosys does not; no ORFS/asap7 mapping exists to assess that difference. [NOEL-V](noelv-multilibrary-graph.md) elaborates but has unbound technology components. Board reset behavior is separate from the structural hardware result. |
| P0C-03 | Open | The current [metrics](picorv32-current-metrics-final-job.md) and [hardware](picorv32_hardware_final_v2_checkpoint.md) final receipts distinguish intended source/tool/asset drift from unavailable historical equality. The [ASIC CLI attempt](picorv32-asic-final-job-boundary.md) exits before the final frontend because OpenROAD Flow Scripts and asap7 are absent. No current ASIC final-job command/outcome comparison exists. |
| P0D-01 | Open | [Source snapshots](source-snapshot-boundary.md) and the current [metrics](artifacts/picorv32_metrics_final_receipt.json) and [hardware](artifacts/picorv32_hardware_final_v2_receipt.json) receipts pin ordered source and asset bytes, argv and outcomes. The ASIC receipt retains the [failure log](picorv32-asic-final-job-boundary.md), but lacks final ORFS frontend argv, target assets and compile outcome. An unresolved stage cannot claim closure under the frozen wording. |
| P0D-02 | Open | The Pico no-delta candidate and target profile are unpublished. Independent review and publication of accepted stage proposals into a new neutral-document version remain pending; the prior published input is unchanged. |
| P0D-03 | Open | The [metrics prelaunch guard](picorv32-metrics-prelaunch-guard.md) rejects selected source, target, tool, order and argv drift in focused tests. It was created after the successful metrics job and is not called by the production final-job route. ASIC and hardware complete-stage prelaunch rejection are unproved. |

## Closure dependency

The selected PicoRV32 ASIC stage cannot meet P0C-03 and P0D-01 on this host:
the [current Perf CLI attempt](picorv32-asic-final-job-boundary.md) constructs
`openroad.mk` but exits before invoking `make` or the declared Slang frontend.
The expected OpenROAD Flow Scripts tree and asap7 platform/PDK are missing.
The local Slang-only probe also flags a real design-preservation question about
`mem_wordsize=3`; the native Yosys frontend makes a different choice. A
complete selected ASIC job and source-backed review of that difference are
needed before the ASIC stage can be admitted. Historical final-job equality
may remain **unavailable** with its archived missing inputs recorded; it is
not a substitute for a current final-job receipt.

The other open rows also need reviewed stage proposals, representative graph
dispositions, publication and a prelaunch guard in the actual final-job
route. The hardware result qualifies structural synthesis for one pinned
Colorlight profile; it does not claim functional board reset behavior.
