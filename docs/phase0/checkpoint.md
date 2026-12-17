# Phase 0 implementation checkpoint

The [frozen roadmap](../../processorci_perf_roadmap.md) has 12 Phase 0 checks.
All 12 checks are Done **for the selected PicoRV32 profile**. The original
[RISCuinho diagnostic](riscuinho-differential-stage-boundary.md) failed both
frontend gates; the later [declared-list follow-up](riscuinho-differential-qualification.md)
qualifies its configured lists. An [independent source graph](riscuinho-automatic-stage-discovery.md)
then discovered smaller eight-file ASIC and six-file FPGA metrics lists and
qualified their frontends, ASIC synthesis, and FPGA final job. A completed
RISCuinho ASIC route remains unproved.
The evidence below updates
the Pico checks' disposition without changing the frozen check text, IDs, or
denominator. The source-selection qualification is scoped to PicoRV32; timing
signoff, board reset behavior and other representative cores remain outside
this selected publication.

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
| P0C-03 | Done | The [three-stage comparison](picorv32-final-job-comparison.md) records the exact shared core source pin, selected input order, frontend/options/target/command drift, and reported outcomes. The [higher-memory ASIC final job](picorv32-asic-highmem-final-job.md) completed route and final reporting. Historical exact equality stays **unavailable** where the archive lacks the ASIC filelist or external target/tool bytes; the frozen check explicitly permits that classification. |
| P0D-01 | Done | The [selected-stage receipt](artifacts/picorv32_selected_stage_selection_receipt.json) has the published base and stage digests, ordered source provenance/hash, no-delta rationale, target and generated asset hashes, final argv, compile outcomes and comparison for ASIC, metrics and hardware. The [ASIC final receipt](artifacts/picorv32_asic_highmem_receipt.json) preserves the completed route and final report; its 1,597 setup violations are classified as an unqualified timing target, not a source compilation failure. Prior failed/stopped runs remain preserved. |
| P0D-02 | Done | The [publication review](picorv32-neutral-publication.md) records Discover commit `b29b98a`, which adds one schema-valid, reviewed PicoRV32 neutral document with all three no-delta stage selections. The prior unpublished base draft is retained by SHA; there was no earlier published PicoRV32 input to overwrite. |
| P0D-03 | Done | The [selected launch guard](picorv32-selected-stage-launch-guard.md) rejects source-byte, stage-membership/order and target-asset mutation before invoking its runner, with one focused negative per boundary. A fresh selected FPGA metrics final job passed through the guard, captured exact argv/assets and exited 0. General legacy CLI migration and unlisted include closure are outside this selected Phase 0 check. |

## Closure limits

The host checkout lacks installed OpenROAD Flow Scripts; the locked
[RV-Bench image](picorv32-asic-highmem-final-job.md) supplied the exact
ORFS/asap7 flow and completed it within a 28-GiB container limit. The
[`mem_wordsize` review](picorv32-mem-wordsize-preservation-review.md) bounds
the frontend difference to pre-reset state without asserting pre-reset
equivalence. Historical final-job equality remains unavailable where archived
inputs were not saved. The ASIC target has severe setup failures and an IR
drop warning; Phase 0 does not qualify its timing or power delivery. The
hardware result qualifies structural synthesis for one pinned Colorlight
profile and does not claim functional board reset behavior. Other inventory
representatives retain their separately recorded source/preparation risks.
The RISCuinho image and `internal_rst` frontend issues were corrected in the
[separate differential qualification](riscuinho-differential-qualification.md),
then an [automatic graph pass](riscuinho-automatic-stage-discovery.md) found
the actual selected module-provider deltas. A [source review](riscuinho-source-publication-review.md)
published those two stage selections in Discover. Its ASIC timing route and
functional CPU behavior remain unqualified. [Further probes](other-differential-core-probes.md)
found a source graph for `riscv_fpga` with an unresolved output-driver gate,
and an e603 technology parser boundary; neither was published at that point.
The later [e603 library-provenance rerun](e603-technology-library-provenance.md)
uses the original library with a checked ASIC filelist and confirms its
eight-versus-six fixed-top source delta. This remains a reviewed candidate,
not a Discover publication.
The later [riscv_fpga follow-up](riscv-fpga-source-delta-qualification.md)
fixed its output drivers and supplied an assembled ROM image; its differing
FPGA reports and mismatched board constraints still prevent publication.
