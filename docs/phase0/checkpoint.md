# Phase 0 implementation checkpoint

The [frozen roadmap](../../processorci_perf_roadmap.md) has 12 Phase 0 checks.
P0A-02 and P0A-03 are marked complete after independent review. The other
ten remain open. This checkpoint indexes evidence; it does not replace the
check wording or authorize publication of a synthesis stage.

| Check | State | Current evidence and next required step |
| --- | --- | --- |
| P0A-01 | Open | [Pico legacy baseline](compile-path-baseline.md) has three executed command receipts, but provenance is incomplete and the ASIC final `rtl.f` is absent. Pin preparation/generated outputs and complete final inputs for selected jobs. |
| P0A-02 | Done | [202-config pinned inventory](release_inventory.md) has exact selected keys, all synthesis input fields, counts and unresolved-key groups. |
| P0A-03 | Done | [Seven-case matrix](release_inventory.md#pinned-representative-candidates) spans the three stages and distinct source/preparation risks. |
| P0B-01 | Open | [Ibex source-only checkpoint](source-delta-candidate-boundary.md) identifies conditional textual includes; capture a graph under actual defines/parameters and frontend evidence. |
| P0B-02 | Open | [Candidate helper](source-delta-candidate-boundary.md) separates core, common, target and generated roles, but no selected real stage change is fully classified. |
| P0B-03 | Open | The helper validates exact proposed deltas; no active-graph and compile-reviewed ASIC, metrics or hardware patch exists. |
| P0C-01 | Open | The neutral resolver is available; accepted per-stage proposals have not been resolved. |
| P0C-02 | Open | [One Pico Yosys probe](compile-path-baseline.md#one-current-frontend-elaboration-probe) retained the top and memory. Actual selected ASIC, metrics and hardware compile paths remain to be checked. |
| P0C-03 | Open | Archived Pico jobs are provenance-incomplete and no selected neutral final job has been executed for equality comparison. |
| P0D-01 | Open | [Pre-promotion snapshot](source-snapshot-boundary.md) pins file bytes, order and assets, but explicitly records compilation and include closure as unverified. Full source-selection receipts are pending. |
| P0D-02 | Open | No reviewed synthesis-stage delta has been published into the single neutral config. |
| P0D-03 | Open | Focused source/order/asset drift controls pass for the preliminary snapshot. Repeat the gate on a complete selected receipt before a final job. |

No new Phase 0 check IDs or denominator changes were made. The selected
legacy commands remain available while stage source closure is unresolved.
