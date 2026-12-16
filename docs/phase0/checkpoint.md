# Phase 0 implementation checkpoint

The [frozen roadmap](../../processorci_perf_roadmap.md) has 12 Phase 0 checks.
P0A-01 through P0B-03 and P0C-01 are Done; five remain Open. The evidence below
updates their disposition without changing the frozen check text, IDs, or
denominator. An executed frontend probe is not a final synthesis-stage job.

| Check | State | Current evidence and remaining boundary |
| --- | --- | --- |
| P0A-01 | Done | [Selected source pins](selected-baseline-source-pins.md) and the [Pico archived baseline](compile-path-baseline.md) capture pinned preparation, source bytes, neutral candidate, selected options and executed legacy ASIC/metrics/hardware commands. The archived ASIC `rtl.f` and external tool/PDK inputs are explicitly unavailable, as the frozen baseline check permits. Current final-job comparison belongs to P0C-03. |
| P0A-02 | Done | [202-config pinned inventory](release_inventory.md) has exact selected keys, synthesis input fields, counts and unresolved-key groups. |
| P0A-03 | Done | [Seven-case matrix](release_inventory.md#pinned-representative-candidates) spans the three stages and distinct source/preparation risks. |
| P0B-01 | Done | The selected PicoRV32 [ASIC Slang](picorv32-asic-slang-frontend.md), [FPGA metrics](picorv32-metrics-graph.md) and [hardware integration](hardware-design-preservation.md) graphs resolve under their pinned empty define/parameter set, with intended tops and no missing core provider. The [stage review](picorv32-stage-source-review.md) classifies the external assets. [Ibex](ibex-include-path-comparison.md) and [NOEL-V](noelv-multilibrary-graph.md) remain representative risk records, not qualified stage publications. |
| P0B-02 | Done | The [selected Pico stage review](picorv32-stage-source-review.md) classifies all three no-delta core proposals and separates ASIC PDK, metrics constraint and hardware Wrapper/Controller/board assets from core RTL. Other inventory representatives remain outside this selected stage publication. |
| P0B-03 | Done | The [reviewed proposal](picorv32-stage-source-review.md) specifies exact empty include/exclude and no order override for ASIC, FPGA metrics and FPGA hardware, with one pinned core source and target asset provenance. No source delta is silently invented. Publication is P0D-02. |
| P0C-01 | Done | The [shared-contract candidate receipts](artifacts/picorv32_unpublished_stage_receipts.json) resolve all three reviewed Pico stages to the same one-file core without duplicates, missing paths or VHDL libraries; the [review](picorv32-stage-source-review.md) checks the final core selection. Ibex/NOEL-V observations remain representative risk records, not extra selected stage proposals. |
| P0C-02 | Open | The [Pico metrics final job](picorv32-current-metrics-final-job.md) retains the core top, mapped logic and clock; the [corrected hardware final job](picorv32_hardware_final_v2_checkpoint.md) retains `fpga_top`, emits a bitstream, and reports zero undriven wires. The [first hardware run](picorv32_hardware_final_v1_checkpoint.md) preserved a real undriven-wire failure. [ASIC synthesis in the locked image](picorv32-asic-image-synthesis.md) maps 12,055 asap7 cells with zero Yosys check problems. The [Slang frontend probe](picorv32-asic-slang-frontend.md) still infers 68 latches where native Yosys does not; mapped synthesis alone does not prove equivalence. [NOEL-V](noelv-multilibrary-graph.md) elaborates but has unbound technology components. Board reset behavior is separate from the structural hardware result. |
| P0C-03 | Open | The current [metrics](picorv32-current-metrics-final-job.md) and [hardware](picorv32_hardware_final_v2_checkpoint.md) final receipts distinguish intended source/tool/asset drift from unavailable historical equality. The host-only [ASIC CLI attempt](picorv32-asic-final-job-boundary.md) stopped before synthesis; the [container run](picorv32-asic-image-synthesis.md) completed synthesis through CTS but stopped during detailed routing. No completed current ASIC final-job outcome exists. |
| P0D-01 | Open | [Source snapshots](source-snapshot-boundary.md) and the current [metrics](artifacts/picorv32_metrics_final_receipt.json) and [hardware](artifacts/picorv32_hardware_final_v2_receipt.json) receipts pin ordered source and asset bytes, argv and outcomes. The [ASIC container receipt](artifacts/picorv32_asic_image_receipt.json) now pins the image, PDK, inputs, synthesis outcome and interrupted route. It has no final routed outcome or Perf PPA report. An unresolved stage cannot claim closure under the frozen wording. |
| P0D-02 | Open | The Pico no-delta candidate and target profile are unpublished. Independent review and publication of accepted stage proposals into a new neutral-document version remain pending; the prior published input is unchanged. |
| P0D-03 | Open | The [metrics prelaunch guard](picorv32-metrics-prelaunch-guard.md) rejects selected source, target, tool, order and argv drift in focused tests. It was created after the successful metrics job and is not called by the production final-job route. ASIC and hardware complete-stage prelaunch rejection are unproved. |

## Closure dependency

The host checkout lacks installed OpenROAD Flow Scripts, but the locked
[RV-Bench image](picorv32-asic-image-synthesis.md) contains the exact flow and
asap7 platform. Current Perf synthesis in that image succeeds. The one bounded
full job was stopped during detailed routing as memory approached its 8-GiB
container limit. A complete selected ASIC job and source-backed review of the
`mem_wordsize=3` frontend difference are still needed before the ASIC stage
can be admitted. Historical final-job equality may remain **unavailable**
with its archived missing inputs recorded; it is not a substitute for a
current final-job receipt.

The other open rows also need reviewed stage proposals, representative graph
dispositions, publication and a prelaunch guard in the actual final-job
route. The hardware result qualifies structural synthesis for one pinned
Colorlight profile; it does not claim functional board reset behavior.
