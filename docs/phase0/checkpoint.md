# Phase 0 implementation checkpoint

The [frozen roadmap](../../processorci_perf_roadmap.md) has 12 Phase 0 checks.
Ten checks are Done; P0C-03 and P0D-01 remain Open. The evidence below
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
| P0C-02 | Done | The selected Pico [ASIC](picorv32-asic-image-synthesis.md), [metrics](picorv32-current-metrics-final-job.md) and [hardware](picorv32_hardware_final_v2_checkpoint.md) frontends retain their intended tops, clocks and mapped logic, with zero structural `check` problems and no missing core provider. The [source-backed ASIC latch review](picorv32-mem-wordsize-preservation-review.md) qualifies only post-fetch operation; pre-reset behavior is not asserted. The [first hardware failure](picorv32_hardware_final_v1_checkpoint.md), later correction and board-reset limitation remain visible. NOEL-V's unbound components are [recorded](noelv-multilibrary-graph.md) outside this selected Pico publication. |
| P0C-03 | Open | The current [metrics](picorv32-current-metrics-final-job.md) and [hardware](picorv32_hardware_final_v2_checkpoint.md) final receipts distinguish intended source/tool/asset drift from unavailable historical equality. The host-only [ASIC CLI attempt](picorv32-asic-final-job-boundary.md) stopped before synthesis; the [container run](picorv32-asic-image-synthesis.md) completed synthesis through CTS but stopped during detailed routing. No completed current ASIC final-job outcome exists. |
| P0D-01 | Open | [Source snapshots](source-snapshot-boundary.md) and the current [metrics](artifacts/picorv32_metrics_final_receipt.json) and [hardware](artifacts/picorv32_hardware_final_v2_receipt.json) receipts pin ordered source and asset bytes, argv and outcomes. The [ASIC container receipt](artifacts/picorv32_asic_image_receipt.json) now pins the image, PDK, inputs, synthesis outcome and interrupted route. It has no final routed outcome or Perf PPA report. An unresolved stage cannot claim closure under the frozen wording. |
| P0D-02 | Done | The [publication review](picorv32-neutral-publication.md) records Discover commit `b29b98a`, which adds one schema-valid, reviewed PicoRV32 neutral document with all three no-delta stage selections. The prior unpublished base draft is retained by SHA; there was no earlier published PicoRV32 input to overwrite. |
| P0D-03 | Done | The [selected launch guard](picorv32-selected-stage-launch-guard.md) rejects source-byte, stage-membership/order and target-asset mutation before invoking its runner, with one focused negative per boundary. A fresh selected FPGA metrics final job passed through the guard, captured exact argv/assets and exited 0. General legacy CLI migration and unlisted include closure are outside this selected Phase 0 check. |

## Closure dependency

The host checkout lacks installed OpenROAD Flow Scripts, but the locked
[RV-Bench image](picorv32-asic-image-synthesis.md) contains the exact flow and
asap7 platform. Current Perf synthesis in that image succeeds. The one bounded
full job was stopped during detailed routing as memory approached its 8-GiB
container limit. A higher-memory ASIC job is running separately. The
[`mem_wordsize` review](picorv32-mem-wordsize-preservation-review.md) bounds
the frontend difference to pre-reset state; it does not claim pre-reset
equivalence. A completed selected ASIC job is still needed before the ASIC
stage can be admitted. Historical final-job equality may remain **unavailable**
with its archived missing inputs recorded; it is not a substitute for a
current final-job receipt.

The remaining open rows need a completed selected ASIC final job and its
comparison and receipt. The hardware result qualifies structural synthesis for one pinned
Colorlight profile; it does not claim functional board reset behavior.
